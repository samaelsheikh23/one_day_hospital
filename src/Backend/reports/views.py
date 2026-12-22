import datetime as dt

from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import DoctorProfile, User
from accounts.permissions import IsAdmin
from appointments.models import Appointment, AppointmentHistory, Payment
from appointments.serializers import AppointmentListSerializer
from appointments.views import BASE_QS
from core.utils import csv_response, date_range_bounds, day_bounds, local_today, month_range
from schedules.services import windows_for_date
from specialties.models import Specialty

STATUSES = [s.value for s in Appointment.Status]


def status_counts(qs):
    counts = dict(qs.order_by().values_list('status').annotate(n=Count('pk')))
    return {'total': sum(counts.values()), **{s: counts.get(s, 0) for s in STATUSES}}


def revenue(start, end):
    return Payment.objects.filter(status=Payment.Status.PAID, paid_at__gte=start, paid_at__lt=end).aggregate(
        total=Sum('amount'), n=Count('pk')
    )


# --------------------------------------------------------------------------
# dashboards (one endpoint, payload depends on the role)
# --------------------------------------------------------------------------


def admin_dashboard(request):
    today = local_today()
    t_start, t_end = day_bounds(today)
    first, last = month_range()
    m_start, m_end = date_range_bounds(first, last)
    patients = User.objects.filter(role=User.Role.PATIENT, deleted_at__isnull=True)
    rev = revenue(m_start, m_end)

    last7 = []
    for offset in range(6, -1, -1):
        day = today - dt.timedelta(days=offset)
        s, e = day_bounds(day)
        day_qs = Appointment.objects.filter(start_at__gte=s, start_at__lt=e)
        last7.append(
            {
                'date': day,
                'scheduled': day_qs.exclude(status=Appointment.Status.CANCELLED).count(),
                'completed': day_qs.filter(status=Appointment.Status.COMPLETED).count(),
            }
        )

    activity = AppointmentHistory.objects.select_related('appointment', 'changed_by').order_by(
        '-created_at', '-pk'
    )[:8]
    month_appts = Appointment.objects.filter(start_at__gte=m_start, start_at__lt=m_end)
    return {
        'role': 'admin',
        'stats': {
            'total_patients': patients.count(),
            'new_patients_this_month': patients.filter(
                date_joined__gte=m_start, date_joined__lt=m_end
            ).count(),
            'doctors': User.objects.filter(role=User.Role.DOCTOR, deleted_at__isnull=True).count(),
            'receptionists': User.objects.filter(
                role=User.Role.RECEPTIONIST, deleted_at__isnull=True
            ).count(),
            'admins': User.objects.filter(role=User.Role.ADMIN, deleted_at__isnull=True).count(),
            'appointments_this_month': month_appts.count(),
            'revenue_this_month': rev['total'] or 0,
            'payments_this_month': rev['n'],
        },
        'today': status_counts(Appointment.objects.filter(start_at__gte=t_start, start_at__lt=t_end)),
        'last_7_days': last7,
        'recent_activity': [
            {
                'action': h.action,
                'appointment': h.appointment.code,
                'note': h.note,
                'by': h.changed_by.display_name,
                'at': h.created_at,
            }
            for h in activity
        ],
    }


def receptionist_dashboard(request):
    today = local_today()
    t_start, t_end = day_bounds(today)
    today_qs = BASE_QS.filter(start_at__gte=t_start, start_at__lt=t_end)
    doctors = DoctorProfile.objects.filter(
        user__status=User.Status.ACTIVE,
        user__deleted_at__isnull=True,
        approval_status=DoctorProfile.Approval.APPROVED,
    )
    on_duty = sum(1 for d in doctors if windows_for_date(d, today))
    hourly = {}
    for a in today_qs.exclude(status=Appointment.Status.CANCELLED):
        hour = timezone.localtime(a.start_at).hour
        hourly[hour] = hourly.get(hour, 0) + 1
    arrivals = today_qs.filter(status=Appointment.Status.PENDING).order_by('start_at')[:8]
    return {
        'role': 'receptionist',
        'date': today,
        'today': status_counts(today_qs),
        'doctors_on_duty': on_duty,
        'hourly': [{'hour': h, 'appointments': hourly.get(h, 0)} for h in range(9, 17)],
        'next_arrivals': AppointmentListSerializer(arrivals, many=True, context={'request': request}).data,
    }


def doctor_dashboard(request):
    user = request.user
    today = local_today()
    t_start, t_end = day_bounds(today)
    mine = BASE_QS.filter(doctor_id=user.pk)
    today_qs = mine.filter(start_at__gte=t_start, start_at__lt=t_end).order_by('start_at')
    week_end = day_bounds(today + dt.timedelta(days=7))[0]
    now = timezone.now()
    return {
        'role': 'doctor',
        'date': today,
        'stats': {
            'today': today_qs.exclude(status=Appointment.Status.CANCELLED).count(),
            'remaining_today': today_qs.filter(
                status__in=Appointment.ACTIVE_STATUSES, start_at__gte=now
            ).count(),
            'next_7_days': mine.filter(
                status__in=Appointment.ACTIVE_STATUSES, start_at__gte=now, start_at__lt=week_end
            ).count(),
            'pending_requests': mine.filter(status=Appointment.Status.PENDING, start_at__gte=now).count(),
            **{f'{s}_total': mine.filter(status=s).count() for s in STATUSES},
            'total': mine.count(),
        },
        'today_appointments': AppointmentListSerializer(
            today_qs, many=True, context={'request': request}
        ).data,
    }


def patient_dashboard(request):
    mine = BASE_QS.filter(patient_id=request.user.pk)
    now = timezone.now()
    upcoming = mine.filter(status__in=Appointment.ACTIVE_STATUSES, start_at__gte=now).order_by('start_at')
    nxt = upcoming.first()
    return {
        'role': 'patient',
        'next_appointment': AppointmentListSerializer(nxt, context={'request': request}).data
        if nxt
        else None,
        'stats': {
            'upcoming': upcoming.count(),
            'completed': mine.filter(status=Appointment.Status.COMPLETED).count(),
            'cancelled': mine.filter(status=Appointment.Status.CANCELLED).count(),
            'total': mine.count(),
        },
    }


class DashboardView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        builder = {
            User.Role.ADMIN: admin_dashboard,
            User.Role.RECEPTIONIST: receptionist_dashboard,
            User.Role.DOCTOR: doctor_dashboard,
            User.Role.PATIENT: patient_dashboard,
        }[request.user.role]
        return Response(builder(request))


# --------------------------------------------------------------------------
# reports (admin)
# --------------------------------------------------------------------------


def _report_specialties(start, end):
    rows = []
    for s in Specialty.objects.order_by('sort_order', 'name'):
        a = Appointment.objects.filter(doctor__specialty=s, start_at__gte=start, start_at__lt=end)
        c = status_counts(a)
        rev = (
            Payment.objects.filter(appointment__in=a, status=Payment.Status.PAID).aggregate(t=Sum('amount'))[
                't'
            ]
            or 0
        )
        rows.append([s.name, c['total'], c['completed'], c['cancelled'], rev])
    return (
        ['Specialty', 'Appointments', 'Completed', 'Cancelled', 'Revenue (EGP)'],
        rows,
        {'specialties': Specialty.objects.count()},
    )


def _report_doctors(start, end):
    rows = []
    for d in (
        DoctorProfile.objects.filter(user__deleted_at__isnull=True)
        .select_related('user', 'specialty')
        .order_by('user__first_name')
    ):
        a = Appointment.objects.filter(doctor=d, start_at__gte=start, start_at__lt=end)
        c = status_counts(a)
        rev = (
            Payment.objects.filter(appointment__in=a, status=Payment.Status.PAID).aggregate(t=Sum('amount'))[
                't'
            ]
            or 0
        )
        rows.append(
            [
                d.user.display_id,
                d.user.display_name,
                d.specialty.name,
                d.consultation_fee,
                c['total'],
                c['completed'],
                c['cancelled'],
                rev,
            ]
        )
    return (
        [
            'Doctor ID',
            'Doctor',
            'Specialty',
            'Fee (EGP)',
            'Appointments',
            'Completed',
            'Cancelled',
            'Revenue (EGP)',
        ],
        rows,
        {'doctors': len(rows)},
    )


def _report_patients(start, end):
    patients = User.objects.filter(role=User.Role.PATIENT, deleted_at__isnull=True)
    new = (
        patients.filter(date_joined__gte=start, date_joined__lt=end)
        .annotate(visits=Count('patient_profile__appointments'))
        .order_by('-date_joined')
    )
    rows = [
        [
            u.display_id,
            u.display_name,
            u.phone_number or '',
            u.email,
            u.visits,
            timezone.localtime(u.date_joined).strftime('%Y-%m-%d'),
        ]
        for u in new
    ]
    return (
        ['Patient ID', 'Name', 'Phone', 'Email', 'Visits', 'Registered'],
        rows,
        {'registered_patients': patients.count(), 'new_in_period': len(rows)},
    )


def _report_payments(start, end):
    pays = (
        Payment.objects.filter(paid_at__gte=start, paid_at__lt=end)
        .select_related('appointment__patient__user', 'appointment__doctor__user', 'received_by')
        .order_by('-paid_at')
    )
    rows = [
        [
            p.receipt_number,
            p.appointment.code,
            p.appointment.patient.user.display_name,
            p.appointment.doctor.user.display_name,
            p.amount,
            p.method,
            p.status,
            p.received_by.display_name,
            timezone.localtime(p.paid_at).strftime('%Y-%m-%d %H:%M'),
        ]
        for p in pays
    ]
    agg = pays.filter(status=Payment.Status.PAID).aggregate(t=Sum('amount'), n=Count('pk'))
    return (
        [
            'Receipt',
            'Appointment',
            'Patient',
            'Doctor',
            'Amount (EGP)',
            'Method',
            'Status',
            'Received by',
            'Paid at',
        ],
        rows,
        {'revenue_received': agg['t'] or 0, 'payments_count': agg['n']},
    )


def _report_appointments(start, end):
    qs = (
        Appointment.objects.filter(start_at__gte=start, start_at__lt=end)
        .select_related('patient__user', 'doctor__user', 'doctor__specialty')
        .order_by('start_at')
    )
    rows = [
        [
            a.code,
            a.patient.user.display_name,
            a.doctor.user.display_name,
            a.doctor.specialty.name,
            timezone.localtime(a.start_at).strftime('%Y-%m-%d %H:%M'),
            a.status,
        ]
        for a in qs
    ]
    return (['Appointment', 'Patient', 'Doctor', 'Specialty', 'Start', 'Status'], rows, status_counts(qs))


REPORTS = {
    'specialties': _report_specialties,
    'doctors': _report_doctors,
    'patients': _report_patients,
    'payments': _report_payments,
    'appointments': _report_appointments,
}


def build_report(kind, month):
    if kind not in REPORTS:
        raise NotFound('Unknown report.')
    first, last = month_range(month)
    start, end = date_range_bounds(first, last)
    columns, rows, totals = REPORTS[kind](start, end)
    return {
        'kind': kind,
        'period': {'from': first, 'to': last},
        'totals': totals,
        'columns': columns,
        'rows': rows,
    }, first


class ReportView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request, kind):
        data, _ = build_report(kind, request.query_params.get('month'))
        return Response(data)


class ReportExportView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request, kind):
        data, first = build_report(kind, request.query_params.get('month'))
        return csv_response(f'{kind}-{first.strftime("%Y-%m")}.csv', data['columns'], data['rows'])
