from django.db import transaction
from rest_framework import serializers

from accounts.models import DoctorProfile

from .models import Specialty


class SpecialtySerializer(serializers.ModelSerializer):
    doctor_count = serializers.IntegerField(read_only=True)
    # Assign these doctors to the specialty when saving (moves them from their current one).
    doctor_ids = serializers.ListField(
        child=serializers.IntegerField(), write_only=True, required=False)

    class Meta:
        model = Specialty
        fields = ['id', 'name', 'description', 'is_active', 'sort_order',
                  'created_at', 'doctor_count', 'doctor_ids']
        read_only_fields = ['id', 'created_at']

    def validate_name(self, value):
        value = value.strip()
        qs = Specialty.objects.filter(name__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('A specialty with this name already exists.')
        return value

    def validate_doctor_ids(self, ids):
        found = set(DoctorProfile.objects.filter(pk__in=ids).values_list('pk', flat=True))
        missing = set(ids) - found
        if missing:
            raise serializers.ValidationError(f'Unknown doctors: {sorted(missing)}')
        return ids

    @transaction.atomic
    def create(self, validated):
        ids = validated.pop('doctor_ids', [])
        specialty = super().create(validated)
        DoctorProfile.objects.filter(pk__in=ids).update(specialty=specialty)
        return specialty

    @transaction.atomic
    def update(self, instance, validated):
        ids = validated.pop('doctor_ids', None)
        instance = super().update(instance, validated)
        if ids is not None:
            DoctorProfile.objects.filter(pk__in=ids).update(specialty=instance)
        return instance


class ReassignSerializer(serializers.Serializer):
    to = serializers.PrimaryKeyRelatedField(queryset=Specialty.objects.filter(is_active=True))
