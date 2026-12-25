"""Registers this app's database models with Django admin.
"""

from django.contrib import admin
from .models import Employee, RegisteredDevice


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = (
        "employee_id",
        "full_name",
        "email",
        "department",
        "is_active",
        "user",
    )
    search_fields = ("employee_id", "full_name", "email", "user__username")
    list_filter = ("department", "is_active")


@admin.register(RegisteredDevice)
class RegisteredDeviceAdmin(admin.ModelAdmin):
    list_display = (
        "employee",
        "device_identifier",
        "device_name",
        "is_active"
    )
    search_fields = ("device_identifier", "employee__full_name")