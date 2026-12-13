"""Validation rules.

Each rule is a function that takes the data (every value is text, empty cells are
null) plus its own settings from the YAML config, and returns a CheckResult.
"""

from dataclasses import dataclass, field

import pandas as pd

MAX_LINES_SHOWN = 10

# A value is valid when the whole text matches the pattern for its type.
TYPE_PATTERNS = {
    "string": r"(?s:.*)",
    "integer": r"[+-]?[0-9]+",
    "float": r"[+-]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?",
    "boolean": r"(?i:true|false)",
    "date": r"[0-9]{4}-[0-9]{2}-[0-9]{2}",
}


@dataclass
class CheckResult:
    """Result of one rule. It passes when there are no error messages."""

    name: str
    errors: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.errors


def describe_lines(failed: pd.Series) -> str:
    """Turn a True/False series into text such as 'line(s) 3, 7'.

    Row 0 of the data is line 2 of the file, because line 1 is the header.
    """
    lines = [str(index + 2) for index in failed[failed].index]
    text = "line(s) " + ", ".join(lines[:MAX_LINES_SHOWN])
    if len(lines) > MAX_LINES_SHOWN:
        text += f" and {len(lines) - MAX_LINES_SHOWN} more"
    return text


def check_required_columns(data: pd.DataFrame, columns: list[str]) -> CheckResult:
    """Every listed column must exist in the file."""
    result = CheckResult("Required columns")
    for column in columns:
        if column not in data.columns:
            result.errors.append(f"{column}: column is missing")
    return result


def check_data_types(data: pd.DataFrame, types: dict[str, str]) -> CheckResult:
    """Every non-empty value must match the expected type of its column."""
    result = CheckResult("Data types")
    for column, expected in types.items():
        if column not in data.columns:
            result.errors.append(f"{column}: cannot check type, column is missing")
            continue
        values = data[column].dropna()
        valid = values.str.fullmatch(TYPE_PATTERNS[expected])
        if expected == "date":
            # The pattern accepts 2026-02-30, so also check that the date exists.
            dates = pd.to_datetime(values, format="%Y-%m-%d", errors="coerce")
            valid = valid & dates.notna()
        invalid = ~valid.astype(bool)
        if invalid.any():
            result.errors.append(
                f"{column}: {invalid.sum()} value(s) are not a valid {expected} "
                f"({describe_lines(invalid)})"
            )
    return result


def check_not_null(data: pd.DataFrame, columns: list[str]) -> CheckResult:
    """The listed columns must not contain empty cells."""
    result = CheckResult("Null values")
    for column in columns:
        if column not in data.columns:
            result.errors.append(f"{column}: cannot check nulls, column is missing")
            continue
        empty = data[column].isna()
        if empty.any():
            result.errors.append(
                f"{column}: {empty.sum()} empty value(s) ({describe_lines(empty)})"
            )
    return result


def check_duplicates(
    data: pd.DataFrame, subset: list[str] | None = None
) -> CheckResult:
    """Rows must be unique, comparing the subset columns or the whole row."""
    result = CheckResult("Duplicate rows")
    missing = [column for column in subset or [] if column not in data.columns]
    if missing:
        result.errors.append(
            f"{', '.join(missing)}: cannot check duplicates, column is missing"
        )
        return result
    if subset:
        # Two empty keys are not duplicates: that is for the null rule to report.
        data = data.dropna(subset=subset)
    # The first occurrence is accepted; only the repetitions are reported.
    repeated = data.duplicated(subset=subset)
    if repeated.any():
        compared = ", ".join(subset) if subset else "all columns"
        result.errors.append(
            f"{repeated.sum()} row(s) repeat an earlier row, comparing {compared} "
            f"({describe_lines(repeated)})"
        )
    return result


def check_ranges(data: pd.DataFrame, ranges: dict[str, dict]) -> CheckResult:
    """Numbers must be between min and max, both included."""
    result = CheckResult("Numeric ranges")
    for column, limits in ranges.items():
        if column not in data.columns:
            result.errors.append(f"{column}: cannot check range, column is missing")
            continue
        # Text that is not a number becomes null here; the type rule reports it.
        numbers = pd.to_numeric(data[column], errors="coerce")
        if "min" in limits:
            too_low = numbers < limits["min"]
            if too_low.any():
                result.errors.append(
                    f"{column}: {too_low.sum()} value(s) below the minimum of "
                    f"{limits['min']} ({describe_lines(too_low)})"
                )
        if "max" in limits:
            too_high = numbers > limits["max"]
            if too_high.any():
                result.errors.append(
                    f"{column}: {too_high.sum()} value(s) above the maximum of "
                    f"{limits['max']} ({describe_lines(too_high)})"
                )
    return result


def run_checks(data: pd.DataFrame, config: dict) -> list[CheckResult]:
    """Run every rule that is present in the config."""
    results = []
    if "required_columns" in config:
        results.append(check_required_columns(data, config["required_columns"]))
    if "data_types" in config:
        results.append(check_data_types(data, config["data_types"]))
    if "not_null" in config:
        results.append(check_not_null(data, config["not_null"]))
    if config.get("duplicates", {}).get("check", False):
        results.append(check_duplicates(data, config["duplicates"].get("subset")))
    if "ranges" in config:
        results.append(check_ranges(data, config["ranges"]))
    return results
