"""`cocoon_markets` collection - the 18 Tamil Nadu Government Cocoon Markets."""
from typing import Literal

from beanie import Document
from pydantic import BaseModel, Field, field_validator
from pymongo import ASCENDING, GEOSPHERE, IndexModel

from app.utils.time import utcnow
from app.models.common import UtcDatetime


class GeoPoint(BaseModel):
    """GeoJSON Point. NOTE: coordinates are [longitude, latitude]."""

    type: Literal["Point"] = "Point"
    coordinates: list[float] = Field(min_length=2, max_length=2)

    @field_validator("coordinates")
    @classmethod
    def _check_range(cls, value: list[float]) -> list[float]:
        lon, lat = value
        if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
            raise ValueError("coordinates must be [longitude, latitude] within valid ranges")
        return value

    @classmethod
    def from_lat_lon(cls, lat: float, lon: float) -> "GeoPoint":
        return cls(coordinates=[lon, lat])

    @property
    def latitude(self) -> float:
        return self.coordinates[1]

    @property
    def longitude(self) -> float:
        return self.coordinates[0]


class CocoonMarket(Document):
    market_code: str = Field(pattern=r"^TN_[A-Z_]+$", description="e.g. TN_VANIYAMBADI")
    name_en: str
    name_ta: str
    district: str
    address: str
    location: GeoPoint
    # Spelling variants seen in the official PDFs/HTML (used by the Phase 2 name normaliser).
    aliases: list[str] = Field(default_factory=list)
    is_active: bool = True
    created_at: UtcDatetime = Field(default_factory=utcnow)
    updated_at: UtcDatetime = Field(default_factory=utcnow)

    class Settings:
        name = "cocoon_markets"
        indexes = [
            IndexModel([("market_code", ASCENDING)], name="uq_market_code", unique=True),
            IndexModel([("location", GEOSPHERE)], name="location_2dsphere"),
            IndexModel([("district", ASCENDING)], name="ix_district"),
        ]
