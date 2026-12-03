from datetime import timezone

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.db.database import Base, create_session_dependency
from app.db.models import AlertRow, DeviceRow
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceService


@pytest.fixture
def session_factory(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'repository-test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    engine.dispose()


@pytest.fixture
def device():
    return DeviceCreate(
        device_id="RTR-101",
        name="Branch Router",
        device_type="router",
        ip_address="192.168.10.1",
    )


def test_repository_persists_across_sessions_and_records_single_alert(session_factory, device):
    dependency = create_session_dependency(session_factory)
    session_generator = dependency()
    session = next(session_generator)
    service = DeviceService(SQLAlchemyDeviceRepository(session))
    service.register(device)
    service.update_status(device.device_id, "offline")
    service.update_status(device.device_id, "offline")
    with pytest.raises(StopIteration):
        next(session_generator)

    with session_factory() as verification_session:
        repository = SQLAlchemyDeviceRepository(verification_session)
        assert repository.get_device(device.device_id).status == "offline"
        alerts = repository.list_alerts()
        assert len(alerts) == 1
        assert alerts[0].device_id == device.device_id
        assert alerts[0].timestamp.utcoffset() == timezone.utc.utcoffset(None)


def test_failed_unit_of_work_rolls_back_status_and_alert(session_factory, device):
    dependency = create_session_dependency(session_factory)
    setup_generator = dependency()
    setup_session = next(setup_generator)
    DeviceService(SQLAlchemyDeviceRepository(setup_session)).register(device)
    with pytest.raises(StopIteration):
        next(setup_generator)

    failed_generator = dependency()
    failed_session = next(failed_generator)
    service = DeviceService(SQLAlchemyDeviceRepository(failed_session))
    service.update_status(device.device_id, "offline")
    failed_session.flush()
    with pytest.raises(RuntimeError, match="injected failure"):
        failed_generator.throw(RuntimeError("injected failure"))

    with session_factory() as verification_session:
        stored_device = verification_session.scalar(
            select(DeviceRow).where(DeviceRow.device_id == device.device_id)
        )
        stored_alert = verification_session.scalar(select(AlertRow))
        assert stored_device.status == "online"
        assert stored_alert is None