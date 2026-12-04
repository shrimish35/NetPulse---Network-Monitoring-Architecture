from __future__ import annotations

import structlog

from app.events import create_offline_alert
from app.logging_config import safe_device_id
from app.models import AlertResponse, DeviceCreate, DeviceResponse, DeviceStatus, DeviceSummary, DeviceType
from app.repositories.contracts import DeviceRepository


DEFAULT_PAGE_SIZE = 20


class DeviceAlreadyExistsError(Exception):
    def __init__(self, device_id: str) -> None:
        self.device_id = device_id
        super().__init__(f"Device {device_id} already exists")


class DeviceNotFoundError(Exception):
    def __init__(self, device_id: str) -> None:
        self.device_id = device_id
        super().__init__(f"Device {device_id} not found")


class DeviceService:
    def __init__(self, repository: DeviceRepository) -> None:
        self.repository = repository
        self.logger = structlog.get_logger(__name__)

    def register(self, device: DeviceCreate) -> DeviceResponse:
        if self.repository.get_device(device.device_id) is not None:
            raise DeviceAlreadyExistsError(device.device_id)
        registered = self.repository.add_device(device)
        self.logger.info("device_registered", device_id=safe_device_id(device.device_id))
        return registered

    def list(
        self,
        status: DeviceStatus | None = None,
        device_type: DeviceType | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[DeviceResponse]:
        devices = sorted(self.repository.list_devices(), key=lambda device: device.device_id)
        if status is not None:
            devices = [device for device in devices if device.status == status]
        if device_type is not None:
            devices = [device for device in devices if device.device_type == device_type]
        if search and (query := search.strip().casefold()):
            devices = [
                device
                for device in devices
                if query in device.device_id.casefold()
                or query in device.name.casefold()
                or query in str(device.ip_address).casefold()
            ]
        if limit is not None or offset is not None:
            start = offset or 0
            page_size = limit if limit is not None else DEFAULT_PAGE_SIZE
            devices = devices[start : start + page_size]
        return devices

    def get_device_summary(self) -> DeviceSummary:
        devices = self.repository.list_devices()
        counts = {"online": 0, "offline": 0}
        device_types = set()
        for device in devices:
            counts[device.status] += 1
            device_types.add(device.device_type)
        return DeviceSummary(
            total_devices=len(devices),
            online_count=counts["online"],
            offline_count=counts["offline"],
            device_types=sorted(device_types),
        )

    def get(self, device_id: str) -> DeviceResponse:
        device = self.repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(device_id)
        return device

    def update_status(self, device_id: str, status: DeviceStatus) -> DeviceResponse:
        previous = self.get(device_id)
        updated = self.repository.update_status(device_id, status)
        if previous.status != updated.status:
            self.logger.info(
                "device_status_changed",
                device_id=safe_device_id(device_id),
                from_status=previous.status,
                to_status=updated.status,
            )
        if previous.status == "online" and updated.status == "offline":
            create_offline_alert(self.repository, device_id)
            self.logger.info("offline_alert_created", device_id=safe_device_id(device_id))
        return updated

    def list_alerts(self) -> list[AlertResponse]:
        return self.repository.list_alerts()