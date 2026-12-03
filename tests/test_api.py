import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.main as main_module
from app.db.database import Base, create_session_dependency, get_session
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
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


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


def test_openapi_contract(client):
    schema = client.get("/openapi.json").json()
    assert sum(len(methods) for methods in schema["paths"].values()) == 8
    assert "/devices/summary" in schema["paths"]
    assert "404" in schema["paths"]["/devices/{device_id}/probe"]["get"]["responses"]
    assert "409" in schema["paths"]["/devices"]["post"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}"]["get"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}/status"]["patch"]["responses"]