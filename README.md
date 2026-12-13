# data-quality-validator

A small Python command line tool that checks a CSV file against rules written in a
YAML file. It prints a PASS/FAIL report, saves it as Markdown, and exits with code 1
when the data is not valid, so it can stop an automated pipeline.

All the data in `sample_data/` is dummy data.

Project presentation: [presentation.pptx](presentation.pptx)

## Key features

| Rule | What it checks |
| --- | --- |
| Required columns | The listed columns exist in the file |
| Data types | Values are a valid `string`, `integer`, `float`, `boolean` or `date` (YYYY-MM-DD) |
| Null values | The listed columns have no empty cells |
| Duplicate rows | Rows are not repeated, comparing whole rows or only some columns |
| Numeric ranges | Numbers are between a minimum and a maximum, both included |

- Errors include the line numbers in the CSV file.
- Every rule is optional: leave its section out of the YAML file to skip it.
- Mistakes in the config, such as a misspelled section, are reported and not ignored.

Exit codes:

| Code | Meaning |
| --- | --- |
| 0 | All checks passed |
| 1 | Validation failed |
| 2 | The tool could not run, for example because of a missing file or a wrong config |

## Project structure

```text
data-quality-validator/
├── .github/workflows/ci.yml     # CI/CD pipeline
├── config/rules.yaml            # Validation rules
├── sample_data/
│   ├── valid.csv                # Passes every check
│   └── invalid.csv              # Fails every check
├── src/data_quality_validator/
│   ├── __main__.py              # Allows "python -m data_quality_validator"
│   ├── cli.py                   # Loads the files and sets the exit code
│   ├── rules.py                 # One function per rule
│   └── report.py                # Console and Markdown reports
├── tests/
│   ├── test_rules.py            # Tests for each rule
│   └── test_cli.py              # Tests for exit codes, reports and bad input
├── DEBUG_LOG.md                 # Errors found and how they were fixed
├── pyproject.toml               # Package, pytest and ruff settings
├── presentation.pptx            # Project presentation
└── requirements.txt             # Dependencies
```

## Setup

You need Python 3.11 or later. Download or clone this repository, open a terminal in
its folder, and create a virtual environment.

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Linux or macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

`requirements.txt` installs pandas, PyYAML, pytest, ruff and this project itself.

## Usage

Run these commands from the project folder, with the virtual environment active.

```bash
python -m data_quality_validator sample_data/valid.csv
python -m data_quality_validator sample_data/invalid.csv --config config/rules.yaml --output report.md
```

`--config` and `--output` are optional. The values above are their defaults.

Output for `invalid.csv`:

```text
Data quality report: invalid.csv (7 rows)

[FAIL] Required columns
       - order_date: column is missing
[FAIL] Data types
       - quantity: 1 value(s) are not a valid integer (line(s) 4)
       - order_date: cannot check type, column is missing
[FAIL] Null values
       - customer: 1 empty value(s) (line(s) 3)
       - price: 1 empty value(s) (line(s) 8)
[FAIL] Duplicate rows
       - 1 row(s) repeat an earlier row, comparing order_id (line(s) 5)
[FAIL] Numeric ranges
       - quantity: 1 value(s) above the maximum of 100 (line(s) 6)
       - price: 1 value(s) below the minimum of 0 (line(s) 7)

Result: FAIL (5 of 5 checks failed)
Report saved to report.md
```

### Rules file

This is the content of `config/rules.yaml`, without its comments:

```yaml
required_columns: [order_id, customer, quantity, price, order_date]
data_types:
  order_id: integer
  customer: string
  quantity: integer
  price: float
  order_date: date
not_null: [order_id, customer, price]
duplicates:
  check: true
  subset: [order_id]
ranges:
  quantity: {min: 1, max: 100}
  price: {min: 0}
```

### Known limits

- Only blank cells and cells with just spaces count as null. Text such as `NA` is a
  normal value.
- The range check skips values that are not numbers. List those columns in
  `data_types` too, so they are reported there.
- Line numbers are wrong after a quoted cell that contains a line break.
- If two columns have the same name, only the first one is checked.

## Tests and code style

```bash
pytest
ruff check .
ruff format --check .
```

There are 59 tests. They cover passing and failing cases for each rule, the exit
codes, the saved report, and wrong config or CSV files.

## CI/CD pipeline

The GitHub Actions workflow in `.github/workflows/ci.yml` has two jobs. Both use Ubuntu
and Python 3.13.

### CI: the `test` job

It runs on every push and pull request. The steps are:

1. Check out the code.
2. Set up Python, with a cache for pip downloads.
3. Install `requirements.txt`.
4. Run `ruff check`, `ruff format --check` and `pytest`.
5. Validate `valid.csv`, which must exit with code 0.
6. Validate `invalid.csv`, which must exit with code 1. Any other code fails the job.
   This proves that the tool really detects bad data.
7. Upload the Markdown reports as an artifact called `data-quality-reports`. This step
   runs even if an earlier one failed.

### CD: the `release` job

It runs only for tags that start with `v`, and only if the `test` job passed. The steps
are:

1. Check that the tag matches the version in `pyproject.toml`. For example, version
   `1.0.0` needs the tag `v1.0.0`. If they are different, the job fails.
2. Build the package: a wheel (`.whl`) and a source archive (`.tar.gz`).
3. Attach both files to the GitHub Release of that tag. If the release does not exist
   yet, the job creates it.

This is the only job with permission to write to the repository. The package is
published on GitHub Releases only, not on PyPI.

### How to publish a version

1. Set the new `version` in `pyproject.toml`, upload the change to the main branch and
   wait for CI to pass.
2. On the GitHub page of the repository, open **Releases** and choose
   **Draft a new release**.
3. Create a new tag with a `v` and the same version, for example `v1.0.0`, with the
   main branch as its target.
4. Add a title and choose **Publish release**. This creates the tag, which starts the
   workflow.
5. When the workflow finishes, check that the `.whl` and `.tar.gz` files are in the
   release. GitHub also adds its own "Source code" files to every release.

## How the LLM agent was used

This project was built with Claude Code, using the Claude Opus 5.5 model. The agent
wrote the code, tests, workflow and documentation from my prompts. I approved the plan
before it wrote any code, and I put the CI workflow on GitHub myself.

Summary of the core prompts:

1. **Plan and build the tool.** Build a small CLI that validates a CSV file against
   YAML rules for required columns, data types, null values, duplicate rows and
   numeric ranges. It prints a PASS/FAIL report, saves it as Markdown and exits with
   code 1 on failure. The prompt also set the folder structure, the dependencies, and
   pytest tests for each rule. It asked the agent to show a plan first, run ruff and
   pytest, fix any errors, log them in `DEBUG_LOG.md`, and keep the code simple enough
   for me to explain.
2. **Approve the plan.** I approved it without changes.
3. **Create the CI workflow.** Run on push and pull request, with ruff, pytest and the
   CLI on both sample files. The invalid file must exit with code 1. Upload the report
   as an artifact, use current major versions of the official actions, and explain
   each step.
4. **Document the project.** Add the CI error to `DEBUG_LOG.md` and write this README,
   stating only things that really happened.
5. **Add CD.** Add a release job that runs only on `v` tags after the tests pass, checks
   the version, builds the package and attaches it to a GitHub Release, whether or not
   the release already exists. Only that job can write to the repository. Set the
   version to 1.0.0 and update this README.

## Problem-solving process

The first full run of ruff and pytest had no errors, so the agent also ran the tool by
hand with unusual input. That showed three bugs the tests had missed. For each one, it
wrote a failing test first, then fixed the code and ran all the tests again.

| Problem | Cause | Fix |
| --- | --- | --- |
| Crash when the config had a list where text was expected | The config check assumed all names were text | Check the names and exit with code 2 and a short message |
| The report was not saved when the console could not show a character | Windows used the cp1252 encoding for the output | Print `?` in the console and keep the real character in the Markdown file |
| A column called `2024` was reported as missing | YAML read it as a number, but CSV headers are text | Ask the user to write the name in quotes |
| Ruff reported a line that was too long | An error message added during the fixes | Run `ruff format` |
| The first CI run on GitHub failed | `ci.yml` lost its `- ` list markers and a `#` when I pasted it into the web editor | Paste the file again from the code block |

The main lesson is that passing tests only cover the cases someone thought of. Running
the tool by hand with unusual input found the bugs that the first tests did not.

See [DEBUG_LOG.md](DEBUG_LOG.md) for the full details.
