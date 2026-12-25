"""Runs the local Wi-Fi monitor loop.
"""

import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from wifi_integration.local_monitor import (
    LocalWifiAttendanceMonitor,
    MonitorStateError,
)


class Command(BaseCommand):
    help = "Monitor one configured local Wi-Fi adapter and record attendance events."

    def add_arguments(self, parser):
        parser.add_argument(
            "--check",
            action="store_true",
            help="Inspect the interface and registered-device mapping without recording events.",
        )
        parser.add_argument(
            "--once",
            action="store_true",
            help="Scan once and process any queued events, then exit.",
        )

    def handle(self, *args, **options):
        monitor = LocalWifiAttendanceMonitor(
            interface_name=settings.WIFI_LOCAL_MONITOR_INTERFACE,
            office_subnet=settings.WIFI_LOCAL_MONITOR_OFFICE_SUBNET,
            state_file=settings.WIFI_LOCAL_MONITOR_STATE_FILE,
            grace_seconds=settings.WIFI_SESSION_GRACE_SECONDS,
            heartbeat_seconds=settings.WIFI_LOCAL_MONITOR_HEARTBEAT_SECONDS,
            configured_device_identifier=(
                settings.WIFI_LOCAL_MONITOR_DEVICE_IDENTIFIER
            ),
        )
        if options["check"]:
            self._check(monitor)
            return
        if not settings.WIFI_LOCAL_MONITOR_ENABLED:
            raise CommandError(
                "Local Wi-Fi monitoring is disabled. Configure WIFI_LOCAL_MONITOR_* "
                "in backend/.env before running this command."
            )

        if options["once"]:
            try:
                self._run_once(monitor)
            except DatabaseError as exc:
                raise CommandError(
                    f"Database unavailable; queued events were retained: {exc}"
                ) from exc
            return

        self.stdout.write("Local Wi-Fi attendance monitor is running.")
        while True:
            try:
                self._run_once(monitor)
            except DatabaseError as exc:
                self.stderr.write(
                    self.style.WARNING(
                        "Database unavailable; local monitor state is queued "
                        f"for retry: {exc}"
                    )
                )
            time.sleep(settings.WIFI_LOCAL_MONITOR_POLL_SECONDS)

    def _check(self, monitor):
        try:
            observation, device = monitor.check()
        except (DatabaseError, OSError, RuntimeError, ValueError) as exc:
            raise CommandError(f"Wi-Fi monitor check failed: {exc}") from exc
        self.stdout.write(f"Interface: {settings.WIFI_LOCAL_MONITOR_INTERFACE}")
        self.stdout.write(f"Authorized subnet: {settings.WIFI_LOCAL_MONITOR_OFFICE_SUBNET}")
        self.stdout.write(f"State: {observation.detail}")
        if observation.ipv4_address:
            self.stdout.write(f"IPv4: {observation.ipv4_address}")
        if observation.connected and device is not None:
            self.stdout.write(
                f"Registered device: {device.device_identifier} "
                f"({device.employee.employee_id})"
            )
            return
        if observation.connected:
            raise CommandError(
                "The office network is detected, but its device is not uniquely "
                "registered to an active employee."
            )
        if observation.connected is None:
            raise CommandError("The configured Wi-Fi state could not be verified.")

    def _run_once(self, monitor):
        try:
            observation = monitor.run_once()
        except (MonitorStateError, OSError, RuntimeError, ValueError) as exc:
            raise CommandError(f"Local Wi-Fi monitoring failed: {exc}") from exc
        if observation.connected is None:
            self.stderr.write(self.style.WARNING(observation.detail))
