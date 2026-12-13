"""Build the console and Markdown versions of the report."""

from data_quality_validator.rules import CheckResult


def status(passed: bool) -> str:
    return "PASS" if passed else "FAIL"


def console_report(file_name: str, row_count: int, results: list[CheckResult]) -> str:
    lines = [f"Data quality report: {file_name} ({row_count} rows)", ""]
    for result in results:
        lines.append(f"[{status(result.passed)}] {result.name}")
        lines.extend(f"       - {error}" for error in result.errors)
    failed = sum(not result.passed for result in results)
    lines += [
        "",
        f"Result: {status(failed == 0)} ({failed} of {len(results)} checks failed)",
    ]
    return "\n".join(lines)


def markdown_report(file_name: str, row_count: int, results: list[CheckResult]) -> str:
    passed = all(result.passed for result in results)
    lines = [
        "# Data quality report",
        "",
        f"- **File:** {file_name}",
        f"- **Rows:** {row_count}",
        f"- **Result:** {status(passed)}",
        "",
        "| Check | Status |",
        "| --- | --- |",
    ]
    lines.extend(f"| {result.name} | {status(result.passed)} |" for result in results)
    if not passed:
        lines += ["", "## Errors"]
        for result in results:
            if not result.passed:
                lines += ["", f"### {result.name}", ""]
                lines.extend(f"- {error}" for error in result.errors)
    return "\n".join(lines) + "\n"
