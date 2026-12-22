"""Initialize the public demo without sharing anyone's login or contact details."""

from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import User
from accounts.services import create_user
from core.demo_catalog import SPECIALTIES
from specialties.models import Specialty

DOCTORS = [
    ('Laila Adel', 'Dentistry', 150, 11),
    ('Karim Nabil', 'Internal Medicine', 200, 14),
    ('Ahmed Hassan', 'Orthopedics', 200, 12),
    ('Youssef Ali', 'Pediatrics', 180, 9),
    ('Mona El-Sayed', 'Gynecology & Obstetrics', 220, 13),
    ('Nour Ibrahim', 'General Surgery', 250, 15),
]


class Command(BaseCommand):
    help = 'Populate a new demo directory once. All accounts start with sign-in disabled.'

    @transaction.atomic
    def handle(self, *args, **options):
        if User.objects.exists() or Specialty.objects.exists():
            self.stdout.write('Keeping the existing directory.')
            return
        directory = {
            name: Specialty.objects.create(name=name, description=description, sort_order=order)
            for order, (name, description) in enumerate(SPECIALTIES)
        }
        for i, (name, specialty, fee, years) in enumerate(DOCTORS, 1):
            clinic = f'Clinic {100 + i}'
            create_user(
                role=User.Role.DOCTOR,
                full_name=name,
                email=f'doctor{i}@example.org',
                department=specialty,
                work_location=clinic,
                profile={
                    'specialty': directory[specialty],
                    'consultation_fee': fee,
                    'years_of_experience': years,
                    'clinic': clinic,
                    'approval_status': 'approved',
                    'languages': 'Arabic and English',
                },
            )
        create_user(role=User.Role.ADMIN, email='admin@example.org', full_name='Demo Admin')
        create_user(role=User.Role.RECEPTIONIST, email='desk@example.org', full_name='Demo Reception')
        self.stdout.write('Created demo specialties, doctors and staff.')
