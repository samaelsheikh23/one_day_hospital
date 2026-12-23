from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from notifications.services import email_user


class PatientEmailTests(SimpleTestCase):
    def setUp(self):
        self.patient = SimpleNamespace(email="patient@example.test")
        self.enabled = self.enterContext(patch("notifications.services.get_setting"))
        self.send = self.enterContext(patch("notifications.services.send_mail"))

    def test_enabled_notifications_go_to_the_patient_only(self):
        self.enabled.return_value = True

        email_user(self.patient, "Visit", "Confirmed")

        self.send.assert_called_once_with(
            "Visit", "Confirmed", None, [self.patient.email], fail_silently=True
        )

    def test_disabled_notifications_skip_delivery(self):
        self.enabled.return_value = False

        email_user(self.patient, "Visit", "Confirmed")

        self.send.assert_not_called()

    def test_phone_only_account_skips_delivery(self):
        self.patient.email = None
        self.enabled.return_value = True

        email_user(self.patient, "Visit", "Confirmed")

        self.send.assert_not_called()
