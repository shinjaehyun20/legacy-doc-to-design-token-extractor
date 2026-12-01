from email.message import Message
from io import BytesIO
from pathlib import Path

import pytest

from dtx import loader


FIXTURES = Path(__file__).parent / "fixtures"


def deny_network(*args, **kwargs):
    pytest.fail("오프라인 입력이 네트워크를 열었습니다.")


def test_fixture_source_order_and_korean(monkeypatch):
    monkeypatch.setattr(loader, "build_opener", deny_network)
    page = loader.load_page((FIXTURES / "index.html").as_uri())
    assert [sheet.location for sheet in page.stylesheets] == [
        "css/base.css", "css/legacy.css", "css/controls.css", "index.html",
    ]
    assert page.root.xpath("//title/text()") == ["기록 열람실"]
    assert page.warnings == []
    style = page.root.find(".//style")
    assert page.stylesheets[-1].line_offset == style.sourceline - 1


def test_offline_blocks_root_link_and_import_before_open(tmp_path, monkeypatch):
    monkeypatch.setattr(loader, "build_opener", deny_network)
    with pytest.raises(ValueError, match="--live"):
        loader.load_page("https://example.com/page.html")
    entry = tmp_path / "page.html"
    entry.write_text(
        '<link rel="stylesheet" href="//example.com/site.css">'
        '<style>@import "https://example.org/theme.css"; p { color: red }</style>'
    )
    page = loader.load_page(entry)
    assert [sheet.location for sheet in page.stylesheets] == ["page.html"]
    assert len(page.warnings) == 2
    assert all("--live" in w for w in page.warnings)


def test_shared_external_budget_and_cycles(tmp_path):
    entry = tmp_path / "index.html"
    entry.write_text('<link rel="stylesheet" href="a.css"><link rel="stylesheet" href="b.css"><style>b{}</style>')
    (tmp_path / "a.css").write_text('@import "a.css"; @import "c.css";')
    (tmp_path / "b.css").write_text("b{}")
    (tmp_path / "c.css").write_text("c{}")
    page = loader.load_page(entry, max_stylesheets=2)
    assert [s.location for s in page.stylesheets] == ["c.css", "a.css", "index.html"]
    assert any("순환" in w for w in page.warnings)
    assert any("제한" in w for w in page.warnings)
    assert len(loader.load_page(entry, max_stylesheets=0).stylesheets) == 1
    with pytest.raises(ValueError, match="0 이상"):
        loader.load_page(entry, max_stylesheets=-1)


def test_link_and_import_media_keep_source_coordinates(tmp_path):
    entry = tmp_path / "page.html"
    entry.write_text('\n<link rel="stylesheet" media="screen" href="base.css">')
    (tmp_path / "base.css").write_text('\n@import url("wide.css") (min-width: 60em);\np {color:black}')
    (tmp_path / "wide.css").write_text("p {color:gray}")
    page = loader.load_page(entry)
    child, parent = page.stylesheets
    assert child.media == ("screen", "(min-width: 60em)")
    assert child.media_sources == (("page.html", 2), ("base.css", 2))
    assert parent.media == ("screen",)


def test_uri_escaping_cache_queries_and_disabled_links(tmp_path):
    (tmp_path / "css").mkdir()
    sheet = tmp_path / "css" / "오래 된.css"
    sheet.write_text("p {color: red}")
    entry = tmp_path / "page.html"
    entry.write_text(
        '<base href="css/">'
        '<link rel="alternate stylesheet" href="no.css">'
        '<link rel="stylesheet" disabled href="disabled.css">'
        '<script src="no.js"></script>'
        '<link rel="sTyLeShEeT" href="오래%20된.css?v=2#legacy">'
        '<style type="text/less">p{}</style>'
    )
    page = loader.load_page(entry)
    assert [s.location for s in page.stylesheets] == ["css/오래 된.css"]
    assert not page.warnings


class Response(BytesIO):
    def __init__(self, body, url, content_type):
        super().__init__(body)
        self.url = url
        self.headers = Message()
        self.headers["Content-Type"] = content_type

    def geturl(self):
        return self.url


def test_live_redirect_relative_import_and_remote_file_refusal(monkeypatch):
    requested = []
    html_text = '<base href="assets/"><link rel="stylesheet" href="base.css"><link rel="stylesheet" href="file:///tmp/local.css">'
    resources = {
        "https://docs.example/view": (html_text.encode(), "https://docs.example/old/view/", "text/html"),
        "https://docs.example/old/view/assets/base.css": (
            '@import "theme.css"; body{font-family:"돋움"}'.encode("euc-kr"),
            "https://cdn.example/release/base.css", "text/css; charset=euc-kr",
        ),
        "https://cdn.example/release/theme.css": (
            'p {font-family:"굴림"}'.encode("euc-kr"), "https://cdn.example/release/theme.css", "text/css",
        ),
    }

    class Opener:
        def open(self, request, timeout):
            requested.append(request.full_url)
            return Response(*resources[request.full_url])

    monkeypatch.setattr(loader, "build_opener", lambda *_: Opener())
    page = loader.load_page("https://docs.example/view", live=True)
    assert requested == list(resources)
    assert [s.location for s in page.stylesheets] == [
        "https://cdn.example/release/theme.css", "https://cdn.example/release/base.css",
    ]
    assert "굴림" in page.stylesheets[0].text
    assert "돋움" in page.stylesheets[1].text
    assert any("로컬 파일" in w for w in page.warnings)


def test_missing_external_resource_retains_usable_css(tmp_path):
    entry = tmp_path / "index.html"
    entry.write_text('<link rel="stylesheet" href="missing.css"><style>p{color:blue}</style>')
    page = loader.load_page(entry)
    assert len(page.stylesheets) == 1
    assert "missing.css" in page.warnings[0]


def test_rejects_oversized_document(tmp_path, monkeypatch):
    monkeypatch.setattr(loader, "MAX_RESOURCE_BYTES", 20)
    entry = tmp_path / "index.html"
    entry.write_text("x" * 21)
    with pytest.raises(ValueError, match="제한"):
        loader.load_page(entry)


def test_multiline_style_source_positions(tmp_path):
    entry = tmp_path / "index.html"
    entry.write_text(
        '<style\n media="screen"\n type="text/css">\n'
        'p {\n color: teal;\n}\n</style>\n'
        '<p title="style=&quot;color:red&quot;"\n STYLE =\n "color: red;\n background: teal;"\n lang="ko">기록</p>'
    )
    page = loader.load_page(entry)
    sheet, = page.stylesheets
    rule = loader.tinycss2.parse_stylesheet(sheet.text, skip_whitespace=True)[0]
    declaration, = loader.tinycss2.parse_declaration_list(rule.content, skip_whitespace=True)
    assert declaration.source_line + sheet.line_offset == 5
    element, = page.root.xpath("//p")
    first, second = loader.tinycss2.parse_declaration_list(element.get("style"), skip_whitespace=True)
    start = page.inline_style_lines[element]
    assert first.source_line + start - 1 == 10
    assert second.source_line + start - 1 == 11


def test_live_accepts_unicode_host_path_and_query_without_double_escaping(monkeypatch):
    requested = []
    base = "https://xn--3e0b707e.example/"
    root_url = base + "%EB%AA%A9%EB%A1%9D"
    css_url = base + "%EC%84%9C%EC%8B%9D/%EB%A0%88%EA%B1%B0%EC%8B%9C%20v1.css?v=%EB%B4%84"
    resources = {
        root_url: ('<link rel="stylesheet" href="서식/레거시%20v1.css?v=봄">', "text/html"),
        css_url: ("body{color:blue}", "text/css"),
    }

    class Opener:
        def open(self, request, timeout):
            requested.append(request.full_url)
            body, content_type = resources[request.full_url]
            return Response(body.encode(), request.full_url, content_type)

    monkeypatch.setattr(loader, "build_opener", lambda *_: Opener())
    page = loader.load_page("https://한국.example/목록", live=True)
    assert requested == [root_url, css_url]
    assert page.stylesheets[0].location == css_url
    assert not page.warnings
