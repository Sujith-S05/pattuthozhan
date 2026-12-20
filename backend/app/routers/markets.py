"""Market net-profit comparison and village transport-share listings."""
from datetime import date

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status
import httpx
from pydantic import BaseModel, Field

from app.models import AccountRole, AuthSession, CocoonMarket, CocoonMarketPrice, Farmer, TransportShare
from app.models.common import IsoDate, SilkwormVariety, TransportStatus, VehicleType
from app.services.market_routing import distances_to_markets, round_trip_cost
from app.services.price_pipeline import rolling_average
from app.security import require_roles
from app.utils.time import today_ist, utcnow

router = APIRouter(tags=["Markets and transport shares"])


@router.get("/api/markets")
async def list_markets() -> dict:
    markets = await CocoonMarket.find({"is_active": True}).sort("name_en").to_list()
    return {
        "count": len(markets),
        "markets": [market.model_dump(mode="json", exclude={"id", "revision_id"}) for market in markets],
    }


class TransportShareCreate(BaseModel):
    host_farmer_id: PydanticObjectId
    destination_market_code: str = Field(pattern=r"^TN_[A-Z_]+$")
    harvest_date: IsoDate
    departure_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    vehicle_type: VehicleType
    host_load_kg: float = Field(default=0, ge=0)
    capacity_kg: float = Field(gt=0)
    total_trip_cost_inr: float = Field(ge=0)
    max_participants: int = Field(default=4, ge=2, le=12)
    notes: str | None = Field(default=None, max_length=300)


class TransportJoin(BaseModel):
    farmer_id: PydanticObjectId
    load_kg: float = Field(gt=0)


def _transport_share_out(share: TransportShare, include_contacts: bool = True) -> dict:
    payload = share.model_dump(mode="json", exclude={"id", "revision_id"})
    payload["id"] = str(share.id)
    if not include_contacts:
        payload.pop("host_phone", None)
        for participant in payload.get("participants", []):
            participant.pop("phone", None)
    return payload


async def _price_snapshot(market_code: str, variety: SilkwormVariety) -> tuple[CocoonMarketPrice | None, float | None]:
    prices = await CocoonMarketPrice.find(
        {"market_code": market_code, "variety": variety.value, "anomaly_flagged": False}
    ).sort("-auction_date").limit(30).to_list()
    return (prices[0], rolling_average(prices)) if prices else (None, None)


@router.get("/api/markets/net-profit")
async def net_profit(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    variety: SilkwormVariety = Query(...),
    weight_kg: float = Query(..., gt=0, le=100_000),
    rate_per_km: float = Query(18, ge=0, le=10_000),
    harvest_date: IsoDate = Query(default_factory=lambda: today_ist().isoformat()),
) -> dict:
    markets = await CocoonMarket.find({"is_active": True}).to_list()
    try:
        distances = await distances_to_markets(lat, lon, markets)
    except (ValueError, httpx.HTTPError) as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"Could not calculate market routes: {exc}") from exc

    listings = await TransportShare.find(
        {
            "harvest_date": harvest_date,
            "status": TransportStatus.OPEN.value,
            "destination_market_code": {"$in": [market.market_code for market in markets]},
        }
    ).to_list()
    by_market: dict[str, list[dict]] = {}
    for share in listings:
        by_market.setdefault(share.destination_market_code, []).append(_transport_share_out(share, include_contacts=False))

    comparisons: list[dict] = []
    for market in markets:
        route = distances.get(market.market_code)
        if route is None:
            continue
        price, seven_day_avg = await _price_snapshot(market.market_code, variety)
        if price is None:
            continue
        age = max(0, (today_ist() - date.fromisoformat(price.auction_date)).days)
        gross = price.avg_rate_inr * weight_kg
        fee = gross * 0.01
        travel_cost = round_trip_cost(route.distance_km, rate_per_km)
        net = round(gross - fee - travel_cost, 2)
        comparisons.append(
            {
                "market_code": market.market_code,
                "name_en": market.name_en,
                "name_ta": market.name_ta,
                "distance_km_one_way": route.distance_km,
                "round_trip_km": round(route.distance_km * 2, 2),
                "duration_mins_one_way": route.duration_mins,
                "distance_source": route.source,
                "price": {
                    "auction_date": price.auction_date,
                    "avg_rate_inr": price.avg_rate_inr,
                    "source_tier": price.source_tier.value,
                    "verified": price.verified,
                    "is_stale": age > 0,
                    "days_old": age,
                    "seven_day_avg": seven_day_avg,
                },
                "gross_inr": round(gross, 2),
                "market_fee_inr": round(fee, 2),
                "transport_cost_inr": travel_cost,
                "net_profit_inr": net,
                "shared_transport_listings": by_market.get(market.market_code, []),
            }
        )
    if not comparisons:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No valid market prices are available for this variety.")

    nearest = min(comparisons, key=lambda row: row["distance_km_one_way"])
    best = max(row["net_profit_inr"] for row in comparisons)
    for row in comparisons:
        row["net_profit_delta_vs_nearest_inr"] = round(
            row["net_profit_inr"] - nearest["net_profit_inr"], 2
        )
    comparisons.sort(key=lambda row: row["net_profit_inr"], reverse=True)
    return {
        "variety": variety.value,
        "weight_kg": weight_kg,
        "rate_per_km": rate_per_km,
        "market_fee_pct": 1,
        "harvest_date": harvest_date,
        "nearest_market_code": nearest["market_code"],
        "best_net_profit_inr": round(best, 2),
        "markets": comparisons,
    }


@router.get("/api/transport-shares")
async def list_transport_shares(
    destination_market_code: str | None = Query(default=None, pattern=r"^TN_[A-Z_]+$"),
    harvest_date: IsoDate | None = None,
    taluk_cluster: str | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    _: AuthSession = Depends(require_roles(AccountRole.FARMER, AccountRole.ADMIN)),
) -> dict:
    query: dict = {"status": TransportStatus.OPEN.value, "harvest_date": {"$gte": today_ist().isoformat()}}
    if destination_market_code:
        query["destination_market_code"] = destination_market_code
    if harvest_date:
        query["harvest_date"] = harvest_date
    if taluk_cluster:
        query["taluk_cluster"] = taluk_cluster.strip().upper()
    shares = await TransportShare.find(query).sort("harvest_date", "departure_time").limit(limit).to_list()
    return {"count": len(shares), "listings": [_transport_share_out(item) for item in shares]}


@router.post("/api/transport-shares", status_code=status.HTTP_201_CREATED)
async def create_transport_share(
    payload: TransportShareCreate,
    session: AuthSession = Depends(require_roles(AccountRole.FARMER, AccountRole.ADMIN)),
) -> dict:
    if session.role == AccountRole.FARMER and str(session.profile_id) != str(payload.host_farmer_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only publish transport for your own passbook.")
    farmer = await Farmer.get(payload.host_farmer_id)
    if farmer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Host farmer not found.")
    if not await CocoonMarket.find_one({"market_code": payload.destination_market_code, "is_active": True}):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Destination market not found.")
    if payload.harvest_date < today_ist().isoformat():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Harvest date cannot be in the past.")
    if payload.host_load_kg > payload.capacity_kg:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Host load cannot exceed vehicle capacity.")
    share = TransportShare(
        host_farmer_id=farmer.id,
        host_name=farmer.name,
        host_phone=farmer.phone,
        origin_village=farmer.village,
        taluk_cluster=farmer.taluk_cluster,
        **payload.model_dump(exclude={"host_farmer_id"}),
    )
    await share.insert()
    return _transport_share_out(share)


@router.post("/api/transport-shares/{share_id}/join")
async def join_transport_share(
    share_id: PydanticObjectId,
    payload: TransportJoin,
    session: AuthSession = Depends(require_roles(AccountRole.FARMER, AccountRole.ADMIN)),
) -> dict:
    if session.role == AccountRole.FARMER and str(session.profile_id) != str(payload.farmer_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only join transport using your own passbook.")
    share = await TransportShare.get(share_id)
    if share is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transport listing not found.")
    if share.status != TransportStatus.OPEN:
        raise HTTPException(status.HTTP_409_CONFLICT, "This transport listing is no longer open.")
    farmer = await Farmer.get(payload.farmer_id)
    if farmer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Farmer not found.")
    if farmer.id == share.host_farmer_id or any(p.farmer_id == farmer.id for p in share.participants):
        raise HTTPException(status.HTTP_409_CONFLICT, "Farmer has already joined this transport listing.")
    if len(share.participants) + 1 >= share.max_participants:
        raise HTTPException(status.HTTP_409_CONFLICT, "Transport listing has reached its participant limit.")
    occupied = share.host_load_kg + sum(p.load_kg for p in share.participants)
    if occupied + payload.load_kg > share.capacity_kg:
        raise HTTPException(status.HTTP_409_CONFLICT, "Requested load exceeds the remaining vehicle capacity.")
    from app.models.transport import TransportParticipant

    share.participants.append(
        TransportParticipant(farmer_id=farmer.id, name=farmer.name, phone=farmer.phone, load_kg=payload.load_kg)
    )
    if len(share.participants) + 1 >= share.max_participants or occupied + payload.load_kg >= share.capacity_kg:
        share.status = TransportStatus.FULL
    share.updated_at = utcnow()
    await share.save()
    return _transport_share_out(share)
