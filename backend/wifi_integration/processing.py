"""Turns Wi-Fi events into attendance sessions and reconciles stale sessions.
"""

from datetime import datetime, time, timedelta

from django.db import transaction
from django.utils import timezone

from attendance.models import Attendance, AttendanceSession
from attendance.services import recalculate_attendance


def _attendance_for(employee, day):
    return Attendance.objects.get_or_create(
        employee=employee,
        date=day,
        defaults={"status": Attendance.Status.INCOMPLETE},
    )[0]


def _set_device_seen(device, event_time):
    if device.last_seen_at is None or event_time > device.last_seen_at:
        device.last_seen_at = event_time
        device.save(update_fields=["last_seen_at"])


def _start_session(device, event_time):
    attendance = _attendance_for(
        device.employee, timezone.localdate(event_time)
    )
    session = AttendanceSession.objects.create(
        attendance=attendance,
        device=device,
        login_time=event_time,
    )
    recalculate_attendance(attendance, now=event_time)
    return session


def _roll_session_forward(session, event_time, reopen=True):
    current_day = session.attendance.date
    target_day = timezone.localdate(event_time)
    while current_day < target_day:
        next_day = current_day + timedelta(days=1)
        boundary = timezone.make_aware(
            datetime.combine(next_day, time.min),
            timezone.get_current_timezone(),
        )
        session.logout_time = boundary
        session.working_seconds = max(
            0, int((boundary - session.login_time).total_seconds())
        )
        session.is_closed = True
        session.save(update_fields=[
            "logout_time", "working_seconds", "is_closed"
        ])
        recalculate_attendance(session.attendance, now=boundary)
        if not reopen and event_time <= boundary:
            return None
        session = _start_session(session.device, boundary)
        current_day = next_day
    return session


@transaction.atomic
def process_wifi_event(event):
    device = event.device
    if device is None:
        return

    attendance = _attendance_for(
        device.employee,
        timezone.localdate(event.event_time),
    )

    device = type(device).objects.select_for_update().get(pk=device.pk)
    if device.last_seen_at and event.event_time <= device.last_seen_at:
        return

    if event.event_type == event.EventType.DISCONNECTED:
        session = (
            AttendanceSession.objects.select_for_update()
            .filter(device=device, is_closed=False)
            .select_related("attendance")
            .order_by("-login_time")
            .first()
        )
        if session is not None and event.event_time > session.login_time:
            session = _roll_session_forward(
                session, event.event_time, reopen=False
            )
            if session is None:
                _set_device_seen(device, event.event_time)
                return
            session.logout_time = event.event_time
            session.working_seconds = int(
                (event.event_time - session.login_time).total_seconds()
            )
            session.is_closed = True
            session.save(update_fields=[
                "logout_time", "working_seconds", "is_closed"
            ])
            recalculate_attendance(
                session.attendance, now=event.event_time
            )
        _set_device_seen(device, event.event_time)
        return

    if event.event_type in (
        event.EventType.CONNECTED,
        event.EventType.HEARTBEAT,
    ):
        if (
            event.event_type == event.EventType.CONNECTED
            and attendance.day_complete
        ):
            attendance.day_complete = False
            attendance.day_completed_at = None
            attendance.save(update_fields=[
                "day_complete",
                "day_completed_at",
                "updated_at",
            ])
        session = (
            AttendanceSession.objects.select_for_update()
            .filter(device=device, is_closed=False)
            .select_related("attendance")
            .order_by("-login_time")
            .first()
        )
        if session is None:
            _start_session(device, event.event_time)
        elif event.event_time > session.login_time:
            session = _roll_session_forward(session, event.event_time)
            recalculate_attendance(
                session.attendance, now=event.event_time
            )
        _set_device_seen(device, event.event_time)


@transaction.atomic
def reconcile_stale_sessions(now=None, grace_seconds=None):
    now = now or timezone.now()
    if grace_seconds is None:
        from django.conf import settings

        grace_seconds = settings.WIFI_SESSION_GRACE_SECONDS
    cutoff = now - timedelta(seconds=grace_seconds)
    stale_sessions = (
        AttendanceSession.objects.select_for_update()
        .filter(is_closed=False, device__isnull=False)
        .filter(device__last_seen_at__lte=cutoff)
        .select_related("attendance", "device")
    )
    closed_count = 0
    for session in stale_sessions:
        if cutoff <= session.login_time:
            continue
        logout_time = cutoff
        session = _roll_session_forward(
            session, logout_time, reopen=False
        )
        if session is None:
            closed_count += 1
            continue
        session.logout_time = logout_time
        session.working_seconds = int(
            (logout_time - session.login_time).total_seconds()
        )
        session.is_closed = True
        session.save(update_fields=[
            "logout_time", "working_seconds", "is_closed"
        ])
        recalculate_attendance(session.attendance, now=now)
        closed_count += 1
    return closed_count
