"""Automated tests for this app's behavior.
"""

from django.contrib.auth.models import Group, User
from django.test import TestCase
from rest_framework.test import APIClient

from attendance.models import Attendance
from core.models import AuditLog
from .models import Employee, RegisteredDevice


class EmployeeApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.manager_group, _ = Group.objects.get_or_create(name="Manager")
        self.employee_group, _ = Group.objects.get_or_create(name="Employee")
        self.manager = User.objects.create_user(
            username="manager", password="SafeTestPassword123!"
        )
        self.manager.groups.add(self.manager_group)
        self.employee_user = User.objects.create_user(
            username="employee", password="SafeTestPassword123!"
        )
        self.employee_user.groups.add(self.employee_group)
        self.employee = Employee.objects.create(
            employee_id="EMP-201",
            full_name="Mina Patel",
            email="mina@example.com",
            department="Operations",
            user=self.employee_user,
        )
        self.other_employee = Employee.objects.create(
            employee_id="EMP-202",
            full_name="Noah Shah",
            email="noah@example.com",
            department="Sales",
        )

    def test_manager_can_create_search_and_update_employee(self):
        self.client.force_authenticate(self.manager)
        response = self.client.post("/api/employees/", {
            "employee_id": "EMP-203",
            "full_name": "Ari Sen",
            "mobile_number": "+91 98765 43210",
            "email": "ari@example.com",
            "department": "Engineering",
            "designation": "Developer",
        })
        self.assertEqual(response.status_code, 201, response.content)
        employee_id = response.data["id"]
        self.assertEqual(Employee.objects.filter(employee_id="EMP-203").count(), 1)
        self.assertEqual(response.data["mobile_number"], "+91 98765 43210")
        self.assertEqual(response.data["designation"], "Developer")
        self.assertTrue(
            AuditLog.objects.filter(
                actor=self.manager,
                action=AuditLog.Action.CREATE,
                entity_type="Employee",
                entity_id=str(employee_id),
            ).exists()
        )

        response = self.client.get("/api/employees/?search=Ari")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

        response = self.client.patch(
            f"/api/employees/{employee_id}/",
            {"department": "Product"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["department"], "Product")
        response = self.client.patch(
            f"/api/employees/{employee_id}/",
            {"is_active": False},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["is_active"])

    def test_manager_can_create_employee_with_generated_id_and_login_credentials(self):
        self.client.force_authenticate(self.manager)
        response = self.client.post("/api/employees/", {
            "full_name": "Generated Employee",
            "mobile_number": "9876543210",
            "email": "generated@example.com",
            "department": "Operations",
            "designation": "Associate",
            "username": "generated-user",
            "password": "GeneratedPassword123!",
            "confirm_password": "GeneratedPassword123!",
        })

        self.assertEqual(response.status_code, 201, response.content)
        employee = Employee.objects.get(email="generated@example.com")
        self.assertEqual(employee.employee_id, "EMP-203")
        self.assertIsNotNone(employee.user)
        self.assertTrue(employee.user.groups.filter(name="Employee").exists())
        self.assertNotIn("password", response.data)
        self.assertNotIn("confirm_password", response.data)

    def test_next_employee_id_uses_sequential_emp_format(self):
        Employee.objects.create(
            employee_id="EMP-004",
            full_name="Existing Employee",
            email="existing@example.com",
            department="Operations",
        )
        self.client.force_authenticate(self.manager)

        response = self.client.get("/api/employees/next-id/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["employee_id"], "EMP-203")

    def test_employee_can_only_read_own_employee_and_attendance_data(self):
        Attendance.objects.create(
            employee=self.employee,
            date="2026-12-21",
            status=Attendance.Status.PRESENT,
        )
        Attendance.objects.create(
            employee=self.other_employee,
            date="2026-12-21",
            status=Attendance.Status.PRESENT,
        )
        RegisteredDevice.objects.create(
            employee=self.employee, device_identifier="employee-device"
        )
        RegisteredDevice.objects.create(
            employee=self.other_employee, device_identifier="other-device"
        )
        self.client.force_authenticate(self.employee_user)

        employees = self.client.get("/api/employees/")
        records = self.client.get("/api/attendance/")
        devices = self.client.get("/api/devices/")
        sessions = self.client.get("/api/sessions/")
        events = self.client.get("/api/wifi/events/")
        profile = self.client.get("/api/profile/")
        audit_logs = self.client.get("/api/audit-logs/")
        self.assertEqual(employees.status_code, 403)
        self.assertEqual(records.data["count"], 1)
        self.assertEqual(devices.status_code, 403)
        self.assertEqual(sessions.status_code, 403)
        self.assertEqual(events.status_code, 403)
        self.assertEqual(profile.data["employee"]["employee_id"], "EMP-201")
        self.assertEqual(len(profile.data["employee"]["devices"]), 1)
        self.assertNotIn(
            "device_identifier",
            profile.data["employee"]["devices"][0],
        )
        self.assertEqual(audit_logs.status_code, 403)

        denied = self.client.post("/api/employees/", {
            "employee_id": "EMP-204",
            "full_name": "Unauthorized",
            "email": "unauthorized@example.com",
            "department": "Operations",
        })
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(Employee.objects.count(), 2)

    def test_employee_id_and_email_are_unique(self):
        self.client.force_authenticate(self.manager)
        duplicate_id = self.client.post("/api/employees/", {
            "employee_id": "EMP-201",
            "full_name": "Duplicate ID",
            "email": "other@example.com",
            "department": "Operations",
        })
        duplicate_email = self.client.post("/api/employees/", {
            "employee_id": "EMP-205",
            "full_name": "Duplicate Email",
            "email": "mina@example.com",
            "department": "Operations",
        })
        self.assertEqual(duplicate_id.status_code, 400)
        self.assertEqual(duplicate_email.status_code, 400)

    def test_device_registration_rejects_duplicate_identifier(self):
        self.client.force_authenticate(self.manager)
        payload = {
            "employee": self.employee.pk,
            "device_identifier": "router-client-201",
            "device_name": "Work phone",
            "device_type": "mobile",
        }
        first = self.client.post("/api/devices/", payload, format="json")
        duplicate = self.client.post("/api/devices/", payload, format="json")
        self.assertEqual(first.status_code, 201, first.content)
        self.assertEqual(duplicate.status_code, 400)

    def test_device_registration_rejects_inactive_employee(self):
        self.client.force_authenticate(self.manager)
        self.other_employee.is_active = False
        self.other_employee.save(update_fields=["is_active"])

        response = self.client.post("/api/devices/", {
            "employee": self.other_employee.pk,
            "device_identifier": "inactive-employee-device",
        }, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertFalse(
            RegisteredDevice.objects.filter(
                device_identifier="inactive-employee-device"
            ).exists()
        )
