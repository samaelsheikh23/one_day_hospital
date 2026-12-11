from rest_framework.test import APIClient

from appointments.models import Appointment
from core.testing import BaseAPITestCase
from notifications.models import Notification
from specialties.models import Specialty


class SettingsTests(BaseAPITestCase):

    def test_public_settings_are_limited_and_open(self):
        r = APIClient().get('/api/settings/public/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['currency'], 'EGP')
        self.assertEqual(r.data['time_zone'], 'Africa/Cairo')
        self.assertNotIn('password_min_length', r.data)

    def test_admin_updates_with_validation_and_it_takes_effect(self):
        c = self.as_user(self.admin)
        self.assertEqual(c.put('/api/settings/', {'booking_window_days': 0}, format='json').status_code, 400)
        self.assertEqual(c.put('/api/settings/', {'nope': 1}, format='json').status_code, 400)
        self.assertEqual(c.put('/api/settings/', {'currency': 'GBP'}, format='json').status_code, 400)
        self.assertEqual(c.put('/api/settings/', {'booking_window_days': 5}, format='json').status_code, 200)
        self.assertEqual(c.get('/api/settings/').data['booking_window_days'], 5)
        # the booking window is now enforced
        self.assertEqual(self.book(self.patient_user, self.slot(days=10)).status_code, 400)
        self.assertEqual(self.book(self.patient_user, self.slot(days=3)).status_code, 201)

    def test_password_policy_setting_is_enforced(self):
        self.as_user(self.admin).put('/api/settings/', {'password_min_length': 12}, format='json')
        r = APIClient().post('/api/accounts/register/', {'email': 'p@x.test', 'password': 'Short1aa'}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_notify_patients_switch_controls_email(self):
        from django.core import mail
        self.as_user(self.admin).put('/api/settings/', {'notify_patients': False}, format='json')
        mail.outbox.clear()
        self.book(self.patient_user, self.slot())
        self.assertEqual(len(mail.outbox), 0)

    def test_non_admin_cannot_write_settings(self):
        for user in (self.reception, self.doctor_user, self.patient_user):
            self.assertEqual(self.as_user(user).put(
                '/api/settings/', {'currency': 'EGP'}, format='json').status_code, 403)

    def test_role_permission_matrix(self):
        c = self.as_user(self.admin)
        r = c.get('/api/settings/role-permissions/')
        perms = r.data['permissions']
        self.assertTrue(all(all(a.values()) for a in perms['admin'].values()))
        self.assertFalse(perms['receptionist']['reports']['view'])
        up = c.put('/api/settings/role-permissions/',
                   {'receptionist': {'reports': {'view': True}}}, format='json')
        self.assertEqual(up.status_code, 200, up.data)
        self.assertTrue(c.get('/api/settings/role-permissions/').data['permissions']['receptionist']['reports']['view'])
        self.assertEqual(c.put('/api/settings/role-permissions/',
                               {'admin': {'reports': {'view': False}}}, format='json').status_code, 400)
        self.assertEqual(c.put('/api/settings/role-permissions/',
                               {'doctor': {'bogus': {'view': True}}}, format='json').status_code, 400)
        self.assertEqual(self.as_user(self.reception).get('/api/settings/role-permissions/').status_code, 403)


class SpecialtyTests(BaseAPITestCase):

    def test_public_sees_active_only_admin_sees_all(self):
        Specialty.objects.create(name='Hidden', is_active=False)
        self.assertEqual(APIClient().get('/api/specialties/').data['count'], 1)
        self.assertEqual(self.as_user(self.admin).get('/api/specialties/').data['count'], 2)
        self.assertEqual(APIClient().get('/api/specialties/').data['results'][0]['doctor_count'], 1)

    def test_crud_rules(self):
        c = self.as_user(self.admin)
        r = c.post('/api/specialties/', {'name': 'Dentistry', 'doctor_ids': [self.doctor.pk]}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.doctor.refresh_from_db()
        self.assertEqual(self.doctor.specialty.name, 'Dentistry')
        self.assertEqual(c.post('/api/specialties/', {'name': 'dentistry'}, format='json').status_code, 400)
        self.assertEqual(c.delete(f"/api/specialties/{r.data['id']}/").status_code, 409)  # has a doctor
        self.assertEqual(c.post(f"/api/specialties/{r.data['id']}/reassign/",
                                {'to': self.specialty.pk}, format='json').data['moved'], 1)
        self.assertEqual(c.delete(f"/api/specialties/{r.data['id']}/").status_code, 204)
        for user in (self.reception, self.doctor_user, self.patient_user):
            self.assertEqual(self.as_user(user).post(
                '/api/specialties/', {'name': 'X'}, format='json').status_code, 403)


class NotificationTests(BaseAPITestCase):

    def test_list_counts_mark_read(self):
        self.book(self.patient_user, self.slot())
        c = self.as_user(self.doctor_user)
        r = c.get('/api/notifications/')
        self.assertEqual(r.data['counts']['unread'], 1)
        self.assertEqual(r.data['counts']['booking'], 1)
        nid = r.data['results'][0]['id']
        self.assertEqual(c.get('/api/notifications/unread-count/').data['unread'], 1)
        self.assertTrue(c.post(f'/api/notifications/{nid}/read/').data['is_read'])
        self.assertEqual(c.get('/api/notifications/?unread=1').data['count'], 0)

    def test_users_only_see_their_own_and_mark_all(self):
        self.book(self.patient_user, self.slot())
        self.assertEqual(self.as_user(self.patient2_user).get('/api/notifications/').data['count'], 0)
        rec = self.as_user(self.reception)
        self.assertEqual(rec.post('/api/notifications/read-all/').data['marked_read'], 1)
        self.assertEqual(rec.get('/api/notifications/unread-count/').data['unread'], 0)
        other = Notification.objects.filter(recipient=self.doctor_user).first()
        self.assertEqual(rec.post(f'/api/notifications/{other.pk}/read/').status_code, 404)

    def test_confirm_notifies_patient_and_doctor(self):
        appt = self.book(self.patient_user, self.slot()).data['id']
        self.as_user(self.reception).post(f'/api/appointments/{appt}/confirm/', {}, format='json')
        self.assertTrue(Notification.objects.filter(
            recipient=self.patient_user, title='Appointment confirmed').exists())
        self.assertTrue(Notification.objects.filter(
            appointment_id=appt, recipient=self.admin, title='Offline payment received').exists())
        self.assertFalse(Notification.objects.filter(
            recipient=self.patient_user, title='Offline payment received').exists())
        self.assertEqual(Appointment.objects.get(pk=appt).status, 'confirmed')


class AssistantChatTests(BaseAPITestCase):

    def test_chat_queries_live_db_and_persists_history(self):
        c = APIClient()
        r = c.post('/api/assistant/chat/', {
            'message': 'What specialties and doctors do you have?',
            'lang': 'en',
        }, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        sid = r.data['session_id']
        self.assertIn('Orthopedics', r.data['reply'])

        # Arabic query for doctor / fees — responds strictly in Arabic without English leaks
        r2 = c.post('/api/assistant/chat/', {
            'session_id': sid,
            'message': 'سعر كشف دكتور أحمد كام؟',
            'lang': 'ar',
        }, format='json')
        self.assertEqual(r2.status_code, 201, r2.data)
        self.assertIn('أحمد', r2.data['reply'])
        self.assertNotIn('Ahmed', r2.data['reply'])
        self.assertTrue(len(r2.data['actions']) >= 1)

        # Follow-up question remembers context from chat history
        r_follow = c.post('/api/assistant/chat/', {
            'session_id': sid,
            'message': 'مواعيده بكرة؟',
            'lang': 'ar',
        }, format='json')
        self.assertEqual(r_follow.status_code, 201, r_follow.data)
        self.assertIn('أحمد', r_follow.data['reply'])

        # History endpoint returns persisted messages from PostgreSQL
        hist = c.get(f'/api/assistant/chat/?session_id={sid}')
        self.assertEqual(hist.status_code, 200)
        self.assertEqual(len(hist.data['messages']), 6)

        # Authenticated patient sees their booked appointments in Arabic
        self.book(self.patient_user, self.slot())
        p = self.as_user(self.patient_user)
        r3 = p.post('/api/assistant/chat/', {
            'session_id': sid,
            'message': 'مواعيدي القادمة',
            'lang': 'ar',
        }, format='json')
        self.assertEqual(r3.status_code, 201, r3.data)
        self.assertIn('أحمد', r3.data['reply'])
        self.assertNotIn('Pending', r3.data['reply'])

        # Arabic booking instructions stay strictly Arabic
        r_book = c.post('/api/assistant/chat/', {
            'session_id': sid,
            'message': 'إزاي أحجز موعد؟',
            'lang': 'ar',
        }, format='json')
        self.assertEqual(r_book.status_code, 201, r_book.data)
        self.assertIn('احجز', r_book.data['reply'])
        self.assertNotIn('Pending', r_book.data['reply'])

        # English message replies in English even if UI lang is set to 'ar'
        r_en = c.post('/api/assistant/chat/', {
            'session_id': sid,
            'message': 'I have severe knee pain, which specialty should I visit?',
            'lang': 'ar',
        }, format='json')
        self.assertEqual(r_en.status_code, 201, r_en.data)
        self.assertIn('Orthopedics', r_en.data['reply'])

        # Arabic symptom message replies in Arabic even if UI lang is set to 'en'
        r_sym_ar = c.post('/api/assistant/chat/', {
            'session_id': sid,
            'message': 'عندي ألم شديد في أسناني',
            'lang': 'en',
        }, format='json')
        self.assertEqual(r_sym_ar.status_code, 201, r_sym_ar.data)
        self.assertIn('الأسنان', r_sym_ar.data['reply'])

        r_ortho_ar = c.post('/api/assistant/chat/', {
            'session_id': sid,
            'message': 'عندي ألم في الركبة والعظام',
            'lang': 'en',
        }, format='json')
        self.assertEqual(r_ortho_ar.status_code, 201, r_ortho_ar.data)
        self.assertIn('العظام', r_ortho_ar.data['reply'])

        # Hospital working hours & contact query
        r_loc = c.post('/api/assistant/chat/', {
            'session_id': sid,
            'message': 'Where is the hospital and what are your working hours?',
            'lang': 'en',
        }, format='json')
        self.assertEqual(r_loc.status_code, 201, r_loc.data)
        self.assertIn('Damanhour', r_loc.data['reply'])

        # Clear history
        self.assertEqual(c.delete(f'/api/assistant/chat/?session_id={sid}').status_code, 204)
        self.assertEqual(len(c.get(f'/api/assistant/chat/?session_id={sid}').data['messages']), 0)


class ContactSupportTests(BaseAPITestCase):

    def test_contact_and_it_support_sends_email_to_support(self):
        from django.core import mail
        from django.test import override_settings

        c = APIClient()
        with override_settings(STRICT_AUTH_CONSTRAINTS=True):
            # Rejects non-gmail or dotted email
            bad = c.post('/api/contact/', {
                'name': 'Ali Hassan',
                'email': 'ali.hassan@gmail.com',
                'subject': 'Need help',
                'message': 'Cannot see my appointment.',
                'source': 'it_support',
            }, format='json')
            self.assertEqual(bad.status_code, 400)

            mail.outbox.clear()
            ok = c.post('/api/contact/', {
                'name': 'Ali Hassan',
                'email': 'alihassan@gmail.com',
                'subject': 'IT Support / Help Request',
                'message': 'Please help me update my schedule.',
                'source': 'it_support',
            }, format='json')
            self.assertEqual(ok.status_code, 201, ok.data)
            self.assertEqual(ok.data['emailed_to'], 'samaelsheikh2006@gmail.com')
            self.assertEqual(len(mail.outbox), 1)
            self.assertEqual(mail.outbox[0].to, ['samaelsheikh2006@gmail.com'])
            self.assertEqual(mail.outbox[0].reply_to, ['alihassan@gmail.com'])
            self.assertIn('IT Support / Help', mail.outbox[0].subject)
            self.assertIn('Please help me update my schedule.', mail.outbox[0].body)
