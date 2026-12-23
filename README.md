# One Day Hospital

[![CI](https://github.com/samaelsheikh23/one_day_hospital/actions/workflows/ci.yml/badge.svg)](https://github.com/samaelsheikh23/one_day_hospital/actions/workflows/ci.yml)

**[Open the website](https://samaelsheikh23.github.io/one_day_hospital/)** · [Figma design](https://www.figma.com/design/t7gxkRsnuK0ZUpGJP5uiXk/SWE_Project?node-id=30-5234&t=Dm5CWPaiUFxR4TWq-1) · [API health](https://one-day-hospital-sama23.vercel.app/api/health/) · [Run locally](#run-locally) · [Project team](TEAM.md)

One Day Hospital is a bilingual appointment system for in-person visits at Damanhour University Hospital. Patients can compare doctors, fees and available times. Reception staff manage bookings and receipts, and doctors record the outcome of each visit.

## Project structure

```text
one_day_hospital/
├── src/
│   ├── Frontend/              # Website and browser scripts
│   └── Backend/               # Django API, hospital assistant, services, models and migrations
├── tests/
│   ├── unit/                  # Isolated business rules
│   ├── integration/           # API, PostgreSQL and frontend tests
│   └── runner.py              # Django test discovery
├── docs/
│   ├── diagrams/              # PlantUML sources and exported diagrams
│   ├── adr/                   # Architecture decision records
│   ├── api/                   # REST endpoints and setup
│   ├── Lab01_Report/          # Collaboration report and screenshots
│   ├── UI/UX/                 # Figma link
│   └── *.md                   # Requirements, use cases and testing guides
├── .github/workflows/
│   ├── ci.yml                 # Lint, test, measure coverage and scan code
│   └── pages.yml              # Publish the frontend
├── .gitignore
├── .vercelignore
├── pyproject.toml             # Development tools and coverage threshold
├── requirements.txt           # Backend dependencies
├── start_hospital.bat
├── stop_hospital.bat
├── README.md
└── TEAM.md
```

In the booking flow, Django views and serializers handle HTTP requests, services apply business rules, and models handle storage. See the [component diagram](docs/diagrams/Layered%20Architecture.puml) and [architecture decision](docs/adr/ADR-001-layered-architecture.md).

## Book a visit

1. Open **Doctors** and search by name or specialty. Select **View Details** to see the doctor's qualifications, clinic, fee and availability.
2. Choose a date, time and visit type. Select **New Consultation**, **Follow-up Consultation** or **Walk-in Urgent**, then **Book Appointment**.
3. Sign in or register as a patient. The site keeps your selection while you sign in. Review the details and select **Confirm Booking** to reserve the slot.
4. Save the booking reference. Open **My Appointments** to review, reschedule or cancel an upcoming visit.

The clinic operates Saturday through Thursday, **9 AM to 10 PM, Cairo time**. Each doctor has an individual schedule. All consultations and payments take place at the clinic.

## Who can do what?

| Portal | Main tasks |
| --- | --- |
| Patient | Manage a profile and photo, book visits, read notifications and review completed visit records. |
| Doctor | Set availability, view assigned appointments, complete visits and enter diagnoses, prescriptions and notes. |
| Receptionist | Book walk-ins, manage the appointment queue, collect cash and review receipts. |
| Administrator | Manage accounts, doctors, specialties and clinic settings. Review appointments, payments and reports. |

Patients can register with an email address, a 14-digit Egyptian national ID or an Egyptian mobile number. Enter the same identifier and password to sign in. You can add an email later in **Edit Profile** for password recovery.

Staff sign in through **Staff Portal** in the footer using an account created by an administrator. The API enforces access by role and appointment ownership.

### Appointment and payment status

| Event | Result |
| --- | --- |
| A patient or receptionist books a free slot | The visit is `Pending`. The slot is reserved. |
| Reception selects **Collect Cash** and then **Confirm Payment** | The visit becomes `Confirmed`. The system records the payment and issues a receipt. |
| A patient or receptionist reschedules | The time changes. The booking reference and current payment status stay the same. |
| An upcoming visit is cancelled | The status becomes `Cancelled` and the slot reopens. Only receptionists and administrators can record a refund. |
| The doctor or authorized staff completes the visit | The confirmed visit becomes `Completed`. |

**Upcoming** groups pending and confirmed visits. PostgreSQL blocks overlapping active appointments for the same doctor, even when two people request the same slot at once.

## Architecture

| Component | Implementation | Hosting |
| --- | --- | --- |
| [Web interface](src/Frontend) | HTML, JavaScript, Tailwind CSS and Lucide icons. English and right-to-left Arabic with light and dark themes. | GitHub Pages |
| [REST API](src/Backend) | Django, Django REST Framework and JWT authentication | Vercel |
| [Scheduling and storage](src/Backend/appointments/models.py) | PostgreSQL with a `btree_gist` exclusion constraint for appointment conflicts | Supabase |
| [Optional assistant](src/Backend/core/assistant.py) | Django handles personal appointments locally. Patients can opt in to Gemini 3.1 Flash-Lite for general questions about the clinic. | Google Gemini API |

The published course dataset uses replacement identities. Sign in to those accounts with their assigned passwords. Google sign-in is available for personal accounts. To receive a one-time code, use an email address or phone number linked to your account.

### Frontend code map

[index.html](src/Frontend/index.html) loads the scripts in order with `defer`. They share a browser scope. [app.js](src/Frontend/app.js) starts the app, renders the active screen and connects its events. No bundler is required.

| Area | Files in [src/Frontend/js](src/Frontend/js) |
| --- | --- |
| Translation, validation and shared state | `i18n.js`, `utils.js`, `state.js` |
| HTTP requests, token refresh, data mapping and loading | `api.js`, `data.js` |
| Shared controls, theme, profile photos and navigation | `ui.js`, `navigation.js` |
| Doctor directory, contact form and booking dialogs | `directory.js`, `booking.js` |
| Screens and events for each portal | `patient.js`, `doctor.js`, `reception.js`, `admin.js` |
| Guest selection, registration, login and recovery | `auth.js`, `auth-events.js` |
| Assistant interface and history | `chatbot.js` |

## Run locally

Use **Python 3.14** and **PostgreSQL**. The following commands use Windows PowerShell. Django serves both the website and the API during local development.

### 1. Install the dependencies

```powershell
git clone https://github.com/samaelsheikh23/one_day_hospital.git
Set-Location one_day_hospital\src\Backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

### 2. Configure PostgreSQL

Create an empty local database named `clinic_booking_db` in pgAdmin or with `createdb`. Use a local database role that can install the `btree_gist` extension during migrations.

Edit `src/Backend/.env` using the [configuration template](src/Backend/.env.example). Set `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` and `DB_PORT` for your local database. If the shell already defines `DATABASE_URL`, Django uses that connection and skips the local file.

### 3. Start the site

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

Open [the local website](http://127.0.0.1:8000/). The [health endpoint](http://127.0.0.1:8000/api/health/) should return `{"status": "ok"}`. A new database starts without doctors. Expand the instructions below to add local accounts.

<details>
<summary>Optional local accounts</summary>

For an empty development database, run the following command after migrations to populate the directory and create accounts for each role. It prints shared development credentials. Use it only with a disposable local database and `DJANGO_DEBUG=True`.

```powershell
.\.venv\Scripts\python.exe manage.py seed_demo
```

</details>

## Tests and continuous integration

From `src/Backend`, run all tests with `.\.venv\Scripts\python.exe manage.py test`. For the commands below, open PowerShell in the **repository root** after setting up the backend. Unit tests run without a database. The full suite needs a local PostgreSQL role that can create a test database and install `btree_gist`.

Django uses a separate database named `test_<DB_NAME>`. If that name is already in use, choose a fresh local `DB_NAME` in the test shell before running the suite. Leave `DATABASE_URL` unset in that shell.

```powershell
$python = ".\src\Backend\.venv\Scripts\python.exe"
& $python -m pip install --group dev
& $python -m ruff check src/Backend tests
& $python src/Backend/manage.py check
& $python src/Backend/manage.py test tests.unit
& $python src/Backend/manage.py test tests.integration
```

To run both suites together and measure coverage, use the following commands from the repository root.

```powershell
& $python -m coverage run src/Backend/manage.py test
& $python -m coverage report
```

[CI](.github/workflows/ci.yml) runs on pushes and pull requests. It checks Python and JavaScript, runs the suite against PostgreSQL and requires at least **70% line coverage** across the backend service modules. A separate job scans the application with Semgrep. See the [test cases and boundaries](docs/test-design.md).

## Deployment

<details>
<summary>Optional integrations and deployment</summary>

| Feature | Configuration |
| --- | --- |
| Google sign-in | Set `GOOGLE_CLIENT_ID` and allow the frontend origin in the OAuth client. |
| Email codes | Set `OTP_SMTP_ENABLED=True` and supply the SMTP settings on the server. |
| Contact Us | Messages go to the hospital email in website settings. Set `CONTACT_US_SMTP_ENABLED=True` to use the server's SMTP settings when general email is disabled. A blank hospital email saves inquiries without forwarding them. IT Support uses `SUPPORT_EMAIL` separately. |
| SMS codes | Configure `HTTPSMS_API_KEY` and `HTTPSMS_FROM_NUMBER`. For a second SIM, set `HTTPSMS_FALLBACK_FROM_NUMBER`. Keep the Android phone online, grant SMS permission and enable outgoing messages for each sending SIM in httpSMS Settings. Carrier charges may apply. |
| Assistant | Set `ASSISTANT_PROVIDER=gemini` and `GEMINI_API_KEY` on the server. The default model is `gemini-3.1-flash-lite`. Use `rules` for directory answers only or `ollama` for a local model. |

The [Pages workflow](.github/workflows/pages.yml) publishes `src/Frontend` from `main`. [config.js](src/Frontend/config.js) points to the public API. Deploy Django separately on Vercel with `src/Backend` as the project root.

Set `DJANGO_DEBUG=False`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS` and the TLS database connection in `DATABASE_URL` on the server. Apply migrations when the schema changes. Keep environment files, credentials and database exports out of Git.

</details>

## Team and collaboration

Sama Elsheikh works on the backend, Ahmed Sawan on UI/UX and Menna Abd-Elkreem on the frontend. [TEAM.md](TEAM.md) lists the team and course details.

During [PR #4](https://github.com/samaelsheikh23/one_day_hospital/pull/4), `ahmed` and `main` changed the same project status line in `README.md`. The team compared both versions in GitHub's conflict editor, removed the conflict markers, committed the resolution and merged the pull request. See the [collaboration report and original screenshots](docs/Lab01_Report/Lab01_Report.md). Changes to `main` now require a pull request with one approval, including changes by administrators.

## Project documentation

| Area | Guide and evidence |
| --- | --- |
| Requirements | [30 user stories, acceptance criteria and MVP](docs/requirements.md) · [Issues](https://github.com/samaelsheikh23/one_day_hospital/issues?q=is%3Aissue%20-label%3Arefactor) · [Project board](https://github.com/users/samaelsheikh23/projects/2) |
| Use cases | [Booking scenario](docs/use-cases.md) · [Story traceability](docs/traceability.md) · [Use case diagram](docs/diagrams/use-case.png) · [Domain classes](docs/diagrams/domain-classes.png) |
| Workflow | [Booking sequence](docs/diagrams/sequence_diagram.puml) · [Payment sequence](docs/diagrams/payment-confirmation.puml) · [Visit states](docs/diagrams/state_diagram.puml) |
| Architecture | [Components](docs/diagrams/Layered%20Architecture.puml) · [Layered design](docs/adr/ADR-001-layered-architecture.md) · [Technology choices](docs/adr/ADR-002-technology-stack.md) |
| Implementation | [Interface design](docs/UI/UX/Figma_link) · [API reference](docs/api/README.md) · [PlantUML sources](docs/diagrams) |
| Testing | [Test design](docs/test-design.md) · [Unit tests](tests/unit) · [Integration tests](tests/integration) · [AI assistance log](docs/ai-log.md) |

Potential future work includes appointment reminders, waiting lists and online payments.
