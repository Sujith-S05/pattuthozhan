"""`transport_shares` collection - village mini-truck / carpool listings to split fuel cost."""
from typing import Optional

from beanie import Document, PydanticObjectId
from pydantic import BaseModel, Field
from pymongo import ASCENDING, IndexModel

from app.models.common import IsoDate, PhoneStr, TransportStatus, UtcDatetime, VehicleType
from app.utils.time import utcnow


class TransportParticipant(BaseModel):
    farmer_id: PydanticObjectId
    name: str = Field(min_length=2, max_length=120)
    phone: PhoneStr
    load_kg: float = Field(gt=0)
    joined_at: UtcDatetime = Field(default_factory=utcnow)


class TransportShare(Document):
    host_farmer_id: PydanticObjectId
    host_name: str = Field(min_length=2, max_length=120)
    host_phone: PhoneStr
    origin_village: str = Field(min_length=2, max_length=120)
    taluk_cluster: str
    destination_market_code: str = Field(pattern=r"^TN_[A-Z_]+$")
    harvest_date: IsoDate
    departure_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$", description="24h HH:MM, IST")
    vehicle_type: VehicleType
    host_load_kg: float = Field(default=0, ge=0)
    capacity_kg: float = Field(gt=0)
    total_trip_cost_inr: float = Field(ge=0, description="Fuel/hire cost to be split")
    max_participants: int = Field(ge=2, le=12)
    participants: list[TransportParticipant] = Field(default_factory=list)
    status: TransportStatus = TransportStatus.OPEN
    notes: Optional[str] = Field(default=None, max_length=300)
    created_at: UtcDatetime = Field(default_factory=utcnow)
    updated_at: UtcDatetime = Field(default_factory=utcnow)

    class Settings:
        name = "transport_shares"
        indexes = [
            IndexModel(
                [
                    ("destination_market_code", ASCENDING),
                    ("harvest_date", ASCENDING),
                    ("status", ASCENDING),
                ],
                name="ix_market_date_status",
            ),
            IndexModel([("taluk_cluster", ASCENDING), ("harvest_date", ASCENDING)], name="ix_cluster_date"),
            IndexModel([("host_farmer_id", ASCENDING)], name="ix_host_farmer"),
        ]
