"""Registers core API routes.
"""

from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    AdminRegistrationView,
    DashboardView,
    EmployeeRegistrationView,
    PasswordChangeView,
    ProfileView,
    ReportsView,
    SettingsView,
    AuditLogViewSet,
)

router = DefaultRouter()
router.register("audit-logs", AuditLogViewSet, basename="audit-log")

urlpatterns = [
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("reports/", ReportsView.as_view(), name="reports"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("password/change/", PasswordChangeView.as_view(), name="password-change"),
    path("register/", EmployeeRegistrationView.as_view(), name="employee-register"),
    path("admin/register/", AdminRegistrationView.as_view(), name="admin-register"),
    path("settings/", SettingsView.as_view(), name="settings"),
] + router.urls
