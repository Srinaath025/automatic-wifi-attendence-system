#Automated tests for this app's behavior.

from datetime import datetime, time, timedelta
from types import SimpleNamespace

from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from attendance.models import Attendance, AttendanceSession
from attendance.services import recalculate_attendance
from employees.models import Employee, RegisteredDevice
from wifi_integration.processing import process_wifi_event


class AttendanceCalculationTests(TestCase):
    def test_overlapping_device_sessions_are_counted_once(self):
        employee = Employee.objects.create(
            employee_id="TIME-001",
            full_name="Session Test",
            email="session-test@example.com",
            department="Engineering",
        )
        start = timezone.make_aware(
            datetime.combine(timezone.localdate(), time(9)),
            timezone.get_current_timezone(),
        )
        attendance = Attendance.objects.create(
            employee=employee,
            date=timezone.localdate(start),
            status=Attendance.Status.INCOMPLETE,
        )
        AttendanceSession.objects.create(
            attendance=attendance,
            login_time=start,
            logout_time=start + timedelta(hours=2),
            working_seconds=2 * 60 * 60,
            is_closed=True,
        )
        AttendanceSession.objects.create(
            attendance=attendance,
            login_time=start + timedelta(hours=1),
            logout_time=start + timedelta(hours=3),
            working_seconds=2 * 60 * 60,
            is_closed=True,
        )

        recalculate_attendance(attendance, now=start + timedelta(hours=3))

        attendance.refresh_from_db()
        self.assertEqual(attendance.total_working_seconds, 3 * 60 * 60)
        self.assertEqual(attendance.first_login, start)
        self.assertEqual(
            attendance.last_logout, start + timedelta(hours=3)
        )
        self.assertEqual(attendance.status, Attendance.Status.PRESENT)


class AttendanceSessionFilterTests(TestCase):
    def test_employee_attendance_hides_registered_device_identifier(self):
        employee_group, _ = Group.objects.get_or_create(name="Employee")
        user = User.objects.create_user(
            username="attendance-employee",
            password="SafeTestPassword123!",
        )
        user.groups.add(employee_group)
        employee = Employee.objects.create(
            employee_id="PRIVATE-001",
            full_name="Private Employee",
            email="private@example.com",
            department="Operations",
            user=user,
        )
        device = RegisteredDevice.objects.create(
            employee=employee,
            device_identifier="private-device-id",
            last_seen_at=timezone.now(),
        )
        record = Attendance.objects.create(
            employee=employee,
            date=timezone.localdate(),
            status=Attendance.Status.INCOMPLETE,
        )
        AttendanceSession.objects.create(
            attendance=record,
            device=device,
            login_time=timezone.now(),
        )
        client = APIClient()
        client.force_authenticate(user)

        response = client.get("/api/attendance/")

        self.assertEqual(response.status_code, 200)
        session = response.data["results"][0]["sessions"][0]
        self.assertNotIn("device_identifier", session)
        self.assertIsNotNone(session["device_last_seen_at"])

    def test_session_filters_match_date_employee_and_closed_state(self):
        manager = User.objects.create_user(
            username="session-manager",
            password="SafeTestPassword123!",
            is_staff=True,
        )
        employee = Employee.objects.create(
            employee_id="FILTER-001",
            full_name="Filtered Employee",
            email="filtered@example.com",
            department="Operations",
        )
        today = timezone.localdate()
        today_record = Attendance.objects.create(
            employee=employee,
            date=today,
            status=Attendance.Status.PRESENT,
        )
        yesterday_record = Attendance.objects.create(
            employee=employee,
            date=today - timedelta(days=1),
            status=Attendance.Status.PRESENT,
        )
        now = timezone.now()
        AttendanceSession.objects.create(
            attendance=today_record,
            login_time=now - timedelta(hours=2),
            logout_time=now - timedelta(hours=1),
            working_seconds=3600,
            is_closed=True,
        )
        AttendanceSession.objects.create(
            attendance=yesterday_record,
            login_time=now - timedelta(days=1, hours=2),
        )

        client = APIClient()
        client.force_authenticate(manager)
        response = client.get(
            "/api/sessions/",
            {
                "date": today.isoformat(),
                "employee": employee.employee_id,
                "is_closed": "true",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertTrue(response.data["results"][0]["is_closed"])

    def test_attendance_can_be_filtered_by_month_and_year(self):
        manager = User.objects.create_user(
            username="monthly-manager",
            password="SafeTestPassword123!",
            is_staff=True,
        )
        employee = Employee.objects.create(
            employee_id="MONTH-001",
            full_name="Monthly Employee",
            email="monthly@example.com",
            department="Operations",
        )
        for day in ("2026-12-01", "2026-12-22", "2026-11-30"):
            Attendance.objects.create(
                employee=employee,
                date=day,
                status=Attendance.Status.PRESENT,
            )

        client = APIClient()
        client.force_authenticate(manager)
        response = client.get(
            "/api/attendance/",
            {"month": 12, "year": 2026, "page_size": 100},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)
        self.assertTrue(all(
            record["date"].startswith("2026-12-")
            for record in response.data["results"]
        ))

    def test_month_filter_rejects_missing_or_invalid_values(self):
        manager = User.objects.create_user(
            username="monthly-validation-manager",
            password="SafeTestPassword123!",
            is_staff=True,
        )
        client = APIClient()
        client.force_authenticate(manager)

        missing_year = client.get("/api/attendance/", {"month": 12})
        invalid_month = client.get(
            "/api/attendance/",
            {"month": 13, "year": 2026},
        )

        self.assertEqual(missing_year.status_code, 400)
        self.assertEqual(invalid_month.status_code, 400)


class AttendanceSessionReasonTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="reason-employee",
            password="SafeTestPassword123!",
        )
        self.employee = Employee.objects.create(
            employee_id="REASON-001",
            full_name="Reason Employee",
            email="reason@example.com",
            department="Operations",
            user=self.user,
        )
        self.device = RegisteredDevice.objects.create(
            employee=self.employee,
            device_identifier="reason-device",
            last_seen_at=timezone.now(),
        )
        self.record = Attendance.objects.create(
            employee=self.employee,
            date=timezone.localdate(),
            status=Attendance.Status.INCOMPLETE,
        )
        self.session = AttendanceSession.objects.create(
            attendance=self.record,
            device=self.device,
            login_time=timezone.now() - timedelta(minutes=5),
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    @override_settings(WIFI_SESSION_GRACE_SECONDS=60)
    def test_employee_can_record_break_reason_and_close_session(self):
        response = self.client.post(
            f"/api/sessions/{self.session.pk}/reason/",
            {"reason": "BREAK"},
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.session.refresh_from_db()
        self.assertTrue(self.session.is_closed)
        self.assertEqual(self.session.end_reason, "BREAK")
        self.assertFalse(self.session.is_day_complete)
        self.assertIsNotNone(self.session.reason_recorded_at)
        self.assertGreater(self.session.working_seconds, 0)
        self.record.refresh_from_db()
        self.assertFalse(self.record.day_complete)
        self.assertIsNone(self.record.day_completed_at)

    def test_employee_can_record_reason_for_an_already_closed_session(self):
        self.session.logout_time = timezone.now()
        self.session.working_seconds = 300
        self.session.is_closed = True
        self.session.save(update_fields=[
            "logout_time",
            "working_seconds",
            "is_closed",
        ])

        response = self.client.post(
            f"/api/sessions/{self.session.pk}/reason/",
            {"reason": "BREAK"},
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.session.refresh_from_db()
        self.assertEqual(self.session.end_reason, "BREAK")
        self.assertIsNotNone(self.session.reason_recorded_at)

    @override_settings(WIFI_SESSION_GRACE_SECONDS=60)
    def test_day_complete_confirmation_allows_a_new_session_on_reconnect(self):
        response = self.client.post(
            f"/api/sessions/{self.session.pk}/reason/",
            {
                "reason": "DAY_COMPLETE",
                "is_day_complete": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.record.refresh_from_db()
        self.assertTrue(self.record.day_complete)
        self.assertIsNotNone(self.record.day_completed_at)

        event = SimpleNamespace(
            device=self.device,
            event_time=timezone.now(),
            event_type="CONNECTED",
            EventType=SimpleNamespace(
                CONNECTED="CONNECTED",
                DISCONNECTED="DISCONNECTED",
                HEARTBEAT="HEARTBEAT",
            ),
        )
        process_wifi_event(event)

        self.assertEqual(
            AttendanceSession.objects.filter(attendance=self.record).count(),
            2,
        )

    @override_settings(WIFI_SESSION_GRACE_SECONDS=60)
    def test_connected_event_after_day_complete_starts_a_new_session(self):
        self.record.day_complete = True
        self.record.day_completed_at = timezone.now()
        self.record.save(update_fields=[
            "day_complete",
            "day_completed_at",
        ])
        self.session.logout_time = timezone.now()
        self.session.working_seconds = 300
        self.session.is_closed = True
        self.session.is_day_complete = True
        self.session.end_reason = "DAY_COMPLETE"
        self.session.save(update_fields=[
            "logout_time",
            "working_seconds",
            "is_closed",
            "is_day_complete",
            "end_reason",
        ])

        event = SimpleNamespace(
            device=self.device,
            event_time=timezone.now(),
            event_type="CONNECTED",
            EventType=SimpleNamespace(
                CONNECTED="CONNECTED",
                DISCONNECTED="DISCONNECTED",
                HEARTBEAT="HEARTBEAT",
            ),
        )
        process_wifi_event(event)

        self.record.refresh_from_db()
        self.assertFalse(self.record.day_complete)
        self.assertIsNone(self.record.day_completed_at)
        self.assertEqual(
            AttendanceSession.objects.filter(attendance=self.record).count(),
            2,
        )
        self.assertTrue(
            AttendanceSession.objects.filter(
                attendance=self.record,
                is_closed=False,
            ).exists()
        )

    def test_personal_and_other_reasons_require_detail(self):
        response = self.client.post(
            f"/api/sessions/{self.session.pk}/reason/",
            {"reason": "PERSONAL"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("reason_detail", response.data)

class AbsentAttendanceTests(TestCase):
    def test_materialize_absences_for_completed_workdays_but_not_sundays(self):
        employee = Employee.objects.create(
            employee_id="ABSENT-001",
            full_name="Absent Employee",
            email="absent@example.com",
            department="Operations",
        )
        today = timezone.localdate()
        workday = today - timedelta(days=1)
        while workday.weekday() == 6:
            workday -= timedelta(days=1)
        sunday = workday - timedelta(days=(workday.weekday() + 1) % 7)
        old_created_at = timezone.make_aware(
            datetime.combine(workday - timedelta(days=1), time.min),
            timezone.get_current_timezone(),
        )
        Employee.objects.filter(pk=employee.pk).update(
            created_at=old_created_at
        )

        call_command(
            "materialize_absent_attendance",
            "--date",
            workday.isoformat(),
        )
        call_command(
            "materialize_absent_attendance",
            "--date",
            workday.isoformat(),
        )
        call_command(
            "materialize_absent_attendance",
            "--date",
            sunday.isoformat(),
        )

        records = Attendance.objects.filter(employee=employee)
        self.assertEqual(records.count(), 1)
        self.assertEqual(records.get().date, workday)
        self.assertEqual(records.get().status, Attendance.Status.ABSENT)
