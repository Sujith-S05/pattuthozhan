"""Distance lookup with MongoDB cache and a labelled no-key estimate."""
import math
from math import isfinite

import httpx
from pymongo import UpdateOne

from app.config import get_settings
from app.db import get_client
from app.models import CocoonMarket, DistanceCache


def origin_grid(latitude: float, longitude: float) -> tuple[str, float, float]:
    lat_cell = math.floor(latitude * 20) / 20
    lon_cell = math.floor(longitude * 20) / 20
    return f"{lat_cell:.3f}:{lon_cell:.3f}", lat_cell + 0.025, lon_cell + 0.025


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0088
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    value = math.sin(delta_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    return 2 * radius * math.asin(min(1.0, math.sqrt(value)))


async def distances_to_markets(latitude: float, longitude: float, markets: list[CocoonMarket]) -> dict[str, DistanceCache]:
    grid_key, origin_lat, origin_lon = origin_grid(latitude, longitude)
    settings = get_settings()
    cached = await DistanceCache.find({"origin_grid_key": grid_key}).to_list()
    if settings.ors_api_key:
        cached = [item for item in cached if item.source == "openrouteservice"]
    result = {item.market_code: item for item in cached}
    missing = [market for market in markets if market.market_code not in result]
    if not missing:
        return result

    if settings.ors_api_key:
        locations = [[origin_lon, origin_lat]] + [
            [market.location.longitude, market.location.latitude] for market in missing
        ]
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(
                "https://api.openrouteservice.org/v2/matrix/driving-car",
                headers={"Authorization": settings.ors_api_key, "Content-Type": "application/json"},
                json={
                    "locations": locations,
                    "sources": [0],
                    "destinations": list(range(1, len(locations))),
                    "metrics": ["distance", "duration"],
                },
            )
            response.raise_for_status()
            payload = response.json()
        distance_matrix = payload.get("distances")
        duration_matrix = payload.get("durations")
        if (
            not isinstance(distance_matrix, list)
            or not distance_matrix
            or not isinstance(duration_matrix, list)
            or not duration_matrix
        ):
            raise ValueError("OpenRouteService returned no route matrix.")
        distances = distance_matrix[0]
        durations = duration_matrix[0]
        if not isinstance(distances, list) or not isinstance(durations, list) or len(distances) != len(missing) or len(durations) != len(missing):
            raise ValueError("OpenRouteService returned an incomplete matrix.")
        values = []
        for market, distance, duration in zip(missing, distances, durations):
            if (
                not isinstance(distance, (int, float))
                or not isinstance(duration, (int, float))
                or not isfinite(distance)
                or not isfinite(duration)
                or distance < 0
                or duration < 0
            ):
                raise ValueError(f"OpenRouteService returned an invalid route for {market.market_code}.")
            values.append(
                (market, round(distance / 1000, 2), round(duration / 60, 1), "openrouteservice")
            )
    else:
        values = []
        for market in missing:
            distance = round(
                haversine_km(latitude, longitude, market.location.latitude, market.location.longitude) * 1.25,
                2,
            )
            values.append((market, distance, round(distance / 40 * 60, 1), "haversine_estimate"))

    collection = get_client().get_default_database(default=settings.mongodb_db_name)["distance_cache"]
    operations = []
    for market, distance, duration, source in values:
        item = DistanceCache(
            origin_grid_key=grid_key,
            market_code=market.market_code,
            distance_km=distance,
            duration_mins=duration,
            source=source,
        )
        result[market.market_code] = item
        operations.append(
            UpdateOne(
                {"origin_grid_key": grid_key, "market_code": market.market_code},
                {"$set": item.model_dump(exclude={"id", "revision_id"})},
                upsert=True,
            )
        )
    await collection.bulk_write(operations, ordered=False)
    return result


def round_trip_cost(distance_km: float, rate_per_km: float) -> float:
    return round(distance_km * 2 * rate_per_km, 2)
