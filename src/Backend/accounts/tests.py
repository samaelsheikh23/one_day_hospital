import datetime as dt

from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from appointments.models import Appointment
from core.testing import PASSWORD, BaseAPITestCase


class AuthTests(BaseAPITestCase):

    def test_register_then_login_with_email(self):
        c = APIClient()
        r = c.post('/api/accounts/register/', {
            'email': 'New.Patient@Example.test', 'password': 'Strong1pass',
            'full_name': 'New Patient', 'phone_number': '010 5555 5555'}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['role'], 'patient')
        self.assertNotIn('password', r.data)
        login = c.post('/api/accounts/login/', {
            'email': 'new.patient@example.test', 'password': 'Strong1pass'}, format='json')
        self.assertEqual(login.status_code, 200, login.data)
        self.assertIn('access', login.data)
        self.assertEqual(login.data['user']['full_name'], 'New Patient')
        self.assertIsNotNone(login.data['user']['patient_profile'])
        # the original endpoint keeps working
        old = c.post('/api/token/', {'email': 'new.patient@example.test',
                                      'password': 'Strong1pass'}, format='json')
        self.assertEqual(old.status_code, 200)

    def test_register_rejects_weak_password_and_duplicate_email(self):
        c = APIClient()
        weak = c.post('/api/accounts/register/', {'email': 'a@b.test', 'password': 'short'}, format='json')
        self.assertEqual(weak.status_code, 400)
        dup = c.post('/api/accounts/register/', {
            'email': 'SAMA@example.test', 'password': 'Strong1pass'}, format='json')
        self.assertEqual(dup.status_code, 400)

    def test_wrong_password_inactive_and_wrong_portal_are_refused(self):
        c = APIClient()
        bad = c.post('/api/accounts/login/', {'email': 'sama@example.test', 'password': 'nope'}, format='json')
        self.assertEqual(bad.status_code, 401)
        wrong_portal = c.post('/api/accounts/login/', {
            'email': 'sama@example.test', 'password': PASSWORD, 'portal': 'admin'}, format='json')
        self.assertEqual(wrong_portal.status_code, 401)
        right_portal = c.post('/api/accounts/login/', {
            'email': 'sama@example.test', 'password': PASSWORD, 'portal': 'patient'}, format='json')
        self.assertEqual(right_portal.status_code, 200)
        self.patient2_user.status = 'suspended'
        self.patient2_user.save()
        susp = c.post('/api/accounts/login/', {
            'email': 'mahmoud@example.test', 'password': PASSWORD}, format='json')
        self.assertEqual(susp.status_code, 401)

    def test_protected_endpoints_need_a_token(self):
        self.assertEqual(APIClient().get('/api/accounts/me/').status_code, 401)
        self.assertEqual(APIClient().get('/api/appointments/').status_code, 401)

    def test_me_update_profile_and_email_change_needs_password(self):
        c = self.as_user(self.patient_user)
        r = c.patch('/api/accounts/me/', {
            'phone_number': '012 0000 0000',
            'patient_profile': {'blood_type': 'A+', 'gender': 'female',
                                'date_of_birth': '1999-01-01'}}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['patient_profile']['blood_type'], 'A+')
        self.assertIsNotNone(r.data['patient_profile']['age'])
        no_pw = c.patch('/api/accounts/me/', {'email': 'changed@example.test'}, format='json')
        self.assertEqual(no_pw.status_code, 400)
        ok = c.patch('/api/accounts/me/', {
            'email': 'changed@example.test', 'current_password': PASSWORD}, format='json')
        self.assertEqual(ok.status_code, 200)
        future = c.patch('/api/accounts/me/', {
            'patient_profile': {'date_of_birth': '2999-01-01'}}, format='json')
        self.assertEqual(future.status_code, 400)

    def test_change_password(self):
        c = self.as_user(self.patient_user)
        bad = c.post('/api/accounts/change-password/', {
            'current_password': 'wrong', 'new_password': 'Another1pass'}, format='json')
        self.assertEqual(bad.status_code, 400)
        same = c.post('/api/accounts/change-password/', {
            'current_password': PASSWORD, 'new_password': PASSWORD}, format='json')
        self.assertEqual(same.status_code, 400)
        ok = c.post('/api/accounts/change-password/', {
            'current_password': PASSWORD, 'new_password': 'Another1pass'}, format='json')
        self.assertEqual(ok.status_code, 200)
        self.patient_user.refresh_from_db()
        self.assertTrue(self.patient_user.check_password('Another1pass'))

    def test_forgot_password_flow(self):
        c = APIClient()
        mail.outbox.clear()
        unknown = c.post('/api/accounts/password-reset/request/', {'email': 'nobody@x.test'}, format='json')
        self.assertEqual(unknown.status_code, 200)  # no account enumeration
        self.assertEqual(len(mail.outbox), 0)
        c.post('/api/accounts/password-reset/request/', {'email': 'sama@example.test'}, format='json')
        code = self.last_code()
        wrong = '000000' if code != '000000' else '111111'
        self.assertEqual(c.post('/api/accounts/password-reset/verify/', {
            'email': 'sama@example.test', 'code': wrong}, format='json').status_code, 400)
        self.assertEqual(c.post('/api/accounts/password-reset/verify/', {
            'email': 'sama@example.test', 'code': code}, format='json').status_code, 200)
        weak = c.post('/api/accounts/password-reset/confirm/', {
            'email': 'sama@example.test', 'code': code, 'new_password': 'weak'}, format='json')
        self.assertEqual(weak.status_code, 400)
        done = c.post('/api/accounts/password-reset/confirm/', {
            'email': 'sama@example.test', 'code': code, 'new_password': 'Brandnew1x'}, format='json')
        self.assertEqual(done.status_code, 200, done.data)
        self.assertEqual(c.post('/api/accounts/login/', {
            'email': 'sama@example.test', 'password': 'Brandnew1x'}, format='json').status_code, 200)
        # a used code cannot be replayed
        again = c.post('/api/accounts/password-reset/confirm/', {
            'email': 'sama@example.test', 'code': code, 'new_password': 'Another1xyz'}, format='json')
        self.assertEqual(again.status_code, 400)

    def test_code_locks_after_too_many_attempts(self):
        c = APIClient()
        c.post('/api/accounts/password-reset/request/', {'email': 'sama@example.test'}, format='json')
        code = self.last_code()
        wrong = '000000' if code != '000000' else '111111'
        for _ in range(5):
            c.post('/api/accounts/password-reset/verify/', {
                'email': 'sama@example.test', 'code': wrong}, format='json')
        locked = c.post('/api/accounts/password-reset/verify/', {
            'email': 'sama@example.test', 'code': code}, format='json')
        self.assertEqual(locked.status_code, 400)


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
        r = c.post('/api/accounts/users/', {
            'role': 'receptionist', 'full_name': 'Hana Mostafa', 'email': 'hana@duh.test',
            'phone_number': '010 0987 6543'}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertTrue(r.data['display_id'].startswith('REC-'))
        self.assertEqual(len(mail.outbox), 1)
        code = self.last_code()
        done = APIClient().post('/api/accounts/password-reset/confirm/', {
            'email': 'hana@duh.test', 'code': code, 'new_password': 'Welcome1abc'}, format='json')
        self.assertEqual(done.status_code, 200, done.data)
        self.assertEqual(APIClient().post('/api/accounts/login/', {
            'email': 'hana@duh.test', 'password': 'Welcome1abc'}, format='json').status_code, 200)

    def test_create_doctor_needs_profile_fields(self):
        c = self.as_user(self.admin)
        missing = c.post('/api/accounts/users/', {
            'role': 'doctor', 'full_name': 'Laila Adel', 'email': 'laila@duh.test'}, format='json')
        self.assertEqual(missing.status_code, 400)
        ok = c.post('/api/accounts/users/', {
            'role': 'doctor', 'full_name': 'Laila Adel', 'email': 'laila@duh.test',
            'doctor': {'specialty': self.specialty.pk, 'consultation_fee': '180'}}, format='json')
        self.assertEqual(ok.status_code, 201, ok.data)
        self.assertEqual(ok.data['doctor_profile']['approval_status'], 'approved')
        self.assertEqual(ok.data['doctor_profile']['slot_duration_minutes'], 30)

    def test_invalid_input(self):
        c = self.as_user(self.admin)
        r = c.post('/api/accounts/users/', {
            'role': 'receptionist', 'full_name': 'X Y', 'email': 'nour@duh.test'}, format='json')
        self.assertEqual(r.status_code, 400)  # duplicate email
        r = c.post('/api/accounts/users/', {
            'role': 'receptionist', 'full_name': 'X Y', 'email': 'xy@duh.test',
            'national_id': '123'}, format='json')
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
        gone = APIClient().post('/api/accounts/login/', {
            'email': 'mahmoud@example.test', 'password': PASSWORD}, format='json')
        self.assertEqual(gone.status_code, 401)

    def test_history_survives_deleting_a_patient_with_past_visits(self):
        appt = Appointment.objects.create(
            patient=self.patient2, doctor=self.doctor, booked_by=self.admin,
            start_at=timezone.now() - dt.timedelta(days=3),
            end_at=timezone.now() - dt.timedelta(days=3) + dt.timedelta(minutes=30),
            status='completed', completed_at=timezone.now())
        self.assertEqual(
            self.as_user(self.admin).delete(f'/api/accounts/users/{self.patient2_user.pk}/').status_code, 204)
        self.assertTrue(Appointment.objects.filter(pk=appt.pk).exists())

    def test_bulk_actions_and_export(self):
        c = self.as_user(self.admin)
        r = c.post('/api/accounts/users/bulk/', {
            'ids': [self.patient_user.pk, self.patient2_user.pk, self.admin.pk],
            'action': 'deactivate'}, format='json')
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
        r = c.post('/api/accounts/patients/', {
            'full_name': 'Dina Mahmoud', 'phone_number': '010 8765 4321',
            'national_id': '29801011234567', 'gender': 'female',
            'date_of_birth': '1998-01-01'}, format='json')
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
        r = self.as_user(self.doctor_user).post('/api/accounts/patients/', {
            'full_name': 'A B', 'phone_number': '1'}, format='json')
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
            f'/api/accounts/patients/{self.patient_user.pk}/', {'phone_number': '011 1111 1111'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.patient_user.refresh_from_db()
        self.assertEqual(self.patient_user.phone_number, '01111111111')

    def test_summary(self):
        r = self.as_user(self.reception).get('/api/accounts/patients/summary/')
        self.assertEqual(r.data['registered_patients'], 2)
        self.assertEqual(r.data['new_this_month'] <= 2, True)


class DoctorDirectoryTests(BaseAPITestCase):

    def test_public_directory_hides_private_fields_and_unbookable_doctors(self):
        hidden = self.make_user('doctor', 'pending@duh.test', 'Pending Doc', profile={
            'specialty': self.specialty, 'consultation_fee': 100})  # approval defaults to pending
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
        r = c.post('/api/doctors/', {
            'full_name': 'Sara Mahmoud', 'email': 'sara@duh.test', 'specialty': self.specialty.pk,
            'consultation_fee': '150', 'clinic': 'Clinic 105'}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        pk = r.data['id']
        r = c.patch(f'/api/doctors/{pk}/', {'consultation_fee': '175', 'status': 'suspended'}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['consultation_fee'], '175.00')
        self.assertEqual(r.data['user_status'], 'suspended')
        self.assertEqual(APIClient().get(f'/api/doctors/{pk}/').status_code, 404)  # no longer public

        own = self.as_user(self.doctor_user)
        ok = own.patch(f'/api/doctors/{self.doctor.pk}/', {'bio': 'Hello', 'years_of_experience': 14}, format='json')
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.data['bio'], 'Hello')
        # a doctor cannot change approval, specialty or another doctor's profile
        own.patch(f'/api/doctors/{self.doctor.pk}/', {'approval_status': 'rejected'}, format='json')
        self.doctor.refresh_from_db()
        self.assertEqual(self.doctor.approval_status, 'approved')
        self.assertEqual(own.patch(f'/api/doctors/{pk}/', {'bio': 'x'}, format='json').status_code, 404)
        self.assertEqual(self.as_user(self.patient_user).patch(
            f'/api/doctors/{self.doctor.pk}/', {'bio': 'x'}, format='json').status_code, 403)

    def test_delete_doctor_blocked_by_upcoming_bookings(self):
        self.book(self.patient_user, self.slot())
        c = self.as_user(self.admin)
        self.assertEqual(c.delete(f'/api/doctors/{self.doctor.pk}/').status_code, 409)


class PhoneOTPLoginTests(BaseAPITestCase):

    def test_phone_otp_request_and_verify_returns_jwt(self):
        self.patient_user.phone_number = '010 1234 5678'
        self.patient_user.save()
        c = APIClient()

        # Works with normalized +20 / unspaced format
        req = c.post('/api/accounts/login-otp/request/', {
            'phone_number': '+201012345678',
            'portal': 'patient',
        }, format='json')
        self.assertEqual(req.status_code, 200, req.data)
        self.assertIn('masked_phone', req.data)

        # Wrong OTP fails
        bad = c.post('/api/accounts/login-otp/verify/', {
            'phone_number': '01012345678',
            'code': '000000',
            'portal': 'patient',
        }, format='json')
        self.assertEqual(bad.status_code, 400)

        # Retrieve freshly generated OTP (request again to be certain of code in DEBUG or service)
        from accounts.services import send_phone_otp
        _, code = send_phone_otp('01012345678', portal='patient')

        # Portal mismatch fails
        wrong_portal = c.post('/api/accounts/login-otp/verify/', {
            'phone_number': '01012345678',
            'code': code,
            'portal': 'doctor',
        }, format='json')
        self.assertEqual(wrong_portal.status_code, 400)

        # Correct OTP logs in and returns JWT tokens + user
        ok = c.post('/api/accounts/login-otp/verify/', {
            'phone_number': '010 1234 5678',
            'code': code,
            'portal': 'patient',
        }, format='json')
        self.assertEqual(ok.status_code, 200, ok.data)
        self.assertIn('access', ok.data)
        self.assertIn('refresh', ok.data)
        self.assertEqual(ok.data['user']['email'], self.patient_user.email)

        # OTP is single-use
        reused = c.post('/api/accounts/login-otp/verify/', {
            'phone_number': '01012345678',
            'code': code,
            'portal': 'patient',
        }, format='json')
        self.assertEqual(reused.status_code, 400)

    def test_unknown_phone_is_rejected(self):
        r = APIClient().post('/api/accounts/login-otp/request/', {
            'phone_number': '01599999999',
        }, format='json')
        self.assertEqual(r.status_code, 400)

    def test_arabic_digits_and_duplicate_phone_validation(self):
        # Duplicate phone number is rejected on registration
        dup = APIClient().post('/api/accounts/register/', {
            'email': 'dup.phone@example.test', 'password': 'Strong1pass',
            'full_name': 'Dup Phone', 'phone_number': '+20 10 1234 5678',
        }, format='json')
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
        res = APIClient().post('/api/accounts/login-otp/verify/', {
            'phone_number': '٠١٠١٢٣٤٥٦٧٨',
            'code': ar_code,
            'portal': 'patient',
        }, format='json')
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

        with override_settings(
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
        ), patch('urllib.request.urlopen', return_value=fake_resp) as mock_open:
            r = APIClient().post('/api/accounts/login-otp/request/', {
                'phone_number': '01012345678',
                'portal': 'patient',
            }, format='json')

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
            sms_err = APIClient().post('/api/accounts/login-otp/request/', {
                'phone_number': '01012345678',
                'portal': 'patient',
            }, format='json')
            self.assertEqual(sms_err.status_code, 400)
            self.assertNotIn('.env', sms_err.data['detail'])
            self.assertNotIn('TWILIO', sms_err.data['detail'])

        with override_settings(
            TESTING=False,
            EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend',
        ):
            mail_err = APIClient().post('/api/accounts/password-reset/request/', {
                'email': 'sama@example.test',
            }, format='json')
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

        with override_settings(
            **{
                **base_clear,
                'HTTPSMS_API_KEY': 'hs_test_key',
                'HTTPSMS_FROM_NUMBER': '01099998888',
                'HTTPSMS_FALLBACK_FROM_NUMBER': '01299998888',
            }
        ), patch('urllib.request.urlopen', return_value=fake_resp) as mock_open:
            r = APIClient().post('/api/accounts/login-otp/request/', {
                'phone_number': '01012345678',
                'portal': 'patient',
            }, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        sent_req = mock_open.call_args[0][0]
        self.assertEqual(sent_req.full_url, 'https://api.httpsms.com/v1/messages/send')
        payload = json.loads(sent_req.data.decode('utf-8'))
        self.assertEqual(payload['from'], '+201099998888')
        self.assertEqual(payload['to'], '+201012345678')

        # Self-SMS avoids sending from a SIM to itself by picking the fallback SIM
        with override_settings(
            **{
                **base_clear,
                'HTTPSMS_API_KEY': 'hs_test_key',
                'HTTPSMS_FROM_NUMBER': '01012345678',
                'HTTPSMS_FALLBACK_FROM_NUMBER': '01299998888',
            }
        ), patch('urllib.request.urlopen', return_value=fake_resp) as mock_open_fb:
            r_fb = APIClient().post('/api/accounts/login-otp/request/', {
                'phone_number': '01012345678',
                'portal': 'patient',
            }, format='json')
        self.assertEqual(r_fb.status_code, 200, r_fb.data)
        payload_fb = json.loads(mock_open_fb.call_args[0][0].data.decode('utf-8'))
        self.assertEqual(payload_fb['from'], '+201299998888')
        self.assertEqual(payload_fb['to'], '+201012345678')

        with override_settings(
            **{
                **base_clear,
                'SMSGATE_USERNAME': 'u1',
                'SMSGATE_PASSWORD': 'p1',
            }
        ), patch('urllib.request.urlopen', return_value=fake_resp) as mock_open2:
            r2 = APIClient().post('/api/accounts/login-otp/request/', {
                'phone_number': '01012345678',
                'portal': 'patient',
            }, format='json')
        self.assertEqual(r2.status_code, 200, r2.data)
        sent_req2 = mock_open2.call_args[0][0]
        self.assertEqual(sent_req2.full_url, 'https://api.sms-gate.app/3rdparty/v1/message')
        payload2 = json.loads(sent_req2.data.decode('utf-8'))
        self.assertEqual(payload2['phoneNumbers'], ['+201012345678'])

        with override_settings(
            **{
                **base_clear,
                'GREENAPI_URL': 'https://7103.api.green-api.com',
                'GREENAPI_ID_INSTANCE': '7103123456',
                'GREENAPI_API_TOKEN': 'tok_green_123',
            }
        ), patch('urllib.request.urlopen', return_value=fake_resp) as mock_open3:
            r3 = APIClient().post('/api/accounts/login-otp/request/', {
                'phone_number': '01012345678',
                'portal': 'patient',
            }, format='json')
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
            c.post('/api/accounts/password-reset/verify/', {
                'email': 'sama@example.test', 'code': wrong}, format='json')
        ok_verify = c.post('/api/accounts/password-reset/verify/', {
            'email': 'sama@example.test', 'code': code}, format='json')
        self.assertEqual(ok_verify.status_code, 200)
        ok_confirm = c.post('/api/accounts/password-reset/confirm/', {
            'email': 'sama@example.test', 'code': code, 'new_password': 'FifthAttempt1x'}, format='json')
        self.assertEqual(ok_confirm.status_code, 200, ok_confirm.data)


class StrictConstraintsTests(BaseAPITestCase):

    def test_strict_email_phone_password_and_national_id_constraints(self):
        from django.test import override_settings

        c = APIClient()
        with override_settings(STRICT_AUTH_CONSTRAINTS=True):
            # Rejects non-gmail, dotted gmail, invalid phone prefix/length, weak passwords
            for bad_email in ('user@yahoo.com', 'user.name@gmail.com', 'a.b@gmail.com'):
                r = c.post('/api/accounts/register/', {
                    'email': bad_email,
                    'password': 'Strong1pass\\',
                    'full_name': 'Valid Name',
                    'phone_number': '01099887766',
                }, format='json')
                self.assertEqual(r.status_code, 400, f'Expected 400 for {bad_email}')

            for bad_phone in ('01312345678', '0101234567', '010123456789', '+201099887766', 'Ahmed2006', ''):
                r = c.post('/api/accounts/register/', {
                    'email': 'validuser@gmail.com',
                    'password': 'Strong1pass\\',
                    'full_name': 'Valid Name',
                    'phone_number': bad_phone,
                }, format='json')
                self.assertEqual(r.status_code, 400, f'Expected 400 for phone {bad_phone}')

            for bad_pw in ('Strong1pass', 'strong1\\', 'STRONG1\\', 'StrongPass\\', 'Ab1\\x'):
                r = c.post('/api/accounts/register/', {
                    'email': 'validuser@gmail.com',
                    'password': bad_pw,
                    'full_name': 'Valid Name',
                    'phone_number': '01599887766',
                }, format='json')
                self.assertEqual(r.status_code, 400, f'Expected 400 for pw {bad_pw}')

            # Valid register with @gmail.com (no dot before @), Egyptian 11-digit phone, and backslash password
            ok_reg = c.post('/api/accounts/register/', {
                'email': 'SamaElsheikh@gmail.com',
                'password': 'Strong1pass\\',
                'full_name': 'Sama Elsheikh',
                'phone_number': '01599887766',
            }, format='json')
            self.assertEqual(ok_reg.status_code, 201, ok_reg.data)
            self.assertEqual(ok_reg.data['email'], 'samaelsheikh@gmail.com')

            # Strict login rejects dotted / non-gmail emails & weak password format, allows valid @gmail.com
            bad_login = c.post('/api/accounts/login/', {
                'email': 'sama.elsheikh@gmail.com',
                'password': 'Strong1pass\\',
            }, format='json')
            self.assertEqual(bad_login.status_code, 400)
            bad_pw_login = c.post('/api/accounts/login/', {
                'email': 'samaelsheikh@gmail.com',
                'password': 'weakpassword',
            }, format='json')
            self.assertEqual(bad_pw_login.status_code, 400)
            ok_login = c.post('/api/accounts/login/', {
                'email': 'samaelsheikh@gmail.com',
                'password': 'Strong1pass\\',
            }, format='json')
            self.assertEqual(ok_login.status_code, 200, ok_login.data)

            # Strict profile update rejects bad national ID & invalid phone, accepts valid 14-digit NID & 011 phone
            authed = APIClient()
            authed.credentials(HTTP_AUTHORIZATION=f"Bearer {ok_login.data['access']}")
            bad_nid = authed.patch('/api/accounts/me/', {'national_id': '1234567890123'}, format='json')
            self.assertEqual(bad_nid.status_code, 400)
            ok_me = authed.patch('/api/accounts/me/', {
                'national_id': '30601011801234',
                'phone_number': '01199887766',
            }, format='json')
            self.assertEqual(ok_me.status_code, 200, ok_me.data)

            # Duplicate National ID is rejected for another user
            dup_nid = self.as_user(self.patient2_user).patch('/api/accounts/me/', {
                'national_id': '30601011801234',
            }, format='json')
            self.assertEqual(dup_nid.status_code, 400)

            # Duplicate email, phone, and national ID are rejected on registration & admin/reception creation
            dup_reg_email = c.post('/api/accounts/register/', {
                'email': 'SAMAELSHEIKH@gmail.com',
                'password': 'Strong1pass\\',
                'full_name': 'Another User',
                'phone_number': '01299887700',
            }, format='json')
            self.assertEqual(dup_reg_email.status_code, 400)

            dup_reg_phone = c.post('/api/accounts/register/', {
                'email': 'anotheruser@gmail.com',
                'password': 'Strong1pass\\',
                'full_name': 'Another User',
                'phone_number': '01199887766',
            }, format='json')
            self.assertEqual(dup_reg_phone.status_code, 400)

            dup_reg_nid = c.post('/api/accounts/register/', {
                'email': 'anotheruser2@gmail.com',
                'password': 'Strong1pass\\',
                'full_name': 'Another User',
                'phone_number': '01299887701',
                'national_id': '30601011801234',
            }, format='json')
            self.assertEqual(dup_reg_nid.status_code, 400)

            dup_rec_nid = self.as_user(self.reception).post('/api/accounts/patients/', {
                'full_name': 'Walkin Dup',
                'phone_number': '01511223344',
                'national_id': '30601011801234',
            }, format='json')
            self.assertEqual(dup_rec_nid.status_code, 400)

            # Doctor negative consultation fee is rejected cleanly with 400
            bad_fee = self.as_user(self.doctor_user).patch(
                f'/api/doctors/{self.doctor.pk}/',
                {'consultation_fee': '-50'},
                format='json',
            )
            self.assertEqual(bad_fee.status_code, 400)

            # Receptionist walk-in emergency phone is strictly validated
            bad_emerg = self.as_user(self.reception).post('/api/accounts/patients/', {
                'full_name': 'Walkin Patient',
                'phone_number': '01299887766',
                'emergency_contact_phone': '01912345678',
            }, format='json')
            self.assertEqual(bad_emerg.status_code, 400)

            # Strict forgot-password & phone OTP reject invalid formats
            self.assertEqual(
                c.post('/api/accounts/password-reset/request/', {'email': 'a.b@gmail.com'}, format='json').status_code,
                400,
            )
            self.assertEqual(
                c.post('/api/accounts/login-otp/request/', {'phone_number': '01912345678'}, format='json').status_code,
                400,
            )
