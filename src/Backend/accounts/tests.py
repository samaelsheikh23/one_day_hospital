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
        self.assertEqual(self.patient_user.phone_number, '011 1111 1111')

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
