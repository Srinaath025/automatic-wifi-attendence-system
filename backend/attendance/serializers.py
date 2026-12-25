#Validation and API conversion for attendance records

from rest_framework import serializers
from core.permissions import is_admin_or_manager
from .policies import is_late_arrival
from .models import Attendance, AttendanceSession


class AttendanceSessionSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(
        source="attendance.employee.full_name", read_only=True
    )
    employee_code = serializers.CharField(
        source="attendance.employee.employee_id", read_only=True
    )
    device_identifier = serializers.CharField(
        source="device.device_identifier", read_only=True, allow_null=True
    )
    device_last_seen_at = serializers.DateTimeField(
        source="device.last_seen_at",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = AttendanceSession
        fields = "__all__"
        read_only_fields = [
            "id",
            "attendance",
            "device",
            "login_time",
            "logout_time",
            "working_seconds",
            "is_closed",
            "end_reason",
            "reason_detail",
            "is_day_complete",
            "reason_recorded_at",
            "created_at",
        ]

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get("request")
        if request and not is_admin_or_manager(request.user):
            fields.pop("device_identifier", None)
        return fields


class AttendanceSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(
        source="employee.full_name",
        read_only=True
    )

    employee_code = serializers.CharField(
        source="employee.employee_id",
        read_only=True
    )

    sessions = AttendanceSessionSerializer(
        many=True,
        read_only=True
    )

    total_working_hours = serializers.ReadOnlyField()
    is_late = serializers.SerializerMethodField()

    def get_is_late(self, attendance):
        return is_late_arrival(attendance)

    class Meta:
        model = Attendance
        fields = "__all__"
        read_only_fields = [
            "id",
            "employee",
            "date",
            "status",
            "total_working_seconds",
            "first_login",
            "last_logout",
            "created_at",
            "updated_at",
        ]


class AttendanceSessionReasonSerializer(serializers.Serializer):
    reason = serializers.ChoiceField(
        choices=AttendanceSession.EndReason.choices
    )
    reason_detail = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=255,
    )
    is_day_complete = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        reason = attrs["reason"]
        detail = attrs.get("reason_detail", "").strip()
        day_complete = attrs["is_day_complete"]

        if reason == AttendanceSession.EndReason.DAY_COMPLETE:
            if not day_complete:
                raise serializers.ValidationError({
                    "is_day_complete": "Confirm that the day is complete."
                })
        elif day_complete:
            raise serializers.ValidationError({
                "is_day_complete": "Only a day-complete reason can confirm the day."
            })

        if reason in {
            AttendanceSession.EndReason.PERSONAL,
            AttendanceSession.EndReason.OTHER,
        } and not detail:
            raise serializers.ValidationError({
                "reason_detail": "Describe the reason."
            })
        attrs["reason_detail"] = detail
        return attrs
