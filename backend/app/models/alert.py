"""`alerts` collection - generated crop alerts, de-duplicated by a compound unique index."""
from typing import Any, Optional

from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel

from app.models.common import AlertSeverity, AlertType, IsoDate, UtcDatetime
from app.utils.time import utcnow


class Alert(Document):
    farmer_id: PydanticObjectId
    batch_id: str
    alert_type: AlertType
    target_date: IsoDate  # the calendar day (IST) the alert is about
    severity: AlertSeverity = AlertSeverity.WARNING
    stage: Optional[str] = None
    title_en: str
    title_ta: str
    message_en: str
    message_ta: str
    data: dict[str, Any] = Field(default_factory=dict)
    is_read: bool = False
    created_at: UtcDatetime = Field(default_factory=utcnow)
    read_at: Optional[UtcDatetime] = None

    class Settings:
        name = "alerts"
        indexes = [
            # Prevents duplicate notifications when the 6-hourly job runs again.
            IndexModel(
                [
                    ("farmer_id", ASCENDING),
                    ("batch_id", ASCENDING),
                    ("alert_type", ASCENDING),
                    ("target_date", ASCENDING),
                ],
                name="uq_farmer_batch_type_date",
                unique=True,
            ),
            IndexModel(
                [("farmer_id", ASCENDING), ("is_read", ASCENDING), ("created_at", DESCENDING)],
                name="ix_farmer_unread",
            ),
        ]
