from rest_framework.permissions import BasePermission

from .models import User


def role_permission(*roles, name=None):
    class _RolePermission(BasePermission):
        def has_permission(self, request, view):
            user = request.user
            return bool(user and user.is_authenticated and user.role in roles)

    _RolePermission.__name__ = name or 'Is' + 'Or'.join(r.title() for r in roles)
    return _RolePermission


IsAdmin = role_permission(User.Role.ADMIN)
IsDoctor = role_permission(User.Role.DOCTOR)
IsPatient = role_permission(User.Role.PATIENT)
IsReceptionist = role_permission(User.Role.RECEPTIONIST)
IsStaffRole = role_permission(User.Role.ADMIN, User.Role.RECEPTIONIST, name='IsStaffRole')
IsStaffOrDoctor = role_permission(
    User.Role.ADMIN, User.Role.RECEPTIONIST, User.Role.DOCTOR, name='IsStaffOrDoctor'
)


def is_staff_role(user):
    return user.role in (User.Role.ADMIN, User.Role.RECEPTIONIST)
