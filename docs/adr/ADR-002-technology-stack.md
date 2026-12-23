# ADR-002 · Use Django REST Framework and PostgreSQL

**Status** · Accepted in the current implementation

## Context

Patients and receptionists may try to reserve overlapping times for the same doctor. The system also needs role-based access, offline payment records and an Arabic and English interface. The [layered architecture](ADR-001-layered-architecture.md) separates the browser, request handling, business rules and persistence.

## Decision

- Build the web interface with HTML, CSS and JavaScript. Use [the API client](../../src/Frontend/js/api.js) for requests and [the localization module](../../src/Frontend/js/i18n.js) for translations.
- Use Python and Django REST Framework for authenticated endpoints, serializers and permission checks. Keep booking and confirmation rules in [appointment services](../../src/Backend/appointments/services.py).
- Store visits and payments in PostgreSQL through the Django ORM. Use `btree_gist` and the [appointment exclusion constraint](../../src/Backend/appointments/models.py) to reject overlapping pending or confirmed appointments for the same doctor. Use a transaction and row lock when recording payment and confirming a booking.

## Alternatives considered

| Alternative | Benefit | Cost in this project |
| --- | --- | --- |
| Flask with individually selected libraries | A small core with flexible routing | The team would need to integrate authentication, schema migrations, serialization and permissions across four roles. |
| SQLite for deployed appointments | Simple local setup | The existing PostgreSQL time-range exclusion constraint would need a different concurrency design and separate tests. |
| A compiled frontend framework | Reusable components and a build pipeline | The current pages share browser scripts and can be published as static files without a build step. |

## Consequences

The database rejects a conflicting write even if two requests both saw an available slot. The service translates that conflict into an HTTP 409 response. This behavior depends on PostgreSQL, so development and integration tests need a database with the required extension. The separately hosted frontend also needs the correct API origin and CORS configuration.

[Setup](../../README.md#run-locally) · [Component diagram](../diagrams/Layered%20Architecture.puml) · [Concurrency tests](../../tests/integration/test_appointments.py)
