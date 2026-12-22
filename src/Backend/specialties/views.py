from django.db.models import Count, Q
from django.db.models.deletion import ProtectedError
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from accounts.models import DoctorProfile, User
from accounts.permissions import IsAdmin
from core.exceptions import Conflict

from .models import Specialty
from .serializers import ReassignSerializer, SpecialtySerializer


class SpecialtyViewSet(viewsets.ModelViewSet):
    """Public read (browse before login); admin write."""

    serializer_class = SpecialtySerializer

    def get_permissions(self):
        if self.action in ('list', 'retrieve'):
            return [AllowAny()]
        return [IsAdmin()]

    def get_queryset(self):
        visible = Q(doctors__user__deleted_at__isnull=True)
        qs = Specialty.objects.annotate(
            doctor_count=Count('doctors', filter=visible, distinct=True)
        ).order_by('sort_order', 'name')
        user = self.request.user
        if not (user.is_authenticated and user.role == User.Role.ADMIN):
            qs = qs.filter(is_active=True)
        q = self.request.query_params.get('q', '').strip()
        if q:
            qs = qs.filter(name__icontains=q)
        return qs

    def destroy(self, request, *args, **kwargs):
        specialty = self.get_object()
        if DoctorProfile.objects.filter(
                specialty=specialty, user__deleted_at__isnull=True).exists():
            raise Conflict(
                'This specialty has assigned doctors. Reassign all doctors before deleting it.')
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            raise Conflict('This specialty is still referenced by deleted doctor accounts. '
                           'Deactivate it instead.')

    @action(detail=True, methods=['post'])
    def reassign(self, request, pk=None):
        """Move every doctor of this specialty to another one."""
        specialty = self.get_object()
        serializer = ReassignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target = serializer.validated_data['to']
        if target.pk == specialty.pk:
            raise Conflict('Pick a different specialty.')
        moved = DoctorProfile.objects.filter(specialty=specialty).update(specialty=target)
        return Response({'moved': moved, 'to': target.pk})
