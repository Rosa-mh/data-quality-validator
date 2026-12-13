import os
import subprocess
import sys
from pathlib import Path

import pytest

from data_quality_validator.cli import main

ROOT = Path(__file__).parent.parent
CONFIG = ROOT / "config" / "rules.yaml"


def run(csv: Path, output: Path, config: Path = CONFIG) -> int:
    return main([str(csv), "--config", str(config), "--output", str(output)])


def test_valid_sample_exits_0(tmp_path, capsys):
    report = tmp_path / "new_folder" / "report.md"
    assert run(ROOT / "sample_data" / "valid.csv", report) == 0
    assert "Result: PASS" in capsys.readouterr().out
    assert "**Result:** PASS" in report.read_text(encoding="utf-8")


def test_invalid_sample_exits_1_and_fails_every_rule(tmp_path, capsys):
    report = tmp_path / "report.md"
    assert run(ROOT / "sample_data" / "invalid.csv", report) == 1
    assert "Result: FAIL (5 of 5 checks failed)" in capsys.readouterr().out
    assert "**Result:** FAIL" in report.read_text(encoding="utf-8")


def test_missing_csv_exits_2(tmp_path, capsys):
    assert run(tmp_path / "nope.csv", tmp_path / "report.md") == 2
    assert "Error:" in capsys.readouterr().err


@pytest.mark.parametrize(
    "text",
    [
        "",
        "not_null: [id",  # invalid YAML
        "not_nul: [id]",  # misspelled section
        "not_null: id",  # should be a list
        "data_types: {id: number}",  # unknown type
        "data_types: {id: [integer]}",  # type should be text
        "not_null: [[id]]",  # column names should be text
        "required_columns: [2024]",  # needs quotes to be text
        "duplicates: {check: true, subset: [2024]}",
        "duplicates: {subset: [id]}",  # check is missing
        "ranges: {id: {minimum: 1}}",  # should be min
        "ranges: {id: {min: low}}",  # should be a number
    ],
)
def test_bad_config_exits_2(tmp_path, capsys, text):
    config = tmp_path / "rules.yaml"
    config.write_text(text, encoding="utf-8")
    csv = ROOT / "sample_data" / "valid.csv"
    assert run(csv, tmp_path / "report.md", config) == 2
    assert "Error:" in capsys.readouterr().err


@pytest.mark.parametrize(
    "text",
    [
        "",  # no header
        "id,name\n1,a,extra\n",  # more values than the header
        "id,name\n1,a\n2,b,extra\n",
    ],
)
def test_malformed_csv_exits_2(tmp_path, capsys, text):
    csv = tmp_path / "data.csv"
    csv.write_text(text, encoding="utf-8")
    assert run(csv, tmp_path / "report.md") == 2
    assert "Error:" in capsys.readouterr().err


def test_csv_loading_details(tmp_path, capsys):
    """Excel's BOM is ignored, "NA" is text, spaces are null, blank lines count."""
    csv = tmp_path / "data.csv"
    csv.write_text("id,name\n1,NA\n\n3,  \n", encoding="utf-8-sig")
    config = tmp_path / "rules.yaml"
    config.write_text("not_null: [id, name]", encoding="utf-8")
    assert run(csv, tmp_path / "report.md", config) == 1
    output = capsys.readouterr().out
    assert "id: 1 empty value(s) (line(s) 3)" in output
    assert "name: 2 empty value(s) (line(s) 3, 4)" in output


def test_header_only_csv_is_valid(tmp_path):
    csv = tmp_path / "data.csv"
    csv.write_text("order_id,customer,quantity,price,order_date\n", encoding="utf-8")
    assert run(csv, tmp_path / "report.md") == 0


def test_console_that_cannot_show_a_character_does_not_stop_the_report(tmp_path):
    """Windows consoles often use cp1252, which has no Japanese characters."""
    csv = tmp_path / "data.csv"
    csv.write_text("日,b\n,1\n", encoding="utf-8")
    config = tmp_path / "rules.yaml"
    config.write_text("not_null: [日]", encoding="utf-8")
    report = tmp_path / "report.md"
    command = [sys.executable, "-m", "data_quality_validator", str(csv)]
    result = subprocess.run(
        [*command, "--config", str(config), "--output", str(report)],
        env={**os.environ, "PYTHONIOENCODING": "cp1252"},
        capture_output=True,
    )
    assert result.returncode == 1
    assert "日: 1 empty value(s)" in report.read_text(encoding="utf-8")
