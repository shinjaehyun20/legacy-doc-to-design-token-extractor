"""Render reproducible design guidance from a validated token document."""

from collections.abc import Iterator
import re


# Keep both prompt translations in the same order as the Korean evidence tables.
_GROUPS = (
    ("color.primary", "색상", "주요 색상 후보", "Primary color candidates"),
    ("color.neutral", "색상", "중립색", "Neutrals"),
    ("color.semantic", "색상", "의미색 후보", "Semantic color candidates"),
    ("color.accent", "색상", "강조색 후보", "Accent color candidates"),
    ("typography.family", "타이포그래피", "글꼴 목록", "Font stacks"),
    ("typography.size", "타이포그래피", "크기 계층", "Type size scale"),
    ("typography.weight", "타이포그래피", "굵기", "Font weights"),
    ("typography.line_height", "타이포그래피", "줄 높이", "Line heights"),
    ("spacing", "간격과 형태", "간격 척도", "Spacing scale"),
    ("radius", "간격과 형태", "모서리 반경", "Corner radii"),
    ("shadow", "간격과 형태", "그림자", "Shadows"),
    ("breakpoint", "반응형 조건", "분기점", "Breakpoints"),
    ("contrast", "색상 대비", "인접 색상쌍", "Adjacent color pairs"),
)


def _groups(doc: dict) -> Iterator[tuple[str, str, str, list]]:
    for path, section, ko, en in _GROUPS:
        value = doc
        for key in path.split("."):
            value = value[key]
        if value:
            if path == "typography.size" and doc["mode"] == "image":
                ko, en = "글자 잉크 높이 추정", "Estimated text ink heights"
            yield section, ko, en, value
    for component, properties in sorted(doc["component"].items()):
        for prop, tokens in sorted(properties.items()):
            if tokens:
                label = f"{_code(component)} · {_code(prop)}"
                yield "컴포넌트 규격", label, label, tokens


def _code(value: object) -> str:
    """Quote arbitrary CSS and filenames, including backticks and table pipes."""
    text = " ".join(str(value).splitlines()).replace("|", r"\|")
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * (longest + 1)
    pad = " " if text.startswith(("`", " ")) or text.endswith(("`", " ")) else ""
    return f"{fence}{pad}{text}{pad}{fence}"


def _evidence(source: dict) -> str:
    if source["kind"] == "css":
        location = _code(f"{source['file']}:{source['line']}")
        prop = _code(source["property"])
        if source.get("longhand"):
            prop += " → " + _code(source["longhand"])
        parts = [location, _code(source["selector"]), prop]
        if source.get("element"):
            parts.append("대상 " + _code(source["element"]))
        if source.get("media"):
            parts.append("조건 " + _code(source["media"]))
        if source.get("expression"):
            parts.append("선언 " + _code(source["expression"]))
        if source.get("parser") == "fallback":
            parts.append("복구 파싱")
    else:
        parts = [_code(source["file"]), "영역 " + _code(source["box"])]
        if source.get("method"):
            parts.append(_code(source["method"]))
    if "observed_value" in source:
        parts.append("원래 값 " + _code(source["observed_value"]))
    return " · ".join(parts)


def _locations(token: dict) -> str:
    sources = token["source"]
    parts = [_evidence(source) for source in sources[:2]]
    if len(sources) > 2:
        parts.append(f"외 {len(sources) - 2}곳")
    return "<br>".join(parts)


def _notes(doc: dict) -> list[str]:
    if doc["mode"] == "image":
        return [
            "- 색상 빈도는 양자화한 팔레트에 배정된 불투명 픽셀 수입니다. 면적이 큰 배경은 자주 쓰는 작은 버튼보다 빈도가 높을 수 있습니다.",
            "- 대비쌍의 빈도는 두 색이 가로·세로로 맞닿은 경계 수입니다. 비율은 팔레트 색의 상대 휘도로 계산합니다. 본문 가독성을 검증할 때는 실제 글자색과 배경색을 확인하세요.",
            "- 색상과 대비쌍의 좌표는 대표 픽셀 하나 또는 맞닿은 두 픽셀의 위치입니다. 이때 빈도는 캡처 전체에서 센 값입니다. 글자 높이와 간격은 검출된 각 영역을 한 번씩 셉니다.",
            "- 크기 빈도는 글자로 보이는 줄 띠의 수이며, 크기는 해당 영역의 잉크 높이입니다. 화면 배율, 안티앨리어싱, 아이콘이 추정치에 영향을 줍니다. 글꼴과 CSS 글자 크기는 원본에서 확인하세요.",
            "- 간격 빈도는 검출한 빈 공간의 수입니다. 이미지 좌표는 왼쪽 위가 원점인 픽셀 단위로, 영역 배열의 오른쪽·아래 경계는 포함하지 않습니다.",
        ]
    return [
        "- 색상과 규격의 빈도는 정적 HTML에서 선언이 적용된 요소와 CSS 속성의 조합을 셉니다. 화면에서 차지하는 면적이나 사용자가 해당 요소를 본 횟수와는 단위가 다릅니다.",
        "- 먼저 관측 위치의 선택자와 요소를 확인하세요. 컴포넌트의 높이·패딩은 해당 요소의 선언값이며, 실제 외곽 크기는 박스 모델과 레이아웃의 영향을 받습니다.",
        "- 분기점은 스타일시트에 적힌 조건입니다. 화면 너비가 달라질 때는 원래 미디어 조건과 상대 단위를 함께 적용하세요.",
        "- 자바스크립트로 바뀌는 상태, 브라우저의 실제 글꼴 선택과 최종 배치는 정적 입력만으로 확인하기 어렵습니다.",
    ]


def render_design(doc: dict) -> str:
    image = doc["mode"] == "image"
    mode_label = "캡처 이미지" if image else "HTML·CSS"
    if not image and "viewport_width" in doc:
        mode_label += f" · 미디어 조건 평가 너비 {doc['viewport_width']} CSS px"
    lines = [
        "# 디자인 토큰 관측 보고서",
        "",
        f"입력 {_code(doc['input'])} · 분석 방식 {mode_label}",
        "",
        "표에는 각 값의 관측 위치를 최대 두 곳까지 표시합니다. 신뢰도는 0~1 범위이며, 여러 관측을 합친 값은 가장 낮은 신뢰도를 표시합니다. 모든 위치와 관측별 빈도는 [tokens.json](tokens.json)에 있습니다.",
    ]
    previous_section = None
    for section, label, _, tokens in _groups(doc):
        if section != previous_section:
            lines.extend(["", f"## {section}", "", "| 항목 | 값 | 빈도 | 신뢰도 | 관측 위치 |",
                          "| --- | --- | ---: | ---: | --- |"])
            previous_section = section
        for token in tokens:
            lines.append(f"| {label} | {_code(token['value'])} | {token['frequency']} "
                         f"| {token['confidence']:.2f} | {_locations(token)} |")
    if previous_section is None:
        lines.extend(["", "이 입력에서 디자인 토큰을 뒷받침할 관측을 찾지 못했습니다."])
    lines.extend(["", "## 사용 규칙과 재현 시 주의점", "", *_notes(doc)])
    if any(doc["color"].values()):
        lines.append("- 색상 역할은 분류 후보입니다. 같은 의미나 상태에 색을 배정하기 전에 해당 관측 위치의 문맥을 확인하세요.")
    if doc["spacing"]:
        lines.append("- 근접한 간격을 묶은 경우 척도의 대표값을 사용하고, 특정 화면을 그대로 재현할 때는 해당 위치의 원래 관측값을 확인하세요.")
    if doc["warnings"]:
        lines.extend(["", "## 입력을 분석하며 생긴 제약", ""])
        lines.extend(f"- {_code(warning)}" for warning in doc["warnings"])
    return "\n".join(lines) + "\n"


def _prompt_value(token: dict, english: bool, section: str, pixel_total: int) -> str:
    rendered = _code(token["value"])
    sources = token["source"]
    if section == "색상" and pixel_total:
        share = token["frequency"] * 100 / pixel_total
        rendered += f" ({share:.1f}% of opaque pixels)" if english else f" (불투명 픽셀의 {share:.1f}%)"
    elif sources[0]["kind"] == "css" and section in {"색상", "타이포그래피", "반응형 조건", "컴포넌트 규격"}:
        if section == "색상":
            contexts = sorted({(s["selector"], s["property"]) for s in sources})
            examples = ", ".join(f"{_code(selector)} · {_code(prop)}" for selector, prop in contexts[:2])
        else:
            selectors = sorted({s["selector"] for s in sources})
            examples = ", ".join(_code(s) for s in selectors[:2])
        rendered += f" (e.g. {examples})" if english else f" (관측 예 {examples})"
    if all(source.get("media") for source in sources):
        conditions = sorted({source["media"] for source in sources})
        scope = "observed under " if english else "관측 조건 "
        rendered += f" ({scope}{', '.join(map(_code, conditions))})"
    return rendered


def render_prompt(doc: dict) -> str:
    image = doc["mode"] == "image"
    pixel_total = sum(t["frequency"] for role in doc["color"].values() for t in role) if image else 0
    lines = ["# Stitch용 디자인 프롬프트", ""]
    for english in (True, False):
        if english:
            lines.extend(["## English", "",
                          "Recreate the supplied legacy interface in Stitch. Use the observed tokens below for their listed roles. Keep the original units and component-specific measurements."])
            if image:
                lines.append("Treat palette entries as pixel clusters, contrast pairs as adjacent colors, and text ink heights and blank gaps as visual estimates. Check the result against the screenshot at its original scale.")
            else:
                lines.append("Apply conditional values within their CSS media conditions. Check the original selectors before assigning an accent or semantic state.")
                if "viewport_width" in doc:
                    lines.append(f"The styles were evaluated at a viewport width of {doc['viewport_width']} CSS px.")
        else:
            lines.extend(["", "## 한국어", "",
                          "Stitch에서 제공된 레거시 화면을 재현해 주세요. 아래 관측 토큰을 표시된 용도에 맞춰 적용하고, 원래 단위와 컴포넌트별 규격을 유지해 주세요."])
            if image:
                lines.append("팔레트는 픽셀 군집, 대비쌍은 서로 인접한 색으로 해석해 주세요. 글자 잉크 높이와 빈 간격은 추정치이므로 원래 배율의 캡처와 대조해 주세요.")
            else:
                lines.append("조건부 값은 원본 CSS의 미디어 조건에서 적용해 주세요. 강조색이나 상태의 의미를 정할 때는 원래 선택자를 확인해 주세요.")
                if "viewport_width" in doc:
                    lines.append(f"미디어 조건을 평가한 뷰포트 너비는 {doc['viewport_width']} CSS px입니다.")
        lines.append("")
        for section, ko, en, tokens in _groups(doc):
            label = en if english else ko
            if section == "색상 대비" and len(tokens) > 5:
                tokens = sorted(tokens, key=lambda t: -t["frequency"])[:5]
                label += " (five most frequent boundaries)" if english else " (자주 관측된 경계 상위 5쌍)"
            values = ", ".join(_prompt_value(token, english, section, pixel_total) for token in tokens)
            lines.append(f"- {label} — {values}")
        lines.extend(["", ("Ask for a reference wherever the observations leave a design decision open."
                           if english else "관측만으로 결정할 수 없는 디자인 값은 원본 자료에서 확인해 주세요.")])
    return "\n".join(lines) + "\n"


def render_css_variables(doc: dict) -> str:
    """Export extracted tokens as standard W3C/CSS Custom Properties (:root)."""
    lines = [
        "/* Auto-generated by dtx (Legacy Doc to Design Token Extractor) */",
        f"/* Source: {doc.get('source', 'unknown')} ({doc.get('mode', 'css')}) */",
        ":root {",
    ]
    for bucket in ("primary", "neutral", "semantic", "accent"):
        for idx, item in enumerate(doc.get("color", {}).get(bucket, []), 1):
            val = item.get("value") if isinstance(item, dict) else str(item)
            if val:
                lines.append(f"  --dtx-color-{bucket}-{idx}: {val};")
    for idx, item in enumerate(doc.get("typography", {}).get("family", []), 1):
        val = item.get("value") if isinstance(item, dict) else str(item)
        if val:
            lines.append(f"  --dtx-font-family-{idx}: {val};")
    for idx, item in enumerate(doc.get("typography", {}).get("size", []), 1):
        val = item.get("value") if isinstance(item, dict) else str(item)
        if val:
            lines.append(f"  --dtx-font-size-{idx}: {val};")
    for idx, item in enumerate(doc.get("spacing", []), 1):
        val = item.get("value") if isinstance(item, dict) else str(item)
        if val:
            lines.append(f"  --dtx-space-{idx}: {val};")
    for idx, item in enumerate(doc.get("radius", []), 1):
        val = item.get("value") if isinstance(item, dict) else str(item)
        if val:
            lines.append(f"  --dtx-radius-{idx}: {val};")
    for idx, item in enumerate(doc.get("shadow", []), 1):
        val = item.get("value") if isinstance(item, dict) else str(item)
        if val:
            lines.append(f"  --dtx-shadow-{idx}: {val};")
    lines.append("}")
    return "\n".join(lines) + "\n"
