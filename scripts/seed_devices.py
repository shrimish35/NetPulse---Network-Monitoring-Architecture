from pathlib import Path
import re
import sys

PROJECT_ROOT = str(Path(__file__).resolve().parents[1])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import app.db.models
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import Base, SessionLocal, engine
from app.db.models import DeviceRow
from app.logging_config import configure_logging
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceService


SEED_DEVICES = (
    ("Cisco-Core-Router-01", "router", "192.168.60.11", "online"),
    ("Branch-Router-02", "router", "192.168.60.12", "offline"),
    ("Office-Router-03", "router", "192.168.60.13", "online"),
    ("Edge-Router-04", "router", "192.168.60.14", "online"),
    ("Lab-Router-05", "router", "192.168.60.15", "offline"),
    ("Cisco-Edge-Switch-01", "switch", "10.20.60.21", "online"),
    ("Floor-Switch-02", "switch", "10.20.60.22", "online"),
    ("Branch-Switch-03", "switch", "10.20.60.23", "offline"),
    ("Lab-Switch-04", "switch", "10.20.60.24", "online"),
    ("Access-Switch-05", "switch", "10.20.60.25", "online"),
    ("App-Server-01", "server", "172.16.60.31", "online"),
    ("Database-Server-02", "server", "172.16.60.32", "online"),
    ("Backup-Server-03", "server", "172.16.60.33", "offline"),
    ("File-Server-04", "server", "172.16.60.34", "online"),
    ("Monitoring-Server-05", "server", "172.16.60.35", "online"),
)


def demo_device_id(name: str) -> str:
    slug = re.sub(r"[^A-Z0-9]+", "-", name.upper()).strip("-")
    return f"DEMO-{slug}"


def seed_devices(session: Session) -> tuple[int, int]:
    existing_rows = session.scalars(select(DeviceRow)).all()
    existing_ids = {row.device_id for row in existing_rows}
    existing_names = {row.name for row in existing_rows}
    existing_ips = {row.ip_address for row in existing_rows}
    service = DeviceService(SQLAlchemyDeviceRepository(session))
    inserted = 0
    skipped = 0

    for name, device_type, ip_address, status in SEED_DEVICES:
        device_id = demo_device_id(name)
        if name in existing_names or ip_address in existing_ips or device_id in existing_ids:
            skipped += 1
            continue

        service.register(
            DeviceCreate(
                device_id=device_id,
                name=name,
                device_type=device_type,
                ip_address=ip_address,
                status=status,
            )
        )
        existing_ids.add(device_id)
        existing_names.add(name)
        existing_ips.add(ip_address)
        inserted += 1

    return inserted, skipped


def main() -> None:
    configure_logging()
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        try:
            inserted, skipped = seed_devices(session)
            session.commit()
        except BaseException:
            session.rollback()
            raise
    print(f"Inserted {inserted} demo devices; skipped {skipped} existing devices.")


if __name__ == "__main__":
    main()