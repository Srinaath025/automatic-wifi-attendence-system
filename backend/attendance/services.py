#Calculates attendance totals and status from session intervals.

from datetime import datetime, time, timedelta

from django.utils import timezone

from .models import Attendance


def recalculate_attendance(attendance, now=None):
    now = now or timezone.now()
    tz = timezone.get_current_timezone()
    day_start = timezone.make_aware(
        datetime.combine(attendance.date, time.min), tz
    )
    day_end = timezone.make_aware(
        datetime.combine(attendance.date + timedelta(days=1), time.min), tz
    )

    sessions = list(attendance.sessions.all())
    intervals = []
    open_sessions = False
    for session in sessions:
        end = session.logout_time or now
        open_sessions = open_sessions or not session.is_closed
        start = max(session.login_time, day_start)
        end = min(end, day_end)
        if end > start:
            intervals.append((start, end))

    intervals.sort(key=lambda interval: interval[0])
    total_seconds = 0
    merged_start = merged_end = None
    for start, end in intervals:
        if merged_end is None or start > merged_end:
            if merged_end is not None:
                total_seconds += int((merged_end - merged_start).total_seconds())
            merged_start, merged_end = start, end
        elif end > merged_end:
            merged_end = end
    if merged_end is not None:
        total_seconds += int((merged_end - merged_start).total_seconds())

    logins = [session.login_time for session in sessions]
    logouts = [session.logout_time for session in sessions if session.logout_time]
    attendance.first_login = min(logins) if logins else None
    attendance.last_logout = max(logouts) if logouts else None
    attendance.total_working_seconds = max(0, total_seconds)
    if open_sessions:
        attendance.status = Attendance.Status.INCOMPLETE
    elif sessions:
        attendance.status = Attendance.Status.PRESENT
    else:
        attendance.status = Attendance.Status.ABSENT
    attendance.save(update_fields=[
        "first_login",
        "last_logout",
        "total_working_seconds",
        "status",
        "updated_at",
    ])
    return attendance
