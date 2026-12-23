# UC-09 · Book an appointment

A patient wants to reserve a visit with a particular doctor and receive a reference they can use at reception.

| Field | Details |
| --- | --- |
| Scope and level | One Day Hospital, user goal |
| Primary actor | Patient |
| Supporting actor | A receptionist can enter a booking for an identified patient. |
| Trigger | The patient selects a doctor and time and submits a booking request. |
| Preconditions | The requester is signed in, the patient account is active and the doctor has a schedule. Displayed availability can change before submission. |
| Success guarantee | A single pending appointment reserves the slot. The patient can retrieve its reference. The booking has a creation history entry and no payment. |
| Failure guarantee | The rejected request creates no appointment, history entry or payment. Any earlier booking remains intact. |

## Stakeholders

The patient needs a reliable time. The doctor needs a schedule without overlapping visits. Reception needs an identifiable, unpaid booking that can later be confirmed at the hospital.

## Main success scenario

1. The patient chooses a specialty and a doctor, then requests available times.
2. The system derives slots from the doctor's hours, overrides, blocked times and active bookings.
3. The patient selects a start time and visit type, optionally enters a reason and submits the request.
4. The API validates the input and identifies the patient from the authenticated account.
5. The booking service checks the doctor's eligibility, the booking window, the slot and the patient's other appointments.
6. The system saves the appointment as `pending`. PostgreSQL checks for an overlapping active visit for the same doctor. The service records creation and creates the relevant in-app alerts.
7. The API returns HTTP 201 and the appointment details. The patient can find the booking under **My Appointments**.

## Extensions and recovery

| Step | Condition | Outcome |
| --- | --- | --- |
| 2 | No matching times | Show the empty result and let the patient change the date or doctor. |
| 4 | A receptionist books a walk-in | The receptionist supplies the patient. A missing patient is rejected. A valid request continues at step 5. |
| 4 | A patient supplies another patient's ID | Deny the request with HTTP 403. |
| 5 | The doctor is unavailable, the selected time is invalid or the booking window has passed | Reject the input with HTTP 400. The patient can choose another time. |
| 5 | The patient has a conflicting appointment | Return HTTP 409 and keep the original visit. |
| 5–6 | The slot is blocked, taken or lost to another request during the save | Return HTTP 409. Refresh the available times and let the patient try again. |

## Related work

- [Requirements](requirements.md) cover slot search, booking, double-booking prevention and reception entry in US-08, US-09, US-10 and US-19.
- [Booking sequence](diagrams/sequence_diagram.puml) shows how the [API](../src/Backend/appointments/views.py), [service](../src/Backend/appointments/services.py) and [database constraint](../src/Backend/appointments/models.py) handle competing requests.
- [BookingTests](../tests/integration/test_appointments.py) exercise successful booking, authorization, overlaps and a race between checking and saving. [Payment confirmation](diagrams/payment-confirmation.puml) is a separate operation after the visit is booked.
