import argparse
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

PROJECT_ROOT = str(Path(__file__).resolve().parents[1])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.database import SessionLocal, engine
from app.db.models import AlertRow, DeviceRow


DEMO_PREFIX = "DEMO-H7:"


def backup_database() -> Path:
    database_path = Path(engine.url.database).resolve()
    if not database_path.exists():
        raise FileNotFoundError(f"SQLite database not found: {database_path}")
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup_path = database_path.with_name(f"{database_path.name}-h7-{timestamp}.bak")
    source = sqlite3.connect(database_path)
    backup = sqlite3.connect(backup_path)
    try:
        source.backup(backup)
    finally:
        backup.close()
        source.close()
    return backup_path


def build_demo_alerts(session: Session) -> tuple[tuple[str, str], ...]:
    devices = session.scalars(select(DeviceRow).order_by(DeviceRow.device_id)).all()
    by_type: dict[str, str] = {}
    for device in devices:
        by_type.setdefault(device.device_type, device.device_id)
    missing_types = {"router", "switch", "server"} - by_type.keys()
    if missing_types:
        raise ValueError(f"Cannot seed demo alerts; missing device types: {sorted(missing_types)}")

    router_id = by_type["router"]
    return (
        (router_id, f"{DEMO_PREFIX} Router analytics sample 1"),
        (router_id, f"{DEMO_PREFIX} Router analytics sample 2"),
        (by_type["switch"], f"{DEMO_PREFIX} Switch analytics sample"),
        (by_type["server"], f"{DEMO_PREFIX} Server analytics sample"),
    )


def seed_demo_alerts(session: Session) -> int:
    demo_alerts = build_demo_alerts(session)
    existing = set(
        session.execute(
            select(AlertRow.device_id, AlertRow.message).where(
                AlertRow.message.like(f"{DEMO_PREFIX}%")
            )
        ).all()
    )
    now = datetime.now(timezone.utc)
    inserted = 0
    for index, (device_id, message) in enumerate(demo_alerts):
        if (device_id, message) in existing:
            continue
        session.add(
            AlertRow(
                device_id=device_id,
                message=message,
                timestamp=now + timedelta(seconds=index),
            )
        )
        inserted += 1
    return inserted


def cleanup_demo_alerts(session: Session) -> int:
    result = session.execute(
        delete(AlertRow).where(AlertRow.message.like(f"{DEMO_PREFIX}%"))
    )
    return result.rowcount or 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed or remove Hands-on 7 demo alerts.")
    parser.add_argument(
        "--cleanup",
        action="store_true",
        help="Remove only alerts whose message starts with DEMO-H7:.",
    )
    args = parser.parse_args()
    backup_path = backup_database()
    with SessionLocal() as session:
        try:
            if args.cleanup:
                count = cleanup_demo_alerts(session)
                session.commit()
                print(f"Backup: {backup_path}\nRemoved {count} Hands-on 7 demo alerts.")
            else:
                count = seed_demo_alerts(session)
                session.commit()
                print(f"Backup: {backup_path}\nInserted {count} Hands-on 7 demo alerts.")
        except BaseException:
            session.rollback()
            raise


if __name__ == "__main__":
    main()