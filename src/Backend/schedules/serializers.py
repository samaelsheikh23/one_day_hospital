from django.utils import timezone
from rest_framework import serializers

from .models import BlockedSlot, DoctorSchedule, ScheduleOverride, Weekday
from .services import CLOSING_TIME, OPENING_TIME


def validate_hours(start, end):
    if end <= start:
        raise serializers.ValidationError({'end_time': 'End time must be after the start time.'})
    if start < OPENING_TIME or end > CLOSING_TIME:
        raise serializers.ValidationError('Clinic hours must be between 09:00 AM and 10:00 PM.')


class WindowSerializer(serializers.ModelSerializer):
    weekday = serializers.ChoiceField(choices=Weekday.choices)
    weekday_name = serializers.CharField(source='get_weekday_display', read_only=True)

    class Meta:
        model = DoctorSchedule
        fields = ['id', 'weekday', 'weekday_name', 'start_time', 'end_time', 'is_active']
        read_only_fields = ['id']

    def validate(self, attrs):
        validate_hours(attrs['start_time'], attrs['end_time'])
        return attrs


class OverrideSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScheduleOverride
        fields = ['id', 'date', 'kind', 'start_time', 'end_time', 'reason']
        read_only_fields = ['id']
        extra_kwargs = {'kind': {'default': ScheduleOverride.Kind.DAY_OFF}}

    def validate_date(self, value):
        if value < timezone.localdate():
            raise serializers.ValidationError('Pick today or a future date.')
        return value

    def validate(self, attrs):
        if attrs['kind'] == ScheduleOverride.Kind.CUSTOM_HOURS:
            start, end = attrs.get('start_time'), attrs.get('end_time')
            if not start or not end:
                raise serializers.ValidationError('Custom hours need a start and end time.')
            validate_hours(start, end)
        else:
            attrs['start_time'] = attrs['end_time'] = None
        return attrs


class BlockedSlotSerializer(serializers.ModelSerializer):
    class Meta:
        model = BlockedSlot
        fields = ['id', 'start_at', 'reason', 'created_at']
        read_only_fields = ['id', 'created_at']
