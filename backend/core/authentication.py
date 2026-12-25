"""JWT serializer that accepts employee mobile login and adds attendance status.
"""

import re
import logging

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import DatabaseError
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from employees.models import Employee, RegisteredDevice
from wifi_integration.local_monitor import (
    LocalWifiAttendanceMonitor,
    MonitorStateError,
    ensure_local_wifi_monitor_thread,
)


User = get_user_model()
logger = logging.getLogger(__name__)


def normalize_mobile_number(value):
    normalized = re.sub(r"\D", "", value)
    return normalized[-10:] if len(normalized) > 10 else normalized


def attendance_status_for_login(user):
    employee = getattr(user, "employee_profile", None)
    if employee is None:
        return "not_employee"
    if not settings.WIFI_LOCAL_MONITOR_ENABLED:
        return "monitor_disabled"

    try:
        monitor = LocalWifiAttendanceMonitor(
            interface_name=settings.WIFI_LOCAL_MONITOR_INTERFACE,
            office_subnet=settings.WIFI_LOCAL_MONITOR_OFFICE_SUBNET,
            state_file=settings.WIFI_LOCAL_MONITOR_STATE_FILE,
            grace_seconds=settings.WIFI_SESSION_GRACE_SECONDS,
            heartbeat_seconds=settings.WIFI_LOCAL_MONITOR_HEARTBEAT_SECONDS,
            configured_device_identifier=(
                settings.WIFI_LOCAL_MONITOR_DEVICE_IDENTIFIER
            ),
        )
        observation, device = monitor.check()
    except (DatabaseError, MonitorStateError, OSError, RuntimeError, ValueError):
        logger.exception("Could not inspect local Wi-Fi during employee login.")
        return "monitor_error"
    if observation.connected is not True:
        return "outside_office"
    if device is None:
        identifier = (
            settings.WIFI_LOCAL_MONITOR_DEVICE_IDENTIFIER
            or observation.device_identifier
        )
        if not identifier:
            return "unregistered_device"
        registered_device, created = RegisteredDevice.objects.get_or_create(
            device_identifier=identifier,
            defaults={
                "employee": employee,
                "device_name": "Laptop Wi-Fi",
                "device_type": "laptop",
                "is_active": True,
            },
        )
        if not created:
            if registered_device.employee_id != employee.pk:
                return "device_mismatch"
            if not registered_device.is_active:
                return "unregistered_device"
        device = registered_device
    if device.employee_id != employee.pk:
        return "device_mismatch"

    try:
        result = monitor.run_once()
    except (DatabaseError, MonitorStateError, OSError, RuntimeError, ValueError):
        logger.exception("Could not start attendance during employee login.")
        return "monitor_error"
    if result.connected is not True:
        return "monitor_error"
    ensure_local_wifi_monitor_thread()
    return "attendance_confirmed"


class EmployeeMobileTokenSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        identifier = attrs["username"].strip()
        if not User.objects.filter(username__iexact=identifier).exists():
            normalized_identifier = normalize_mobile_number(identifier)
            matches = []
            if normalized_identifier:
                matches = [
                    employee
                    for employee in Employee.objects.filter(
                        is_active=True,
                        user__isnull=False,
                    ).select_related("user")
                    if normalize_mobile_number(employee.mobile_number)
                    == normalized_identifier
                ]
            if len(matches) == 1:
                attrs["username"] = matches[0].user.get_username()
        data = super().validate(attrs)
        data["attendance_status"] = attendance_status_for_login(self.user)
        return data
