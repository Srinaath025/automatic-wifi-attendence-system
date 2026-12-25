#Database schema for daily attendance and login/logout sessions.

from django.db import models
from django.db.models import Q
from employees.models import Employee


class Attendance(models.Model):

    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Present"
        ABSENT = "ABSENT", "Absent"
        INCOMPLETE = "INCOMPLETE", "Incomplete"

    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name="attendance_records"
    )
    date = models.DateField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PRESENT
    )
    total_working_seconds = models.PositiveIntegerField(default=0)
    first_login = models.DateTimeField(null=True, blank=True)
    last_logout = models.DateTimeField(null=True, blank=True)
    day_complete = models.BooleanField(default=False)
    day_completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["employee", "date"],
                name="unique_employee_attendance_per_day"
            )
        ]
        ordering = ["-date"]

    @property
    def total_working_hours(self):
        return round(self.total_working_seconds / 3600, 2)

    def __str__(self):
        return f"{self.employee.employee_id} - {self.date}"


class AttendanceSession(models.Model):

    class EndReason(models.TextChoices):
        BREAK = "BREAK", "Break"
        LUNCH = "LUNCH", "Lunch"
        PERMISSION = "PERMISSION", "Permission"
        EMERGENCY_PERMISSION = "EMERGENCY_PERMISSION", "Emergency permission"
        PERSONAL = "PERSONAL", "Personal reason"
        OTHER = "OTHER", "Other reason"
        DAY_COMPLETE = "DAY_COMPLETE", "Day complete"

    attendance = models.ForeignKey(
        Attendance,
        on_delete=models.CASCADE,
        related_name="sessions"
    )
    device = models.ForeignKey(
        "employees.RegisteredDevice",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attendance_sessions"
    )
    login_time = models.DateTimeField()
    logout_time = models.DateTimeField(null=True, blank=True)
    working_seconds = models.PositiveIntegerField(default=0)
    is_closed = models.BooleanField(default=False)
    end_reason = models.CharField(
        max_length=32,
        choices=EndReason.choices,
        blank=True,
    )
    reason_detail = models.CharField(max_length=255, blank=True)
    is_day_complete = models.BooleanField(default=False)
    reason_recorded_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["login_time"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(logout_time__isnull=True) |
                    Q(logout_time__gt=models.F("login_time"))
                ),
                name="valid_attendance_session_time"
            )
        ]

    def __str__(self):
        return f"{self.attendance.employee.employee_id} - {self.login_time}"
