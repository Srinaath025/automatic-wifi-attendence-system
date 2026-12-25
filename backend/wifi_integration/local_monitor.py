"""Reads local Wi-Fi state and creates events for the configured office subnet.
"""

import ipaddress
import json
import logging
import os
import re
import socket
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import psutil
from django.db import DatabaseError, transaction
from django.utils import timezone

from employees.models import RegisteredDevice
from .models import WiFiEvent
from .processing import process_wifi_event

logger = logging.getLogger(__name__)
_monitor_thread = None
_monitor_thread_lock = threading.Lock()

_VIRTUAL_INTERFACE_MARKERS = (
    "loopback",
    "wsl",
    "vEthernet".lower(),
    "virtual",
    "docker",
    "hyper-v",
    "host-only",
    "bridge",
    "tap-",
    "tun-",
)


class MonitorStateError(RuntimeError):
    pass


@dataclass(frozen=True)
class NetworkObservation:
    connected: bool | None
    ipv4_address: str | None = None
    device_identifier: str | None = None
    detail: str = ""


def _is_excluded_interface(interface_name):
    normalized_name = interface_name.casefold()
    return any(marker.casefold() in normalized_name for marker in _VIRTUAL_INTERFACE_MARKERS)


def _normalize_mac(value):
    normalized = re.sub(r"[^0-9a-f]", "", value.casefold())
    return normalized if len(normalized) == 12 else None


def scan_wifi_interface(interface_name, office_subnet):
    """Inspect only the explicitly configured adapter; unknown is never a disconnect."""
    if not interface_name:
        raise ValueError("A Wi-Fi interface name is required.")
    try:
        network = ipaddress.ip_network(office_subnet, strict=False)
    except ValueError as exc:
        raise ValueError("The office subnet must be a valid IPv4 CIDR.") from exc
    if network.version != 4:
        raise ValueError("The office subnet must be an IPv4 CIDR.")

    if _is_excluded_interface(interface_name):
        return NetworkObservation(
            connected=None,
            detail=f"Configured interface {interface_name!r} is virtual or loopback.",
        )

    try:
        interface_stats = psutil.net_if_stats().get(interface_name)
        addresses = psutil.net_if_addrs().get(interface_name)
    except (OSError, psutil.Error) as exc:
        raise RuntimeError(f"Could not inspect Wi-Fi interface: {exc}") from exc

    if interface_stats is None or addresses is None:
        return NetworkObservation(
            connected=None,
            detail=f"Configured interface {interface_name!r} was not found.",
        )
    if not interface_stats.isup:
        return NetworkObservation(
            connected=False,
            detail=f"Configured interface {interface_name!r} is down.",
        )

    ipv4_addresses = []
    mac_address = None
    for address in addresses:
        if address.family == socket.AF_INET:
            try:
                parsed_address = ipaddress.ip_address(address.address)
            except ValueError:
                continue
            if parsed_address.version == 4:
                ipv4_addresses.append(parsed_address)
        elif address.family == psutil.AF_LINK:
            mac_address = address.address

    office_address = next(
        (
            address for address in ipv4_addresses
            if not address.is_loopback
            and not address.is_link_local
            and address in network
        ),
        None,
    )
    if office_address is None:
        return NetworkObservation(
            connected=False,
            detail=f"No IPv4 address on {interface_name!r} is inside {network}.",
        )

    return NetworkObservation(
        connected=True,
        ipv4_address=str(office_address),
        device_identifier=mac_address,
        detail=f"Authorized office IPv4 detected on {interface_name!r}.",
    )


def resolve_registered_device(identifier, configured_identifier=""):
    """Resolve the configured ID exactly, or a registered MAC in any common format."""
    devices = RegisteredDevice.objects.filter(
        is_active=True,
        employee__is_active=True,
    ).select_related("employee")
    if configured_identifier:
        return devices.filter(
            device_identifier=configured_identifier
        ).first()

    normalized_identifier = _normalize_mac(identifier or "")
    if not normalized_identifier:
        return None
    matches = [
        device for device in devices
        if _normalize_mac(device.device_identifier) == normalized_identifier
    ]
    return matches[0] if len(matches) == 1 else None


class MonitorStateStore:
    def __init__(self, path):
        self.path = Path(path)

    def load(self):
        if not self.path.exists():
            return self._empty_state()
        try:
            state = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise MonitorStateError(
                f"Could not read local Wi-Fi monitor state {self.path}: {exc}"
            ) from exc
        required = {
            "device_identifier",
            "present",
            "last_confirmed_at",
            "last_heartbeat_at",
            "pending_events",
        }
        if not isinstance(state, dict) or not required.issubset(state):
            raise MonitorStateError(
                f"Local Wi-Fi monitor state {self.path} has an invalid format."
            )
        if not isinstance(state["present"], bool) or not isinstance(
            state["pending_events"], list
        ):
            raise MonitorStateError(
                f"Local Wi-Fi monitor state {self.path} has invalid values."
            )
        return state

    @staticmethod
    def _empty_state():
        return {
            "device_identifier": None,
            "present": False,
            "last_confirmed_at": None,
            "last_heartbeat_at": None,
            "pending_events": [],
        }

    def save(self, state):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                prefix=f"{self.path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                json.dump(state, temporary_file, separators=(",", ":"))
                temporary_file.flush()
                os.fsync(temporary_file.fileno())
            os.replace(temporary_path, self.path)
        except OSError as exc:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            raise MonitorStateError(
                f"Could not save local Wi-Fi monitor state {self.path}: {exc}"
            ) from exc


class LocalWifiAttendanceMonitor:
    def __init__(
        self,
        *,
        interface_name,
        office_subnet,
        state_file,
        grace_seconds,
        heartbeat_seconds,
        configured_device_identifier="",
        scanner=scan_wifi_interface,
    ):
        self.interface_name = interface_name
        self.office_subnet = office_subnet
        self.state_store = MonitorStateStore(state_file)
        self.grace = timedelta(seconds=grace_seconds)
        self.heartbeat = timedelta(seconds=heartbeat_seconds)
        self.configured_device_identifier = configured_device_identifier
        self.scanner = scanner

    def check(self):
        observation = self.scanner(
            self.interface_name,
            self.office_subnet,
        )
        device = None
        if observation.connected:
            device = resolve_registered_device(
                observation.device_identifier,
                self.configured_device_identifier,
            )
        return observation, device

    def run_once(self, now=None):
        now = now or timezone.now()
        if timezone.is_naive(now):
            raise ValueError("Monitor timestamps must be timezone-aware.")

        state = self.state_store.load()
        try:
            observation = self.scanner(self.interface_name, self.office_subnet)
        except RuntimeError as exc:
            logger.warning("Could not read local Wi-Fi state: %s", exc)
            observation = NetworkObservation(
                connected=None,
                detail=f"Interface scan failed: {exc}",
            )

        if observation.connected is None:
            logger.warning("Wi-Fi state is unknown: %s", observation.detail)
            self._flush_pending(state)
            return observation

        if not observation.connected:
            self._handle_disconnection(state, now)
            self.state_store.save(state)
            self._flush_pending(state)
            return observation

        observed_identifier = (
            self.configured_device_identifier or observation.device_identifier
        )
        if state["present"] and self._matches_current_device(
            state["device_identifier"], observed_identifier
        ):
            identifier = state["device_identifier"]
        else:
            if state["present"]:
                logger.error(
                    "Detected Wi-Fi device differs from the active monitor state; "
                    "no attendance event was generated."
                )
                return NetworkObservation(
                    connected=None,
                    detail="Detected device does not match the active monitor state.",
                )
            database_unavailable = False
            try:
                device = resolve_registered_device(
                    observation.device_identifier,
                    self.configured_device_identifier,
                )
            except DatabaseError:
                if not observed_identifier:
                    raise
                database_unavailable = True
                logger.warning(
                    "Could not resolve the local device in the database; "
                    "persisting its connection event for retry."
                )
                device = None
            if device is None and database_unavailable:
                identifier = observed_identifier
            elif device is None:
                logger.error(
                    "Office Wi-Fi is active at %s, but no unique active "
                    "registered device matches identifier %r.",
                    observation.ipv4_address,
                    observed_identifier,
                )
                return observation
            else:
                identifier = device.device_identifier

        if state["present"] and state["device_identifier"] != identifier:
            logger.error(
                "Detected device %r differs from the active monitor state %r; "
                "no attendance event was generated.",
                identifier,
                state["device_identifier"],
            )
            return NetworkObservation(
                connected=None,
                detail="Detected device does not match the active monitor state.",
            )

        last_heartbeat = self._parse_time(state["last_heartbeat_at"])
        if not state["present"]:
            self._enqueue(state, identifier, WiFiEvent.EventType.CONNECTED, now)
            state["present"] = True
            state["device_identifier"] = identifier
            state["last_heartbeat_at"] = now.isoformat()
            logger.info("Local device connected to the authorized office network.")
        elif last_heartbeat is None or now - last_heartbeat >= self.heartbeat:
            self._enqueue(state, identifier, WiFiEvent.EventType.HEARTBEAT, now)
            state["last_heartbeat_at"] = now.isoformat()

        state["last_confirmed_at"] = now.isoformat()
        self.state_store.save(state)
        self._flush_pending(state)
        return observation

    def _matches_current_device(self, stored_identifier, observed_identifier):
        if self.configured_device_identifier:
            return stored_identifier == self.configured_device_identifier
        stored_mac = _normalize_mac(stored_identifier or "")
        observed_mac = _normalize_mac(observed_identifier or "")
        return bool(stored_mac and stored_mac == observed_mac)

    def _handle_disconnection(self, state, now):
        if not state["present"]:
            return
        last_confirmed = self._parse_time(state["last_confirmed_at"])
        if last_confirmed is None or now - last_confirmed < self.grace:
            return
        disconnect_time = (
            now
            if self.grace == timedelta(0)
            else last_confirmed + self.grace
        )
        self._enqueue(
            state,
            state["device_identifier"],
            WiFiEvent.EventType.DISCONNECTED,
            disconnect_time,
        )
        state["present"] = False
        logger.info(
            "Local device exceeded the Wi-Fi disconnection grace period; "
            "recording clock-out at %s.",
            disconnect_time.isoformat(),
        )

    @staticmethod
    def _parse_time(value):
        if value is None:
            return None
        try:
            parsed = datetime.fromisoformat(value)
        except (TypeError, ValueError) as exc:
            raise MonitorStateError(
                "Local Wi-Fi monitor state contains an invalid timestamp."
            ) from exc
        if timezone.is_naive(parsed):
            raise MonitorStateError(
                "Local Wi-Fi monitor state contains a timezone-naive timestamp."
            )
        return parsed

    @staticmethod
    def _enqueue(state, identifier, event_type, event_time):
        state["pending_events"].append({
            "event_id": f"local-{uuid.uuid4()}",
            "device_identifier": identifier,
            "event_type": event_type,
            "event_time": event_time.isoformat(),
        })

    def _flush_pending(self, state):
        while state["pending_events"]:
            payload = state["pending_events"][0]
            with transaction.atomic():
                device = RegisteredDevice.objects.select_for_update().filter(
                    device_identifier=payload["device_identifier"],
                    is_active=True,
                    employee__is_active=True,
                ).first()
                if device is None:
                    normalized_identifier = _normalize_mac(
                        payload["device_identifier"]
                    )
                    if normalized_identifier:
                        matches = [
                            candidate
                            for candidate in RegisteredDevice.objects.select_for_update()
                            .filter(is_active=True, employee__is_active=True)
                            .select_related("employee")
                            if _normalize_mac(candidate.device_identifier)
                            == normalized_identifier
                        ]
                        if len(matches) == 1:
                            device = matches[0]
                if device is None:
                    logger.error(
                        "Discarding queued local Wi-Fi event %s because its "
                        "registered device is no longer active.",
                        payload["event_id"],
                    )
                    state["pending_events"].pop(0)
                    self.state_store.save(state)
                    continue
                event, _ = WiFiEvent.objects.get_or_create(
                    event_id=payload["event_id"],
                    defaults={
                        "device": device,
                        "event_type": payload["event_type"],
                        "event_time": self._parse_time(payload["event_time"]),
                        "payload": {"provider": "local_psutil_monitor"},
                    },
                )
                if not event.is_processed:
                    event = WiFiEvent.objects.select_for_update().get(pk=event.pk)
                    process_wifi_event(event)
                    event.is_processed = True
                    event.save(update_fields=["is_processed"])
            state["pending_events"].pop(0)
            self.state_store.save(state)


def _run_local_wifi_monitor_loop():
    from django.conf import settings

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
    while True:
        try:
            monitor.run_once()
        except (DatabaseError, MonitorStateError, OSError, RuntimeError, ValueError):
            logger.exception("Local Wi-Fi monitor loop encountered an error.")
        time.sleep(settings.WIFI_LOCAL_MONITOR_POLL_SECONDS)


def ensure_local_wifi_monitor_thread():
    global _monitor_thread

    from django.conf import settings

    if not settings.WIFI_LOCAL_MONITOR_ENABLED:
        return False
    with _monitor_thread_lock:
        if _monitor_thread is not None and _monitor_thread.is_alive():
            return False
        _monitor_thread = threading.Thread(
            target=_run_local_wifi_monitor_loop,
            name="local-wifi-attendance-monitor",
            daemon=True,
        )
        _monitor_thread.start()
        return True
