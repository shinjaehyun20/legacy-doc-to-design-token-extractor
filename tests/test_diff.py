from copy import deepcopy

from dtx.diff import render_diff


def css_source(line):
    return {
        "kind": "css", "file": "legacy.css", "line": line,
        "selector": ".cta", "property": "height",
    }


def token(value, *lines):
    return {"value": value, "frequency": len(lines), "confidence": 0.9,
            "source": [css_source(line) for line in lines]}


def document():
    return {
        "schema_version": "1.0", "mode": "url", "input": "v1.html", "warnings": [],
        "color": {"primary": [], "neutral": [], "semantic": [], "accent": []},
        "typography": {"family": [], "size": [], "weight": [], "line_height": []},
        "spacing": [], "radius": [], "shadow": [], "breakpoint": [], "contrast": [],
        "component": {"button": {"height": [token("40px", 3, 7), token("44px", 9)]}},
    }


def test_order_and_input_filename_do_not_change_observations():
    before = document()
    after = deepcopy(before)
    after["input"] = "v2.html"
    heights = after["component"]["button"]["height"]
    heights.reverse()
    heights[-1]["source"] = [
        dict(reversed(list(source.items()))) for source in reversed(heights[-1]["source"])
    ]
    assert render_diff(before, after) == "토큰 차이가 없습니다."


def test_diff_separates_paths_and_reports_sources_with_equal_source_counts():
    before = document()
    after = deepcopy(before)
    height = after["component"]["button"]["height"][0]
    height.update(confidence=0.8, frequency=4)
    height["source"][0]["line"] = 13
    after["component"]["button"]["height"].pop()
    after["component"]["input"] = {"height": [token("44px", 9)]}

    result = render_diff(before, after)

    assert "component.button.height\n  변경 40px" in result
    assert "빈도 2 → 4" in result
    assert "신뢰도 0.9 → 0.8" in result
    source_changes = [line for line in result.splitlines() if "출처" in line]
    assert len(source_changes) == 2
    assert "출처 삭제" in source_changes[0] and '"line": 3' in source_changes[0]
    assert "출처 추가" in source_changes[1] and '"line": 13' in source_changes[1]
    assert "삭제 44px" in result
    assert "component.input.height\n  추가 44px" in result


def test_image_box_coordinate_order_is_significant():
    before = document()
    before.update(mode="image", component={})
    source = {"kind": "image", "file": "shot.png", "box": [1, 2, 9, 11]}
    before["spacing"] = [
        {"value": "8px", "frequency": 1, "confidence": 0.5, "source": [source]}
    ]
    after = deepcopy(before)
    after["spacing"][0]["source"][0]["box"] = [2, 1, 9, 11]
    diff = render_diff(before, after)
    assert "변경 8px" in diff
    assert "출처 삭제" in diff and "출처 추가" in diff


def test_cross_mode_diff_explains_frequency_units():
    before = document()
    after = dict(before, mode="image", component={})
    assert "측정 단위가 다릅니다" in render_diff(before, after)
