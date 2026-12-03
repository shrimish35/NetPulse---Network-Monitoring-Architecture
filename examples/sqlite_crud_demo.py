import tempfile
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.database import Base
from app.db.models import DeviceRow
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceService


def main() -> None:
    with tempfile.TemporaryDirectory() as directory:
        database_path = Path(directory) / "crud-demo.db"
        engine = create_engine(
            f"sqlite:///{database_path}",
            connect_args={"check_same_thread": False},
        )
        Base.metadata.create_all(bind=engine)
        session_factory = sessionmaker(bind=engine, expire_on_commit=False)
        sample_device = DeviceCreate(
            device_id="DEMO-001",
            name="Demo Router",
            device_type="router",
            ip_address="192.168.10.99",
        )

        with session_factory.begin() as session:
            created = SQLAlchemyDeviceRepository(session).add_device(sample_device)
        print(f"Create: {created.device_id}")

        with session_factory.begin() as session:
            found = SQLAlchemyDeviceRepository(session).get_device(sample_device.device_id)
            print(f"Read: {found.name}")

        with session_factory.begin() as session:
            updated = DeviceService(SQLAlchemyDeviceRepository(session)).update_status(
                sample_device.device_id, "offline"
            )
        print(f"Update: {updated.device_id} is {updated.status}")

        with session_factory.begin() as session:
            row = session.get(DeviceRow, sample_device.device_id)
            session.delete(row)
        print(f"Delete: {sample_device.device_id} removed from the temporary database")
        engine.dispose()


if __name__ == "__main__":
    main()