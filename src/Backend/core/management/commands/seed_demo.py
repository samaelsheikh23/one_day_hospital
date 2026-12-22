"""Fill the database with the demo data used by the UI mock-ups.

    python manage.py seed_demo

Safe to run twice. Development only: every account gets the same password.
"""

import datetime as dt

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts import services
from accounts.models import PatientProfile, User
from appointments.models import Appointment, AppointmentHistory, Payment, VisitRecord
from core.demo_catalog import SPECIALTIES
from notifications.models import Notification
from schedules.services import WORKING_WEEKDAYS
from specialties.models import Specialty

PASSWORD = 'Demo12345\\'

# name, email, phone, national_id, specialty, fee, clinic, years
DOCTORS = [
    (
        'Laila Adel',
        'lailaadel@gmail.com',
        '01011112201',
        '28501011801101',
        'Dentistry',
        180,
        'Clinic 101',
        11,
    ),
    (
        'Sara Mahmoud',
        'saramahmoud@gmail.com',
        '01011112203',
        '28303031801103',
        'Internal Medicine',
        150,
        'Clinic 105',
        15,
    ),
    (
        'Ahmed Hassan',
        'ahmedhassan@gmail.com',
        '01011112204',
        '28204041801104',
        'Orthopedics',
        250,
        'Clinic 203',
        14,
    ),
    (
        'Youssef Ali',
        'youssefali@gmail.com',
        '01011112206',
        '28106061801106',
        'Pediatrics',
        300,
        'Clinic 102',
        16,
    ),
    (
        'Mona El-Sayed',
        'monaelsayed@gmail.com',
        '01011112207',
        '28607071801107',
        'Gynecology & Obstetrics',
        400,
        'Clinic 202',
        13,
    ),
    (
        'Nour Ibrahim',
        'nouribrahim@gmail.com',
        '01011112208',
        '28008081801108',
        'General Surgery',
        600,
        'Clinic 204',
        17,
    ),
]

STAFF = [
    ('admin', 'Mariam Hassan', 'mariamhassan@gmail.com', '01003456789', '28809091802201'),
    ('receptionist', 'Nour Ahmed', 'nourahmed@gmail.com', '01002345678', '29210101802202'),
]

# Patients are added directly through the website
PATIENTS = []


def _next_working_day(base_date, offset_days=1):
    d = base_date + dt.timedelta(days=offset_days)
    while d.weekday() not in WORKING_WEEKDAYS:
        d += dt.timedelta(days=1)
    return d


def _prev_working_day(base_date, offset_days=2):
    d = base_date - dt.timedelta(days=offset_days)
    while d.weekday() not in WORKING_WEEKDAYS:
        d -= dt.timedelta(days=1)
    return d


class Command(BaseCommand):
    help = 'Create demo specialties, doctors, staff, patients and sample appointments (development only).'

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('seed_demo only runs with DEBUG=True.')

        specialties = {}
        for order, (name, description) in enumerate(SPECIALTIES):
            specialties[name] = (
                Specialty.objects.filter(name__iexact=name).order_by('-is_active', 'pk').first()
            )
            if specialties[name] is None:
                specialties[name] = Specialty.objects.create(
                    name=name, description=description, sort_order=order
                )

        created = 0
        for role, name, email, phone, national_id in STAFF:
            user = User.objects.filter(email=email).first()
            if user is None:
                services.create_user(
                    role=role,
                    email=email,
                    password=PASSWORD,
                    full_name=name,
                    phone_number=phone,
                    national_id=national_id,
                )
                created += 1
            else:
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
                elif (
                    settings.LOCAL_DEMO_PASSWORDS
                    and user.check_password(PASSWORD)
                    and user.plain_password != PASSWORD
                ):
                    user.plain_password = PASSWORD
                    changed = True
                if changed:
                    user.save()

        for name, email, phone, national_id, specialty, fee, clinic, years in DOCTORS:
            user = User.objects.filter(email=email).first()
            if user is None:
                user = services.create_user(
                    role='doctor',
                    email=email,
                    password=PASSWORD,
                    full_name=name,
                    phone_number=phone,
                    national_id=national_id,
                    profile={
                        'specialty': specialties[specialty],
                        'consultation_fee': fee,
                        'clinic': clinic,
                        'years_of_experience': years,
                        'approval_status': 'approved',
                        'languages': 'Arabic and English',
                    },
                )
                created += 1
            else:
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
                elif (
                    settings.LOCAL_DEMO_PASSWORDS
                    and user.check_password(PASSWORD)
                    and user.plain_password != PASSWORD
                ):
                    user.plain_password = PASSWORD
                    changed = True
                if changed:
                    user.save()

        for name, email, phone, national_id, prof_defaults in PATIENTS:
            user = User.objects.filter(email=email).first()
            if user is None:
                services.create_user(
                    role='patient',
                    email=email,
                    password=PASSWORD,
                    full_name=name,
                    phone_number=phone,
                    national_id=national_id,
                    profile=prof_defaults,
                )
                created += 1
            else:
                changed = False
                if not user.phone_number:
                    user.phone_number = phone
                    changed = True
                if not user.national_id:
                    user.national_id = national_id
                    changed = True
                if changed:
                    user.save()
                pp, _ = PatientProfile.objects.get_or_create(user=user)
                pp_changed = False
                for k, v in prof_defaults.items():
                    if not getattr(pp, k):
                        setattr(pp, k, v)
                        pp_changed = True
                if pp_changed:
                    pp.save()

        appts_created = 0

        self.stdout.write(
            self.style.SUCCESS(
                f'Demo data ready ({created} new accounts, {appts_created} demo appointments). '
                f'Every account uses the password {PASSWORD}.'
            )
        )
        self.stdout.write(
            'Admin: mariamhassan@gmail.com (01003456789) · '
            'Receptionist: nourahmed@gmail.com (01002345678) · '
            'Doctor: ahmedhassan@gmail.com (01011112204)'
        )

    def _seed_appointments(self):
        # Only populate sample appointments if the database has fewer than 2 appointments.
        if Appointment.objects.count() >= 2:
            return 0

        sama = User.objects.filter(email='samaelsheikh@gmail.com').first()
        mahmoud = User.objects.filter(email='mahmoudadel@gmail.com').first()
        mariam = User.objects.filter(email='mariamkhaled@gmail.com').first()
        receptionist = User.objects.filter(email='nourahmed@gmail.com').first()
        dr_ahmed = User.objects.filter(email='ahmedhassan@gmail.com').first()
        dr_sara = User.objects.filter(email='saramahmoud@gmail.com').first()
        dr_laila = User.objects.filter(email='lailaadel@gmail.com').first()
        dr_karim = User.objects.filter(email='karimnabil@gmail.com').first()

        if not all([sama, mahmoud, mariam, receptionist, dr_ahmed, dr_sara, dr_laila, dr_karim]):
            return 0

        today = timezone.localdate()
        past1 = _prev_working_day(today, 4)
        past2 = _prev_working_day(today, 2)
        next1 = _next_working_day(today, 1)
        next2 = _next_working_day(today, 2)

        def slot_dt(day, hour, minute=0):
            return timezone.make_aware(dt.datetime.combine(day, dt.time(hour, minute)))

        created_count = 0

        def ensure_appt(
            patient_u,
            doctor_u,
            start_at,
            status_val,
            reason,
            channel='online',
            payment_method=None,
            visit_notes=None,
        ):
            nonlocal created_count
            if Appointment.objects.filter(doctor=doctor_u.doctor_profile, start_at=start_at).exists():
                return None
            end_at = start_at + dt.timedelta(minutes=doctor_u.doctor_profile.slot_duration_minutes)
            now = timezone.now()
            appt = Appointment.objects.create(
                patient=patient_u.patient_profile,
                doctor=doctor_u.doctor_profile,
                start_at=start_at,
                end_at=end_at,
                status=status_val,
                reason_for_visit=reason,
                channel=channel,
                booked_by=patient_u if channel == 'online' else receptionist,
                confirmed_by=receptionist if status_val in ('confirmed', 'completed') else None,
                confirmed_at=now - dt.timedelta(days=1) if status_val in ('confirmed', 'completed') else None,
                completed_by=doctor_u if status_val == 'completed' else None,
                completed_at=now - dt.timedelta(hours=12) if status_val == 'completed' else None,
            )
            AppointmentHistory.objects.create(
                appointment=appt,
                action=AppointmentHistory.Action.CREATED,
                to_status=status_val,
                to_start_at=start_at,
                note='Seeded demo appointment',
                changed_by=appt.booked_by,
            )
            if payment_method:
                Payment.objects.create(
                    appointment=appt,
                    amount=doctor_u.doctor_profile.consultation_fee,
                    method=payment_method,
                    status=Payment.Status.PAID,
                    received_by=receptionist,
                    paid_at=appt.confirmed_at or now,
                )
            if visit_notes:
                VisitRecord.objects.create(
                    appointment=appt,
                    diagnosis=visit_notes['diagnosis'],
                    prescription=visit_notes['prescription'],
                    notes=visit_notes['notes'],
                    updated_by=doctor_u,
                )
            created_count += 1
            return appt

        a1 = ensure_appt(
            sama,
            dr_ahmed,
            slot_dt(past1, 10, 0),
            Appointment.Status.COMPLETED,
            'Knee pain & joint checkup',
            payment_method='cash',
            visit_notes={
                'diagnosis': 'Mild patellofemoral strain',
                'prescription': 'Ibuprofen 400mg twice daily after meals for 5 days\nTopical analgesic gel',
                'notes': 'Rest knee for 1 week; light stretching recommended.',
            },
        )
        ensure_appt(
            mahmoud,
            dr_sara,
            slot_dt(past2, 11, 0),
            Appointment.Status.COMPLETED,
            'Routine blood pressure follow-up',
            channel='reception',
            payment_method='card',
            visit_notes={
                'diagnosis': 'Controlled mild hypertension',
                'prescription': 'Continue current antihypertensive regimen\nLow-sodium diet',
                'notes': 'Vitals stable (125/80 mmHg). Repeat check in 1 month.',
            },
        )
        a3 = ensure_appt(
            mariam,
            dr_laila,
            slot_dt(next1, 10, 30),
            Appointment.Status.CONFIRMED,
            'Dental scaling & checkup',
            channel='online',
            payment_method='card',
        )
        a4 = ensure_appt(
            sama,
            dr_sara,
            slot_dt(next1, 11, 30),
            Appointment.Status.PENDING,
            'General internal medicine consultation',
            channel='online',
        )
        ensure_appt(
            mahmoud,
            dr_karim,
            slot_dt(next2, 12, 0),
            Appointment.Status.PENDING,
            'Tooth sensitivity evaluation',
            channel='online',
        )

        if created_count and not Notification.objects.exists():
            if a4:
                Notification.objects.create(
                    recipient=sama,
                    appointment=a4,
                    kind=Notification.Kind.BOOKING,
                    title='Appointment booked',
                    message=f'Your appointment {a4.code} with Dr. Sara Mahmoud is pending reception confirmation.',
                )
                Notification.objects.create(
                    recipient=dr_sara,
                    appointment=a4,
                    kind=Notification.Kind.BOOKING,
                    title='New appointment booked',
                    message=f'Sama Elsheikh booked {a4.code} on {next1}.',
                )
            if a3:
                Notification.objects.create(
                    recipient=receptionist,
                    appointment=a3,
                    kind=Notification.Kind.PAYMENT,
                    title='Offline payment received',
                    message=f'Card payment confirmed for {a3.code}.',
                )
            if a1:
                Notification.objects.create(
                    recipient=sama,
                    appointment=a1,
                    kind=Notification.Kind.SYSTEM,
                    title='Visit report available',
                    message=f'Dr. Ahmed Hassan added clinical notes for {a1.code}.',
                )

        return created_count
