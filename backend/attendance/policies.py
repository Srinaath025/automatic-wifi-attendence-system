#Working-day, shift, and late-arrival policy helpers.

from datetime import datetime, timedelta

from django.conf import settings
from django.utils import timezone


def is_scheduled_workday(day):
    return day.weekday() in settings.ATTENDANCE_WORKING_DAYS


def is_late_arrival(attendance):
    if not attendance.first_login or not is_scheduled_workday(attendance.date):
        return False
    shift_start = timezone.make_aware(
        datetime.combine(
            attendance.date,
            settings.ATTENDANCE_SHIFT_START_TIME,
        )
    )
    latest_on_time = shift_start + timedelta(
        minutes=settings.ATTENDANCE_LATE_GRACE_MINUTES
    )
    return attendance.first_login > latest_on_time
