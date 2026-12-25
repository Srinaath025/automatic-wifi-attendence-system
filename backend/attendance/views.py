#Read-only attendance and session endpoints with role-aware filtering
from datetime import date as calendar_date, timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from core.permissions import (
    AttendanceDataAccess,
    IsAdminOrManager,
    is_admin_or_manager,
)
from .models import Attendance, AttendanceSession
from .serializers import (
    AttendanceSerializer,
    AttendanceSessionReasonSerializer,
    AttendanceSessionSerializer,
)
from .services import recalculate_attendance


class AttendanceViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Attendance.objects.select_related(
        "employee"
    ).prefetch_related(
        Prefetch(
            "sessions",
            queryset=AttendanceSession.objects.select_related(
                "device",
                "attendance__employee",
            ),
        )
    ).all()
    serializer_class = AttendanceSerializer
    permission_classes = [AttendanceDataAccess]
    search_fields = ["employee__employee_id", "employee__full_name"]
    ordering_fields = ["date", "first_login", "last_logout", "total_working_seconds"]

    def get_queryset(self):
        queryset = super().get_queryset()
        if not is_admin_or_manager(self.request.user):
            queryset = queryset.filter(employee__user=self.request.user)
        date_filter = self.request.query_params.get("date")
        month = self.request.query_params.get("month")
        year = self.request.query_params.get("year")
        status = self.request.query_params.get("status")
        employee = self.request.query_params.get("employee")
        if bool(month) != bool(year):
            raise serializers.ValidationError({
                "month": "Provide both month and year for monthly filtering."
            })
        if month and date_filter:
            raise serializers.ValidationError({
                "date": "Use either date or month/year, not both."
            })
        if date_filter:
            queryset = queryset.filter(date=date_filter)
        if month and year:
            try:
                calendar_date(int(year), int(month), 1)
            except (TypeError, ValueError) as exc:
                raise serializers.ValidationError({
                    "month": "Provide a valid month (1-12) and year."
                }) from exc
            queryset = queryset.filter(
                date__year=int(year),
                date__month=int(month),
            )
        if status:
            queryset = queryset.filter(status=status.upper())
        if employee:
            queryset = queryset.filter(employee__employee_id=employee)
        return queryset


class AttendanceSessionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AttendanceSession.objects.select_related(
        "attendance",
        "device"
    ).all()
    serializer_class = AttendanceSessionSerializer
    permission_classes = [IsAdminOrManager]
    search_fields = [
        "attendance__employee__employee_id",
        "attendance__employee__full_name",
        "device__device_identifier",
    ]
    ordering_fields = ["login_time", "logout_time", "working_seconds"]

    def get_queryset(self):
        queryset = super().get_queryset()
        date = self.request.query_params.get("date")
        employee = self.request.query_params.get("employee")
        is_closed = self.request.query_params.get("is_closed")
        if date:
            queryset = queryset.filter(attendance__date=date)
        if employee:
            queryset = queryset.filter(
                attendance__employee__employee_id=employee
            )
        if is_closed in {"true", "false"}:
            queryset = queryset.filter(is_closed=(is_closed == "true"))
        return queryset


class AttendanceSessionReasonView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk):
        serializer = AttendanceSessionReasonSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        session = (
            AttendanceSession.objects.select_for_update()
            .select_related("attendance", "device")
            .filter(
                pk=pk,
                attendance__employee__user=request.user,
            )
            .first()
        )
        if session is None:
            return Response(
                {"detail": "Attendance session not found."},
                status=404,
            )

        now = timezone.now()
        if not session.is_closed:
            cutoff = now
            if session.device and session.device.last_seen_at:
                cutoff = session.device.last_seen_at + timedelta(
                    seconds=settings.WIFI_SESSION_GRACE_SECONDS
                )
            if cutoff <= session.login_time:
                return Response(
                    {
                        "detail": (
                            "This session is too new to close. "
                            "Please try again after the Wi-Fi grace period."
                        )
                    },
                    status=400,
                )
            session.logout_time = cutoff
            session.working_seconds = int(
                (cutoff - session.login_time).total_seconds()
            )
            session.is_closed = True

        reason = serializer.validated_data["reason"]
        session.end_reason = reason
        session.reason_detail = serializer.validated_data["reason_detail"]
        session.is_day_complete = (
            reason == AttendanceSession.EndReason.DAY_COMPLETE
        )
        session.reason_recorded_at = now
        session.save(update_fields=[
            "logout_time",
            "working_seconds",
            "is_closed",
            "end_reason",
            "reason_detail",
            "is_day_complete",
            "reason_recorded_at",
        ])

        attendance = session.attendance
        if session.is_day_complete:
            attendance.day_complete = True
            attendance.day_completed_at = now
            attendance.save(update_fields=[
                "day_complete",
                "day_completed_at",
                "updated_at",
            ])
        recalculate_attendance(attendance, now=now)
        return Response(
            AttendanceSessionSerializer(
                session,
                context={"request": request},
            ).data,
            status=200,
        )
