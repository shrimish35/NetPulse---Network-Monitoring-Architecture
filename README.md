# NetPulse

A small device-monitoring API for an architecture exercise. It does not ping devices or persist data.

## Setup and run

Open the `NetPulse` folder in VS Code, select its `.venv` Python interpreter, and run from the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs for the API endpoints or http://127.0.0.1:8000/openapi.json for the generated contract. FastAPI builds the OpenAPI schema from route declarations, response codes, and Pydantic models.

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

Memory is local to the application process and resets on restart. Restart for a clean walkthrough or use another ID. Multiple worker processes do not share data.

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

## Tests and architecture

```bash
python -m pytest -q
```

The routes validate requests, and application exception handlers translate domain errors into HTTP responses. The service owns business rules and detects transitions. The repository owns in-memory storage and returns copies. The event function records an alert through the repository. These modules run together as one deployable modular monolith. A future database-backed repository can implement the same methods and be injected into the service without changing its business rules.