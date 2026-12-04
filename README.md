# NetPulse

A small device-monitoring API for an architecture exercise. It does not ping real devices; device and alert data persist in local SQLite.

## Project Structure

```text
NetPulse/
|-- app/
|   |-- db/
|   |   |-- database.py                    # SQLite engine and request-scoped sessions
|   |   `-- models.py                      # SQLAlchemy device, alert, and user tables
|   |-- repositories/
|   |   |-- contracts.py                   # DeviceRepository interface
|   |   |-- device_repository.py            # In-memory implementation for unit tests
|   |   |-- sqlalchemy_device_repository.py # SQLite-backed device implementation
|   |   `-- sqlalchemy_analytics_repository.py # SQL analytics queries
|   |-- routes/
|   |   |-- auth.py                         # Login and current-user routes
|   |   |-- analytics.py                    # Read-only analytics route
|   |   `-- devices.py                      # Device, alert, and health routes
|   |-- services/
|   |   |-- device_service.py               # Device rules and offline alerts
|   |   `-- probe.py                         # Simulated asynchronous device check
|   |-- auth.py                              # Bearer-token and Admin dependencies
|   |-- config.py                            # Environment-backed security settings
|   |-- events.py                            # Offline alert creation
|   |-- main.py                              # FastAPI app, middleware, startup
|   |-- models.py                            # Device request/response schemas
|   |-- schemas.py                           # Safe login, user, and token schemas
|   `-- security.py                          # Argon2 and JWT helpers
|-- scripts/
|   |-- seed_devices.py                      # Idempotent device demo data
|   |-- seed_demo_alerts.py                  # Backed-up, idempotent alert demo data
|   `-- seed_users.py                        # Idempotent Admin/Viewer accounts
|-- docs/screenshots/                        # API output screenshots in this README
|-- examples/
|   |-- async_probe_demo.py                  # Sequential vs concurrent probe example
|   `-- sqlite_crud_demo.py                  # CRUD demo using a temporary database
|-- frontend/src/
|   |-- AuthContext.tsx, LoginPage.tsx        # In-memory authentication and login UI
|   |-- Dashboard.tsx                         # Inventory and analytics dashboard
|   `-- api.ts                                # Typed API client and bearer handling
|-- tests/                                    # API, security, seed, service, and DB tests
|-- requirements.txt                         # Python dependencies
|-- .gitignore                               # Ignores local database and generated files
|-- SECURITY_ASSESSMENT.md                   # Baseline and verified security controls
`-- README.md                                # Setup, lab steps, and architecture notes
```

## Setup and run

Open the `NetPulse` folder in VS Code, select its `.venv` Python interpreter, and run from the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8001
```

Open http://127.0.0.1:8001/docs for the API endpoints or http://127.0.0.1:8001/openapi.json for the generated contract. FastAPI builds the OpenAPI schema from route declarations, response codes, and Pydantic models. The Vite proxy targets port 8001 by default; `VITE_API_PROXY_TARGET` can override it.

## Lab Roadmap

The numbered sections below follow the NetPulse capstone sequence. Each FastAPI/React lab extends the same application and SQLite data. Hands-on 8 is intentionally a separate Django implementation, not a dependency or migration of this repository.

1. **Day One - Device monitoring:** Learn REST CRUD, request validation, and status codes. Register and list in-memory devices, update status, and create one alert on an online-to-offline transition. Verify in Swagger: create returns 201, duplicate 409, invalid input 422, unknown ID 404, and repeating an offline update creates no second alert. Starts the project.
2. **Day Two - Backend fundamentals:** Learn repository interfaces, service rules, domain errors, collection summaries, and async functions. Add summary and simulated probe behavior; compare sequential/concurrent checks with `python -m examples.async_probe_demo`. The probe is read-only. Builds on Day One's in-memory API.
3. **Day Three - SQLite persistence:** Learn SQLAlchemy sessions, unit-of-work commit/rollback, SQLite persistence, and ASGI/WSGI distinctions. Start the API, run `python -m pytest -q` and `python -m examples.sqlite_crud_demo`, then restart and verify records persist. The demo uses a temporary DB. Replaces process-local device/alert storage while preserving the previous API contract.
4. **Day Four - Structured logging and request tracing:** Learn JSON structured events, middleware, request correlation, safe exception reporting, and sensitive-field redaction. Send a device update with `X-Request-ID`, confirm the same ID in response and workflow logs, and run tests. Adds tracing without changing domain behavior.
5. **Day Five - Advanced FastAPI and demo data:** Learn query parameters, case-insensitive search, type/status filters, validation, sorting, and pagination. Run `python scripts/seed_devices.py` twice; verify 15 demo rows are created once and existing rows remain unchanged. Exercise filters in Swagger and run tests. Builds inventory queries and seed data on the persisted API.
6. **Day Six - React device management:** Learn API-backed React forms, state refresh, and development proxies. Run FastAPI on port 8001 and Vite from `frontend/`; add a device, test duplicate handling, combine search/type/status filters, and verify an empty result and clear action. Data remains in SQLite. Builds the first interactive management UI on Days 1-5.
7. **Day Seven - SQLite analytics:** Learn aggregate queries, conditional counts, joins, grouping, HAVING, and window functions. Run `python scripts/seed_demo_alerts.py` twice; inspect `GET /analytics/devices` and the dashboard's device/alert analytics; run tests and check SQLite integrity. The seeder backs up the DB and preserves existing alerts/devices. Adds read-only analytics to the existing dashboard.
8. **Hands-on 8 - Django fundamentals and Admin (separate workspace):** Learn Django project/app structure, ORM models, migrations, Admin CRUD, MTV routing/templates, and idempotent management commands. This lab is implemented in the sibling `Hands-on-8/` workspace, with its own `netpulse_django` project, `devices` app, and SQLite DB; it is not part of this Git repository and does not import this app or database. In that workspace, run migrations/checks/tests, create a superuser interactively, inspect `/admin/`, verify the empty dashboard, run `seed_devices` twice, and confirm the fresh-db 15/11/4/5 totals. Continues the NetPulse scenario independently rather than modifying Day Seven's FastAPI app.
9. **Hands-on 9 - Authentication and secure coding:** Learn Argon2 password hashing, signed expiring JWTs, active-user checks, role-based authorization, CORS, security headers, and in-memory browser token handling. Follow the four prompt stages documented below, seed demo accounts locally, then verify Admin/Viewer behavior and run backend/frontend checks. Adds security to the FastAPI/React application from Days 1-7; it does not depend on the independent Django workspace.

**Stack and tools:** Python, FastAPI, Pydantic, SQLAlchemy, SQLite, structlog, PyJWT, pwdlib with Argon2, python-dotenv, React, TypeScript, Vite, and lucide-react. The workflow uses VS Code, Swagger/OpenAPI, pytest, npm scripts, curl, and browser verification. Hands-on 8 separately uses Django templates, ORM, migrations, and Admin.

## Day One: Device Monitoring

The original API registers and lists devices, retrieves a device, updates its status, lists alerts, and provides a health check. It uses an in-memory repository and creates an alert only when a device changes from online to offline.

After a fresh server start, register a device using `POST /devices` in Swagger:

```json
{
  "device_id": "RTR-101",
  "name": "Branch Router",
  "device_type": "router",
  "ip_address": "192.168.10.1",
  "status": "online"
}
```

Expect 201. In `PATCH /devices/{device_id}/status`, enter `RTR-101` and submit `{"status": "offline"}` twice; each response should be 200. `GET /alerts` then returns exactly one alert. Registering `RTR-101` again returns 409. Invalid fields return 422 and unknown devices return 404.

Offline alert response:

![Swagger response showing one offline alert](docs/screenshots/offline-alert.png)

At the Day One stage, memory was local to the application process and reset on restart. Day Three replaces that storage with SQLite; multiple worker processes can share the database file when they run on the same host.

## Day Two: Python Backend Fundamentals

Day Two adds a repository protocol, centralized domain error handling, a collection-based summary, and simulated asynchronous device checks without changing the in-memory storage.

Register a second device with ID `SW-102`, type `switch`, and IP address `192.168.10.2`. With both devices online, `GET /devices/summary` reports two devices and the types `router` and `switch`. After changing `RTR-101` to offline, the summary reports one online and one offline device, and `GET /alerts` contains one alert even after repeating the offline update.

`GET /devices/{device_id}/probe` simulates an asynchronous check without contacting a device or changing its status or alerts. Compare sequential and concurrent simulated checks with:

```bash
python -m examples.async_probe_demo
```

### Output Screenshots

Swagger endpoints:

![Swagger endpoints, including device summary and probe](docs/screenshots/swagger-endpoints.png)

Device summary after the router goes offline:

![Device summary showing one online and one offline device](docs/screenshots/device-summary.png)

Simulated probe response:

![Simulated probe response for RTR-101](docs/screenshots/device-probe.png)

## Day Three: SQLite Persistence and Python Runtime

The API now uses SQLAlchemy with a local SQLite database at `./netpulse.db`,
relative to the project root. Device records and alerts survive server restarts.
Each request gets one session; successful requests commit once, while failures
roll back. An online-to-offline status change and its alert are part of the same
transaction. The existing Pydantic models, routes, service rules, and simulated
probe remain unchanged. The database file is local lab data and is ignored by
Git.

Run the app with:

```bash
python -m uvicorn app.main:app --reload
```

`uvicorn` is the ASGI server and the FastAPI `app` is the ASGI application.
ASGI supports asynchronous endpoints such as the simulated probe. This small
lab uses synchronous SQLAlchemy calls from async route handlers, so a database
call briefly occupies the event loop; production workloads should use sync
route handlers or an async database driver. Older WSGI applications use a
synchronous request/response interface and do not provide ASGI's async model.

Run the isolated tests and temporary-database CRUD demonstration with:

```bash
python -m pytest -q
python -m examples.sqlite_crud_demo
```

The demo prints Create, Read, Update, and Delete operations and removes its
temporary database when it exits. Pytest also uses temporary SQLite files and
does not modify `netpulse.db`.

## Day Four: Hands-on 4 - Structured Logging and Request Tracing

**Objective:** Add safe JSON application logs and one request ID across the
FastAPI request lifecycle so an engineer can follow a device operation through
the route, service, and response without logging request bodies or secrets.

This task keeps the existing routes, SQLite database, SQLAlchemy session
commit/rollback boundary, `DeviceRepository` protocol, status codes, and
online-to-offline alert rule unchanged. It adds `structlog`, request-ID
middleware, workflow events, request completion timing, safe domain-error
logging, and a sensitive-field redaction safety net.

Application events are emitted as one JSON object per line. Each HTTP request
uses a validated `X-Request-ID` value or receives a generated UUID, and the same
ID is returned in the response header and included in request-scoped events.
Accepted client IDs are 1-64 characters containing only letters, numbers,
underscores, or hyphens; other values are replaced with a generated ID.
The request ID identifies a request; `device_id` identifies the device involved
in a business event.

Example event fields:

```json
{
  "event": "device_status_changed",
  "level": "info",
  "timestamp": "2026-12-04T12:00:00Z",
  "device_id": "RTR-401",
  "from_status": "online",
  "to_status": "offline",
  "request_id": "lab-trace-401"
}
```

`INFO` records successful registration and status transitions; `WARNING`
records handled 404 and 409 domain errors; `ERROR` records unexpected failures
with a stack trace and exception type. Request completion records include the
method, path, status code, and duration in milliseconds. Uvicorn startup and
access logs remain in their normal format.

Do not log request bodies, credentials, personal data, or raw exception
messages. The configured redactor masks top-level fields named `password`,
`token`, `api_key`, `authorization`, and `secret` (case-insensitive); it is a
last-resort safety net, not permission to log sensitive data or nested objects.
Use a safe, short `X-Request-ID` when supplying one manually.

The application still uses synchronous SQLAlchemy calls from async route
handlers. A database call can briefly occupy the event loop; production
workloads should use synchronous route handlers or an async database driver.

### Run the Hands-on

Install the requirements and start the API from the project root:

```bash
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8001
```

Use a fresh device ID because the SQLite data persists. The following example
registers a router, changes it offline with a supplied request ID, and checks
the response header and alert:

```bash
curl -i -X POST "http://127.0.0.1:8001/devices" \
  -H "Content-Type: application/json" \
  -d '{"device_id":"RTR-401","name":"Branch Router","device_type":"router","ip_address":"192.168.10.41","status":"online"}'

curl -i -X PATCH "http://127.0.0.1:8001/devices/RTR-401/status" \
  -H "Content-Type: application/json" \
  -H "X-Request-ID: lab-trace-401" \
  -d '{"status":"offline"}'

curl "http://127.0.0.1:8001/alerts"
curl "http://127.0.0.1:8001/devices/summary"
curl "http://127.0.0.1:8001/devices/RTR-401/probe"
```

The PATCH response must include `X-Request-ID: lab-trace-401`. In the Uvicorn
console, find `device_status_changed`, `offline_alert_created`, and
`request_completed` with that same ID. Repeat the PATCH: it must not create
another alert. If `RTR-401` already exists, substitute a different unused ID
consistently in the commands.

### Hands-on 4 Checks

- `GET /health`, device listing, summary, alerts, and probe remain available.
- Generated and accepted request IDs are returned in response headers; invalid
  client IDs are replaced and never logged.
- Handled 404 and 409 errors retain their existing response bodies and status
  codes while producing one safe warning each; validation errors remain 422.
- A repeated offline update does not create a duplicate alert, and request
  completion is logged once with method, path, status, and duration.
- The fake-token redaction test masks sensitive keys while preserving safe
  fields. Tests use temporary SQLite databases and do not modify `netpulse.db`.

Run the full verification suite with:

```bash
python -m pytest -q
```

### Output Screenshots

Persisted device list after restarting Uvicorn:

![SQLite device list after restarting the server](docs/screenshots/sqlite-devices.png)

Summary of the two persisted devices:

![SQLite device summary with one online and one offline device](docs/screenshots/sqlite-summary.png)

The single alert created by the online-to-offline transition:

![Persisted offline alert](docs/screenshots/sqlite-alerts.png)

Simulated probe response after the restart:

![Non-mutating simulated probe response](docs/screenshots/sqlite-probe.png)

## Day Five: Advanced FastAPI and Demo Data

`GET /devices` keeps its JSON list response and supports optional `status`,
`device_type`, case-insensitive `search`, `limit`, and `offset` query
parameters. Search matches device IDs, names, and IP addresses. Results are
sorted by `device_id` before pagination. With neither pagination parameter,
all matches are returned; with `offset` but no `limit`, the configured page
size is 20. Limits must be from 1 through 100 and offsets must be non-negative;
invalid values return 422.

Seed the 15 Hands-on 5 demo records from the project root:

```bash
python scripts/seed_devices.py
python scripts/seed_devices.py
```

The first run inserts missing records and reports inserted/skipped counts; the
second run skips the already-present demo rows. IDs are deterministic
`DEMO-...` values derived from the exact device names because `DeviceCreate`
requires a `device_id`. Existing devices are never overwritten: a matching
name or IP address is skipped. The script uses the existing SQLite database
and commits or rolls back its work as one unit.

Verify the filters, invalid pagination, and full test suite with:

```bash
python -m pytest -q
```

Examples for Swagger UI at http://127.0.0.1:8001/docs:
`/devices?status=offline`, `/devices?device_type=router`,
`/devices?search=Cisco`, `/devices?limit=5&offset=5`, and
`/devices?limit=101` (422).

Swagger UI with the existing API routes:

![Hands-on 5 NetPulse Swagger endpoints](docs/screenshots/hands-on-5-api.png)

The React/Vite dashboard is available in `frontend/`. It reads the live device
inventory through the development proxy; the summary is calculated from the
full inventory returned by FastAPI rather than hardcoded demo values. The H5
dashboard screenshot and the later Add Device/search/filter/analytics work are
documented in the following phase checkpoints.

## Day Six: React Device Management

### Backend Checkpoint

The existing `POST /devices` contract is verified. Required fields are
`device_id` (string), `name` (string), `device_type` (`router`, `switch`, or
`server`), and an IPv4 `ip_address`. `status` is optional and defaults to
`online`. A successful registration returns 201 and is committed to SQLite;
duplicate device IDs return 409 with a useful detail message. Registration
events retain the request ID and do not log the request body.

The live verification registered `RTR-106` (`Chennai-Edge-Router`), read it
back from SQLite, and confirmed a duplicate request returns 409. This is an
additional persisted lab device; earlier records and Hands-on 5 seed data were
preserved.

Verified registration response (the `status` field was omitted from the
request, so the API applied its `online` default):

```text
POST /devices -> 201 Created
X-Request-ID: lab-h6-register-106
{"device_id":"RTR-106","name":"Chennai-Edge-Router","device_type":"router","ip_address":"192.168.80.10","status":"online"}

GET /devices/RTR-106 -> 200 OK
{"device_id":"RTR-106","name":"Chennai-Edge-Router","device_type":"router","ip_address":"192.168.80.10","status":"online"}

POST /devices (same device ID) -> 409 Conflict
{"detail":"Device RTR-106 already exists"}
```

`GET /devices` supports combined `search`, `status`, and `device_type` filters,
along with the existing `limit` and `offset` behavior. Examples include
`/devices?search=Chennai`, `/devices?status=offline`,
`/devices?device_type=router`, and
`/devices?status=online&device_type=router`. A search with no matches returns
an empty JSON list.

Verified search output for `GET /devices?search=Chennai`:

```json
[
  {
    "device_id": "RTR-106",
    "name": "Chennai-Edge-Router",
    "device_type": "router",
    "ip_address": "192.168.80.10",
    "status": "online"
  }
]
```

![Hands-on 6 live device search API response](docs/screenshots/hands-on-6-search-output.png)

The backend tests cover required fields, status defaults, type/IP validation,
duplicate handling, filters, and pagination. The full suite result for this
checkpoint is 31 passed with one existing Starlette/httpx deprecation warning.

### React Checkpoint

The React dashboard fetches the complete inventory from `GET /devices` through
the Vite proxy, calculates total/online/offline cards from that full result,
and displays a responsive device table. The Add Device form submits the
existing `device_id`, `name`, `device_type`, `ip_address`, and `status` schema;
successful registration refreshes the inventory and summary. Search, status,
and device-type controls send query parameters to the backend and can be
combined. Clear Filters restores the full inventory. The dashboard also shows
the read-only Hands-on 7 device and alert analytics.

Start the backend and frontend in separate terminals from the project root:

```bash
python -m uvicorn app.main:app --reload --port 8001
cd frontend
npm install
npm run dev
```

Open the Vite URL printed in the frontend terminal (normally
http://127.0.0.1:5173/). Vite proxies `/devices` and `/analytics` to FastAPI on
port 8001, so no backend CORS change is needed.

Browser verification added `RTR-701` successfully, refreshed to 20 devices
(14 online, 6 offline), confirmed a duplicate ID displays the existing 409
message, combined search/status/type filters, checked the no-results state,
and cleared filters. `npm run build` succeeds and `npm run lint` passes without
warnings.

![NetPulse React dashboard on desktop](docs/screenshots/hands-on-7-dashboard-desktop.png)

![NetPulse React dashboard on mobile](docs/screenshots/hands-on-7-dashboard-mobile.png)

## Day Seven: Advanced SQLite Analytics

`GET /analytics/devices` is a read-only endpoint backed by the existing
`devices` table (`device_id`, `name`, `device_type`, `ip_address`, `status`)
and `alerts` table (`id`, `device_id`, `message`, `timestamp`). The database
does not declare an alert foreign key; analytics joins on the shared
`device_id` column. The response includes device totals and per-type status
counts, total alerts, alert counts for every device (including zero-alert
devices), repeated-alert devices, and the latest alert per device (up to 10
devices).

The SQLAlchemy queries use conditional `COUNT`/`SUM` aggregation and AND/OR
predicates for grouped device status, a LEFT OUTER JOIN for zero-alert devices,
INNER JOINs for repeated and latest alerts, `GROUP BY`, `HAVING COUNT(...) > 1`,
`ORDER BY`, and a `ROW_NUMBER()` latest-alert subquery. The endpoint preserves
the existing SQLite database and request-ID middleware.

### Hands-on 7 Alert Demo

Before writing demo alerts, the seeder creates a timestamped SQLite backup in
the project root. On this run, the pre-seed backup was
`netpulse.db-h7-20261204T043929491105Z.bak` (ignored by Git). The first seed
inserted four `DEMO-H7:` alerts (IDs 3-6); the second inserted zero. Two alerts
reference the same existing router, while the other two reference existing
switch and server devices. The two pre-existing alerts (IDs 1-2) and all device
rows were preserved.

Run the idempotent seed or remove only these clearly marked demo alerts with:

```bash
python scripts/seed_demo_alerts.py
python scripts/seed_demo_alerts.py
python scripts/seed_demo_alerts.py --cleanup
```

Every seed or cleanup run backs up `netpulse.db` first. Cleanup matches only
messages beginning `DEMO-H7:`; running the seed again restores the four demo
records. The script selects existing router, switch, and server devices and
never creates or changes device rows.

### Verified Analytics Output

Before the UI registration check, the live database returned 19 devices
(13 online, 6 offline), six total alerts, and one repeated-alert device with
two alerts. The dashboard registration walkthrough added `RTR-701`; the current
inventory is 20 devices (14 online, 6 offline). Per-type counts before that UI
registration were:

| Type | Total | Online | Offline |
| --- | ---: | ---: | ---: |
| Router | 8 | 4 | 4 |
| Server | 5 | 4 | 1 |
| Switch | 6 | 5 | 1 |

The repeated-alert result was:

```json
[
  {
    "device_id": "DEMO-BRANCH-ROUTER-02",
    "device_name": "Branch-Router-02",
    "alert_count": 2
  }
]
```

Live `GET /analytics/devices` response:

![Hands-on 7 live analytics API response](docs/screenshots/hands-on-7-analytics-api.png)

SQLite's query plan scans the device primary-key index and uses an automatic
transient covering index on `alerts.device_id` for the LEFT JOIN. The latest
alert window query scans the small alerts table and uses temporary B-trees for
window/order operations. With only six alert rows, a permanent index was not
justified. After seeding, `PRAGMA integrity_check` returned `ok` and the full
test suite passed (36 passed, one existing Starlette/httpx deprecation warning).
The React analytics panels are included in the dashboard and use the same live
`GET /analytics/devices` response; desktop and mobile captures appear above.

## Day Eight: Hands-on 8 - Django Fundamentals and Admin (Independent Workspace)

Hands-on 8 rebuilds the NetPulse scenario as a separate Django application.
It is located in the sibling `Hands-on-8/` workspace, not in this Git
repository. It has its own `manage.py`, `netpulse_django/` project, `devices/`
app, migrations, templates, and `db.sqlite3`; it does not import this
FastAPI/React application or its SQLite database. The lab is an independent
exercise between Hands-on 7 and Hands-on 9, not a dependency for either one.

### Learning and implementation steps

1. **Create the Django environment:** Check Python, create and activate `.venv`,
  install Django from `requirements.txt`, and keep `.venv`, `db.sqlite3`,
  bytecode, and `.env` out of Git.
2. **Create project and app:** Keep `manage.py` at the workspace root; use
  `netpulse_django/` for project settings/URLs and `devices/` for the device
  feature. Register the app in `INSTALLED_APPS` and use the independent
  default SQLite database.
3. **Model, migrations, and Admin:** Define the unique device ID, name, type,
  IP, status, location, and creation timestamp. Apply the migration and run
  `python manage.py check`, `python manage.py makemigrations --check
  --dry-run`, and `python manage.py showmigrations devices`. Register Django
  Admin list columns, search fields, filters, and ID ordering. Create a
  superuser interactively; never hardcode credentials.
4. **Server-rendered dashboard:** Connect `/`, `/devices/`, and `/admin/`
  through Django URLs and views. Use ORM-backed totals and inventory queries,
  template inheritance (`base.html`, `dashboard.html`,
  `device_list.html`), and plain CSS. Test empty state, combined search/type/
  status filtering, and the URL-reversed Admin Add Device link before seeding.
5. **Repeatable seed and final checks:** Use the management command
  `python manage.py seed_devices` twice. It uses `get_or_create` and preserves
  existing learner rows. Try ORM `all()`, `count()`, `filter()`, and
  `device_name__icontains`, then run `python manage.py check` and
  `python manage.py test`.

Important Django files are `devices/models.py`, `admin.py`, `views.py`,
`urls.py`, `tests.py`, `management/commands/seed_devices.py`,
`templates/devices/`, and `static/devices/site.css`. The concepts and tools are
Django MTV, ORM, migrations, Admin, SQLite, templates, Python virtual
environments, and Django's test client.

A fresh database seed produces **15 devices: 5 routers, 5 switches, 5 servers,
11 online, 4 offline, and 5 locations**. On the existing local H8 database,
the expected IDs already existed, so both seed runs reported
`created=0, existing=15, current_total=15`; device data was preserved. The H8
suite passed **12 tests**, with no migration drift or system-check issues.
Interactive superuser login and an authenticated Admin screenshot were not
verified. This separate lab follows the same network-monitoring story but does
not extend the FastAPI implementation.

## Day Nine: Hands-on 9 - Authentication and Secure Coding

Hands-on 9 adds JWT authentication and Admin/Viewer authorization to this same FastAPI + React project. It does not import the separate Hands-on 8 Django workspace. The SQLite schema change is additive: startup `Base.metadata.create_all()` adds `users` without replacing `devices` or `alerts`.

Before the schema change, an online SQLite backup was created at `netpulse.db-h9-20261204T054044Z.bak`. The verified live database remains at **20 devices, 6 alerts**. The additive `users` table now contains the two active demo accounts; their random passwords and signing key are stored only in the Git-ignored, owner-only `.env` file.

### Four-prompt implementation sequence

1. **Security assessment and user schema:** Run `python -m pytest -q` and
  `npm --prefix frontend run build` for the baseline. Record confirmed
  controls and gaps in `SECURITY_ASSESSMENT.md`. Add `UserRow` and safe
  `LoginRequest`, `UserResponse`, and `TokenResponse` schemas; check unique
  usernames, constrained roles, active state, UTC timestamps, and that
  profile responses never contain password hashes. Let the existing
  `Base.metadata.create_all()` add the table without replacing device/alert
  data.
2. **JWT and secure backend:** Install PyJWT, `pwdlib[argon2]`, and
  python-dotenv. Configure a strong environment signing key, HS256 and
  30-minute expiry, explicit CORS origins, and `.env.example` placeholders.
  Add safe Argon2 hashing/verification, token validation, login/profile
  routes, database-backed active-user/role checks, protected data reads, and
  Admin-only device create/status writes. Add generic 401, Viewer 403,
  validation protections, security headers, and isolated security tests.
3. **React login and protected dashboard:** Add the accessible login page,
  in-memory auth context, typed API client, role display, and logout. Attach
  bearer tokens only to the backend; request protected data only after login.
  Hide write controls for Viewers, return to login on 401, preserve session
  state on 403, clear data on logout, and require login after refresh. Verify
  the Vite proxy and run frontend build plus backend tests.
4. **Demo users and final verification:** Put two different passwords of at
  least 12 characters in ignored local `.env`, seed Admin and Viewer with
  `python -m scripts.seed_users` twice, and confirm the second run skips both.
  Verify successful logins/profiles, Admin writes, Viewer reads/403 writes,
  401 without a valid token, headers, CORS, safe logs, and unchanged devices
  and alerts. Do not expose passwords, hashes, or tokens in commits or
  screenshots.

### Local configuration

The local `.env` contains a generated strong `JWT_SECRET_KEY` and two different random demo passwords of at least 12 characters. The file is ignored by Git and has mode `600`. Keep its values private; do not paste them into chat, screenshots, logs, or Git. A local random signing key is generated in memory if `JWT_SECRET_KEY` is absent, but it changes on restart, invalidating outstanding tokens. Configure the environment key for stable local sessions and multi-worker deployments.

Generate a signing key locally with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

`DEMO_ADMIN_PASSWORD` and `DEMO_VIEWER_PASSWORD` must differ. The app does not create credentials automatically. After setting the local values, run the idempotent seed twice:

```bash
python -m scripts.seed_users
python -m scripts.seed_users
```

The first run created `netpulse-admin` and `netpulse-viewer`; the second skipped both. Output was `created=2, existing=0, current_total=2`, followed by `created=0, existing=2, current_total=2`. Existing accounts are not overwritten. The command reports only counts and never prints passwords or hashes. Automated seeder tests use temporary databases.

### Passwords and tokens

Passwords are one-way hashed with Argon2 through `pwdlib`; the application stores only the resulting hash and verifies submitted passwords against it. JWTs are not password hashes: they are signed, time-limited bearer credentials. NetPulse signs them with fixed **HS256**, includes required `sub`, `iat`, and `exp` claims, and expires them after **30 minutes**. The token contains a user ID, not a password or hash; signing provides integrity, not encryption. Active state and role are looked up from SQLite for each request, so deactivated/deleted users are rejected and role changes take effect at the API boundary.

The React app keeps the access token in memory only. It attaches the bearer header only to the configured backend origin. A page refresh requires a new login; logout clears the token and unmounts the dashboard. A 401 returns to login, while 403 remains an authorization error without logging the user out.

### Route permissions

| Route / operation | Access |
| --- | --- |
| `GET /health`, `POST /auth/login`, `/docs`, `/openapi.json` | Public |
| `GET /auth/me` | Authenticated Admin or Viewer |
| Device, alert, and analytics reads | Authenticated Admin or Viewer |
| `POST /devices`, `PATCH /devices/{device_id}/status` | Admin only |

Missing, invalid, expired, inactive-user, or deleted-user credentials return generic **401** with `WWW-Authenticate: Bearer`. A valid Viewer attempting a write receives **403**. Login and protected profile/device data use the existing Vite proxy; it targets API port 8001 by default and supports `VITE_API_PROXY_TARGET` override. Direct browser API origins are restricted to `http://localhost:5173` and `http://127.0.0.1:5173` by default.

### Run and verify

From the project root, activate the existing virtual environment, then start the backend and frontend in separate terminals:

```bash
source .venv/bin/activate
python -m uvicorn app.main:app --reload --port 8001
```

```bash
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

Open http://127.0.0.1:5173/. The login form does not load dashboard data before authentication. Once demo passwords are configured and seeded, verify both roles, Add Device/status controls, logout, and refresh. Admin writes are protected by FastAPI regardless of whether a client hides its controls.

Verification run for this checkpoint:

- Baseline: **36 backend tests passed**; frontend production build succeeded.
- Final backend: **56 tests passed**, with one existing Starlette/httpx deprecation warning.
- `npm --prefix frontend run build`: succeeded.
- Backend tests cover Argon2 hashing, malformed stored hashes, required/expired/tampered JWTs, generic 401s, safe profile schemas, inactive/deleted users, live role enforcement, Viewer 403 writes, Admin writes, input bounds, safe validation errors, CORS, security headers, and idempotent/preserving user seeding.
- Live checks: both demo logins and safe profile reads returned 200; Viewer device reads returned 200 and Viewer writes returned 403. Admin create/status writes return 201/200 in isolated tests. Unauthenticated `GET /devices` returns 401 with `WWW-Authenticate: Bearer`; health returns 200 with the security headers. SQLite integrity is `ok`; devices/alerts remain 20/6 and there are 2 active users.
- Browser-level Admin/Viewer dashboard controls, logout, and refresh were not exercised with the local credentials; the automated API role matrix covers the authorization boundary.

Final Hands-on 9 UI evidence currently available is the sign-in screen with
empty fields; no password or token appears in either capture. Authenticated
Admin/Viewer dashboard screenshots were not captured.

![Hands-on 9 sign-in screen, 390 by 844 capture](docs/screenshots/hands-on-9-login.png)

![Hands-on 9 narrow sign-in capture, 320 by 819](docs/screenshots/hands-on-9-login-mobile.png)

Capture Admin dashboard, Viewer read-only dashboard, and authorized 403 evidence after local seeding. Never capture passwords, bearer tokens, or hashes.

### Verified protections and remaining limits

Pydantic bounds device IDs, names, and search inputs; query values use SQLAlchemy's bound expression API. React renders API text through JSX rather than raw HTML. Validation responses omit submitted input values. The app adds `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: strict-origin-when-cross-origin`; CORS uses explicit frontend origins and only required methods/headers.

This is a local HTTP learning app, not production identity infrastructure. It has no MFA, refresh tokens, token revocation, password reset, account lockout, or production login rate limiting. Use HTTPS, durable secret management, and appropriate operational controls before deployment.

## Tests and architecture

```bash
python -m pytest -q
```

The routes validate requests, and application exception handlers translate domain errors into HTTP responses. The service owns business rules and detects transitions. The SQLAlchemy repository implements the `DeviceRepository` contract, while the request-scoped session commits or rolls back each unit of work. The in-memory repository remains useful for isolated service tests. These modules run together as one deployable modular monolith.