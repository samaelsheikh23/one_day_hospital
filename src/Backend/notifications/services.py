from django.core.mail import send_mail

from core.services import get_setting

from .models import Notification


def notify(recipients, kind, title, message='', appointment=None):
    """Create one in-app notification per distinct recipient."""
    seen, rows = set(), []
    for user in recipients:
        if user is None or user.pk in seen:
            continue
        seen.add(user.pk)
        rows.append(
            Notification(
                recipient=user,
                kind=kind,
                title=title,
                message=message,
                appointment=appointment,
            )
        )
    return Notification.objects.bulk_create(rows)


def staff_recipients():
    from accounts.models import User

    return list(
        User.objects.filter(
            role__in=[User.Role.RECEPTIONIST, User.Role.ADMIN],
            status=User.Status.ACTIVE,
            deleted_at__isnull=True,
        )
    )


def email_user(user, subject, body):
    """Patient-facing email, honouring the hospital-wide 'notify patients' switch."""
    if user and user.email and get_setting('notify_patients'):
        send_mail(subject, body, None, [user.email], fail_silently=True)
