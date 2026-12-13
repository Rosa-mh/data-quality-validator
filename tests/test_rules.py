import pandas as pd
import pytest

from data_quality_validator.rules import (
    check_data_types,
    check_duplicates,
    check_not_null,
    check_ranges,
    check_required_columns,
    run_checks,
)


def make_data(**columns) -> pd.DataFrame:
    """Build text data, like load_csv does."""
    return pd.DataFrame(columns, dtype="object")


# Required columns


def test_required_columns_pass():
    assert check_required_columns(make_data(id=["1"]), ["id"]).passed


def test_required_columns_fail():
    result = check_required_columns(make_data(id=["1"]), ["id", "name"])
    assert result.errors == ["name: column is missing"]


# Data types


@pytest.mark.parametrize(
    ("type_name", "value"),
    [
        ("string", "anything"),
        ("string", "two\nlines"),
        ("integer", "-5"),
        ("float", "3"),
        ("float", "-3.14"),
        ("float", "1e5"),
        ("boolean", "True"),
        ("date", "2026-01-31"),
    ],
)
def test_data_types_pass(type_name, value):
    assert check_data_types(make_data(col=[value]), {"col": type_name}).passed


@pytest.mark.parametrize(
    ("type_name", "value"),
    [
        ("integer", "2.5"),
        ("integer", "abc"),
        ("float", "1,5"),
        ("float", "nan"),
        ("boolean", "yes"),
        ("date", "31/01/2026"),
        ("date", "2026-02-30"),
        ("date", "2026-1-5"),
    ],
)
def test_data_types_fail(type_name, value):
    result = check_data_types(make_data(col=[value]), {"col": type_name})
    assert result.errors == [f"col: 1 value(s) are not a valid {type_name} (line(s) 2)"]


@pytest.mark.parametrize("type_name", ["string", "integer", "float", "boolean", "date"])
def test_data_types_ignore_empty_values(type_name):
    assert check_data_types(make_data(col=[None, None]), {"col": type_name}).passed


# Null values


def test_not_null_pass():
    assert check_not_null(make_data(id=["1", "2"]), ["id"]).passed


def test_not_null_fail():
    result = check_not_null(make_data(id=["1", None, None]), ["id"])
    assert result.errors == ["id: 2 empty value(s) (line(s) 3, 4)"]


# Duplicate rows


def test_duplicates_pass_when_rows_differ():
    assert check_duplicates(make_data(id=["1", "1"], name=["a", "b"])).passed


def test_duplicates_fail_on_whole_row():
    result = check_duplicates(make_data(id=["1", "1"], name=["a", "a"]))
    assert not result.passed
    assert "line(s) 3" in result.errors[0]


def test_duplicates_fail_on_subset():
    data = make_data(id=["1", "1"], name=["a", "b"])
    assert not check_duplicates(data, subset=["id"]).passed


def test_duplicates_ignore_empty_keys():
    assert check_duplicates(make_data(id=[None, None]), subset=["id"]).passed


# Numeric ranges


def test_ranges_pass_and_limits_are_included():
    data = make_data(qty=["1", "100", None])
    assert check_ranges(data, {"qty": {"min": 1, "max": 100}}).passed


def test_ranges_fail():
    data = make_data(qty=["0", "50", "101"])
    result = check_ranges(data, {"qty": {"min": 1, "max": 100}})
    assert result.errors == [
        "qty: 1 value(s) below the minimum of 1 (line(s) 2)",
        "qty: 1 value(s) above the maximum of 100 (line(s) 4)",
    ]


def test_ranges_leave_non_numeric_values_to_the_type_rule():
    assert check_ranges(make_data(qty=["abc"]), {"qty": {"min": 1}}).passed


# Behaviour shared by several rules


@pytest.mark.parametrize(
    ("rule", "settings"),
    [
        (check_data_types, {"missing": "integer"}),
        (check_not_null, ["missing"]),
        (check_duplicates, ["missing"]),
        (check_ranges, {"missing": {"min": 1}}),
    ],
)
def test_rules_fail_when_their_column_is_missing(rule, settings):
    result = rule(make_data(id=["1"]), settings)
    assert len(result.errors) == 1
    assert "missing: cannot check" in result.errors[0]


def test_long_line_lists_are_shortened():
    result = check_not_null(make_data(id=[None] * 12), ["id"])
    assert result.errors[0].endswith("10, 11 and 2 more)")


def test_run_checks_only_runs_configured_rules():
    config = {"not_null": ["id"], "duplicates": {"check": False}}
    results = run_checks(make_data(id=["1"]), config)
    assert [result.name for result in results] == ["Null values"]
