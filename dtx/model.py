"""관측을 출처별로 합산하고 재사용 가능한 토큰 문서로 정리한다."""

from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache
from importlib.resources import files

from jsonschema import Draft202012Validator

COLOR_KEYS = ("primary", "neutral", "semantic", "accent")
TYPE_KEYS = ("family", "size", "weight", "line_height")
SCALES = ("spacing", "radius", "shadow", "breakpoint", "contrast")

_FIXED_PATHS = {
    *SCALES,
    *(f"color.{key}" for key in COLOR_KEYS),
    *(f"typography.{key}" for key in TYPE_KEYS),
}
_COMPONENT_PATH = re.compile(r"component\.[a-z][a-z0-9_-]*\.[a-z][a-z0-9_-]*")
_QUANTITY = re.compile(r"([+-]?(?:\d+(?:\.\d*)?|\.\d+))([a-zA-Z%]*)")
_PX = re.compile(r"([+-]?(?:\d+(?:\.\d*)?|\.\d+))px", re.IGNORECASE)


@lru_cache(maxsize=1)
def _validator():
    schema = json.loads(files("dtx").joinpath("tokens.schema.json").read_text("utf-8"))
    return Draft202012Validator(schema)


def _token_lists(doc):
    for key in COLOR_KEYS:
        yield doc["color"][key]
    for key in TYPE_KEYS:
        yield doc["typography"][key]
    for key in SCALES:
        yield doc[key]
    for properties in doc["component"].values():
        yield from properties.values()


def validate_document(doc: dict) -> None:
    """스키마, 모드별 출처, 영역 좌표 및 관측 수의 일관성을 검증한다."""
    error = next(_validator().iter_errors(doc), None)
    if error is not None:
        location = ".".join(map(str, error.absolute_path)) or "문서"
        raise ValueError(f"토큰 스키마 오류 ({location}) {error.message}")
    expected_kind = "css" if doc["mode"] == "url" else "image"
    for tokens in _token_lists(doc):
        seen = set()
        for token in tokens:
            value = token["value"]
            if value in seen:
                raise ValueError(f"같은 항목에 중복된 토큰 값이 있습니다 ({value})")
            seen.add(value)
            if not math.isfinite(token["confidence"]):
                raise ValueError(f"confidence는 유한한 수여야 합니다 ({value})")
            sources = token["source"]
            counts = [source["count"] for source in sources if "count" in source]
            if counts and len(counts) != len(sources):
                raise ValueError(f"출처의 일부에만 count가 기록되어 있습니다 ({value})")
            if counts and sum(counts) != token["frequency"]:
                raise ValueError(f"출처별 count 합계와 frequency가 다릅니다 ({value})")
            for source in sources:
                if source["kind"] != expected_kind:
                    raise ValueError(f"입력 모드와 관측 출처 종류가 다릅니다 ({value})")
                if source["kind"] == "image":
                    x0, y0, x1, y1 = source["box"]
                    if x0 >= x1 or y0 >= y1:
                        raise ValueError(f"픽셀이 없는 이미지 영역입니다 ({source['box']})")


@dataclass
class _Evidence:
    sources: Counter = field(default_factory=Counter)
    frequency: int = 0
    confidence: float = 1.0

    def record(self, source_key: str, count: int, confidence: float):
        self.sources[source_key] += count
        self.frequency += count
        self.confidence = min(self.confidence, confidence)


def _spacing_groups(values):
    """가장 작은 값에서 시작해 최대 폭 1px 그룹을 만든다. 0은 독립 값이다."""
    pixels = []
    for value in values:
        match = _PX.fullmatch(value)
        if match and Decimal(match[1]) != 0:
            pixels.append((Decimal(match[1]), value))
        else:
            yield [value]
    group = []
    for number, value in sorted(pixels):
        if group and (number - first > 1 or (number > 0) != (first > 0)):
            yield group
            group = []
        if not group:
            first = number
        group.append(value)
    if group:
        yield group


def _scale_order(value):
    match = _QUANTITY.fullmatch(value)
    if match:
        unit = match[2].lower()
        return (0, unit != "px", unit, Decimal(match[1]), value)
    return (1, value)


def _make_token(group, by_value):
    # group은 숫자순이므로 빈도가 같으면 관측된 작은 값을 쓴다.
    representative = max(group, key=lambda v: by_value[v].frequency)
    sources = []
    for value in group:
        for key, count in sorted(by_value[value].sources.items()):
            source = json.loads(key)
            source["count"] = count
            if len(group) > 1:
                source["observed_value"] = value
            sources.append(source)
    return {
        "value": representative,
        "frequency": sum(by_value[v].frequency for v in group),
        "source": sources,
        "confidence": min(by_value[v].confidence for v in group),
    }


class Collector:
    def __init__(self, mode: str, input_name: str, *, viewport_width: int | None = None):
        self.mode = mode
        self.input_name = input_name
        self.viewport_width = viewport_width
        self.warnings: list[str] = []
        self._observations = defaultdict(lambda: defaultdict(_Evidence))

    def add(self, path: str, value: str, source: dict, confidence: float, count: int = 1):
        """count는 같은 관측 위치가 대표하는 요소·선언 또는 픽셀 수다."""
        if path not in _FIXED_PATHS and not _COMPONENT_PATH.fullmatch(path):
            raise ValueError(f"지원하지 않는 토큰 경로입니다 ({path})")
        if not isinstance(value, str) or not value.strip():
            raise ValueError("관측값은 비어 있지 않은 문자열이어야 합니다")
        if type(count) is not int or count < 1:
            raise ValueError("관측 빈도는 양의 정수여야 합니다")
        if type(confidence) not in (float, int) or not 0 <= confidence <= 1:
            raise ValueError("confidence는 0 이상 1 이하의 수여야 합니다")
        if not isinstance(source, dict) or not source:
            raise ValueError("각 관측에는 source가 필요합니다")
        if "count" in source or "observed_value" in source:
            raise ValueError("출처의 count와 observed_value는 집계 시 기록합니다")
        key = json.dumps(source, ensure_ascii=False, sort_keys=True, allow_nan=False)
        self._observations[path][value].record(key, count, confidence)

    def finish(self) -> dict:
        doc = {
            "schema_version": "1.0",
            "mode": self.mode,
            "input": self.input_name,
            "warnings": list(dict.fromkeys(self.warnings)),
            "color": {key: [] for key in COLOR_KEYS},
            "typography": {key: [] for key in TYPE_KEYS},
            **{key: [] for key in SCALES},
            "component": {},
        }
        if self.viewport_width is not None:
            doc["viewport_width"] = self.viewport_width
        for path, by_value in sorted(self._observations.items()):
            groups = _spacing_groups(by_value) if path == "spacing" else ([v] for v in by_value)
            tokens = [_make_token(group, by_value) for group in groups]
            if path in ("spacing", "typography.size", "breakpoint", "radius"):
                tokens.sort(key=lambda token: _scale_order(token["value"]))
            else:
                tokens.sort(key=lambda token: (-token["frequency"], token["value"]))
            node = doc
            *parents, key = path.split(".")
            for parent in parents:
                node = node.setdefault(parent, {})
            node[key] = tokens
        validate_document(doc)
        return doc
