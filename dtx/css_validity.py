"""Reject malformed literal design declarations before they displace a valid rule."""

from collections import Counter
from functools import lru_cache
import re

from .css_values import (
    CORNERS, FONT_KEYWORDS, NUMBER, SIDES, length, normalize_color, parts,
    valid_family, valid_shadow,
)


CSS_WIDE = {"inherit", "initial", "revert", "revert-layer", "unset"}
SYSTEM_COLORS = set("""
    accentcolor accentcolortext activetext buttonborder buttonface buttontext canvas
    canvastext field fieldtext graytext highlight highlighttext linktext mark marktext
    selecteditem selecteditemtext visitedtext activeborder activecaption appworkspace
    background buttonhighlight buttonshadow captiontext inactiveborder inactivecaption
    inactivecaptiontext infobackground infotext menu menutext scrollbar threeddarkshadow
    threedface threedhighlight threedlightshadow threedshadow window windowframe windowtext
    currentcolor
""".split())
COLOR_FUNCTION = re.compile(r"(?:hwb|lab|lch|oklab|oklch|color|color-mix|light-dark|contrast-color)\(")
MATH_FUNCTION = re.compile(r"(?:calc|min|max|clamp|round|mod|rem|hypot|abs|sign|env|attr|anchor-size)\(")
ADDITIONAL_LENGTH = re.compile(rf"({NUMBER})(?:r?(?:cap|ch|ex|ic|lh)|(?:[sld]?v|cq)(?:w|h|i|b|min|max))")
BORDER_STYLES = set("none hidden dotted dashed solid double groove ridge inset outset".split())
BACKGROUND_WORDS = set("""
    none left center right top bottom x-start x-end y-start y-end fixed local scroll
    repeat-x repeat-y repeat space round no-repeat border-box padding-box content-box
    text cover contain auto
""".split())
IMAGE_FUNCTION = re.compile(r"(?:url|image|(?:-webkit-)?image-set|cross-fade|element|paint|(?:repeating-)?(?:linear|radial|conic)-gradient)\(")
COLOR_PROPS = {
    "color", "background-color", "outline-color", "text-decoration-color", "caret-color",
    *(f"border-{side}-color" for side in SIDES),
}
BORDER_PROPS = {"border", *(f"border-{side}" for side in SIDES)}
CORNER_PROPS = {f"border-{corner}-radius" for corner in CORNERS}
SPACE_PROPS = {
    "margin", "padding", "gap", "row-gap", "column-gap",
    *(f"{name}-{side}" for name in ("margin", "padding") for side in SIDES),
}
SIZE_PROPS = {f"{prefix}{axis}" for prefix in ("", "min-", "max-") for axis in ("width", "height")}
SYSTEM_FONTS = {"caption", "icon", "menu", "message-box", "small-caption", "status-bar"}
FONT_WIDTHS = set("ultra-condensed extra-condensed condensed semi-condensed semi-expanded expanded extra-expanded ultra-expanded".split())


def _color(part):
    return (
        normalize_color(part) is not None or part in SYSTEM_COLORS
        or COLOR_FUNCTION.match(part) or part.startswith("-webkit-")
        or (part.startswith(("rgb(", "rgba(", "hsl(", "hsla("))
            and ("from " in part or "none" in part or MATH_FUNCTION.search(part)))
    )


def _length(part, *, negative=False):
    if MATH_FUNCTION.match(part) or length(part, negative=negative) is not None:
        return True
    match = ADDITIONAL_LENGTH.fullmatch(part)
    return match is not None and (negative or float(match[1]) >= 0)


def _number(part, minimum, maximum=float("inf")):
    return bool(re.fullmatch(NUMBER, part)) and minimum <= float(part) <= maximum


def _font(value):
    if value in SYSTEM_FONTS or value.startswith(("-moz-", "-webkit-")):
        return True
    values = parts(value)
    index = next((i for i, part in enumerate(values) if part in FONT_KEYWORDS or _length(part)), None)
    if index is None:
        return False
    options = Counter()
    for i, part in enumerate(values[:index]):
        if part in {"italic", "oblique"}:
            options["style"] += 1
        elif i and values[i-1] == "oblique" and re.fullmatch(rf"{NUMBER}(?:deg|rad|grad|turn)", part):
            continue
        elif part == "small-caps":
            options["variant"] += 1
        elif part in FONT_WIDTHS:
            options["width"] += 1
        elif part in {"bold", "bolder", "lighter"} or _number(part, 1, 1000):
            options["weight"] += 1
        elif part == "normal":
            options["normal"] += 1
        else:
            return False
    if sum(options.values()) > 4 or any(n > 1 for kind, n in options.items() if kind != "normal"):
        return False
    tail = values[index + 1:]
    if tail[:1] == ["/"]:
        if len(tail) < 3 or not valid_declaration("line-height", tail[1]):
            return False
        tail = tail[2:]
    return bool(tail) and valid_family(" ".join(tail))


def _border(values):
    seen = set()
    for part in values:
        if part in BORDER_STYLES:
            group = "style"
        elif part in {"thin", "medium", "thick"} or (_length(part) and not part.endswith("%")):
            group = "width"
        elif _color(part):
            group = "color"
        else:
            return False
        if group in seen:
            return False
        seen.add(group)
    return bool(seen)


def _background(values):
    # The solid color may only occur once, in the final background layer.
    colored = False
    has_layer = False
    for part in values:
        if part == ",":
            if colored or not has_layer:
                return False
            has_layer = False
            continue
        if _color(part):
            if colored:
                return False
            colored = True
        elif not (part in BACKGROUND_WORDS or part == "/" or IMAGE_FUNCTION.match(part)
                  or _length(part, negative=True)):
            return False
        has_layer = True
    return has_layer


@lru_cache(maxsize=4096)
def valid_declaration(prop, value):
    """Validate supported literal shapes while retaining unresolved valid overrides.

    Relative units, CSS math and system colors can win the cascade even when they
    have no extractable absolute value. Variable substitution is checked again
    by the caller after the winning declaration has been selected.
    """
    value = value.strip().lower()
    if prop.startswith("--") or value in CSS_WIDE or "var(" in value:
        return True
    if prop in COLOR_PROPS:
        return bool(_color(value) or value == "auto" and prop == "caret-color")
    if prop in {"fill", "stroke"}:
        return bool(_color(value) or value in {"none", "context-fill", "context-stroke"} or value.startswith("url("))
    if prop == "border-color":
        values = parts(value)
        return 1 <= len(values) <= 4 and all(map(_color, values))
    if prop in {"box-shadow", "text-shadow"}:
        return value == "none" or valid_shadow(value, prop) or bool(
            MATH_FUNCTION.search(value) or COLOR_FUNCTION.search(value)
        )
    if prop == "font-family":
        return valid_family(value)
    if prop == "font":
        return _font(value)
    if prop == "font-size":
        return value in FONT_KEYWORDS or _length(value)
    if prop == "font-weight":
        return (value in {"normal", "bold", "bolder", "lighter"}
                or _number(value, 1, 1000) or bool(MATH_FUNCTION.match(value)))
    if prop == "line-height":
        return value == "normal" or _length(value) or _number(value, 0)
    if prop == "background":
        return _background(parts(value))
    if prop in BORDER_PROPS:
        return _border(parts(value))
    if prop in SIZE_PROPS:
        return (_length(value) or value in {"min-content", "max-content", "fit-content", "stretch"}
                or value.startswith(("fit-content(", "calc-size(", "-webkit-", "-moz-"))
                or value == ("none" if prop.startswith("max-") else "auto"))
    if prop == "border-radius":
        axes = [[]]
        for part in parts(value):
            if part == "/":
                axes.append([])
            else:
                axes[-1].append(part)
        return len(axes) <= 2 and all(1 <= len(axis) <= 4 and all(map(_length, axis)) for axis in axes)
    if prop in CORNER_PROPS:
        values = parts(value)
        return 1 <= len(values) <= 2 and all(map(_length, values))
    if prop in SPACE_PROPS:
        values = parts(value)
        maximum = {"padding": 4, "margin": 4, "gap": 2}.get(prop, 1)
        margin = prop.startswith("margin")
        return 1 <= len(values) <= maximum and all(
            _length(part, negative=margin) or (margin and part == "auto")
            or (prop.endswith("gap") and part == "normal") for part in values
        )
    return True
