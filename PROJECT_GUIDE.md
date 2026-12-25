# Wi-Fi Attendance Management - Project Guide

This guide explains how the project works, how to run it, and where to make
changes. The root [README.md](README.md) is the short operational overview.

## 1. Project purpose

The project is a full-stack attendance system that records employee presence
from authorized office Wi-Fi. It contains:

- A Django REST API for authentication, employees, devices, attendance,
  reports, audit logs, and Wi-Fi event ingestion.
- A React/Vite web application for employee and administrator workflows.
- A local Wi-Fi monitor that can scan a configured Windows network adapter.
- Optional signed webhook ingestion for a router or external Wi-Fi provider.

The system is designed so that a user login does not itself create attendance.
Attendance starts only when a registered device is confirmed on the configured
office network.

## 1.1 Requested end-to-end flow

The intended operator and employee flow is:

1. A fresh installation creates the first administrator through the
   first-admin registration screen or `/api/admin/register/`.
2. The administrator creates employee roster records through
   `/api/employees/`. The administrator can also create login credentials
   for an employee at this stage.
3. If credentials were not created by the administrator, the employee
   registers through `/api/register/` using the matching employee ID and
   email.
4. The employee logs in. With the local monitor enabled, login triggers a
   Wi-Fi scan. Login does not itself create attendance.
5. The monitor confirms that the configured physical adapter is on the
   authorized office subnet and resolves the adapter identifier to the
   employee's active registered device.
6. A `CONNECTED` event starts the first attendance session for that local date.
7. The monitor sends `HEARTBEAT` events while the device remains present.
8. When the network disconnects, the monitor waits for
   `WIFI_SESSION_GRACE_SECONDS`. A confirmed disconnection then creates a
   `DISCONNECTED` event and closes the session.
9. The attendance record is recalculated. Working seconds are the union of
   all session intervals, not the sum of overlapping intervals.
10. A later reconnect creates another session for the same date. The employee
    can therefore have multiple login/logout sessions in one day.

This flow requires `WIFI_LOCAL_MONITOR_ENABLED=True` and a valid configured
adapter/subnet. If local monitoring is disabled, attendance must instead be
fed by the signed webhook provider or another integration.

## 1.2 Reliability and duplicate-prevention requirements

The implementation provides the following guarantees:

- **One attendance row per employee/date:** the database has a unique
  `(employee, date)` constraint. Concurrent `get_or_create()` calls resolve
  to the same attendance row.
- **One Wi-Fi event per event ID:** `WiFiEvent.event_id` is unique. A duplicate
  webhook request receives `409` and does not create another session.
- **No duplicate session from an old event:** the device's `last_seen_at`
  timestamp rejects events whose time is equal to or earlier than the last
  processed event.
- **Multiple login/logout sessions:** each connected interval creates a
  separate `AttendanceSession`; a disconnect closes only the active session.
- **Correct total working hours:** `recalculate_attendance()` sorts intervals,
  merges overlaps, clips intervals to the local day, and totals the merged
  duration.
- **Temporary network failure:** an unknown interface scan is not treated as a
  disconnect. A brief known disconnect within the grace period keeps the
  session open.
- **Database failure recovery:** the local monitor writes pending events to its
  private JSON state before database processing. If database processing fails,
  the event remains pending and is retried on the next scan.
- **Webhook failure recovery:** a webhook event that fails processing remains
  `is_processed=False` and can be retried by
  `process_pending_wifi_events`.
- **Stale-session recovery:** `reconcile_stale_sessions` closes open sessions
  whose device heartbeat is older than the grace period.

These behaviors are covered by the backend test suite, including duplicate
event rejection, failed-event retry, local-monitor database failure recovery,
overlapping interval merging, grace-period reconnection, and stale-session
reconciliation.

## 2. Repository layout

```text
wifi-attendence-mgmt/
|-- README.md                 # Short project overview and run commands
|-- PROJECT_GUIDE.md          # Detailed architecture and operations guide
|-- backend/
|   |-- manage.py
|   |-- requirements.txt
|   |-- .env.example
|   |-- config/               # Django settings, root URLs, WSGI/ASGI
|   |-- employees/            # Employee and registered-device domain
|   |-- attendance/           # Attendance records, sessions, policies
|   |-- wifi_integration/     # Event ingestion, processing, local monitor
|   `-- core/                 # Auth, profile, dashboard, reports, audit
`-- frontend/
    |-- package.json
    |-- .env.example
    `-- src/
        |-- App.jsx            # Role-aware application shell
        |-- context/           # Authentication state
        |-- services/          # Axios client and API wrappers
        |-- pages/             # Dashboard, reports, profile, employee pages
        `-- components/        # Shared UI components
```

## 3. Technology stack

### Backend

- Python and Django 5.2
- Django REST Framework
- Simple JWT with refresh-token rotation and blacklist
- SQLite for local development or MySQL for deployment
- `psutil` for local Windows Wi-Fi adapter inspection
- `python-dotenv` for environment configuration

### Frontend

- React 19
- Vite 8
- Axios
- Recharts
- Lucide React icons
- ESLint

## 4. Domain model

### Employee

An `Employee` contains a unique employee ID, name, email, department,
designation, active status, and optional link to a Django user account.

An employee can self-register only when an administrator has already created
an active roster record with the matching employee ID and email.

### Registered device

A `RegisteredDevice` belongs to one employee and has a unique device identifier.
The identifier is normally the Wi-Fi adapter MAC address or a router client
identifier. Inactive devices and devices belonging to inactive employees cannot
generate attendance.

### Attendance

An `Attendance` row represents one employee on one local date. It stores:

- `PRESENT`, `ABSENT`, or `INCOMPLETE` status
- merged working seconds
- first login and last logout
- day-complete state and completion timestamp

One attendance row exists per employee per date.

### Attendance session

An `AttendanceSession` is a continuous Wi-Fi interval. It stores login/logout
times, working seconds, closure state, and an optional reason for closing.

Overlapping intervals are merged when attendance totals are recalculated, so
the same time is never counted twice.

### Wi-Fi event

A `WiFiEvent` is an ingress record with `CONNECTED`, `DISCONNECTED`, or
`HEARTBEAT` type. Events are deduplicated by `event_id` and are marked
processed only after attendance changes succeed.

## 5. Attendance business flow

### Event-driven attendance

1. A registered device sends or generates a Wi-Fi event.
2. The event is validated and stored in `WiFiEvent`.
3. `process_wifi_event()` locks the device and checks event ordering.
4. A `CONNECTED` or `HEARTBEAT` event starts a session if none is open.
5. A `DISCONNECTED` event closes the open session.
6. `recalculate_attendance()` merges intervals and updates totals/status.

The exact first-admin-to-working-hours flow is described in
[Requested end-to-end flow](#11-requested-end-to-end-flow).

Out-of-order events are ignored when their timestamp is not newer than the
device's last seen timestamp. This prevents delayed events from reopening a
closed session.

### Session rollover

If a session remains open across midnight, the processor closes the previous
day at midnight and starts a new session for the next day. The working interval
is split across the two attendance records.

### Grace period

`WIFI_SESSION_GRACE_SECONDS` controls how long a disconnection is tolerated
before the session is closed. A brief disconnect within the grace period does
not split the session.

The local monitor uses the same grace period to delay a `DISCONNECTED` event.
Unknown interface state is not treated as a disconnect.

### Day complete and reconnect

An employee can record a session reason. `DAY_COMPLETE` marks the attendance
day complete. A later `CONNECTED` event resets that day-complete flag and
starts a new session, allowing the employee to reopen the day after a
confirmed reconnect.

Normal reasons such as break, lunch, permission, personal, or other reason
close only the session; they do not mark the whole day complete.

### Absence materialization

The `materialize_absent_attendance` command creates `ABSENT` rows for active
employees who joined on or before the requested completed workday. It does not
create records for non-working days or for employees who already have a record.

### Recovery sequence

The system has three recovery paths:

- **Network uncertainty:** unknown interface state leaves the session open.
- **Temporary database outage:** the local monitor retains pending events in
  its state file and retries them.
- **Failed webhook processing:** the stored event remains unprocessed and can
  be retried with `process_pending_wifi_events`.

For a session with no recent heartbeat, `reconcile_stale_sessions` closes it
after the grace period. This protects working totals when a final disconnect
event was missed.

## 6. Authentication and authorization

The API uses JWT access and refresh tokens.

- Access tokens expire after 15 minutes.
- Refresh tokens expire after one day.
- Refresh tokens rotate and old refresh tokens are blacklisted.
- Logout blacklists the submitted refresh token.

Roles are determined by:

- Django `is_superuser` / `is_staff`
- `Admin` or `Manager` group membership
- `Employee` group membership plus a linked employee profile

The employee API is role-aware:

- Employees can read only their own attendance.
- Employees cannot manage employees, devices, sessions, events, or audit logs.
- Admins/managers can manage employees and devices and read all attendance
  data.
- Admin/manager-only endpoints include dashboard, reports, settings, sessions,
  Wi-Fi events, and audit logs.

The API also has:

- Throttled public employee registration
- Throttled first-admin registration
- Password validation and password-change token revocation
- Audit records for create/update/delete/register/password-change actions

## 7. API surface

The frontend uses the `/api/` prefix.

| Endpoint | Purpose |
| --- | --- |
| `POST /api/token/` | Login by username or employee mobile number |
| `POST /api/token/refresh/` | Refresh access token |
| `POST /api/logout/` | Blacklist refresh token |
| `POST /api/register/` | Employee self-registration |
| `POST /api/admin/register/` | First administrator registration |
| `/api/profile/` | Read/update profile |
| `/api/password/change/` | Change password |
| `/api/employees/` | Employee CRUD and `next-id` action |
| `/api/devices/` | Registered-device CRUD |
| `/api/attendance/` | Attendance read/filter endpoint |
| `/api/sessions/` | Session read/filter endpoint |
| `POST /api/sessions/<id>/reason/` | Record a session reason |
| `/api/dashboard/` | Dashboard aggregates |
| `/api/reports/` | JSON/CSV reports |
| `/api/settings/` | Runtime attendance/Wi-Fi configuration |
| `/api/audit-logs/` | Audit-log read endpoint |
| `/api/wifi/webhook/` | Signed HMAC event ingestion |
| `/api/wifi/events/` | Wi-Fi event read endpoint |

The attendance endpoint supports `date`, `month`, `year`, `status`, and
`employee` filters. The session endpoint supports `date`, `employee`, and
`is_closed` filters.

## 8. Wi-Fi ingestion modes

### Signed webhook

`WIFI_EVENT_PROVIDER=hmac_webhook` enables `POST /api/wifi/webhook/`.

The request body must be signed with HMAC-SHA256:

```text
X-WiFi-Signature: sha256=<hex digest>
```

The payload contains:

```json
{
  "event_id": "unique-event-id",
  "device_identifier": "registered-device-id",
  "event_type": "CONNECTED",
  "event_time": "2026-12-25T10:30:00+05:30"
}
```

Event times must include a timezone offset and cannot be more than five minutes
in the future.

### Local Windows monitor

When `WIFI_LOCAL_MONITOR_ENABLED=True`, the monitor:

- Scans only the configured adapter.
- Rejects virtual/loopback adapters.
- Checks that the adapter has an IPv4 address inside the configured office CIDR.
- Resolves the adapter MAC to one active registered device.
- Writes connection, heartbeat, and disconnection events to a private JSON state
  file.
- Flushes queued events to the database after a successful event transaction.

The monitor is started by Django `runserver` only when enabled. The
`monitor_local_wifi` command can also run it as a separate process.

## 9. Local setup

### Prerequisites

- Python 3.10 or newer
- Node.js and npm
- Windows PowerShell for the commands below
- SQLite for local development (recommended)
- MySQL only when using the MySQL configuration

### Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py runserver
```

The example `.env` uses SQLite and development mode. Keep `.env` private.

For MySQL, set `DB_ENGINE=django.db.backends.mysql` and provide
`DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT`.

### Frontend

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

The frontend defaults to `http://127.0.0.1:8000/api`. Vite normally serves at
`http://localhost:5173`.

### First account

The first administrator can be created through the Admin portal's "Create the
first admin account" action. Employee accounts are created by:

1. An admin creating an active employee roster record.
2. The employee registering with the matching employee ID and email.

## 10. Configuration reference

### Backend environment variables

| Variable | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY` | Django signing key |
| `DJANGO_DEBUG` | Development mode |
| `DJANGO_ALLOWED_HOSTS` | Allowed host names |
| `CORS_ALLOWED_ORIGINS` | Allowed frontend origins |
| `DB_ENGINE` | `django.db.backends.sqlite3` or MySQL |
| `DB_SQLITE_NAME` | SQLite database path |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | MySQL settings |
| `WIFI_EVENT_PROVIDER` | Ingestion provider; `hmac_webhook` enables webhook |
| `WIFI_EVENT_SECRET` | HMAC webhook secret |
| `WIFI_SESSION_GRACE_SECONDS` | Disconnection grace period |
| `ATTENDANCE_WORKING_DAYS` | Python weekday numbers, `0`=Monday to `6`=Sunday |
| `ATTENDANCE_SHIFT_START_TIME` | Shift start in `HH:MM` |
| `ATTENDANCE_SHIFT_END_TIME` | Shift end in `HH:MM` |
| `ATTENDANCE_LATE_GRACE_MINUTES` | Allowed minutes after shift start |
| `WIFI_LOCAL_MONITOR_ENABLED` | Enable local adapter monitor |
| `WIFI_LOCAL_MONITOR_INTERFACE` | Exact Windows adapter name |
| `WIFI_LOCAL_MONITOR_OFFICE_SUBNET` | Authorized IPv4 CIDR |
| `WIFI_LOCAL_MONITOR_DEVICE_IDENTIFIER` | Optional fixed registered identifier |
| `WIFI_LOCAL_MONITOR_POLL_SECONDS` | Adapter polling interval |
| `WIFI_LOCAL_MONITOR_HEARTBEAT_SECONDS` | Heartbeat interval |
| `WIFI_LOCAL_MONITOR_STATE_FILE` | Private monitor state JSON path |

When the local monitor is enabled, polling and heartbeat intervals must be
positive. If a grace period is enabled, both intervals must be shorter than
the configured grace period.

### Frontend environment variable

| Variable | Purpose |
| --- | --- |
| `VITE_API_BASE_URL` | Full API base URL, normally `http://127.0.0.1:8000/api` |

## 11. Management commands

Run commands from `backend/`.

```powershell
# Retry stored, unprocessed Wi-Fi events
python manage.py process_pending_wifi_events --limit 100

# Close stale sessions after their device heartbeat exceeds grace
python manage.py reconcile_stale_sessions

# Create absent rows for a completed workday
python manage.py materialize_absent_attendance --date 2026-12-24

# Inspect configured adapter and device mapping
python manage.py monitor_local_wifi --check

# Scan once and process queued events
python manage.py monitor_local_wifi --once

# Run the local monitor loop
python manage.py monitor_local_wifi
```

`materialize_absent_attendance` defaults to yesterday. It rejects today's date
and future dates.

## 12. Testing and quality checks

Run backend checks and tests:

```powershell
cd backend
python manage.py check
python manage.py test
python manage.py makemigrations --check --dry-run
```

Run frontend checks:

```powershell
cd frontend
npm run lint
npm run build
```

The test suite covers:

- Attendance interval merging
- Session filtering and role visibility
- Session reason validation
- Day-complete reconnect behavior
- Absence materialization
- HMAC webhook validation and retry
- Out-of-order events
- Midnight session rollover
- Local Wi-Fi monitor behavior
- Dashboard/report aggregation
- Employee and device authorization
- Registration, profile, password, and JWT logout flows

## 13. Deployment notes

- Set `DJANGO_DEBUG=False`.
- Provide a strong, private `DJANGO_SECRET_KEY`.
- Configure exact `DJANGO_ALLOWED_HOSTS` and CORS origins.
- Use HTTPS and a real database.
- Keep webhook secrets and database credentials outside source control.
- Use a persistent, private location for the local monitor state file.
- Run `python manage.py migrate` before starting the application.
- Use a production WSGI server rather than `runserver`.
- Run `reconcile_stale_sessions` periodically if the local monitor or provider
  does not guarantee a final disconnect event.
- Run `process_pending_wifi_events` periodically to retry failed ingress.
- Run `materialize_absent_attendance` after each completed workday.

## 14. Troubleshooting

### Django settings fail to load

- Confirm `.env` exists in `backend/`.
- Check `DJANGO_SECRET_KEY`.
- For MySQL, provide all required `DB_*` values.
- For SQLite, set `DB_ENGINE=django.db.backends.sqlite3`.

### Frontend cannot reach the API

- Confirm `VITE_API_BASE_URL` points to the running backend.
- Confirm CORS origins include the frontend URL.
- Confirm the backend is running on the expected host and port.

### Attendance does not start

- Confirm the employee account is linked to an active employee record.
- Confirm the device is active and belongs to the employee.
- Confirm the device identifier matches the adapter MAC or provider identifier.
- Confirm the adapter IPv4 address is inside the configured office subnet.
- Confirm `WIFI_LOCAL_MONITOR_ENABLED=True` for local monitoring.

### A session is not closing

- Confirm the provider sends a disconnection or heartbeat event.
- Confirm the grace period is configured correctly.
- Run `reconcile_stale_sessions`.
- Check `WiFiEvent` records and `is_processed` status.

### A queued event remains pending

- Run `process_pending_wifi_events`.
- Check database connectivity and Django logs.
- Confirm the event's registered device is still active.

