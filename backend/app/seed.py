"""Seed MongoDB with reference data and 30 days of demo cocoon prices.

Run from the backend/ folder:

    python -m app.seed                       # markets + schemes + 30 days of prices
    python -m app.seed --days 45             # a longer price history
    python -m app.seed --reset-prices        # delete previously seeded prices, then re-create them
    python -m app.seed --skip-prices         # markets and schemes only

Safe to run repeatedly: markets and schemes are upserted by code, and price rows that already
exist for (market, date, variety) are skipped. Only rows tagged SEED_DEMO_V1 are ever deleted.
The demo prices are synthetic; real prices arrive through the Phase 2 ingestion pipeline.
"""
import argparse
import asyncio
import logging
from datetime import date, timedelta

from app.constants import SEED_TAG
from app.db import close_db, init_db
from app.models import CocoonMarket, CocoonMarketPrice, GeoPoint, Scheme
from app.services.demo_prices import MARKET_PROFILES, build_demo_price_rows
from app.services.reference_data import (
    load_markets,
    load_schemes,
    validate_instar_schedule,
    validate_markets,
    validate_taluk_clusters,
)
from app.utils.time import today_ist

logger = logging.getLogger("pattuthozhan.seed")


async def _upsert(new_doc, key_field: str) -> str:
    """Insert, or replace the existing document that has the same business key."""
    existing = await type(new_doc).find_one({key_field: getattr(new_doc, key_field)})
    if existing is None:
        await new_doc.insert()
        return "inserted"
    new_doc.id = existing.id
    new_doc.created_at = existing.created_at
    await new_doc.save()
    return "updated"


async def seed_markets() -> dict[str, int]:
    counts = {"inserted": 0, "updated": 0}
    for raw in load_markets():
        market = CocoonMarket(
            market_code=raw["market_code"],
            name_en=raw["name_en"],
            name_ta=raw["name_ta"],
            district=raw["district"],
            address=raw["address"],
            location=GeoPoint.from_lat_lon(raw["latitude"], raw["longitude"]),
            aliases=raw.get("aliases", []),
        )
        counts[await _upsert(market, "market_code")] += 1
    return counts


async def seed_schemes() -> dict[str, int]:
    counts = {"inserted": 0, "updated": 0}
    for raw in load_schemes():
        counts[await _upsert(Scheme(**raw), "scheme_code")] += 1
    return counts


async def seed_prices(days: int, end_date: date, reset: bool) -> dict[str, int]:
    start_date = end_date - timedelta(days=days - 1)
    deleted = 0
    if reset:
        result = await CocoonMarketPrice.find({"remarks": {"$regex": f"^{SEED_TAG}"}}).delete()
        deleted = getattr(result, "deleted_count", 0) or 0

    rows = build_demo_price_rows(end_date, days)
    docs = [CocoonMarketPrice(**row) for row in rows]  # runs every validation rule

    existing = await CocoonMarketPrice.find(
        {"auction_date": {"$gte": start_date.isoformat(), "$lte": end_date.isoformat()}}
    ).to_list()
    taken = {(p.market_code, p.auction_date, p.variety.value) for p in existing}
    fresh = [d for d in docs if (d.market_code, d.auction_date, d.variety.value) not in taken]
    if fresh:
        await CocoonMarketPrice.insert_many(fresh)
    return {
        "generated": len(docs),
        "inserted": len(fresh),
        "skipped_existing": len(docs) - len(fresh),
        "deleted_before": deleted,
        "anomaly_flagged": sum(1 for d in fresh if d.anomaly_flagged),
    }


async def run(args: argparse.Namespace) -> None:
    # Fail fast on broken reference files before touching the database.
    cluster_count = validate_taluk_clusters()
    market_count = validate_markets()
    day_count = validate_instar_schedule()
    missing = {m["market_code"] for m in load_markets()} ^ set(MARKET_PROFILES)
    if missing:
        raise SystemExit(f"cocoon_markets.json and demo_prices.MARKET_PROFILES disagree on: {sorted(missing)}")
    print(f"Reference files OK: {cluster_count} taluk clusters, {market_count} markets, {day_count}-day instar schedule")

    await init_db()
    try:
        print("Markets :", await seed_markets())
        print("Schemes :", await seed_schemes())
        if args.skip_prices:
            print("Prices  : skipped")
        else:
            end_date = date.fromisoformat(args.end_date) if args.end_date else today_ist() - timedelta(days=1)
            print(f"Prices  : {args.days} days ending {end_date.isoformat()} ->",
                  await seed_prices(args.days, end_date, args.reset_prices))
        print("Done. Start the API with:  uvicorn app.main:app --reload --port 8000")
    finally:
        await close_db()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed PattuThozhan reference data and demo prices.")
    parser.add_argument("--days", type=int, default=30, help="days of demo price history (default 30)")
    parser.add_argument("--end-date", help="last price date, YYYY-MM-DD (default: yesterday, IST)")
    parser.add_argument("--reset-prices", action="store_true", help="delete previously seeded prices first")
    parser.add_argument("--skip-prices", action="store_true", help="seed markets and schemes only")
    args = parser.parse_args()
    if args.days < 1 or args.days > 365:
        parser.error("--days must be between 1 and 365")
    logging.basicConfig(level=logging.WARNING)
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
