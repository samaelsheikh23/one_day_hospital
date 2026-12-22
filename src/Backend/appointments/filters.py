import re

from django.db.models import Q, Value
from django.db.models.functions import Concat, Replace
from django.utils import timezone

from core.utils import date_range_bounds, day_bounds, month_range, parse_date

from .models import Appointment


def search(qs, q, *, receipts=False):
    q = (q or '').strip()
    if not q:
        return qs
    qs = qs.annotate(
        _patient_name=Concat('patient__user__first_name', Value(' '), 'patient__user__last_name'),
        _phone=Replace('patient__user__phone_number', Value(' '), Value('')),
    )
    cond = (
        Q(_patient_name__icontains=q)
        | Q(patient__user__email__icontains=q)
        | Q(patient__user__phone_number__icontains=q)
    )
    digits = re.sub(r'\D', '', q)
    if len(digits) >= 4:
        cond |= Q(_phone__icontains=digits)
    if m := re.fullmatch(r'#?(\d{1,9})', q):
        cond |= Q(patient_id=int(m.group(1)))
    if m := re.fullmatch(r'APT-(\d+)', q, re.IGNORECASE):
        cond |= Q(pk=int(m.group(1)))
    if receipts and (m := re.fullmatch(r'REC-\d{4}-(\d+)', q, re.IGNORECASE)):
        cond |= Q(payment__pk=int(m.group(1)))
    return qs.filter(cond)


def apply_filters(qs, params, *, skip_status=False, receipts=False):
    if not skip_status and params.get('status'):
        qs = qs.filter(status__in=[s for s in params['status'].split(',') if s])
    if params.get('doctor'):
        qs = qs.filter(doctor_id=params['doctor'])
    if params.get('specialty'):
        qs = qs.filter(doctor__specialty_id=params['specialty'])
    if params.get('patient'):
        qs = qs.filter(patient_id=params['patient'])
    if params.get('date'):
        start, end = day_bounds(parse_date(params['date']))
        qs = qs.filter(start_at__gte=start, start_at__lt=end)
    if params.get('date_from'):
        qs = qs.filter(start_at__gte=day_bounds(parse_date(params['date_from'], 'date_from'))[0])
    if params.get('date_to'):
        qs = qs.filter(start_at__lt=day_bounds(parse_date(params['date_to'], 'date_to'))[1])
    if params.get('month'):
        start, end = date_range_bounds(*month_range(params['month']))
        qs = qs.filter(start_at__gte=start, start_at__lt=end)
    if params.get('payment_status') == 'paid':
        qs = qs.filter(payment__status='paid')
    elif params.get('payment_status') == 'refunded':
        qs = qs.filter(payment__status='refunded')
    elif params.get('payment_status') == 'unpaid':
        qs = qs.filter(payment__isnull=True)
    if params.get('method'):
        qs = qs.filter(payment__method=params['method'])
    now = timezone.now()
    if params.get('scope') == 'upcoming':
        qs = qs.filter(start_at__gte=now, status__in=Appointment.ACTIVE_STATUSES)
    elif params.get('scope') == 'previous':
        qs = qs.filter(start_at__lt=now)
    qs = search(qs, params.get('q'), receipts=receipts)
    ordering = params.get('ordering')
    if ordering in ('start_at', '-start_at'):
        qs = qs.order_by(ordering, 'pk')
    return qs
