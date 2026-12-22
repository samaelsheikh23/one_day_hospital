from django.core import mail
from django.db import transaction

from core.models import SystemSetting
from core.testing import BaseAPITestCase
from notifications.models import Notification

from .models import Appointment, Payment


class CancellationTests(BaseAPITestCase):
    def setUp(self):
        booking = self.book(self.patient_user, self.slot())
        self.assertEqual(booking.status_code, 201)
        self.pk = booking.data['id']
        self.url = f'/api/appointments/{self.pk}/cancel/'
        mail.outbox.clear()

    def recipients(self):
        return list(
            Notification.objects.filter(appointment_id=self.pk, title='Appointment cancelled').values_list(
                'recipient_id', flat=True
            )
        )

    def test_patient_cancellation_notifies_doctor_and_staff_once(self):
        client = self.as_user(self.patient_user)
        payload = {'reason': 'patient_request'}
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(client.post(self.url, payload, format='json').status_code, 200)
            self.assertEqual(client.post(self.url, payload, format='json').status_code, 409)
        self.assertCountEqual(self.recipients(), [self.doctor_user.pk, self.reception.pk, self.admin.pk])
        self.assertEqual([m.to for m in mail.outbox], [[self.patient_user.email]])
        self.assertEqual(mail.outbox[0].subject, 'Appointment cancelled')

    def test_reception_cancellation_respects_email_preferences(self):
        SystemSetting.objects.update_or_create(key='notify_patients', defaults={'value': False})
        with self.captureOnCommitCallbacks(execute=True):
            result = self.as_user(self.reception).post(
                self.url, {'reason': 'other', 'refund': True}, format='json'
            )
        self.assertEqual(result.status_code, 200)
        self.assertCountEqual(self.recipients(), [self.doctor_user.pk, self.patient_user.pk])
        self.assertFalse(mail.outbox)
        self.assertFalse(Payment.objects.exists())
        self.assertEqual([row['action'] for row in result.data['history']], ['created', 'cancelled'])

    def test_rolled_back_cancellation_leaves_no_alert_or_email(self):
        with self.captureOnCommitCallbacks(execute=True) as callbacks, transaction.atomic():
            result = self.as_user(self.patient_user).post(self.url, {'reason': 'other'}, format='json')
            self.assertEqual(result.status_code, 200)
            self.assertTrue(self.recipients())
            transaction.set_rollback(True)
        self.assertEqual(Appointment.objects.get(pk=self.pk).status, Appointment.Status.PENDING)
        self.assertFalse(self.recipients())
        self.assertFalse(callbacks)
        self.assertFalse(mail.outbox)

    def test_paid_visit_without_refund_keeps_the_payment(self):
        client = self.as_user(self.reception)
        client.post(f'/api/appointments/{self.pk}/confirm/', {}, format='json')
        result = client.post(self.url, {'reason': 'other'}, format='json')
        self.assertEqual(result.status_code, 200)
        self.assertEqual(Payment.objects.get(appointment_id=self.pk).status, Payment.Status.PAID)
        self.assertEqual(
            [row['action'] for row in result.data['history']], ['created', 'confirmed', 'cancelled']
        )
