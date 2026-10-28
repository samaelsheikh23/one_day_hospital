from django.utils import timezone


def now():
    """The single source of 'now' for all scheduling logic, so tests can freeze time."""
    return timezone.now()
