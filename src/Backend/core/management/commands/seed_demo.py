"""Populate the local specialty directory and staff accounts.

    python manage.py seed_demo

Run on a development database only. New accounts share the demo password.
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts import services
from accounts.models import User
from core.demo_catalog import SPECIALTIES
from specialties.models import Specialty

PASSWORD = 'Demo12345\\'

# name, email, phone, national_id, specialty, fee, clinic, years
DOCTORS = [
    ('Laila Adel', 'lailaadel@gmail.com', '01011112201', '28501011801101', 'Dentistry', 180, 'Clinic 101', 11),
    ('Sara Mahmoud', 'saramahmoud@gmail.com', '01011112203', '28303031801103', 'Internal Medicine', 150, 'Clinic 105', 15),
    ('Ahmed Hassan', 'ahmedhassan@gmail.com', '01011112204', '28204041801104', 'Orthopedics', 250, 'Clinic 203', 14),
    ('Youssef Ali', 'youssefali@gmail.com', '01011112206', '28106061801106', 'Pediatrics', 300, 'Clinic 102', 16),
    ('Mona El-Sayed', 'monaelsayed@gmail.com', '01011112207', '28607071801107', 'Gynecology & Obstetrics', 400, 'Clinic 202', 13),
    ('Nour Ibrahim', 'nouribrahim@gmail.com', '01011112208', '28008081801108', 'General Surgery', 600, 'Clinic 204', 17),
]

STAFF = [
    ('admin', 'Mariam Hassan', 'mariamhassan@gmail.com', '01003456789', '28809091802201'),
    ('receptionist', 'Nour Ahmed', 'nourahmed@gmail.com', '01002345678', '29210101802202'),
]

def _ensure_account(role, name, email, phone, national_id, profile=None):
    user = User.objects.filter(email=email).first()
    if user is None:
        services.create_user(
            role=role, email=email, password=PASSWORD, full_name=name,
            phone_number=phone, national_id=national_id, profile=profile,
        )
        return True

    changed = False
    if not user.phone_number:
        user.phone_number = phone
        changed = True
    if not user.national_id:
        user.national_id = national_id
        changed = True
    if user.check_password('Demo12345'):
        user.set_password(PASSWORD)
        changed = True
    elif settings.LOCAL_DEMO_PASSWORDS and user.check_password(PASSWORD) and user.plain_password != PASSWORD:
        user.plain_password = PASSWORD
        changed = True
    if changed:
        user.save()
    return False


class Command(BaseCommand):
    help = 'Create specialties and demo staff accounts for local development.'

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('seed_demo only runs with DEBUG=True.')

        specialties = {}
        for order, (name, description) in enumerate(SPECIALTIES):
            specialties[name] = Specialty.objects.filter(name__iexact=name).order_by('-is_active', 'pk').first()
            if specialties[name] is None:
                specialties[name] = Specialty.objects.create(name=name, description=description, sort_order=order)

        created = sum(_ensure_account(*staff) for staff in STAFF)
        for name, email, phone, national_id, specialty, fee, clinic, years in DOCTORS:
            profile = {
                'specialty': specialties[specialty], 'consultation_fee': fee,
                'clinic': clinic, 'years_of_experience': years,
                'approval_status': 'approved', 'languages': 'Arabic and English',
            }
            if _ensure_account('doctor', name, email, phone, national_id, profile):
                created += 1

        self.stdout.write(self.style.SUCCESS(
            f'Demo data ready ({created} new accounts). '
            f'New accounts use the password {PASSWORD}.'))
        self.stdout.write('Admin: mariamhassan@gmail.com (01003456789) · '
                          'Receptionist: nourahmed@gmail.com (01002345678) · '
                          'Doctor: ahmedhassan@gmail.com (01011112204)')
