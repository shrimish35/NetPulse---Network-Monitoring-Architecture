from datetime import timezone

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.models import (
    DeviceAlertAnalytics,
    DeviceAnalytics,
    DeviceTypeAnalytics,
    LatestAlertAnalytics,
)


class SQLAlchemyAnalyticsRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_device_analytics(self) -> DeviceAnalytics:
        total, online, offline = self.session.execute(
            select(
                func.count(DeviceRow.device_id),
                func.coalesce(
                    func.sum(case((DeviceRow.status == "online", 1), else_=0)), 0
                ),
                func.coalesce(
                    func.sum(case((DeviceRow.status == "offline", 1), else_=0)), 0
                ),
            )
        ).one()

        type_rows = self.session.execute(
            select(
                DeviceRow.device_type,
                func.count(DeviceRow.device_id).label("total_devices"),
                func.sum(case((DeviceRow.status == "online", 1), else_=0)).label(
                    "online_devices"
                ),
                func.sum(case((DeviceRow.status == "offline", 1), else_=0)).label(
                    "offline_devices"
                ),
            )
            .where(
                and_(
                    DeviceRow.device_type.is_not(None),
                    or_(DeviceRow.status == "online", DeviceRow.status == "offline"),
                )
            )
            .group_by(DeviceRow.device_type)
            .order_by(DeviceRow.device_type)
        ).all()
        devices_by_type = [
            DeviceTypeAnalytics(
                device_type=row.device_type,
                total_devices=row.total_devices,
                online_devices=row.online_devices,
                offline_devices=row.offline_devices,
            )
            for row in type_rows
        ]

        alert_counts_by_device = self.session.execute(
            select(
                DeviceRow.device_id,
                DeviceRow.name,
                func.count(AlertRow.id).label("alert_count"),
            )
            .select_from(DeviceRow)
            .outerjoin(AlertRow, AlertRow.device_id == DeviceRow.device_id)
            .group_by(DeviceRow.device_id, DeviceRow.name)
            .order_by(func.count(AlertRow.id).desc(), DeviceRow.device_id)
        ).all()
        alert_counts = [
            DeviceAlertAnalytics(
                device_id=row.device_id,
                device_name=row.name,
                alert_count=row.alert_count,
            )
            for row in alert_counts_by_device
        ]

        repeated_rows = self.session.execute(
            select(
                DeviceRow.device_id,
                DeviceRow.name,
                func.count(AlertRow.id).label("alert_count"),
            )
            .join(AlertRow, AlertRow.device_id == DeviceRow.device_id)
            .group_by(DeviceRow.device_id, DeviceRow.name)
            .having(func.count(AlertRow.id) > 1)
            .order_by(func.count(AlertRow.id).desc(), DeviceRow.device_id)
        ).all()
        repeated_alert_devices = [
            DeviceAlertAnalytics(
                device_id=row.device_id,
                device_name=row.name,
                alert_count=row.alert_count,
            )
            for row in repeated_rows
        ]

        ranked_alerts = (
            select(
                AlertRow.id.label("alert_id"),
                func.row_number()
                .over(
                    partition_by=AlertRow.device_id,
                    order_by=(AlertRow.timestamp.desc(), AlertRow.id.desc()),
                )
                .label("alert_rank"),
            )
            .subquery()
        )
        latest_rows = self.session.execute(
            select(
                AlertRow.id,
                AlertRow.device_id,
                DeviceRow.name,
                AlertRow.message,
                AlertRow.timestamp,
            )
            .join(ranked_alerts, ranked_alerts.c.alert_id == AlertRow.id)
            .join(DeviceRow, DeviceRow.device_id == AlertRow.device_id)
            .where(ranked_alerts.c.alert_rank == 1)
            .order_by(AlertRow.timestamp.desc(), AlertRow.id.desc())
            .limit(10)
        ).all()
        latest_alerts = [
            LatestAlertAnalytics(
                alert_id=row.id,
                device_id=row.device_id,
                device_name=row.name,
                message=row.message,
                timestamp=(
                    row.timestamp.replace(tzinfo=timezone.utc)
                    if row.timestamp.tzinfo is None
                    else row.timestamp
                ),
            )
            for row in latest_rows
        ]

        total_alerts = self.session.scalar(select(func.count(AlertRow.id))) or 0
        return DeviceAnalytics(
            total_devices=total,
            online_devices=online,
            offline_devices=offline,
            devices_by_type=devices_by_type,
            total_alerts=total_alerts or 0,
            alert_counts_by_device=alert_counts,
            repeated_alert_devices=repeated_alert_devices,
            latest_alerts=latest_alerts,
        )