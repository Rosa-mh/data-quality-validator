# Debug log

Errors found while building the project, in the order they appeared.

The first full run of `ruff check`, `ruff format --check` and `pytest` (54 tests)
had no errors. Errors 1 to 3 were found afterwards by running the CLI by hand with
unusual input. Each one was reproduced with a failing test before it was fixed.

## 1. Crash when the config has a list where text is expected

- **Found with:** `data_types: {id: [integer]}` and `not_null: [[id]]`
- **Error:** `TypeError: unhashable type: 'list'`, with a traceback and exit code 1
- **Cause:** the config check assumed type names and column names were always text.
  Python cannot look up a list in a dictionary or in the column index. Exit code 1
  was also misleading, because it means "the data is invalid".
- **Fix:** `load_config` now checks that type names and column names are text. If
  not, the tool prints a short error and exits with code 2.
- **Test:** `test_bad_config_exits_2`

## 2. Report stops when the console cannot show a character

- **Found with:** a column named `日` and the output sent to a pipe on Windows
- **Error:** `'charmap' codec can't encode character '\u65e5'`, exit code 2
- **Cause:** Windows used the cp1252 encoding for the output, which does not include
  that character. `print` failed before the Markdown report was saved.
- **Fix:** `main` sets `errors="replace"` on the console output, so it prints `?`
  instead. The Markdown file is UTF-8 and keeps the original character.
- **Test:** `test_console_that_cannot_show_a_character_does_not_stop_the_report`

## 3. Numeric column name reported as missing when it exists

- **Found with:** `required_columns: [2024]` and a CSV with a `2024` column
- **Error:** `2024: column is missing`
- **Cause:** YAML reads `2024` as a number, but CSV headers are always text, so the
  two never matched.
- **Fix:** the column name check from error 1 also covers this. The message tells the
  user to add quotes: `"2024"`.
- **Test:** `test_bad_config_exits_2`

## 4. Ruff: line too long

- **Error:** `E501 Line too long (89 > 88)` in `cli.py`
- **Cause:** the error message added for errors 1 and 3 was one character over the
  limit.
- **Fix:** ran `ruff format`, which split the line.

## 5. First CI run failed: workflow file damaged when pasted

- **Found with:** the first run of the CI workflow on GitHub
- **Error:** the run failed because `ci.yml` on GitHub was not the same as the
  original file. The `- ` list markers and a `#` were missing.
- **Cause:** those characters were lost when the file was pasted into the GitHub web
  editor. In YAML, `- ` starts each item of a list (here, the workflow steps) and `#`
  starts a comment, so the structure of the file was broken.
- **Fix:** pasted the file again from the code block. The workflow then passed. The
  original `ci.yml` did not need any change.
