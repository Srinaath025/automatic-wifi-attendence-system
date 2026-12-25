# Frontend - Wi-Fi Attendance Management

This directory contains the React/Vite web application for the Wi-Fi attendance
system. It provides role-aware employee and administration screens and talks to
the Django API through Axios.

## Features

- Employee and administrator login
- First-administrator registration
- Employee dashboard with live Wi-Fi session status
- Monthly employee attendance history
- Session reason and day-complete prompts
- Employee profile and password management
- Administrator employee/device management
- Attendance filtering and pagination
- Dashboard metrics and attendance reports
- CSV report download

## Development setup

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

The default API base URL is:

```text
http://127.0.0.1:8000/api
```

Set `VITE_API_BASE_URL` in `.env` when the backend uses another host or URL.

## Commands

```powershell
npm run dev      # Start the Vite development server
npm run lint     # Run ESLint
npm run build    # Create a production build in dist/
npm run preview  # Preview the production build
```

## Source layout

```text
src/
|-- App.jsx                 # Authentication-aware application shell
|-- main.jsx                # React entry point
|-- context/                # Authentication provider and hook
|-- services/
|   |-- api.js              # Axios, JWT storage, refresh, unauthorized handling
|   |-- attendance.js       # Dashboard/report/CRUD endpoint wrappers
|   `-- format.js           # Date, time, duration, and label helpers
|-- pages/                  # Login, dashboard, attendance, reports, profile
|-- components/             # Shared panels, tables, feedback, charts, sidebar
`-- App.css / index.css     # Application styling
```

## Authentication behavior

JWT access and refresh tokens are stored in `sessionStorage`. Axios attaches the
access token to API requests and refreshes it automatically on a `401` response.
If refresh fails, the application clears local tokens and emits the
`attendance:unauthorized` event.

The application determines the role from the `/api/profile/` response:

- `Employee` receives the employee dashboard, attendance history, and profile.
- `Admin` and `Manager` receive the workforce management interface.

## API dependency

The frontend requires the Django backend to be running. See the root
[README](../README.md) for complete setup and the
[project guide](../PROJECT_GUIDE.md) for architecture, configuration, API,
deployment, and troubleshooting details.
