# Contributing to One Day Hospital

## Branches and commits

- Start from an up-to-date `main`. If a task has an assigned branch, fetch it and preserve its history. Use a short lowercase name with hyphens for new branches, such as `codex/47-share-slot-checks`.
- Record one problem and its acceptance criteria per issue. Label code improvements `refactor` and keep product stories separate.
- Use `type(scope): short imperative summary (#issue)`. For example, `refactor(appointments): share slot validation (#47)`. Common types include `feat`, `fix`, `test`, `refactor`, `docs` and `chore`.
- Capture existing behavior with a test before changing it. Keep formatting in a separate commit when it affects unrelated files.

## Naming and responsibilities

- Python uses `snake_case` for functions, modules and variables, `PascalCase` for classes, and `UPPER_SNAKE_CASE` for constants. Start test names with `test_` and describe the expected outcome.
- JavaScript uses `camelCase` for functions and variables, `PascalCase` for classes and `kebab-case` for script filenames. Keep user-facing text available in English and Arabic.
- Keep request handling in views, validation and conversion in serializers, and appointment transitions in services. See the [architecture decision](docs/adr/ADR-001-layered-architecture.md).
- Express units in names such as `GATEWAY_TIMEOUT_SECONDS`. Use timezone-aware datetimes for appointments.

## Install the development tools

Run these PowerShell commands at the repository root with Python 3.14 and Git. Skip the first command if the backend virtual environment already exists.

```powershell
python -m venv src/Backend/.venv
$python = '.\src\Backend\.venv\Scripts\python.exe'
& $python -m pip install -r requirements-dev.txt
& $python -m pre_commit install --install-hooks --allow-missing-config
```

Install the hook once per clone. [The hook](.pre-commit-config.yaml) runs Ruff lint and format checks on staged Python files. It stops a failing commit so you can review fixes and stage them again. [Development requirements](requirements-dev.txt) and both hooks pin the same Ruff version.

## Check Python changes

```powershell
& $python -m ruff check .
& $python -m ruff format --check .
& $python -m pre_commit run --all-files
```

For automatic fixes, run `& $python -m ruff check --fix .` and `& $python -m ruff format .`. Inspect `git diff` and stage only the intended files.

[Ruff settings](ruff.toml) target Python 3.14 with a 110-character line length, single quotes and sorted imports. Generated migration files are excluded to keep historical migrations stable.

| Exception | Reason |
| --- | --- |
| `RUF012` in models | Django reads shared schema declarations such as `Meta.indexes`, ordering and constraints from the class. |
| `RUF012` in serializer and view files | Django REST Framework reads class-level fields, extra keyword arguments and permission lists. Keep request-specific mutable state on instances. |
| `BLE001` at the invitation boundary in [accounts/services.py](src/Backend/accounts/services.py) | A mail backend can raise different exceptions. Keep the newly created account and report the invitation failure. |
| `BLE001` at the email login boundary in the same service | Invalidate a code on any delivery failure and return a consistent error to the user. |

## Run tests locally

Follow [the PostgreSQL setup](README.md#2-configure-postgresql). Use a local role with permission to create a test database and install `btree_gist`. Check that `DATABASE_URL` does not point at a shared database. Keep credentials, live patient data and database exports out of Git.

Run these commands from the repository root. Django uses a separate test database. Delivery tests use mocked HTTP and an in-memory outbox.

```powershell
$env:OTP_SMTP_ENABLED = 'False'
$env:CONTACT_US_SMTP_ENABLED = 'False'
$env:EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
Push-Location src/Backend
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run --noinput
.\.venv\Scripts\python.exe -m coverage run --branch --source=accounts,appointments,core,notifications,reports,schedules,specialties manage.py test --keepdb --noinput
.\.venv\Scripts\python.exe -m coverage report
Pop-Location
```

For a focused run from `src/Backend`, use `.\.venv\Scripts\python.exe manage.py test accounts.test_sms appointments.test_cancellation appointments.tests --keepdb`.

## Pull request checklist

- [ ] Explain the problem, any behavior changes, and how to reproduce the test results.
- [ ] Link each resolved issue using `Closes #<number>`. Reference unrelated stories without closing them.
- [ ] Run the checks above. Include a regression test for each changed rule and cover relevant failure paths.
- [ ] Update the [design notes](docs/patterns.md), [class diagram](docs/diagrams/class-diagram.puml) and [refactoring log](docs/refactoring-log.md) when the corresponding design changes.
- [ ] Check the diff for secrets, local files, broad formatting and accidental schema changes.
- [ ] Open a pull request against `main`. Ask a teammate to review it, resolve feedback and verify the checks before merging.
