from rest_framework.permissions import BasePermission

from accounts.models import User


class IsRole(BasePermission):
    """Allows access only to authenticated users whose role is in ``roles``."""

    roles: tuple = ()

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role in self.roles)


class IsPatient(IsRole):
    roles = (User.Role.PATIENT,)


class IsDoctor(IsRole):
    roles = (User.Role.DOCTOR,)


class IsReceptionist(IsRole):
    roles = (User.Role.RECEPTIONIST,)


class IsStaff(IsRole):
    """Front-desk staff: receptionists and admins."""

    roles = (User.Role.RECEPTIONIST, User.Role.ADMIN)


class IsAdmin(IsRole):
    roles = (User.Role.ADMIN,)
