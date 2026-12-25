"""Automated tests for this app's behavior.
"""

from datetime import datetime, time
from unittest.mock import patch

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.test.utils import override_settings
from rest_framework.test import APIClient
from django.utils import timezone

from attendance.models import Attendance
from core.models import AuditLog
from employees.models import Employee, RegisteredDevice


class DashboardAndReportTests(TestCase):
    def setUp(self):
        admin = User.objects.create_user(
            username="report-admin",
            password="SafeTestPassword123!",
            is_staff=True,
        )
        self.client = APIClient()
        self.client.force_authenticate(admin)
        self.present_employee = Employee.objects.create(
            employee_id="RPT-001",
            full_name="Report Present",
            email="present@example.com",
            department="Engineering",
        )
        self.incomplete_employee = Employee.objects.create(
            employee_id="RPT-002",
            full_name="Report Incomplete",
            email="incomplete@example.com",
            department="Operations",
        )

    def test_dashboard_and_report_aggregates_use_database_attendance(self):
        today = timezone.localdate()
        Attendance.objects.create(
            employee=self.present_employee,
            date=today,
            status=Attendance.Status.PRESENT,
            total_working_seconds=8 * 60 * 60,
        )
        Attendance.objects.create(
            employee=self.incomplete_employee,
            date=today,
            status=Attendance.Status.INCOMPLETE,
            total_working_seconds=60 * 60,
        )

        dashboard = self.client.get("/api/dashboard/")
        self.assertEqual(dashboard.status_code, 200)
        settings = self.client.get("/api/settings/")
        self.assertEqual(settings.status_code, 200)
        self.assertEqual(settings.data["pending_event_count"], 0)
        self.assertEqual(settings.data["attendance_working_days"], [0, 1, 2, 3, 4, 5])
        self.assertEqual(dashboard.data["total_employees"], 2)
        self.assertEqual(dashboard.data["present_today"], 2)
        self.assertEqual(dashboard.data["absent_today"], 0)
        self.assertEqual(dashboard.data["average_working_hours"], 4.5)

        for period, length in (("daily", 7), ("weekly", 8), ("monthly", 12)):
            report = self.client.get(f"/api/reports/?period={period}")
            self.assertEqual(report.status_code, 200)
            self.assertEqual(len(report.data["records"]), length)
            self.assertEqual(
                sum(row["present_days"] for row in report.data["records"]), 1
            )
            self.assertEqual(
                sum(row["incomplete_days"] for row in report.data["records"]), 1
            )
        self.assertEqual(
            self.client.get("/api/reports/?period=yearly").status_code, 400
        )
        csv_report = self.client.get(
            "/api/reports/?period=daily&export=csv"
        )
        self.assertEqual(csv_report.status_code, 200)
        self.assertEqual(csv_report["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("Present employee-days", csv_report.content.decode())

    def test_employee_can_login_with_mobile_number_and_admin_with_username(self):
        employee_group, _ = Group.objects.get_or_create(name="Employee")
        employee_user = User.objects.create_user(
            username="mobile-employee",
            password="SafeTestPassword123!",
        )
        employee_user.groups.add(employee_group)
        Employee.objects.create(
            employee_id="MOBILE-001",
            full_name="Mobile Employee",
            mobile_number="+91 98765 43210",
            email="mobile@example.com",
            department="Operations",
            user=employee_user,
        )

        with patch(
            "core.authentication.ensure_local_wifi_monitor_thread"
        ):
            mobile_login = APIClient().post("/api/token/", {
                "username": "9876543210",
                "password": "SafeTestPassword123!",
            })
        admin_login = APIClient().post("/api/token/", {
            "username": "report-admin",
            "password": "SafeTestPassword123!",
        })

        self.assertEqual(mobile_login.status_code, 200, mobile_login.content)
        self.assertEqual(admin_login.status_code, 200, admin_login.content)

    @override_settings(
        WIFI_LOCAL_MONITOR_ENABLED=True,
        WIFI_LOCAL_MONITOR_INTERFACE="Wi-Fi",
        WIFI_LOCAL_MONITOR_OFFICE_SUBNET="192.168.1.0/24",
        WIFI_LOCAL_MONITOR_DEVICE_IDENTIFIER="",
        WIFI_SESSION_GRACE_SECONDS=60,
        WIFI_LOCAL_MONITOR_HEARTBEAT_SECONDS=30,
    )
    def test_employee_login_starts_attendance_only_for_registered_laptop(self):
        employee_group, _ = Group.objects.get_or_create(name="Employee")
        matching_user = User.objects.create_user(
            username="matching-laptop-user",
            password="SafeTestPassword123!",
        )
        matching_user.groups.add(employee_group)
        matching_employee = Employee.objects.create(
            employee_id="LOGIN-001",
            full_name="Matching Employee",
            mobile_number="9876500001",
            email="matching@example.com",
            department="Operations",
            user=matching_user,
        )
        mismatch_user = User.objects.create_user(
            username="mismatch-laptop-user",
            password="SafeTestPassword123!",
        )
        mismatch_user.groups.add(employee_group)
        Employee.objects.create(
            employee_id="LOGIN-002",
            full_name="Mismatch Employee",
            mobile_number="9876500002",
            email="mismatch@example.com",
            department="Operations",
            user=mismatch_user,
        )
        observation = type(
            "Observation",
            (),
            {
                "connected": True,
                "device_identifier": "02-00-00-00-00-01",
            },
        )()

        with patch(
            "core.authentication.LocalWifiAttendanceMonitor"
        ) as monitor_class, patch(
            "core.authentication.ensure_local_wifi_monitor_thread"
        ) as monitor_thread:
            monitor = monitor_class.return_value
            monitor.check.return_value = (observation, None)
            monitor.run_once.return_value = observation
            matching_login = APIClient().post("/api/token/", {
                "username": "9876500001",
                "password": "SafeTestPassword123!",
            })

            self.assertEqual(matching_login.status_code, 200)
            self.assertEqual(
                matching_login.data["attendance_status"],
                "attendance_confirmed",
            )
            monitor.run_once.assert_called_once_with()
            monitor_thread.assert_called_once_with()
            matching_device = RegisteredDevice.objects.get(
                device_identifier="02-00-00-00-00-01"
            )
            self.assertEqual(matching_device.employee, matching_employee)
            self.assertTrue(matching_device.is_active)

            monitor.reset_mock()
            monitor_thread.reset_mock()
            monitor.check.return_value = (observation, matching_device)
            monitor.run_once.return_value = observation
            mismatch_login = APIClient().post("/api/token/", {
                "username": "9876500002",
                "password": "SafeTestPassword123!",
            })

            self.assertEqual(mismatch_login.status_code, 200)
            self.assertEqual(
                mismatch_login.data["attendance_status"],
                "device_mismatch",
            )
            monitor.run_once.assert_not_called()
            monitor_thread.assert_not_called()

            monitor.reset_mock()
            observation.connected = False
            monitor.check.return_value = (observation, None)
            outside_login = APIClient().post("/api/token/", {
                "username": "9876500001",
                "password": "SafeTestPassword123!",
            })

            self.assertEqual(outside_login.status_code, 200)
            self.assertEqual(
                outside_login.data["attendance_status"],
                "outside_office",
            )
            monitor.run_once.assert_not_called()
            monitor_thread.assert_not_called()

    @override_settings(
        ATTENDANCE_SHIFT_START_TIME=time(10, 0),
        ATTENDANCE_SHIFT_END_TIME=time(18, 0),
        ATTENDANCE_LATE_GRACE_MINUTES=15,
        ATTENDANCE_WORKING_DAYS=(0, 1, 2, 3, 4, 5, 6),
    )
    def test_arrival_after_grace_is_reported_as_late(self):
        today = timezone.localdate()
        on_time = timezone.make_aware(
            datetime.combine(today, time(10, 15))
        )
        late = timezone.make_aware(
            datetime.combine(today, time(10, 15, 1))
        )
        Attendance.objects.create(
            employee=self.present_employee,
            date=today,
            status=Attendance.Status.PRESENT,
            first_login=on_time,
        )
        Attendance.objects.create(
            employee=self.incomplete_employee,
            date=today,
            status=Attendance.Status.INCOMPLETE,
            first_login=late,
        )

        report = self.client.get("/api/reports/?period=daily")
        self.assertEqual(report.status_code, 200)
        today_row = next(
            row for row in report.data["records"]
            if row["label"] == today.strftime("%b %d")
        )
        attendance = self.client.get(
            "/api/attendance/",
            {"date": today.isoformat(), "page_size": 100},
        )
        settings_response = self.client.get("/api/settings/")

        self.assertEqual(today_row["late_days"], 1)
        self.assertEqual(settings_response.data["attendance_shift_start_time"], "10:00")
        self.assertEqual(settings_response.data["attendance_shift_end_time"], "18:00")
        self.assertEqual(settings_response.data["attendance_late_grace_minutes"], 15)
        late_flags = {
            row["employee_code"]: row["is_late"]
            for row in attendance.data["results"]
        }
        self.assertFalse(late_flags[self.present_employee.employee_id])
        self.assertTrue(late_flags[self.incomplete_employee.employee_id])


class JwtLogoutTests(TestCase):
    def test_login_and_logout_blacklists_refresh_token(self):
        User.objects.create_user(
            username="admin",
            password="SafeTestPassword123!",
            is_staff=True,
        )
        client = APIClient()
        login_response = client.post("/api/token/", {
            "username": "admin",
            "password": "SafeTestPassword123!",
        })
        self.assertEqual(login_response.status_code, 200)
        access = login_response.data["access"]
        refresh = login_response.data["refresh"]

        client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        logout_response = client.post(
            "/api/logout/", {"refresh": refresh}, format="json"
        )
        self.assertEqual(logout_response.status_code, 205)

        refresh_response = client.post(
            "/api/token/refresh/", {"refresh": refresh}, format="json"
        )
        self.assertEqual(refresh_response.status_code, 401)


class ProfileAndPasswordTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="profile-user",
            password="SafeTestPassword123!",
            email="profile@example.com",
        )
        self.client = APIClient()

    def test_profile_can_be_updated_without_changing_role(self):
        self.client.force_authenticate(self.user)

        response = self.client.patch("/api/profile/", {
            "first_name": "Asha",
            "last_name": "Rao",
            "email": "asha.rao@example.com",
            "role": "Admin",
        }, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["first_name"], "Asha")
        self.assertEqual(response.data["role"], "Unassigned")
        self.assertTrue(
            AuditLog.objects.filter(
                actor=self.user,
                action=AuditLog.Action.UPDATE,
                changes=["email", "first_name", "last_name"],
            ).exists()
        )
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_staff)
        self.assertFalse(self.user.is_superuser)

    def test_profile_rejects_another_users_email(self):
        User.objects.create_user(
            username="other-profile",
            password="SafeTestPassword123!",
            email="used@example.com",
        )
        self.client.force_authenticate(self.user)

        response = self.client.patch("/api/profile/", {
            "email": "used@example.com",
        }, format="json")

        self.assertEqual(response.status_code, 400)

    def test_password_change_validates_and_revokes_refresh_tokens(self):
        login = self.client.post("/api/token/", {
            "username": "profile-user",
            "password": "SafeTestPassword123!",
        })
        self.assertEqual(login.status_code, 200)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {login.data['access']}"
        )

        changed = self.client.post("/api/password/change/", {
            "current_password": "SafeTestPassword123!",
            "new_password": "DifferentSafePassword456!",
            "confirm_password": "DifferentSafePassword456!",
        }, format="json")

        self.assertEqual(changed.status_code, 204)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("DifferentSafePassword456!"))
        self.assertTrue(
            AuditLog.objects.filter(
                actor=self.user,
                action=AuditLog.Action.PASSWORD_CHANGE,
            ).exists()
        )
        refresh = self.client.post("/api/token/refresh/", {
            "refresh": login.data["refresh"],
        }, format="json")
        self.assertEqual(refresh.status_code, 401)


class EmployeeRegistrationTests(TestCase):
    def setUp(self):
        self.employee = Employee.objects.create(
            employee_id="SIGNUP-001",
            full_name="Registered Employee",
            email="signup@example.com",
            department="Operations",
        )

    def test_registration_links_an_existing_employee_with_employee_role(self):
        response = APIClient().post("/api/register/", {
            "employee_id": "SIGNUP-001",
            "email": "signup@example.com",
            "username": "new-employee",
            "password": "NewEmployeePassword123!",
            "confirm_password": "NewEmployeePassword123!",
        }, format="json")

        self.assertEqual(response.status_code, 201, response.content)
        user = User.objects.get(username="new-employee")
        self.assertTrue(user.check_password("NewEmployeePassword123!"))
        self.assertTrue(user.groups.filter(name="Employee").exists())
        self.assertTrue(
            AuditLog.objects.filter(
                actor=user,
                action=AuditLog.Action.REGISTER,
            ).exists()
        )
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.user, user)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_registration_does_not_create_unverified_or_duplicate_employee_accounts(self):
        client = APIClient()
        payload = {
            "employee_id": "SIGNUP-001",
            "email": "wrong@example.com",
            "username": "unverified",
            "password": "NewEmployeePassword123!",
            "confirm_password": "NewEmployeePassword123!",
        }
        invalid = client.post("/api/register/", payload, format="json")
        self.assertEqual(invalid.status_code, 400)
        self.assertFalse(User.objects.filter(username="unverified").exists())

        payload["email"] = "signup@example.com"
        payload["username"] = "verified"
        valid = client.post("/api/register/", payload, format="json")
        self.assertEqual(valid.status_code, 201, valid.content)
        payload["username"] = "second-account"
        duplicate = client.post("/api/register/", payload, format="json")
        self.assertEqual(duplicate.status_code, 400)
        self.assertFalse(User.objects.filter(username="second-account").exists())


class AdminRegistrationTests(TestCase):
    def test_first_admin_registration_creates_staff_admin_account(self):
        response = APIClient().post("/api/admin/register/", {
            "username": "first-admin",
            "email": "admin@example.com",
            "password": "FirstAdminPassword123!",
            "confirm_password": "FirstAdminPassword123!",
        }, format="json")

        self.assertEqual(response.status_code, 201, response.content)
        user = User.objects.get(username="first-admin")
        self.assertTrue(user.check_password("FirstAdminPassword123!"))
        self.assertTrue(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.groups.filter(name="Admin").exists())
        self.assertTrue(
            AuditLog.objects.filter(
                actor=user,
                action=AuditLog.Action.REGISTER,
            ).exists()
        )

    def test_admin_registration_is_disabled_after_an_admin_exists(self):
        User.objects.create_user(
            username="existing-admin",
            password="ExistingAdminPassword123!",
            is_staff=True,
        )

        response = APIClient().post("/api/admin/register/", {
            "username": "second-admin",
            "email": "second-admin@example.com",
            "password": "SecondAdminPassword123!",
            "confirm_password": "SecondAdminPassword123!",
        }, format="json")

        self.assertEqual(response.status_code, 403)
        self.assertFalse(User.objects.filter(username="second-admin").exists())
