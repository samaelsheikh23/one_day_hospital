# Clinic Booking API

Base URL: `/api/`. JSON everywhere. Authenticated calls send `Authorization: Bearer <access>`.
Lists are paginated: `{count, next, previous, results}` (`?page=`, `?page_size=`).
Errors: `400` validation (`{field: [msg]}`), `401` no/expired token, `403` wrong role,
`404` not found *or not yours*, `409` state conflict (slot taken, invalid transition, last admin...).

## Run

```
pip install -r requirements.txt
# PostgreSQL is required (the double-booking guard is an exclusion constraint).
# The DB user must be able to CREATE EXTENSION btree_gist (the postgres superuser can).
python manage.py migrate
python manage.py seed_demo        # optional demo data, password Demo12345
python manage.py runserver
python manage.py test             # 82 tests, needs the same Postgres
```
Env overrides: `DB_NAME DB_USER DB_PASSWORD DB_HOST DB_PORT DJANGO_SECRET_KEY DJANGO_DEBUG
DJANGO_ALLOWED_HOSTS CORS_ALLOWED_ORIGINS EMAIL_BACKEND`. Emails (reset codes, invitations,
booking notices) print to the console until `EMAIL_BACKEND` points at SMTP.

## Roles
`patient`, `doctor`, `receptionist`, `admin`. "Staff" below = receptionist + admin.

## Auth (`/api/accounts/`)
| Method & path | Who | Notes |
|---|---|---|
| POST `login/` (also `/api/token/`) | public | `{email, password, portal?}` -> `{access, refresh, user}`. `portal` = expected role (patient/doctor/receptionist/admin); mismatch looks like a wrong password. Inactive/suspended/deleted accounts are refused. |
| POST `/api/token/refresh/` | public | `{refresh}` |
| POST `register/` | public | patient self-signup `{email, password, full_name, phone_number}` |
| GET/PATCH `me/` | any | profile + role profile. PATCH: `full_name, phone_number, national_id, patient_profile{...}`; changing `email` needs `current_password` |
| POST `change-password/` | any | `{current_password, new_password, confirm_password}` |
| POST `password-reset/request/` -> `verify/` -> `confirm/` | public | email a 6-digit code (10 min, 5 attempts); `{email}`, `{email, code}`, `{email, code, new_password}`. Always answers 200 on request. |

Password rule: >= `password_min_length` (default 8), one digit, one uppercase letter.

## Users (admin) `/api/accounts/users/`
GET list (`?role= &status= &q=` name/email/phone/ID like `REC-0024`; response adds `counts` per role),
POST create (any role; doctor needs a `doctor:{specialty, consultation_fee,...}` block; no password =>
invitation email with a code), GET/PATCH/DELETE `<id>/`, POST `<id>/reset-password/`,
POST `bulk/` `{ids, action: activate|deactivate|delete}`, GET `export/` (CSV).
Delete is **soft** (history is kept). Blocked while the user has upcoming appointments; the last
active admin can't be deleted, disabled or demoted. Role of doctor/patient accounts can't change.

## Patients `/api/accounts/patients/`
Staff: GET (`?q=` name/phone/ID/email), POST register (phone required, email optional),
GET `summary/`, GET/PATCH `<id>/`. Doctors: read-only, only patients they treated.
Medical fields (`blood_type, allergies, chronic_conditions, current_medications, medical_history`)
are hidden from receptionists everywhere; visible to the patient, their doctor and admins.

## Specialties `/api/specialties/` (public read, admin write)
CRUD; `doctor_count`; `doctor_ids` on save assigns doctors; DELETE -> 409 while doctors are
assigned; POST `<id>/reassign/` `{to}` moves them.

## Doctors `/api/doctors/`
| | |
|---|---|
| GET `/` `?specialty= &q=` | public: only approved + active doctors; admin sees all (`?status=`) |
| POST `/` | admin: account + profile in one call |
| GET `<id>/` | public (private fields for staff/self) |
| PATCH `<id>/` | admin (everything) or the doctor (bio, qualifications, languages, experience, fee, accepting, name/phone) |
| DELETE `<id>/` | admin, soft, 409 with upcoming bookings |
| GET `<id>/slots/?date=YYYY-MM-DD` | public. `status`: available / booked / blocked / past. Staff also get `appointment_id` |
| GET/PUT `<id>/schedule/` | read public; write admin or that doctor. PUT replaces all weekly windows `[{weekday 0=Mon..6=Sun, start_time, end_time, is_active}]`; returns `affected_appointments` (kept, but now outside hours) |
| GET/POST `<id>/overrides/`, DELETE `<id>/overrides/<oid>/` | day off / custom hours for one date; POST returns `affected_appointments` |
| GET/POST `<id>/blocked-slots/`, DELETE `.../<sid>/` | admin, receptionist, that doctor |
| GET `schedules/overview/?date=&specialty=&q=&include_slots=1` | staff/doctor: the "doctors' schedules" board |

Slots are computed (weekly windows -> date override -> doctor slot length -> blocked -> booked), never stored.

## Appointments `/api/appointments/`
Statuses: `pending -> confirmed -> completed`, and `pending|confirmed -> cancelled`.
Patients see their own, doctors their own, staff all.

| | |
|---|---|
| GET `/` | filters `status` (comma list) `doctor specialty patient date date_from date_to month q payment_status method scope=upcoming\|previous ordering=±start_at`; response adds `counts` for the tabs |
| POST `/` | `{doctor, start_at, reason_for_visit, patient?}` -> pending + unpaid. Patients book for themselves; staff must send `patient`. 409 if the slot is taken |
| GET `<id>/` | detail: history, payment, patient profile (medical redacted by role), visit record, `actions` the caller may take |
| POST `<id>/confirm/` | staff: patient arrived + payment recorded `{method: cash\|card, amount?, notes?}` -> confirmed (the only way to confirm) |
| POST `<id>/reschedule/` | patient (own) or staff `{start_at, reason}`; keeps status and payment |
| POST `<id>/cancel/` | patient (own, future), doctor (own = reject), staff `{reason, note, refund?}`; `reason`: patient_request, doctor_request, hospital, no_show, other. A paid record is preserved; `refund` is staff only |
| POST `<id>/complete/` | doctor (own) or staff; only from confirmed |
| GET/PUT `<id>/record/` | visit notes `{diagnosis, prescription, notes}`; write = treating doctor only |
| GET `export/` | staff CSV |
| GET `/api/medical-record/` | patient: own completed visits; doctor: `?patient=<id>`; admin |

Double booking is stopped twice: the availability check, and a PostgreSQL exclusion constraint
(`appointments_ex_doctor_no_overlap`) that decides races. Cancelling frees the slot.

## Payments (staff) `/api/payments/`
GET (paid receipts + unpaid visits; filters as appointments plus `payment_status`, `method`, `q` incl.
receipt `REC-2026-0001`), GET `summary/?month=YYYY-MM` (revenue, count, outstanding), GET `export/`.
Offline only: payments are created by `confirm/`. Receipt number = `REC-<year>-<payment id>`.

## Other
* `/api/notifications/` list (`?kind= &unread=1`, `counts`), `unread-count/`, POST `<id>/read/`, POST `read-all/`.
* `/api/dashboard/` payload depends on the caller's role.
* `/api/reports/<appointments|doctors|patients|payments|specialties>/?month=YYYY-MM` (admin) and `.../export/` (CSV).
* `/api/settings/public/` (open), `/api/settings/` (GET any user, PUT admin): `hospital_name, display_name,
  currency, default_slot_duration, booking_window_days, notify_patients, password_min_length`.
* `/api/settings/role-permissions/` (admin) the permission matrix shown on the Roles page.

## Known gaps
* The role-permission matrix is stored and served, but access rules in code are fixed per role;
  editing the matrix does not change what a role can do yet.
* Not built: per-user notification preferences, profile photos, visit-report PDF download,
  medical attachments, online payments (offline-only by design).
