"""Role and attendance-data access permission classes.
"""

from rest_framework.permissions import BasePermission


def is_admin_or_manager(user):
    return bool(
        user
        and user.is_authenticated
        and (
            user.is_superuser
            or user.is_staff
            or user.groups.filter(name__in=("Admin", "Manager")).exists()
        )
    )


class IsAdminOrManager(BasePermission):
    message = "Administrator or manager access is required."

    def has_permission(self, request, view):
        return is_admin_or_manager(request.user)


class AttendanceDataAccess(BasePermission):
    message = "An administrator, manager, or linked employee account is required."

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if is_admin_or_manager(user):
            return True
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            return False
        return user.groups.filter(name="Employee").exists() and hasattr(
            user, "employee_profile"
        )
