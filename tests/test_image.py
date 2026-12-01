from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from dtx.image import extract_image
from dtx.model import validate_document


FIXTURE = Path(__file__).parent / "fixtures" / "capture.png"


def colors(doc):
    return {token["value"]: token for group in doc["color"].values() for token in group}


def test_palette_counts_and_only_touching_contrast(tmp_path):
    # 흑 · 회 · 백 세 띠 중 흑과 백은 서로 닿지 않는다.
    pixels = np.zeros((8, 15, 3), dtype=np.uint8)
    pixels[:, 4:10] = 128
    pixels[:, 10:] = 255
    path = tmp_path / "stripes.png"
    Image.fromarray(pixels).save(path)
    doc = extract_image(path)
    assert {v: token["frequency"] for v, token in colors(doc).items()} == {
        "#000000": 32, "#808080": 48, "#FFFFFF": 40,
    }
    pairs = {t["value"]: t for t in doc["contrast"]}
    assert set(pairs) == {"#000000 / #808080 = 5.32:1", "#808080 / #FFFFFF = 3.95:1"}
    assert all(t["frequency"] == 8 for t in pairs.values())
    assert pairs["#000000 / #808080 = 5.32:1"]["source"][0]["box"] == [3, 0, 5, 1]
    assert doc["typography"]["size"] == []
    validate_document(doc)


def test_many_colors_are_quantized_and_all_pixels_count(tmp_path):
    path = tmp_path / "gradient.png"
    row = np.arange(256, dtype=np.uint8)
    rgb = np.stack([row, row[::-1], row], axis=1)
    Image.fromarray(np.tile(rgb[None], (5, 1, 1))).save(path)
    palette = colors(extract_image(path))
    assert 1 < len(palette) <= 12
    assert sum(t["frequency"] for t in palette.values()) == 5 * 256


def test_sample_typographic_hierarchy_and_measured_space():
    with Image.open(FIXTURE) as image:
        assert image.size == (200, 120)
    doc = extract_image(FIXTURE)
    assert sum(token["frequency"] for token in colors(doc).values()) == 200 * 120
    sizes = doc["typography"]["size"]
    observed = {
        (token["value"], tuple(s["box"])) for token in sizes for s in token["source"]
    }
    # 아래 본문과 위 제목의 획 높이가 각각 해당 글줄 영역에서 관측돼야 한다.
    assert all(int(value[:-2]) == box[3] - box[1] for value, box in observed)
    title = [int(v[:-2]) for v, box in observed if box[1] < 30]
    body = [int(v[:-2]) for v, box in observed if 38 <= box[1] < 65]
    assert min(title) > max(body) > 0
    assert any(s["box"] == [0, 0, 12, 120] for t in doc["spacing"] for s in t["source"])
    assert doc == extract_image(FIXTURE)


def test_transparent_regions_do_not_supply_evidence(tmp_path):
    path = tmp_path / "transparent.png"
    pixels = np.zeros((8, 8, 4), dtype=np.uint8)
    pixels[0, :2] = [124, 0, 128, 127]
    pixels[2, 3] = [16, 64, 128, 255]
    Image.fromarray(pixels).save(path)
    doc = extract_image(path)
    assert list(colors(doc)) == ["#104080"]
    assert colors(doc)["#104080"]["frequency"] == 1
    assert colors(doc)["#104080"]["source"][0]["box"] == [3, 2, 4, 3]
    assert doc["contrast"] == doc["spacing"] == doc["typography"]["size"] == []
    assert doc["warnings"]
    pixels[..., 3] = 0
    Image.fromarray(pixels).save(path)
    assert not colors(extract_image(path))


def test_flat_jpeg_keeps_single_color_and_abstains(tmp_path):
    path = tmp_path / "flat.jpg"
    Image.new("RGB", (27, 11), "white").save(path)
    doc = extract_image(path)
    assert list(colors(doc)) == ["#FFFFFF"]
    assert colors(doc)["#FFFFFF"]["frequency"] == 27 * 11
    assert not any((doc["contrast"], doc["spacing"], *doc["typography"].values(), doc["component"]))


def test_unsupported_format_and_corrupt_input(tmp_path):
    path = tmp_path / "bad.png"
    Image.new("RGB", (2, 2)).save(path, format="BMP")
    with pytest.raises(ValueError, match="PNG"):
        extract_image(path)
    path.write_bytes(b"invalid")
    with pytest.raises(ValueError, match="읽을 수"):
        extract_image(path)
