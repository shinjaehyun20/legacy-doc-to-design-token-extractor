"""Command-line entry point for extraction and semantic comparisons."""

import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from .css import extract_css
from .diff import render_diff
from .image import extract_image
from .loader import load_page
from .model import validate_document
from .reports import render_css_variables, render_design, render_prompt


def _parser():
    parser = argparse.ArgumentParser(prog="dtx", description="디자인 토큰 추출 및 버전 비교")
    commands = parser.add_subparsers(dest="command", required=True)
    extract = commands.add_parser("extract", help="HTML 또는 화면 캡처에서 토큰 추출")
    inputs = extract.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--url", help="로컬 HTML 경로, file URL 또는 HTTP(S) URL")
    inputs.add_argument("--image", type=Path, help="PNG 또는 JPEG 캡처 경로")
    extract.add_argument("-o", "--output", type=Path, default=Path("out"), help="출력 디렉터리 (기본 out/)")
    extract.add_argument("--css", action="store_true", help="CSS Custom Properties(tokens.css) 파일 추가 생성")
    extract.add_argument("--live", action="store_true", help="HTML 및 스타일시트 HTTP(S) 요청 허용")
    extract.add_argument("--max-stylesheets", type=int, default=12, metavar="N", help="외부 CSS 최대 개수 (기본 12)")
    extract.add_argument("--viewport-width", type=int, default=1280, metavar="PX", help="미디어 조건을 평가할 너비 (기본 1280 CSS px)")
    diff = commands.add_parser("diff", help="두 tokens.json 비교")
    diff.add_argument("before", type=Path, metavar="A")
    diff.add_argument("after", type=Path, metavar="B")
    return parser


def _read_document(path):
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        validate_document(doc)
    except ValueError as exc:
        raise ValueError(f"{path} 파일을 검증할 수 없습니다. {exc}") from exc
    return doc


def _write_documents(output, doc, include_css=False):
    validate_document(doc)
    contents = {
        "tokens.json": json.dumps(doc, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        "DESIGN.md": render_design(doc),
        "stitch-prompt.md": render_prompt(doc),
    }
    if include_css:
        contents["tokens.css"] = render_css_variables(doc)
    output.mkdir(parents=True, exist_ok=True)
    for name in contents:
        if (output / name).is_dir():
            raise ValueError(f"출력 파일 경로에 디렉터리가 있습니다. {output / name}")
    with TemporaryDirectory(dir=output, prefix=".dtx-") as staging:
        for name, content in contents.items():
            (Path(staging) / name).write_text(content.rstrip("\n") + "\n", encoding="utf-8")
        for name in contents:
            (Path(staging) / name).replace(output / name)


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "diff":
            print(render_diff(_read_document(args.before), _read_document(args.after)))
            return 0
        if args.max_stylesheets < 0 or args.viewport_width <= 0:
            parser.error("--max-stylesheets는 0 이상, --viewport-width는 1 이상이어야 합니다.")
        if args.url is not None:
            page = load_page(args.url, live=args.live, max_stylesheets=args.max_stylesheets)
            doc = extract_css(page, viewport_width=args.viewport_width)
        else:
            doc = extract_image(args.image)
        _write_documents(args.output, doc, include_css=getattr(args, 'css', False))
        print(f"{args.output}에 tokens.json, DESIGN.md, stitch-prompt.md를 저장했습니다.")
        for warning in doc["warnings"]:
            print(f"주의 · {warning}", file=sys.stderr)
    except (OSError, ValueError) as exc:
        print(f"dtx 오류 · {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
