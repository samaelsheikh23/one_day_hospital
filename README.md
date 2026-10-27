# One Day Hospital 🏥

## 📌 About the Project

**One Day Hospital** is a hospital appointment booking system designed to simplify the process of booking medical appointments and help hospital staff manage appointments efficiently.

The system provides different functionalities based on user roles: Patient, Doctor, and Receptionist.

## 🎯 Project Goals

- Simplify medical appointment booking.
- Allow patients to browse doctors and available appointment slots.
- Enable receptionists to manage and confirm appointments.
- Allow doctors to view their own appointments.
- Organize appointment management within the hospital.

## 👥 User Roles

### 1. Patient

- Browse medical specialties and doctors.
- View available appointment slots.
- Book appointments.
- View upcoming and previous appointments and their statuses.
- Cancel or reschedule appointments before confirmation.

### 2. Doctor

- View appointments assigned to them only.
- Access their appointment schedules.
- Manage their working hours and unavailable periods.
- Update appointment status to `Completed` after the examination.

### 3. Receptionist

- View appointments for all doctors.
- Search and filter appointments.
- Manage patient appointments.
- Create appointments for walk-in patients.
- Record offline payments.
- Confirm appointments after verifying payment.

## 🔄 Appointment Workflow

1. The patient browses medical specialties and doctors.
2. The patient selects a doctor and an available appointment slot, or searches by a preferred date and time.
3. The system checks availability, creates the booking with the `Booked` status, and reserves the selected slot.
4. Before confirmation, the patient can view, cancel, or reschedule the booking.
5. The patient visits the hospital and pays at the reception.
6. The receptionist records the offline payment and confirms the appointment.
7. The doctor conducts the examination.
8. The doctor marks the appointment as `Completed`.

### Appointment Statuses

- `Booked`: The booking has been created and is awaiting receptionist confirmation.
- `Confirmed`: The receptionist has verified the offline payment and confirmed the appointment.
- `Cancelled`: The appointment was cancelled before confirmation.
- `Completed`: The doctor has completed the examination.

### Important Notes

- The receptionist is responsible for confirming appointments after verifying payment.
- Patients can cancel or reschedule appointments only before confirmation.
- Receptionists can view and manage appointments for all doctors.
- Doctors can access appointments assigned to them only.
- The system must prevent two active bookings for the same doctor at the same time.
- Online payment may be added in a future release; the initial version supports offline payment recording.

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
git clone [https://github.com/USERNAME/REPOSITORY.git](https://github.com/samaelsheikh23/one_day_hospital.git)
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
