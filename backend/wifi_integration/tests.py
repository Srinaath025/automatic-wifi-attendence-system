"""Automated tests for this app's behavior.
"""

import hashlib
import hmac
import io
import json
from datetime import timedelta
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from attendance.models import Attendance, AttendanceSession
from employees.models import Employee, RegisteredDevice
from .models import WiFiEvent
from .processing import reconcile_stale_sessions


@override_settings(WIFI_EVENT_PROVIDER="hmac_webhook", WIFI_EVENT_SECRET="test-signing-secret")
class WiFiWebhookTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.employee = Employee.objects.create(
            employee_id="EMP-100",
            full_name="Asha Rao",
            email="asha@example.com",
            department="Engineering",
        )
        self.device = RegisteredDevice.objects.create(
            employee=self.employee,
            device_identifier="router-client-100",
        )

    def send_event(self, event_id, event_type, event_time, status=201):
        payload = {
            "event_id": event_id,
            "device_identifier": self.device.device_identifier,
            "event_type": event_type,
            "event_time": event_time.isoformat(),
        }
        body = json.dumps(payload).encode("utf-8")
        digest = hmac.new(
            b"test-signing-secret", body, hashlib.sha256
        ).hexdigest()
        response = self.client.post(
            "/api/wifi/webhook/",
            data=body,
            content_type="application/json",
            HTTP_X_WIFI_SIGNATURE=f"sha256={digest}",
        )
        self.assertEqual(response.status_code, status, response.content)
        return response

    def test_connect_disconnect_and_reconnect_calculates_working_time(self):
        now = timezone.now().replace(microsecond=0)
        self.send_event("evt-connect-1", "CONNECTED", now - timedelta(hours=4))
        self.send_event("evt-disconnect-1", "DISCONNECTED", now - timedelta(hours=3))
        self.send_event("evt-connect-2", "CONNECTED", now - timedelta(hours=2))
        self.send_event("evt-disconnect-2", "DISCONNECTED", now)

        record = Attendance.objects.get(employee=self.employee)
        self.assertEqual(record.sessions.count(), 2)
        self.assertEqual(record.total_working_seconds, 3 * 60 * 60)
        self.assertEqual(record.status, Attendance.Status.PRESENT)
        self.assertEqual(record.first_login, now - timedelta(hours=4))
        self.assertEqual(record.last_logout, now)
        self.assertTrue(all(session.is_closed for session in record.sessions.all()))

    def test_duplicate_event_is_rejected_and_does_not_duplicate_session(self):
        now = timezone.now().replace(microsecond=0)
        self.send_event("evt-duplicate", "CONNECTED", now)
        self.send_event("evt-duplicate", "CONNECTED", now, status=409)

        self.assertEqual(WiFiEvent.objects.filter(event_id="evt-duplicate").count(), 1)
        self.assertEqual(AttendanceSession.objects.count(), 1)

    def test_delayed_out_of_order_connect_does_not_reopen_closed_session(self):
        now = timezone.now().replace(microsecond=0)
        self.send_event("evt-new-connect", "CONNECTED", now - timedelta(minutes=20))
        self.send_event("evt-new-disconnect", "DISCONNECTED", now - timedelta(minutes=10))
        self.send_event("evt-delayed-connect", "CONNECTED", now - timedelta(minutes=30))

        self.assertEqual(AttendanceSession.objects.count(), 1)
        session = AttendanceSession.objects.get()
        self.assertTrue(session.is_closed)
        self.assertEqual(session.logout_time, now - timedelta(minutes=10))
        self.assertEqual(session.working_seconds, 10 * 60)

    def test_failed_event_processing_is_saved_and_retried(self):
        event_time = timezone.now().replace(microsecond=0)
        payload = {
            "event_id": "evt-processing-retry",
            "device_identifier": self.device.device_identifier,
            "event_type": "CONNECTED",
            "event_time": event_time.isoformat(),
        }
        body = json.dumps(payload).encode("utf-8")
        digest = hmac.new(
            b"test-signing-secret", body, hashlib.sha256
        ).hexdigest()
        self.client.raise_request_exception = False
        with patch(
            "wifi_integration.views.process_wifi_event",
            side_effect=RuntimeError("temporary processor failure"),
        ):
            response = self.client.post(
                "/api/wifi/webhook/",
                data=body,
                content_type="application/json",
                HTTP_X_WIFI_SIGNATURE=f"sha256={digest}",
            )

        self.assertEqual(response.status_code, 500)
        event = WiFiEvent.objects.get(event_id="evt-processing-retry")
        self.assertFalse(event.is_processed)
        output = io.StringIO()
        call_command("process_pending_wifi_events", stdout=output)

        event.refresh_from_db()
        self.assertTrue(event.is_processed)
        self.assertEqual(AttendanceSession.objects.count(), 1)
        self.assertIn("Processed 1", output.getvalue())

    def test_invalid_signature_and_unregistered_device_are_rejected(self):
        payload = {
            "event_id": "evt-invalid-signature",
            "device_identifier": self.device.device_identifier,
            "event_type": "CONNECTED",
            "event_time": timezone.now().isoformat(),
        }
        response = self.client.post(
            "/api/wifi/webhook/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_X_WIFI_SIGNATURE="sha256=invalid",
        )
        self.assertEqual(response.status_code, 401)

        payload["event_id"] = "evt-unregistered"
        payload["device_identifier"] = "unknown"
        body = json.dumps(payload).encode("utf-8")
        digest = hmac.new(
            b"test-signing-secret", body, hashlib.sha256
        ).hexdigest()
        response = self.client.post(
            "/api/wifi/webhook/",
            data=body,
            content_type="application/json",
            HTTP_X_WIFI_SIGNATURE=f"sha256={digest}",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(WiFiEvent.objects.count(), 0)

    def test_event_time_requires_timezone_offset(self):
        payload = {
            "event_id": "evt-naive-time",
            "device_identifier": self.device.device_identifier,
            "event_type": "CONNECTED",
            "event_time": timezone.now().replace(tzinfo=None).isoformat(),
        }
        body = json.dumps(payload).encode("utf-8")
        digest = hmac.new(
            b"test-signing-secret", body, hashlib.sha256
        ).hexdigest()

        response = self.client.post(
            "/api/wifi/webhook/",
            data=body,
            content_type="application/json",
            HTTP_X_WIFI_SIGNATURE=f"sha256={digest}",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(WiFiEvent.objects.count(), 0)

    def test_stale_session_reconciliation_closes_after_grace_period(self):
        last_seen = timezone.now() - timedelta(hours=1)
        self.send_event("evt-stale-connect", "CONNECTED", last_seen)

        closed = reconcile_stale_sessions(
            now=last_seen + timedelta(minutes=20),
            grace_seconds=15 * 60,
        )

        session = AttendanceSession.objects.get()
        self.assertEqual(closed, 1)
        self.assertTrue(session.is_closed)
        self.assertEqual(session.logout_time, last_seen + timedelta(minutes=5))
        self.assertEqual(session.working_seconds, 5 * 60)
        self.assertEqual(
            Attendance.objects.get().status, Attendance.Status.PRESENT
        )

    def test_disconnect_at_midnight_closes_previous_day_without_zero_length_session(self):
        tz = timezone.get_current_timezone()
        today_midnight = timezone.localtime(
            timezone.now(), tz
        ).replace(hour=0, minute=0, second=0, microsecond=0)
        login_time = today_midnight - timedelta(hours=1)
        self.send_event("evt-midnight-connect", "CONNECTED", login_time)
        self.send_event(
            "evt-midnight-disconnect", "DISCONNECTED", today_midnight
        )

        self.assertEqual(AttendanceSession.objects.count(), 1)
        session = AttendanceSession.objects.get()
        self.assertEqual(session.logout_time, today_midnight)
        self.assertTrue(session.is_closed)
