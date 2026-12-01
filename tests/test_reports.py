from dtx.reports import render_design, render_prompt


def token(value, *sources):
    return {"value": value, "confidence": 0.82, "source": list(sources), "frequency": 3}


def document(mode):
    return {
        "schema_version": "1.0", "input": "sample", "mode": mode, "warnings": [],
        "color": {"primary": [], "neutral": [], "semantic": [], "accent": []},
        "typography": {"family": [], "size": [], "weight": [], "line_height": []},
        "spacing": [], "radius": [], "shadow": [], "breakpoint": [], "contrast": [],
        "component": {},
    }


def test_css_report_links_declaration_to_component_and_media_in_both_prompts():
    doc = document("url")
    source = {"kind": "css", "file": "legacy.css", "line": 12, "selector": ".buy",
              "property": "height", "media": "(max-width: 700px)", "element": "button.buy"}
    doc["component"] = {"button": {"height": [token("36px", source)]}}
    doc["viewport_width"] = 640
    doc["warnings"] = ["스타일시트 누락 | extra.css"]
    design = render_design(doc)
    for term in ("컴포넌트 규격", "button", "36px", "height", "legacy.css:12", ".buy",
                 "button.buy", "640 CSS px", "max-width: 700px", "3 | 0.82", r"누락 \| extra.css"):
        assert term in design
    prompt = render_prompt(doc)
    assert [line for line in prompt.splitlines() if line.startswith("## ")] == ["## English", "## 한국어"]
    en, ko = prompt.split("## 한국어")
    for language in (en, ko):
        assert all(term in language for term in ("button", "height", "36px", "640 CSS px", "max-width: 700px"))
        assert "16px" not in language


def test_image_report_identifies_ink_extent_and_its_source():
    doc = document("image")
    region = {"kind": "image", "file": "capture.png", "box": [2, 4, 17, 12]}
    doc["typography"]["size"] = [token("8px", region)]
    doc["contrast"] = [token("#112233 / #FFFFFF = 16.15:1", region)]
    doc["color"]["accent"] = [token("#112233", region)]
    doc["color"]["neutral"] = [token("#FFFFFF", region)]
    report = render_design(doc)
    for term in ("잉크 높이", "불투명 픽셀", "capture.png", "[2, 4, 17, 12]", "16.15:1"):
        assert term in report
    prompt = render_prompt(doc)
    for term in ("Estimated text ink heights", "글자 잉크 높이 추정", "Adjacent color pairs",
                 "50.0% of opaque pixels", "불투명 픽셀의 50.0%"):
        assert term in prompt


def test_empty_evidence_does_not_create_design_values():
    doc = document("image")
    assert "관측을 찾지 못했습니다" in render_design(doc)
    prompt = render_prompt(doc)
    assert "px" not in prompt
    assert all(not line.startswith("- ") for line in prompt.splitlines())
