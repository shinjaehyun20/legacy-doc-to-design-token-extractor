import json
from copy import deepcopy
from importlib.resources import files

import pytest
from jsonschema import Draft202012Validator

from dtx.model import Collector, validate_document


def location(line=3, prop="padding"):
    return {"kind": "css", "file": "old.css", "line": line, "selector": ".row", "property": prop}


def test_frequency_and_confidence_preserve_distinct_locations():
    collector = Collector("url", "old.html")
    collector.add("color.neutral", "#888888", location(7, "color"), 0.9, count=2)
    collector.add("color.neutral", "#888888", location(7, "color"), 0.9)
    collector.add("color.neutral", "#888888", location(8, "color"), 0.75)
    token, = collector.finish()["color"]["neutral"]
    assert token["frequency"] == 4
    assert token["confidence"] == 0.75
    assert {s["line"]: s["count"] for s in token["source"]} == {7: 3, 8: 1}


def test_spacing_clusters_keep_observed_representative_members_and_units():
    observations = [
        ("8px", 1), ("9px", 4), ("10px", 1), ("0px", 1),
        ("1px", 1), ("-0.5px", 1), ("0.5rem", 1), ("1rem", 1),
    ]

    def spacing(rows):
        collector = Collector("url", "old.html")
        for value, count in rows:
            collector.add("spacing", value, location(), 1.0, count=count)
        return collector.finish()["spacing"]

    tokens = spacing(observations)
    assert tokens == spacing(reversed(observations))
    assert [t["value"] for t in tokens] == ["-0.5px", "0px", "1px", "9px", "10px", "0.5rem", "1rem"]
    cluster = tokens[3]
    assert cluster["frequency"] == 5
    assert {s["observed_value"]: s["count"] for s in cluster["source"]} == {"8px": 1, "9px": 4}


def test_size_scale_is_numeric_within_units_and_no_invented_levels():
    collector = Collector("url", "old.html")
    for size in ["24px", "2em", "8px", "16px"]:
        collector.add("typography.size", size, location(prop="font-size"), 0.95)
    sizes = collector.finish()["typography"]["size"]
    assert [entry["value"] for entry in sizes] == ["8px", "16px", "24px", "2em"]


def test_schema_valid_and_base_structure():
    schema = json.loads(files("dtx").joinpath("tokens.schema.json").read_text("utf-8"))
    Draft202012Validator.check_schema(schema)
    doc = Collector("image", "capture.png").finish()
    Draft202012Validator(schema).validate(doc)
    assert doc["component"] == {}
    assert doc["color"]["semantic"] == []
    with pytest.raises(ValueError):
        validate_document({"mode": "image"})


@pytest.fixture
def image_doc():
    collector = Collector("image", "capture.png")
    source = {"kind": "image", "file": "capture.png", "box": [1, 2, 3, 4]}
    collector.add("color.neutral", "#AAAAAA", source, 0.97, count=4)
    return collector.finish()


@pytest.mark.parametrize("bad_source", [None, [], [{}], [{"kind": "image", "file": "x", "box": [3, 4, 1, 2]}]])
def test_missing_or_empty_evidence_rejected(image_doc, bad_source):
    token = image_doc["color"]["neutral"][0]
    if bad_source is None:
        del token["source"]
    else:
        token["source"] = bad_source
    with pytest.raises(ValueError):
        validate_document(image_doc)


def test_wrong_kind_bad_frequency_and_duplicates_rejected(image_doc):
    token = image_doc["color"]["neutral"][0]
    bad = deepcopy(image_doc)
    bad["mode"] = "url"
    with pytest.raises(ValueError, match="출처 종류"):
        validate_document(bad)
    token["frequency"] += 1
    with pytest.raises(ValueError, match="합계"):
        validate_document(image_doc)
    token["frequency"] -= 1
    image_doc["color"]["neutral"].append(deepcopy(token))
    with pytest.raises(ValueError, match="중복"):
        validate_document(image_doc)


def test_color_requires_normalized_hex(image_doc):
    image_doc["color"]["neutral"][0]["value"] = "lightgrey"
    with pytest.raises(ValueError):
        validate_document(image_doc)


def test_viewport_width_only_for_url_mode_and_positive_integers(image_doc):
    validate_document(image_doc)
    image_doc["viewport_width"] = 600
    with pytest.raises(ValueError):
        validate_document(image_doc)
    doc = Collector("url", "index.html", viewport_width=600).finish()
    assert doc["viewport_width"] == 600
    validate_document(doc)
    for wrong in (0, -1, 1.2, True):
        doc["viewport_width"] = wrong
        with pytest.raises(ValueError):
            validate_document(doc)


@pytest.mark.parametrize("field", ["file", "line", "selector", "property"])
def test_css_source_needs_rule_location(field):
    c = Collector("url", "index.html")
    incomplete = location()
    del incomplete[field]
    c.add("spacing", "2px", incomplete, 1)
    with pytest.raises(ValueError):
        c.finish()


def test_mixed_count_coverage_rejected(image_doc):
    image_doc["color"]["neutral"][0]["source"].append(
        {"kind": "image", "file": "capture.png", "box": [4, 5, 6, 7]}
    )
    with pytest.raises(ValueError, match="일부"):
        validate_document(image_doc)
