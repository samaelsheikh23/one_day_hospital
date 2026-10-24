# One Day Hospital 🏥

## 📌 About the Project

**One Day Hospital** is a hospital appointment booking system designed to simplify the process of booking medical appointments and help hospital staff manage appointments efficiently.

The system provides different functionalities based on three user roles: Patient, Doctor, and Receptionist.

## 🎯 Project Goals

- Simplify medical appointment booking.
- Allow patients to browse medical specialties, doctors, and available appointment slots.
- Enable receptionists to manage and confirm appointments.
- Allow doctors to view their own appointments.
- Prevent multiple patients from booking the same doctor's time slot.
- Organize appointment management within the hospital.

## 👥 User Roles

### 1. Patient

- Register and log in to the system.
- Complete and manage their profile.
- Browse medical specialties and doctors.
- View available appointment slots.
- Book appointments.
- View upcoming, confirmed, and cancelled appointments.
- Cancel or reschedule appointments before confirmation.

### 2. Doctor

- View appointments assigned to them only.
- Access their appointment schedules.
- View relevant patient and appointment information.
- Update appointment status after the examination.

### 3. Receptionist

- View appointments for all doctors.
- Manage patient appointments.
- Record offline payments.
- Confirm appointments after payment.
- Update appointment records when necessary.

## 🔄 Appointment Workflow

1. The patient logs in or creates a new account.
2. The patient completes their profile if required.
3. The patient selects a medical specialty and browses the available doctors.
4. The patient selects a doctor and an available appointment slot.
5. The system creates the booking and reserves the selected slot to prevent double booking.
6. The patient visits the hospital and pays at the reception.
7. The receptionist records the payment and confirms the appointment.
8. The doctor conducts the examination.
9. The appointment is marked as completed.

### Important Notes

- The receptionist is responsible for confirming appointments.
- Patients can cancel appointments before confirmation.
- Patients can manage their bookings before confirmation, subject to the system's rules.
- Receptionists can view appointments for all doctors.
- Doctors can access appointments assigned to them only.
- Online payment may be added in a future release.

## 🛠️ Tech Stack

The project will be developed using the following main areas:

- **Frontend:** User interface development.
- **Backend:** Server-side logic, business rules, and data management.
- **UI/UX:** Interface design and user experience planning.

*Specific technologies and frameworks will be determined later.*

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
├── lab01_screenshots/    # Lab 01 evidence screenshots
├── .gitignore            # Files excluded from Git
├── README.md             # Project documentation
├── TEAM.md               # Team members and roles
└── ClinicBook_Lab01_Report_with_Screenshots.md
                          # Lab 01 report
```

## 📑 Lab 01 Report: Git & Team Collaboration

This report documents the GitHub collaboration practices implemented during Software Engineering Lab 01 for the One Day Hospital project.

### 📌 Report Overview

The report covers the following activities:

- **Branch Protection:** Configuring a protection rule for the `main` branch, requiring pull requests and at least one approval.
- **Pull Requests:** Documenting the team's pull requests and merged contributions.
- **Merge Conflict:** Explaining how a conflict was created in `README.md` when two branches modified the same project-status line.
- **Conflict Resolution:** Describing how the conflict was resolved using GitHub's conflict-resolution editor and how the pull request was successfully merged.
- **Screenshots & Evidence:** Providing screenshots of the branch protection settings, pull requests, merge conflict, resolution process, and successful merge.

### 📂 View the Report

Read the complete report, including screenshots and evidence:

👉 [**Lab 01 Report – Branch Protection, Pull Requests & Merge Conflict**](./ClinicBook_Lab01_Report_with_Screenshots.md)

**Note:** Keep the report file and the `lab01_screenshots/` folder in the repository so that all screenshots display correctly on GitHub.

## 🚀 Installation and Setup

### Prerequisites

- A GitHub account.
- Git installed on your computer (for the CMD method).
- A code editor such as Visual Studio Code.

### Method 1: Clone Using CMD

1. Open the project repository on GitHub.
2. Click **Code** and copy the HTTPS repository URL.
3. Open CMD or the terminal in VS Code.
4. Navigate to the directory where you want to save the project:

   ```bash
   cd path/to/your/projects
   ```

5. Clone the repository:

   ```bash
   git clone https://github.com/USERNAME/REPOSITORY.git
   ```

   Replace `USERNAME/REPOSITORY` with the actual GitHub repository path.

6. Enter the project directory:

   ```bash
   cd REPOSITORY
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
- Enhanced appointment management.
- Additional patient and staff features.
- Improved user interface and experience.
- Appointment reminders and notifications.

## 👥 Project Team

Want to know more about the project members and their roles?

Check out [TEAM.md](./TEAM.md) to see the team members and their responsibilities.

## 📄 License

To be determined.

---

**Project Name:** One Day Hospital  
**Project Type:** Hospital Appointment Booking System  
**Project Status:** In Development
