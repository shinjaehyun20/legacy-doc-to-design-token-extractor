import json
from pathlib import Path

import pytest

from dtx.cli import main


FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE = FIXTURES.parent.parent / "samples" / "out"
FILENAMES = {"tokens.json", "DESIGN.md", "stitch-prompt.md"}


def test_url_cli_reproduces_committed_sample(tmp_path):
    output = tmp_path / "report"
    assert main(["extract", "--url", str(FIXTURES / "index.html"), "-o", str(output)]) == 0
    assert {file.name for file in output.iterdir()} == FILENAMES
    for name in FILENAMES:
        assert (output / name).read_text(encoding="utf-8") == (SAMPLE / name).read_text(encoding="utf-8")


def test_image_cli_and_diff(tmp_path, capsys):
    assert main(["extract", "--image", str(FIXTURES / "capture.png"), "-o", str(tmp_path)]) == 0
    assert {file.name for file in tmp_path.iterdir()} == FILENAMES
    tokens = tmp_path / "tokens.json"
    doc = json.loads(tokens.read_text(encoding="utf-8"))
    assert doc["contrast"] and doc["spacing"] and doc["typography"]["size"]
    assert main(["diff", str(tokens), str(tokens)]) == 0
    assert "토큰 차이가 없습니다." in capsys.readouterr().out
    assert main(["diff", str(SAMPLE / "tokens.json"), str(tokens)]) == 0
    assert "측정 단위" in capsys.readouterr().out


def test_diff_rejects_missing_source(tmp_path, capsys):
    path = SAMPLE / "tokens.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    del doc["spacing"][0]["source"]
    damaged = tmp_path / "damaged.json"
    damaged.write_text(json.dumps(doc), encoding="utf-8")
    assert main(["diff", str(damaged), str(path)]) == 1
    assert str(damaged) in capsys.readouterr().err


def test_input_failure_preserves_existing_outputs(tmp_path):
    existing = tmp_path / "tokens.json"
    existing.write_text("이전 결과", encoding="utf-8")
    assert main(["extract", "--url", "https://example.invalid", "-o", str(tmp_path)]) == 1
    assert existing.read_text(encoding="utf-8") == "이전 결과"
    assert set(tmp_path.iterdir()) == {existing}


def test_rejects_two_input_modes(tmp_path):
    with pytest.raises(SystemExit) as error:
        main(["extract", "--url", "index.html", "--image", "capture.png", "-o", str(tmp_path)])
    assert error.value.code == 2
