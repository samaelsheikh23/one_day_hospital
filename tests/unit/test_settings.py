from django.test import SimpleTestCase
from rest_framework.exceptions import ValidationError

from core.services import validate_setting


class ClinicSettingsTests(SimpleTestCase):
    def test_booking_window_accepts_one_day_through_one_year(self):
        for days in (1, 2, 30, 364, 365):
            with self.subTest(days=days):
                self.assertEqual(validate_setting("booking_window_days", days), days)

    def test_booking_window_rejects_out_of_range_days(self):
        for days in (0, 366):
            with self.subTest(days=days):
                with self.assertRaises(ValidationError) as error:
                    validate_setting("booking_window_days", days)
                self.assertIn("booking_window_days", error.exception.detail)

    def test_booking_window_requires_an_integer_even_for_truthy_values(self):
        for value in (True, "30", 1.5):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                validate_setting("booking_window_days", value)

    def test_slot_duration_accepts_five_minutes_through_four_hours(self):
        for minutes in (5, 6, 30, 239, 240):
            with self.subTest(minutes=minutes):
                self.assertEqual(validate_setting("default_slot_duration", minutes), minutes)

    def test_slot_duration_rejects_shorter_or_longer_visits(self):
        for minutes in (4, 241):
            with self.subTest(minutes=minutes), self.assertRaises(ValidationError):
                validate_setting("default_slot_duration", minutes)

    def test_notification_switch_requires_a_boolean(self):
        with self.assertRaises(ValidationError):
            validate_setting("notify_patients", "false")

    def test_support_address_can_be_cleared(self):
        self.assertEqual(validate_setting("support_email", ""), "")

    def test_invalid_support_address_is_reported_on_the_email_field(self):
        with self.assertRaises(ValidationError) as error:
            validate_setting("support_email", "clinic.example.org")
        self.assertIn("support_email", error.exception.detail)
