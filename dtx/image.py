"""관측 가능한 픽셀만으로 스크린샷의 팔레트와 기하를 추정한다."""

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

from .model import Collector


_PALETTE_SIZE = 12
_TRANSPARENT = 255  # 팔레트 인덱스 밖의 값
_MAX_PIXELS = 16_000_000
_TEXT_LONG_SIDE = 2400


def _source(file, box, method, **details):
    return {"kind": "image", "file": file, "box": list(map(int, box)), "method": method, **details}


def _palette(rgb, opaque):
    # 배경색을 가정하지 않는다. 반투명 픽셀의 RGB는 팔레트 학습에서도 제외한다.
    if opaque is None:
        indexed = rgb.quantize(_PALETTE_SIZE, method=Image.Quantize.MEDIANCUT)
        ids = np.asarray(indexed)
    else:
        visible = np.asarray(rgb)[opaque]
        indexed = Image.fromarray(visible.reshape((-1, 1, 3))).quantize(
            _PALETTE_SIZE, method=Image.Quantize.MEDIANCUT
        )
        ids = np.full(opaque.shape, _TRANSPARENT, dtype=np.uint8)
        ids[opaque] = np.asarray(indexed).ravel()
    colors = np.array(indexed.getpalette(), dtype=np.uint8).reshape(-1, 3)[:_PALETTE_SIZE]
    # 양자화 결과에 동일한 대표 RGB가 두 번 있으면 두 경계를 하나로 센다.
    palette, inverse = np.unique(colors, axis=0, return_inverse=True)
    table = np.full(256, _TRANSPARENT, dtype=np.uint8)
    table[:len(colors)] = inverse.ravel()
    return table[ids], palette


def _hex(rgb):
    return "#" + "".join(f"{channel:02X}" for channel in rgb)


def _luminance(rgb):
    srgb = rgb.astype(float) / 255
    linear = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)
    return float(linear @ [0.2126, 0.7152, 0.0722])


def _add_colors(collector, file, ids, palette):
    unique, first, counts = np.unique(ids, return_index=True, return_counts=True)
    for index, witness, count in zip(unique, first, counts):
        if index == _TRANSPARENT:
            continue
        rgb = palette[index]
        chroma = int(rgb.max()) - int(rgb.min())
        group = "neutral" if chroma <= 24 else "accent"
        y, x = divmod(int(witness), ids.shape[1])
        evidence = _source(file, (x, y, x + 1, y + 1), "중간 절단 양자화 · 대표 픽셀 위치")
        collector.add(f"color.{group}", _hex(rgb), evidence, 0.9, count=int(count))


def _add_contrast(collector, file, ids, palette):
    # 수평·수직 이웃 경계를 각각 한 번씩 센다. 각 쌍에 대해 실제 경계 하나를 보존한다.
    counts, witnesses = Counter(), {}
    for vertical in (False, True):
        left, right = (ids[:-1], ids[1:]) if vertical else (ids[:, :-1], ids[:, 1:])
        for y0 in range(0, left.shape[0], 128):
            a, b = left[y0:y0 + 128], right[y0:y0 + 128]
            different = (a != b) & (a != _TRANSPARENT) & (b != _TRANSPARENT)
            positions = np.flatnonzero(different)
            if not positions.size:
                continue
            a, b = a.ravel()[positions], b.ravel()[positions]
            codes = np.minimum(a, b) * _PALETTE_SIZE + np.maximum(a, b)
            pairs, first, n = np.unique(codes, return_index=True, return_counts=True)
            for pair, sample, freq in zip(pairs, first, n):
                pair = int(pair)
                counts[pair] += int(freq)
                if pair not in witnesses:
                    y, x = divmod(int(positions[sample]), left.shape[1])
                    y += y0
                    witnesses[pair] = (x, y, x + (1 if vertical else 2), y + (2 if vertical else 1))
    for pair in sorted(counts):
        i, j = divmod(pair, _PALETTE_SIZE)
        l1, l2 = sorted((_luminance(palette[i]), _luminance(palette[j])))
        ratio = (l2 + 0.05) / (l1 + 0.05)
        value = f"{_hex(palette[i])} / {_hex(palette[j])} = {ratio:.2f}:1"
        evidence = _source(file, witnesses[pair], "인접 양자화 색의 상대 휘도 대비")
        collector.add("contrast", value, evidence, 0.85, count=counts[pair])


def _runs(mask):
    """True인 각 연속 구간의 시작과 끝(미포함)."""
    boundaries = np.flatnonzero(np.diff(mask, prepend=False, append=False))
    return zip(boundaries[::2], boundaries[1::2])


def _add_spacing(collector, file, ids):
    # 가장자리에서 지배적인 색이 가로/세로 전체를 메운 띠만 공백으로 인정한다.
    perimeter = np.concatenate((ids[0], ids[-1], ids[:, 0], ids[:, -1]))
    counts = np.bincount(perimeter, minlength=256)
    background = int(np.argmax(counts))
    if background == _TRANSPARENT or counts[background] < 0.4 * perimeter.size:
        return
    uniform = ids == background
    if np.mean(uniform) < 0.08 or np.all(uniform):
        return
    height, width = ids.shape
    for axis, direction in ((0, "가로"), (1, "세로")):
        blank = np.all(uniform, axis=axis)
        occupied = np.any((ids != background) & (ids != _TRANSPARENT), axis=axis)
        for start, end in _runs(blank):
            if end - start < 2:
                continue
            if (start and not occupied[start - 1]) or (end < len(blank) and not occupied[end]):
                continue
            box = (start, 0, end, height) if axis == 0 else (0, start, width, end)
            kind = "바깥 여백" if start == 0 or end == len(blank) else "영역 사이 간격"
            evidence = _source(file, box, f"연속 배경 띠 · {direction} {kind}")
            collector.add("spacing", f"{end - start}px", evidence, 0.55)


@dataclass
class _TextBand:
    x0: int
    y0: int
    x1: int
    y1: int
    first_pattern: tuple
    varied: bool = False

    def extend(self, left, right, y, pattern):
        self.x0 = min(left, self.x0)
        self.x1 = max(right, self.x1)
        self.y1 = y + 1
        self.varied |= self.first_pattern != pattern


def _text_bands(edges):
    # 글줄의 각 단면에는 가까운 명암 전이가 반복된다. 연속한 행에서 겹치는
    # 단면만 연결하므로 옆 열의 글줄이나 단순한 직사각형 테두리와 구별한다.
    active = []
    for y, row in enumerate(edges):
        current = []
        xs = np.flatnonzero(row)
        if xs.size >= 4:
            groups = np.split(xs, np.flatnonzero(np.diff(xs) > 18) + 1)
            for group in groups:
                if len(group) < 4:
                    continue
                left, right = int(group[0]) + 1, int(group[-1]) + 1
                if right - left < 5:
                    continue
                pattern = (len(group), left, right, int(group.sum()))
                overlaps = [max(0, min(right, band.x1) - max(left, band.x0)) for band in active]
                if overlaps and max(overlaps) >= 0.4 * (right - left):
                    band = active.pop(overlaps.index(max(overlaps)))
                    band.extend(left, right, y, pattern)
                else:
                    band = _TextBand(left, y, right, y + 1, pattern)
                current.append(band)
        yield from active
        active = current
    yield from active


def _add_text(collector, file, rgb, opaque):
    reduced = rgb.convert("L")
    reduced.thumbnail((_TEXT_LONG_SIDE, _TEXT_LONG_SIDE), Image.Resampling.LANCZOS)
    luma = np.asarray(reduced, dtype=np.int16)
    edges = np.abs(np.diff(luma, axis=1)) >= 28
    if opaque is not None:
        visible = opaque
        if reduced.size != rgb.size:
            # 축소 필터 주변의 투명 RGB가 글자 윤곽에 섞일 수 있는 표본도 제외한다.
            coverage = Image.fromarray(opaque).convert("L").resize(reduced.size, Image.Resampling.BOX)
            visible = np.asarray(coverage.filter(ImageFilter.MinFilter(7))) == 255
        edges &= visible[:, :-1] & visible[:, 1:]
    scale_x, scale_y = rgb.width / reduced.width, rgb.height / reduced.height
    for band in _text_bands(edges):
        height, width = band.y1 - band.y0, band.x1 - band.x0
        if not band.varied or not 4 <= height <= 120 or width < 1.5 * height:
            continue
        region = edges[band.y0:band.y1, band.x0 - 1:band.x1]
        # 사진 질감 및 밀집한 패턴을 감쇠시킨다. 글줄 위/아래에는 보통
        # 글줄 안쪽보다 적은 전이가 있다.
        nearby = edges[max(0, band.y0 - 2):band.y0, band.x0 - 1:band.x1]
        below = edges[band.y1:band.y1 + 2, band.x0 - 1:band.x1]
        density = region.mean()
        context_density = (nearby.sum() + below.sum()) / max(1, nearby.size + below.size)
        if not 0.035 <= density <= 0.65 or context_density > 0.8 * density:
            continue
        box = (round(band.x0 * scale_x), round(band.y0 * scale_y),
               round(band.x1 * scale_x), round(band.y1 * scale_y))
        evidence = _source(file, box, "반복 명암 경계로 검출한 글줄의 잉크 높이")
        collector.add("typography.size", f"{box[3] - box[1]}px", evidence, 0.45)


def extract_image(path):
    """EXIF 방향을 적용한 PNG/JPEG에서 재현 가능한 관측값을 만든다."""
    file = Path(path).name
    collector = Collector("image", file)
    try:
        with Image.open(path) as opened:
            if opened.format not in {"PNG", "JPEG"}:
                raise ValueError("PNG 또는 JPEG 캡처가 필요합니다.")
            if opened.width * opened.height > _MAX_PIXELS:
                raise ValueError(f"캡처는 {_MAX_PIXELS:,}픽셀 이하를 지원합니다.")
            if getattr(opened, "is_animated", False):
                collector.warnings.append("움직이는 PNG의 첫 번째 프레임을 분석했습니다.")
            frame = ImageOps.exif_transpose(opened)
            rgba = frame.convert("RGBA")
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError(f"이미지를 읽을 수 없습니다 ({file}).") from exc

    alpha = rgba.getchannel("A")
    opaque = None
    if alpha.getextrema()[0] < 255:
        collector.warnings.append("합성 배경을 알 수 없어 반투명·투명 픽셀은 관측에서 제외했습니다.")
        opaque = np.asarray(alpha) == 255
        if not np.any(opaque):
            return collector.finish()
    rgb = rgba.convert("RGB")
    ids, palette = _palette(rgb, opaque)
    _add_colors(collector, file, ids, palette)
    _add_contrast(collector, file, ids, palette)
    _add_spacing(collector, file, ids)
    _add_text(collector, file, rgb, opaque)
    return collector.finish()
