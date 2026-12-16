# One Day Hospital 🏥

[Open the bilingual booking demo](https://samaelsheikh23.github.io/one_day_hospital/) · [API status](https://one-day-hospital-sama23.vercel.app/api/health/)

Use fictional details only. Appointments and cash receipts are simulated. If the free service is asleep, the first request can take about a minute. The site works independently of any local computer.

## 1. Project Overview

**One Day Hospital** is a hospital appointment booking system designed to simplify medical appointment booking and help hospital staff manage appointments efficiently.

The system allows patients to browse medical specialties, explore doctors and their available appointment slots, book appointments, and manage their bookings before confirmation. Doctors manage their availability and view their assigned appointments, while receptionists manage appointments, record offline payments, and confirm bookings. Administrators manage users, roles, specialties, appointments, and system settings.

### 1.1 Project Goals

- Simplify medical appointment booking.
- Help patients find doctors based on specialty and availability.
- Prevent multiple patients from booking the same doctor at the same time.
- Allow patients to cancel or reschedule pending appointments.
- Help receptionists manage appointments for all doctors.
- Support offline payment recording and appointment confirmation.
- Allow doctors to manage their availability and view their own appointments.
- Provide administrators with full system management capabilities.
- Protect user and patient information through role-based access control.

### 1.2 System Users

#### 1. Patient

- Register, log in, and manage their account.
- Complete and update their profile.
- Browse medical specialties and doctors.
- View available appointment slots.
- Book appointments with a selected doctor or based on suitable available times.
- View their appointments and track their statuses.
- Reschedule or cancel pending appointments.
- Receive notifications about appointment bookings, confirmations, cancellations, and rescheduling.

#### 2. Doctor

- Register, log in, and manage their account without requiring prior Admin approval.
- Complete and update their professional profile.
- Manage available appointment slots.
- View appointments assigned to them only.
- View relevant patient information and appointment schedules.
- Update appointment status to Completed after examination.

#### 3. Receptionist

- Register or log in and manage their account.
- View appointments for all doctors.
- Search and filter appointments by doctor, date, or status.
- Create appointments for patients, including walk-in patients.
- Record offline payments.
- Confirm appointments after verifying payment.
- Update appointment statuses according to their permissions.
- Assist with appointment management and notify patients of relevant changes.

#### 4. Admin

- Log in to the administrative dashboard.
- Create, view, update, and deactivate user accounts.
- Manage user roles and permissions.
- Manage doctors and medical specialties.
- View and manage all appointments.
- Manage system settings.
- View reports and statistics.
- Supervise the system and enforce access control policies.

### 1.3 Main Appointment Workflow

1. The patient logs in or registers a new account.
2. The patient completes or updates their profile if necessary.
3. The patient selects a medical specialty.
4. The system displays doctors in the selected specialty.
5. The patient chooses a specific doctor or searches for doctors based on suitable available times.
6. The patient selects an available appointment slot.
7. The system checks availability and prevents conflicting bookings.
8. The appointment is created with the status `Pending`.
9. The patient can reschedule or cancel the appointment while it remains Pending.
10. The patient visits the clinic and pays offline.
11. The receptionist records the payment and confirms the appointment.
12. The patient receives a notification about the appointment confirmation.
13. After the examination, the receptionist updates the appointment status to `Completed`.

Receptionists can also create appointments for patients. Doctors manage their own available slots, and administrators supervise the overall system.

### 1.4 Appointment Statuses

| Status | Meaning |
|---|---|
| `Pending` | The appointment has been booked but has not yet been confirmed by the receptionist. |
| `Confirmed` | The receptionist has verified and recorded the offline payment and confirmed the appointment. |
| `Cancelled` | The appointment has been cancelled before confirmation. |
| `Completed` | The examination has finished and the appointment is marked as completed. |

**Note:** Appointment status and appointment timing are different. For example, a Confirmed appointment may still be scheduled for a future date.

### 1.5 Main Business Rules

- Every user must have a role that determines their permissions.
- A doctor cannot have two appointments booked for the same time slot.
- The system must verify slot availability before creating or rescheduling an appointment.
- A patient can manage or cancel an appointment only while its status is Pending.
- A receptionist confirms an appointment only after verifying and recording the offline payment.
- A receptionist is responsible for updating the appointment status to Completed after the examination.
- Doctors can access only their own appointments and the relevant information of their patients.
- Patients can view and manage only their own appointments.
- Receptionists can access and manage appointments for all doctors.
- Doctors can manage their available appointment slots.
- Admins have full administrative permissions over users, roles, specialties, appointments, settings, and reports.
- The system sends notifications for relevant booking, cancellation, rescheduling, and confirmation events.
- Access permissions must be enforced by the backend, not only by hiding interface elements.
- Online payment is not included in the initial version.

### 1.6 MVP Scope

The Minimum Viable Product (MVP) includes:

- User registration, login, and logout.
- Role-based access control for Patient, Doctor, Receptionist, and Admin.
- Profile management and password changes.
- Browsing medical specialties and doctors.
- Doctor availability management.
- Appointment booking, viewing, cancellation, and rescheduling.
- Prevention of conflicting appointment bookings.
- Receptionist appointment management and offline payment recording.
- Appointment confirmation and status management.
- Notifications for relevant appointment events.
- Admin management of users, roles, specialties, appointments, settings, and reports.

Features such as online payment, SMS or WhatsApp reminders, waiting lists, ratings and reviews, and prescriptions are outside the initial MVP scope.

---
## 🎨 UI/UX Design

The complete UI/UX design of One Day Hospital is available on Figma.

[**View One Day Hospital UI/UX Design**]([https://www.figma.com/design/483lBrHYpPZJWtKciAKDhT/Untitled?node-id=2-4&t=IqXVDXfPqdIrD1St-1](https://www.figma.com/design/t7gxkRsnuK0ZUpGJP5uiXk/SWE_Project?node-id=30-5234&t=Dm5CWPaiUFxR4TWq-1))

## Running the application

The frontend uses HTML, JavaScript and CSS. Django REST Framework provides the API. PostgreSQL enforces the appointment overlap constraint with `btree_gist`.

### Local development

1. Install Python 3.14 and PostgreSQL. Create a database named `clinic_booking_db` and allow your development user to install `btree_gist`.
2. Open PowerShell in the repository root and run the commands below. Set the local database credentials in `.env` before migrating.

```powershell
cd src/Backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver
```

Visit [the local site](http://127.0.0.1:8000/). The optional development dataset uses shared test passwords. Never run `seed_demo` against a hosted database. To run tests, use `.\.venv\Scripts\python.exe manage.py test` with a local PostgreSQL user that can create test databases.

### Hosted demo

- GitHub Actions publishes `src/Frontend` from `main` to GitHub Pages. `config.js` contains the public Vercel origin. Never add database credentials to the frontend.
- The Django API runs on Vercel Hobby with the Django framework preset and `src/Backend` as the project root. Deploy from the repository root with `vercel deploy --prod --project one-day-hospital-sama23`. The backend deployment is independent of the Pages workflow.
- Apply `python manage.py migrate` with the intended database environment before releasing schema changes. On an empty demonstration database only, `python manage.py seed_public_demo` initializes the directory with sign-in disabled until passwords are set. Redeployments preserve data.
- Supabase hosts PostgreSQL. Django uses a dedicated login with a private `hospital` schema and `hospital, extensions` search path. The `btree_gist` extension is in `extensions`. Keep the schema outside the Data API and deny public access. Use the TLS session pooler URL as `DATABASE_URL` in Vercel. Keep `DJANGO_SECRET_KEY` in Vercel as well. Set `DJANGO_DEBUG=False`, `DJANGO_ALLOWED_HOSTS=one-day-hospital-sama23.vercel.app` and `CORS_ALLOWED_ORIGINS=https://samaelsheikh23.github.io`.
- For this demo, the database requires an empty `plain_password` column. New passwords are hashed by Django. The demo supports passwords, Google sign-in and one-time codes for registered email addresses and phone numbers. The demo accounts use fictional addresses. Use their passwords instead of requesting delivery to a fictional destination.
- Set the public web OAuth client ID as `GOOGLE_CLIENT_ID` in Vercel. The Google client must allow the JavaScript origin `https://samaelsheikh23.github.io`. For SMTP codes use `OTP_SMTP_ENABLED=True`, the SMTP connection settings and a Gmail app password. Other mail remains disabled in the hosted demo. Configure httpSMS credentials in Vercel and keep its Android gateway connected. SMS uses the configured mobile plan.
- For general questions, users can opt in to Llama 3.3 on Cloudflare Workers AI. The Worker in `src/Assistant` requires a shared secret stored outside Git. Use `wrangler deploy` from that directory for Worker changes. The app falls back to directory and appointment data if generation is unavailable. For local generative replies, install Ollama and run `ollama pull qwen3:4b-instruct`. Set `ASSISTANT_PROVIDER=ollama` in the local `.env`.

See [API documentation](src/Backend/docs/API.md), [project requirements](docs/requirements.md) and [diagrams](docs/diagrams).

---

## 🔮 Future Improvements

- Online payment integration.
- SMS and WhatsApp appointment reminders.
- Waiting list management.
- Patient ratings and reviews.
- Electronic prescriptions.
- Enhanced reporting and analytics.
- Additional hospital management features.

---

## 👥 Project Team

Want to know more about the project members and their roles?

Check out [TEAM.md](./TEAM.md) to see the team members and their responsibilities.

---

## 📄 License

To be determined.

---

**Project Name:** One Day Hospital  
**Project Type:** Hospital Appointment Booking System  
**Project Status:** In Development  
**Course:** Software Engineering  
**Version:** 1.0 (MVP Planning)
