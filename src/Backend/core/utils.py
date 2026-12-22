import calendar
import csv
import datetime as dt

from django.http import HttpResponse
from django.utils import timezone
from rest_framework.exceptions import ValidationError


def parse_date(value, field='date'):
    try:
        return dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValidationError({field: 'Use the format YYYY-MM-DD.'})


def local_today():
    return timezone.localdate()


def day_bounds(date):
    """Aware [start, end) datetimes covering a local calendar day."""
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(dt.datetime.combine(date, dt.time.min), tz)
    end = timezone.make_aware(
        dt.datetime.combine(date + dt.timedelta(days=1), dt.time.min), tz
    )
    return start, end


def month_range(value=None):
    """'YYYY-MM' (or None for the current month) -> (first_day, last_day)."""
    if value:
        try:
            year, month = (int(p) for p in value.split('-'))
            first = dt.date(year, month, 1)
        except (ValueError, TypeError):
            raise ValidationError({'month': 'Use the format YYYY-MM.'})
    else:
        today = local_today()
        first = today.replace(day=1)
    last = first.replace(day=calendar.monthrange(first.year, first.month)[1])
    return first, last


def date_range_bounds(first, last):
    """Aware [start, end) datetimes covering first..last inclusive."""
    return day_bounds(first)[0], day_bounds(last)[1]


def csv_response(filename, header, rows):
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    response.write('﻿')  # BOM so Excel opens Arabic text correctly
    writer = csv.writer(response)
    writer.writerow(header)
    for row in rows:
        writer.writerow(row)
    return response
