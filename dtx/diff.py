"""Compare observed tokens by category and value, independently of report order."""

import json
from collections import Counter


TOKEN_GROUPS = (
    "color", "typography", "spacing", "radius", "shadow", "breakpoint",
    "component", "contrast",
)


def _index(document: dict) -> dict:
    """Index each scale by its full path, including component type and property."""
    result = {}

    def collect(path, node):
        if isinstance(node, list):
            result[path] = {token["value"]: token for token in node}
        else:
            for name, child in node.items():
                collect((*path, name), child)

    for group in TOKEN_GROUPS:
        collect((group,), document[group])
    return result


def _source_counts(token: dict) -> Counter:
    # Sorting keys ignores serialization order while preserving coordinates in boxes.
    return Counter(
        json.dumps(source, sort_keys=True, ensure_ascii=False)
        for source in token["source"]
    )


def _changes(old: dict, new: dict) -> list[str]:
    details = []
    for key, label in (("frequency", "빈도"), ("confidence", "신뢰도")):
        if old[key] != new[key]:
            details.append(f"{label} {old[key]} → {new[key]}")

    previous, current = _source_counts(old), _source_counts(new)
    for label, difference in (("출처 삭제", previous - current),
                              ("출처 추가", current - previous)):
        for source, count in sorted(difference.items()):
            suffix = f" × {count}" if count > 1 else ""
            details.append(f"{label} {source}{suffix}")
    return details


def render_diff(before: dict, after: dict) -> str:
    """Render a Korean text diff of two schema-validated token documents."""
    previous, current = _index(before), _index(after)
    sections = []
    for path in sorted(previous.keys() | current.keys()):
        old, new = previous.get(path, {}), current.get(path, {})
        lines = []
        for value in sorted(old.keys() | new.keys()):
            if value in old and value in new:
                details = _changes(old[value], new[value])
                if details:
                    lines.append(f"  변경 {value}")
                    lines.extend(f"    {detail}" for detail in details)
            else:
                label, token = ("추가", new[value]) if value in new else ("삭제", old[value])
                lines.append(
                    f"  {label} {value} (빈도 {token['frequency']}, 신뢰도 {token['confidence']})"
                )
        if lines:
            sections.append("\n".join([".".join(path), *lines]))

    result = "\n\n".join(sections) or "토큰 차이가 없습니다."
    if before["mode"] != after["mode"]:
        result = "입력 모드가 서로 달라 사용 빈도의 측정 단위가 다릅니다.\n\n" + result
    return result
