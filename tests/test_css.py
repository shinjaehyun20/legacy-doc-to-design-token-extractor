import pytest

from dtx.css import extract_css
from dtx.css_values import normalize_color
from dtx.loader import load_page


def analyze(tmp_path, style, body, width=1280):
    filename = tmp_path / 'document.html'
    filename.write_text(f'<html><head><link rel="stylesheet" href="input.css"></head><body>{body}</body></html>')
    (tmp_path / 'input.css').write_text(style)
    return extract_css(load_page(filename.as_uri()), viewport_width=width)


def values(group):
    return [token['value'] for token in group]


@pytest.mark.parametrize(('value', 'hex_color'), [
    ('rgb(17, 34, 51)', '#112233'), ('#123f', '#112233'), ('#3698', '#33669988'),
    ('rgba(17,34,51,.5)', '#11223380'), ('rgb(0 50% 255 / 25%)', '#0080FF40'),
    ('hsl(120deg 100% 50%)', '#00FF00'), ('transparent', '#00000000'),
    ('rgb(40%,2,10)', None), ('hsl(1e999deg 100% 50%)', None), ('currentcolor', None),
])
def test_normalize_color(value, hex_color):
    assert normalize_color(value) == hex_color


def test_matched_winners_and_frequency(tmp_path):
    css = '''.btn, .unused-danger { background-color: #345; padding: 4px 8px; height: 40px }
        .missing { color: red }
        #a { background-color: #678 !important; padding-left: 10px }
        .btn:hover, .btn::after { padding: 100px }
        .hidden { display: none }'''
    body = '''<button class="btn" id="a" style="background-color: purple">a</button>
        <button class="btn">b</button><button class="btn">c</button>
        <div class="hidden"><button class="btn">d</button></div>'''
    result = analyze(tmp_path, css, body)
    assert {x['value']: x['frequency'] for x in result['color']['accent']} == {'#334455': 2, '#667788': 1}
    assert result['color']['semantic'] == []
    button = result['component']['button']
    assert button['height'][0]['frequency'] == 3
    assert values(button['padding-left']) == ['8px', '10px']
    assert button['height'][0]['source'][0]['file'] == 'input.css'
    assert button['height'][0]['source'][0]['line'] == 1


def test_media_variables_fonts_and_geometry(tmp_path):
    css = '''body { --base: #259; --brand: var(--base); --space: 3px 5px; }
        section { --base: red } /* outer --brand was computed at its declaring element */
        .card { color: var(--brand); padding: var(--space); border-radius: 3px / 5px;
                font: italic 700 13px/1.5 "Old Font", sans-serif; }
        @media screen and (min-width: 700px) { .card { font-size: 20px } }
        @media print { .card { color: green } }
        @media (max-width: 900px) { .missing { font-size: 50px } }'''
    body = '<section><div class="card">text</div></section>'
    narrow = analyze(tmp_path, css, body, width=500)
    assert values(narrow['color']['primary']) == ['#225599']
    assert narrow['color']['primary'][0]['source'][0]['variables'] == [
        'input.css:1 body --base', 'input.css:1 body --brand']
    assert values(narrow['breakpoint']) == ['700px']
    assert values(narrow['radius']) == ['3px 5px']
    assert values(narrow['spacing']) == ['3px', '5px']
    assert values(narrow['typography']['weight']) == ['700']
    assert values(narrow['typography']['family']) == ['"Old Font", sans-serif']
    assert values(narrow['typography']['size']) == ['13px']
    assert values(narrow['typography']['line_height']) == ['1.5']
    wide = analyze(tmp_path, css, body, width=900)
    assert values(wide['typography']['size']) == ['20px']
    assert wide['viewport_width'] == 900
    assert wide['typography']['size'][0]['source'][0]['media'] == 'screen and (min-width: 700px)'


def test_css_error_recovers_independent_declarations_and_inline_style(tmp_path):
    css = '''p..broken { color: orange }
        p { bad-prop ! 3; color: rgb(40, 80, 120); padding: 4px }
        h1 { font-size: 28px }'''
    result = analyze(tmp_path, css, '<h1>Title</h1><p style="font-size: 12px">Body</p>')
    assert values(result['typography']['size']) == ['12px', '28px']
    token = result['color']['accent'][0]
    assert token['value'] == '#285078'
    assert token['source'][0]['line'] == 2 and token['source'][0]['parser'] == 'fallback'
    assert result['warnings']


def test_invalid_shadow_and_cyclic_vars(tmp_path):
    css = '''p { --a:var(--b, red); --b:var(--a, green); color:var(--a, blue);
                  box-shadow: abc banana; font-family: 12px; font-size: LARGE; font-weight:BOLD }
             h1 { box-shadow: inset 0 2px 4px rgb(0 0 0 / .4) }'''
    result = analyze(tmp_path, css, '<p>Body</p><h1>Title</h1>')
    assert values(result['color']['accent']) == ['#0000FF']
    assert values(result['shadow']) == ['inset 0 2px 4px rgb(0 0 0 / .4)']
    assert result['typography']['family'] == []
    assert values(result['typography']['weight']) == ['bold']
    assert values(result['typography']['size']) == ['large']


def test_relative_media_threshold_preserves_units(tmp_path):
    result = analyze(tmp_path, '@media(min-width:48em){button{height:72px}}', '<button>OK</button>')
    assert values(result['breakpoint']) == ['48em']
    assert result['breakpoint'][0]['source'][0]['property'] == 'min-width'
    assert result['component'] == {}
    assert any('48em' in warning for warning in result['warnings'])


def test_variable_substitution_preserves_component_token_boundaries(tmp_path):
    css = 'button { --n:8; padding:4px; padding:var(--n)px; height:calc(var(--n) * 1px) }'
    result = analyze(tmp_path, css, '<button>OK</button>')
    assert result['spacing'] == []
    assert result['component'] == {}
