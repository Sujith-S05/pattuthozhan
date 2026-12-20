"""Refresh one Open-Meteo forecast per configured Tamil Nadu taluk cluster.

Run from backend/: python -m jobs.sync_weather
"""
import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from pymongo import UpdateOne

from app.config import get_settings
from app.db import close_db, get_client, init_db
from app.models import WeatherCache
from app.models.weather import HourlyForecast
from app.services.weather_rules import generate_cluster_alerts
from app.utils.time import utcnow

logger = logging.getLogger("pattuthozhan.jobs.weather")
CLUSTER_FILE = Path(__file__).resolve().parents[1] / "app" / "data" / "taluk_clusters.json"
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
HOURLY_FIELDS = (
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation_probability",
    "precipitation",
    "is_day",
)


def load_clusters() -> list[dict]:
    with CLUSTER_FILE.open(encoding="utf-8") as handle:
        return json.load(handle)["clusters"]


async def fetch_cluster(client: httpx.AsyncClient, cluster: dict, ttl_hours: int) -> WeatherCache:
    response = await client.get(
        OPEN_METEO_URL,
        params={
            "latitude": cluster["latitude"],
            "longitude": cluster["longitude"],
            "hourly": ",".join(HOURLY_FIELDS),
            "forecast_hours": 48,
            "timezone": "UTC",
        },
    )
    response.raise_for_status()
    payload = response.json()
    hourly = payload.get("hourly", {})
    times = hourly.get("time", [])
    required = {
        "temperature_2m": "temperature_c",
        "relative_humidity_2m": "relative_humidity_pct",
        "precipitation_probability": "precipitation_probability_pct",
        "precipitation": "precipitation_mm",
        "is_day": "is_day",
    }
    if not times or any(len(hourly.get(source, [])) != len(times) for source in required):
        raise ValueError(f"Open-Meteo returned incomplete hourly data for {cluster['cluster_code']}.")
    forecasts = []
    for index, value in enumerate(times):
        timestamp = datetime.fromisoformat(value).replace(tzinfo=timezone.utc)
        forecasts.append(
            HourlyForecast(
                time=timestamp,
                temperature_c=hourly["temperature_2m"][index],
                relative_humidity_pct=hourly["relative_humidity_2m"][index],
                precipitation_probability_pct=hourly["precipitation_probability"][index],
                precipitation_mm=hourly["precipitation"][index],
                is_day=bool(hourly["is_day"][index]),
            )
        )
    now = utcnow()
    return WeatherCache(
        cluster_code=cluster["cluster_code"],
        latitude=cluster["latitude"],
        longitude=cluster["longitude"],
        timezone="UTC",
        fetched_at=now,
        expires_at=now + timedelta(hours=ttl_hours),
        hourly=forecasts[:48],
    )


async def run() -> dict[str, int]:
    settings = get_settings()
    clusters = load_clusters()
    if len(clusters) != 18:
        raise ValueError(f"Expected 18 weather clusters, found {len(clusters)}.")
    await init_db(settings)
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            caches = await asyncio.gather(
                *(fetch_cluster(client, cluster, settings.weather_cache_ttl_hours) for cluster in clusters)
            )
        collection = get_client().get_default_database(default=settings.mongodb_db_name)["weather_cache"]
        await collection.bulk_write(
            [
                UpdateOne(
                    {"cluster_code": item.cluster_code},
                    {"$set": item.model_dump(exclude={"id", "revision_id"})},
                    upsert=True,
                )
                for item in caches
            ],
            ordered=False,
        )
        alert_count = 0
        for item in caches:
            alert_count += await generate_cluster_alerts(item)
        return {"clusters_synced": len(caches), "alerts_created": alert_count}
    finally:
        await close_db()


def main() -> None:
    logging.basicConfig(level=get_settings().log_level.upper(), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    result = asyncio.run(run())
    print(f"Weather sync complete: {result['clusters_synced']} clusters, {result['alerts_created']} new alerts.")


if __name__ == "__main__":
    main()
