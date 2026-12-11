"""End-to-end API tests: real HTTP requests through the DRF layer (JWT auth, permissions, status codes)."""
from datetime import datetime, time as dt_time, timezone as dt_timezone
from decimal import Decimal
from unittest.mock import patch

from rest_framework.test import APIClient, APITestCase

from accounts.models import DoctorProfile, User
from appointments.models import Appointment
from schedules import services as schedule_services
from specialties.models import Specialty

UTC = dt_timezone.utc
NOW = datetime(2030, 3, 1, 8, 0, tzinfo=UTC)  # the frozen "now": a Friday
MONDAY = "2030-03-04"
PASSWORD = "S3cure-pass-123"
PROFILE = {
    "date_of_birth": "1995-06-15",
    "gender": "female",
    "address": "12 Nile St",
    "emergency_contact_name": "Sam Smith",
    "emergency_contact_phone": "01000000000",
    "allergies": "Penicillin",
}
WEEK = {
    "slot_duration_minutes": 30,
    "windows": [{"weekday": 1, "start_time": "09:00", "end_time": "12:00"}],
}


def iso(hour, minute=0, day=MONDAY):
    return f"{day}T{hour:02d}:{minute:02d}:00Z"


class ApiTestCase(APITestCase):
    def setUp(self):
        patcher = patch("appointments.clock.now", return_value=NOW)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.specialty = Specialty.objects.create(name="Cardiology")
        self.admin = self._user("boss", User.Role.ADMIN, first_name="Ada", last_name="Admin")
        self.receptionist = self._user("frontdesk", User.Role.RECEPTIONIST, first_name="Rania", last_name="Reception")
        self.doctor = self._doctor("drhouse", "Gregory", "House")

    @staticmethod
    def _user(username, role, **extra):
        return User.objects.create_user(
            username=username, email=f"{username}@example.test", password=PASSWORD, role=role, **extra
        )

    def _doctor(self, username, first_name, last_name):
        profile = DoctorProfile.objects.create(
            user=self._user(username, User.Role.DOCTOR, first_name=first_name, last_name=last_name),
            specialty=self.specialty,
            license_number=f"LIC-{username}",
            bio="Diagnostician",
            consultation_fee=Decimal("200.00"),
            slot_duration_minutes=30,
            approval_status=DoctorProfile.ApprovalStatus.APPROVED,
            is_accepting_appointments=True,
        )
        schedule_services.replace_weekly_schedule(
            profile, slot_duration_minutes=30, windows=[{"weekday": 1, "start_time": dt_time(9, 0), "end_time": dt_time(12, 0)}]
        )
        return profile

    def register(self, username, role="patient"):
        response = self.client.post(
            "/api/accounts/register/",
            {"username": username, "email": f"{username}@example.test", "password": PASSWORD, "role": role},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()

    def login(self, username):
        response = self.client.post("/api/token/", {"username": username, "password": PASSWORD}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        tokens = response.json()
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        return client, tokens

    def patient(self, username, complete=True):
        self.register(username)
        client, tokens = self.login(username)
        if complete:
            self.complete_profile(client)
        return client, tokens

    def complete_profile(self, client, **overrides):
        response = client.put("/api/accounts/me/profile/", {**PROFILE, **overrides}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def book(self, client, hour=9, minute=0, **extra):
        return client.post(
            "/api/appointments/", {"doctor": self.doctor.user_id, "start_at": iso(hour, minute), **extra}, format="json"
        )

    @staticmethod
    def code(response):
        return response.json()["code"]

    @staticmethod
    def outcome(response):
        return response.status_code, response.json()["code"]


# ===========================================================================
# Authentication & profile
# ===========================================================================
class AuthAndProfileTests(ApiTestCase):
    def test_register_login_and_complete_profile(self):
        created = self.register("alice")
        self.assertEqual((created["role"], created["id"]), ("patient", User.objects.get(username="alice").pk))

        client, tokens = self.login("alice")
        self.assertEqual(set(tokens), {"access", "refresh"})

        me = client.get("/api/accounts/me/").json()
        self.assertEqual((me["role"], me["profile_completed"], me["profile"]), ("patient", False, None))

        invalid = client.put("/api/accounts/me/profile/", {"gender": "x", "date_of_birth": "not-a-date"}, format="json")
        self.assertEqual(self.outcome(invalid), (400, "VALIDATION_ERROR"))
        self.assertIn("gender", invalid.json()["errors"])

        self.assertEqual(self.complete_profile(client)["allergies"], "Penicillin")
        me = client.get("/api/accounts/me/").json()
        self.assertEqual((me["profile_completed"], me["profile"]["allergies"]), (True, "Penicillin"))

        updated = self.complete_profile(client, address="45 New St")  # profiles stay editable afterwards
        self.assertEqual(updated["address"], "45 New St")

    def test_registration_rules(self):
        weak = self.client.post(
            "/api/accounts/register/", {"username": "x", "email": "x@example.test", "password": "12345678"}, format="json"
        )
        self.assertEqual(weak.status_code, 400)  # entirely numeric: rejected by Django's password validators
        duplicate = self.client.post(
            "/api/accounts/register/", {"username": "y", "email": self.admin.email, "password": PASSWORD}, format="json"
        )
        self.assertEqual(duplicate.status_code, 400)
        staff = self.client.post(
            "/api/accounts/register/",
            {"username": "z", "email": "z@example.test", "password": PASSWORD, "role": "admin"},
            format="json",
        )
        self.assertEqual(staff.status_code, 400)  # staff roles cannot self-register

    def test_refresh_rotation_blacklist_and_logout(self):
        _, tokens = self.patient("bob")

        rotated = self.client.post("/api/token/refresh/", {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(rotated.status_code, 200, rotated.content)
        new_refresh = rotated.json()["refresh"]

        reused = self.client.post("/api/token/refresh/", {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(self.outcome(reused), (401, "INVALID_TOKEN"))  # the old refresh token was blacklisted

        logout = self.client.post("/api/token/blacklist/", {"refresh": new_refresh}, format="json")
        self.assertEqual(logout.status_code, 200)
        after_logout = self.client.post("/api/token/refresh/", {"refresh": new_refresh}, format="json")
        self.assertEqual(self.outcome(after_logout), (401, "INVALID_TOKEN"))

    def test_anonymous_and_invalid_tokens(self):
        anonymous = self.client.get("/api/appointments/")
        self.assertEqual(self.outcome(anonymous), (401, "NOT_AUTHENTICATED"))
        self.client.credentials(HTTP_AUTHORIZATION="Bearer not-a-token")
        garbage = self.client.get("/api/appointments/")
        self.assertEqual(self.outcome(garbage), (401, "INVALID_TOKEN"))


# ===========================================================================
# Patient: browse, book, reschedule, cancel
# ===========================================================================
class PatientBookingTests(ApiTestCase):
    def test_browse_book_reschedule_cancel(self):
        alice, _ = self.patient("alice")
        bob, _ = self.patient("bob")
        doctor_id = self.doctor.user_id

        specialties = alice.get("/api/specialties/").json()["results"]
        self.assertEqual([s["name"] for s in specialties], ["Cardiology"])

        doctors = alice.get(f"/api/doctors/?specialty={self.specialty.id}").json()["results"]
        self.assertEqual([d["id"] for d in doctors], [doctor_id])
        self.assertEqual((doctors[0]["full_name"], doctors[0]["next_available_at"]), ("Gregory House", "2030-03-04T09:00:00Z"))
        self.assertIsNone(doctors[0]["slots"])

        with_day = alice.get(f"/api/doctors/?specialty={self.specialty.id}&date={MONDAY}").json()["results"][0]
        self.assertEqual(len(with_day["slots"]), 6)
        self.assertTrue(all(slot["status"] == "available" for slot in with_day["slots"]))

        booked = self.book(alice, 9, reason_for_visit="Chest pain")
        self.assertEqual(booked.status_code, 201, booked.content)
        appointment = booked.json()
        self.assertEqual(
            (appointment["status"], appointment["start_at"], appointment["end_at"]),
            ("pending", "2030-03-04T09:00:00Z", "2030-03-04T09:30:00Z"),
        )
        self.assertEqual((appointment["doctor"]["full_name"], appointment["payment"]), ("Gregory House", None))
        self.assertEqual(appointment["allowed_actions"], ["reschedule", "cancel"])

        clash = self.book(bob, 9)
        self.assertEqual(self.outcome(clash), (409, "SLOT_ALREADY_BOOKED"))

        availability = alice.get(f"/api/doctors/{doctor_id}/availability/?date={MONDAY}").json()
        self.assertEqual([slot["status"] for slot in availability["slots"]], ["booked"] + ["available"] * 5)

        self.assertEqual(alice.get("/api/appointments/").json()["count"], 1)  # "my appointments"
        self.assertEqual(bob.get("/api/appointments/").json()["count"], 0)

        moved = alice.post(f"/api/appointments/{appointment['id']}/reschedule/", {"new_start_at": iso(10)}, format="json")
        self.assertEqual(moved.status_code, 200, moved.content)
        self.assertEqual(moved.json()["start_at"], "2030-03-04T10:00:00Z")
        self.assertEqual(self.book(bob, 9).status_code, 201)  # the old slot is free again

        into_taken = alice.post(f"/api/appointments/{appointment['id']}/reschedule/", {"new_start_at": iso(9)}, format="json")
        self.assertEqual(self.outcome(into_taken), (409, "SLOT_ALREADY_BOOKED"))
        unchanged = alice.get(f"/api/appointments/{appointment['id']}/").json()
        self.assertEqual(unchanged["start_at"], "2030-03-04T10:00:00Z")

        cancelled = alice.post(f"/api/appointments/{appointment['id']}/cancel/", {}, format="json")
        self.assertEqual(cancelled.status_code, 200, cancelled.content)
        self.assertEqual((cancelled.json()["status"], cancelled.json()["allowed_actions"]), ("cancelled", []))

    def test_booking_rules_are_reported_with_stable_codes(self):
        alice, _ = self.patient("alice")
        doctor_id = self.doctor.user_id

        def attempt(start_at, doctor=doctor_id):
            return self.outcome(alice.post("/api/appointments/", {"doctor": doctor, "start_at": start_at}, format="json"))

        self.assertEqual(attempt(iso(9, 10)), (422, "SLOT_NOT_AVAILABLE"))  # not on the doctor's grid
        self.assertEqual(attempt(iso(13)), (422, "SLOT_NOT_AVAILABLE"))  # outside working hours
        self.assertEqual(attempt(iso(9, day="2030-03-05")), (422, "SLOT_NOT_AVAILABLE"))  # Tuesday: no weekly row
        self.assertEqual(attempt(iso(9, day="2030-05-06")), (422, "BOOKING_TOO_FAR_AHEAD"))  # 66 days ahead
        self.assertEqual(attempt(iso(9), doctor=999_999), (404, "DOCTOR_NOT_FOUND"))
        self.assertEqual(attempt("yesterday"), (400, "VALIDATION_ERROR"))

        with patch("appointments.clock.now", return_value=datetime(2030, 3, 4, 8, 0, tzinfo=UTC)):
            self.assertEqual(attempt(iso(9)), (422, "BOOKING_TOO_SOON"))  # only 1 hour ahead

    def test_incomplete_profile_blocks_booking(self):
        self.register("carol")
        carol, _ = self.login("carol")
        self.assertEqual(self.outcome(self.book(carol)), (403, "PROFILE_INCOMPLETE"))

    def test_patient_cutoff(self):
        alice, _ = self.patient("alice")
        appointment_id = self.book(alice, 9).json()["id"]

        with patch("appointments.clock.now", return_value=datetime(2030, 3, 4, 8, 0, tzinfo=UTC)):  # 1 hour before
            move = alice.post(f"/api/appointments/{appointment_id}/reschedule/", {"new_start_at": iso(11)}, format="json")
            cancel = alice.post(f"/api/appointments/{appointment_id}/cancel/", {}, format="json")
            detail = alice.get(f"/api/appointments/{appointment_id}/").json()

        self.assertEqual(self.outcome(move), (409, "CANCELLATION_CUTOFF_PASSED"))
        self.assertEqual(self.outcome(cancel), (409, "CANCELLATION_CUTOFF_PASSED"))
        self.assertEqual(detail["allowed_actions"], [])

    def test_patient_cannot_touch_other_patients_appointments(self):
        alice, _ = self.patient("alice")
        bob, _ = self.patient("bob")
        bobs_id = self.book(bob, 9).json()["id"]

        self.assertEqual(alice.get(f"/api/appointments/{bobs_id}/").status_code, 404)
        self.assertEqual(alice.get(f"/api/appointments/{bobs_id}/history/").status_code, 404)
        self.assertEqual(alice.post(f"/api/appointments/{bobs_id}/cancel/", {}, format="json").status_code, 404)

    def test_patient_cannot_take_payment(self):
        alice, _ = self.patient("alice")
        appointment_id = self.book(alice, 9).json()["id"]
        confirm = alice.post(f"/api/appointments/{appointment_id}/confirm/", {"amount": "200"}, format="json")
        self.assertEqual(self.outcome(confirm), (403, "PERMISSION_DENIED"))


# ===========================================================================
# Receptionist: master schedule, walk-in / phone booking, offline payment
# ===========================================================================
class FrontDeskTests(ApiTestCase):
    def test_walk_in_booking_payment_and_confirmation(self):
        receptionist, _ = self.login("frontdesk")
        doctor_id = self.doctor.user_id

        created = receptionist.post(
            "/api/reception/patients/",
            {"email": "walkin@example.test", "first_name": "Walker", "last_name": "In", "phone_number": "01001234567"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        walk_in_id = created.json()["id"]
        found = receptionist.get("/api/reception/patients/?search=0100").json()["results"]
        self.assertEqual([p["id"] for p in found], [walk_in_id])

        no_patient = self.book(receptionist, 9)
        self.assertEqual(self.outcome(no_patient), (400, "VALIDATION_ERROR"))

        booked = self.book(receptionist, 9, patient=walk_in_id)
        self.assertEqual(booked.status_code, 201, booked.content)
        appointment = booked.json()
        self.assertEqual((appointment["channel"], appointment["patient"]["full_name"]), ("walk_in", "Walker In"))
        appointment_id = appointment["id"]

        self.assertEqual(receptionist.get(f"/api/appointments/?date={MONDAY}").json()["count"], 1)  # master schedule
        alice, _ = self.patient("alice")
        self.assertEqual(alice.get(f"/api/reception/patients/").status_code, 403)  # patients are not front desk

        confirmed = receptionist.post(
            f"/api/appointments/{appointment_id}/confirm/", {"amount": "250.00", "method": "card", "notes": "Paid at the desk"}, format="json"
        )
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        body = confirmed.json()
        self.assertEqual(body["status"], "confirmed")
        self.assertEqual(
            (body["payment"]["amount"], body["payment"]["method"], body["payment"]["status"]), ("250.00", "card", "paid")
        )
        self.assertEqual(body["allowed_actions"], ["complete", "cancel"])

        again = receptionist.post(f"/api/appointments/{appointment_id}/confirm/", {}, format="json")
        self.assertEqual(self.outcome(again), (409, "INVALID_STATUS_TRANSITION"))

        completed = receptionist.post(f"/api/appointments/{appointment_id}/complete/", {}, format="json")
        self.assertEqual(completed.json()["status"], "completed")
        history = receptionist.get(f"/api/appointments/{appointment_id}/history/").json()
        self.assertEqual([entry["action"] for entry in history], ["booked", "confirmed", "completed"])
        self.assertEqual(history[1]["changed_by_name"], "Rania Reception")

    def test_default_amount_and_refund_on_clinic_cancellation(self):
        receptionist, _ = self.login("frontdesk")
        alice, _ = self.patient("alice")
        appointment_id = self.book(alice, 9).json()["id"]

        bad_method = receptionist.post(f"/api/appointments/{appointment_id}/confirm/", {"method": "bitcoin"}, format="json")
        self.assertEqual(self.outcome(bad_method), (400, "VALIDATION_ERROR"))

        confirmed = receptionist.post(f"/api/appointments/{appointment_id}/confirm/", {}, format="json")
        self.assertEqual(confirmed.json()["payment"]["amount"], "200.00")  # the doctor's consultation fee

        cancelled = receptionist.post(
            f"/api/appointments/{appointment_id}/cancel/", {"reason": "clinic_request"}, format="json"
        )
        self.assertEqual((cancelled.json()["status"], cancelled.json()["payment"]["status"]), ("cancelled", "refunded"))


# ===========================================================================
# Doctor: own schedule view, own working hours
# ===========================================================================
class DoctorTests(ApiTestCase):
    def test_doctor_sees_own_appointments_with_patient_medical_info(self):
        alice, _ = self.patient("alice")
        bob, _ = self.patient("bob")
        self.book(alice, 9)
        self.book(alice, 10)
        other = self._doctor("drwilson", "James", "Wilson")
        bobs_id = bob.post("/api/appointments/", {"doctor": other.user_id, "start_at": iso(9)}, format="json").json()["id"]

        doctor, _ = self.login("drhouse")
        mine = doctor.get(f"/api/appointments/?date={MONDAY}").json()
        self.assertEqual(mine["count"], 2)
        first = mine["results"][-1]  # newest first: the last one is the 09:00 booking
        self.assertEqual((first["patient"]["full_name"], first["patient"]["allergies"]), ("alice", "Penicillin"))
        self.assertIsInstance(first["patient"]["age"], int)
        self.assertEqual(first["allowed_actions"], ["cancel"])

        self.assertEqual(doctor.get(f"/api/appointments/{bobs_id}/").status_code, 404)  # another doctor's patient

    def test_doctor_manages_schedule_without_orphaning_bookings(self):
        alice, _ = self.patient("alice")
        booked_id = self.book(alice, 9).json()["id"]
        doctor, _ = self.login("drhouse")
        doctor_id = self.doctor.user_id

        current = doctor.get("/api/doctors/me/schedule/").json()
        self.assertEqual(
            (current["slot_duration_minutes"], current["windows"]), (30, [{"weekday": 1, "start_time": "09:00:00", "end_time": "12:00:00"}])
        )

        overlapping = doctor.put(
            "/api/doctors/me/schedule/",
            {"slot_duration_minutes": 30, "windows": [{"weekday": 1, "start_time": "09:00", "end_time": "11:00"}, {"weekday": 1, "start_time": "10:30", "end_time": "12:00"}]},
            format="json",
        )
        self.assertEqual(self.outcome(overlapping), (400, "VALIDATION_ERROR"))

        removing = doctor.put(
            "/api/doctors/me/schedule/",
            {"slot_duration_minutes": 30, "windows": [{"weekday": 2, "start_time": "09:00", "end_time": "12:00"}]},
            format="json",
        )
        self.assertEqual(self.outcome(removing), (409, "SCHEDULE_CONFLICTS_WITH_BOOKINGS"))
        self.assertEqual(removing.json()["appointment_ids"], [booked_id])
        self.assertEqual(doctor.get("/api/doctors/me/schedule/").json()["windows"][0]["weekday"], 1)  # unchanged

        extended = doctor.put(
            "/api/doctors/me/schedule/",
            {"slot_duration_minutes": 30, "windows": [{"weekday": 1, "start_time": "08:00", "end_time": "13:00"}, {"weekday": 2, "start_time": "09:00", "end_time": "12:00"}]},
            format="json",
        )
        self.assertEqual(extended.status_code, 200, extended.content)
        slots = doctor.get(f"/api/doctors/{doctor_id}/availability/?date={MONDAY}").json()["slots"]
        self.assertEqual((len(slots), slots[2]["start_at"], slots[2]["status"]), (10, "2030-03-04T09:00:00Z", "booked"))

        busy_day = doctor.post("/api/doctors/me/schedule/overrides/", {"date": MONDAY, "kind": "day_off", "reason": "Conference"}, format="json")
        self.assertEqual(self.outcome(busy_day), (409, "SCHEDULE_CONFLICTS_WITH_BOOKINGS"))
        free_day = doctor.post("/api/doctors/me/schedule/overrides/", {"date": "2030-03-11", "kind": "day_off"}, format="json")
        self.assertEqual(free_day.status_code, 201, free_day.content)
        next_monday = f"/api/doctors/{doctor_id}/availability/?date=2030-03-11"
        self.assertEqual(doctor.get(next_monday).json()["slots"], [])

        self.assertEqual(doctor.delete(f"/api/doctors/me/schedule/overrides/{free_day.json()['id']}/").status_code, 204)
        # Monday hours were extended to 08:00-13:00 above: ten 30-minute slots, none booked
        self.assertEqual(len(doctor.get(next_monday).json()["slots"]), 10)

    def test_doctor_completes_but_never_takes_payment(self):
        alice, _ = self.patient("alice")
        appointment_id = self.book(alice, 9).json()["id"]

        doctor, _ = self.login("drhouse")
        forbidden = doctor.post(f"/api/appointments/{appointment_id}/confirm/", {}, format="json")
        self.assertEqual(self.outcome(forbidden), (403, "PERMISSION_DENIED"))

        receptionist, _ = self.login("frontdesk")
        self.assertEqual(receptionist.post(f"/api/appointments/{appointment_id}/confirm/", {}, format="json").status_code, 200)
        completed = doctor.post(f"/api/appointments/{appointment_id}/complete/", {}, format="json")
        self.assertEqual(completed.json()["status"], "completed")


# ===========================================================================
# Admin: users, doctor approval, specialties, settings
# ===========================================================================
class AdminTests(ApiTestCase):
    def test_self_registered_doctor_is_hidden_until_approved(self):
        self.register("drnew", role="doctor")
        drnew, _ = self.login("drnew")
        new_id = User.objects.get(username="drnew").pk
        saved = drnew.put(
            "/api/accounts/me/profile/",
            {"specialty": self.specialty.id, "license_number": "LIC-77", "bio": "Surgeon", "consultation_fee": "300.00", "slot_duration_minutes": 30},
            format="json",
        )
        self.assertEqual((saved.status_code, saved.json()["approval_status"]), (200, "pending"))
        self.assertEqual(drnew.put("/api/doctors/me/schedule/", WEEK, format="json").status_code, 200)
        me = drnew.get("/api/accounts/me/").json()
        self.assertEqual((me["role"], me["profile_completed"]), ("doctor", True))

        alice, _ = self.patient("alice")
        listed = alice.get(f"/api/doctors/?specialty={self.specialty.id}").json()["results"]
        self.assertEqual([d["id"] for d in listed], [self.doctor.user_id])  # pending doctor not listed
        attempt = alice.post("/api/appointments/", {"doctor": new_id, "start_at": iso(9)}, format="json")
        self.assertEqual(self.outcome(attempt), (422, "DOCTOR_NOT_BOOKABLE"))
        self.assertEqual(alice.get("/api/admin/doctors/").status_code, 403)

        admin, _ = self.login("boss")
        self.assertEqual(admin.get("/api/admin/doctors/").status_code, 200)
        approved = admin.post(f"/api/admin/doctors/{new_id}/approval/", {"decision": "approve"}, format="json")
        self.assertEqual((approved.status_code, approved.json()["approval_status"]), (200, "approved"))

        listed = alice.get(f"/api/doctors/?specialty={self.specialty.id}").json()["results"]
        self.assertEqual(sorted(d["id"] for d in listed), sorted([self.doctor.user_id, new_id]))
        self.assertEqual(alice.post("/api/appointments/", {"doctor": new_id, "start_at": iso(9)}, format="json").status_code, 201)

    def test_approving_an_incomplete_doctor_is_refused(self):
        self.register("drthin", role="doctor")
        drthin, _ = self.login("drthin")
        drthin.put("/api/accounts/me/profile/", {"specialty": self.specialty.id, "license_number": "LIC-1", "bio": "..." , "consultation_fee": "100"}, format="json")  # no weekly window
        thin_id = User.objects.get(username="drthin").pk
        admin, _ = self.login("boss")
        approve = admin.post(f"/api/admin/doctors/{thin_id}/approval/", {"decision": "approve"}, format="json")
        self.assertEqual(self.outcome(approve), (422, "DOCTOR_PROFILE_INCOMPLETE"))

    def test_system_settings_change_booking_rules(self):
        admin, _ = self.login("boss")
        alice, _ = self.patient("alice")

        before = admin.get("/api/admin/settings/").json()
        self.assertEqual(before["booking.min_lead_hours"]["value"], 2)
        changed = admin.put("/api/admin/settings/", {"booking.min_lead_hours": 4, "clinic.name": "City Clinic"}, format="json")
        self.assertEqual(changed.status_code, 200, changed.content)
        self.assertEqual(changed.json()["booking.min_lead_hours"]["value"], 4)

        with patch("appointments.clock.now", return_value=datetime(2030, 3, 4, 7, 0, tzinfo=UTC)):
            too_soon = self.book(alice, 10)  # 3 hours ahead: no longer enough
        self.assertEqual(self.outcome(too_soon), (422, "BOOKING_TOO_SOON"))

        invalid = admin.put("/api/admin/settings/", {"clinic.timezone": "Mars/Olympus"}, format="json")
        self.assertEqual(self.outcome(invalid), (400, "VALIDATION_ERROR"))
        self.assertEqual(admin.put("/api/admin/settings/", {"hack.everything": True}, format="json").status_code, 400)
        self.assertEqual(alice.put("/api/admin/settings/", {"clinic.name": "X"}, format="json").status_code, 403)

    def test_user_and_specialty_management(self):
        admin, _ = self.login("boss")
        alice, _ = self.patient("alice")

        created = admin.post(
            "/api/admin/users/",
            {"username": "rec2", "email": "rec2@example.test", "password": PASSWORD, "role": "receptionist"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        new_user_id = created.json()["id"]
        deactivated = admin.patch(f"/api/admin/users/{new_user_id}/", {"is_active": False}, format="json")
        self.assertEqual((deactivated.status_code, deactivated.json()["is_active"]), (200, False))
        login = self.client.post("/api/token/", {"username": "rec2", "password": PASSWORD}, format="json")
        self.assertEqual(login.status_code, 401)  # deactivated accounts cannot log in

        booked = self.book(alice, 9).json()["id"]
        alice_id = User.objects.get(username="alice").pk
        delete = admin.delete(f"/api/admin/users/{alice_id}/")
        self.assertEqual(self.outcome(delete), (409, "USER_HAS_RECORDS"))  # keep the history: deactivate instead
        self.assertTrue(Appointment.objects.filter(pk=booked).exists())

        self.assertEqual(admin.delete(f"/api/admin/users/{new_user_id}/").status_code, 204)
        self.assertEqual(admin.post("/api/specialties/", {"name": "Dermatology"}, format="json").status_code, 201)
        self.assertEqual(alice.post("/api/specialties/", {"name": "Nope"}, format="json").status_code, 403)
        in_use = admin.delete(f"/api/specialties/{self.specialty.id}/")
        self.assertEqual(self.outcome(in_use), (409, "SPECIALTY_IN_USE"))
