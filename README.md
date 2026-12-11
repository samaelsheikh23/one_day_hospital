# One Day Hospital 🏥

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

[**View One Day Hospital UI/UX Design**](https://www.figma.com/design/483lBrHYpPZJWtKciAKDhT/Untitled?node-id=2-4&t=IqXVDXfPqdIrD1St-1)

## 🛠️ Tech Stack

The project will be developed using the following main areas:

- **Frontend:** User interface development.
- **Backend:** Server-side logic, business rules, authentication, and data management.
- **UI/UX:** Interface design and user experience planning.
- **Database:** Storage and management of users, doctors, specialties, appointments, and related information.
- **Version Control:** Git and GitHub for source code management and team collaboration.

Specific technologies, frameworks, and database tools will be determined by the team later.

---

## 📂 Project Structure

```text
one_day_hospital/
├── src/                  # Application source code
├── tests/                # Automated tests
├── docs/
│   ├── diagrams/         # UML and system diagrams
│   └── adr/              # Architecture Decision Records
├── .github/
│   └── workflows/        # GitHub Actions workflows
├── .gitignore            # Files excluded from Git
├── README.md             # Project documentation
└── TEAM.md               # Team members and roles
```

The project structure may evolve as development progresses and the technology stack is finalized.

---

## 🚀 Installation and Setup

### Prerequisites

- A GitHub account.
- Git installed on your computer if you use the command-line method.
- Visual Studio Code or another code editor.

### Method 1: Clone Using CMD or Terminal

1. Open the project repository on GitHub.
2. Click **Code** and copy the HTTPS repository URL.
3. Open CMD or the terminal in VS Code.
4. Navigate to the directory where you want to save the project:

```bash
cd path/to/your/projects
```

5. Clone the repository. Replace the example URL with your actual repository URL:

```bash
git clone https://github.com/samaelsheikh23/one_day_hospital.git
```

6. Navigate to the project directory:

```bash
cd one_day_hospital
```

7. Open the project in Visual Studio Code:

```bash
code .
```

### Method 2: Download Using GitHub GUI

1. Open the project repository on GitHub.
2. Click the green **Code** button.
3. Select **Download ZIP**.
4. Extract the downloaded ZIP file.
5. Open the extracted project folder in Visual Studio Code or your preferred code editor.

**Note:** Downloading a ZIP file does not establish a Git connection to the original repository. Use `git clone` if you intend to contribute changes and synchronize them with GitHub.

### Running the Application

The application run commands and additional setup instructions will be added after the team finalizes the technology stack and implements the application.

---

## 🧪 Testing

The `tests/` directory will contain automated tests as development progresses.

Planned testing activities include:

- Authentication and authorization testing.
- Profile management testing.
- Appointment booking and availability validation.
- Prevention of duplicate appointment bookings.
- Appointment cancellation and rescheduling.
- Receptionist payment recording and confirmation.
- Role-based access control testing.

Testing frameworks and execution commands will be added after the technology stack is finalized.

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
