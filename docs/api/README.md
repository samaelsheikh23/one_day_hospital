# Clinic Booking API

Base URL: `/api/`. JSON everywhere. Authenticated calls send `Authorization: Bearer <access>`.
Lists are paginated: `{count, next, previous, results}` (`?page=`, `?page_size=`).
Errors: `400` validation (`{field: [msg]}`), `401` no/expired token, `403` wrong role,
`404` not found *or not yours*, `409` state conflict (slot taken, invalid transition, last admin...).

## Run

Run these commands from `src/Backend` with the virtual environment active. See the [local setup guide](../../README.md#run-locally) for PostgreSQL configuration.

```
pip install -r requirements.txt
# PostgreSQL is required (the double-booking guard is an exclusion constraint).
# The DB user must be able to CREATE EXTENSION btree_gist (the postgres superuser can).
python manage.py migrate
python manage.py seed_demo        # optional local demo data only
python manage.py test             # discovers both suites in the repository's tests/ directory
python manage.py runserver
```
Env overrides: `DB_NAME DB_USER DB_PASSWORD DB_HOST DB_PORT DJANGO_SECRET_KEY DJANGO_DEBUG
DJANGO_ALLOWED_HOSTS CORS_ALLOWED_ORIGINS EMAIL_BACKEND`. Emails (reset codes, invitations,
booking notices) print to the console until `EMAIL_BACKEND` points at SMTP.

## Login methods

The public settings endpoint exposes `email_enabled`, `phone_otp_enabled` and `google_oauth_enabled`. Sender credentials stay on the server.

- `POST /api/accounts/email-otp/request/` accepts `email` and optionally `portal`. Only an active account in the selected portal receives an email.
- `POST /api/accounts/login-otp/request/` accepts `phone_number` and optionally `portal`. The gateway can queue the SMS before the device sends it.
- For httpSMS, pass the returned `delivery_token` to `POST /api/accounts/login-otp/status/` within two minutes. The response contains only `status`. A message can be `pending`, `sent`, `delivered` or `failed`. Only `delivered` confirms receipt. A failed delivery invalidates that code. A temporary lookup error returns `unknown` and leaves the code usable. A used or replaced code returns `unavailable`.
- Replace `request/` with `verify/` and send the same fields plus `code` to get access and refresh tokens. Login and password recovery use separate single-use codes. Codes expire after ten minutes and five failed attempts.
- Allow one minute between requests. Each account can request up to five SMS codes and ten email login codes in 24 hours. The installation caps SMS requests at `OTP_SMS_DAILY_LIMIT` (default 20) for the same period.
- `POST /api/accounts/oauth/google/` accepts the Google access token and selected portal. The server verifies the application and email before assigning a session.

## Hospital assistant

Without a provider or Gemini key, Django defaults to local Ollama. To use it, install Ollama on the Django host and run
`ollama pull qwen3:4b-instruct` once. Keep Ollama running when serving the site.
`OLLAMA_BASE_URL` defaults to `http://127.0.0.1:11434`. Set `OLLAMA_MODEL` to use a different installed model.
Keep this service on the backend. The browser only calls Django.

`POST /api/assistant/chat/` accepts `message`, optional `session_id` and `lang` (`ar` or `en`).
The result includes `reply`, `source`, `actions`, `suggestions` and `session_id`.
Use `GET` or `DELETE` with `?session_id=...` to read or clear the current account's conversation.
The server keeps a transcript until cleared. Local Ollama receives a short conversation history and public clinic information.
Personal appointment lookups use authenticated database queries (`source=appointments`) and the resulting records are omitted from model history.
If inference is unavailable, built-in booking help responds with `source=database`.

The hosted assistant uses `ASSISTANT_PROVIDER=gemini`. Set `GEMINI_API_KEY` in the server environment. The default `GEMINI_MODEL` is `gemini-3.1-flash-lite`. Public settings expose the provider name and the opt-in flag.

Only an explicit `use_ai: true` allows a general question and the public clinic directory to go to the Gemini API. Keep personal and medical information out of these questions. Chat history and personal appointment lookups stay on the server. Generated replies have `source=gemini`. Missing credentials, quota errors and timeouts fall back to directory answers.

Set `ASSISTANT_PROVIDER=rules` to disable model calls.

## Roles
`patient`, `doctor`, `receptionist`, `admin`. "Staff" below = receptionist + admin.

## Auth (`/api/accounts/`)
| Method & path | Who | Notes |
|---|---|---|
| POST `login/` (also `/api/token/`) | public | Send `password` and one of `email`, `national_id` or `phone_number`. Numeric identifiers are for patients. Optional `portal` must match the account role. Returns `{access, refresh, user}`. |
| POST `/api/token/refresh/` | public | `{refresh}` |
| POST `register/` | public | Send `full_name`, `password` and at least one of `email`, `national_id` (14 digits) or `phone_number` (11 Egyptian mobile digits). Each supplied identifier must be unique. Omitted email is stored as NULL. |
| GET/PATCH `me/` | any | profile + role profile. PATCH: `full_name, phone_number, national_id, profile_photo, preferences, patient_profile{...}, doctor_profile{...}`; changing `email` needs `current_password` |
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
Specialties may share a name. Use IDs for selection and reassignment.
Each row includes `doctor_count`. On save, `doctor_ids` assigns doctors. DELETE returns 409
while doctors are assigned. POST `<id>/reassign/` with `{to}` moves them.

## Doctors `/api/doctors/`

Directory entries include the original `full_name` and the read-only display name `full_name_ar`.
The Arabic interface uses the latter for display and search. Account edits keep the original spelling.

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

New doctors start with Saturday–Thursday hours of 09:00–22:00 in Cairo time.
A whole visit must fit inside clinic hours. A 30-minute visit can start as late as 21:30.
Slots are computed using weekly windows, date overrides, visit duration, blocked slots and bookings.

## Appointments `/api/appointments/`
All visits take place at the clinic. `visit_type` accepts `new` (default), `follow_up`, or `urgent`.
`channel` identifies where the appointment was booked. Rescheduling keeps the visit type and notes.

Statuses: `pending -> confirmed -> completed`, and `pending|confirmed -> cancelled`.
Patients see their own, doctors their own, staff all.

| | |
|---|---|
| GET `/` | filters `status` (comma list) `doctor specialty patient date date_from date_to month q payment_status method scope=upcoming\|previous ordering=±start_at`; response adds `counts` for the tabs |
| POST `/` | `{doctor, start_at, visit_type?, reason_for_visit?, patient?}` -> pending + unpaid. Patients book for themselves; staff must send `patient`. 409 if the slot is taken |
| GET `<id>/` | detail: history, payment, patient profile (medical redacted by role), visit record, `actions` the caller may take |
| POST `<id>/confirm/` | staff record an offline payment `{method: cash\|card, amount?, notes?}` -> confirmed (the only way to confirm) |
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

## Profile storage and limitations
* The role-permission matrix is stored and served, but access rules in code are fixed per role;
  editing the matrix does not change what a role can do yet.
* The profile endpoint stores preferences and a JPEG, PNG or WebP data URL. Send an empty
  string as `profile_photo` to remove the photo.
* Hosted accounts use Django password hashes. The hosted database requires an empty
  `plain_password` column. The legacy plaintext option is restricted to isolated local development and tests.
* Visit-report PDF downloads, medical attachments and online payments are unavailable.
