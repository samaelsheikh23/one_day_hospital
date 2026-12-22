# Design patterns in One Day Hospital

A phone login needs **one** delivery provider. A cancelled visit can trigger **several** notifications. These two decisions happen at different points in the [application layers](adr/ADR-001-layered-architecture.md).

[Open the full-size class diagram](diagrams/class-diagram.png) · [Edit the PlantUML source](diagrams/class-diagram.puml) · [Compare the changes](refactoring-log.md)

![Booking roles, phone delivery strategies and cancellation subscribers](diagrams/class-diagram.png)

The booking domain shows the roles and their responsibilities. The two delivery panels use the Python implementation names. The dashed lines with hollow triangles identify implementations of the gateway interface.

## Strategy for phone delivery

**Problem.** In [the original sender](https://github.com/samaelsheikh23/one_day_hospital/blob/d7d7d424ce2b23c887b699884730b195cec1be48/src/Backend/accounts/sms.py), `send_sms` compared the provider name six times. A change to one provider's request format or a new delivery option meant editing the dispatch code.

**Decision.** [MessageGateway](../src/Backend/accounts/sms.py) defines `send(to_phone, message)`. Each gateway owns its request format and response handling. `MessageSender` accepts a gateway in its constructor, formats the login message and normalizes the recipient before delegating.

```python
sender = MessageSender(gateway)
sender.send_login_code(phone_number, code, ttl)
```

**Why it fits.** Providers perform the same task with different protocols. For example, Green-API needs a WhatsApp chat ID while Twilio accepts a form. Callers depend on the small gateway interface, so a test can inject a fake and a new implementation can reuse the sender. This applies dependency inversion and keeps provider logic out of login.

## Factory for configuration and priority

**Problem.** Availability, message formatting and the channel displayed to the user each selected a provider. With several providers configured, every step had to agree on precedence.

**Decision.** [GatewayFactory.create()](../src/Backend/accounts/sms.py) selects the first provider with all required settings. The order is Green-API, Twilio, httpSMS, SMSGate, SMSMisr, then the generic webhook. [PhoneOTPRequestView](../src/Backend/accounts/views.py) injects that instance into the sender, passes it to [send_phone_otp](../src/Backend/accounts/services.py) and reports the same gateway's channel.

**Why it fits.** The factory owns selection and the strategies own delivery. Adding a provider requires a strategy and an entry in the factory's ordered list. If none is configured, `UnconfiguredGateway` raises `SMSDeliveryError` and the service invalidates the code. A failed network call does not select a second provider. Only httpSMS can retry with a different configured SIM.

## Observer for cancellations

**Problem.** The [cancellation service](../src/Backend/appointments/services.py) updated the visit, recorded history, handled a possible refund, chose alert recipients and sent email. A subsequent rollback could leave the patient with an email about a visit that was still booked.

**Decision.** After writing the status, history and any refund, `cancel` publishes the Django signal `appointment_cancelled` once. Two [receivers](../src/Backend/appointments/alerts.py) subscribe to the event.

| Receiver | Recipients and timing |
| --- | --- |
| `notify_cancellation` | Writes in-app alerts within the transaction. It excludes the person who cancelled and includes active receptionists and administrators for a patient cancellation. |
| `email_cancellation` | Uses `transaction.on_commit` to email the patient after the outer transaction succeeds. [email_user](../src/Backend/notifications/services.py) checks the patient's address and the hospital's `notify_patients` setting. |

**Why it fits.** The two subscribers have independent delivery rules. Changing email timing leaves payment and history logic alone. A rollback removes the alert rows and discards the email callback. Django dispatches the signal synchronously, and the email callback runs in the same process. Durable retries would require a separate delivery mechanism.

## Verification

- [Gateway tests](../src/Backend/accounts/test_sms.py) exercise constructor injection, all six payloads, priority, SIM ordering, successful login and missing configuration with mocked HTTP.
- [Cancellation tests](../src/Backend/appointments/test_cancellation.py) check recipients, repeated cancellation, email preferences, payment history and rollback using an in-memory outbox.
- [Contributing](../CONTRIBUTING.md) explains how to run the tests and checks against a local PostgreSQL database.
