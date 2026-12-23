"""Helpers shared by the test-suites."""

import datetime as dt
import re

from django.core import mail
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from accounts import services
from schedules.models import DoctorSchedule
from specialties.models import Specialty

PASSWORD = 'Passw0rdX'


@override_settings(
    # Use fast hashes for disposable fixtures and keep OTP delivery in memory.
    PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'],
    OTP_SMTP_ENABLED=False,
)
class BaseAPITestCase(APITestCase):

    @classmethod
    def setUpTestData(cls):
        cls.specialty = Specialty.objects.create(name='Orthopedics')
        cls.admin = cls.make_user('admin', 'admin@duh.test', 'Mariam Hassan')
        cls.reception = cls.make_user('receptionist', 'nour@duh.test', 'Nour Ahmed')
        cls.doctor_user = cls.make_user(
            'doctor', 'ahmed@duh.test', 'Ahmed Hassan',
            profile={'specialty': cls.specialty, 'consultation_fee': 250,
                     'approval_status': 'approved', 'clinic': 'Clinic 203'})
        cls.doctor = cls.doctor_user.doctor_profile
        cls.patient_user = cls.make_user('patient', 'sama@example.test', 'Sama Elsheikh',
                                         phone_number='010 1234 5678')
        cls.patient = cls.patient_user.patient_profile
        cls.patient2_user = cls.make_user('patient', 'mahmoud@example.test', 'Mahmoud Adel')
        cls.patient2 = cls.patient2_user.patient_profile
        # Use a short, seven-day fixture for date-independent scheduling tests.
        cls.doctor.schedules.all().delete()
        for weekday in range(7):  # every day 09:00-14:00 -> ten 30-minute slots
            DoctorSchedule.objects.create(
                doctor=cls.doctor, weekday=weekday,
                start_time=dt.time(9), end_time=dt.time(14))

    @staticmethod
    def make_user(role, email, full_name, profile=None, **extra):
        return services.create_user(
            role=role, email=email, password=PASSWORD, full_name=full_name,
            profile=profile or {}, **extra)

    def as_user(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    @staticmethod
    def slot(days=3, hour=10, minute=0):
        """Aware local datetime `days` ahead (always inside the 30-day window)."""
        day = timezone.localdate() + dt.timedelta(days=days)
        return timezone.make_aware(dt.datetime.combine(day, dt.time(hour, minute)))

    def book(self, user, start, patient=None, doctor=None):
        body = {'doctor': (doctor or self.doctor).pk, 'start_at': start.isoformat()}
        if patient is not None:
            body['patient'] = patient.pk
        return self.as_user(user).post('/api/appointments/', body, format='json')

    @staticmethod
    def last_code():
        return re.search(r'\b(\d{6})\b', mail.outbox[-1].body).group(1)
