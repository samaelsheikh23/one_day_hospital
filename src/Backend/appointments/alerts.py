"""Appointment notifications and the subscribers to a cancellation event."""

from django.db import transaction
from django.dispatch import Signal, receiver
from django.utils import timezone

from accounts.models import User
from notifications import services as notifications
from notifications.models import Notification

from .models import Appointment

appointment_cancelled = Signal()


def format_visit_time(dt_value):
    return timezone.localtime(dt_value).strftime('%a %d %b %Y, %I:%M %p')


def notify_participants(appt, kind, title, message, *, actor, patient=True, doctor=True, staff=False):
    recipients = []
    if patient:
        recipients.append(appt.patient.user)
    if doctor:
        recipients.append(appt.doctor.user)
    if staff:
        recipients.extend(notifications.staff_recipients())
    recipients = [u for u in recipients if u.pk != actor.pk]
    notifications.notify(recipients, kind, title, message, appointment=appt)


@receiver(appointment_cancelled, sender=Appointment)
def notify_cancellation(sender, *, appointment, actor, **kwargs):
    notify_participants(
        appointment,
        Notification.Kind.BOOKING,
        'Appointment cancelled',
        f"{appointment.patient.user.display_name}'s visit with Dr. {appointment.doctor.user.display_name} "
        f'on {format_visit_time(appointment.start_at)} was cancelled.',
        actor=actor,
        staff=actor.role == User.Role.PATIENT,
    )


@receiver(appointment_cancelled, sender=Appointment)
def email_cancellation(sender, *, appointment, **kwargs):
    # A database rollback can undo the in-app rows, but cannot recall an email.
    patient = appointment.patient.user
    body = f'Your visit on {format_visit_time(appointment.start_at)} was cancelled.'
    transaction.on_commit(lambda: notifications.email_user(patient, 'Appointment cancelled', body))
