import subprocess
import sys
from pathlib import Path

from dtx.cli import main


def test_extract_with_css_flag_writes_tokens_css(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    html_sample = root / "tests/fixtures/index.html"
    rc = main(["extract", "--url", str(html_sample), "-o", str(tmp_path), "--css"])
    assert rc == 0
    css_file = tmp_path / "tokens.css"
    assert css_file.is_file()
    css_text = css_file.read_text(encoding="utf-8")
    assert ":root {" in css_text
    assert "--dtx-color-" in css_text


def test_python_m_dtx_help() -> None:
    root = Path(__file__).resolve().parents[1]
    res = subprocess.run([sys.executable, "-m", "dtx", "--help"], cwd=root, capture_output=True, text=True, check=True)
    assert "extract" in res.stdout
