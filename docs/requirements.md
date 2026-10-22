# One Day Hospital — Requirements Documentation

## 1. Project Overview

One Day Hospital is a web-based hospital appointment management system that allows patients to request appointments, doctors to manage their schedules, and receptionists to manage and confirm bookings.

### User Roles
- Patient
- Doctor
- Receptionist

### Core Business Rules
1. Patients can request appointments with available doctors.
2. New appointment requests must have a `Pending` status.
3. Receptionists can confirm pending appointments after verifying the patient's visit and offline payment.
4. Patients can cancel their appointments while their status is `Pending`.
5. Doctors can view only their assigned appointments.
6. Receptionists can view appointments for all doctors.
7. The system must prevent conflicting confirmed appointments.
8. Online payment is outside the scope of the initial release.

---

## 2. User Stories

### US-01: User Registration
**Priority:** Must Have

As a new patient, I want to create an account using my personal information so that I can access the hospital's services and manage my appointments.

### US-02: User Login
**Priority:** Must Have

As a registered user, I want to log in using my email and password so that I can securely access the features available for my role.

### US-03: Role-Based Access Control
**Priority:** Must Have

As a system administrator, I want users to have role-based permissions so that patients, doctors, and receptionists can access only the features relevant to their responsibilities.

### US-04: View Available Doctors
**Priority:** Must Have

As a patient, I want to view available doctors and their specialties so that I can choose the doctor who best meets my medical needs.

### US-05: View Doctor Profile
**Priority:** Should Have

As a patient, I want to view a doctor's professional profile so that I can learn about their specialty and decide whether to book an appointment.

### US-06: Book an Appointment
**Priority:** Must Have

As a patient, I want to select a doctor, date, and available time slot so that I can request a medical appointment at a convenient time.

### US-07: View My Appointments
**Priority:** Must Have

As a patient, I want to view my appointments and their current statuses so that I can keep track of my bookings.

### US-08: Cancel a Pending Appointment
**Priority:** Must Have

As a patient, I want to cancel my pending appointment request so that I can change my plans before the receptionist confirms my booking.

### US-09: Manage Personal Profile
**Priority:** Should Have

As a patient, I want to view and update my personal information so that my account details remain accurate and up to date.

### US-10: View Personal Appointments
**Priority:** Must Have

As a doctor, I want to view the appointments assigned to me so that I can organize my schedule and prepare for consultations.

### US-11: Manage Availability Schedule
**Priority:** Must Have

As a doctor, I want to manage my available working hours and appointment slots so that patients can request appointments during my working schedule.

### US-12: View Appointment Details
**Priority:** Must Have

As a doctor, I want to view the details of my assigned appointments so that I can access the information needed to prepare for each consultation.

### US-13: View Daily Schedule
**Priority:** Should Have

As a doctor, I want to view my appointments in a daily schedule so that I can organize consultations and manage my time effectively.

### US-14: View All Doctors' Appointments
**Priority:** Must Have

As a receptionist, I want to view appointment schedules for all doctors so that I can coordinate bookings and manage hospital operations efficiently.

### US-15: Confirm Appointment and Offline Payment
**Priority:** Must Have

As a receptionist, I want to confirm an appointment after verifying the patient's visit and offline payment so that the booking becomes officially confirmed.

### US-16: Manage Appointment Requests
**Priority:** Must Have

As a receptionist, I want to review and manage pending appointment requests so that I can process bookings and maintain an accurate appointment schedule.

### US-17: Search and Filter Appointments
**Priority:** Should Have

As a receptionist, I want to search and filter appointments by patient, doctor, date, or status so that I can find specific bookings quickly.

### US-18: Prevent Double Booking
**Priority:** Must Have

As a hospital administrator, I want the system to prevent conflicting confirmed appointments for the same doctor and time slot so that scheduling remains accurate.

### US-19: Track Appointment Status
**Priority:** Must Have

As a hospital staff member, I want every appointment to have a clearly defined status so that I can understand and manage its progress throughout the booking process.

### US-20: Receive Appointment Notifications
**Priority:** Could Have

As a patient, I want to receive notifications when my appointment status changes so that I know whether my booking has been confirmed or cancelled.

---

## 3. Acceptance Criteria — Gherkin

### US-01: User Registration

**Scenario 1: Successful registration**
- Given a new patient does not have an existing account
- When the patient submits the registration form with valid information
- Then the system creates the account and displays a success message

**Scenario 2: Duplicate email**
- Given an account already exists with the entered email
- When the patient submits the registration form
- Then the system rejects the registration and displays a validation message

**Scenario 3: Missing required fields**
- Given the patient has left required fields empty
- When the patient submits the registration form
- Then the system identifies the missing fields and prevents account creation

**Scenario 4: Invalid email**
- Given the patient enters an invalid email format
- When the patient submits the registration form
- Then the system displays an email validation error

**Scenario 5: Password confirmation mismatch**
- Given the password and confirmation password do not match
- When the patient submits the registration form
- Then the system displays an error and does not create the account

### US-06: Book an Appointment

**Scenario 1: Successful booking**
- Given a patient is logged in and a doctor has an available time slot
- When the patient selects the doctor, date, and time and submits the request
- Then the system creates an appointment with a Pending status

**Scenario 2: Slot is unavailable**
- Given the selected time slot is no longer available
- When the patient submits the booking request
- Then the system rejects the request and asks the patient to select another slot

**Scenario 3: Patient is not authenticated**
- Given a visitor is not logged in
- When the visitor attempts to submit an appointment request
- Then the system requests authentication before proceeding

**Scenario 4: Missing appointment information**
- Given the patient has not selected a doctor, date, or time
- When the patient submits the booking form
- Then the system displays validation errors and does not create the appointment

**Scenario 5: Successful booking is recorded**
- Given the patient submits a valid request for an available slot
- When the system successfully saves the appointment
- Then the appointment appears in the patient's appointments list with a Pending status

### US-08: Cancel a Pending Appointment

**Scenario 1: Successful cancellation**
- Given a patient owns an appointment with a Pending status
- When the patient requests cancellation
- Then the system changes the appointment status to Cancelled

**Scenario 2: Attempt to cancel a confirmed appointment**
- Given the appointment has a Confirmed status
- When the patient attempts to cancel it through the patient interface
- Then the system rejects the cancellation

**Scenario 3: Attempt to cancel another patient's appointment**
- Given the appointment belongs to another patient
- When the patient attempts to cancel it
- Then the system denies access and preserves the appointment status

**Scenario 4: Cancel an already cancelled appointment**
- Given the appointment already has a Cancelled status
- When the patient requests cancellation again
- Then the system prevents a duplicate cancellation action

**Scenario 5: Cancel a pending appointment and release its slot**
- Given a pending appointment occupies a reservable slot
- When the patient cancels the appointment
- Then the system updates the status and makes the slot available again when appropriate

### US-15: Confirm Appointment and Offline Payment

**Scenario 1: Successful confirmation**
- Given a patient has visited the hospital, payment has been verified, and the appointment is Pending
- When the receptionist confirms the appointment
- Then the system changes its status to Confirmed and records the confirmation

**Scenario 2: Payment has not been verified**
- Given an appointment is Pending and offline payment has not been verified
- When the receptionist attempts to confirm the appointment
- Then the system prevents confirmation until payment is verified

**Scenario 3: Appointment already confirmed**
- Given the appointment has a Confirmed status
- When the receptionist attempts to confirm it again
- Then the system prevents a duplicate confirmation

**Scenario 4: Appointment has been cancelled**
- Given the appointment has a Cancelled status
- When the receptionist attempts to confirm it
- Then the system rejects the invalid status transition

**Scenario 5: Unauthorized user attempts confirmation**
- Given the current user does not have receptionist permissions
- When the user attempts to confirm an appointment
- Then the system denies the action and preserves the appointment status

### US-18: Prevent Double Booking

**Scenario 1: Slot is already confirmed**
- Given a doctor has a Confirmed appointment for a specific time slot
- When another patient attempts to book the same doctor and slot
- Then the system rejects the conflicting booking

**Scenario 2: Two patients request the same slot**
- Given two patients submit requests for the same available slot simultaneously
- When the backend processes both requests
- Then the system prevents conflicting confirmed appointments and enforces slot availability rules

**Scenario 3: Booking a different available slot**
- Given a doctor has another available time slot
- When a patient requests that slot
- Then the system allows the request if all booking rules are satisfied

**Scenario 4: Cancelled appointment releases a slot**
- Given a slot becomes available after a pending appointment is cancelled
- When another patient requests that slot
- Then the system can accept the request if the slot remains available

**Scenario 5: Availability changes before submission**
- Given a patient selected a slot that is no longer available
- When the patient submits the booking request
- Then the system checks availability again and rejects the conflicting request

---

## 4. Non-Functional Requirements (NFRs)

### NFR-01: Performance
The system shall return appointment search results within 2 seconds for at least 95% of requests under the agreed normal test load.

**Verification:** Test searches against a dataset containing at least 10,000 appointment records.

### NFR-02: Security
The backend shall deny all unauthorized access attempts covered by the role-based authorization test suite.

**Verification:** Test protected endpoints using patient, doctor, and receptionist accounts, including attempts to access another user's records.

### NFR-03: Usability
At least 90% of representative test users shall complete the patient appointment booking flow without assistance.

**Verification:** Conduct usability testing and record successful task completion.

### NFR-04: Availability
The production system shall target 99.5% monthly availability, excluding planned maintenance.

**Verification:** Calculate monthly availability using monitoring records.

### NFR-05: Data Integrity
The system shall prevent conflicting confirmed appointments for the same doctor and time slot, including simultaneous booking requests.

**Verification:** Run concurrent booking tests and verify appointment records.

### NFR-06: Privacy
Patients shall only be able to access their own personal information and appointments. Doctors shall only access appointment information authorized for their role.

**Verification:** Run role-based access and data ownership tests.

### NFR-07: Compatibility
The web application shall support the latest stable versions of Chrome, Edge, and Firefox.

**Verification:** Perform browser compatibility tests.

### NFR-08: Error Handling
The system shall display understandable error messages without exposing passwords, stack traces, or sensitive internal details.

**Verification:** Test invalid inputs, unauthorized requests, and simulated server errors.

---

## 5. MVP Scope

The Minimum Viable Product shall include the following Must Have User Stories:

- US-01: User Registration
- US-02: User Login
- US-03: Role-Based Access Control
- US-04: View Available Doctors
- US-06: Book an Appointment
- US-07: View My Appointments
- US-08: Cancel a Pending Appointment
- US-10: View Personal Appointments
- US-11: Manage Availability Schedule
- US-12: View Appointment Details
- US-14: View All Doctors' Appointments
- US-15: Confirm Appointment and Offline Payment
- US-16: Manage Appointment Requests
- US-18: Prevent Double Booking
- US-19: Track Appointment Status

### Excluded from the Initial MVP
- Online payment processing
- Automated appointment notifications
- Optional profile and schedule enhancements

The MVP must support the core workflow: patient booking request, pending appointment management, offline payment verification, receptionist confirmation, and appointment status tracking.

---

## 6. Priority Labels — MoSCoW

- **Must Have:** Essential for the initial MVP.
- **Should Have:** Important but not essential for the first release.
- **Could Have:** Optional enhancement if time and resources permit.
- **Won't Have:** Explicitly excluded from the current release.

### Priority Assignment

| User Story | Priority |
|---|---|
| US-01 | Must Have |
| US-02 | Must Have |
| US-03 | Must Have |
| US-04 | Must Have |
| US-05 | Should Have |
| US-06 | Must Have |
| US-07 | Must Have |
| US-08 | Must Have |
| US-09 | Should Have |
| US-10 | Must Have |
| US-11 | Must Have |
| US-12 | Must Have |
| US-13 | Should Have |
| US-14 | Must Have |
| US-15 | Must Have |
| US-16 | Must Have |
| US-17 | Should Have |
| US-18 | Must Have |
| US-19 | Must Have |
| US-20 | Could Have |

---

## 7. Product Backlog Workflow

Create a GitHub Project board with the following status columns:

1. Backlog
2. To Do
3. In Progress
4. Review
5. Done

Each User Story must be created as a separate GitHub Issue and linked to the project board.

### Definition of Done
- The implementation satisfies the acceptance criteria.
- Required validation and authorization checks pass.
- Relevant tests pass.
- Code has been reviewed.
- Changes have been merged into the agreed project branch.
- The GitHub Issue is updated and moved to Done.

---

## 8. INVEST Checklist

Each User Story should satisfy the following principles:

- **Independent:** Can be implemented with minimal dependency on other stories.
- **Negotiable:** Implementation details can be discussed and refined.
- **Valuable:** Provides a clear benefit to a user or stakeholder.
- **Estimable:** The team can estimate the effort required.
- **Small:** Can be completed within an agreed development iteration.
- **Testable:** Has clear acceptance criteria that can be verified.