# ADR-001: Use Layered Architecture

**Project:** One Day Hospital  
**Status:** Accepted  
**Date:** October 28, 2026

## 1. Context

One Day Hospital is a hospital appointment booking system with four user roles: Patient, Doctor, Receptionist, and Admin. The system needs to manage appointments, users, doctors, specialties, and offline payments.

## 2. Decision

We decided to use **Layered Architecture** with three main layers:

- **Presentation Layer:** Handles user interfaces and user interactions.
- **Business Logic Layer:** Handles authentication, authorization, appointment booking, payment recording, and business rules.
- **Data Access Layer:** Handles communication with the database.

## 3. Rationale

- Separates responsibilities between layers.
- Makes the code easier to maintain and test.
- Supports organized development by team members.
- Allows changes in one layer with minimal impact on others.

## 4. Consequences

**Positive:**
- Clear separation of concerns.
- Easier debugging and testing.
- Better code organization.

**Negative:**
- Additional layers may increase implementation complexity.
- Requests may pass through multiple layers.

## 5. Alternatives Considered

- **Monolithic structure without clear layers:** Simpler initially, but harder to maintain as the project grows.
- **Microservices Architecture:** Offers independent services but introduces unnecessary deployment and communication complexity for the current project scope.

## 6. Conclusion

Layered Architecture is suitable for the first version of One Day Hospital because it provides a clear structure while keeping implementation and maintenance manageable.

## 7. Implementation

The [component diagram](../diagrams/Layered%20Architecture.puml) maps the layers to a working booking flow.

| Layer | Implementation | Responsibility |
| --- | --- | --- |
| Presentation | [Booking interface](../../src/Frontend/js/booking.js) and [API client](../../src/Frontend/js/api.js) | Present available times and send a request to Django. |
| Application logic | [AppointmentViewSet](../../src/Backend/appointments/views.py), [serializers](../../src/Backend/appointments/serializers.py) and [services](../../src/Backend/appointments/services.py) | Scope access, validate input and execute booking and payment transitions. |
| Data access | [Django models](../../src/Backend/appointments/models.py) and PostgreSQL | Persist visits, enforce time conflicts and maintain payment relationships. |

The [technology decision](ADR-002-technology-stack.md) explains the database and API choices.
