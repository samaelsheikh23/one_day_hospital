import datetime as dt

from django.utils import timezone
from rest_framework.test import APIClient

from core.testing import BaseAPITestCase

from .models import BlockedSlot, ScheduleOverride


class SlotTests(BaseAPITestCase):
    def date(self, days=3):
        return timezone.localdate() + dt.timedelta(days=days)

    def slots(self, days=3, client=None):
        d = self.date(days)
        r = (client or APIClient()).get(f'/api/doctors/{self.doctor.pk}/slots/?date={d}')
        self.assertEqual(r.status_code, 200, r.data)
        return r.data['slots']

    def test_new_doctor_default_clinic_hours(self):
        other = self.make_user(
            'doctor',
            'new@duh.test',
            'New Doctor',
            profile={'specialty': self.specialty, 'consultation_fee': 150, 'approval_status': 'approved'},
        )
        day = next(self.date(n) for n in range(1, 4) if self.date(n).weekday() != 4)
        slots = APIClient().get(f'/api/doctors/{other.pk}/slots/?date={day}').data['slots']
        self.assertEqual(len(slots), 26)
        self.assertEqual(slots[0]['start_at'].time(), dt.time.fromisoformat('09:00:00'))
        self.assertEqual(slots[-1]['start_at'].time(), dt.time.fromisoformat('21:30:00'))
        self.assertEqual(slots[-1]['end_at'].time(), dt.time.fromisoformat('22:00:00'))
        self.assertEqual(other.doctor_profile.schedules.count(), 6)

    def test_ten_half_hour_slots_all_available(self):
        slots = self.slots()
        self.assertEqual(len(slots), 10)
        self.assertEqual({s['status'] for s in slots}, {'available'})
        self.assertNotIn('appointment_id', slots[0])  # hidden from the public

    def test_booked_slot_is_marked_and_staff_see_the_appointment(self):
        r = self.book(self.patient_user, self.slot(hour=10))
        slots = self.slots()
        booked = [s for s in slots if s['status'] == 'booked']
        self.assertEqual(len(booked), 1)
        staff = self.slots(client=self.as_user(self.reception))
        self.assertEqual([s['appointment_id'] for s in staff if s['status'] == 'booked'], [r.data['id']])

    def test_day_off_and_custom_hours_override_the_week(self):
        d = self.date(4)
        ScheduleOverride.objects.create(doctor=self.doctor, date=d, kind='day_off', reason='Leave')
        self.assertEqual(self.slots(4), [])
        d2 = self.date(5)
        ScheduleOverride.objects.create(
            doctor=self.doctor, date=d2, kind='custom_hours', start_time=dt.time(9), end_time=dt.time(11)
        )
        self.assertEqual(len(self.slots(5)), 4)

    def test_blocked_slot_cannot_be_booked_and_can_be_reopened(self):
        rec = self.as_user(self.reception)
        start = self.slot(hour=10)
        r = rec.post(
            f'/api/doctors/{self.doctor.pk}/blocked-slots/',
            {'start_at': start.isoformat(), 'reason': 'Break'},
            format='json',
        )
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(self.book(self.patient_user, start).status_code, 409)
        self.assertEqual(sum(1 for s in self.slots() if s['status'] == 'blocked'), 1)
        self.assertEqual(
            rec.delete(f'/api/doctors/{self.doctor.pk}/blocked-slots/{r.data["id"]}/').status_code, 204
        )
        self.assertEqual(self.book(self.patient_user, start).status_code, 201)

    def test_cannot_block_a_booked_slot_or_a_non_slot(self):
        start = self.slot(hour=10)
        self.book(self.patient_user, start)
        rec = self.as_user(self.reception)
        self.assertEqual(
            rec.post(
                f'/api/doctors/{self.doctor.pk}/blocked-slots/',
                {'start_at': start.isoformat()},
                format='json',
            ).status_code,
            409,
        )
        self.assertEqual(
            rec.post(
                f'/api/doctors/{self.doctor.pk}/blocked-slots/',
                {'start_at': self.slot(hour=10, minute=7).isoformat()},
                format='json',
            ).status_code,
            400,
        )
        self.assertEqual(
            self.as_user(self.patient_user)
            .post(
                f'/api/doctors/{self.doctor.pk}/blocked-slots/',
                {'start_at': self.slot(hour=12).isoformat()},
                format='json',
            )
            .status_code,
            403,
        )

    def test_slot_duration_change_regenerates_slots_without_touching_bookings(self):
        appt = self.book(self.patient_user, self.slot(hour=10)).data['id']
        self.doctor.slot_duration_minutes = 60
        self.doctor.save()
        self.assertEqual(len(self.slots()), 5)
        from appointments.models import Appointment

        self.assertEqual(Appointment.objects.get(pk=appt).status, 'pending')

    def test_missing_or_bad_date(self):
        c = APIClient()
        self.assertEqual(c.get(f'/api/doctors/{self.doctor.pk}/slots/').status_code, 400)
        self.assertEqual(c.get(f'/api/doctors/{self.doctor.pk}/slots/?date=31-12-2026').status_code, 400)
        self.assertEqual(c.get('/api/doctors/99999/slots/?date=2030-01-01').status_code, 404)


class ScheduleEditingTests(BaseAPITestCase):
    def windows(self, *days):
        return [{'weekday': d, 'start_time': '09:00', 'end_time': '13:00', 'is_active': True} for d in days]

    def test_public_can_read_weekly_schedule(self):
        r = APIClient().get(f'/api/doctors/{self.doctor.pk}/schedule/')
        self.assertEqual(len(r.data), 7)

    def test_doctor_and_admin_replace_weekly_schedule_others_cannot(self):
        url = f'/api/doctors/{self.doctor.pk}/schedule/'
        body = self.windows(6, 1, 3)
        self.assertEqual(self.as_user(self.reception).put(url, body, format='json').status_code, 403)
        self.assertEqual(self.as_user(self.patient_user).put(url, body, format='json').status_code, 403)
        r = self.as_user(self.doctor_user).put(url, body, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(len(r.data['windows']), 3)
        self.assertEqual(
            self.as_user(self.admin).put(url, {'windows': self.windows(0)}, format='json').status_code, 200
        )
        other = self.make_user(
            'doctor', 'o@duh.test', 'Other', profile={'specialty': self.specialty, 'consultation_fee': 1}
        )
        self.assertEqual(self.as_user(other).put(url, body, format='json').status_code, 403)

    def test_overlapping_or_inverted_windows_are_rejected(self):
        url = f'/api/doctors/{self.doctor.pk}/schedule/'
        c = self.as_user(self.doctor_user)
        overlap = [
            {'weekday': 0, 'start_time': '09:00', 'end_time': '12:00'},
            {'weekday': 0, 'start_time': '11:00', 'end_time': '14:00'},
        ]
        self.assertEqual(c.put(url, overlap, format='json').status_code, 400)
        inverted = [{'weekday': 0, 'start_time': '12:00', 'end_time': '09:00'}]
        self.assertEqual(c.put(url, inverted, format='json').status_code, 400)
        split = [
            {'weekday': 0, 'start_time': '09:00', 'end_time': '12:00'},
            {'weekday': 0, 'start_time': '16:00', 'end_time': '19:00'},
        ]
        self.assertEqual(c.put(url, split, format='json').status_code, 200)

    def test_outside_clinic_hours_rejected_for_windows_and_overrides(self):
        c = self.as_user(self.doctor_user)
        base = f'/api/doctors/{self.doctor.pk}'
        date = str(timezone.localdate() + dt.timedelta(days=3))
        for start, end in [('08:59', '21:00'), ('09:00', '22:01')]:
            window = {'start_time': start, 'end_time': end}
            self.assertEqual(
                c.put(f'{base}/schedule/', [{**window, 'weekday': 0}], format='json').status_code, 400
            )
            self.assertEqual(
                c.post(
                    f'{base}/overrides/', {**window, 'date': date, 'kind': 'custom_hours'}, format='json'
                ).status_code,
                400,
            )

    def test_shrinking_hours_reports_affected_appointments_but_keeps_them(self):
        appt = self.book(self.patient_user, self.slot(hour=13)).data['id']
        url = f'/api/doctors/{self.doctor.pk}/schedule/'
        shorter = [{'weekday': d, 'start_time': '09:00', 'end_time': '11:00'} for d in range(7)]
        r = self.as_user(self.doctor_user).put(url, shorter, format='json')
        self.assertEqual([a['id'] for a in r.data['affected_appointments']], [appt])
        from appointments.models import Appointment

        self.assertEqual(Appointment.objects.get(pk=appt).status, 'pending')

    def test_time_off_crud_and_affected_count(self):
        d = timezone.localdate() + dt.timedelta(days=3)
        self.book(self.patient_user, self.slot(days=3, hour=10))
        c = self.as_user(self.doctor_user)
        url = f'/api/doctors/{self.doctor.pk}/overrides/'
        r = c.post(url, {'date': str(d), 'kind': 'day_off', 'reason': 'Annual leave'}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['affected_appointments'], 1)
        self.assertEqual(c.post(url, {'date': str(d)}, format='json').status_code, 409)
        past = timezone.localdate() - dt.timedelta(days=1)
        self.assertEqual(c.post(url, {'date': str(past)}, format='json').status_code, 400)
        self.assertEqual(len(c.get(url).data), 1)
        self.assertEqual(c.delete(f'{url}{r.data["id"]}/').status_code, 204)
        self.assertEqual(self.as_user(self.patient_user).get(url).status_code, 403)

    def test_custom_hours_validation(self):
        d = str(timezone.localdate() + dt.timedelta(days=6))
        c = self.as_user(self.admin)
        url = f'/api/doctors/{self.doctor.pk}/overrides/'
        self.assertEqual(c.post(url, {'date': d, 'kind': 'custom_hours'}, format='json').status_code, 400)
        self.assertEqual(
            c.post(
                url,
                {'date': d, 'kind': 'custom_hours', 'start_time': '12:00', 'end_time': '10:00'},
                format='json',
            ).status_code,
            400,
        )
        self.assertEqual(
            c.post(
                url,
                {'date': d, 'kind': 'custom_hours', 'start_time': '10:00', 'end_time': '12:00'},
                format='json',
            ).status_code,
            201,
        )

    def test_overview_board(self):
        d = timezone.localdate() + dt.timedelta(days=3)
        self.book(self.patient_user, self.slot(days=3, hour=10))
        BlockedSlot.objects.create(doctor=self.doctor, start_at=self.slot(days=3, hour=11))
        r = self.as_user(self.reception).get(f'/api/doctors/schedules/overview/?date={d}')
        self.assertEqual(r.status_code, 200, r.data)
        row = r.data['doctors'][0]
        self.assertEqual((row['total_slots'], row['booked'], row['blocked'], row['available']), (10, 1, 1, 8))
        self.assertEqual(r.data['doctors_on_duty'], 1)
        self.assertEqual(
            self.as_user(self.patient_user).get(f'/api/doctors/schedules/overview/?date={d}').status_code, 403
        )
