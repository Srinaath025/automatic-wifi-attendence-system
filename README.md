# Wi-Fi Automatic Attendance Management

A full-stack attendance application that automatically records employee
attendance from authorized office Wi-Fi. The project uses Django REST Framework
for the API and React/Vite for the web interface.

## What the system does

- Creates and manages employee roster records.
- Registers unique employee devices by Wi-Fi identifier.
- Starts attendance only when a registered device is on the authorized office
  network.
- Records `CONNECTED`, `HEARTBEAT`, and `DISCONNECTED` Wi-Fi events.
- Calculates merged working time without double-counting overlapping sessions.
- Supports grace-period disconnections and midnight session rollover.
- Provides employee, manager, and administrator views.
- Generates dashboard summaries and JSON/CSV attendance reports.
- Records audit logs for administrative changes.

## Project structure

```text
backend/       Django REST API and Wi-Fi processing
frontend/      React/Vite web application
PROJECT_GUIDE.md
README.md
```

Backend apps:

- `employees` - employees and registered devices
- `attendance` - daily attendance, sessions, policies, and calculations
- `wifi_integration` - event ingestion, local monitor, and event processing
- `core` - authentication, profiles, dashboard, reports, settings, audit logs

## Main workflows

### Employee attendance

1. A fresh installation creates the first administrator.
2. The administrator creates employee roster records and optionally creates
   employee login credentials.
3. The employee logs in. If credentials were not created by the administrator,
   the employee first self-registers using the matching employee ID and email.
4. With the local monitor enabled, login triggers a scan of the configured
   physical Wi-Fi adapter.
5. The adapter must be on the authorized office subnet and resolve to the
   employee's active registered device.
6. A connected event starts the first session for the local date.
7. Heartbeats keep the session active.
8. A disconnect waits for the configured grace period, then clocks out.
9. A later reconnect starts another session for the same date.
10. Working hours are calculated from merged session intervals, so overlapping
    intervals are counted only once.

This flow requires `WIFI_LOCAL_MONITOR_ENABLED=True`. If it is disabled,
attendance must be supplied by the signed webhook provider.

### Data ingestion

The backend supports:

- Signed HMAC webhook events from a router/provider.
- A local Windows Wi-Fi adapter monitor using `psutil`.

Both modes create deduplicated `WiFiEvent` records before attendance processing.

### Roles

- **Employee**: read own attendance and profile; record session reasons.
- **Manager**: read/manage workforce data according to manager permissions.
- **Admin**: full employee/device/attendance/report/audit administration.

## Quick start

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py runserver
```

The example environment uses SQLite. For MySQL, update the `DB_*` values in
`backend/.env`.

### 2. Frontend

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

The frontend reads `VITE_API_BASE_URL`, which defaults to:

```text
http://127.0.0.1:8000/api
```

### 3. Create the first administrator

Open the Admin portal and select **Create the first admin account**. Employee
accounts must first be added to the employee roster by an administrator.

## Environment configuration

Important backend settings:

| Variable | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY` | Django signing key |
| `DJANGO_DEBUG` | Development mode |
| `DB_ENGINE` | SQLite or MySQL backend |
| `WIFI_EVENT_SECRET` | HMAC webhook signing secret |
| `WIFI_SESSION_GRACE_SECONDS` | Disconnection grace period |
| `ATTENDANCE_WORKING_DAYS` | Working weekdays (`0`=Monday, `6`=Sunday) |
| `ATTENDANCE_SHIFT_START_TIME` | Shift start, for example `10:00` |
| `ATTENDANCE_SHIFT_END_TIME` | Shift end, for example `18:00` |
| `ATTENDANCE_LATE_GRACE_MINUTES` | Late-arrival grace |
| `WIFI_LOCAL_MONITOR_ENABLED` | Enable local adapter monitoring |
| `WIFI_LOCAL_MONITOR_INTERFACE` | Exact configured Wi-Fi adapter name |
| `WIFI_LOCAL_MONITOR_OFFICE_SUBNET` | Authorized office IPv4 CIDR |

See [backend/.env.example](backend/.env.example) for all variables and
[PROJECT_GUIDE.md](PROJECT_GUIDE.md) for the complete configuration reference.

## API overview

The API is mounted under `/api/`:

- `/api/token/` and `/api/token/refresh/` - JWT login/refresh
- `/api/logout/` - refresh-token logout
- `/api/register/` - employee registration
- `/api/admin/register/` - first admin registration
- `/api/employees/` and `/api/devices/` - roster/device management
- `/api/attendance/` and `/api/sessions/` - attendance records
- `/api/dashboard/` and `/api/reports/` - dashboard/report data
- `/api/wifi/webhook/` - signed Wi-Fi event ingestion
- `/api/profile/` and `/api/password/change/` - account operations

The attendance API supports date, month/year, status, and employee filters.
Reports can be returned as JSON or CSV.

## Management commands

Run from `backend/`:

```powershell
python manage.py process_pending_wifi_events
python manage.py reconcile_stale_sessions
python manage.py materialize_absent_attendance --date 2026-12-24
python manage.py monitor_local_wifi --check
python manage.py monitor_local_wifi --once
python manage.py monitor_local_wifi
```

## Validation

Backend:

```powershell
cd backend
python manage.py check
python manage.py test
python manage.py makemigrations --check --dry-run
```

Frontend:

```powershell
cd frontend
npm run lint
npm run build
```

## Important behavior

- A login does not create attendance by itself. When the local monitor is
  enabled, login triggers a Wi-Fi scan and can start attendance only after the
  registered device is confirmed on the office network.
- A database outage may leave a local monitor event pending in its state file;
  the next successful scan retries it.
- A failed webhook event remains unprocessed and can be recovered with
  `process_pending_wifi_events`.
- Duplicate event IDs and duplicate employee/date attendance rows are rejected
  by database constraints.
- A stale open session can be closed with `reconcile_stale_sessions`.
- An unknown or virtual network interface is not treated as a disconnect.
- Delayed/out-of-order events cannot reopen a closed session.
- Overlapping session intervals are counted once.
- A normal session reason closes the session but does not complete the whole
  day.
- A `DAY_COMPLETE` reason closes the day; a later confirmed reconnect reopens
  the day and starts another session.
- Absence rows are created only for completed configured workdays.

For architecture details, setup, API behavior, deployment, and troubleshooting,
read [PROJECT_GUIDE.md](PROJECT_GUIDE.md).
