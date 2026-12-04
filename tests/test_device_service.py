import asyncio
from datetime import timezone

import pytest

from app.models import DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DEFAULT_PAGE_SIZE,
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)
from app.services.probe import simulate_device_probe


@pytest.fixture
def service():
    return DeviceService(InMemoryDeviceRepository())


@pytest.fixture
def device():
    return DeviceCreate(
        device_id="RTR-101",
        name="Branch Router",
        device_type="router",
        ip_address="192.168.10.1",
    )


def test_registration_and_lookup(service, device):
    registered = service.register(device)
    assert registered.status == "online"
    assert service.get(device.device_id) == registered
    assert service.list() == [registered]


def test_list_filters_search_and_paginates_in_device_id_order(service, device):
    service.register(device.model_copy(update={"device_id": "C-CISCO", "name": "Cisco Core"}))
    service.register(
        device.model_copy(update={"device_id": "A-BRANCH", "status": "offline"})
    )
    service.register(
        device.model_copy(update={"device_id": "B-SWITCH", "device_type": "switch"})
    )

    assert [item.device_id for item in service.list()] == ["A-BRANCH", "B-SWITCH", "C-CISCO"]
    assert [item.device_id for item in service.list(status="offline")] == ["A-BRANCH"]
    assert [item.device_id for item in service.list(device_type="switch")] == ["B-SWITCH"]
    assert [item.device_id for item in service.list(search="cIsCo")] == ["C-CISCO"]
    assert [item.device_id for item in service.list(limit=1, offset=1)] == ["B-SWITCH"]
    assert [item.device_id for item in service.list(offset=1)] == ["B-SWITCH", "C-CISCO"]


def test_list_offset_without_limit_uses_default_page_size(service, device):
    for index in range(DEFAULT_PAGE_SIZE + 2):
        service.register(
            device.model_copy(update={"device_id": f"NODE-{index:02}", "name": f"Node {index:02}"})
        )

    page = service.list(offset=1)
    assert len(page) == DEFAULT_PAGE_SIZE
    assert page[0].device_id == "NODE-01"
    assert page[-1].device_id == "NODE-20"


def test_empty_summary(service):
    assert service.get_device_summary().model_dump() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "device_types": [],
    }


def test_simulated_probe():
    assert asyncio.run(simulate_device_probe("RTR-101")) == {
        "device_id": "RTR-101",
        "reachable": True,
        "simulated": True,
    }


def test_populated_summary(service, device):
    service.register(device.model_copy(update={"device_type": "switch"}))
    service.register(device.model_copy(update={"device_id": "RTR-102", "device_type": "router"}))
    service.register(device.model_copy(update={"device_id": "SW-103", "device_type": "switch"}))
    service.update_status("RTR-102", "offline")
    assert service.get_device_summary().model_dump() == {
        "total_devices": 3,
        "online_count": 2,
        "offline_count": 1,
        "device_types": ["router", "switch"],
    }


def test_duplicate_registration(service, device):
    service.register(device)
    with pytest.raises(DeviceAlreadyExistsError):
        service.register(device)


def test_missing_device(service):
    with pytest.raises(DeviceNotFoundError):
        service.get("missing")
    with pytest.raises(DeviceNotFoundError):
        service.update_status("missing", "offline")


def test_initial_offline_registration_has_no_alert(service, device):
    service.register(device.model_copy(update={"status": "offline"}))
    assert service.list_alerts() == []


def test_offline_transition_and_repeated_update(service, device):
    service.register(device)
    assert service.update_status(device.device_id, "offline").status == "offline"
    service.update_status(device.device_id, "offline")
    alerts = service.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == device.device_id
    assert alerts[0].timestamp.utcoffset() == timezone.utc.utcoffset(None)
    service.update_status(device.device_id, "online")
    service.update_status(device.device_id, "offline")
    assert len(service.list_alerts()) == 2


def test_repository_returns_copies(service, device):
    registered = service.register(device)
    registered.name = "Changed"
    service.list()[0].status = "offline"
    assert service.get(device.device_id).name == "Branch Router"
    assert service.get(device.device_id).status == "online"
    service.update_status(device.device_id, "offline")
    service.list_alerts()[0].message = "Changed"
    assert service.list_alerts()[0].message != "Changed"