import json
import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.main as main_module
from app.db.database import Base, create_session_dependency, get_session
from app.logging_config import format_safe_exception, redact_sensitive_fields
from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'api-test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    test_session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(main_module, "engine", engine)
    app.dependency_overrides[get_session] = create_session_dependency(test_session_factory)
    try:
        with TestClient(app, raise_server_exceptions=False) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def structured_log_records(caplog):
    from structlog.processors import JSONRenderer

    renderer = JSONRenderer()
    rendered_records = []
    for record in caplog.records:
        if not record.name.startswith("app") or not isinstance(record.msg, dict):
            continue
        event = dict(record.msg)
        if event.get("exc_info") is True and record.exc_info:
            event["exc_info"] = record.exc_info
        event = format_safe_exception(None, record.levelname.lower(), event)
        rendered_records.append(json.loads(renderer(None, record.levelname.lower(), event)))
    return rendered_records


def test_api_walkthrough(client):
    device = {
        "device_id": "RTR-101",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.1",
        "status": "online",
    }
    assert client.get("/health").json() == {"status": "ok"}
    assert client.post("/devices", json=device).status_code == 201
    assert client.post("/devices", json=device).status_code == 409
    assert len(client.get("/devices").json()) == 1
    assert client.get("/devices/RTR-101").json()["status"] == "online"
    for _ in range(2):
        response = client.patch("/devices/RTR-101/status", json={"status": "offline"})
        assert response.status_code == 200
        assert response.json()["status"] == "offline"
    alerts = client.get("/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["device_id"] == "RTR-101"
    assert client.get("/devices/missing").status_code == 404
    assert client.patch("/devices/missing/status", json={"status": "offline"}).status_code == 404


def test_device_list_query_filters_and_pagination(client):
    devices = [
        {
            "device_id": "C-CISCO",
            "name": "Cisco Core Router",
            "device_type": "router",
            "ip_address": "192.168.10.13",
            "status": "online",
        },
        {
            "device_id": "A-BRANCH",
            "name": "Branch Router",
            "device_type": "router",
            "ip_address": "192.168.10.11",
            "status": "offline",
        },
        {
            "device_id": "B-SWITCH",
            "name": "Floor Switch",
            "device_type": "switch",
            "ip_address": "192.168.10.12",
            "status": "online",
        },
    ]
    for device in devices:
        assert client.post("/devices", json=device).status_code == 201

    assert [item["device_id"] for item in client.get("/devices").json()] == [
        "A-BRANCH", "B-SWITCH", "C-CISCO"
    ]
    assert [item["device_id"] for item in client.get("/devices?status=offline").json()] == [
        "A-BRANCH"
    ]
    assert [item["device_id"] for item in client.get("/devices?device_type=router").json()] == [
        "A-BRANCH", "C-CISCO"
    ]
    assert [item["device_id"] for item in client.get("/devices?search=cIsCo").json()] == [
        "C-CISCO"
    ]
    assert [item["device_id"] for item in client.get("/devices?limit=1&offset=1").json()] == [
        "B-SWITCH"
    ]
    assert [item["device_id"] for item in client.get("/devices?offset=1").json()] == [
        "B-SWITCH", "C-CISCO"
    ]


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "offset=-1"])
def test_device_list_rejects_invalid_pagination(client, query):
    assert client.get(f"/devices?{query}").status_code == 422


def test_summary_and_probe(client):
    router = {
        "device_id": "RTR-101",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.1",
        "status": "online",
    }
    switch = {
        "device_id": "SW-102",
        "name": "Floor Switch",
        "device_type": "switch",
        "ip_address": "192.168.10.2",
        "status": "online",
    }
    assert client.post("/devices", json=router).status_code == 201
    assert client.post("/devices", json=switch).status_code == 201
    assert client.get("/devices/summary").json() == {
        "total_devices": 2,
        "online_count": 2,
        "offline_count": 0,
        "device_types": ["router", "switch"],
    }
    for _ in range(2):
        assert client.patch("/devices/RTR-101/status", json={"status": "offline"}).status_code == 200
    assert client.get("/devices/summary").json()["offline_count"] == 1
    alerts = client.get("/alerts").json()
    assert len(alerts) == 1
    assert client.get("/devices/RTR-101/probe").json() == {
        "device_id": "RTR-101", "reachable": True, "simulated": True
    }
    assert client.get("/devices/RTR-101").json()["status"] == "offline"
    assert client.get("/alerts").json() == alerts
    assert client.get("/devices/missing/probe").json() == {"detail": "Device missing not found"}
    assert client.get("/devices/missing/probe").status_code == 404
    assert client.post("/devices", json=router).json() == {"detail": "Device RTR-101 already exists"}
    assert client.patch("/devices/RTR-101/status", json={"status": "invalid"}).status_code == 422


@pytest.mark.parametrize(
    "field,value",
    [("ip_address", "2001:db8::1"), ("ip_address", "999.1.1.1"),
     ("device_type", "desktop"), ("status", "unknown")],
)
def test_invalid_device_returns_422(client, field, value):
    device = {
        "device_id": "RTR-101",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.1",
    }
    device[field] = value
    assert client.post("/devices", json=device).status_code == 422


def test_device_registration_requires_name_and_defaults_status(client):
    device = {
        "device_id": "RTR-101",
        "device_type": "router",
        "ip_address": "192.168.10.1",
    }
    assert client.post("/devices", json=device).status_code == 422

    device["name"] = "Branch Router"
    response = client.post("/devices", json=device)
    assert response.status_code == 201
    assert response.json()["status"] == "online"


def test_openapi_contract(client):
    schema = client.get("/openapi.json").json()
    assert sum(len(methods) for methods in schema["paths"].values()) == 9
    assert "/analytics/devices" in schema["paths"]
    assert "/devices/summary" in schema["paths"]
    assert "404" in schema["paths"]["/devices/{device_id}/probe"]["get"]["responses"]
    assert "409" in schema["paths"]["/devices"]["post"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}"]["get"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}/status"]["patch"]["responses"]


def test_analytics_endpoint_returns_alert_workflow_and_request_id(client):
    router = {
        "device_id": "RTR-ANALYTICS-1",
        "name": "Analytics Router",
        "device_type": "router",
        "ip_address": "192.168.70.1",
        "status": "online",
    }
    switch = {
        "device_id": "SW-ANALYTICS-1",
        "name": "Analytics Switch",
        "device_type": "switch",
        "ip_address": "192.168.70.2",
        "status": "online",
    }
    assert client.post("/devices", json=router).status_code == 201
    assert client.post("/devices", json=switch).status_code == 201
    assert client.patch(
        "/devices/RTR-ANALYTICS-1/status", json={"status": "offline"}
    ).status_code == 200
    assert client.patch(
        "/devices/RTR-ANALYTICS-1/status", json={"status": "online"}
    ).status_code == 200
    assert client.patch(
        "/devices/RTR-ANALYTICS-1/status", json={"status": "offline"}
    ).status_code == 200

    response = client.get(
        "/analytics/devices",
        headers={"X-Request-ID": "lab-h7-analytics"},
    )
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "lab-h7-analytics"
    analytics = response.json()
    assert (
        analytics["total_devices"],
        analytics["online_devices"],
        analytics["offline_devices"],
    ) == (2, 1, 1)
    assert analytics["devices_by_type"] == [
        {
            "device_type": "router",
            "total_devices": 1,
            "online_devices": 0,
            "offline_devices": 1,
        },
        {
            "device_type": "switch",
            "total_devices": 1,
            "online_devices": 1,
            "offline_devices": 0,
        },
    ]
    assert analytics["total_alerts"] == 2
    assert {
        row["device_id"]: row["alert_count"]
        for row in analytics["alert_counts_by_device"]
    } == {"RTR-ANALYTICS-1": 2, "SW-ANALYTICS-1": 0}
    assert analytics["repeated_alert_devices"] == [
        {
            "device_id": "RTR-ANALYTICS-1",
            "device_name": "Analytics Router",
            "alert_count": 2,
        }
    ]
    assert analytics["latest_alerts"][0]["device_id"] == "RTR-ANALYTICS-1"
    assert analytics["latest_alerts"][0]["alert_id"] == 2


def test_analytics_endpoint_returns_empty_aggregates(client):
    response = client.get("/analytics/devices")
    assert response.status_code == 200
    assert response.json() == {
        "total_devices": 0,
        "online_devices": 0,
        "offline_devices": 0,
        "devices_by_type": [],
        "total_alerts": 0,
        "alert_counts_by_device": [],
        "repeated_alert_devices": [],
        "latest_alerts": [],
    }


def test_request_id_is_generated_validated_and_returned(client):
    generated = client.get("/health")
    assert re.fullmatch(r"[0-9a-f]{32}", generated.headers["X-Request-ID"])

    supplied = client.get("/health", headers={"X-Request-ID": "lab-trace_101"})
    assert supplied.headers["X-Request-ID"] == "lab-trace_101"

    invalid = client.get("/health", headers={"X-Request-ID": "bad request id"})
    assert re.fullmatch(r"[0-9a-f]{32}", invalid.headers["X-Request-ID"])
    assert invalid.headers["X-Request-ID"] != "bad request id"


def test_workflow_logs_share_request_id_and_create_one_alert(client, caplog):
    device = {
        "device_id": "RTR-TRACE-201",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.21",
        "status": "online",
    }
    assert client.post("/devices", json=device).status_code == 201
    caplog.clear()

    response = client.patch(
        "/devices/RTR-TRACE-201/status",
        json={"status": "offline"},
        headers={"X-Request-ID": "lab-trace-201"},
    )
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "lab-trace-201"
    trace_records = [
        record for record in structured_log_records(caplog)
        if record.get("request_id") == "lab-trace-201"
    ]
    events = [record["event"] for record in trace_records]
    assert "device_status_changed" in events
    assert "offline_alert_created" in events
    assert events.count("request_completed") == 1
    for record in trace_records:
        assert record["level"] in {"info", "warning", "error"}
        assert "timestamp" in record

    caplog.clear()
    repeated = client.patch(
        "/devices/RTR-TRACE-201/status",
        json={"status": "offline"},
        headers={"X-Request-ID": "lab-trace-repeat"},
    )
    assert repeated.status_code == 200
    assert repeated.headers["X-Request-ID"] == "lab-trace-repeat"
    repeat_records = structured_log_records(caplog)
    repeat_events = [record["event"] for record in repeat_records if record.get("request_id") == "lab-trace-repeat"]
    assert "offline_alert_created" not in repeat_events
    assert "device_status_changed" not in repeat_events
    assert len(client.get("/alerts").json()) == 1


def test_domain_error_and_request_completion_are_logged_once(client, caplog):
    response = client.get(
        "/devices/unknown-404",
        headers={"X-Request-ID": "lab-trace-301"},
    )
    assert response.status_code == 404
    assert response.json() == {"detail": "Device unknown-404 not found"}
    records = structured_log_records(caplog)
    trace_records = [record for record in records if record.get("request_id") == "lab-trace-301"]
    warnings = [record for record in trace_records if record["level"] == "warning"]
    completions = [record for record in trace_records if record["event"] == "request_completed"]
    assert len(warnings) == 1
    assert warnings[0]["event"] == "device_not_found"
    assert warnings[0]["error_type"] == "DeviceNotFoundError"
    assert warnings[0]["device_id"] == "unknown-404"
    assert len(completions) == 1
    assert completions[0]["status_code"] == 404


def test_unexpected_error_is_logged_safely_and_response_is_traced(client, caplog, monkeypatch):
    def fail_list(self, **kwargs):
        raise RuntimeError("private exception detail")

    monkeypatch.setattr("app.services.device_service.DeviceService.list", fail_list)
    response = client.get("/devices", headers={"X-Request-ID": "lab-trace-error"})
    assert response.status_code == 500
    assert response.headers["X-Request-ID"] == "lab-trace-error"
    records = structured_log_records(caplog)
    trace_records = [record for record in records if record.get("request_id") == "lab-trace-error"]
    failures = [record for record in trace_records if record["event"] == "request_failed"]
    completions = [record for record in trace_records if record["event"] == "request_completed"]
    assert len(failures) == 1
    assert failures[0]["error_type"] == "RuntimeError"
    assert "exception" in failures[0]
    assert "private exception detail" not in failures[0]["exception"]
    assert len(completions) == 1
    assert completions[0]["status_code"] == 500


def test_sensitive_fields_are_redacted_in_json_logs():
    from structlog.processors import JSONRenderer

    event = {
        "event": "redaction_probe",
        "token": "DEMO-DO-NOT-USE",
        "API_KEY": "DEMO-API-KEY",
        "device_id": "RTR-TEST",
    }
    rendered = JSONRenderer()(None, "info", redact_sensitive_fields(None, "info", event))
    record = json.loads(rendered)
    assert record["token"] == "***"
    assert record["API_KEY"] == "***"
    assert record["device_id"] == "RTR-TEST"
    assert "DEMO-DO-NOT-USE" not in rendered
    assert "DEMO-API-KEY" not in rendered