import datetime as dt
from typing import ClassVar

from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from appointments.models import Appointment
from core.testing import PASSWORD, BaseAPITestCase


class AuthTests(BaseAPITestCase):
    def test_hosted_register_and_sign_in_only_store_a_hash(self):
        from accounts.models import User

        credentials = {'email': 'demo@example.org', 'password': 'Clinic123!'}
        client = APIClient()
        with self.settings(LOCAL_DEMO_PASSWORDS=False):
            response = client.post('/api/accounts/register/', credentials, format='json')
            self.assertEqual(response.status_code, 201, response.data)
            response = client.post('/api/accounts/login/', credentials, format='json')
            self.assertEqual(response.status_code, 200, response.data)
            account = User.objects.get(email=credentials['email'])
            self.assertTrue(account.check_password(credentials['password']))
            self.assertEqual(account.plain_password, '')
            account.set_password('Different123!')
            self.assertEqual(account.plain_password, '')

    def test_register_then_login_with_email(self):
        c = APIClient()
        r = c.post(
            '/api/accounts/register/',
            {
                'email': 'New.Patient@Example.test',
                'password': 'Strong1pass',
                'full_name': 'New Patient',
                'phone_number': '010 5555 5555',
            },
            format='json',
        )
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['role'], 'patient')
        self.assertNotIn('password', r.data)
        login = c.post(
            '/api/accounts/login/',
            {'email': 'new.patient@example.test', 'password': 'Strong1pass'},
            format='json',
        )
        self.assertEqual(login.status_code, 200, login.data)
        self.assertIn('access', login.data)
        self.assertEqual(login.data['user']['full_name'], 'New Patient')
        self.assertIsNotNone(login.data['user']['patient_profile'])
        # the original endpoint keeps working
        old = c.post(
            '/api/token/', {'email': 'new.patient@example.test', 'password': 'Strong1pass'}, format='json'
        )
        self.assertEqual(old.status_code, 200)

    def test_register_rejects_weak_password_and_duplicate_email(self):
        c = APIClient()
        weak = c.post('/api/accounts/register/', {'email': 'a@b.test', 'password': 'short'}, format='json')
        self.assertEqual(weak.status_code, 400)
        dup = c.post(
            '/api/accounts/register/',
            {'email': 'SAMA@example.test', 'password': 'Strong1pass'},
            format='json',
        )
        self.assertEqual(dup.status_code, 400)

    def test_wrong_password_inactive_and_wrong_portal_are_refused(self):
        c = APIClient()
        bad = c.post(
            '/api/accounts/login/', {'email': 'sama@example.test', 'password': 'nope'}, format='json'
        )
        self.assertEqual(bad.status_code, 401)
        wrong_portal = c.post(
            '/api/accounts/login/',
            {'email': 'sama@example.test', 'password': PASSWORD, 'portal': 'admin'},
            format='json',
        )
        self.assertEqual(wrong_portal.status_code, 401)
        right_portal = c.post(
            '/api/accounts/login/',
            {'email': 'sama@example.test', 'password': PASSWORD, 'portal': 'patient'},
            format='json',
        )
        self.assertEqual(right_portal.status_code, 200)
        self.patient2_user.status = 'suspended'
        self.patient2_user.save()
        susp = c.post(
            '/api/accounts/login/', {'email': 'mahmoud@example.test', 'password': PASSWORD}, format='json'
        )
        self.assertEqual(susp.status_code, 401)

    def test_protected_endpoints_need_a_token(self):
        self.assertEqual(APIClient().get('/api/accounts/me/').status_code, 401)
        self.assertEqual(APIClient().get('/api/appointments/').status_code, 401)

    def test_me_update_profile_and_email_change_needs_password(self):
        c = self.as_user(self.patient_user)
        r = c.patch(
            '/api/accounts/me/',
            {
                'phone_number': '012 0000 0000',
                'patient_profile': {'blood_type': 'A+', 'gender': 'female', 'date_of_birth': '1999-01-01'},
            },
            format='json',
        )
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['patient_profile']['blood_type'], 'A+')
        self.assertIsNotNone(r.data['patient_profile']['age'])
        no_pw = c.patch('/api/accounts/me/', {'email': 'changed@example.test'}, format='json')
        self.assertEqual(no_pw.status_code, 400)
        ok = c.patch(
            '/api/accounts/me/',
            {'email': 'changed@example.test', 'current_password': PASSWORD},
            format='json',
        )
        self.assertEqual(ok.status_code, 200)
        future = c.patch(
            '/api/accounts/me/', {'patient_profile': {'date_of_birth': '2999-01-01'}}, format='json'
        )
        self.assertEqual(future.status_code, 400)

    def test_change_password(self):
        c = self.as_user(self.patient_user)
        bad = c.post(
            '/api/accounts/change-password/',
            {'current_password': 'wrong', 'new_password': 'Another1pass'},
            format='json',
        )
        self.assertEqual(bad.status_code, 400)
        same = c.post(
            '/api/accounts/change-password/',
            {'current_password': PASSWORD, 'new_password': PASSWORD},
            format='json',
        )
        self.assertEqual(same.status_code, 400)
        ok = c.post(
            '/api/accounts/change-password/',
            {'current_password': PASSWORD, 'new_password': 'Another1pass'},
            format='json',
        )
        self.assertEqual(ok.status_code, 200)
        self.patient_user.refresh_from_db()
        self.assertTrue(self.patient_user.check_password('Another1pass'))
        self.assertEqual(self.patient_user.plain_password, 'Another1pass')
        self.assertNotEqual(self.patient_user.password, 'Another1pass')

    def test_forgot_password_flow(self):
        c = APIClient()
        mail.outbox.clear()
        unknown = c.post('/api/accounts/password-reset/request/', {'email': 'nobody@x.test'}, format='json')
        self.assertEqual(unknown.status_code, 200)  # no account enumeration
        self.assertEqual(len(mail.outbox), 0)
        c.post('/api/accounts/password-reset/request/', {'email': 'sama@example.test'}, format='json')
        code = self.last_code()
        wrong = '000000' if code != '000000' else '111111'
        self.assertEqual(
            c.post(
                '/api/accounts/password-reset/verify/',
                {'email': 'sama@example.test', 'code': wrong},
                format='json',
            ).status_code,
            400,
        )
        self.assertEqual(
            c.post(
                '/api/accounts/password-reset/verify/',
                {'email': 'sama@example.test', 'code': code},
                format='json',
            ).status_code,
            200,
        )
        weak = c.post(
            '/api/accounts/password-reset/confirm/',
            {'email': 'sama@example.test', 'code': code, 'new_password': 'weak'},
            format='json',
        )
        self.assertEqual(weak.status_code, 400)
        done = c.post(
            '/api/accounts/password-reset/confirm/',
            {'email': 'sama@example.test', 'code': code, 'new_password': 'Brandnew1x'},
            format='json',
        )
        self.assertEqual(done.status_code, 200, done.data)
        self.assertEqual(
            c.post(
                '/api/accounts/login/',
                {'email': 'sama@example.test', 'password': 'Brandnew1x'},
                format='json',
            ).status_code,
            200,
        )
        # a used code cannot be replayed
        again = c.post(
            '/api/accounts/password-reset/confirm/',
            {'email': 'sama@example.test', 'code': code, 'new_password': 'Another1xyz'},
            format='json',
        )
        self.assertEqual(again.status_code, 400)

    def test_code_locks_after_too_many_attempts(self):
        c = APIClient()
        c.post('/api/accounts/password-reset/request/', {'email': 'sama@example.test'}, format='json')
        code = self.last_code()
        wrong = '000000' if code != '000000' else '111111'
        for _ in range(5):
            c.post(
                '/api/accounts/password-reset/verify/',
                {'email': 'sama@example.test', 'code': wrong},
                format='json',
            )
        locked = c.post(
            '/api/accounts/password-reset/verify/',
            {'email': 'sama@example.test', 'code': code},
            format='json',
        )
        self.assertEqual(locked.status_code, 400)

    def test_reset_request_handles_validation_and_delivery_errors(self):
        from unittest.mock import patch

        from rest_framework.exceptions import ValidationError

        client = APIClient()
        for error, message in (
            (ValidationError({'detail': 'Please wait.'}), 'Please wait.'),
            (RuntimeError('SMTP offline'), 'We could not send the verification email'),
        ):
            with (
                self.subTest(error=type(error)),
                patch('accounts.services.send_reset_code', side_effect=error),
            ):
                result = client.post(
                    '/api/accounts/password-reset/request/', {'email': self.patient_user.email}, format='json'
                )
                self.assertEqual(result.status_code, 400)
                self.assertIn(message, result.data['detail'])


class UserAdminTests(BaseAPITestCase):
    def test_only_admin_can_use_user_endpoints(self):
        for user in (self.reception, self.doctor_user, self.patient_user):
            self.assertEqual(self.as_user(user).get('/api/accounts/users/').status_code, 403)

    def test_list_counts_search_and_filters(self):
        c = self.as_user(self.admin)
        r = c.get('/api/accounts/users/')
        self.assertEqual(r.data['counts']['all'], 5)
        self.assertEqual(r.data['counts']['patient'], 2)
        self.assertEqual(c.get('/api/accounts/users/?role=doctor').data['count'], 1)
        self.assertEqual(c.get('/api/accounts/users/?q=Nour Ahmed').data['count'], 1)
        self.assertEqual(c.get(f'/api/accounts/users/?q={self.reception.display_id}').data['count'], 1)
        self.assertEqual(c.get('/api/accounts/users/?q=nour@duh.test').data['count'], 1)
        self.assertEqual(c.get('/api/accounts/users/?status=suspended').data['count'], 0)
        # role tabs keep their numbers while a role filter is active
        self.assertEqual(c.get('/api/accounts/users/?role=doctor').data['counts']['patient'], 2)

    def test_create_receptionist_sends_invitation_and_new_user_can_set_password(self):
        c = self.as_user(self.admin)
        mail.outbox.clear()
        r = c.post(
            '/api/accounts/users/',
            {
                'role': 'receptionist',
                'full_name': 'Hana Mostafa',
                'email': 'hana@duh.test',
                'phone_number': '010 0987 6543',
            },
            format='json',
        )
        self.assertEqual(r.status_code, 201, r.data)
        self.assertTrue(r.data['display_id'].startswith('REC-'))
        self.assertEqual(len(mail.outbox), 1)
        code = self.last_code()
        done = APIClient().post(
            '/api/accounts/password-reset/confirm/',
            {'email': 'hana@duh.test', 'code': code, 'new_password': 'Welcome1abc'},
            format='json',
        )
        self.assertEqual(done.status_code, 200, done.data)
        self.assertEqual(
            APIClient()
            .post(
                '/api/accounts/login/', {'email': 'hana@duh.test', 'password': 'Welcome1abc'}, format='json'
            )
            .status_code,
            200,
        )

    def test_create_user_succeeds_even_if_invitation_smtp_fails(self):
        from unittest.mock import patch

        c = self.as_user(self.admin)
        with patch('accounts.services.send_reset_code', side_effect=OSError('SMTP down')):
            r = c.post(
                '/api/accounts/users/',
                {
                    'role': 'patient',
                    'full_name': 'Salma Adel',
                    'email': 'salma@duh.test',
                    'phone_number': '01012349999',
                    'password': '',
                },
                format='json',
            )
        self.assertEqual(r.status_code, 201, r.data)
        self.assertFalse(r.data['invitation_email_sent'])

    def test_create_doctor_needs_profile_fields(self):
        c = self.as_user(self.admin)
        missing = c.post(
            '/api/accounts/users/',
            {'role': 'doctor', 'full_name': 'Laila Adel', 'email': 'laila@duh.test'},
            format='json',
        )
        self.assertEqual(missing.status_code, 400)
        ok = c.post(
            '/api/accounts/users/',
            {
                'role': 'doctor',
                'full_name': 'Laila Adel',
                'email': 'laila@duh.test',
                'doctor': {'specialty': self.specialty.pk, 'consultation_fee': '180'},
            },
            format='json',
        )
        self.assertEqual(ok.status_code, 201, ok.data)
        self.assertEqual(ok.data['doctor_profile']['approval_status'], 'approved')
        self.assertEqual(ok.data['doctor_profile']['slot_duration_minutes'], 30)

    def test_invalid_input(self):
        c = self.as_user(self.admin)
        r = c.post(
            '/api/accounts/users/',
            {'role': 'receptionist', 'full_name': 'X Y', 'email': 'nour@duh.test'},
            format='json',
        )
        self.assertEqual(r.status_code, 400)  # duplicate email
        r = c.post(
            '/api/accounts/users/',
            {'role': 'receptionist', 'full_name': 'X Y', 'email': 'xy@duh.test', 'national_id': '123'},
            format='json',
        )
        self.assertEqual(r.status_code, 400)

    def test_edit_status_and_role_rules(self):
        c = self.as_user(self.admin)
        r = c.patch(f'/api/accounts/users/{self.reception.pk}/', {'status': 'suspended'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['status'], 'suspended')
        self.reception.refresh_from_db()
        self.assertFalse(self.reception.is_active)
        promote = c.patch(f'/api/accounts/users/{self.reception.pk}/', {'role': 'admin'}, format='json')
        self.assertEqual(promote.status_code, 200)
        bad = c.patch(f'/api/accounts/users/{self.patient_user.pk}/', {'role': 'doctor'}, format='json')
        self.assertEqual(bad.status_code, 400)

    def test_last_admin_is_protected(self):
        c = self.as_user(self.admin)
        self.assertEqual(c.delete(f'/api/accounts/users/{self.admin.pk}/').status_code, 409)
        r = c.patch(f'/api/accounts/users/{self.admin.pk}/', {'status': 'inactive'}, format='json')
        self.assertEqual(r.status_code, 409)
        r = c.patch(f'/api/accounts/users/{self.admin.pk}/', {'role': 'receptionist'}, format='json')
        self.assertEqual(r.status_code, 409)

    def test_delete_is_soft_and_blocked_by_upcoming_appointments(self):
        self.book(self.patient_user, self.slot())
        c = self.as_user(self.admin)
        blocked = c.delete(f'/api/accounts/users/{self.patient_user.pk}/')
        self.assertEqual(blocked.status_code, 409)
        self.assertEqual(c.delete(f'/api/accounts/users/{self.patient2_user.pk}/').status_code, 204)
        self.assertEqual(c.get(f'/api/accounts/users/{self.patient2_user.pk}/').status_code, 404)
        self.assertEqual(c.get('/api/accounts/users/?role=patient').data['count'], 1)
        from accounts.models import User

        self.assertTrue(User.objects.filter(pk=self.patient2_user.pk).exists())  # kept for audit
        gone = APIClient().post(
            '/api/accounts/login/', {'email': 'mahmoud@example.test', 'password': PASSWORD}, format='json'
        )
        self.assertEqual(gone.status_code, 401)

    def test_history_survives_deleting_a_patient_with_past_visits(self):
        appt = Appointment.objects.create(
            patient=self.patient2,
            doctor=self.doctor,
            booked_by=self.admin,
            start_at=timezone.now() - dt.timedelta(days=3),
            end_at=timezone.now() - dt.timedelta(days=3) + dt.timedelta(minutes=30),
            status='completed',
            completed_at=timezone.now(),
        )
        self.assertEqual(
            self.as_user(self.admin).delete(f'/api/accounts/users/{self.patient2_user.pk}/').status_code, 204
        )
        self.assertTrue(Appointment.objects.filter(pk=appt.pk).exists())

    def test_bulk_actions_and_export(self):
        c = self.as_user(self.admin)
        r = c.post(
            '/api/accounts/users/bulk/',
            {'ids': [self.patient_user.pk, self.patient2_user.pk, self.admin.pk], 'action': 'deactivate'},
            format='json',
        )
        self.assertEqual(sorted(r.data['done']), sorted([self.patient_user.pk, self.patient2_user.pk]))
        self.assertEqual(r.data['failed'][0]['id'], self.admin.pk)
        csv = c.get('/api/accounts/users/export/')
        self.assertIn('Email', csv.content.decode())

    def test_admin_triggers_password_reset_email(self):
        mail.outbox.clear()
        r = self.as_user(self.admin).post(f'/api/accounts/users/{self.patient_user.pk}/reset-password/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(mail.outbox[0].to, ['sama@example.test'])


class PatientDirectoryTests(BaseAPITestCase):
    def test_reception_registers_walk_in_patient_without_email(self):
        c = self.as_user(self.reception)
        r = c.post(
            '/api/accounts/patients/',
            {
                'full_name': 'Dina Mahmoud',
                'phone_number': '010 8765 4321',
                'national_id': '29801011234567',
                'gender': 'female',
                'date_of_birth': '1998-01-01',
            },
            format='json',
        )
        self.assertEqual(r.status_code, 201, r.data)
        found = c.get('/api/accounts/patients/?q=8765').data
        self.assertEqual(found['count'], 1)
        self.assertEqual(found['results'][0]['full_name'], 'Dina Mahmoud')
        # and can immediately book for her
        from accounts.models import PatientProfile

        profile = PatientProfile.objects.get(pk=r.data['id'])
        self.assertEqual(self.book(self.reception, self.slot(), patient=profile).status_code, 201)

    def test_duplicate_patient_search_by_name_phone_and_id(self):
        c = self.as_user(self.reception)
        self.assertEqual(c.get('/api/accounts/patients/?q=Sama Elsheikh').data['count'], 1)
        self.assertEqual(c.get('/api/accounts/patients/?q=010 1234 5678').data['count'], 1)
        self.assertEqual(c.get(f'/api/accounts/patients/?q={self.patient_user.display_id}').data['count'], 1)
        self.assertEqual(c.get('/api/accounts/patients/?q=ZZZ999').data['count'], 0)

    def test_patient_cannot_use_directory_and_doctor_cannot_write(self):
        self.assertEqual(self.as_user(self.patient_user).get('/api/accounts/patients/').status_code, 403)
        r = self.as_user(self.doctor_user).post(
            '/api/accounts/patients/', {'full_name': 'A B', 'phone_number': '1'}, format='json'
        )
        self.assertEqual(r.status_code, 403)

    def test_doctor_only_sees_patients_they_treat_with_medical_details(self):
        self.book(self.patient_user, self.slot())
        self.patient.allergies = 'Penicillin'
        self.patient.save()
        d = self.as_user(self.doctor_user)
        listing = d.get('/api/accounts/patients/').data
        self.assertEqual([p['id'] for p in listing['results']], [self.patient_user.pk])
        self.assertEqual(d.get(f'/api/accounts/patients/{self.patient2_user.pk}/').status_code, 404)
        detail = d.get(f'/api/accounts/patients/{self.patient_user.pk}/').data
        self.assertEqual(detail['profile']['allergies'], 'Penicillin')
        rec = self.as_user(self.reception).get(f'/api/accounts/patients/{self.patient_user.pk}/').data
        self.assertNotIn('allergies', rec['profile'])
        self.assertEqual(rec['total_visits'], 1)

    def test_receptionist_cannot_edit_medical_fields_via_profile_endpoint(self):
        r = self.as_user(self.reception).patch(
            f'/api/accounts/patients/{self.patient_user.pk}/',
            {'phone_number': '011 1111 1111'},
            format='json',
        )
        self.assertEqual(r.status_code, 200)
        self.patient_user.refresh_from_db()
        self.assertEqual(self.patient_user.phone_number, '01111111111')

    def test_summary(self):
        r = self.as_user(self.reception).get('/api/accounts/patients/summary/')
        self.assertEqual(r.data['registered_patients'], 2)
        self.assertEqual(r.data['new_this_month'] <= 2, True)


class DoctorDirectoryTests(BaseAPITestCase):
    def test_public_directory_hides_private_fields_and_unbookable_doctors(self):
        hidden = self.make_user(
            'doctor',
            'pending@duh.test',
            'Pending Doc',
            profile={'specialty': self.specialty, 'consultation_fee': 100},
        )  # approval defaults to pending
        r = APIClient().get('/api/doctors/')
        self.assertEqual(r.status_code, 200)
        ids = [d['id'] for d in r.data['results']]
        self.assertEqual(ids, [self.doctor.pk])
        row = r.data['results'][0]
        self.assertNotIn('license_number', row)
        self.assertNotIn('email', row)
        self.assertEqual(row['specialty']['name'], 'Orthopedics')
        self.assertEqual(len(row['working_days']), 7)
        self.assertEqual(APIClient().get(f'/api/doctors/{hidden.pk}/').status_code, 404)
        admin = self.as_user(self.admin).get('/api/doctors/').data
        self.assertEqual(admin['count'], 2)
        self.assertIn('email', admin['results'][0])

    def test_filter_by_specialty_and_search(self):
        c = APIClient()
        self.assertEqual(c.get(f'/api/doctors/?specialty={self.specialty.pk}').data['count'], 1)
        self.assertEqual(c.get('/api/doctors/?specialty=9999').data['count'], 0)
        self.assertEqual(c.get('/api/doctors/?q=ahmed').data['count'], 1)
        self.assertEqual(c.get('/api/doctors/?q=zzz').data['count'], 0)

    def test_admin_crud_and_doctor_self_edit_limits(self):
        c = self.as_user(self.admin)
        r = c.post(
            '/api/doctors/',
            {
                'full_name': 'Sara Mahmoud',
                'email': 'sara@duh.test',
                'specialty': self.specialty.pk,
                'consultation_fee': '150',
                'clinic': 'Clinic 105',
            },
            format='json',
        )
        self.assertEqual(r.status_code, 201, r.data)
        pk = r.data['id']
        r = c.patch(f'/api/doctors/{pk}/', {'consultation_fee': '175', 'status': 'suspended'}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['consultation_fee'], '175.00')
        self.assertEqual(r.data['user_status'], 'suspended')
        self.assertEqual(APIClient().get(f'/api/doctors/{pk}/').status_code, 404)  # no longer public

        own = self.as_user(self.doctor_user)
        ok = own.patch(
            f'/api/doctors/{self.doctor.pk}/', {'bio': 'Hello', 'years_of_experience': 14}, format='json'
        )
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.data['bio'], 'Hello')
        # a doctor cannot change approval, specialty or another doctor's profile
        own.patch(f'/api/doctors/{self.doctor.pk}/', {'approval_status': 'rejected'}, format='json')
        self.doctor.refresh_from_db()
        self.assertEqual(self.doctor.approval_status, 'approved')
        self.assertEqual(own.patch(f'/api/doctors/{pk}/', {'bio': 'x'}, format='json').status_code, 404)
        self.assertEqual(
            self.as_user(self.patient_user)
            .patch(f'/api/doctors/{self.doctor.pk}/', {'bio': 'x'}, format='json')
            .status_code,
            403,
        )

    def test_delete_doctor_blocked_by_upcoming_bookings(self):
        self.book(self.patient_user, self.slot())
        c = self.as_user(self.admin)
        self.assertEqual(c.delete(f'/api/doctors/{self.doctor.pk}/').status_code, 409)


class EmailOTPLoginTests(BaseAPITestCase):
    url = '/api/accounts/email-otp/'
    account: ClassVar[dict[str, str]] = {'email': 'sama@example.test', 'portal': 'patient'}

    def test_email_code_is_single_use_and_separate_from_reset_and_staff_portals(self):
        c = APIClient()
        response = c.post(self.url + 'request/', self.account, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        code = self.last_code()
        self.assertNotIn(code, str(response.data))
        payload = {**self.account, 'code': code}
        self.assertEqual(
            c.post('/api/accounts/password-reset/verify/', payload, format='json').status_code, 400
        )
        self.assertEqual(
            c.post(self.url + 'verify/', {**payload, 'portal': 'admin'}, format='json').status_code, 400
        )
        login = c.post(self.url + 'verify/', payload, format='json')
        self.assertEqual(login.status_code, 200, login.data)
        self.assertIn('access', login.data)
        self.assertEqual(c.post(self.url + 'verify/', payload, format='json').status_code, 400)

    def test_unknown_email_and_wrong_portal_do_not_dispatch_mail(self):
        c = APIClient()
        for payload in [{'email': 'missing@example.org'}, {**self.account, 'portal': 'doctor'}]:
            r = c.post(self.url + 'request/', payload, format='json')
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.data['channel'], 'email')
        self.assertEqual(len(mail.outbox), 0)

    def test_email_and_sms_resend_limit(self):
        c = APIClient()
        with self.settings(OTP_RATE_LIMITS=True):
            for path, data in [
                (self.url, self.account),
                ('/api/accounts/login-otp/', {'phone_number': '01012345678'}),
            ]:
                self.assertEqual(c.post(path + 'request/', data, format='json').status_code, 200)
                second = c.post(path + 'request/', data, format='json')
                self.assertEqual(second.status_code, 400)
                self.assertIn('Too many', str(second.data))

    def test_expiry_and_failed_attempts(self):
        from accounts.models import EmailLoginOTP

        c = APIClient()
        c.post(self.url + 'request/', self.account, format='json')
        code = self.last_code()
        bad = '000000' if code != '000000' else '999999'
        with self.settings(PASSWORD_RESET_MAX_ATTEMPTS=1):
            for attempt in [bad, code]:
                res = c.post(self.url + 'verify/', {**self.account, 'code': attempt}, format='json')
                self.assertEqual(res.status_code, 400)
        EmailLoginOTP.objects.update(created_at=timezone.now() - dt.timedelta(minutes=12))
        r = c.post(self.url + 'verify/', {**self.account, 'code': code}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_dedicated_smtp_transport_even_when_other_mail_is_disabled(self):
        from unittest.mock import patch

        from django.core.mail.backends.locmem import EmailBackend

        c = APIClient()
        with (
            self.settings(
                OTP_SMTP_ENABLED=True,
                EMAIL_HOST_USER='sender@example.org',
                EMAIL_HOST_PASSWORD='placeholder',
                EMAIL_BACKEND='django.core.mail.backends.dummy.EmailBackend',
            ),
            patch('accounts.services.get_connection', return_value=EmailBackend()) as smtp,
        ):
            self.assertTrue(c.get('/api/settings/public/').data['email_enabled'])
            for path in [self.url, '/api/accounts/password-reset/']:
                self.assertEqual(c.post(path + 'request/', self.account, format='json').status_code, 200)
            self.assertEqual(len(mail.outbox), 2)
            smtp.assert_called_with(backend='django.core.mail.backends.smtp.EmailBackend')


class PhoneOTPLoginTests(BaseAPITestCase):
    def test_phone_otp_request_and_verify_returns_jwt(self):
        self.patient_user.phone_number = '010 1234 5678'
        self.patient_user.save()
        c = APIClient()

        # Works with normalized +20 / unspaced format
        req = c.post(
            '/api/accounts/login-otp/request/',
            {
                'phone_number': '+201012345678',
                'portal': 'patient',
            },
            format='json',
        )
        self.assertEqual(req.status_code, 200, req.data)
        self.assertIn('masked_phone', req.data)

        # Wrong OTP fails
        bad = c.post(
            '/api/accounts/login-otp/verify/',
            {
                'phone_number': '01012345678',
                'code': '000000',
                'portal': 'patient',
            },
            format='json',
        )
        self.assertEqual(bad.status_code, 400)

        # Retrieve freshly generated OTP (request again to be certain of code in DEBUG or service)
        from accounts.services import send_phone_otp

        _, code = send_phone_otp('01012345678', portal='patient')

        # Portal mismatch fails
        wrong_portal = c.post(
            '/api/accounts/login-otp/verify/',
            {
                'phone_number': '01012345678',
                'code': code,
                'portal': 'doctor',
            },
            format='json',
        )
        self.assertEqual(wrong_portal.status_code, 400)

        # Correct OTP logs in and returns JWT tokens + user
        ok = c.post(
            '/api/accounts/login-otp/verify/',
            {
                'phone_number': '010 1234 5678',
                'code': code,
                'portal': 'patient',
            },
            format='json',
        )
        self.assertEqual(ok.status_code, 200, ok.data)
        self.assertIn('access', ok.data)
        self.assertIn('refresh', ok.data)
        self.assertEqual(ok.data['user']['email'], self.patient_user.email)

        # OTP is single-use
        reused = c.post(
            '/api/accounts/login-otp/verify/',
            {
                'phone_number': '01012345678',
                'code': code,
                'portal': 'patient',
            },
            format='json',
        )
        self.assertEqual(reused.status_code, 400)

    def test_unknown_phone_is_rejected(self):
        r = APIClient().post(
            '/api/accounts/login-otp/request/',
            {
                'phone_number': '01599999999',
            },
            format='json',
        )
        self.assertEqual(r.status_code, 400)

    def test_arabic_digits_and_duplicate_phone_validation(self):
        # Duplicate phone number is rejected on registration
        dup = APIClient().post(
            '/api/accounts/register/',
            {
                'email': 'dup.phone@example.test',
                'password': 'Strong1pass',
                'full_name': 'Dup Phone',
                'phone_number': '+20 10 1234 5678',
            },
            format='json',
        )
        self.assertEqual(dup.status_code, 400)
        self.assertIn('phone_number', dup.data)

        # National ID in complete-profile / me update accepts Arabic digits and rejects invalid length
        c = self.as_user(self.patient_user)
        bad_nid = c.patch('/api/accounts/me/', {'national_id': '12345'}, format='json')
        self.assertEqual(bad_nid.status_code, 400)
        ok_nid = c.patch('/api/accounts/me/', {'national_id': '٣٠٦٠١٠١١٨٠١٢٣٤'}, format='json')
        self.assertEqual(ok_nid.status_code, 200, ok_nid.data)
        self.assertEqual(ok_nid.data['national_id'], '30601011801234')

        # Phone OTP verify works with Arabic-Indic digits too
        from accounts.services import send_phone_otp

        _, code = send_phone_otp('٠١٠ ١٢٣٤ ٥٦٧٨', portal='patient')
        ar_code = code.translate(str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩'))
        res = APIClient().post(
            '/api/accounts/login-otp/verify/',
            {
                'phone_number': '٠١٠١٢٣٤٥٦٧٨',
                'code': ar_code,
                'portal': 'patient',
            },
            format='json',
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertIn('access', res.data)

    def test_phone_otp_sends_real_sms_without_exposing_dev_otp(self):
        import json
        from unittest.mock import MagicMock, patch

        from django.test import override_settings

        fake_resp = MagicMock()
        fake_resp.read.return_value = json.dumps({'sid': 'SM123'}).encode('utf-8')
        fake_resp.__enter__.return_value = fake_resp
        fake_resp.__exit__.return_value = False

        with (
            override_settings(
                TESTING=False,
                GREENAPI_ID_INSTANCE='',
                GREENAPI_API_TOKEN='',
                TWILIO_ACCOUNT_SID='ACtest',
                TWILIO_AUTH_TOKEN='tokentest',
                TWILIO_FROM_NUMBER='+15005550006',
                HTTPSMS_API_KEY='',
                HTTPSMS_FROM_NUMBER='',
                SMSGATE_USERNAME='',
                SMSGATE_PASSWORD='',
                SMSMISR_USERNAME='',
                SMSMISR_PASSWORD='',
                SMSMISR_SENDER='',
                SMS_WEBHOOK_URL='',
            ),
            patch('urllib.request.urlopen', return_value=fake_resp) as mock_open,
        ):
            r = APIClient().post(
                '/api/accounts/login-otp/request/',
                {
                    'phone_number': '01012345678',
                    'portal': 'patient',
                },
                format='json',
            )

        self.assertEqual(r.status_code, 200, r.data)
        self.assertNotIn('dev_otp', r.data)
        self.assertEqual(mock_open.call_count, 1)
        sent_req = mock_open.call_args[0][0]
        body_str = sent_req.data.decode('utf-8')
        self.assertIn('To=%2B201012345678', body_str)
        self.assertIn('login+OTP+is+', body_str)

    def test_missing_sms_or_smtp_config_is_rejected_outside_testing(self):
        from django.test import override_settings

        with override_settings(
            TESTING=False,
            GREENAPI_ID_INSTANCE='',
            GREENAPI_API_TOKEN='',
            TWILIO_ACCOUNT_SID='',
            TWILIO_AUTH_TOKEN='',
            TWILIO_FROM_NUMBER='',
            HTTPSMS_API_KEY='',
            HTTPSMS_FROM_NUMBER='',
            SMSGATE_USERNAME='',
            SMSGATE_PASSWORD='',
            SMSMISR_USERNAME='',
            SMSMISR_PASSWORD='',
            SMSMISR_SENDER='',
            SMS_WEBHOOK_URL='',
        ):
            sms_err = APIClient().post(
                '/api/accounts/login-otp/request/',
                {
                    'phone_number': '01012345678',
                    'portal': 'patient',
                },
                format='json',
            )
            self.assertEqual(sms_err.status_code, 400)
            self.assertNotIn('.env', sms_err.data['detail'])
            self.assertNotIn('TWILIO', sms_err.data['detail'])

        with override_settings(
            TESTING=False,
            EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend',
        ):
            mail_err = APIClient().post(
                '/api/accounts/password-reset/request/',
                {
                    'email': 'sama@example.test',
                },
                format='json',
            )
            self.assertEqual(mail_err.status_code, 400)
            self.assertNotIn('.env', mail_err.data['detail'])
            self.assertNotIn('EMAIL_HOST', mail_err.data['detail'])

    def test_phone_otp_sends_via_httpsms_and_smsgate(self):
        import json
        from unittest.mock import MagicMock, patch

        from django.test import override_settings

        fake_resp = MagicMock()
        fake_resp.read.return_value = json.dumps({'data': {'id': 'msg-1'}}).encode('utf-8')
        fake_resp.__enter__.return_value = fake_resp
        fake_resp.__exit__.return_value = False

        base_clear = {
            'TESTING': False,
            'GREENAPI_ID_INSTANCE': '',
            'GREENAPI_API_TOKEN': '',
            'TWILIO_ACCOUNT_SID': '',
            'TWILIO_AUTH_TOKEN': '',
            'TWILIO_FROM_NUMBER': '',
            'HTTPSMS_API_KEY': '',
            'HTTPSMS_FROM_NUMBER': '',
            'HTTPSMS_FALLBACK_FROM_NUMBER': '',
            'SMSGATE_USERNAME': '',
            'SMSGATE_PASSWORD': '',
            'SMSMISR_USERNAME': '',
            'SMSMISR_PASSWORD': '',
            'SMSMISR_SENDER': '',
            'SMS_WEBHOOK_URL': '',
        }

        with (
            override_settings(
                **{
                    **base_clear,
                    'HTTPSMS_API_KEY': 'hs_test_key',
                    'HTTPSMS_FROM_NUMBER': '01099998888',
                    'HTTPSMS_FALLBACK_FROM_NUMBER': '01299998888',
                }
            ),
            patch('urllib.request.urlopen', return_value=fake_resp) as mock_open,
        ):
            r = APIClient().post(
                '/api/accounts/login-otp/request/',
                {
                    'phone_number': '01012345678',
                    'portal': 'patient',
                },
                format='json',
            )
        self.assertEqual(r.status_code, 200, r.data)
        sent_req = mock_open.call_args[0][0]
        self.assertEqual(sent_req.full_url, 'https://api.httpsms.com/v1/messages/send')
        payload = json.loads(sent_req.data.decode('utf-8'))
        self.assertEqual(payload['from'], '+201099998888')
        self.assertEqual(payload['to'], '+201012345678')

        # Self-SMS avoids sending from a SIM to itself by picking the fallback SIM
        with (
            override_settings(
                **{
                    **base_clear,
                    'HTTPSMS_API_KEY': 'hs_test_key',
                    'HTTPSMS_FROM_NUMBER': '01012345678',
                    'HTTPSMS_FALLBACK_FROM_NUMBER': '01299998888',
                }
            ),
            patch('urllib.request.urlopen', return_value=fake_resp) as mock_open_fb,
        ):
            r_fb = APIClient().post(
                '/api/accounts/login-otp/request/',
                {
                    'phone_number': '01012345678',
                    'portal': 'patient',
                },
                format='json',
            )
        self.assertEqual(r_fb.status_code, 200, r_fb.data)
        payload_fb = json.loads(mock_open_fb.call_args[0][0].data.decode('utf-8'))
        self.assertEqual(payload_fb['from'], '+201299998888')
        self.assertEqual(payload_fb['to'], '+201012345678')

        with (
            override_settings(
                **{
                    **base_clear,
                    'SMSGATE_USERNAME': 'u1',
                    'SMSGATE_PASSWORD': 'p1',
                }
            ),
            patch('urllib.request.urlopen', return_value=fake_resp) as mock_open2,
        ):
            r2 = APIClient().post(
                '/api/accounts/login-otp/request/',
                {
                    'phone_number': '01012345678',
                    'portal': 'patient',
                },
                format='json',
            )
        self.assertEqual(r2.status_code, 200, r2.data)
        sent_req2 = mock_open2.call_args[0][0]
        self.assertEqual(sent_req2.full_url, 'https://api.sms-gate.app/3rdparty/v1/message')
        payload2 = json.loads(sent_req2.data.decode('utf-8'))
        self.assertEqual(payload2['phoneNumbers'], ['+201012345678'])

        with (
            override_settings(
                **{
                    **base_clear,
                    'GREENAPI_URL': 'https://7103.api.green-api.com',
                    'GREENAPI_ID_INSTANCE': '7103123456',
                    'GREENAPI_API_TOKEN': 'tok_green_123',
                }
            ),
            patch('urllib.request.urlopen', return_value=fake_resp) as mock_open3,
        ):
            r3 = APIClient().post(
                '/api/accounts/login-otp/request/',
                {
                    'phone_number': '01012345678',
                    'portal': 'patient',
                },
                format='json',
            )
        self.assertEqual(r3.status_code, 200, r3.data)
        self.assertEqual(r3.data['channel'], 'whatsapp')
        sent_req3 = mock_open3.call_args[0][0]
        self.assertEqual(
            sent_req3.full_url,
            'https://7103.api.green-api.com/waInstance7103123456/sendMessage/tok_green_123',
        )
        payload3 = json.loads(sent_req3.data.decode('utf-8'))
        self.assertEqual(payload3['chatId'], '201012345678@c.us')
        self.assertIn('verification code (OTP)', payload3['message'])

    def test_verify_on_fifth_attempt_still_allows_confirm(self):
        c = APIClient()
        c.post('/api/accounts/password-reset/request/', {'email': 'sama@example.test'}, format='json')
        code = self.last_code()
        wrong = '000000' if code != '000000' else '111111'
        for _ in range(4):
            c.post(
                '/api/accounts/password-reset/verify/',
                {'email': 'sama@example.test', 'code': wrong},
                format='json',
            )
        ok_verify = c.post(
            '/api/accounts/password-reset/verify/',
            {'email': 'sama@example.test', 'code': code},
            format='json',
        )
        self.assertEqual(ok_verify.status_code, 200)
        ok_confirm = c.post(
            '/api/accounts/password-reset/confirm/',
            {'email': 'sama@example.test', 'code': code, 'new_password': 'FifthAttempt1x'},
            format='json',
        )
        self.assertEqual(ok_confirm.status_code, 200, ok_confirm.data)


class PatientIdentifiersTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.client = APIClient()
        self.fields = {'full_name': 'Mariam Amin', 'password': 'SecurePass1!'}
        self.enterContext(self.settings(STRICT_AUTH_CONSTRAINTS=True, LOCAL_DEMO_PASSWORDS=False))

    def register(self, **identifier):
        return self.client.post('/api/accounts/register/', {**self.fields, **identifier}, format='json')

    def login(self, **identifier):
        return self.client.post(
            '/api/accounts/login/',
            {
                'password': self.fields['password'],
                'portal': 'patient',
                **identifier,
            },
            format='json',
        )

    def test_independent_registration_and_password_login(self):
        from accounts.models import User

        for field, raw, value in [
            ('email', 'Patient@Example.org', 'patient@example.org'),
            ('national_id', '٢٩٨٠١٠١١٢٣٤٥٦٧', '29801011234567'),
            ('phone_number', '٠١١٩٨٧٦٥٤٣٢', '01198765432'),
        ]:
            with self.subTest(field=field):
                response = self.register(**{field: raw})
                self.assertEqual(response.status_code, 201, response.data)
                user = User.objects.get(pk=response.data['id'])
                self.assertEqual(getattr(user, field), value)
                self.assertEqual(user.role, 'patient')
                self.assertTrue(user.check_password(self.fields['password']))
                self.assertFalse(user.plain_password)
                if field != 'email':
                    self.assertIsNone(user.email)
                    self.assertNotIn(value, user.username)
                self.assertEqual(self.register(**{field: value}).status_code, 400)
                logged_in = self.login(**{field: raw})
                self.assertEqual(logged_in.status_code, 200, logged_in.data)
                self.assertEqual(logged_in.data['user']['id'], user.pk)
                self.assertEqual(self.login(**{field: value}, portal='admin').status_code, 401)
                self.assertEqual(self.login(**{field: value}, password='wrong').status_code, 401)
        self.assertEqual(len(mail.outbox), 0)

    def test_missing_invalid_and_ambiguous_identifiers(self):
        for payload in (
            {},
            {'email': '', 'phone_number': ''},
            {'national_id': '123'},
            {'phone_number': '01312345678'},
            {'national_id': '0000000000000a'},
        ):
            self.assertEqual(self.register(**payload).status_code, 400)
        self.assertEqual(self.login(national_id='123').status_code, 400)
        self.assertEqual(self.login(email='a@example.org', phone_number='01090807060').status_code, 400)

    def test_no_last_identifier_removal_and_later_email_link(self):
        from accounts.models import User

        phone = '01212345677'
        account = self.register(phone_number=phone, email='')
        self.assertEqual(account.status_code, 201, account.data)
        patient = User.objects.get(pk=account.data['id'])
        client = self.as_user(patient)
        self.assertEqual(
            client.patch('/api/accounts/me/', {'phone_number': ''}, format='json').status_code, 400
        )
        data = {'email': 'new@example.org'}
        self.assertEqual(client.patch('/api/accounts/me/', data, format='json').status_code, 400)
        data['current_password'] = self.fields['password']
        self.assertEqual(client.patch('/api/accounts/me/', data, format='json').status_code, 200)
        self.assertEqual(self.login(email=data['email']).data['user']['id'], patient.pk)
        self.assertEqual(self.login(phone_number=phone).data['user']['id'], patient.pk)


class StrictConstraintsTests(BaseAPITestCase):
    def test_strict_email_phone_password_and_national_id_constraints(self):
        from django.test import override_settings

        c = APIClient()
        with override_settings(STRICT_AUTH_CONSTRAINTS=True):
            # Reject malformed addresses, invalid phone numbers, and weak passwords.
            for bad_email in ('no-domain', 'user@@example.com', 'a..b@example.org'):
                r = c.post(
                    '/api/accounts/register/',
                    {
                        'email': bad_email,
                        'password': 'Strong1pass\\',
                        'full_name': 'Valid Name',
                        'phone_number': '01099887766',
                    },
                    format='json',
                )
                self.assertEqual(r.status_code, 400, f'Expected 400 for {bad_email}')

            for bad_phone in ('01312345678', '0101234567', '010123456789', '+201099887766', 'Ahmed2006'):
                r = c.post(
                    '/api/accounts/register/',
                    {
                        'email': 'validuser@gmail.com',
                        'password': 'Strong1pass\\',
                        'full_name': 'Valid Name',
                        'phone_number': bad_phone,
                    },
                    format='json',
                )
                self.assertEqual(r.status_code, 400, f'Expected 400 for phone {bad_phone}')

            for bad_pw in ('Strong1pass', 'strong1\\', 'STRONG1\\', 'StrongPass\\', 'Ab1\\x'):
                r = c.post(
                    '/api/accounts/register/',
                    {
                        'email': 'validuser@gmail.com',
                        'password': bad_pw,
                        'full_name': 'Valid Name',
                        'phone_number': '01599887766',
                    },
                    format='json',
                )
                self.assertEqual(r.status_code, 400, f'Expected 400 for pw {bad_pw}')

            # Register with an Egyptian phone number and a backslash in the password.
            ok_reg = c.post(
                '/api/accounts/register/',
                {
                    'email': 'SamaElsheikh@gmail.com',
                    'password': 'Strong1pass\\',
                    'full_name': 'Sama Elsheikh',
                    'phone_number': '01599887766',
                },
                format='json',
            )
            self.assertEqual(ok_reg.status_code, 201, ok_reg.data)
            self.assertEqual(ok_reg.data['email'], 'samaelsheikh@gmail.com')

            # A valid address with no account is an authentication failure.
            bad_login = c.post(
                '/api/accounts/login/',
                {
                    'email': 'sama.elsheikh@gmail.com',
                    'password': 'Strong1pass\\',
                },
                format='json',
            )
            self.assertEqual(bad_login.status_code, 401)
            bad_pw_login = c.post(
                '/api/accounts/login/',
                {
                    'email': 'samaelsheikh@gmail.com',
                    'password': 'weakpassword',
                },
                format='json',
            )
            self.assertEqual(bad_pw_login.status_code, 401)
            self.assertIn('Incorrect password', bad_pw_login.data['detail'])
            ok_login = c.post(
                '/api/accounts/login/',
                {
                    'email': 'samaelsheikh@gmail.com',
                    'password': 'Strong1pass\\',
                },
                format='json',
            )
            self.assertEqual(ok_login.status_code, 200, ok_login.data)

            # Strict profile update rejects bad national ID & invalid phone, accepts valid 14-digit NID & 011 phone
            authed = APIClient()
            authed.credentials(HTTP_AUTHORIZATION=f'Bearer {ok_login.data["access"]}')
            bad_nid = authed.patch('/api/accounts/me/', {'national_id': '1234567890123'}, format='json')
            self.assertEqual(bad_nid.status_code, 400)
            ok_me = authed.patch(
                '/api/accounts/me/',
                {
                    'national_id': '30601011801234',
                    'phone_number': '01199887766',
                },
                format='json',
            )
            self.assertEqual(ok_me.status_code, 200, ok_me.data)

            # Duplicate National ID is rejected for another user
            dup_nid = self.as_user(self.patient2_user).patch(
                '/api/accounts/me/',
                {
                    'national_id': '30601011801234',
                },
                format='json',
            )
            self.assertEqual(dup_nid.status_code, 400)

            # Duplicate email, phone, and national ID are rejected on registration & admin/reception creation
            dup_reg_email = c.post(
                '/api/accounts/register/',
                {
                    'email': 'SAMAELSHEIKH@gmail.com',
                    'password': 'Strong1pass\\',
                    'full_name': 'Another User',
                    'phone_number': '01299887700',
                },
                format='json',
            )
            self.assertEqual(dup_reg_email.status_code, 400)

            dup_reg_phone = c.post(
                '/api/accounts/register/',
                {
                    'email': 'anotheruser@gmail.com',
                    'password': 'Strong1pass\\',
                    'full_name': 'Another User',
                    'phone_number': '01199887766',
                },
                format='json',
            )
            self.assertEqual(dup_reg_phone.status_code, 400)

            dup_reg_nid = c.post(
                '/api/accounts/register/',
                {
                    'email': 'anotheruser2@gmail.com',
                    'password': 'Strong1pass\\',
                    'full_name': 'Another User',
                    'phone_number': '01299887701',
                    'national_id': '30601011801234',
                },
                format='json',
            )
            self.assertEqual(dup_reg_nid.status_code, 400)

            dup_rec_nid = self.as_user(self.reception).post(
                '/api/accounts/patients/',
                {
                    'full_name': 'Walkin Dup',
                    'phone_number': '01511223344',
                    'national_id': '30601011801234',
                },
                format='json',
            )
            self.assertEqual(dup_rec_nid.status_code, 400)

            # Doctor negative consultation fee is rejected cleanly with 400
            bad_fee = self.as_user(self.doctor_user).patch(
                f'/api/doctors/{self.doctor.pk}/',
                {'consultation_fee': '-50'},
                format='json',
            )
            self.assertEqual(bad_fee.status_code, 400)

            # Receptionist walk-in emergency phone is strictly validated
            bad_emerg = self.as_user(self.reception).post(
                '/api/accounts/patients/',
                {
                    'full_name': 'Walkin Patient',
                    'phone_number': '01299887766',
                    'emergency_contact_phone': '01912345678',
                },
                format='json',
            )
            self.assertEqual(bad_emerg.status_code, 400)

            # Strict forgot-password & phone OTP reject invalid formats
            self.assertEqual(
                c.post(
                    '/api/accounts/password-reset/request/', {'email': 'a..b@gmail.com'}, format='json'
                ).status_code,
                400,
            )
            self.assertEqual(
                c.post(
                    '/api/accounts/login-otp/request/', {'phone_number': '01912345678'}, format='json'
                ).status_code,
                400,
            )


class SocialOAuthTests(BaseAPITestCase):
    def test_public_settings_reflects_oauth_configuration(self):
        from django.test import override_settings

        c = APIClient()
        with override_settings(GOOGLE_CLIENT_ID='', APPLE_CLIENT_ID=''):
            r_off = c.get('/api/settings/public/')
            self.assertEqual(r_off.status_code, 200)
            self.assertFalse(r_off.data['google_oauth_enabled'])
            self.assertFalse(r_off.data['apple_oauth_enabled'])

        with override_settings(GOOGLE_CLIENT_ID='g-client-123', APPLE_CLIENT_ID='com.odh.web'):
            r_on = c.get('/api/settings/public/')
            self.assertEqual(r_on.status_code, 200)
            self.assertTrue(r_on.data['google_oauth_enabled'])
            self.assertEqual(r_on.data['google_client_id'], 'g-client-123')
            self.assertTrue(r_on.data['apple_oauth_enabled'])
            self.assertEqual(r_on.data['apple_client_id'], 'com.odh.web')

    def test_google_oauth_creates_patient_completes_profile_and_enforces_portal(self):
        import json
        import time
        from unittest.mock import MagicMock, patch

        from django.test import override_settings

        from accounts.models import SocialAccount

        def fake_urlopen(req, timeout=10):
            url = req.full_url
            resp = MagicMock()
            resp.__enter__.return_value = resp
            resp.__exit__.return_value = False
            if 'tokeninfo?access_token=good-token' in url:
                payload = {
                    'azp': 'google-client-id-1',
                    'aud': 'google-client-id-1',
                    'sub': 'google-sub-999',
                    'email': 'NewGooglePatient@gmail.com',
                    'email_verified': 'true',
                    'exp': str(int(time.time()) + 3600),
                }
            elif 'userinfo' in url:
                auth_header = req.headers.get('Authorization', '')
                if auth_header == 'Bearer doc-token':
                    payload = {
                        'sub': 'google-doc-sub',
                        'email': self.doctor_user.email,
                        'email_verified': True,
                        'name': 'Dr Test',
                    }
                else:
                    payload = {
                        'sub': 'google-sub-999',
                        'email': 'newgooglepatient@gmail.com',
                        'email_verified': True,
                        'name': 'Salma Hassan',
                    }
            elif 'tokeninfo?access_token=wrong-aud' in url:
                payload = {
                    'azp': 'other-client-id',
                    'aud': 'other-client-id',
                    'sub': 'google-sub-111',
                    'email': 'other@gmail.com',
                    'email_verified': 'true',
                    'exp': str(int(time.time()) + 3600),
                }
            elif 'tokeninfo?access_token=doc-token' in url:
                payload = {
                    'azp': 'google-client-id-1',
                    'sub': 'google-doc-sub',
                    'email': self.doctor_user.email,
                    'email_verified': 'true',
                    'exp': str(int(time.time()) + 3600),
                }
            else:
                payload = {}
            resp.read.return_value = json.dumps(payload).encode('utf-8')
            return resp

        c = APIClient()
        # Rejects when GOOGLE_CLIENT_ID is empty
        with override_settings(GOOGLE_CLIENT_ID=''):
            r_unconf = c.post('/api/accounts/oauth/google/', {'access_token': 'good-token'}, format='json')
            self.assertEqual(r_unconf.status_code, 400)

        with (
            override_settings(GOOGLE_CLIENT_ID='google-client-id-1', STRICT_AUTH_CONSTRAINTS=True),
            patch('urllib.request.urlopen', side_effect=fake_urlopen),
        ):
            # Rejects mismatched audience
            r_bad_aud = c.post('/api/accounts/oauth/google/', {'access_token': 'wrong-aud'}, format='json')
            self.assertEqual(r_bad_aud.status_code, 400)

            # Rejects creating a new staff account via social login
            r_no_staff = c.post(
                '/api/accounts/oauth/google/',
                {
                    'access_token': 'good-token',
                    'portal': 'doctor',
                },
                format='json',
            )
            self.assertEqual(r_no_staff.status_code, 400)

            # Creates new patient + SocialAccount in PostgreSQL
            r1 = c.post(
                '/api/accounts/oauth/google/',
                {
                    'access_token': 'good-token',
                    'portal': 'patient',
                },
                format='json',
            )
            self.assertEqual(r1.status_code, 200, r1.data)
            self.assertTrue(r1.data['is_new_user'])
            self.assertTrue(r1.data['needs_profile_completion'])
            self.assertIn('access', r1.data)
            self.assertEqual(r1.data['user']['role'], 'patient')
            self.assertEqual(r1.data['user']['email'], 'newgooglepatient@gmail.com')

            social = SocialAccount.objects.get(provider='google', provider_user_id='google-sub-999')
            self.assertEqual(social.user.email, 'newgooglepatient@gmail.com')
            self.assertFalse(social.user.has_usable_password())
            self.assertFalse(r1.data['user']['has_password'])

            # Google user can set an initial password without current_password
            authed = APIClient()
            authed.credentials(HTTP_AUTHORIZATION=f'Bearer {r1.data["access"]}')
            set_pw = authed.post(
                '/api/accounts/change-password/',
                {
                    'new_password': 'GoogleUser1!',
                    'confirm_password': 'GoogleUser1!',
                },
                format='json',
            )
            self.assertEqual(set_pw.status_code, 200, set_pw.data)
            self.assertTrue(authed.get('/api/accounts/me/').data['has_password'])

            # Subsequent password change requires current_password
            need_curr = authed.post(
                '/api/accounts/change-password/',
                {
                    'new_password': 'GoogleUser2!',
                    'confirm_password': 'GoogleUser2!',
                },
                format='json',
            )
            self.assertEqual(need_curr.status_code, 400)

            # Complete profile via PATCH /api/accounts/me/ using OAuth JWT
            patch_res = authed.patch(
                '/api/accounts/me/',
                {
                    'phone_number': '01055667788',
                    'national_id': '30102030405060',
                    'patient_profile': {
                        'gender': 'female',
                        'blood_type': 'O+',
                        'governorate': 'Beheira',
                    },
                },
                format='json',
            )
            self.assertEqual(patch_res.status_code, 200, patch_res.data)
            self.assertEqual(patch_res.data['phone_number'], '01055667788')
            self.assertEqual(patch_res.data['national_id'], '30102030405060')

            # Second sign-in finds existing user and no longer requires profile completion
            r2 = c.post(
                '/api/accounts/oauth/google/',
                {
                    'access_token': 'good-token',
                    'portal': 'patient',
                },
                format='json',
            )
            self.assertEqual(r2.status_code, 200, r2.data)
            self.assertFalse(r2.data['is_new_user'])
            self.assertFalse(r2.data['needs_profile_completion'])

            # Existing active doctor can sign in via Google on doctor portal
            r_doc = c.post(
                '/api/accounts/oauth/google/',
                {
                    'access_token': 'doc-token',
                    'portal': 'doctor',
                },
                format='json',
            )
            self.assertEqual(r_doc.status_code, 200, r_doc.data)
            self.assertEqual(r_doc.data['user']['role'], 'doctor')
            self.assertFalse(r_doc.data['needs_profile_completion'])

    def test_coop_header_dotted_gmail_profile_and_deleted_social_user(self):
        import json
        import time
        from unittest.mock import MagicMock, patch

        from django.test import override_settings
        from django.utils import timezone

        from accounts.models import SocialAccount

        home = APIClient().get('/')
        self.assertEqual(home.headers.get('Cross-Origin-Opener-Policy'), 'same-origin-allow-popups')

        def fake_urlopen(req, timeout=10):
            url = req.full_url
            resp = MagicMock()
            resp.__enter__.return_value = resp
            resp.__exit__.return_value = False
            if 'tokeninfo?access_token=dot-token' in url:
                payload = {
                    'azp': 'google-client-id-1',
                    'aud': 'google-client-id-1',
                    'sub': 'google-sub-dot',
                    'email': 'sama.elsheikh@gmail.com',
                    'email_verified': 'true',
                    'exp': str(int(time.time()) + 3600),
                }
            elif 'userinfo' in url:
                payload = {
                    'sub': 'google-sub-dot',
                    'email': 'sama.elsheikh@gmail.com',
                    'email_verified': True,
                    'name': 'Sama Elsheikh',
                }
            else:
                payload = {}
            resp.read.return_value = json.dumps(payload).encode('utf-8')
            return resp

        c = APIClient()
        with (
            override_settings(GOOGLE_CLIENT_ID='google-client-id-1', STRICT_AUTH_CONSTRAINTS=True),
            patch('urllib.request.urlopen', side_effect=fake_urlopen),
        ):
            res = c.post(
                '/api/accounts/oauth/google/',
                {'access_token': 'dot-token', 'portal': 'patient'},
                format='json',
            )
            self.assertEqual(res.status_code, 200, res.data)
            authed = APIClient()
            authed.credentials(HTTP_AUTHORIZATION=f'Bearer {res.data["access"]}')
            upd = authed.patch(
                '/api/accounts/me/',
                {
                    'phone_number': '01099887711',
                    'national_id': '30203040506070',
                    'patient_profile': {'gender': 'female', 'blood_type': 'B+', 'governorate': 'Cairo'},
                },
                format='json',
            )
            self.assertEqual(upd.status_code, 200, upd.data)

            # Soft-delete the user and verify re-login is cleanly rejected
            social = SocialAccount.objects.get(provider='google', provider_user_id='google-sub-dot')
            social.user.deleted_at = timezone.now()
            social.user.save()
            blocked = c.post(
                '/api/accounts/oauth/google/',
                {'access_token': 'dot-token', 'portal': 'patient'},
                format='json',
            )
            self.assertEqual(blocked.status_code, 400)

    def test_apple_oauth_verifies_rs256_jwt_and_creates_patient(self):
        import time
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch

        import jwt as pyjwt
        from cryptography.hazmat.primitives.asymmetric import rsa
        from django.test import override_settings

        from accounts import oauth as oauth_mod
        from accounts.models import SocialAccount

        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        public_key = private_key.public_key()
        now = int(time.time())
        id_token = pyjwt.encode(
            {
                'iss': 'https://appleid.apple.com',
                'aud': 'com.onedayhospital.web',
                'sub': 'apple-user-001',
                'email': 'appleuser@privaterelay.appleid.com',
                'email_verified': 'true',
                'iat': now,
                'exp': now + 600,
            },
            private_key,
            algorithm='RS256',
            headers={'kid': 'apple-kid-1'},
        )

        fake_jwk_client = MagicMock()
        fake_jwk_client.get_signing_key_from_jwt.return_value = SimpleNamespace(key=public_key)

        c = APIClient()
        with (
            override_settings(APPLE_CLIENT_ID='com.onedayhospital.web', STRICT_AUTH_CONSTRAINTS=True),
            patch.object(oauth_mod, '_apple_jwk_client', fake_jwk_client),
        ):
            r = c.post(
                '/api/accounts/oauth/apple/',
                {
                    'id_token': id_token,
                    'full_name': 'Nour El-Din',
                    'portal': 'patient',
                },
                format='json',
            )
            self.assertEqual(r.status_code, 200, r.data)
            self.assertTrue(r.data['is_new_user'])
            self.assertTrue(r.data['needs_profile_completion'])
            self.assertEqual(r.data['user']['full_name'], 'Nour El-Din')
            self.assertEqual(r.data['user']['email'], 'appleuser@privaterelay.appleid.com')
            self.assertTrue(
                SocialAccount.objects.filter(provider='apple', provider_user_id='apple-user-001').exists()
            )


class SyncAndProfileUpdatesTests(BaseAPITestCase):
    def test_plain_password_bidirectional_sync_with_db_and_admin_edit(self):
        from accounts.models import User

        # 1) Direct DB edit of plain_password when password was unusable lets user sign in
        doc = self.doctor_user
        doc.set_unusable_password()
        doc.plain_password = 'DirectDb1!'
        User.objects.filter(pk=doc.pk).update(password=doc.password, plain_password='DirectDb1!')
        doc.refresh_from_db()
        self.assertFalse(doc.has_usable_password())

        login = APIClient().post(
            '/api/accounts/login/',
            {'email': doc.email, 'password': 'DirectDb1!', 'portal': 'doctor'},
            format='json',
        )
        self.assertEqual(login.status_code, 200, login.data)
        doc.refresh_from_db()
        self.assertTrue(doc.has_usable_password())
        self.assertTrue(doc.check_password('DirectDb1!'))

        # 2) Existing user with empty plain_password backfills on login
        pt = self.patient_user
        User.objects.filter(pk=pt.pk).update(plain_password='')
        login_pt = APIClient().post(
            '/api/accounts/login/',
            {'email': pt.email, 'password': PASSWORD, 'portal': 'patient'},
            format='json',
        )
        self.assertEqual(login_pt.status_code, 200, login_pt.data)
        pt.refresh_from_db()
        self.assertEqual(pt.plain_password, PASSWORD)

        # 3) Admin editing user password updates plain_password in DB
        adm = self.as_user(self.admin)
        upd = adm.patch(f'/api/accounts/users/{pt.pk}/', {'password': 'AdminSet1!'}, format='json')
        self.assertEqual(upd.status_code, 200, upd.data)
        pt.refresh_from_db()
        self.assertEqual(pt.plain_password, 'AdminSet1!')
        self.assertTrue(pt.check_password('AdminSet1!'))

    def test_doctor_can_change_own_specialty_to_active_specialty(self):
        from specialties.models import Specialty

        cardio = Specialty.objects.create(name='Cardiology', is_active=True)
        inactive = Specialty.objects.create(name='Archived', is_active=False)
        own = self.as_user(self.doctor_user)

        ok = own.patch(
            f'/api/doctors/{self.doctor.pk}/', {'specialty': cardio.pk, 'clinic': 'Clinic 210'}, format='json'
        )
        self.assertEqual(ok.status_code, 200, ok.data)
        self.assertEqual(ok.data['specialty']['id'], cardio.pk)
        self.assertEqual(ok.data['clinic'], 'Clinic 210')

        bad = own.patch(f'/api/doctors/{self.doctor.pk}/', {'specialty': inactive.pk}, format='json')
        self.assertEqual(bad.status_code, 400)

    def test_reception_registers_patient_with_email_smtp_failure_or_password(self):
        from unittest.mock import patch

        rec = self.as_user(self.reception)
        with patch('accounts.services.send_reset_code', side_effect=OSError('SMTP closed')):
            r = rec.post(
                '/api/accounts/patients/',
                {
                    'full_name': 'Hoda Mansour',
                    'phone_number': '01098761234',
                    'email': 'hoda@gmail.com',
                    'governorate': 'Beheira',
                    'national_id': '',
                },
                format='json',
            )
        self.assertEqual(r.status_code, 201, r.data)
        self.assertFalse(r.data['invitation_email_sent'])

        r2 = rec.post(
            '/api/accounts/patients/',
            {
                'full_name': 'Mona Tarek',
                'phone_number': '01098765555',
                'email': 'mona.tarek@duh.test',
                'password': 'PatientPass1!',
                'governorate': 'Cairo',
            },
            format='json',
        )
        self.assertEqual(r2.status_code, 201, r2.data)
        self.assertEqual(
            APIClient()
            .post(
                '/api/accounts/login/',
                {'email': 'mona.tarek@duh.test', 'password': 'PatientPass1!'},
                format='json',
            )
            .status_code,
            200,
        )

    def test_profile_photo_and_preferences_persist_in_db(self):
        c = self.as_user(self.patient_user)
        r = c.patch(
            '/api/accounts/me/',
            {
                'profile_photo': 'data:image/jpeg;base64,ZmFrZQ==',
                'preferences': {'smsReminders': False, 'emailUpdates': True},
                'patient_profile': {
                    'address': '10 Nile St',
                    'emergency_contact_name': 'Ali',
                    'emergency_contact_phone': '01011223344',
                    'allergies': 'Peanuts',
                },
            },
            format='json',
        )
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['profile_photo'], 'data:image/jpeg;base64,ZmFrZQ==')
        self.assertEqual(r.data['preferences']['smsReminders'], False)
        self.assertEqual(r.data['patient_profile']['allergies'], 'Peanuts')
        me = c.get('/api/accounts/me/').data
        self.assertEqual(me['profile_photo'], 'data:image/jpeg;base64,ZmFrZQ==')
        self.assertTrue(me['preferences']['emailUpdates'])

    def test_dotted_non_gmail_registration_and_profile_changes(self):
        from django.test import override_settings

        from .models import User

        client = APIClient()
        with override_settings(STRICT_AUTH_CONSTRAINTS=True):
            credentials = {'email': 'first.last+test@example.org', 'password': 'Profile1!pw'}
            registration = client.post(
                '/api/accounts/register/',
                {
                    **credentials,
                    'full_name': 'Test Patient',
                    'phone_number': '01044887766',
                },
                format='json',
            )
            self.assertEqual(registration.status_code, 201, registration.data)
            user = User.objects.get(pk=registration.data['id'])
            self.assertTrue(user.check_password(credentials['password']))
            self.assertEqual(user.plain_password, credentials['password'])
            self.assertNotIn('plain_password', registration.data)
            login = client.post('/api/accounts/login/', credentials, format='json')
            self.assertEqual(login.status_code, 200)
            self.assertNotIn('plain_password', login.data['user'])
            client.credentials(HTTP_AUTHORIZATION=f'Bearer {login.data["access"]}')
            changed = client.patch(
                '/api/accounts/me/',
                {
                    'email': 'first.last@outlook.com',
                    'current_password': credentials['password'],
                },
                format='json',
            )
            self.assertEqual(changed.status_code, 200, changed.data)
            user.refresh_from_db()
            self.assertEqual(user.email, 'first.last@outlook.com')

    def test_all_roles_save_and_remove_photo_with_profile(self):
        photo = 'data:image/jpeg;base64,ZmFrZQ=='
        for user in (self.admin, self.reception, self.doctor_user, self.patient_user):
            with self.subTest(role=user.role):
                client = self.as_user(user)
                r = client.patch(
                    '/api/accounts/me/',
                    {
                        'profile_photo': photo,
                        'full_name': 'New Name',
                        'preferences': {'theme': 'dark', 'lang': 'ar'},
                    },
                    format='json',
                )
                self.assertEqual(r.status_code, 200, r.data)
                user.refresh_from_db()
                self.assertEqual(user.profile_photo, photo)
                self.assertEqual(user.display_name, 'New Name')
                self.assertEqual(user.preferences['lang'], 'ar')
                self.assertEqual(client.get('/api/accounts/me/').data['profile_photo'], photo)
                r = client.patch('/api/accounts/me/', {'profile_photo': ''}, format='json')
                self.assertEqual(r.status_code, 200)
                user.refresh_from_db()
                self.assertEqual(user.profile_photo, '')

    def test_doctor_profile_and_photo_saved_together(self):
        client = self.as_user(self.doctor_user)
        photo = 'data:image/jpeg;base64,ZmFrZQ=='
        body = {'profile_photo': photo, 'doctor_profile': {'consultation_fee': -1}}
        self.assertEqual(client.patch('/api/accounts/me/', body, format='json').status_code, 400)
        self.doctor_user.refresh_from_db()
        self.assertEqual(self.doctor_user.profile_photo, '')
        body['doctor_profile'] = {'clinic': 'Clinic 33', 'consultation_fee': 120}
        r = client.patch('/api/accounts/me/', body, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['doctor_profile']['clinic'], 'Clinic 33')
        self.assertEqual(r.data['profile_photo'], photo)
        self.assertEqual(
            self.as_user(self.patient_user).patch('/api/accounts/me/', body, format='json').status_code, 400
        )

    def test_admin_sees_patient_governorate_and_edits_it(self):
        c = self.as_user(self.patient_user)
        r = c.patch('/api/accounts/me/', {'patient_profile': {'governorate': 'Giza'}}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        admin = self.as_user(self.admin)
        rows = admin.get('/api/accounts/users/?role=patient').data['results']
        self.assertEqual(next(u for u in rows if u['id'] == self.patient_user.pk)['governorate'], 'Giza')
        changed = admin.patch(
            f'/api/accounts/users/{self.patient_user.pk}/',
            {'patient_profile': {'governorate': 'Cairo'}},
            format='json',
        )
        self.assertEqual(changed.status_code, 200, changed.data)
        self.patient.refresh_from_db()
        self.assertEqual(self.patient.governorate, 'Cairo')
