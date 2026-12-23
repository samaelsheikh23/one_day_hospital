import datetime as dt
from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.exceptions import ValidationError

from appointments.services import _check_window


class BookingWindowTests(SimpleTestCase):
    def setUp(self):
        self.enterContext(patch("appointments.services.get_setting", return_value=30))
        self.enterContext(
            patch("appointments.services.timezone.localdate", return_value=dt.date(2027, 1, 1))
        )

    def test_last_minute_of_day_thirty_in_cairo_is_in_the_window(self):
        last_minute = dt.datetime(2027, 1, 31, 21, 59, tzinfo=dt.UTC)
        self.assertIsNone(_check_window(last_minute))

    def test_cairo_midnight_starts_day_thirty_one_even_while_utc_is_on_day_thirty(self):
        midnight = dt.datetime(2027, 1, 31, 22, tzinfo=dt.UTC)
        with self.assertRaises(ValidationError) as error:
            _check_window(midnight)
        self.assertIn("start_at", error.exception.detail)
