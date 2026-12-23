from django.core import mail
from django.db import IntegrityError, transaction
from django.utils import timezone

from appointments.models import Appointment, Payment
from notifications.models import Notification

from .base import BaseAPITestCase


class BookingTests(BaseAPITestCase):

    def test_patient_books_and_it_starts_pending_unpaid(self):
        r = self.book(self.patient_user, self.slot())
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['status'], 'pending')
        self.assertEqual(r.data['payment_status'], 'unpaid')
        self.assertEqual(r.data['channel'], 'online')
        self.assertEqual(r.data['history'][0]['action'], 'created')
        # doctor and reception are told; the patient (the actor) is not
        recipients = set(Notification.objects.filter(
            appointment_id=r.data['id']).values_list('recipient_id', flat=True))
        self.assertIn(self.doctor_user.pk, recipients)
        self.assertIn(self.reception.pk, recipients)
        self.assertNotIn(self.patient_user.pk, recipients)

    def test_visit_type_is_independent_of_notes_and_preserved_when_rescheduled(self):
        c = self.as_user(self.reception)
        payload = {'patient': self.patient.pk, 'doctor': self.doctor.pk,
                   'start_at': self.slot().isoformat(), 'reason_for_visit': 'Review results'}
        invalid = c.post('/api/appointments/', {**payload, 'visit_type': 'online'}, format='json')
        self.assertEqual(invalid.status_code, 400)
        created = c.post('/api/appointments/', {**payload, 'visit_type': 'follow_up'}, format='json')
        self.assertEqual(created.status_code, 201, created.data)
        pk = created.data['id']
        r = self.as_user(self.patient_user).post(
            f'/api/appointments/{pk}/reschedule/', {'start_at': self.slot(hour=11).isoformat()}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['visit_type'], 'follow_up')
        self.assertEqual(r.data['reason_for_visit'], 'Review results')
        self.assertEqual(Appointment.objects.get(pk=pk).visit_type, 'follow_up')
        self.assertEqual(c.get('/api/appointments/').data['results'][0]['visit_type'], 'follow_up')

    def test_second_patient_cannot_take_same_slot(self):
        self.assertEqual(self.book(self.patient_user, self.slot()).status_code, 201)
        r = self.book(self.patient2_user, self.slot())
        self.assertEqual(r.status_code, 409)

    def test_database_constraint_blocks_overlap_even_without_the_api(self):
        r = self.book(self.patient_user, self.slot())
        first = Appointment.objects.get(pk=r.data['id'])
        with self.assertRaises(IntegrityError), transaction.atomic():
            Appointment.objects.create(
                patient=self.patient2, doctor=self.doctor, booked_by=self.admin,
                start_at=first.start_at + timezone.timedelta(minutes=10),
                end_at=first.end_at + timezone.timedelta(minutes=10))

    def test_race_between_check_and_save_is_caught_by_the_constraint(self):
        """Two requests pass the availability check at once; the DB must reject the loser."""
        from unittest import mock
        first = self.book(self.patient_user, self.slot())
        self.assertEqual(first.status_code, 201)
        start = self.slot()
        fake = {'start_at': start, 'end_at': start + timezone.timedelta(minutes=30),
                'status': 'available', 'appointment_id': None}
        with mock.patch('appointments.services.check_slot_bookable', return_value=fake):
            r = self.book(self.patient2_user, start)
        self.assertEqual(r.status_code, 409)
        self.assertEqual(Appointment.objects.filter(status='pending').count(), 1)

    def test_rejects_times_outside_schedule_in_past_or_beyond_window(self):
        off_grid = self.book(self.patient_user, self.slot(hour=10, minute=15))
        self.assertEqual(off_grid.status_code, 400)
        too_early = self.book(self.patient_user, self.slot(hour=7))
        self.assertEqual(too_early.status_code, 400)
        past = self.book(self.patient_user, self.slot(days=-1))
        self.assertEqual(past.status_code, 400)
        far = self.book(self.patient_user, self.slot(days=45))
        self.assertEqual(far.status_code, 400)

    def test_patient_cannot_book_for_someone_else_and_doctor_cannot_book(self):
        r = self.book(self.patient_user, self.slot(), patient=self.patient2)
        self.assertEqual(r.status_code, 403)
        r = self.book(self.doctor_user, self.slot(), patient=self.patient)
        self.assertEqual(r.status_code, 403)

    def test_reception_books_for_patient_and_must_name_one(self):
        self.assertEqual(self.book(self.reception, self.slot()).status_code, 400)
        r = self.book(self.reception, self.slot(), patient=self.patient)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['channel'], 'reception')

    def test_patient_cannot_be_in_two_places_at_once(self):
        other = self.make_user(
            'doctor', 'omar@duh.test', 'Omar Farouk',
            profile={'specialty': self.specialty, 'consultation_fee': 300,
                     'approval_status': 'approved'}).doctor_profile
        from schedules.models import DoctorSchedule
        import datetime as dt
        other.schedules.all().delete()
        for wd in range(7):
            DoctorSchedule.objects.create(doctor=other, weekday=wd,
                                          start_time=dt.time(9), end_time=dt.time(14))
        self.assertEqual(self.book(self.patient_user, self.slot()).status_code, 201)
        r = self.book(self.patient_user, self.slot(), doctor=other)
        self.assertEqual(r.status_code, 409)

    def test_unapproved_or_closed_doctor_cannot_be_booked(self):
        self.doctor.is_accepting_appointments = False
        self.doctor.save()
        self.assertEqual(self.book(self.patient_user, self.slot()).status_code, 400)


class LifecycleTests(BaseAPITestCase):

    def create(self, **kw):
        r = self.book(self.patient_user, self.slot(**kw))
        self.assertEqual(r.status_code, 201, r.data)
        return r.data['id']

    def test_confirm_records_payment_and_confirms(self):
        pk = self.create()
        r = self.as_user(self.reception).post(f'/api/appointments/{pk}/confirm/', {}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['status'], 'confirmed')
        self.assertEqual(r.data['payment_status'], 'paid')
        self.assertEqual(r.data['payment']['amount'], '250.00')
        self.assertTrue(r.data['payment']['receipt_number'].startswith('REC-'))
        self.assertEqual(Payment.objects.get(appointment_id=pk).received_by_id, self.reception.pk)
        self.assertEqual(
            self.as_user(self.reception).post(
                f'/api/appointments/{pk}/confirm/', {}, format='json').status_code, 409)

    def test_patient_and_doctor_cannot_confirm(self):
        pk = self.create()
        for user in (self.patient_user, self.doctor_user):
            r = self.as_user(user).post(f'/api/appointments/{pk}/confirm/', {}, format='json')
            self.assertEqual(r.status_code, 403)
        self.assertFalse(Payment.objects.exists())

    def test_complete_needs_confirmation_first(self):
        pk = self.create()
        doc = self.as_user(self.doctor_user)
        self.assertEqual(doc.post(f'/api/appointments/{pk}/complete/').status_code, 409)
        self.as_user(self.reception).post(f'/api/appointments/{pk}/confirm/', {}, format='json')
        r = doc.post(f'/api/appointments/{pk}/complete/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['status'], 'completed')
        # completed visits are read-only
        self.assertEqual(self.as_user(self.reception).post(
            f'/api/appointments/{pk}/cancel/', {'reason': 'other'}, format='json').status_code, 409)

    def test_cancel_releases_the_slot(self):
        pk = self.create()
        r = self.as_user(self.patient_user).post(
            f'/api/appointments/{pk}/cancel/', {'reason': 'patient_request'}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['status'], 'cancelled')
        self.assertEqual(self.book(self.patient2_user, self.slot()).status_code, 201)

    def test_cancellation_email_only_after_commit(self):
        pk = self.create()
        client = self.as_user(self.patient_user)
        url = f'/api/appointments/{pk}/cancel/'
        payload = {'reason': 'patient_request'}
        mail.outbox.clear()

        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            with transaction.atomic():
                response = client.post(url, payload, format='json')
                self.assertEqual(response.status_code, 200, response.data)
                transaction.set_rollback(True)

        self.assertEqual(Appointment.objects.get(pk=pk).status, Appointment.Status.PENDING)
        self.assertFalse(Notification.objects.filter(
            appointment_id=pk, title='Appointment cancelled').exists())
        self.assertFalse(callbacks)
        self.assertFalse(mail.outbox)

        # A successful retry should deliver exactly one message, after commit.
        with self.captureOnCommitCallbacks(execute=True):
            response = client.post(url, payload, format='json')
            self.assertEqual(response.status_code, 200, response.data)
            self.assertFalse(mail.outbox)
        self.assertEqual([m.to for m in mail.outbox], [[self.patient_user.email]])
        self.assertEqual(mail.outbox[0].subject, 'Appointment cancelled')

    def test_cancel_needs_a_valid_reason_and_refund_is_reception_only(self):
        pk = self.create()
        c = self.as_user(self.patient_user)
        self.assertEqual(c.post(f'/api/appointments/{pk}/cancel/', {}, format='json').status_code, 400)
        r = c.post(f'/api/appointments/{pk}/cancel/',
                   {'reason': 'patient_request', 'refund': True}, format='json')
        self.assertEqual(r.status_code, 403)

    def test_cancel_after_payment_keeps_record_and_can_refund(self):
        pk = self.create()
        rec = self.as_user(self.reception)
        rec.post(f'/api/appointments/{pk}/confirm/', {}, format='json')
        r = rec.post(f'/api/appointments/{pk}/cancel/',
                     {'reason': 'doctor_request', 'refund': True}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['payment']['status'], 'refunded')
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual([h['action'] for h in r.data['history']][-2:], ['cancelled', 'refunded'])

    def test_reschedule_moves_and_checks_availability(self):
        pk = self.create(hour=10)
        taken = self.book(self.patient2_user, self.slot(hour=11)).data['id']
        c = self.as_user(self.patient_user)
        r = c.post(f'/api/appointments/{pk}/reschedule/',
                   {'start_at': self.slot(hour=11).isoformat()}, format='json')
        self.assertEqual(r.status_code, 409)
        r = c.post(f'/api/appointments/{pk}/reschedule/',
                   {'start_at': self.slot(hour=12).isoformat(), 'reason': 'Busy'}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertIn('12:00', timezone.localtime(
            Appointment.objects.get(pk=pk).start_at).strftime('%H:%M'))
        self.assertEqual(r.data['history'][-1]['action'], 'rescheduled')
        # old slot is free again
        self.assertEqual(self.book(self.patient2_user, self.slot(hour=10)).status_code, 201)
        self.assertTrue(Appointment.objects.filter(pk=taken).exists())

    def test_reschedule_to_same_time_is_rejected_and_keeps_payment(self):
        pk = self.create()
        rec = self.as_user(self.reception)
        rec.post(f'/api/appointments/{pk}/confirm/', {}, format='json')
        same = rec.post(f'/api/appointments/{pk}/reschedule/',
                        {'start_at': self.slot().isoformat()}, format='json')
        self.assertEqual(same.status_code, 400)
        moved = rec.post(f'/api/appointments/{pk}/reschedule/',
                         {'start_at': self.slot(hour=13).isoformat()}, format='json')
        self.assertEqual(moved.status_code, 200)
        self.assertEqual(moved.data['status'], 'confirmed')
        self.assertEqual(moved.data['payment_status'], 'paid')


class VisibilityTests(BaseAPITestCase):

    def setUp(self):
        self.mine = self.book(self.patient_user, self.slot(hour=10)).data['id']
        self.theirs = self.book(self.patient2_user, self.slot(hour=11)).data['id']

    def test_patient_only_sees_own(self):
        c = self.as_user(self.patient_user)
        r = c.get('/api/appointments/')
        self.assertEqual([a['id'] for a in r.data['results']], [self.mine])
        self.assertEqual(c.get(f'/api/appointments/{self.theirs}/').status_code, 404)
        self.assertEqual(c.post(f'/api/appointments/{self.theirs}/cancel/',
                                {'reason': 'other'}, format='json').status_code, 404)

    def test_staff_list_has_counts_filters_and_search(self):
        c = self.as_user(self.reception)
        r = c.get('/api/appointments/')
        self.assertEqual(r.data['count'], 2)
        self.assertEqual(r.data['counts']['all'], 2)
        self.assertEqual(r.data['counts']['pending'], 2)
        self.assertEqual(c.get('/api/appointments/?q=Sama').data['count'], 1)
        self.assertEqual(c.get('/api/appointments/?q=0101234').data['count'], 1)
        self.assertEqual(c.get(f'/api/appointments/?q=APT-{self.theirs:06d}').data['count'], 1)
        self.assertEqual(c.get('/api/appointments/?status=confirmed').data['count'], 0)
        # counts ignore the active status filter (they drive the tabs)
        self.assertEqual(c.get('/api/appointments/?status=confirmed').data['counts']['pending'], 2)

    def test_receptionist_cannot_read_medical_details_doctor_can(self):
        self.patient.allergies = 'Penicillin'
        self.patient.save()
        rec = self.as_user(self.reception).get(f'/api/appointments/{self.mine}/')
        self.assertNotIn('allergies', rec.data['patient_profile'])
        doc = self.as_user(self.doctor_user).get(f'/api/appointments/{self.mine}/')
        self.assertEqual(doc.data['patient_profile']['allergies'], 'Penicillin')

    def test_other_doctor_sees_nothing(self):
        other = self.make_user('doctor', 'x@duh.test', 'Other Doc', profile={
            'specialty': self.specialty, 'consultation_fee': 100})
        self.assertEqual(self.as_user(other).get('/api/appointments/').data['count'], 0)

    def test_visit_record_flow(self):
        rec, doc = self.as_user(self.reception), self.as_user(self.doctor_user)
        url = f'/api/appointments/{self.mine}/record/'
        self.assertEqual(doc.put(url, {'diagnosis': 'x'}, format='json').status_code, 400)  # not arrived
        rec.post(f'/api/appointments/{self.mine}/confirm/', {}, format='json')
        self.assertEqual(self.as_user(self.patient_user).put(
            url, {'diagnosis': 'x'}, format='json').status_code, 403)
        r = doc.put(url, {'diagnosis': 'Back pain', 'prescription': 'Paracetamol'}, format='json')
        self.assertEqual(r.status_code, 200)
        doc.post(f'/api/appointments/{self.mine}/complete/')
        mine = self.as_user(self.patient_user).get('/api/medical-record/')
        self.assertEqual(mine.data['results'][0]['record']['diagnosis'], 'Back pain')
        self.assertEqual(rec.get('/api/medical-record/').status_code, 403)


class PaymentTests(BaseAPITestCase):

    def test_payment_list_summary_and_export(self):
        a = self.book(self.patient_user, self.slot(hour=10)).data['id']
        self.book(self.patient2_user, self.slot(hour=11))
        rec = self.as_user(self.reception)
        rec.post(f'/api/appointments/{a}/confirm/', {'method': 'card'}, format='json')

        rows = rec.get('/api/payments/').data['results']
        self.assertEqual(len(rows), 2)
        self.assertEqual({r['payment_status'] for r in rows}, {'paid', 'unpaid'})
        self.assertEqual(rec.get('/api/payments/?payment_status=paid').data['count'], 1)
        self.assertEqual(rec.get('/api/payments/?method=card').data['count'], 1)

        summary = rec.get('/api/payments/summary/').data
        self.assertEqual(float(summary['total_revenue']), 250.0)
        self.assertEqual(summary['payments_count'], 1)
        self.assertEqual(float(summary['outstanding_amount']), 250.0)

        csv = rec.get('/api/payments/export/')
        self.assertEqual(csv['Content-Type'].split(';')[0], 'text/csv')
        self.assertIn('Receipt', csv.content.decode())
        self.assertEqual(self.as_user(self.patient_user).get('/api/payments/').status_code, 403)
