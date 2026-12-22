# From a requirement to the code

The table covers all 19 **Must Have** stories in the [requirements](requirements.md). Story numbers follow the document. Issue numbers follow GitHub. The use case names match the [use case diagram](diagrams/use-case.puml) and the classes appear in the [domain model](diagrams/domain-classes.puml). The last column links to the relevant implementation.

| Story | GitHub issue | Use case | Domain classes | Code |
| --- | --- | --- | --- | --- |
| US-01 | [#11](https://github.com/samaelsheikh23/one_day_hospital/issues/11) | Register a patient | User, PatientProfile | [Accounts](../src/Backend/accounts/views.py) |
| US-02 | [#12](https://github.com/samaelsheikh23/one_day_hospital/issues/12) | Sign in | User | [Accounts](../src/Backend/accounts/views.py) |
| US-04 | [#13](https://github.com/samaelsheikh23/one_day_hospital/issues/13) | Enforce role permissions | User, PatientProfile, DoctorProfile | [Access](../src/Backend/accounts/permissions.py) |
| US-05 | [#32](https://github.com/samaelsheikh23/one_day_hospital/issues/32) | Browse specialties | Specialty | [Directory](../src/Backend/specialties/views.py) |
| US-06 | [#14](https://github.com/samaelsheikh23/one_day_hospital/issues/14) | View available doctors | Specialty, DoctorProfile | [Directory](../src/Backend/accounts/doctor_views.py) |
| US-08 | [#33](https://github.com/samaelsheikh23/one_day_hospital/issues/33) | Search available slots | DoctorProfile, DoctorSchedule, ScheduleOverride, BlockedSlot, Appointment | [Schedule](../src/Backend/schedules/services.py) |
| US-09 | [#16](https://github.com/samaelsheikh23/one_day_hospital/issues/16) | Book a visit | PatientProfile, DoctorProfile, Appointment, AppointmentHistory | [Booking](../src/Backend/appointments/services.py) |
| US-10 | [#34](https://github.com/samaelsheikh23/one_day_hospital/issues/34) | Prevent double booking | Appointment, DoctorProfile | [Booking](../src/Backend/appointments/services.py) |
| US-11 | [#17](https://github.com/samaelsheikh23/one_day_hospital/issues/17) | Track my appointments | PatientProfile, Appointment, AppointmentHistory | [Booking](../src/Backend/appointments/services.py) |
| US-12 | [#18](https://github.com/samaelsheikh23/one_day_hospital/issues/18) | Change a pending visit | PatientProfile, Appointment, AppointmentHistory | [Booking](../src/Backend/appointments/services.py) |
| US-13 | [#21](https://github.com/samaelsheikh23/one_day_hospital/issues/21) | Manage availability | DoctorProfile, DoctorSchedule, ScheduleOverride, BlockedSlot | [Schedule](../src/Backend/schedules/views.py) |
| US-14 | [#20](https://github.com/samaelsheikh23/one_day_hospital/issues/20) | View assigned visits | DoctorProfile, Appointment | [Access](../src/Backend/appointments/views.py) |
| US-15 | [#22](https://github.com/samaelsheikh23/one_day_hospital/issues/22) | View visit details | Appointment, PatientProfile, DoctorProfile | [Access](../src/Backend/appointments/views.py) |
| US-17 | [#24](https://github.com/samaelsheikh23/one_day_hospital/issues/24) | View all appointments | Appointment, DoctorProfile | [Access](../src/Backend/appointments/views.py) |
| US-19 | [#26](https://github.com/samaelsheikh23/one_day_hospital/issues/26) | Manage walk-in bookings | User, PatientProfile, DoctorProfile, Appointment | [Booking](../src/Backend/appointments/services.py) |
| US-20 | [#25](https://github.com/samaelsheikh23/one_day_hospital/issues/25) | Confirm an offline payment | User, Appointment, Payment, AppointmentHistory | [Payment](../src/Backend/appointments/services.py) |
| US-21 | [#29](https://github.com/samaelsheikh23/one_day_hospital/issues/29) | Complete a visit | User, Appointment, AppointmentHistory | [Booking](../src/Backend/appointments/services.py) |
| US-22 | [#35](https://github.com/samaelsheikh23/one_day_hospital/issues/35) | Manage accounts and roles | User, PatientProfile, DoctorProfile | [Accounts](../src/Backend/accounts/views.py) |
| US-23 | [#36](https://github.com/samaelsheikh23/one_day_hospital/issues/36) | Manage doctors and specialties | DoctorProfile, Specialty | [Doctors](../src/Backend/accounts/doctor_views.py), [specialties](../src/Backend/specialties/views.py) |

## How to read the diagrams

- [UC-09](use-cases.md) describes booking and its alternatives. [Slot generation](../src/Backend/schedules/services.py) derives availability on demand. A slot is a time interval, with no separate slot table.
- [Booking](diagrams/sequence_diagram.puml) and [payment confirmation](diagrams/payment-confirmation.puml) show the requests and the main failure paths. The [state diagram](diagrams/state_diagram.puml) follows the same visit through its lifecycle.
- A receptionist and an administrator are roles of `User`. A patient or doctor can additionally have a role-specific profile. [Access checks](../src/Backend/appointments/views.py) scope requests by role and appointment ownership.

## Items to review

- US-19 is Must Have in the written MVP. Its linked issue #26 currently carries the Should Have label. The table includes it to cover the full written scope.
- US-12 describes pending visits. The current service also allows changes to active confirmed visits subject to access checks. The state diagram records the implemented behavior. The pending-only rule remains a point for product review in [#18](https://github.com/samaelsheikh23/one_day_hospital/issues/18).
