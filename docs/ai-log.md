# AI assistance log

## Repository structure and testing

OpenAI Codex reorganized the local project using the course repository example and lab materials. This entry covers the repository layout and testing work.

| Work | Changes | Verification |
| --- | --- | --- |
| Test discovery | Moved the existing Django tests to `tests/integration` and kept the original `manage.py test` command working. | All 141 existing tests passed before and after the move on temporary PostgreSQL databases. |
| Unit tests | Added 18 tests for booking dates, clinic settings, slot availability and patient email. | Ran the unit suite without a database. Three tests also failed as expected when the corresponding behavior was changed in memory. |
| CI and documentation | Added a GitHub Actions workflow, configured Ruff and coverage.py, and updated the project map and links. | Local checks passed for Django, Ruff and JavaScript syntax. All 159 tests passed with 92.66% service line coverage. The hosted workflow and Semgrep job remain unverified. |

The three temporary changes bypassed the booking window, skipped the patient email and lowered the minimum visit length to four minutes. The test harness restored each rule immediately after the check.
