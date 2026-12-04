from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.db.database import Base
from app.db.models import AlertRow, DeviceRow
from app.repositories.sqlalchemy_analytics_repository import SQLAlchemyAnalyticsRepository
from scripts.seed_demo_alerts import cleanup_demo_alerts, seed_demo_alerts


@pytest.fixture
def session_factory(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'analytics-test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    yield factory
    engine.dispose()


def test_analytics_aggregates_joins_repeats_and_latest_alerts(session_factory):
    with session_factory() as session:
        session.add_all(
            [
                DeviceRow(
                    device_id="RTR-1", name="Router One", device_type="router",
                    ip_address="192.168.1.1", status="offline",
                ),
                DeviceRow(
                    device_id="RTR-2", name="Router Two", device_type="router",
                    ip_address="192.168.1.2", status="online",
                ),
                DeviceRow(
                    device_id="SW-1", name="Switch One", device_type="switch",
                    ip_address="192.168.1.3", status="online",
                ),
            ]
        )
        session.add_all(
            [
                AlertRow(
                    device_id="RTR-1", message="Old router alert",
                    timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc),
                ),
                AlertRow(
                    device_id="RTR-1", message="Latest router alert",
                    timestamp=datetime(2026, 1, 2, tzinfo=timezone.utc),
                ),
                AlertRow(
                    device_id="RTR-2", message="Router two alert",
                    timestamp=datetime(2026, 1, 3, tzinfo=timezone.utc),
                ),
            ]
        )
        session.commit()

        analytics = SQLAlchemyAnalyticsRepository(session).get_device_analytics()

    assert analytics.total_devices == 3
    assert analytics.online_devices == 2
    assert analytics.offline_devices == 1
    assert [row.model_dump() for row in analytics.devices_by_type] == [
        {
            "device_type": "router",
            "total_devices": 2,
            "online_devices": 1,
            "offline_devices": 1,
        },
        {
            "device_type": "switch",
            "total_devices": 1,
            "online_devices": 1,
            "offline_devices": 0,
        },
    ]
    assert analytics.total_alerts == 3
    assert {row.device_id: row.alert_count for row in analytics.alert_counts_by_device} == {
        "RTR-1": 2,
        "RTR-2": 1,
        "SW-1": 0,
    }
    assert [(row.device_id, row.alert_count) for row in analytics.repeated_alert_devices] == [
        ("RTR-1", 2)
    ]
    assert [row.message for row in analytics.latest_alerts] == [
        "Router two alert",
        "Latest router alert",
    ]


def test_analytics_handles_empty_database(session_factory):
    with session_factory() as session:
        analytics = SQLAlchemyAnalyticsRepository(session).get_device_analytics()

    assert analytics.total_devices == 0
    assert analytics.online_devices == 0
    assert analytics.offline_devices == 0
    assert analytics.devices_by_type == []
    assert analytics.total_alerts == 0
    assert analytics.alert_counts_by_device == []
    assert analytics.repeated_alert_devices == []
    assert analytics.latest_alerts == []


def test_demo_alert_seed_is_repeatable_and_cleanup_is_limited(session_factory):
    with session_factory() as session:
        session.add_all(
            [
                DeviceRow(
                    device_id="RTR-1", name="Router One", device_type="router",
                    ip_address="192.168.1.1", status="online",
                ),
                DeviceRow(
                    device_id="SW-1", name="Switch One", device_type="switch",
                    ip_address="192.168.1.2", status="online",
                ),
                DeviceRow(
                    device_id="SRV-1", name="Server One", device_type="server",
                    ip_address="192.168.1.3", status="online",
                ),
                AlertRow(
                    device_id="RTR-1", message="Historical alert",
                    timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc),
                ),
            ]
        )
        session.commit()

        assert seed_demo_alerts(session) == 4
        session.commit()
        assert seed_demo_alerts(session) == 0
        session.commit()
        assert len(session.scalars(select(AlertRow)).all()) == 5

        assert cleanup_demo_alerts(session) == 4
        session.commit()
        remaining = session.scalars(select(AlertRow)).all()
        assert len(remaining) == 1
        assert remaining[0].message == "Historical alert"