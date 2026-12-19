"""Deterministic generator of REALISTIC-LOOKING demo cocoon prices (stdlib only).

The numbers are synthetic - they are NOT official auction results. Every generated row carries
a remark starting with SEED_TAG so it can be recognised and purged.

The generator mimics real market behaviour so Phase 2/3 features can be exercised:
  * no auctions on Sundays; big markets trade almost daily, small ones only a few days a week
    (this creates "blank auction days" for the Tier-3 stale-price fallback)
  * a gently drifting statewide price level plus a small per-market premium/discount
  * two injected price shocks that trip the >25 % anomaly rule (anomaly_flagged = True)
"""
import random
from datetime import date, timedelta
from typing import Any

from app.constants import SEED_TAG
from app.services.price_rules import is_anomalous, validate_rates

BIVOLTINE = "BIVOLTINE_CSR"
CROSS_BREED = "CROSS_BREED"
VARIETIES = (BIVOLTINE, CROSS_BREED)

# Statewide base rate in INR/kg (synthetic).
BASE_RATE = {BIVOLTINE: 610.0, CROSS_BREED: 455.0}
# Cross-breed cocoons arrive in somewhat smaller lots in this demo data.
VOLUME_FACTOR = {BIVOLTINE: 1.0, CROSS_BREED: 0.8}

# market_code -> (volume class, price premium vs statewide average). Synthetic.
MARKET_PROFILES: dict[str, tuple[str, float]] = {
    "TN_DHARMAPURI": ("LARGE", 1.000),
    "TN_HOSUR": ("LARGE", 1.015),
    "TN_SALEM": ("MEDIUM", 0.990),
    "TN_COIMBATORE": ("MEDIUM", 0.990),
    "TN_RASIPURAM": ("MEDIUM", 0.985),
    "TN_GOBICHETTIPALAYAM": ("LARGE", 0.995),
    "TN_UDUMALPET": ("MEDIUM", 1.000),
    "TN_VANIYAMBADI": ("LARGE", 1.010),
    "TN_THENI": ("SMALL", 0.975),
    "TN_TENKASI": ("SMALL", 0.960),
    "TN_PUDUKOTTAI": ("SMALL", 0.965),
    "TN_ERODE": ("MEDIUM", 0.990),
    "TN_KRISHNAGIRI": ("LARGE", 1.005),
    "TN_TIRUPPUR": ("MEDIUM", 0.995),
    "TN_NAMAKKAL": ("MEDIUM", 0.985),
    "TN_VELLORE": ("MEDIUM", 1.000),
    "TN_MADURAI": ("SMALL", 0.970),
    "TN_DINDIGUL": ("SMALL", 0.975),
}

# Chance that a market holds an auction on any given non-Sunday.
AUCTION_PROBABILITY = {"LARGE": 0.97, "MEDIUM": 0.70, "SMALL": 0.45}
# Quantity range (kg of cocoon) transacted on an auction day.
VOLUME_RANGE_KG = {"LARGE": (3000, 9000), "MEDIUM": (1200, 3800), "SMALL": (250, 1300)}

# (market_code, variety) -> (days before the last date, price multiplier). Chosen on busy
# markets so the 7-day rolling mean always has enough history to flag them.
ANOMALY_INJECTIONS: dict[tuple[str, str], tuple[int, float]] = {
    ("TN_HOSUR", BIVOLTINE): (12, 1.34),
    ("TN_DHARMAPURI", CROSS_BREED): (6, 0.68),
}


def _statewide_trend(variety: str, days: int) -> list[float]:
    """Slowly wandering multiplier around 1.0 (bounded so normal days never look anomalous)."""
    rng = random.Random(f"{SEED_TAG}:trend:{variety}")
    level = 1.0
    out: list[float] = []
    for _ in range(days):
        level *= 1 + rng.gauss(0.0, 0.006)
        level += (1.0 - level) * 0.08  # gentle pull back towards 1.0
        level = min(1.06, max(0.94, level))
        out.append(level)
    return out


def build_demo_price_rows(end_date: date, days: int = 30) -> list[dict[str, Any]]:
    """Return plain dicts (one per auction) covering the `days` calendar days ending at end_date."""
    if days < 1:
        raise ValueError("days must be >= 1")
    dates = [end_date - timedelta(days=days - 1 - n) for n in range(days)]
    rows: list[dict[str, Any]] = []

    for variety in VARIETIES:
        trend = _statewide_trend(variety, days)
        for market_code, (volume_class, premium) in MARKET_PROFILES.items():
            rng = random.Random(f"{SEED_TAG}:{market_code}:{variety}")
            inject = ANOMALY_INJECTIONS.get((market_code, variety))
            inject_index = days - 1 - inject[0] if inject and inject[0] < days else None
            history: list[tuple[date, float]] = []  # (date, avg) of non-flagged auctions only

            for index, day in enumerate(dates):
                forced = inject_index is not None and index == inject_index
                holds_auction = day.weekday() != 6 and rng.random() < AUCTION_PROBABILITY[volume_class]
                if not (holds_auction or forced):
                    continue

                avg = BASE_RATE[variety] * trend[index] * premium * (1 + rng.gauss(0.0, 0.012))
                if forced:
                    avg *= inject[1]
                avg = round(avg, 2)
                min_rate = round(avg * rng.uniform(0.80, 0.90), 2)
                max_rate = round(avg * rng.uniform(1.07, 1.18), 2)
                problems = validate_rates(min_rate, avg, max_rate)
                if problems:  # would indicate a bug in the constants above
                    raise ValueError(f"demo data produced invalid rates for {market_code}: {problems}")

                recent = [a for d, a in history if 0 < (day - d).days <= 7]
                flagged = is_anomalous(avg, recent)
                if not flagged:
                    history.append((day, avg))

                low, high = VOLUME_RANGE_KG[volume_class]
                qty = round(rng.uniform(low, high) * VOLUME_FACTOR[variety], 1)
                defective = round(qty * rng.uniform(0.02, 0.09), 1)
                rows.append(
                    {
                        "market_code": market_code,
                        "auction_date": day.isoformat(),
                        "variety": variety,
                        "min_rate_inr": min_rate,
                        "max_rate_inr": max_rate,
                        "avg_rate_inr": avg,
                        "qty_transacted_kg": qty,
                        "defective_qty_kg": defective,
                        "source_tier": "ADMIN_MANUAL",
                        "source_confidence": 0.5,
                        "anomaly_flagged": flagged,
                        "verified": not flagged,
                        "remarks": f"{SEED_TAG}: synthetic demo data, not an official auction result",
                    }
                )
    return rows
