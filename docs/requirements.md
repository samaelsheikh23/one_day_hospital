# One Day Hospital 🏥

## 1. Project Overview

One Day Hospital is a hospital appointment booking system that helps patients find doctors and available appointment slots, book and manage appointments, and view appointment statuses. Doctors manage availability and view their own schedules. Receptionists manage appointments and record offline payments. Administrators manage user accounts, doctors, and medical specialties.

### 1.1 Project Goals
- Make it easier for patients to find doctors and book appointments.
- Prevent two patients from booking the same doctor at the same time.
- Let patients view appointment details and status.
- Help doctors manage availability and view their schedules.
- Let receptionists manage bookings and confirm appointments after recording payment at the hospital.
- Let administrators manage users, doctors, and specialties.

### 1.2 User Roles
- **Patient:** registers, logs in, manages profile information, searches for doctors and slots, books appointments, and views or manages their own pending appointments.
- **Doctor:** manages availability and views only their own appointments.
- **Receptionist:** manages appointments across doctors, records offline payments, confirms appointments, and marks appointments as completed after examination.
- **Admin:** manages user accounts and roles, doctors, and medical specialties.

---

## 2. User Stories and MoSCoW Priorities

User stories use the format: **As a [role], I want [goal], so that [benefit].**

### US-01 — User Registration
**Priority:** Must Have  
As a visitor, I want to create an account, so that I can use the appointment booking system.

### US-02 — User Login and Authentication
**Priority:** Must Have  
As a registered user, I want to log in securely, so that I can access the system according to my role.

### US-03 — Manage Profile Information
**Priority:** Should Have  
As a patient, I want to complete and update my profile, so that my personal and contact information is accurate.

### US-04 — Role-Based Access Control
**Priority:** Must Have  
As a system owner, I want each user to access only the functions allowed for their role, so that protected information and operations remain secure.

### US-05 — Browse Medical Specialties
**Priority:** Must Have  
As a patient, I want to browse medical specialties, so that I can find the type of doctor I need.

### US-06 — View Available Doctors
**Priority:** Must Have  
As a patient, I want to view doctors in a selected specialty, so that I can choose a suitable doctor.

### US-07 — View Doctor Profile
**Priority:** Should Have  
As a patient, I want to view a doctor's profile and specialty, so that I can make an informed choice.

### US-08 — Search Available Appointment Slots
**Priority:** Must Have  
As a patient, I want to search available appointment slots by date and time, so that I can find a slot that suits me.

### US-09 — Book an Appointment
**Priority:** Must Have  
As a patient, I want to book an available appointment slot, so that I can arrange a visit with a doctor.

### US-10 — Prevent Double Booking
**Priority:** Must Have  
As a patient, I want the system to prevent a slot from being booked by more than one patient, so that my appointment time is reserved correctly.

### US-11 — View My Appointments and Track Status
**Priority:** Must Have  
As a patient, I want to view my appointments and their statuses, so that I know whether each appointment is pending, confirmed, cancelled, or completed.

### US-12 — Manage a Pending Appointment
**Priority:** Must Have  
As a patient, I want to cancel or reschedule my appointment while it is still pending, so that I can change my plans before the receptionist confirms it.

### US-13 — Manage Availability Schedule
**Priority:** Must Have  
As a doctor, I want to manage my available dates and times, so that patients can book slots when I am available.

### US-14 — View Personal Appointments
**Priority:** Must Have  
As a doctor, I want to view only appointments assigned to me, so that I can manage my own schedule.

### US-15 — View Appointment Details
**Priority:** Must Have  
As an authorized doctor or receptionist, I want to view appointment details, so that I can handle the appointment correctly.

### US-16 — View Daily Schedule
**Priority:** Should Have  
As a doctor, I want to view my appointments for a selected day, so that I can organize my daily work.

### US-17 — View All Doctors' Appointments
**Priority:** Must Have  
As a receptionist, I want to view appointments for all doctors, so that I can coordinate bookings across the hospital.

### US-18 — Search and Filter Appointments
**Priority:** Should Have  
As a receptionist, I want to search and filter appointments by date, doctor, patient, or status, so that I can find a booking quickly.

### US-19 — Manage Appointment Requests at Reception
**Priority:** Must Have  
As a receptionist, I want to create and update appointments, including walk-in appointments, so that bookings made at the hospital are recorded in the system.

### US-20 — Confirm Appointment and Record Offline Payment
**Priority:** Must Have  
As a receptionist, I want to record the patient's offline payment and then confirm the appointment, so that an appointment is confirmed only after payment has been received.

### US-21 — Mark Appointment as Completed
**Priority:** Must Have  
As a receptionist, I want to mark an appointment as completed after the patient has had the examination, so that the appointment status remains accurate.

### US-22 — Manage User Accounts and Roles
**Priority:** Must Have  
As an admin, I want to manage user accounts and assign roles, so that system access is controlled correctly.

### US-23 — Manage Doctors and Specialties
**Priority:** Must Have  
As an admin, I want to add, update, and manage doctor and specialty information, so that the directory available to patients stays accurate.

### US-24 — Receive Appointment Notifications
**Priority:** Could Have  
As a patient, I want to receive appointment notifications, so that I can be reminded about relevant appointment updates.

### US-25 — View Basic Hospital Summaries
**Priority:** Could Have  
As an admin, I want to view basic summaries of appointment activity, so that I can understand the hospital's booking activity.

### US-26 — Online Payment
**Priority:** Won't Have (for the first version)  
As a patient, I want to pay online for an appointment, so that I can complete payment remotely. This feature is excluded from the MVP; payment is recorded offline at the hospital.

### US-27 — Reset a Forgotten Password
**Priority:** Should Have  
As a registered user, I want to verify my identity with a six-digit code sent to my registered email address and set a new password, so that I can regain access to my account.

### US-28 — Write a Visit Report
**Priority:** Should Have  
As the treating doctor, I want to record the diagnosis, prescription, and clinical notes for a confirmed visit, so that I can refer to the treatment plan at the patient's next appointment.

### US-29 — View My Medical Records
**Priority:** Should Have  
As a patient, I want to review the diagnoses, prescriptions, and notes from my completed visits, so that I can follow my doctor's instructions after leaving the hospital.

### US-30 — Contact the Hospital
**Priority:** Could Have  
As a visitor, I want to send an inquiry to the hospital through the Contact Us form, so that the hospital team can reply to my email without requiring me to create an account.

---

## 3. Acceptance Criteria — Top 5 User Stories

Acceptance criteria use Given/When/Then. Each story includes a successful and a failure scenario.

### US-01 — User Registration

**Scenario 1: Successful registration**
- **Given** a visitor is on the registration page and enters valid required information that is not already registered
- **When** the visitor submits the registration form
- **Then** the system creates the account and displays a success message

**Scenario 2: Registration rejected**
- **Given** a visitor enters missing or invalid information, or uses an email address already registered
- **When** the visitor submits the registration form
- **Then** the system does not create a duplicate or invalid account and displays a clear validation message

### US-02 — User Login and Authentication

**Scenario 1: Successful login**
- **Given** a registered user enters the correct login credentials
- **When** the user submits the login form
- **Then** the system authenticates the user and provides access appropriate to the user's role

**Scenario 2: Login rejected**
- **Given** a user enters an incorrect email or password
- **When** the user submits the login form
- **Then** the system denies access and displays a general error message without revealing sensitive authentication details

### US-08 — Search Available Appointment Slots

**Scenario 1: Available slots are found**
- **Given** a patient selects a specialty or doctor and a date or time range
- **When** the patient searches for available slots
- **Then** the system displays matching slots that are available for booking

**Scenario 2: No matching slots**
- **Given** no slots match the patient's search criteria
- **When** the patient searches
- **Then** the system displays a clear “no available slots” message and allows the patient to change the search criteria

### US-09 — Book an Appointment

**Scenario 1: Successful booking**
- **Given** a logged-in patient selects a slot that is still available
- **When** the patient confirms the booking request
- **Then** the system creates the appointment with status **Pending** and shows the appointment details

**Scenario 2: Slot is no longer available**
- **Given** another patient has already booked the selected slot
- **When** the patient attempts to book it
- **Then** the system rejects the booking and asks the patient to select another available slot

### US-20 — Confirm Appointment and Record Offline Payment

**Scenario 1: Payment recorded and appointment confirmed**
- **Given** a pending appointment exists and the patient has paid at the hospital
- **When** the receptionist records the payment and confirms the appointment
- **Then** the system stores the payment record and changes the appointment status to **Confirmed**

**Scenario 2: Payment has not been recorded**
- **Given** an appointment is pending and no payment has been recorded
- **When** the receptionist attempts to confirm the appointment
- **Then** the system prevents confirmation and explains that payment must be recorded first

---

## 4. Non-Functional Requirements (NFRs)

These are proposed measurable targets for the first version. Validate them with the instructor/project stakeholders and test them against the final implementation.

### NFR-01 — Performance
For normal expected usage, at least 95% of standard page and search requests should return a response within **3 seconds**, excluding unusually slow network connections and external services.

### NFR-02 — Security
All authenticated and role-restricted operations must enforce authorization on the server side. A user must not be able to access another user's protected data or perform actions outside their assigned role.

### NFR-03 — Usability
A first-time patient should be able to complete the main flow—find a doctor, select an available slot, and submit a booking—in **5 minutes or less** during a basic usability test, without assistance.

### NFR-04 — Availability
During the agreed project demonstration/testing period, the application should be available for at least **99%** of scheduled test time, excluding planned maintenance.

### NFR-05 — Data Integrity
The system must not create more than one active appointment for the same doctor and time slot, including when two booking requests arrive at nearly the same time.

### NFR-06 — Input Validation and Error Handling
All required form fields must be validated before data is saved. Invalid submissions must show a clear error message and must not save incomplete or invalid records.

---

## 5. Business Rules

1. A patient must be logged in to book or manage their appointments.
2. A new patient booking has the status **Pending**.
3. The receptionist records payment made at the hospital; the appointment becomes **Confirmed** only after payment is recorded.
4. A patient can cancel or reschedule an appointment only while its status is **Pending**.
5. Appointment statuses are **Pending**, **Confirmed**, **Cancelled**, and **Completed**.
6. The system must prevent two active bookings for the same doctor and time slot.
7. Doctors can view and manage only their own appointments and availability.
8. Receptionists can view appointments across doctors and manage reception bookings.
9. Only authorized administrators can manage user roles, doctor records, and specialty records.
10. Online payment is excluded from the first version (MVP).

---

## 6. MVP Scope Using MoSCoW

### Must Have
- User registration and login.
- Role-based access control.
- Browse specialties and available doctors.
- Search available appointment slots.
- Book an appointment.
- Prevent double booking.
- View personal appointments and appointment statuses.
- Cancel or reschedule a pending appointment.
- Doctor availability management.
- Doctor's personal appointment list and appointment details.
- Receptionist access to appointments across doctors.
- Receptionist appointment creation/update, including walk-ins.
- Record offline payment and confirm an appointment.
- Mark an appointment as completed.
- Admin management of user accounts/roles, doctors, and specialties.

### Should Have
- Manage profile information.
- View doctor profiles.
- View daily schedule.
- Search and filter appointments.
- Reset a forgotten password with an email verification code.
- Write a visit report with the diagnosis, prescription, and clinical notes.
- View medical records from completed visits.

### Could Have
- Appointment notifications.
- Basic hospital summaries/reports.
- Contact the hospital through the public inquiry form.

### Won't Have in the MVP
- Online payment. It may be considered for a future version.

---

## 7. GitHub Issues and Project Board

Track each of the 30 stories as a [GitHub issue](https://github.com/samaelsheikh23/one_day_hospital/issues?q=is%3Aissue%20-label%3Arefactor) with a MoSCoW label. The [project board](https://github.com/users/samaelsheikh23/projects/2) uses five columns. The [traceability table](traceability.md) links the written Must Have scope to the use cases, classes and code.

1. **Backlog**
2. **To Do**
3. **In Progress**
4. **Review**
5. **Done**

Move issues across the board as work progresses. Mark an issue Done only after implementation and its relevant acceptance criteria have been checked.

---

## 8. Definition of Done

A user story is considered Done when:
- Its requirements and acceptance criteria are understood.
- The functionality is implemented.
- Input validation and relevant error cases are handled.
- Access permissions are checked where applicable.
- The team has reviewed the code through a pull request.
- The acceptance criteria have been tested.
- The related GitHub Issue and Project board status have been updated.

---

## 9. Assumptions and Notes

- This document describes the proposed scope for the first version of One Day Hospital.
- Performance, availability, and usability numbers are proposed targets, not measured results.
- Online payment and notifications are not required for the MVP.
- Final details may be adjusted after instructor or stakeholder feedback.
