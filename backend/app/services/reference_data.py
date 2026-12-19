"""Loaders and validators for the JSON reference files in app/data/ (stdlib only)."""
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@lru_cache(maxsize=None)
def _load(filename: str) -> dict[str, Any]:
    # Explicit UTF-8 matters on Windows, where the default encoding would garble Tamil text.
    with (DATA_DIR / filename).open(encoding="utf-8") as handle:
        return json.load(handle)


def load_taluk_clusters() -> list[dict[str, Any]]:
    return _load("taluk_clusters.json")["clusters"]


@lru_cache(maxsize=1)
def cluster_codes() -> frozenset[str]:
    return frozenset(cluster["cluster_code"] for cluster in load_taluk_clusters())


def load_markets() -> list[dict[str, Any]]:
    return _load("cocoon_markets.json")["markets"]


def load_schemes() -> list[dict[str, Any]]:
    return _load("schemes.json")["schemes"]


def load_instar_schedule() -> dict[str, Any]:
    return _load("instar_schedule.json")


# ----------------------------------------------------------------------------- validators
def validate_taluk_clusters() -> int:
    clusters = load_taluk_clusters()
    codes = [c["cluster_code"] for c in clusters]
    if len(codes) != len(set(codes)):
        raise ValueError("taluk_clusters.json contains duplicate cluster_code values")
    for c in clusters:
        for key in ("cluster_code", "name_en", "name_ta", "district", "latitude", "longitude"):
            if c.get(key) in (None, ""):
                raise ValueError(f"cluster {c.get('cluster_code')} is missing '{key}'")
        if not (8.0 <= c["latitude"] <= 14.0 and 76.0 <= c["longitude"] <= 81.0):
            raise ValueError(f"cluster {c['cluster_code']} coordinates are outside Tamil Nadu")
    return len(clusters)


def validate_markets() -> int:
    markets = load_markets()
    codes = [m["market_code"] for m in markets]
    if len(codes) != len(set(codes)):
        raise ValueError("cocoon_markets.json contains duplicate market_code values")
    for m in markets:
        for key in ("market_code", "name_en", "name_ta", "district", "address", "latitude", "longitude"):
            if m.get(key) in (None, ""):
                raise ValueError(f"market {m.get('market_code')} is missing '{key}'")
        if not (8.0 <= m["latitude"] <= 14.0 and 76.0 <= m["longitude"] <= 81.0):
            raise ValueError(f"market {m['market_code']} coordinates are outside Tamil Nadu")
    return len(markets)


def validate_instar_schedule(schedule: dict[str, Any] | None = None) -> int:
    """Check the 28-day schedule is complete and internally consistent. Returns the day count."""
    schedule = schedule or load_instar_schedule()
    total = int(schedule["_meta"]["total_days"])
    stages = schedule["stages"]

    expected_start = 1
    for stage in stages:
        if stage["start_day"] != expected_start or stage["end_day"] < stage["start_day"]:
            raise ValueError(f"stage {stage['code']} does not continue the previous stage")
        expected_start = stage["end_day"] + 1
    if expected_start - 1 != total:
        raise ValueError(f"stages cover {expected_start - 1} days but total_days is {total}")

    days = schedule["days"]
    if [d["day"] for d in days] != list(range(1, total + 1)):
        raise ValueError("days must be numbered 1..total_days with no gaps")

    for entry in days:
        stage = next((s for s in stages if s["start_day"] <= entry["day"] <= s["end_day"]), None)
        if stage is None or entry["stage"] != stage["code"]:
            raise ValueError(f"day {entry['day']} has the wrong stage code")
        if not entry["tasks"]:
            raise ValueError(f"day {entry['day']} has no tasks")
        for task in entry["tasks"]:
            if not (task.get("type") and task.get("en") and task.get("ta")):
                raise ValueError(f"day {entry['day']} has a task missing type/en/ta")
        if entry["leaf_kg_per_100_dfl"] < 0:
            raise ValueError(f"day {entry['day']} has negative leaf weight")
    return len(days)
