import json
from typing import ClassVar
from unittest.mock import patch

from django.core import mail
from django.core.mail.backends.locmem import EmailBackend
from django.test import override_settings
from rest_framework.test import APIClient

from appointments.models import Appointment
from core.models import ContactMessage
from core.testing import BaseAPITestCase
from notifications.models import Notification
from specialties.models import Specialty


class SettingsTests(BaseAPITestCase):
    def test_public_settings_are_limited_and_open(self):
        r = APIClient().get('/api/settings/public/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['currency'], 'EGP')
        self.assertEqual(r.data['time_zone'], 'Africa/Cairo')
        self.assertEqual(r.data['support_email'], 'info@onedayhospital.dmu.edu.eg')
        self.assertEqual(r.data['support_phone'], '')
        self.assertIn('working_hours', r.data)
        self.assertNotIn('password_min_length', r.data)

    def test_admin_updates_website_settings(self):
        c = self.as_user(self.admin)
        r = c.put(
            '/api/settings/',
            {
                'hospital_name': 'Damanhour Medical Center',
                'display_name': 'ODH Portal',
                'support_email': 'help@gmail.com',
                'support_phone': '+20 100 000 0000',
                'working_hours': 'Sat - Thu 9am - 5pm',
                'currency': 'USD',
                'notify_patients': True,
                'email_notifications': False,
                'sms_notifications': True,
            },
            format='json',
        )
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['support_email'], 'help@gmail.com')
        self.assertFalse(r.data['email_notifications'])
        pub = APIClient().get('/api/settings/public/').data
        self.assertEqual(pub['support_email'], 'help@gmail.com')
        self.assertEqual(c.put('/api/settings/', {'support_phone': ''}, format='json').status_code, 200)
        self.assertEqual(APIClient().get('/api/settings/public/').data['support_phone'], '')

    def test_admin_updates_with_validation_and_it_takes_effect(self):
        c = self.as_user(self.admin)
        self.assertEqual(
            c.put('/api/settings/', {'support_email': 'invalid'}, format='json').status_code, 400
        )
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
        r = APIClient().post(
            '/api/accounts/register/', {'email': 'p@x.test', 'password': 'Short1aa'}, format='json'
        )
        self.assertEqual(r.status_code, 400)

    def test_notify_patients_switch_controls_email(self):
        self.as_user(self.admin).put('/api/settings/', {'notify_patients': False}, format='json')
        mail.outbox.clear()
        self.book(self.patient_user, self.slot())
        self.assertEqual(len(mail.outbox), 0)

    def test_non_admin_cannot_write_settings(self):
        for user in (self.reception, self.doctor_user, self.patient_user):
            self.assertEqual(
                self.as_user(user).put('/api/settings/', {'currency': 'EGP'}, format='json').status_code, 403
            )

    def test_role_permission_matrix(self):
        c = self.as_user(self.admin)
        r = c.get('/api/settings/role-permissions/')
        perms = r.data['permissions']
        self.assertTrue(all(all(a.values()) for a in perms['admin'].values()))
        self.assertFalse(perms['receptionist']['reports']['view'])
        up = c.put(
            '/api/settings/role-permissions/', {'receptionist': {'reports': {'view': True}}}, format='json'
        )
        self.assertEqual(up.status_code, 200, up.data)
        self.assertTrue(
            c.get('/api/settings/role-permissions/').data['permissions']['receptionist']['reports']['view']
        )
        self.assertEqual(
            c.put(
                '/api/settings/role-permissions/', {'admin': {'reports': {'view': False}}}, format='json'
            ).status_code,
            400,
        )
        self.assertEqual(
            c.put(
                '/api/settings/role-permissions/', {'doctor': {'bogus': {'view': True}}}, format='json'
            ).status_code,
            400,
        )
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
        duplicate = c.post('/api/specialties/', {'name': 'Dentistry'}, format='json')
        self.assertEqual(duplicate.status_code, 201, duplicate.data)
        self.assertNotEqual(duplicate.data['id'], r.data['id'])
        self.assertEqual(c.delete(f'/api/specialties/{r.data["id"]}/').status_code, 409)  # has a doctor
        self.assertEqual(
            c.post(
                f'/api/specialties/{r.data["id"]}/reassign/', {'to': self.specialty.pk}, format='json'
            ).data['moved'],
            1,
        )
        self.assertEqual(c.delete(f'/api/specialties/{r.data["id"]}/').status_code, 204)
        for user in (self.reception, self.doctor_user, self.patient_user):
            self.assertEqual(
                self.as_user(user).post('/api/specialties/', {'name': 'X'}, format='json').status_code, 403
            )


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
        self.assertTrue(
            Notification.objects.filter(recipient=self.patient_user, title='Appointment confirmed').exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                appointment_id=appt, recipient=self.admin, title='Offline payment received'
            ).exists()
        )
        self.assertFalse(
            Notification.objects.filter(
                recipient=self.patient_user, title='Offline payment received'
            ).exists()
        )
        self.assertEqual(Appointment.objects.get(pk=appt).status, 'confirmed')


class AssistantChatTests(BaseAPITestCase):
    def test_arabic_names_follow_the_current_account(self):
        client = self.as_user(self.patient_user)
        self.patient_user.first_name = 'Reem'
        self.patient_user.last_name = 'Farouk'
        self.patient_user.save()
        me = client.get('/api/accounts/me/').data
        self.assertEqual(me['full_name'], 'Reem Farouk')
        self.assertEqual(me['full_name_ar'], 'ريم فاروق')

    def test_arabic_directory_keeps_original_names(self):
        from core.localization import arabic_doctor_name

        names = {
            'Ahmed Hassan': 'أحمد حسن',
            'Laila Adel': 'ليلى عادل',
            'Karim Nabil': 'كريم نبيل',
            'Youssef Ali': 'يوسف علي',
            'Mona El-Sayed': 'منى السيد',
            'ليلى أحمد': 'ليلى أحمد',
        }
        for original, translated in names.items():
            self.assertEqual(arabic_doctor_name(original), translated)
        doctor = APIClient().get('/api/doctors/').data['results'][0]
        self.assertEqual(doctor['full_name'], 'Ahmed Hassan')
        self.assertEqual(doctor['full_name_ar'], 'أحمد حسن')

    @override_settings(ASSISTANT_PROVIDER='gemini', GEMINI_MODEL='gemini-3.1-flash-lite')
    @patch.dict('os.environ', {'GEMINI_API_KEY': 'test-gemini-key'})
    @patch('core.assistant.urllib.request.urlopen')
    def test_gemini_uses_only_opted_in_public_questions(self, request):
        client = self.as_user(self.patient_user)
        cfg = client.get('/api/settings/public/').data
        self.assertTrue(cfg['assistant_opt_in'])
        self.assertEqual(cfg['assistant_provider'], 'gemini')
        self.assertNotIn('test-gemini-key', str(cfg))
        url = '/api/assistant/chat/'
        sid = client.post(url, {'message': 'Private history'}, format='json').data['session_id']
        for text in ['My appointments', 'حجوزاتي', 'Contact me at test@example.org', 'رقمي ٠١١٠٠٠٠٠٠٠٠']:
            client.post(url, {'message': text, 'session_id': sid, 'use_ai': True}, format='json')
        request.assert_not_called()
        request.return_value.__enter__.return_value.read.return_value = json.dumps(
            {
                'candidates': [
                    {
                        'finishReason': 'STOP',
                        'content': {
                            'parts': [
                                {'text': 'hidden', 'thought': True},
                                {'text': 'د. أحمد حسن متاح في العظام.'},
                            ]
                        },
                    }
                ],
            }
        ).encode()
        question = 'مين دكتور العظام؟'
        answer = client.post(
            url, {'message': question, 'lang': 'ar', 'session_id': sid, 'use_ai': True}, format='json'
        ).data
        self.assertEqual(answer['source'], 'gemini')
        self.assertEqual(answer['reply'], 'د. أحمد حسن متاح في العظام.')
        req = request.call_args.args[0]
        self.assertTrue(req.full_url.endswith('/models/gemini-3.1-flash-lite:generateContent'))
        self.assertEqual(req.get_header('X-goog-api-key'), 'test-gemini-key')
        payload = json.loads(req.data)
        self.assertEqual(payload['contents'], [{'role': 'user', 'parts': [{'text': question}]}])
        self.assertIn('تأكيد الحجز', payload['systemInstruction']['parts'][0]['text'])
        for value in ['Private history', self.patient_user.email, sid, 'test-gemini-key']:
            self.assertNotIn(value, str(payload) + req.full_url)
        request.side_effect = TimeoutError
        fallback = client.post(url, {'message': 'Clinic working hours', 'use_ai': True}, format='json').data
        self.assertEqual(fallback['source'], 'database')
        self.assertIn('info@onedayhospital.dmu.edu.eg', fallback['reply'])
        self.assertNotIn('Phone:', fallback['reply'])
        for message, lang, label in [
            ('What are the clinic hours?', 'en', '10:00 PM'),
            ('How do I book?', 'en', 'Confirm Booking'),
            ('ايه خطوات حجز كشف من الموقع؟', 'ar', 'تأكيد الحجز'),
        ]:
            result = client.post(url, {'message': message, 'lang': lang, 'use_ai': False}, format='json').data
            self.assertEqual(result['source'], 'database')
            self.assertIn(label, result['reply'])

    @override_settings(ASSISTANT_PROVIDER='cloudflare')
    @patch.dict(
        'os.environ', {'ASSISTANT_TOKEN': 'test-token', 'ASSISTANT_WORKER_URL': 'https://example.org/chat'}
    )
    @patch('core.assistant.urllib.request.urlopen')
    def test_cloud_model_only_receives_opted_in_public_questions(self, request):
        request.return_value.__enter__.return_value.read.return_value = json.dumps(
            {
                'reply': 'Dr. Ahmed Hassan is available.',
            }
        ).encode()
        client = self.as_user(self.patient_user)
        chat = '/api/assistant/chat/'
        sid = client.post(chat, {'message': 'Earlier question'}, format='json').data['session_id']
        for message in ['My appointments', 'My email is foo@example.org', 'Call 01200000000']:
            client.post(chat, {'message': message, 'session_id': sid, 'use_ai': True}, format='json')
        request.assert_not_called()
        result = client.post(
            chat,
            {'message': 'Which doctors are available?', 'session_id': sid, 'use_ai': True},
            format='json',
        ).data
        self.assertEqual(result['source'], 'cloudflare')
        payload = json.loads(request.call_args.args[0].data)
        self.assertTrue(request.call_args.args[0].get_header('User-agent').startswith('OneDayHospital/'))
        self.assertEqual(set(payload), {'question', 'context'})
        self.assertEqual(payload['question'], 'Which doctors are available?')
        self.assertNotIn('Earlier question', str(payload))
        self.assertNotIn(self.patient_user.email, str(payload))

    @override_settings(
        ASSISTANT_PROVIDER='ollama', OLLAMA_MODEL='test-model', OLLAMA_BASE_URL='http://127.0.0.1:11434'
    )
    @patch('core.assistant.urllib.request.urlopen')
    def test_local_model_gets_public_catalog_and_conversation(self, request):
        request.return_value.__enter__.return_value.read.return_value = json.dumps(
            {
                'message': {'content': 'د. أحمد حسن متاح في العظام.'},
            }
        ).encode()
        client = self.as_user(self.patient_user)
        self.book(self.patient_user, self.slot())
        chat = '/api/assistant/chat/'
        first = client.post(chat, {'message': 'مواعيدي القادمة'}, format='json').data
        request.assert_not_called()
        self.assertEqual(first['source'], 'appointments')
        sid = first['session_id']
        for msg in ['مين دكتور العظام؟', 'وكشفه بكام؟']:
            result = client.post(chat, {'session_id': sid, 'message': msg}, format='json').data
            self.assertEqual(result['source'], 'ollama')
            self.assertEqual(result['reply'], 'د. أحمد حسن متاح في العظام.')
            self.assertIn('أحمد حسن', result['actions'][0]['label'])
        req = request.call_args.args[0]
        self.assertEqual(req.full_url, 'http://127.0.0.1:11434/api/chat')
        payload = json.loads(req.data)
        self.assertEqual(payload['model'], 'test-model')
        self.assertFalse(payload['stream'])
        self.assertIn('info@onedayhospital.dmu.edu.eg', payload['messages'][0]['content'])
        self.assertNotIn('Support phone:', payload['messages'][0]['content'])
        self.assertIn('أحمد حسن', payload['messages'][0]['content'])
        self.assertEqual(payload['messages'][-3]['content'], 'مين دكتور العظام؟')
        self.assertNotIn('APT-', str(payload))
        self.assertNotIn(self.patient_user.email, str(payload))

    @override_settings(ASSISTANT_PROVIDER='ollama')
    @patch('core.assistant.urllib.request.urlopen', side_effect=TimeoutError)
    def test_unavailable_model_uses_current_support_phone(self, request):
        from core.models import SystemSetting

        SystemSetting.objects.update_or_create(key='support_phone', defaults={'value': '01200000001'})
        data = APIClient().post('/api/assistant/chat/', {'message': 'ممكن رقم المستشفى؟'}, format='json').data
        self.assertEqual(data['source'], 'database')
        self.assertIn('01200000001', data['reply'])
        self.assertNotIn('01212100574', data['reply'])

    def test_asking_for_two_slots_is_not_a_private_booking_request(self):
        c = APIClient()
        for msg in ['ممكن أول معادين فاضيين يوم السبت؟', 'ممكن أول موعدين لدكتور أحمد؟']:
            data = c.post('/api/assistant/chat/', {'message': msg}, format='json').data
            self.assertEqual(data['source'], 'database')
        for msg in ['معادي امتى؟', 'وريني مواعيدي']:
            data = c.post('/api/assistant/chat/', {'message': msg}, format='json').data
            self.assertEqual(data['source'], 'appointments')

    def test_shared_session_cannot_expose_or_clear_another_users_chat(self):
        endpoint = '/api/assistant/chat/'
        owner = self.as_user(self.patient_user)
        entry = owner.post(endpoint, {'message': 'Hello'}, format='json')
        url = endpoint + '?session_id=' + entry.data['session_id']
        for other in [self.as_user(self.patient2_user), APIClient()]:
            self.assertEqual(other.get(url).data['messages'], [])
            other.delete(url)
        self.assertEqual(len(owner.get(url).data['messages']), 2)

    def test_chat_queries_live_db_and_persists_history(self):
        c = APIClient()
        r = c.post(
            '/api/assistant/chat/',
            {
                'message': 'What specialties and doctors do you have?',
                'lang': 'en',
            },
            format='json',
        )
        self.assertEqual(r.status_code, 201, r.data)
        sid = r.data['session_id']
        self.assertIn('Orthopedics', r.data['reply'])

        # Arabic query for doctor / fees
        r2 = c.post(
            '/api/assistant/chat/',
            {
                'session_id': sid,
                'message': 'سعر كشف دكتور أحمد كام؟',
                'lang': 'ar',
            },
            format='json',
        )
        self.assertEqual(r2.status_code, 201, r2.data)
        self.assertIn('أحمد حسن', r2.data['reply'])
        self.assertNotIn('Ahmed', r2.data['reply'])
        self.assertTrue(len(r2.data['actions']) >= 1)

        # History endpoint returns persisted messages from PostgreSQL
        hist = c.get(f'/api/assistant/chat/?session_id={sid}')
        self.assertEqual(hist.status_code, 200)
        self.assertEqual(len(hist.data['messages']), 4)

        # Authenticated patient sees their booked appointments
        self.book(self.patient_user, self.slot())
        p = self.as_user(self.patient_user)
        r3 = p.post(
            '/api/assistant/chat/',
            {
                'session_id': sid,
                'message': 'مواعيدي القادمة',
                'lang': 'ar',
            },
            format='json',
        )
        self.assertEqual(r3.status_code, 201, r3.data)
        self.assertIn('APT-', r3.data['reply'])

        # Arabic booking instructions suggestion matches booking intent
        r_book = c.post(
            '/api/assistant/chat/',
            {
                'session_id': sid,
                'message': 'إزاي أحجز موعد؟',
                'lang': 'ar',
            },
            format='json',
        )
        self.assertEqual(r_book.status_code, 201, r_book.data)
        self.assertIn('قيد الانتظار', r_book.data['reply'])

        # Hospital working hours & contact query
        r_loc = c.post(
            '/api/assistant/chat/',
            {
                'session_id': sid,
                'message': 'Where is the hospital and what are your working hours?',
                'lang': 'en',
            },
            format='json',
        )
        self.assertEqual(r_loc.status_code, 201, r_loc.data)
        self.assertIn('Damanhour', r_loc.data['reply'])

        # Clear history
        self.assertEqual(c.delete(f'/api/assistant/chat/?session_id={sid}').status_code, 204)
        self.assertEqual(len(c.get(f'/api/assistant/chat/?session_id={sid}').data['messages']), 0)

    def test_chat_mirrors_message_language_and_uses_context(self):
        Specialty.objects.get_or_create(name='Internal Medicine')
        Specialty.objects.get_or_create(name='Dentistry')
        c = APIClient()
        # Arabic message while UI is English -> Arabic reply
        r_ar = c.post(
            '/api/assistant/chat/',
            {
                'message': 'عندي وجع في ركبتي',
                'lang': 'en',
            },
            format='json',
        )
        self.assertEqual(r_ar.status_code, 201)
        sid = r_ar.data['session_id']
        self.assertRegex(r_ar.data['reply'], r'[\u0600-\u06FF]')
        self.assertIn('العظام', r_ar.data['reply'])
        self.assertNotIn('Orthopedics', r_ar.data['reply'])

        # Follow-up without repeating specialty/doctor uses history
        r_follow = c.post(
            '/api/assistant/chat/',
            {
                'session_id': sid,
                'message': 'المواعيد المتاحة بكرة إيه؟',
                'lang': 'en',
            },
            format='json',
        )
        self.assertEqual(r_follow.status_code, 201)
        self.assertRegex(r_follow.data['reply'], r'[\u0600-\u06FF]')

        # English message while UI is Arabic -> English reply
        r_en = c.post(
            '/api/assistant/chat/',
            {
                'session_id': sid,
                'message': 'I have a toothache, what should I do?',
                'lang': 'ar',
            },
            format='json',
        )
        self.assertEqual(r_en.status_code, 201)
        self.assertIn('Dentistry', r_en.data['reply'])
        self.assertNotRegex(r_en.data['reply'], r'[\u0600-\u06FF]')


class ContactSupportTests(BaseAPITestCase):
    inquiry: ClassVar[dict[str, str]] = {
        'name': 'Ali Hassan',
        'email': 'ali@example.org',
        'subject': 'Clinic hours',
        'message': 'When does the clinic open?',
    }

    @override_settings(SUPPORT_EMAIL='old-inbox@example.org')
    def test_contact_us_uses_the_hospital_address_and_replies_to_the_visitor(self):
        result = APIClient().post(
            '/api/contact/',
            {
                **self.inquiry,
                'source': 'contact',
                'to': 'other@example.org',
            },
            format='json',
        )
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].recipients(), ['info@onedayhospital.dmu.edu.eg'])
        self.assertEqual(mail.outbox[0].reply_to, ['ali@example.org'])
        self.assertEqual(ContactMessage.objects.get(pk=result.data['id']).emailed_to, mail.outbox[0].to[0])

    @override_settings(SUPPORT_EMAIL='old-inbox@example.org')
    def test_contact_us_follows_admin_changes_without_falling_back_to_the_old_inbox(self):
        admin = self.as_user(self.admin)
        for address in ('hospital@example.org', ''):
            updated = admin.patch('/api/settings/', {'support_email': address}, format='json')
            self.assertEqual(updated.status_code, 200, updated.data)
            result = APIClient().post('/api/contact/', self.inquiry, format='json')
            self.assertEqual(result.status_code, 201, result.data)
            self.assertEqual(ContactMessage.objects.get(pk=result.data['id']).emailed_to, address)
        self.assertEqual([m.recipients() for m in mail.outbox], [['hospital@example.org']])

    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.dummy.EmailBackend',
        CONTACT_US_SMTP_ENABLED=True,
        SUPPORT_EMAIL='it@example.org',
    )
    def test_contact_smtp_works_when_general_email_is_disabled(self):
        client = APIClient()
        with patch('core.views.get_connection', return_value=EmailBackend()) as smtp:
            result = client.post('/api/contact/', self.inquiry, format='json')
            self.assertEqual(result.status_code, 201, result.data)
            client.post('/api/contact/', {**self.inquiry, 'source': 'it_support'}, format='json')
        smtp.assert_called_once_with(backend='django.core.mail.backends.smtp.EmailBackend')
        self.assertEqual([m.recipients() for m in mail.outbox], [['info@onedayhospital.dmu.edu.eg']])

    @override_settings(CONTACT_US_SMTP_ENABLED=True)
    def test_failed_delivery_keeps_inquiry_without_marking_it_sent_or_retrying_elsewhere(self):
        with patch('core.views.get_connection') as smtp, self.assertLogs('core.views', level='ERROR'):
            smtp.return_value.send_messages.return_value = 0
            result = APIClient().post('/api/contact/', self.inquiry, format='json')
        self.assertEqual(result.status_code, 400)
        self.assertEqual(ContactMessage.objects.get().emailed_to, '')
        smtp.return_value.send_messages.assert_called_once()

    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.dummy.EmailBackend', SUPPORT_EMAIL='inbox@example.org'
    )
    def test_disabled_mail_does_not_publish_or_store_a_private_inbox(self):
        self.assertEqual(
            APIClient().get('/api/settings/public/').data['support_email'], 'info@onedayhospital.dmu.edu.eg'
        )
        result = APIClient().post('/api/contact/', self.inquiry, format='json')
        self.assertEqual(result.status_code, 201)
        self.assertNotIn('emailed_to', result.data)
        self.assertNotIn('demo', result.data['detail'].lower())
        self.assertEqual(ContactMessage.objects.get(pk=result.data['id']).emailed_to, '')

    @override_settings(SUPPORT_EMAIL='inbox@example.org')
    def test_it_support_sends_email_to_support(self):
        c = APIClient()
        with override_settings(STRICT_AUTH_CONSTRAINTS=True):
            # Invalid addresses are rejected.
            bad = c.post(
                '/api/contact/',
                {
                    'name': 'Ali Hassan',
                    'email': 'ali..hassan@example.org',
                    'subject': 'Need help',
                    'message': 'Cannot see my appointment.',
                    'source': 'it_support',
                },
                format='json',
            )
            self.assertEqual(bad.status_code, 400)

            mail.outbox.clear()
            ok = c.post(
                '/api/contact/',
                {
                    'name': 'Ali Hassan',
                    'email': 'ali.hassan@example.org',
                    'subject': 'IT Support / Help Request',
                    'message': 'Please help me update my schedule.',
                    'source': 'it_support',
                },
                format='json',
            )
            self.assertEqual(ok.status_code, 201, ok.data)
            self.assertNotIn('emailed_to', ok.data)
            self.assertEqual(len(mail.outbox), 1)
            self.assertEqual(mail.outbox[0].to, ['inbox@example.org'])
            self.assertEqual(mail.outbox[0].reply_to, ['ali.hassan@example.org'])
            self.assertIn('IT Support / Help', mail.outbox[0].subject)
            self.assertIn('Please help me update my schedule.', mail.outbox[0].body)
