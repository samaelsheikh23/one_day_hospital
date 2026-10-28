# One Day Hospital 🏥

## 1. Project Overview

**One Day Hospital** is a hospital appointment booking system designed to simplify the process of booking medical appointments and help hospital staff manage appointments efficiently.

The system allows patients to browse medical specialties, view doctors and their available appointment slots, book appointments, and manage their bookings before confirmation. Receptionists manage appointments for all doctors, record offline payments, and confirm bookings. Doctors can view and manage only their own appointments.

### 1.1 Project Goals

- Simplify the process of booking medical appointments.
- Allow patients to find doctors based on their medical specialty and availability.
- Prevent multiple patients from booking the same doctor at the same time.
- Allow patients to cancel or reschedule bookings before confirmation.
- Help receptionists manage appointments for all doctors.
- Support offline payment recording and appointment confirmation.
- Allow doctors to view and update the status of their own appointments.
- Protect patient information through role-based access control.

### 1.2 System Users

**1. Patient**
- Register and log in.
- Complete and update their profile.
- Browse medical specialties and doctors.
- View available appointment slots.
- Book, view, cancel, and reschedule appointments according to the booking rules.

**2. Doctor**
- Complete their professional profile.
- View appointments assigned to them only.
- View appointment schedules and necessary patient information.
- Mark appointments as completed after examination.
- Manage their working schedule according to the hospital's approved procedures.

**3. Receptionist**
- View appointments for all doctors.
- Search and filter appointments.
- Create bookings for walk-in patients.
- Record offline payments.
- Confirm appointments after verifying payment.
- Manage appointment information according to their permissions.

### 1.3 Main Appointment Workflow

1. The patient registers or logs in.
2. The patient completes their profile if necessary.
3. The patient selects a medical specialty.
4. The system displays doctors in the selected specialty.
5. The patient chooses a doctor or searches based on suitable available times.
6. The patient selects an available date and time.
7. The system checks availability and reserves the selected slot.
8. The appointment is created with the status `Booked`.
9. The patient visits the clinic and pays offline.
10. The receptionist records the payment and confirms the appointment.
11. After the examination, the doctor marks the appointment as `Completed`.

### 1.4 Appointment Statuses

| Status | Meaning |
|---|---|
| `Booked` | The appointment slot is reserved, but the receptionist has not confirmed the booking yet. |
| `Confirmed` | The receptionist has verified the offline payment and confirmed the appointment. |
| `Cancelled` | The appointment has been cancelled before confirmation. |
| `Completed` | The patient has attended the appointment and the examination is finished. |

### 1.5 Main Business Rules

- A doctor cannot have two appointments booked for the same time slot.
- The system must check slot availability before creating or rescheduling an appointment.
- A patient can cancel or reschedule an appointment only while its status is `Booked`.
- A receptionist confirms an appointment after verifying and recording the offline payment.
- A doctor can access only appointments assigned to that doctor.
- A receptionist can access appointments for all doctors.
- Patients can view and manage only their own appointments.
- Online payment is not included in the first version of the system.
- Access permissions must be enforced by the backend, not only by hiding interface elements.

### 1.6 MVP Scope

The Minimum Viable Product (MVP) includes authentication, patient profiles, specialty and doctor browsing, appointment booking, appointment cancellation and rescheduling before confirmation, receptionist appointment management, offline payment recording, and doctor appointment management.

Features such as online payment, SMS or WhatsApp reminders, waiting lists, ratings and reviews, prescriptions, and advanced analytics are outside the initial MVP scope.

## 🛠️ Tech Stack

The project will be developed using the following main areas:

- **Frontend:** User interface development.
- **Backend:** Server-side logic, business rules, and data management.
- **UI/UX:** Interface design and user experience planning.

*Specific technologies, frameworks, and database tools will be determined by the team later.*

## 📂 Project Structure

```text
one-day-hospital/
├── src/                  # Application source code
├── tests/                # Automated tests
├── docs/
│   ├── diagrams/         # System diagrams
│   └── adr/              # Architecture Decision Records
├── .github/
│   └── workflows/        # GitHub Actions workflows
├── .gitignore            # Files excluded from Git
├── README.md             # Project documentation
└── TEAM.md               # Team members and roles
```


## 🚀 Installation and Setup

### Prerequisites

- A GitHub account.
- Git installed on your computer (for the CMD method).
- A code editor such as Visual Studio Code.

### Method 1: Clone Using CMD

1. Open the repository on GitHub.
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

6. Enter the cloned project directory. Replace `REPOSITORY` with the actual folder name:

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

**Note:** Downloading a ZIP file does not create a Git connection to the original repository. Use `git clone` if you intend to contribute changes and synchronize them with GitHub.

## 🧪 Testing

The `tests/` directory will contain project tests as development progresses.

Testing tools and execution commands will be added after the technology stack is finalized.

## 🔮 Future Improvements

- Online payment integration.
- Enhanced appointment management and reporting.
- Additional patient and staff features.
- Improved user interface and user experience.

## 👥 Project Team

Want to know more about the project members and their roles?

Check out [TEAM.md](./TEAM.md) to see the team members and their responsibilities.

## 📄 License

To be determined.

---

**Project Name:** One Day Hospital  
**Project Type:** Hospital Appointment Booking System  
**Project Status:** In Development
