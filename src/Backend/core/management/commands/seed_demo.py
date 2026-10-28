"""Fill the database with the demo data used by the UI mock-ups.

    python manage.py seed_demo

Safe to run twice. Development only: every account gets the same password.
"""

import datetime as dt

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts import services
from accounts.models import User
from schedules.models import DoctorSchedule
from specialties.models import Specialty

PASSWORD = 'Demo12345'

SPECIALTIES = [
    ('Dentistry', 'Complete dental care, treatments, and healthy smiles.'),
    ('Internal Medicine', 'Diagnosis and treatment of internal diseases and general health conditions.'),
    ('Orthopedics', 'Diagnosis and treatment of bone, joint, and muscle conditions.'),
    ('Pediatrics', 'Compassionate healthcare for infants, children, and adolescents.'),
    ('Gynecology & Obstetrics', "Specialized care for women's health, pregnancy, and maternity."),
    ('General Surgery', 'Expert surgical care, consultations, and treatment.'),
]

# name, email, specialty, fee, clinic, years
DOCTORS = [
    ('Laila Adel', 'laila.adel@duh.edu.eg', 'Dentistry', 180, 'Clinic 101', 11),
    ('Karim Nabil', 'karim.nabil@duh.edu.eg', 'Dentistry', 220, 'Clinic 101', 9),
    ('Sara Mahmoud', 'sara.mahmoud@duh.edu.eg', 'Internal Medicine', 150, 'Clinic 105', 15),
    ('Ahmed Hassan', 'ahmed.hassan@duh.edu.eg', 'Orthopedics', 250, 'Clinic 203', 14),
    ('Omar Farouk', 'omar.farouk@duh.edu.eg', 'Orthopedics', 250, 'Clinic 203', 14),
    ('Youssef Ali', 'youssef.ali@duh.edu.eg', 'Pediatrics', 300, 'Clinic 102', 16),
    ('Mona El-Sayed', 'mona.elsayed@duh.edu.eg', 'Gynecology & Obstetrics', 400, 'Clinic 202', 13),
    ('Nour Ibrahim', 'nour.ibrahim@duh.edu.eg', 'General Surgery', 600, 'Clinic 204', 17),
]

STAFF = [
    ('admin', 'Mariam Hassan', 'mariam.hassan@duh.edu.eg', '010 0345 6789'),
    ('receptionist', 'Nour Ahmed', 'nour.ahmed@duh.edu.eg', '010 0234 5678'),
    ('receptionist', 'Hana Mostafa', 'hana.mostafa@duh.edu.eg', '010 0987 6543'),
]

PATIENTS = [
    ('Sama Elsheikh', 'sama.elsheikh@email.com', '010 1234 5678'),
    ('Mahmoud Adel', 'mahmoud.adel@email.com', '010 2345 6789'),
    ('Mariam Khaled', 'mariam.khaled@email.com', '012 5678 9012'),
]

# Saturday-Thursday, 09:00-14:00 (Python weekday: Mon=0 ... Sat=5, Sun=6; Friday=4 is off)
WORKING_WEEKDAYS = [5, 6, 0, 1, 2, 3]


class Command(BaseCommand):
    help = 'Create demo specialties, doctors, staff and patients (development only).'

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('seed_demo only runs with DEBUG=True.')

        specialties = {}
        for order, (name, description) in enumerate(SPECIALTIES):
            specialties[name], _ = Specialty.objects.get_or_create(
                name=name, defaults={'description': description, 'sort_order': order})

        created = 0
        for role, name, email, phone in STAFF:
            if not User.objects.filter(email=email).exists():
                services.create_user(role=role, email=email, password=PASSWORD,
                                     full_name=name, phone_number=phone)
                created += 1

        for name, email, specialty, fee, clinic, years in DOCTORS:
            if User.objects.filter(email=email).exists():
                continue
            user = services.create_user(
                role='doctor', email=email, password=PASSWORD, full_name=name,
                profile={'specialty': specialties[specialty], 'consultation_fee': fee,
                         'clinic': clinic, 'years_of_experience': years,
                         'approval_status': 'approved', 'languages': 'Arabic and English'})
            DoctorSchedule.objects.bulk_create([
                DoctorSchedule(doctor=user.doctor_profile, weekday=wd,
                               start_time=dt.time(9), end_time=dt.time(14))
                for wd in WORKING_WEEKDAYS])
            created += 1

        for name, email, phone in PATIENTS:
            if not User.objects.filter(email=email).exists():
                services.create_user(role='patient', email=email, password=PASSWORD,
                                     full_name=name, phone_number=phone)
                created += 1

        self.stdout.write(self.style.SUCCESS(
            f'Demo data ready ({created} new accounts). Every account uses the password {PASSWORD}.'))
        self.stdout.write('Admin: mariam.hassan@duh.edu.eg · Receptionist: nour.ahmed@duh.edu.eg · '
                          'Doctor: ahmed.hassan@duh.edu.eg · Patient: sama.elsheikh@email.com')
