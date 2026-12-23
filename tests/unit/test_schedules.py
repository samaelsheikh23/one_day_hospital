import datetime as dt
from unittest.mock import patch

from django.test import SimpleTestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.exceptions import SlotUnavailable
from schedules.services import check_slot_bookable


class SlotAvailabilityTests(SimpleTestCase):
    def setUp(self):
        self.doctor = object()
        self.start = timezone.make_aware(dt.datetime(2027, 1, 10, 9))
        self.generate = self.enterContext(patch("schedules.services.generate_slots"))

    def test_free_slot_is_returned_for_the_requested_time(self):
        slot = {"start_at": self.start, "status": "available"}
        self.generate.return_value = [slot]

        selected = check_slot_bookable(self.doctor, self.start)

        self.assertEqual(selected, slot)

    def test_missing_time_is_rejected_even_if_a_nearby_slot_is_free(self):
        self.generate.return_value = [{"start_at": self.start, "status": "available"}]
        with self.assertRaises(ValidationError):
            check_slot_bookable(self.doctor, self.start + dt.timedelta(minutes=1))

    def test_past_time_is_a_validation_error(self):
        self.generate.return_value = [{"start_at": self.start, "status": "past"}]
        with self.assertRaises(ValidationError):
            check_slot_bookable(self.doctor, self.start)

    def test_taken_or_blocked_time_is_a_conflict(self):
        for status in ("booked", "blocked"):
            self.generate.return_value = [{"start_at": self.start, "status": status}]
            with self.subTest(status=status), self.assertRaises(SlotUnavailable):
                check_slot_bookable(self.doctor, self.start)

    def test_rescheduling_excludes_the_original_appointment(self):
        self.generate.return_value = [{"start_at": self.start, "status": "available"}]

        check_slot_bookable(self.doctor, self.start, exclude_appointment_id=42)

        self.generate.assert_called_once_with(
            self.doctor, self.start.date(), exclude_appointment_id=42
        )
