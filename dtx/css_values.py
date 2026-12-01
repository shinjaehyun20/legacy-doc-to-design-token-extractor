"""Select observed design values from tokenized static CSS declarations."""

from functools import lru_cache
import colorsys
import math
import re

import tinycss2
from tinycss2.color3 import parse_color


NUMBER = r"[+-]?(?:\d*\.\d+|\d+)(?:[eE][+-]?\d+)?"
LENGTH = re.compile(rf"({NUMBER})(px|r?em|ex|ch|cm|mm|in|pt|pc|q|vw|vh|vmin|vmax|%|dvh|svh|lvh)?$", re.I)
SIDES = ('top', 'right', 'bottom', 'left')
CORNERS = ('top-left', 'top-right', 'bottom-right', 'bottom-left')
FONT_KEYWORDS = {'xx-small', 'x-small', 'small', 'medium', 'large', 'x-large', 'xx-large', 'xxx-large', 'smaller', 'larger'}


def css_text(tokens):
    return tinycss2.serialize(tokens).strip()


def _channel(value, scale):
    unit = 100 if value.endswith('%') else scale
    result = float(value.removesuffix('%')) / unit
    if not math.isfinite(result):
        raise ValueError(value)
    return min(1., max(0., result))


def _functional_color(text):
    match = re.fullmatch(r'(rgba?|hsla?)\(([^()]*)\)', text.lower())
    if not match:
        return None
    kind, args = match.groups()
    if ',' in args:
        parts = [v.strip() for v in args.split(',')]
        channels, alpha = parts[:3], parts[3:]
        if kind.startswith('rgb') and len({v.endswith('%') for v in channels}) > 1:
            return None
    else:
        parts = args.split('/')
        channels, alpha = parts[0].split(), [v.strip() for v in parts[1:]]
    if len(channels) != 3 or len(alpha) > 1:
        return None
    try:
        if kind.startswith('rgb'):
            rgb = [_channel(v, 255) for v in channels]
        else:
            hue = re.fullmatch(rf'({NUMBER})(deg|turn|rad|grad)?', channels[0])
            if not hue or not all(v.endswith('%') for v in channels[1:]):
                return None
            turn = {None: 360, 'deg': 360, 'turn': 1, 'rad': 2*math.pi, 'grad': 400}[hue[2]]
            if not math.isfinite(float(hue[1])):
                return None
            rgb = colorsys.hls_to_rgb((float(hue[1]) / turn) % 1, _channel(channels[2], 1), _channel(channels[1], 1))
        return (*rgb, _channel(alpha[0], 1) if alpha else 1.)
    except (ValueError, OverflowError):
        return None


@lru_cache(maxsize=2048)
def normalize_color(text):
    """Return straight-alpha sRGB #RRGGBB[AA]; keep even fully transparent colors."""
    text = text.strip().lower()
    if text == 'rebeccapurple':
        return '#663399'
    if re.fullmatch(r'#[a-f0-9]{3,4}|#[a-f0-9]{6}|#[a-f0-9]{8}', text):
        digits = text[1:].upper()
        if len(digits) <= 4:
            digits = ''.join(ch * 2 for ch in digits)
        return '#' + (digits[:6] if len(digits) == 8 and digits.endswith('FF') else digits)
    if text.startswith(('rgb(', 'rgba(', 'hsl(', 'hsla(')):
        rgba = _functional_color(text)
    else:
        rgba = parse_color(text)
    if rgba is None or isinstance(rgba, str):
        return None
    digits = [f'{math.floor(min(1, max(0, v)) * 255 + 0.5):02X}' for v in rgba]
    return '#' + ''.join(digits[:3] if digits[3] == 'FF' else digits)


def length(text, *, negative=False):
    match = LENGTH.fullmatch(text)
    if not match:
        return None
    number, unit = match.groups()
    value = float(number)
    if not math.isfinite(value) or (not negative and value < 0) or (value != 0 and not unit):
        return None
    if value == 0:
        return '0px'
    return f'{number.lstrip("+")}{unit.lower()}'


def parts(value):
    # A function or quoted family name remains a single component.
    return [token.serialize() for token in tinycss2.parse_component_value_list(value, skip_comments=True)
            if token.type != 'whitespace']


def _four(values):
    if len(values) == 1:
        return values * 4
    if len(values) == 2:
        return values * 2
    if len(values) == 3:
        return [*values, values[1]]
    return values if len(values) == 4 else []


def longhands(prop):
    if prop in ('padding', 'margin', 'border-color'):
        return tuple(f'border-{s}-color' if prop == 'border-color' else f'{prop}-{s}' for s in SIDES)
    if prop == 'border':
        return tuple(f'border-{s}-color' for s in SIDES)
    if prop in {f'border-{s}' for s in SIDES}:
        return (f'{prop}-color',)
    if prop == 'background':
        return ('background-color', 'background-image')
    if prop == 'border-radius':
        return tuple(f'border-{corner}-radius' for corner in CORNERS)
    if prop == 'font':
        return ('font-weight', 'font-size', 'line-height', 'font-family')
    if prop == 'gap':
        return ('row-gap', 'column-gap')
    return (prop,)


def _font_values(values):
    # CSS size is mandatory in the font shorthand, and precedes the family list.
    index = next((i for i, v in enumerate(values) if length(v) or v.lower() in FONT_KEYWORDS), None)
    if index is None or index + 1 >= len(values):
        return {}
    # A unitless zero preceding a size can be the actual size, and it is observed as such.
    weight = next((v for v in values[:index] if v.lower() in ('bold', 'bolder', 'lighter')
                   or re.fullmatch(r'\d+(?:\.\d+)?', v)), '')
    if not weight and any(v.lower() == 'normal' for v in values[:index]):
        weight = 'normal'
    tail = values[index + 1:]
    leading = ''
    if tail[:1] == ['/'] and len(tail) >= 3:
        leading, tail = tail[1], tail[2:]
    return {'font-size': values[index], 'font-family': ' '.join(tail).replace(' ,', ','),
            'line-height': leading, 'font-weight': weight}


def expanded(prop, value):
    """Expand shorthand after substitution so overrides can compete per longhand."""
    names = longhands(prop)
    if names == (prop,):
        return {prop: value}
    values = parts(value)
    if prop in ('padding', 'margin', 'border-color'):
        return dict(zip(names, _four(values)))
    if prop == 'gap':
        return dict(zip(names, values * 2 if len(values) == 1 else values)) if len(values) <= 2 else {}
    if prop == 'font':
        return _font_values(values)
    if prop == 'border-radius':
        if '/' not in values:
            return dict(zip(names, _four(values)))
        cut = values.index('/')
        return {name: f'{x} {y}' for name, x, y in zip(names, _four(values[:cut]), _four(values[cut+1:]))}
    if prop == 'background':
        color = next((v for v in reversed(values) if normalize_color(v)), '')
        gradients = ' '.join(v for v in values if 'gradient(' in v.lower())
        return {'background-color': color, 'background-image': gradients}
    color = next((v for v in values if normalize_color(v)), '')
    return dict.fromkeys(names, color)


def gradient_colors(value):
    for token in tinycss2.parse_component_value_list(value):
        if token.type == 'function' and token.lower_name.endswith('gradient'):
            for stop in token.arguments:
                color = normalize_color(stop.serialize())
                if color:
                    yield color


def color_role(color, context):
    channels = [int(color[i:i+2], 16) for i in (1, 3, 5)]
    if max(channels) - min(channels) <= 16:
        return 'neutral'
    words = set(re.findall(r'[a-z]+', context.lower()))
    if words & {'danger', 'error', 'success', 'warning', 'alert', 'info', 'invalid', 'positive', 'negative'}:
        return 'semantic'
    if words & {'primary', 'brand'}:
        return 'primary'
    return 'accent'


def _comma_groups(value):
    group = []
    for token in tinycss2.parse_component_value_list(value, skip_comments=True):
        if token.type == 'literal' and token.value == ',':
            yield group
            group = []
        elif token.type != 'whitespace':
            group.append(token)
    yield group


def valid_family(value):
    return all(group and (all(t.type == 'ident' for t in group)
                          or (len(group) == 1 and group[0].type == 'string'))
               for group in _comma_groups(value))


def valid_shadow(value, prop):
    for group in _comma_groups(value):
        dimensions = []
        color = inset = False
        for token in group:
            part = token.serialize()
            if length(part, negative=True) and not part.endswith('%'):
                dimensions.append(part)
            elif not color and (normalize_color(part) or part.lower() == 'currentcolor'):
                color = True
            elif prop == 'box-shadow' and not inset and part.lower() == 'inset':
                inset = True
            else:
                return False
        if not (2 <= len(dimensions) <= (4 if prop == 'box-shadow' else 3)):
            return False
        if len(dimensions) >= 3 and float(LENGTH.fullmatch(dimensions[2])[1]) < 0:
            return False
    return True
