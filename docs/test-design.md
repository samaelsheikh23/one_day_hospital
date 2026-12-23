# Test design

Run the [test commands](../README.md#tests-and-continuous-integration) from the repository root. Django discovers both suites through [ProjectTestRunner](../tests/runner.py).

## Clinic settings

The [settings tests](../tests/unit/test_settings.py) check the limits in [the settings service](../src/Backend/core/services.py). Each row covers an input class. The numeric cases include the boundaries and their closest neighbors.

| Setting | Input class | Values | Expected result |
| --- | --- | --- | --- |
| Booking window in days | Below minimum | 0 | Reject |
| Booking window in days | Valid integer | 1, 2, 30, 364, 365 | Keep the supplied value |
| Booking window in days | Above maximum | 366 | Reject |
| Booking window in days | Wrong type | `True`, `"30"`, `1.5` | Reject |
| Default slot length in minutes | Below minimum | 4 | Reject |
| Default slot length in minutes | Valid integer | 5, 6, 30, 239, 240 | Keep the supplied value |
| Default slot length in minutes | Above maximum | 241 | Reject |

## Appointment times and notifications

The [booking window tests](../tests/unit/test_appointments.py) fix the local date at January 1, 2027 and the window at 30 days. January 31 at 23:59 in Cairo passes the date check. February 1 at 00:00 fails it, even though both timestamps fall on January 31 in UTC. The schedule check separately determines whether a doctor works at the requested time.

The [slot tests](../tests/unit/test_schedules.py) supply a fixed list of slots. Missing and past slots raise validation errors. Booked and blocked slots raise conflicts. When a patient reschedules, the availability check excludes the original appointment.

The [notification tests](../tests/unit/test_notifications.py) replace the database setting and mail sender with mocks. They check the recipient and verify that delivery stops when notifications are disabled or the account has no email address.

## Integration and coverage

The [integration suite](../tests/integration) exercises the Django API, database and frontend assets. The [booking tests](../tests/integration/test_appointments.py) check that PostgreSQL rejects an overlapping visit even when the availability check previously returned a free slot. The [frontend tests](../tests/integration/test_frontend.py) fetch the page, image and scripts through Django.

[Coverage configuration](../pyproject.toml) measures executable lines in `src/Backend/*/services.py` across both suites. The report lists missing lines for each module and fails below 70% overall.
