# Django admin configuration for the attendance app.

from django.contrib import admin
from .models import Attendance, AttendanceSession



class AttendanceSessionInline(admin.TabularInline):
    model = AttendanceSession
    extra = 0

@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = (
        "employee",
        "date",
        "status",
        "total_working_seconds",
        "first_login",
        "last_logout",
        "day_complete",
        "day_completed_at",
    )

    list_filter = ("status", "date", "day_complete")

    search_fields = ("employee__employee_id", "employee__full_name")
    inlines = [AttendanceSessionInline]

@admin.register(AttendanceSession)
class AttendanceSessionAdmin(admin.ModelAdmin):
   
    list_display = (
        "attendance",
        "login_time",
        "logout_time",
        "working_seconds",
        "is_closed",
        "end_reason",
        "is_day_complete",
    )
    
    list_filter = ("is_closed", "end_reason", "is_day_complete")