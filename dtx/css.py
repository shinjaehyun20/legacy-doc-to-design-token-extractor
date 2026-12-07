"""정적 DOM과 캐스케이드에서 출처를 확인할 수 있는 CSS 관측값을 모은다."""

from copy import copy
from dataclasses import dataclass
from functools import lru_cache
import re

import cssselect2
import tinycss2

from .css_values import (
    FONT_KEYWORDS, NUMBER, color_role, css_text, expanded, gradient_colors,
    length, longhands, normalize_color, parts, valid_family, valid_shadow,
)
from .css_validity import CSS_WIDE, valid_declaration
from .model import Collector


WIDTH = re.compile(rf'\(\s*(min-width|max-width|width)\s*:\s*({NUMBER})([a-z]+)\s*\)', re.I)
NONVISUAL = {'head', 'style', 'script', 'template', 'noscript', 'meta', 'link', 'title'}
DIMENSIONS = {'height', 'width', 'min-height', 'min-width', 'max-height', 'max-width'}


@dataclass(frozen=True)
class Condition:
    text: str
    location: str
    line: int


@dataclass
class Declaration:
    name: str
    value: str
    important: bool
    source: dict


@dataclass
class Rule:
    declarations: list
    media: tuple
    active: bool


def _media_matches(query, width):
    """Handle screen/all and conjunctions of explicit px widths. None means unknown."""
    unknown = False
    for option in query.lower().split(','):
        tests = re.split(r'\s+and\s+', option.strip().removeprefix('only '))
        result = True
        for test in tests:
            if test in ('screen', 'all'):
                continue
            if test in ('print', 'speech'):
                result = False
                break
            match = WIDTH.fullmatch(test)
            if not match or match[3].lower() != 'px':
                unknown = True
                result = False
                break
            limit = float(match[2])
            result = {'min-width': width >= limit, 'max-width': width <= limit, 'width': width == limit}[match[1]]
            if not result:
                break
        if result:
            return True
    return None if unknown else False


def _declarations(content, location, selector, offset, media, warnings):
    items = tinycss2.parse_declaration_list(content, skip_comments=True, skip_whitespace=True)
    errors = [item for item in items if item.type == 'error']
    # Recover the parser's valid sibling declarations. This also applies to inline style.
    if errors:
        line = errors[0].source_line + offset
        warnings.append(f'{location}:{line} {selector} 선언 구문 오류. 같은 블록의 해석 가능한 선언만 복구했습니다.')
    result = []
    for declaration in items:
        if declaration.type != 'declaration':
            continue
        name = declaration.name if declaration.name.startswith('--') else declaration.lower_name
        source = {'kind': 'css', 'file': location, 'line': declaration.source_line + offset,
                  'selector': selector, 'property': name}
        if media:
            source['media'] = ' / '.join(m.text for m in media)
        if errors:
            source['parser'] = 'fallback'
        value = css_text(declaration.value)
        if value and valid_declaration(name, value):
            result.append(Declaration(name, value, declaration.important, source))
        elif value:
            warnings.append(f"{location}:{source['line']} {name}의 유효하지 않은 값을 건너뛰었습니다.")
    return result


def _add_rules(matcher, items, sheet, media, width, warnings):
    for rule in items:
        line = rule.source_line + sheet.line_offset
        if rule.type == 'error':
            warnings.append(f'{sheet.location}:{line} CSS 규칙 구문 오류. 나머지 규칙과 인라인 스타일을 분석했습니다.')
            continue
        if rule.type == 'at-rule':
            if rule.lower_at_keyword == 'media' and rule.content is not None:
                cond = Condition(css_text(rule.prelude), sheet.location, line)
                children = tinycss2.parse_rule_list(rule.content, skip_whitespace=True, skip_comments=True)
                _add_rules(matcher, children, sheet, (*media, cond), width, warnings)
            elif rule.content is not None and rule.lower_at_keyword not in ('font-face', 'keyframes', '-webkit-keyframes', 'page'):
                warnings.append(f'{sheet.location}:{line} @{rule.lower_at_keyword} 블록은 정적 분석 범위 밖입니다.')
            continue
        if rule.type != 'qualified-rule':
            continue
        selector = css_text(rule.prelude)
        try:
            compiled = cssselect2.compile_selector_list(rule.prelude)
        except (cssselect2.SelectorError, TypeError, ValueError, NotImplementedError):
            warnings.append(f'{sheet.location}:{line} 선택자 {selector} 해석 실패. 다른 규칙과 인라인 스타일을 분석했습니다.')
            continue
        matches = [_media_matches(m.text, width) for m in media]
        for condition, matched in zip(media, matches):
            if matched is None:
                warnings.append(f'{condition.location}:{condition.line} 미디어 조건 {condition.text} 평가를 생략했습니다.')
        decls = _declarations(rule.content, sheet.location, selector, sheet.line_offset, media, warnings)
        entry = Rule(decls, media, all(matches))
        for compiled_selector in compiled:
            if not compiled_selector.never_matches and not compiled_selector.pseudo_element:
                matcher.add_selector(compiled_selector, entry)


@lru_cache(maxsize=2048)
def _var_tokens(text):
    return tinycss2.parse_component_value_list(text, skip_comments=True)


class _Unresolved(ValueError):
    pass


def _substitute(tokens, lookup, evidence, depth=0):
    if depth > 48:
        raise _Unresolved
    output = []
    size = 0
    for token in tokens:
        if token.type == 'function' and token.lower_name == 'var':
            args = token.arguments
            split = next((i for i, t in enumerate(args) if t.type == 'literal' and t.value == ','), len(args))
            name = css_text(args[:split])
            try:
                replacement, trace = lookup(name)
                evidence.update(trace)
            except (KeyError, _Unresolved):
                if split == len(args):
                    raise _Unresolved from None
                replacement = _substitute(args[split + 1:], lookup, evidence, depth + 1)
            size += len(replacement)
            output.extend(_var_tokens(replacement))
        elif token.type == 'function' or hasattr(token, 'content'):
            attribute = 'arguments' if token.type == 'function' else 'content'
            replacement = _substitute(getattr(token, attribute), lookup, evidence, depth + 1)
            block = copy(token)
            setattr(block, attribute, _var_tokens(replacement))
            size += len(replacement) + 2
            output.append(block)
        else:
            size += len(token.serialize())
            output.append(token)
        if size > 65536:
            raise _Unresolved
    # CSS substitution splices tokens. Adjacent number + ident must not become a dimension.
    return css_text(output)


def _references(tokens):
    for token in tokens:
        if token.type == 'function':
            if token.lower_name == 'var':
                identifiers = (item for item in token.arguments if item.type != 'whitespace')
                first = next(identifiers, None)
                if first and first.type == 'ident':
                    yield first.value
            yield from _references(token.arguments)
        elif hasattr(token, 'content'):
            yield from _references(token.content)


def _invalid_variables(local):
    # A reference inside a fallback also creates an edge in the CSS variable graph.
    edges = {name: set(_references(_var_tokens(decl.value))) & local.keys()
             for name, decl in local.items() if 'var(' in decl.value.lower()}
    invalid = set()
    visited = set()
    active = []

    def visit(name):
        if name in active:
            invalid.update(active[active.index(name):])
            return
        if name in visited:
            return
        if len(active) > 48:
            invalid.add(name)
            return
        active.append(name)
        for dependency in sorted(edges.get(name, ())):
            visit(dependency)
        active.pop()
        visited.add(name)

    for name in edges:
        visit(name)
    return invalid


def _variables(winners, inherited):
    local = {name: decl for name, decl in winners.items() if name.startswith('--')}
    if not local:
        return inherited
    resolved = inherited.copy()
    for name in local:
        resolved.pop(name, None)
    pending = set()
    invalid = _invalid_variables(local)

    def resolve(name):
        if name in resolved:
            return resolved[name]
        if name not in local or name in invalid or name in pending or len(pending) > 48:
            raise _Unresolved
        pending.add(name)
        declaration = local[name]
        src = declaration.source
        evidence = {f"{src['file']}:{src['line']} {src['selector']} {name}"}
        try:
            if declaration.value in ('inherit', 'unset'):
                result = inherited[name]
            elif declaration.value in CSS_WIDE:
                raise _Unresolved
            else:
                value = _substitute(_var_tokens(declaration.value), resolve, evidence)
                result = (value, tuple(sorted(evidence)))
        except (KeyError, _Unresolved):
            invalid.add(name)
            raise _Unresolved from None
        finally:
            pending.remove(name)
        resolved[name] = result
        return result

    for name in local:
        try:
            resolve(name)
        except _Unresolved:
            pass
    return resolved


def _computed(winners, variables):
    computed = {}
    cache = {}
    for prop, decl in winners.items():
        if prop.startswith('--'):
            continue
        key = id(decl)
        if key not in cache:
            evidence = set()
            value = decl.value
            if 'var(' in value.lower():
                try:
                    value = _substitute(_var_tokens(value), variables.__getitem__, evidence)
                except _Unresolved:
                    value = ''
            values = expanded(decl.name, value) if value and valid_declaration(decl.name, value) else {}
            cache[key] = (values, evidence)
        values, evidence = cache[key]
        value = values.get(prop, '')
        if value and value.lower() not in CSS_WIDE:
            source = decl.source.copy()
            if 'var(' in decl.value.lower():
                source['expression'] = decl.value
            if evidence:
                source['variables'] = sorted(evidence)
            computed[prop] = (value, source)
    return computed


def _component(element):
    tag = element.local_name
    attrs = element.etree_element.attrib
    classes = set(attrs.get('class', '').lower().split())
    if tag == 'button' or attrs.get('role') == 'button' or classes & {'btn', 'button'}:
        return 'button'
    if tag == 'input' and attrs.get('type', '').lower() in {'button', 'submit', 'reset'}:
        return 'button'
    if tag in ('input', 'textarea', 'select'):
        return tag
    if 'card' in classes:
        return 'card'
    return None


def _observe(c, element, computed, width):
    node = element.etree_element
    component = _component(element)
    label = element.local_name
    if node.get('id'):
        label += '#' + node.get('id')
    if node.get('class'):
        label += '.' + '.'.join(node.get('class').split())
    for prop, (value, origin) in computed.items():
        source = {**origin, 'element': label}
        if origin.get('property') != prop:
            source['longhand'] = prop
        if 'media' in source:
            source['viewport_width'] = width
        confidence = 0.8 if source.get('parser') == 'fallback' else 0.96
        def add(path, observed):
            if observed:
                c.add(path, observed, source, confidence)

        colors = []
        if prop in ('color', 'fill', 'stroke', 'background-color', 'outline-color', 'text-decoration-color') or re.fullmatch(r'border-(top|right|bottom|left)-color', prop):
            colors = [normalize_color(value)]
        elif prop == 'background-image':
            colors = list(gradient_colors(value))
        elif prop in ('box-shadow', 'text-shadow') and valid_shadow(value, prop):
            add('shadow', value)
            colors = [normalize_color(p) for p in parts(value)]
        for color in filter(None, colors):
            names = [trace.rsplit(' ', 1)[-1] for trace in source.get('variables', [])]
            context = ' '.join([label, *names])
            role = color_role(color, context)
            c.add('color.' + role, color, source, min(confidence, 0.85))

        keyword = value.lower()
        if prop == 'font-family' and valid_family(value):
            add('typography.family', value)
        elif prop == 'font-size':
            add('typography.size', length(value) or (keyword if keyword in FONT_KEYWORDS else None))
        elif prop == 'font-weight':
            if keyword in ('normal', 'bold', 'bolder', 'lighter') or (re.fullmatch(NUMBER, value) and 1 <= float(value) <= 1000):
                add('typography.weight', keyword)
        elif prop == 'line-height':
            if keyword == 'normal' or length(value) or (re.fullmatch(NUMBER, value) and float(value) >= 0):
                add('typography.line_height', keyword)
        elif prop.startswith(('padding-', 'margin-')) or prop in ('column-gap', 'row-gap'):
            observed = length(value, negative=prop.startswith('margin-'))
            add('spacing', observed)
            if component and prop.startswith('padding-'):
                add(f'component.{component}.{prop}', observed)
        elif prop.startswith('border-') and prop.endswith('-radius'):
            radii = [length(v) for v in parts(value)]
            if 1 <= len(radii) <= 2 and all(radii):
                add('radius', ' '.join(radii))
        elif component and prop in DIMENSIONS:
            add(f'component.{component}.{prop}', length(value))


def _cascade(winners, declarations):
    for decl in declarations:
        for prop in longhands(decl.name):
            old = winners.get(prop)
            if old is None or decl.important or not old.important:
                winners[prop] = decl


def extract_css(page, *, viewport_width=1280):
    if viewport_width <= 0:
        raise ValueError('뷰포트 너비는 양수여야 합니다.')
    c = Collector('url', page.location, viewport_width=viewport_width)
    c.warnings.extend(page.warnings)
    matcher = cssselect2.Matcher()
    for sheet in page.stylesheets:
        external_media = tuple(Condition(query, file, line) for query, (file, line) in
                               zip(sheet.media, sheet.media_sources))
        rules = tinycss2.parse_stylesheet(sheet.text, skip_comments=True, skip_whitespace=True)
        _add_rules(matcher, rules, sheet, external_media, viewport_width, c.warnings)
    root = cssselect2.ElementWrapper.from_html_root(page.root)
    states = {}
    breakpoints = set()
    for element in root.iter_subtree():
        node = element.etree_element
        inherited, suppressed, visibility = states.get(element.parent, ({}, False, 'visible'))
        suppressed = suppressed or element.local_name in NONVISUAL or 'hidden' in node.attrib or (
            element.local_name == 'input' and node.get('type', '').lower() == 'hidden')
        if suppressed:
            states[element] = (inherited, True, visibility)
            continue
        winners = {}
        for _, _, _, rule in matcher.match(element):
            for cond in rule.media:
                for match in WIDTH.finditer(cond.text):
                    threshold = length(match[2] + match[3])
                    if threshold is not None:
                        breakpoints.add((cond, match[1].lower(), threshold))
            if rule.active:
                _cascade(winners, rule.declarations)
        if node.get('style'):
            line = page.inline_style_lines.get(node, node.sourceline or 1)
            inline = _declarations(node.get('style'), page.location, '[style]', line - 1, (), c.warnings)
            _cascade(winners, inline)
        variables = _variables(winners, inherited)
        computed = _computed(winners, variables)
        visibility = computed.get('visibility', (visibility,))[0].lower()
        suppressed = computed.get('display', ('',))[0].lower() == 'none'
        states[element] = variables, suppressed, visibility
        if not suppressed and visibility not in ('hidden', 'collapse'):
            _observe(c, element, computed, viewport_width)
    for cond, feature, value in sorted(breakpoints, key=lambda row: (row[0].location, row[0].line, row[0].text, *row[1:])):
        c.add('breakpoint', value, {'kind': 'css', 'file': cond.location, 'line': cond.line,
              'selector': '@media ' + cond.text, 'property': feature}, 0.96)
    return c.finish()
