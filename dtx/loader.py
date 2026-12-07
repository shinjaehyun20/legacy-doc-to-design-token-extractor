"""HTML과 연결된 CSS를 소스 순서 및 원본 위치와 함께 읽는다."""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
from html.parser import HTMLParser
from http.client import HTTPException
import os
from pathlib import Path
import re
from urllib.parse import quote, urldefrag, urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, url2pathname

from lxml import etree, html
import tinycss2
from tinycss2.bytes import decode_stylesheet_bytes
import webencodings

MAX_RESOURCE_BYTES = 8 * 1024 * 1024
DEFAULT_MAX_STYLESHEETS = 12


@dataclass(frozen=True)
class Stylesheet:
    text: str
    location: str
    line_offset: int = 0
    media: tuple[str, ...] = ()
    media_sources: tuple[tuple[str, int], ...] = ()


@dataclass
class Page:
    root: html.HtmlElement
    location: str
    stylesheets: list[Stylesheet] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    inline_style_lines: dict[html.HtmlElement, int] = field(default_factory=dict)


@dataclass(frozen=True)
class _Resource:
    data: bytes
    url: str
    encoding: str | None


class _WebRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).scheme not in {"http", "https"}:
            raise ValueError("HTTP(S) 외의 리디렉션은 지원하지 않습니다.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _file_path(url: str) -> Path:
    parts = urlsplit(url)
    if parts.netloc.lower() not in {"", "localhost"}:
        raise ValueError("다른 호스트의 file URL은 열 수 없습니다.")
    return Path(url2pathname(parts.path))


def _http_uri(url: str) -> str:
    # urllib accepts ASCII URIs. HTML and CSS may contain literal Korean IRIs.
    parts = urlsplit(url)
    host = parts.hostname
    if not host:
        raise ValueError("원격 주소에 호스트 이름이 없습니다.")
    host = f"[{host}]" if ":" in host else host.encode("idna").decode("ascii")
    if parts.port is not None:
        host = f"{host}:{parts.port}"
    userinfo, separator, _ = parts.netloc.rpartition("@")
    delimiters = "!$&'()*+,;=:%"
    if separator:
        host = f"{quote(userinfo, safe=delimiters)}@{host}"
    path = quote(parts.path, safe=delimiters + "/@")
    query = quote(parts.query, safe=delimiters + "/@?[]")
    return urlunsplit((parts.scheme, host, path, query, ""))


def _read(url: str, *, live: bool, allow_file: bool) -> _Resource:
    """Every document and CSS fetch passes through the same scheme and size checks."""
    try:
        scheme = urlsplit(url).scheme
        if scheme == "file":
            if not allow_file:
                raise ValueError("원격 문서에서 로컬 파일을 참조할 수 없습니다.")
            path = _file_path(url)
            if not path.is_file():
                raise ValueError("지정한 파일을 찾을 수 없습니다.")
            with path.open("rb") as stream:
                data = stream.read(MAX_RESOURCE_BYTES + 1)
            resource = _Resource(data, url, None)
        elif scheme in {"http", "https"}:
            if not live:
                raise ValueError("오프라인 모드입니다. 원격 주소를 읽으려면 --live를 지정하세요.")
            headers = {"User-Agent": "dtx/0.1", "Accept-Encoding": "identity"}
            request = Request(_http_uri(url), headers=headers)
            with build_opener(_WebRedirects()).open(request, timeout=10) as response:
                resource = _Resource(
                    response.read(MAX_RESOURCE_BYTES + 1),
                    response.geturl(),
                    response.headers.get_content_charset(),
                )
        else:
            raise ValueError(f"지원하지 않는 주소 방식입니다 ({scheme}).")
    except (OSError, HTTPException) as exc:
        raise ValueError(f"자료를 읽을 수 없습니다 ({exc}).") from exc
    if len(resource.data) > MAX_RESOURCE_BYTES:
        raise ValueError("자료 한 개의 8 MiB 제한을 초과했습니다.")
    return resource


def _resolve(base: str, ref: str) -> str:
    ref = ref.strip()
    # Saved HTML often keeps CDN links without a scheme.
    if ref.startswith("//") and urlsplit(base).scheme == "file":
        return urldefrag("https:" + ref).url
    return urldefrag(urljoin(base, ref)).url


def _location(url: str, directory: Path | None) -> str:
    if urlsplit(url).scheme == "file" and directory is not None:
        return Path(os.path.relpath(_file_path(url), directory)).as_posix()
    return url


def _imports(text: str):
    """Only leading @imports participate in the CSS cascade."""
    for rule in tinycss2.parse_stylesheet(text, skip_comments=True, skip_whitespace=True):
        if rule.type != "at-rule":
            break
        if rule.lower_at_keyword in {"charset", "layer"} and rule.content is None:
            continue
        if rule.lower_at_keyword != "import" or rule.content is not None:
            break
        tokens = [t for t in rule.prelude if t.type not in {"whitespace", "comment"}]
        if not tokens:
            continue
        address = tokens[0]
        if address.type in {"string", "url"}:
            href = address.value
        elif address.type == "function" and address.lower_name == "url":
            args = [t for t in address.arguments if t.type not in {"whitespace", "comment"}]
            if len(args) != 1 or args[0].type != "string":
                continue
            href = args[0].value
        else:
            continue
        tail = rule.prelude[rule.prelude.index(address) + 1 :]
        condition = tinycss2.serialize(tail).strip()
        yield href, condition, rule.source_line


def _document(resource: _Resource):
    encoding = resource.encoding
    if not encoding and not re.search(br"<meta\b[^>]+charset\s*=", resource.data[:4096], re.I):
        try:
            resource.data.decode("utf-8-sig")
            encoding = "utf-8"
        except UnicodeDecodeError:
            pass  # libxml2 detects BOMs and handles unlabelled legacy HTML.
    try:
        parser = html.HTMLParser(encoding=encoding, no_network=True)
        return html.document_fromstring(resource.data, parser=parser)
    except (LookupError, etree.LxmlError, ValueError) as exc:
        raise ValueError(f"HTML을 해석할 수 없습니다 ({exc}).") from exc


# Match whole attributes to avoid mistaking text such as title="style='...'"
# for an actual style attribute. The three value groups retain their raw offsets.
_ATTRIBUTE = re.compile(r"""([^\s=/>]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?""")


class _InlineStyleLocations(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.by_tag = defaultdict(deque)

    def handle_starttag(self, tag, attrs):
        value = next((v for name, v in attrs if name == "style"), None)
        if value is None:
            return
        raw = self.get_starttag_text()
        start = self.getpos()[0]
        end = start + raw.count("\n")
        value_line = start
        if end != start:
            tag_end = re.match(r"<[^\s/>]+", raw).end()
            for match in _ATTRIBUTE.finditer(raw, tag_end):
                if match.group(1).lower() == "style":
                    group = match.lastindex
                    position = match.start(group)
                    value_line += raw.count("\n", 0, position)
                    break
        self.by_tag[(tag, end, value)].append(value_line)


def _index_inline_styles(page: Page, data: bytes):
    elements = page.root.xpath("//*[@style]")
    if not elements:
        return
    encoding = page.root.getroottree().docinfo.encoding or "utf-8"
    try:
        parser = _InlineStyleLocations()
        source = data.decode(encoding, "replace").replace("\r\n", "\n").replace("\r", "\n")
        parser.feed(source)
        parser.close()
    except (AssertionError, LookupError, ValueError):
        # Malformed markup can defeat the lexical pass. The DOM still has tag lines.
        return
    for element in elements:
        # libxml2 preserves CRLF in attribute values while the lexical pass indexes LF.
        value = element.attrib["style"].replace("\r\n", "\n").replace("\r", "\n")
        lines = parser.by_tag.get((element.tag, element.sourceline, value))
        if lines:
            page.inline_style_lines[element] = lines.popleft()


class _Stylesheets:
    def __init__(self, page: Page, live: bool, directory: Path | None, limit: int):
        self.page = page
        self.live = live
        self.directory = directory
        self.remaining = limit
        self.limit_reported = False
        self.encoding = webencodings.lookup(page.root.getroottree().docinfo.encoding or "utf-8")

    def external(self, ref, base, media, media_sources, ancestors, parent_encoding):
        try:
            url = _resolve(base, ref)
            if url in ancestors:
                self.page.warnings.append(f"순환 @import 생략 · {_location(url, self.directory)}")
                return
            if self.remaining == 0:
                if not self.limit_reported:
                    self.page.warnings.append("외부 스타일시트 개수 제한에 도달해 나머지 참조를 생략했습니다.")
                    self.limit_reported = True
                return
            self.remaining -= 1
            local_parent = self.directory is not None and urlsplit(base).scheme == "file"
            resource = _read(url, live=self.live, allow_file=local_parent)
            text, encoding = decode_stylesheet_bytes(resource.data, resource.encoding, parent_encoding)
            self.append(
                text, resource.url, _location(resource.url, self.directory), 0,
                media, media_sources, ancestors | {url, resource.url}, encoding,
            )
        except (ValueError, OSError) as exc:
            self.page.warnings.append(f"스타일시트를 생략했습니다 · {ref} · {exc}")

    def append(self, text, base, location, offset, media, media_sources, ancestors, encoding):
        for href, condition, line in _imports(text):
            if re.match(r"(?:layer|supports)\b", condition, re.I):
                self.page.warnings.append(f"조건부 @import 생략 · {location} {line + offset}행 · {condition}")
                continue
            child_media = (*media, condition) if condition else media
            child_sources = (*media_sources, (location, line + offset)) if condition else media_sources
            self.external(href, base, child_media, child_sources, ancestors, encoding)
        self.page.stylesheets.append(Stylesheet(text, location, offset, media, media_sources))


def load_page(url: str, *, live: bool = False, max_stylesheets: int = DEFAULT_MAX_STYLESHEETS) -> Page:
    """Load HTML, style blocks, and at most N external link/import occurrences."""
    if max_stylesheets < 0:
        raise ValueError("외부 스타일시트 개수는 0 이상이어야 합니다.")
    url = str(url)
    path = Path(url)
    if path.drive or not urlsplit(url).scheme:
        url = path.resolve().as_uri()
    resource = _read(urldefrag(url).url, live=live, allow_file=True)
    directory = _file_path(resource.url).parent if urlsplit(resource.url).scheme == "file" else None
    page = Page(_document(resource), _location(resource.url, directory))
    _index_inline_styles(page, resource.data)
    sheets = _Stylesheets(page, live, directory, max_stylesheets)
    base = resource.url
    bases = page.root.xpath("(//base[@href])[1]/@href")
    if bases:
        try:
            base = _resolve(base, bases[0])
        except ValueError:
            page.warnings.append("잘못된 HTML base 주소를 생략했습니다.")

    for element in page.root.iter("link", "style"):
        if element.get("type", "text/css").lower().split(";")[0].strip() not in {"", "text/css"}:
            continue
        if "disabled" in element.attrib:
            continue
        condition = element.get("media", "").strip()
        media = (condition,) if condition else ()
        line = element.sourceline or 1
        media_sources = ((page.location, line),) if condition else ()
        if element.tag == "style":
            sheets.append(
                element.text or "", base, page.location, line - 1,
                media, media_sources, set(), sheets.encoding,
            )
        else:
            rel = element.get("rel", "").lower().split()
            href = element.get("href", "").strip()
            if href and "stylesheet" in rel and "alternate" not in rel:
                sheets.external(href, base, media, media_sources, set(), sheets.encoding)
    return page
