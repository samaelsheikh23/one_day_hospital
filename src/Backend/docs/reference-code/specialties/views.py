from django.db.models import ProtectedError
from rest_framework import viewsets

from core.exceptions import Conflict
from core.permissions import IsAdmin
from specialties.models import Specialty
from specialties.serializers import SpecialtySerializer


class SpecialtyViewSet(viewsets.ModelViewSet):
    """Everyone authenticated may list specialties; only admins manage them."""

    queryset = Specialty.objects.all()
    serializer_class = SpecialtySerializer

    def get_permissions(self):
        if self.action in {"create", "update", "partial_update", "destroy"}:
            return [IsAdmin()]
        return super().get_permissions()

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            raise Conflict("Doctors are linked to this specialty. Deactivate it instead (is_active=false).", code="SPECIALTY_IN_USE")
