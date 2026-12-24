"""Role-based access control. The role comes from the database, never from the client."""
from rest_framework.permissions import BasePermission


class _Role(BasePermission):
    role = None

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == self.role)


class IsAdmin(_Role):
    role = "admin"


class IsStudent(_Role):
    role = "student"


class IsCompany(_Role):
    role = "hr"


class IsApprovedCompany(IsCompany):
    message = "Your company is not approved by the Placement Cell yet"

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.company.status == "approved"
