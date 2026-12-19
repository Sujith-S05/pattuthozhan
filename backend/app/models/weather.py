"""`weather_cache` collection - 48-hour hourly forecast per taluk CLUSTER (never per farmer)."""
from typing import Optional

from beanie import Document
from pydantic import BaseModel, Field
from pymongo import ASCENDING, IndexModel

from app.models.common import UtcDatetime


class HourlyForecast(BaseModel):
    time: UtcDatetime
    temperature_c: Optional[float] = None
    relative_humidity_pct: Optional[float] = Field(default=None, ge=0, le=100)
    precipitation_probability_pct: Optional[float] = Field(default=None, ge=0, le=100)
    precipitation_mm: Optional[float] = Field(default=None, ge=0)
    is_day: Optional[bool] = None


class WeatherCache(Document):
    cluster_code: str = Field(min_length=3, max_length=40)
    latitude: float
    longitude: float
    timezone: str = "Asia/Kolkata"
    source: str = "open-meteo"
    fetched_at: UtcDatetime
    # MongoDB deletes the document automatically once this instant passes (TTL index below),
    # so a failed sync can never leave the alert engine reading very old weather.
    expires_at: UtcDatetime
    hourly: list[HourlyForecast] = Field(default_factory=list, max_length=96)

    class Settings:
        name = "weather_cache"
        indexes = [
            IndexModel([("cluster_code", ASCENDING)], name="uq_cluster_code", unique=True),
            IndexModel([("expires_at", ASCENDING)], name="ttl_expires_at", expireAfterSeconds=0),
        ]
