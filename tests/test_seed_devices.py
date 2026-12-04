from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.db.database import Base
from app.db.models import DeviceRow
from scripts.seed_devices import SEED_DEVICES, seed_devices


def test_seed_is_idempotent_and_preserves_existing_records(tmp_path):
    from sqlalchemy import create_engine

    engine = create_engine(
        f"sqlite:///{tmp_path / 'seed-test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)

    with session_factory() as session:
        unrelated = DeviceRow(
            device_id="KEEP-001",
            name="Existing Router",
            device_type="router",
            ip_address="192.168.10.1",
            status="online",
        )
        matching_name = DeviceRow(
            device_id="existing-uuid-001",
            name=SEED_DEVICES[0][0],
            device_type="router",
            ip_address="192.168.60.99",
            status="offline",
        )
        session.add_all([unrelated, matching_name])
        session.commit()

        assert seed_devices(session) == (14, 1)
        session.commit()

        assert seed_devices(session) == (0, 15)
        session.commit()

        rows = session.scalars(select(DeviceRow).order_by(DeviceRow.device_id)).all()
        assert len(rows) == 16
        assert session.get(DeviceRow, "KEEP-001").name == "Existing Router"
        preserved_demo = session.get(DeviceRow, "existing-uuid-001")
        assert preserved_demo.ip_address == "192.168.60.99"
        assert preserved_demo.status == "offline"
        seeded = [row for row in rows if row.name in {item[0] for item in SEED_DEVICES}]
        assert len(seeded) == len(SEED_DEVICES)

    engine.dispose()