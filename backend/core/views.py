"""Dashboard, reports, profile, settings, registration, and logout endpoints.
"""

import csv
from bisect import bisect_right
from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers, status, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from attendance.models import Attendance, AttendanceSession
from attendance.policies import is_late_arrival, is_scheduled_workday
from core.models import AuditLog
from core.permissions import IsAdminOrManager
from employees.models import Employee, RegisteredDevice
from wifi_integration.models import WiFiEvent

from .serializers import (
    AdminRegistrationSerializer,
    AuditLogSerializer,
    EmployeeRegistrationSerializer,
    PasswordChangeSerializer,
    ProfileSerializer,
)


User = get_user_model()


def _day_summary(day, employee_start_dates):
    active_employee_count = bisect_right(employee_start_dates, day)
    records = Attendance.objects.filter(date=day, employee__is_active=True)
    present = records.filter(status=Attendance.Status.PRESENT).values(
        "employee_id"
    ).distinct().count()
    incomplete = records.filter(status=Attendance.Status.INCOMPLETE).values(
        "employee_id"
    ).distinct().count()
    absent_records = records.filter(status=Attendance.Status.ABSENT).values(
        "employee_id"
    ).distinct().count()
    absent = (
        max(0, active_employee_count - present - incomplete)
        if is_scheduled_workday(day) and day < timezone.localdate()
        else absent_records if is_scheduled_workday(day) else 0
    )
    return {
        "date": day.isoformat(),
        "present": present,
        "absent": absent,
        "incomplete": incomplete,
        "working_seconds": records.aggregate(
            total=Sum("total_working_seconds")
        )["total"] or 0,
    }


class DashboardView(APIView):
    permission_classes = [IsAdminOrManager]

    def get(self, request):
        today = timezone.localdate()
        active_employees = Employee.objects.filter(is_active=True)
        employee_start_dates = sorted(
            timezone.localdate(created_at)
            for created_at in active_employees.values_list("created_at", flat=True)
        )
        active_employee_count = len(employee_start_dates)
        today_records = Attendance.objects.filter(
            date=today,
            employee__is_active=True,
        )
        present_count = today_records.filter(
            status__in=(Attendance.Status.PRESENT, Attendance.Status.INCOMPLETE)
        ).values("employee_id").distinct().count()
        working_total = today_records.aggregate(
            total=Sum("total_working_seconds")
        )["total"] or 0
        present_records = today_records.filter(
            status__in=(Attendance.Status.PRESENT, Attendance.Status.INCOMPLETE)
        ).values("employee_id").distinct().count()
        incomplete_count = today_records.filter(
            status=Attendance.Status.INCOMPLETE
        ).values("employee_id").distinct().count()
        absent_count = (
            today_records.filter(status=Attendance.Status.ABSENT)
            .values("employee_id")
            .distinct()
            .count()
            if is_scheduled_workday(today)
            else 0
        )
        department_rows = active_employees.values("department").annotate(
            total=Count("id"),
            present=Count(
                "attendance_records",
                filter=Q(
                    attendance_records__date=today,
                    attendance_records__status__in=(
                        Attendance.Status.PRESENT,
                        Attendance.Status.INCOMPLETE,
                    ),
                ),
                distinct=True,
            ),
        ).order_by("department")

        recent_events = WiFiEvent.objects.select_related(
            "device", "device__employee"
        ).order_by("-event_time")[:8]
        activity = [
            {
                "id": event.event_id,
                "employee": (
                    event.device.employee.full_name if event.device else "Unknown device"
                ),
                "employee_id": (
                    event.device.employee.employee_id if event.device else ""
                ),
                "event_type": event.event_type,
                "event_time": event.event_time,
                "device": (
                    event.device.device_name or event.device.device_identifier
                    if event.device
                    else "Unregistered device"
                ),
            }
            for event in recent_events
        ]

        return Response({
            "date": today,
            "total_employees": active_employee_count,
            "present_today": present_count,
            "absent_today": absent_count,
            "incomplete_today": incomplete_count,
            "currently_connected": AttendanceSession.objects.filter(
                is_closed=False
            ).values("attendance__employee_id").distinct().count(),
            "registered_devices": RegisteredDevice.objects.filter(
                is_active=True
            ).count(),
            "average_working_hours": round(
                working_total / max(1, present_records) / 3600, 2
            ),
            "trend": [
                _day_summary(
                    today - timedelta(days=offset),
                    employee_start_dates,
                )
                for offset in range(6, -1, -1)
            ],
            "departments": list(department_rows),
            "recent_activity": activity,
        })


class ReportsView(APIView):
    permission_classes = [IsAdminOrManager]

    def get(self, request):
        period = request.query_params.get("period", "daily")
        if period not in {"daily", "weekly", "monthly"}:
            return Response(
                {"period": "Choose daily, weekly, or monthly."},
                status=400,
            )
        output_format = request.query_params.get("export", "json")
        if output_format not in {"json", "csv"}:
            return Response(
                {"format": "Choose json or csv."},
                status=400,
            )
        today = timezone.localdate()
        if period == "daily":
            first_day = today - timedelta(days=6)
        elif period == "weekly":
            current_monday = today - timedelta(days=today.weekday())
            first_day = current_monday - timedelta(days=49)
        else:
            month_index = today.year * 12 + today.month - 1 - 11
            first_day = date(month_index // 12, month_index % 12 + 1, 1)
        day_rows = {
            row["date"]: row
            for row in Attendance.objects.filter(
                date__range=(first_day, today),
                employee__is_active=True,
            ).values("date").annotate(
                present=Count(
                    "employee",
                    filter=Q(status=Attendance.Status.PRESENT),
                    distinct=True,
                ),
                incomplete=Count(
                    "employee",
                    filter=Q(status=Attendance.Status.INCOMPLETE),
                    distinct=True,
                ),
                absent=Count(
                    "employee",
                    filter=Q(status=Attendance.Status.ABSENT),
                    distinct=True,
                ),
                working_seconds=Sum("total_working_seconds"),
            )
        }
        late_by_day = {}
        late_records = Attendance.objects.filter(
            date__range=(first_day, today),
            employee__is_active=True,
            status__in=(
                Attendance.Status.PRESENT,
                Attendance.Status.INCOMPLETE,
            ),
            first_login__isnull=False,
        ).only("date", "first_login")
        for attendance in late_records:
            if is_late_arrival(attendance):
                late_by_day[attendance.date] = (
                    late_by_day.get(attendance.date, 0) + 1
                )
        employee_start_dates = sorted(
            timezone.localdate(created_at)
            for created_at in Employee.objects.filter(is_active=True).values_list(
                "created_at", flat=True
            )
        )
        active_employee_count = len(employee_start_dates)
        buckets = {}
        cursor = first_day
        while cursor <= today:
            if period == "daily":
                key = cursor.isoformat()
                label = cursor.strftime("%b %d")
            elif period == "weekly":
                monday = cursor - timedelta(days=cursor.weekday())
                key = monday.isoformat()
                label = monday.strftime("%b %d")
            else:
                key = cursor.strftime("%Y-%m")
                label = cursor.strftime("%b %Y")
            bucket = buckets.setdefault(
                key,
                {
                    "label": label,
                    "present_days": 0,
                    "absent_days": 0,
                    "incomplete_days": 0,
                    "late_days": 0,
                    "working_seconds": 0,
                },
            )
            bucket["late_days"] += late_by_day.get(cursor, 0)
            row = day_rows.get(cursor)
            employees_on_day = bisect_right(employee_start_dates, cursor)
            if row is not None:
                bucket["present_days"] += row["present"]
                bucket["incomplete_days"] += row["incomplete"]
                if is_scheduled_workday(cursor):
                    bucket["absent_days"] += (
                        max(
                            0,
                            employees_on_day - row["present"] - row["incomplete"],
                        )
                        if cursor < today
                        else row["absent"]
                    )
                bucket["working_seconds"] += row["working_seconds"] or 0
            elif cursor < today and is_scheduled_workday(cursor):
                bucket["absent_days"] += employees_on_day
            cursor += timedelta(days=1)

        report = {
            "period": period,
            "start_date": first_day,
            "end_date": today,
            "active_employees": active_employee_count,
            "records": list(buckets.values()),
        }
        if output_format == "csv":
            response = HttpResponse(content_type="text/csv; charset=utf-8")
            response["Content-Disposition"] = (
                f'attachment; filename="attendance-{period}-report.csv"'
            )
            writer = csv.writer(response)
            writer.writerow([
                "Period",
                "Present employee-days",
                "Absent employee-days",
                "Incomplete employee-days",
                "Late employee-days",
                "Working hours",
            ])
            for row in report["records"]:
                writer.writerow([
                    row["label"],
                    row["present_days"],
                    row["absent_days"],
                    row["incomplete_days"],
                    row["late_days"],
                    round(row["working_seconds"] / 3600, 2),
                ])
            return response
        return Response(report)


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.select_related("actor").all()
    serializer_class = AuditLogSerializer
    permission_classes = [IsAdminOrManager]
    search_fields = ["actor__username", "action", "entity_type", "entity_id"]
    ordering_fields = ["created_at", "action", "entity_type"]


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    @staticmethod
    def profile_payload(user, user_data=None):
        groups = list(user.groups.values_list("name", flat=True))
        role = (
            "Admin"
            if user.is_superuser or user.is_staff
            else next(
                (name for name in ("Admin", "Manager", "Employee") if name in groups),
                "Unassigned",
            )
        )
        employee = Employee.objects.filter(user=user).first()
        employee_data = None
        if employee is not None:
            employee_data = {
                "employee_id": employee.employee_id,
                "full_name": employee.full_name,
                "mobile_number": employee.mobile_number,
                "email": employee.email,
                "department": employee.department,
                "designation": employee.designation,
                "is_active": employee.is_active,
                "devices": list(
                    employee.devices.filter(is_active=True).values(
                        "id",
                        "device_name",
                        "device_type",
                        "last_seen_at",
                    )
                ),
            }
        return {
            **(user_data or {
                "username": user.get_username(),
                "first_name": user.first_name,
                "last_name": user.last_name,
                "email": user.email,
            }),
            "id": user.pk,
            "role": role,
            "employee": employee_data,
            "session_grace_seconds": settings.WIFI_SESSION_GRACE_SECONDS,
        }

    def get(self, request):
        return Response(self.profile_payload(request.user))

    @transaction.atomic
    def patch(self, request):
        serializer = ProfileSerializer(
            request.user,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        AuditLog.objects.create(
            actor=user,
            action=AuditLog.Action.UPDATE,
            entity_type="User",
            entity_id=str(user.pk),
            description="Updated account profile.",
            changes=sorted(serializer.validated_data.keys()),
        )
        return Response(self.profile_payload(user, serializer.data))


class PasswordChangeView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        serializer = PasswordChangeSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        AuditLog.objects.create(
            actor=user,
            action=AuditLog.Action.PASSWORD_CHANGE,
            entity_type="User",
            entity_id=str(user.pk),
            description="Changed account password.",
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class EmployeeRegistrationView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "registration"

    def post(self, request):
        serializer = EmployeeRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {"detail": "Employee account created. You can now sign in."},
            status=status.HTTP_201_CREATED,
        )


class AdminRegistrationView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "admin_registration"

    @staticmethod
    def _admin_exists():
        return User.objects.filter(
            Q(is_staff=True) | Q(is_superuser=True) | Q(groups__name="Admin")
        ).exists()

    @transaction.atomic
    def post(self, request):
        admin_group, _ = Group.objects.get_or_create(name="Admin")
        Group.objects.select_for_update().get(pk=admin_group.pk)
        if self._admin_exists():
            return Response(
                {
                    "detail": (
                        "Administrator registration is disabled because an "
                        "administrator account already exists."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = AdminRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {"detail": "Administrator account created. You can now sign in."},
            status=status.HTTP_201_CREATED,
        )


class SettingsView(APIView):
    permission_classes = [IsAdminOrManager]

    def get(self, request):
        latest_event = WiFiEvent.objects.order_by("-received_at").first()
        return Response({
            "timezone": settings.TIME_ZONE,
            "wifi_provider": settings.WIFI_EVENT_PROVIDER,
            "wifi_secret_configured": bool(settings.WIFI_EVENT_SECRET),
            "session_grace_seconds": settings.WIFI_SESSION_GRACE_SECONDS,
            "attendance_working_days": list(settings.ATTENDANCE_WORKING_DAYS),
            "attendance_shift_start_time": settings.ATTENDANCE_SHIFT_START_TIME.strftime(
                "%H:%M"
            ),
            "attendance_shift_end_time": settings.ATTENDANCE_SHIFT_END_TIME.strftime(
                "%H:%M"
            ),
            "attendance_late_grace_minutes": (
                settings.ATTENDANCE_LATE_GRACE_MINUTES
            ),
            "last_event_received_at": (
                latest_event.received_at if latest_event else None
            ),
            "last_event_type": latest_event.event_type if latest_event else None,
            "pending_event_count": WiFiEvent.objects.filter(
                is_processed=False
            ).count(),
        })


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()

    def save(self, **kwargs):
        try:
            RefreshToken(self.validated_data["refresh"]).blacklist()
        except TokenError as exc:
            raise serializers.ValidationError(
                {"refresh": "This refresh token is invalid or expired."}
            ) from exc


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_205_RESET_CONTENT)
