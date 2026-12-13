"""Command line interface: load the files, run the checks, write the report.

Exit codes: 0 = all checks passed, 1 = validation failed, 2 = could not run.
"""

import argparse
import sys
from pathlib import Path

import pandas as pd
import yaml

from data_quality_validator.report import console_report, markdown_report
from data_quality_validator.rules import TYPE_PATTERNS, run_checks

# Expected YAML structure of each config section.
CONFIG_SECTIONS = {
    "required_columns": list,
    "data_types": dict,
    "not_null": list,
    "duplicates": dict,
    "ranges": dict,
}


def check_column_names(section: str, columns: list | dict) -> None:
    """CSV headers are text, so a name such as 2024 must be quoted in the YAML."""
    for column in columns:
        if not isinstance(column, str):
            raise ValueError(
                f"{section}: column name {column} must be text, use quotes"
            )


def load_config(path: Path) -> dict:
    """Read the YAML config and reject mistakes that would silently skip a check."""
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict) or not config:
        raise ValueError("config must contain at least one rule")

    for section, content in config.items():
        if section not in CONFIG_SECTIONS:
            raise ValueError(f"unknown config section: {section}")
        expected = CONFIG_SECTIONS[section]
        if not isinstance(content, expected):
            raise ValueError(f"config section {section} must be a {expected.__name__}")
        if section != "duplicates":
            check_column_names(section, content)

    for column, type_name in config.get("data_types", {}).items():
        if not isinstance(type_name, str) or type_name not in TYPE_PATTERNS:
            raise ValueError(f"unknown data type for {column}: {type_name}")

    duplicates = config.get("duplicates", {})
    if "duplicates" in config and not isinstance(duplicates.get("check"), bool):
        raise ValueError("duplicates needs 'check: true' or 'check: false'")
    if not isinstance(duplicates.get("subset", []), list):
        raise ValueError("duplicates subset must be a list")
    check_column_names("duplicates", duplicates.get("subset", []))

    for column, limits in config.get("ranges", {}).items():
        if not isinstance(limits, dict) or not limits or set(limits) - {"min", "max"}:
            raise ValueError(f"range for {column} must use min and/or max")
        if not all(isinstance(limit, int | float) for limit in limits.values()):
            raise ValueError(f"range limits for {column} must be numbers")

    return config


def load_csv(path: Path) -> pd.DataFrame:
    """Read every value as text, so pandas does not hide problems by guessing types."""
    data = pd.read_csv(
        path,
        dtype=str,
        encoding="utf-8-sig",  # also accepts files saved by Excel
        keep_default_na=False,  # keep text such as "NA" as it is
        skip_blank_lines=False,  # keep line numbers correct
    )
    # When rows have extra values, pandas uses the first column as row labels.
    if not isinstance(data.index, pd.RangeIndex):
        raise ValueError("CSV rows have more values than the header")
    # Empty cells, or cells with only spaces, count as null.
    return data.replace(r"^\s*$", None, regex=True)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="data-quality-validator",
        description="Validate a CSV file against rules defined in a YAML config.",
    )
    parser.add_argument("csv", type=Path, help="CSV file to validate")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config/rules.yaml"),
        help="YAML rules file (default: config/rules.yaml)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("report.md"),
        help="where to save the Markdown report (default: report.md)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    # Print "?" instead of crashing when the console cannot show a character.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    try:
        config = load_config(args.config)
        data = load_csv(args.csv)
        results = run_checks(data, config)
        print(console_report(args.csv.name, len(data), results))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            markdown_report(args.csv.name, len(data), results), encoding="utf-8"
        )
    # pandas parsing errors and encoding errors are both kinds of ValueError.
    except (OSError, ValueError, yaml.YAMLError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    print(f"Report saved to {args.output}")
    return 0 if all(result.passed for result in results) else 1
