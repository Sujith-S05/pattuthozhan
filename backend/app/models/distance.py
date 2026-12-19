"""`distance_cache` collection - OpenRouteService results, cached to preserve the free quota."""
from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, IndexModel

from app.models.common import UtcDatetime
from app.utils.time import utcnow


class DistanceCache(Document):
    # Centre of a coarse lat/lon grid cell (~0.05 degrees), e.g. "12.725:77.825".
    # Farmers in the same cell share one routing result. Built by the Phase 2 router.
    origin_grid_key: str = Field(min_length=3, max_length=40)
    market_code: str = Field(pattern=r"^TN_[A-Z_]+$")
    distance_km: float = Field(ge=0)
    duration_mins: float = Field(ge=0)
    source: str = "openrouteservice"
    computed_at: UtcDatetime = Field(default_factory=utcnow)

    class Settings:
        name = "distance_cache"
        indexes = [
            IndexModel(
                [("origin_grid_key", ASCENDING), ("market_code", ASCENDING)],
                name="uq_grid_market",
                unique=True,
            ),
        ]
