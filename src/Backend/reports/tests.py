from core.testing import BaseAPITestCase


class DashboardAndReportTests(BaseAPITestCase):
    def setUp(self):
        a = self.book(self.patient_user, self.slot(hour=10)).data['id']
        self.book(self.patient2_user, self.slot(hour=11))
        self.as_user(self.reception).post(f'/api/appointments/{a}/confirm/', {}, format='json')

    def test_every_role_gets_its_dashboard(self):
        expect = {
            'admin': self.admin,
            'receptionist': self.reception,
            'doctor': self.doctor_user,
            'patient': self.patient_user,
        }
        for role, user in expect.items():
            r = self.as_user(user).get('/api/dashboard/')
            self.assertEqual(r.status_code, 200, (role, r.data))
            self.assertEqual(r.data['role'], role)

    def test_admin_dashboard_numbers(self):
        d = self.as_user(self.admin).get('/api/dashboard/').data
        self.assertEqual(d['stats']['total_patients'], 2)
        self.assertEqual(d['stats']['doctors'], 1)
        self.assertEqual(len(d['last_7_days']), 7)
        self.assertGreaterEqual(len(d['recent_activity']), 3)

    def test_patient_dashboard_shows_next_appointment(self):
        d = self.as_user(self.patient_user).get('/api/dashboard/').data
        self.assertEqual(d['stats']['upcoming'], 1)
        self.assertEqual(d['next_appointment']['status'], 'confirmed')

    def test_reports_are_admin_only_with_csv_export(self):
        c = self.as_user(self.admin)
        for kind in ('appointments', 'doctors', 'patients', 'payments', 'specialties'):
            r = c.get(f'/api/reports/{kind}/')
            self.assertEqual(r.status_code, 200, (kind, r.data))
            self.assertIn('columns', r.data)
            csv = c.get(f'/api/reports/{kind}/export/')
            self.assertEqual(csv['Content-Type'].split(';')[0], 'text/csv')
        self.assertEqual(c.get('/api/reports/nope/').status_code, 404)
        self.assertEqual(c.get('/api/reports/doctors/?month=2026-13').status_code, 400)
        for user in (self.reception, self.doctor_user, self.patient_user):
            self.assertEqual(self.as_user(user).get('/api/reports/doctors/').status_code, 403)

    def test_payment_report_counts_only_received_money(self):
        from django.utils import timezone

        month = timezone.localdate().strftime('%Y-%m')
        r = self.as_user(self.admin).get(f'/api/reports/payments/?month={month}').data
        self.assertEqual(float(r['totals']['revenue_received']), 250.0)
        self.assertEqual(r['totals']['payments_count'], 1)
        doctors = self.as_user(self.admin).get('/api/reports/doctors/').data
        self.assertEqual(doctors['rows'][0][4], 2)
