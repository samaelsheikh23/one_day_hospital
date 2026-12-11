from collections import defaultdict

from rest_framework import serializers

from accounts.models import DoctorProfile
from schedules.models import DoctorSchedule, ScheduleOverride

WEEKDAY_NAMES = dict(DoctorSchedule.Weekday.choices)


class ScheduleWindowSerializer(serializers.Serializer):
    weekday = serializers.ChoiceField(choices=DoctorSchedule.Weekday.choices)
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()

    def validate(self, attrs):
        if attrs["start_time"] >= attrs["end_time"]:
            raise serializers.ValidationError("end_time must be after start_time.")
        return attrs


class WeeklyScheduleSerializer(serializers.Serializer):
    """PUT body of the weekly schedule. It replaces every existing window."""

    slot_duration_minutes = serializers.ChoiceField(choices=DoctorProfile.SlotDuration.choices)
    windows = ScheduleWindowSerializer(many=True, allow_empty=False)

    def validate_windows(self, windows):
        by_day = defaultdict(list)
        for window in windows:
            by_day[window["weekday"]].append((window["start_time"], window["end_time"]))
        for weekday, spans in by_day.items():
            spans.sort()
            if any(earlier_end > later_start for (_, earlier_end), (later_start, _) in zip(spans, spans[1:])):
                raise serializers.ValidationError(f"Overlapping windows on {WEEKDAY_NAMES[weekday]}.")
        return windows


class WeeklyScheduleReadSerializer(serializers.ModelSerializer):
    windows = ScheduleWindowSerializer(source="weekly_schedules", many=True, read_only=True)

    class Meta:
        model = DoctorProfile
        fields = ["slot_duration_minutes", "windows"]


class ScheduleOverrideSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScheduleOverride
        fields = ["id", "date", "kind", "start_time", "end_time", "reason"]
        extra_kwargs = {
            "start_time": {"required": False, "allow_null": True},
            "end_time": {"required": False, "allow_null": True},
            "reason": {"required": False, "allow_blank": True},
        }

    def validate(self, attrs):
        if attrs.get("kind") == ScheduleOverride.Kind.DAY_OFF:
            attrs["start_time"] = attrs["end_time"] = None
        elif not (attrs.get("start_time") and attrs.get("end_time")):
            raise serializers.ValidationError({"start_time": "Custom hours require start_time and end_time.", "end_time": ""})
        return attrs
