# Refactoring log

Six backend changes are tracked separately from the product user stories. The **Before** excerpts come from [the baseline](https://github.com/samaelsheikh23/one_day_hospital/tree/d7d7d424ce2b23c887b699884730b195cec1be48/src/Backend). Ellipses omit unchanged details. The **After** excerpts show the code on this branch.

[Six characterization tests](https://github.com/samaelsheikh23/one_day_hospital/commit/69f927afd10573241fdf000923de756b16b87125) passed before the first change. The team can repeat the checks using [the local test instructions](../CONTRIBUTING.md). See [design patterns](patterns.md) for the updated class diagram and design decisions.

## [#43](https://github.com/samaelsheikh23/one_day_hospital/issues/43) · Dispatch by provider name

**Replace Conditional with Polymorphism** and **Inject Dependency** in [accounts/sms.py](../src/Backend/accounts/sms.py). The sender knew the names and functions of all six delivery providers.

**Before**

```python
if provider == 'greenapi':
    return _send_via_greenapi(to_phone, message)
if provider == 'twilio':
    return _send_via_twilio(to_phone, message)
# Four more branches followed.
```

**After**

```python
class MessageSender:
    def __init__(self, gateway: MessageGateway):
        self.gateway = gateway

    def send(self, phone_number: str, message: str) -> object:
        return self.gateway.send(to_e164_egypt(phone_number), message)
```

[Gateway tests](../src/Backend/accounts/test_sms.py) check the normalized number, payload and return value for each provider. A separate test injects a fake gateway without credentials.

## [#44](https://github.com/samaelsheikh23/one_day_hospital/issues/44) · Repeated gateway selection

**Extract Factory** and **Introduce Parameter** in [the login endpoint](../src/Backend/accounts/views.py) and [OTP service](../src/Backend/accounts/services.py). The service rechecked availability and channel before dispatch. Missing configuration and a failed request duplicated code invalidation.

**Before**

```python
if sms.is_sms_configured():
    if sms.delivery_channel() == 'whatsapp':
        ...
    else:
        ...
    try:
        sms.send_sms(user.phone_number, otp_text)
    except sms.SMSDeliveryError:
        PhoneLoginOTP.objects.filter(pk=record.pk).update(used_at=timezone.now())
        raise
```

**After**

```python
sender = sms.MessageSender(sms.GatewayFactory.create())
try:
    user, _ = services.send_phone_otp(
        d['phone_number'],
        portal=d.get('portal') or None,
        sender=sender,
    )
except sms.SMSDeliveryError as exc:
    ...
channel = sender.gateway.channel
```

[Login tests](../src/Backend/accounts/test_sms.py) assert one factory call on both success and failure. With two providers configured, the response channel matches the actual transport. With no provider, the code becomes unusable and no HTTP request leaves the process.

## [#45](https://github.com/samaelsheikh23/one_day_hospital/issues/45) · SIM selection inside the retry loop setup

**Extract Method** and **Replace Magic Literal with Constant** in [HttpSMSGateway](../src/Backend/accounts/sms.py). Nested conditions mixed sender selection with network handling. Two request paths repeated the 15-second timeout.

**Before**

```python
senders = [primary]
if fallback and fallback != primary:
    if to_phone == primary:
        senders = [fallback, primary]
    else:
        senders.append(fallback)
```

**After** · `sender_numbers`

```python
if not fallback or fallback == primary:
    return (primary,)
if to_phone == primary:
    return fallback, primary
return primary, fallback
```

The transport iterates over `self.sender_numbers(to_phone)`. Both HTTP paths use `GATEWAY_TIMEOUT_SECONDS`. [Mocked requests](../src/Backend/accounts/test_sms.py) check the timeout, normal order, self-delivery, duplicate and absent fallback numbers, and propagation of the final failure.

## [#46](https://github.com/samaelsheikh23/one_day_hospital/issues/46) · Cancellation owned both notification channels

**Extract Module** and **Introduce Observer** in [appointments/alerts.py](../src/Backend/appointments/alerts.py). The cancellation transaction built alert messages and sent an email before the database commit.

**Before**

```python
_notify(appt, Notification.Kind.BOOKING, 'Appointment cancelled',
        f"{appt.patient.user.display_name}'s visit with Dr. {appt.doctor.user.display_name} "
        f'on {_fmt(appt.start_at)} was cancelled.', actor=by,
        staff=by.role == User.Role.PATIENT)
notifications.email_user(
    appt.patient.user, 'Appointment cancelled',
    f'Your visit on {_fmt(appt.start_at)} was cancelled.')
```

**After** · [cancel](../src/Backend/appointments/services.py)

```python
appointment_cancelled.send(sender=Appointment, appointment=appt, actor=by)
```

The in-app receiver writes within the transaction. The email receiver now waits for a successful commit. [Cancellation tests](../src/Backend/appointments/test_cancellation.py) confirm that rollback leaves no alerts or email, a second cancellation returns 409, and the actor and email preference rules still apply.

## [#47](https://github.com/samaelsheikh23/one_day_hospital/issues/47) · Duplicate availability checks

**Extract Function** in [appointments/services.py](../src/Backend/appointments/services.py). Booking and rescheduling repeated four checks. A move also had to exclude the same appointment from both doctor and patient overlap checks.

**Before** · Rescheduling

```python
_check_doctor_bookable(appt.doctor)
_check_window(new_start_at)
slot = check_slot_bookable(appt.doctor, new_start_at, exclude_appointment_id=appt.pk)
_check_patient_free(appt.patient, slot['start_at'], slot['end_at'], exclude_id=appt.pk)
```

**After** · Each operation calls the helper once

```python
# book_appointment
slot = _validated_slot(patient, doctor, start_at)

# reschedule
slot = _validated_slot(appt.patient, appt.doctor, new_start_at, exclude_id=appt.pk)
```

[Booking and lifecycle tests](../src/Backend/appointments/tests.py) cover inactive doctors, date limits and conflicts. When a clinic shortens a slot from 60 to 30 minutes, the original booking can move into its own second half. Another patient cannot reserve that period.

## [#48](https://github.com/samaelsheikh23/one_day_hospital/issues/48) · Unconditional payment lookup

**Extract Function** and **Introduce Guard Clause** in [appointments/services.py](../src/Backend/appointments/services.py). Cancellation fetched a payment even when the caller had requested no refund.

**Before**

```python
payment = Payment.objects.filter(appointment=appt).first()
if refund and payment and payment.status == Payment.Status.PAID:
    payment.status, payment.refunded_at = Payment.Status.REFUNDED, now
    payment.save()
```

**After**

```python
if refund:
    _refund_paid_visit(appt, by=by, refunded_at=now)
```

```python
def _refund_paid_visit(appt, *, by, refunded_at):
    payment = Payment.objects.filter(appointment=appt, status=Payment.Status.PAID).first()
    if payment is None:
        return
    ...
```

[Lifecycle tests](../src/Backend/appointments/tests.py) check refund authorization and that the history records cancellation before the refund. [Cancellation tests](../src/Backend/appointments/test_cancellation.py) cover an unpaid visit and a paid visit cancelled without a refund.

## Review guide

The [Ruff configuration and formatting commit](https://github.com/samaelsheikh23/one_day_hospital/commit/bf31c83dc97945b6772ec61b310fefbedcc56d21) follows the six functional commits. Review it separately for import ordering, lint fixes and formatting. The [contribution guide](../CONTRIBUTING.md) lists the rule exceptions and pre-commit checks.
