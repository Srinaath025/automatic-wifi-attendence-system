"""Django backend module for the Wi-Fi attendance application.
"""

import json
import socket
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import psutil
from django.db import OperationalError
from django.test import TestCase, override_settings
from django.utils import timezone

from attendance.models import Attendance, AttendanceSession
from employees.models import Employee, RegisteredDevice
from wifi_integration.local_monitor import (
    LocalWifiAttendanceMonitor,
    NetworkObservation,
    scan_wifi_interface,
)
from wifi_integration.models import WiFiEvent


class LocalWifiScannerTests(TestCase):
    def test_scans_only_configured_physical_interface_and_authorized_subnet(self):
        interface_addresses = {
            "Wi-Fi": [
                SimpleNamespace(family=socket.AF_INET, address="192.168.1.179"),
                SimpleNamespace(
                    family=psutil.AF_LINK,
                    address="02-00-00-00-00-01",
                ),
            ],
            "vEthernet (WSL)": [
                SimpleNamespace(family=socket.AF_INET, address="192.168.1.20"),
            ],
        }
        with (
            patch(
                "wifi_integration.local_monitor.psutil.net_if_stats",
                return_value={
                    "Wi-Fi": SimpleNamespace(isup=True),
                    "vEthernet (WSL)": SimpleNamespace(isup=True),
                },
            ),
            patch(
                "wifi_integration.local_monitor.psutil.net_if_addrs",
                return_value=interface_addresses,
            ),
        ):
            result = scan_wifi_interface("Wi-Fi", "192.168.1.0/24")
            excluded = scan_wifi_interface(
                "vEthernet (WSL)", "192.168.1.0/24"
            )

        self.assertTrue(result.connected)
        self.assertEqual(result.ipv4_address, "192.168.1.179")
        self.assertEqual(result.device_identifier, "02-00-00-00-00-01")
        self.assertIsNone(excluded.connected)

    def test_other_subnet_and_loopback_do_not_count_as_office_presence(self):
        addresses = {
            "Wi-Fi": [
                SimpleNamespace(family=socket.AF_INET, address="10.0.0.8"),
                SimpleNamespace(family=psutil.AF_LINK, address="02:00:00:00:00:01"),
            ]
        }
        with (
            patch(
                "wifi_integration.local_monitor.psutil.net_if_stats",
                return_value={"Wi-Fi": SimpleNamespace(isup=True)},
            ),
            patch(
                "wifi_integration.local_monitor.psutil.net_if_addrs",
                return_value=addresses,
            ),
        ):
            result = scan_wifi_interface("Wi-Fi", "192.168.1.0/24")
            addresses["Wi-Fi"][0] = SimpleNamespace(
                family=socket.AF_INET,
                address="127.0.0.1",
            )
            loopback = scan_wifi_interface("Wi-Fi", "192.168.1.0/24")

        self.assertFalse(result.connected)
        self.assertFalse(loopback.connected)


class LocalWifiAttendanceMonitorTests(TestCase):
    def setUp(self):
        self.employee = Employee.objects.create(
            employee_id="EMP-LOCAL-1",
            full_name="Local Monitor User",
            email="local-monitor@example.com",
            department="Engineering",
        )
        self.device = RegisteredDevice.objects.create(
            employee=self.employee,
            device_identifier="02:00:00:00:00:01",
        )
        self.observation = NetworkObservation(
            connected=True,
            ipv4_address="192.168.1.179",
            device_identifier="02-00-00-00-00-01",
            detail="Authorized office IPv4 detected.",
        )

    def make_monitor(self, state_file, scanner):
        return LocalWifiAttendanceMonitor(
            interface_name="Wi-Fi",
            office_subnet="192.168.1.0/24",
            state_file=state_file,
            grace_seconds=300,
            heartbeat_seconds=120,
            scanner=scanner,
        )

    def test_grace_period_reconnection_and_working_time(self):
        with TemporaryDirectory() as directory:
            is_connected = [True]
            monitor = self.make_monitor(
                Path(directory) / "monitor-state.json",
                lambda *_: self.observation
                if is_connected[0]
                else NetworkObservation(False, detail="Outside office subnet."),
            )
            start = timezone.now().replace(
                hour=9,
                minute=0,
                second=0,
                microsecond=0,
            )

            monitor.run_once(now=start)
            monitor.run_once(now=start + timedelta(minutes=10))
            is_connected[0] = False
            monitor.run_once(now=start + timedelta(minutes=20))
            is_connected[0] = True
            monitor.run_once(now=start + timedelta(minutes=25))
            monitor.run_once(now=start + timedelta(minutes=35))
            is_connected[0] = False
            monitor.run_once(now=start + timedelta(minutes=45))

        attendance = Attendance.objects.get(employee=self.employee)
        sessions = list(
            AttendanceSession.objects.filter(attendance=attendance).order_by(
                "login_time"
            )
        )
        self.assertEqual(
            len(sessions),
            2,
            [
                (session.login_time, session.logout_time, session.working_seconds)
                for session in sessions
            ],
        )
        self.assertEqual(
            [session.working_seconds for session in sessions],
            [15 * 60, 15 * 60],
        )
        self.assertTrue(all(session.is_closed for session in sessions))
        self.assertEqual(attendance.total_working_seconds, 30 * 60)
        self.assertEqual(
            WiFiEvent.objects.filter(device=self.device).count(),
            6,
        )

    def test_zero_grace_closes_at_next_known_disconnection_scan(self):
        with TemporaryDirectory() as directory:
            is_connected = [True]
            monitor = LocalWifiAttendanceMonitor(
                interface_name="Wi-Fi",
                office_subnet="192.168.1.0/24",
                state_file=Path(directory) / "monitor-state.json",
                grace_seconds=0,
                heartbeat_seconds=1,
                scanner=lambda *_: self.observation
                if is_connected[0]
                else NetworkObservation(False, detail="Outside office subnet."),
            )
            start = timezone.now().replace(microsecond=0)
            monitor.run_once(now=start)
            is_connected[0] = False
            monitor.run_once(now=start + timedelta(seconds=1))

        session = AttendanceSession.objects.get()
        self.assertTrue(session.is_closed)
        self.assertEqual(session.logout_time, start + timedelta(seconds=1))
        self.assertEqual(session.working_seconds, 1)

    def test_unknown_interface_state_does_not_create_a_clock_out(self):
        with TemporaryDirectory() as directory:
            current = [self.observation]
            monitor = self.make_monitor(
                Path(directory) / "monitor-state.json",
                lambda *_: current[0],
            )
            start = timezone.now().replace(microsecond=0)
            monitor.run_once(now=start)
            current[0] = NetworkObservation(
                connected=None,
                detail="Configured interface was not found.",
            )
            monitor.run_once(now=start + timedelta(minutes=20))

        session = AttendanceSession.objects.get()
        self.assertFalse(session.is_closed)
        self.assertEqual(WiFiEvent.objects.count(), 1)

    def test_monitor_thread_is_started_when_the_app_is_ready(self):
        with patch(
            "wifi_integration.local_monitor.ensure_local_wifi_monitor_thread"
        ) as ensure_thread, patch(
            "sys.argv", ["manage.py", "runserver"]
        ), override_settings(WIFI_LOCAL_MONITOR_ENABLED=True):
            from wifi_integration.apps import WifiIntegrationConfig

            config = WifiIntegrationConfig(
                "wifi_integration",
                __import__("wifi_integration"),
            )
            config.ready()

        ensure_thread.assert_called_once_with()

    def test_brief_known_disconnection_does_not_split_the_session(self):
        with TemporaryDirectory() as directory:
            is_connected = [True]
            monitor = self.make_monitor(
                Path(directory) / "monitor-state.json",
                lambda *_: self.observation
                if is_connected[0]
                else NetworkObservation(False, detail="Outside office subnet."),
            )
            start = timezone.now().replace(
                hour=9,
                minute=0,
                second=0,
                microsecond=0,
            )
            monitor.run_once(now=start)
            is_connected[0] = False
            monitor.run_once(now=start + timedelta(minutes=2))
            is_connected[0] = True
            monitor.run_once(now=start + timedelta(minutes=4))
            is_connected[0] = False
            monitor.run_once(now=start + timedelta(minutes=10))

        session = AttendanceSession.objects.get()
        self.assertTrue(session.is_closed)
        self.assertEqual(session.logout_time, start + timedelta(minutes=9))
        self.assertEqual(session.working_seconds, 9 * 60)

    def test_queued_event_survives_database_failure_and_is_retried(self):
        with TemporaryDirectory() as directory:
            state_file = Path(directory) / "monitor-state.json"
            monitor = self.make_monitor(state_file, lambda *_: self.observation)
            start = timezone.now().replace(microsecond=0)
            with patch(
                "wifi_integration.local_monitor.process_wifi_event",
                side_effect=OperationalError("database unavailable"),
            ):
                with self.assertRaises(OperationalError):
                    monitor.run_once(now=start)

            saved_state = json.loads(state_file.read_text(encoding="utf-8"))
            self.assertEqual(len(saved_state["pending_events"]), 1)
            self.assertEqual(AttendanceSession.objects.count(), 0)

            monitor.run_once(now=start + timedelta(seconds=1))

        self.assertEqual(AttendanceSession.objects.count(), 1)
        self.assertEqual(WiFiEvent.objects.count(), 1)
