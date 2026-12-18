from rest_framework.permissions import BasePermission


class IsStaffAdmin(BasePermission):
    """Accès réservé aux comptes administrateurs authentifiés (is_staff)."""

    message = "Accès réservé aux administrateurs."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.is_staff)
