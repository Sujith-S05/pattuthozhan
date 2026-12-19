"""End-to-end check for Phase 1: seeded data, indexes and the Farmer/Passbook API.

Prerequisites: MongoDB running, `python -m app.seed` done, and the API running
(`uvicorn app.main:app --port 8000`). Then, from the backend/ folder:

    python -m scripts.verify_phase1
    python -m scripts.verify_phase1 --api http://127.0.0.1:8000

Exit code 0 = everything passed. The script cleans up the test farmer it creates.
"""
import argparse
import random
import sys
from datetime import timedelta

import httpx
from pymongo import MongoClient

from app.config import get_settings
from app.utils.time import today_ist, utcnow

PASSED: list[str] = []
FAILED: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    (PASSED if ok else FAILED).append(name)
    suffix = f"  -> {detail}" if (detail and not ok) else ""
    print(f"[{'PASS' if ok else 'FAIL'}] {name}{suffix}")
    return ok


# --------------------------------------------------------------------------- database
def check_database() -> None:
    settings = get_settings()
    client = MongoClient(settings.mongodb_uri, tz_aware=True, serverSelectionTimeoutMS=5000)
    try:
        client.admin.command("ping")
    except Exception as exc:  # noqa: BLE001
        check("MongoDB reachable", False, str(exc))
        return
    db = client.get_default_database(default=settings.mongodb_db_name)
    check("MongoDB reachable", True)

    check("18 cocoon markets seeded", db.cocoon_markets.count_documents({}) == 18)
    check("every market has a GeoJSON Point", db.cocoon_markets.count_documents({"location.type": "Point"}) == 18)

    price_dates = db.cocoon_market_prices.distinct("auction_date")
    check("price history spans >= 25 distinct dates", len(price_dates) >= 25, f"found {len(price_dates)}")
    check("prices exist for all 18 markets", len(db.cocoon_market_prices.distinct("market_code")) == 18)
    check("no price row has a rate of 0 or out of range",
          db.cocoon_market_prices.count_documents(
              {"$or": [{"avg_rate_inr": {"$lt": 100}}, {"avg_rate_inr": {"$gt": 1500}}]}) == 0)
    check("at least one anomaly_flagged demo row", db.cocoon_market_prices.count_documents({"anomaly_flagged": True}) >= 1)

    ss2 = db.schemes.find_one({"scheme_code": "SS2_MULBERRY_PLANTATION"}) or {}
    splits = {(p["central_pct"], p["state_pct"], p["beneficiary_pct"]) for p in ss2.get("funding_patterns", [])}
    check("Silk Samagra-2 patterns 50:25:25 and 65:25:10", {(50, 25, 25), (65, 25, 10)} <= splits)
    check("5 sample schemes seeded", db.schemes.count_documents({}) == 5)

    def has_index(collection: str, name: str, **expect) -> bool:
        info = db[collection].index_information().get(name)
        return bool(info) and all(info.get(k) == v for k, v in expect.items())

    check("index cocoon_markets.uq_market_code (unique)", has_index("cocoon_markets", "uq_market_code", unique=True))
    check("index cocoon_markets.location_2dsphere", has_index("cocoon_markets", "location_2dsphere"))
    check("index cocoon_market_prices.uq_market_date_variety (unique)",
          has_index("cocoon_market_prices", "uq_market_date_variety", unique=True))
    check("TTL index weather_cache.ttl_expires_at", has_index("weather_cache", "ttl_expires_at", expireAfterSeconds=0))
    check("index alerts.uq_farmer_batch_type_date (unique)", has_index("alerts", "uq_farmer_batch_type_date", unique=True))
    check("index distance_cache.uq_grid_market (unique)", has_index("distance_cache", "uq_grid_market", unique=True))
    check("index transport_shares.ix_market_date_status", has_index("transport_shares", "ix_market_date_status"))
    check("index farmers.uq_phone (unique)", has_index("farmers", "uq_phone", unique=True))
    client.close()


# ------------------------------------------------------------------------------- API
def check_api(base_url: str) -> None:
    rand = random.Random()
    phone = "9" + "".join(rand.choice("0123456789") for _ in range(9))
    reg_no = f"TN/01/RSP/{rand.randint(10000, 99999)}/{rand.randint(0, 99999):05d}"
    farmer_id = None

    with httpx.Client(base_url=base_url, timeout=20) as api:
        try:
            health = api.get("/api/health")
        except httpx.HTTPError as exc:
            check(f"API reachable at {base_url}", False, f"{exc} - start uvicorn first")
            return
        check("GET /api/health returns status ok", health.status_code == 200 and health.json().get("status") == "ok")
        check("GET /api/health?deep=true pings MongoDB", api.get("/api/health", params={"deep": "true"}).status_code == 200)
        check("GET /api/reference/taluk-clusters lists 18", api.get("/api/reference/taluk-clusters").json().get("count") == 18)
        schedule = api.get("/api/reference/instar-schedule").json()
        check("GET /api/reference/instar-schedule has 28 days", len(schedule.get("days", [])) == 28)

        body = {
            "name": "Verify Farmer", "phone": f"+91 {phone[:5]} {phone[5:]}", "village": "Palacode",
            "taluk_cluster": "TC_DHARMAPURI", "language_pref": "ta", "sericulture_category": "MULBERRY",
            "purpose": "BOTH", "seed_act_reg_no": reg_no, "social_category": "SC", "shed_status": "EXISTING",
        }
        try:
            created = api.post("/api/farmers", json=body)
            if not check("POST /api/farmers -> 201", created.status_code == 201, created.text):
                return
            farmer = created.json()
            farmer_id = farmer["id"]
            check("phone normalised to 10 digits", farmer["phone"] == phone)

            check("duplicate phone -> 409", api.post("/api/farmers", json={**body, "seed_act_reg_no": None}).status_code == 409)
            check("invalid phone -> 422", api.post("/api/farmers", json={**body, "phone": "12345"}).status_code == 422)
            check("unknown taluk_cluster -> 422",
                  api.post("/api/farmers", json={**body, "taluk_cluster": "TC_NOWHERE"}).status_code == 422)
            check("bad seed_act_reg_no format -> 422",
                  api.post("/api/farmers", json={**body, "seed_act_reg_no": "TN-1-2-3"}).status_code == 422)
            check("GET /api/farmers/{id}", api.get(f"/api/farmers/{farmer_id}").status_code == 200)
            check("list filter by phone finds the farmer",
                  api.get("/api/farmers", params={"phone": phone}).json().get("total") == 1)
            patched = api.patch(f"/api/farmers/{farmer_id}", json={"village": "Pennagaram", "insurance_active": True})
            check("PATCH farmer", patched.status_code == 200 and patched.json()["village"] == "Pennagaram")
            check("PATCH with null on a required field -> 422",
                  api.patch(f"/api/farmers/{farmer_id}", json={"name": None}).status_code == 422)

            plot_body = {"survey_no": "123/4A", "acreage": 1.5, "irrigation": "IRRIGATED", "soil_type": "Red loam",
                         "variety": "V1", "spacing": "3x3 ft", "rearing_type": "SHOOT"}
            plot = api.post(f"/api/farmers/{farmer_id}/plots", json=plot_body)
            check("POST plot -> 201", plot.status_code == 201, plot.text)
            plot_id = plot.json()["plot_id"]
            check("duplicate survey_no -> 409", api.post(f"/api/farmers/{farmer_id}/plots", json=plot_body).status_code == 409)

            arrival = (today_ist() - timedelta(days=4)).isoformat()
            check("batch with unknown plot_id -> 422", api.post(
                f"/api/farmers/{farmer_id}/batches",
                json={"chawki_arrival_date": arrival, "dfl_count": 200, "variety": "BIVOLTINE_CSR", "plot_id": "plt_missing"},
            ).status_code == 422)
            check("batch with impossible date -> 422", api.post(
                f"/api/farmers/{farmer_id}/batches",
                json={"chawki_arrival_date": "2026-02-30", "dfl_count": 200, "variety": "BIVOLTINE_CSR", "plot_id": plot_id},
            ).status_code == 422)
            batch = api.post(
                f"/api/farmers/{farmer_id}/batches",
                json={"chawki_arrival_date": arrival, "dfl_count": 200, "variety": "BIVOLTINE_CSR", "plot_id": plot_id},
            )
            check("POST batch -> 201", batch.status_code == 201, batch.text)
            batch_id = batch.json()["batch_id"]
            check("batch started 4 days ago is crop day 5 in INSTAR_2",
                  batch.json()["crop_day"] == 5 and batch.json()["stage_code"] == "INSTAR_2", batch.text)

            lock_until = (utcnow() + timedelta(days=3)).isoformat()
            api.patch(f"/api/farmers/{farmer_id}/plots/{plot_id}", json={"pesticide_lockout_until": lock_until})
            passbook = api.get(f"/api/farmers/{farmer_id}/passbook").json()
            check("passbook shows the plot as harvest_locked",
                  passbook["plots"][0]["harvest_locked"] is True and passbook["summary"]["locked_plot_count"] == 1)
            check("passbook totals", passbook["summary"]["total_acreage"] == 1.5 and passbook["summary"]["active_dfl_total"] == 200)
            api.patch(f"/api/farmers/{farmer_id}/plots/{plot_id}", json={"pesticide_lockout_until": None})
            check("clearing the lockout unlocks the plot",
                  api.get(f"/api/farmers/{farmer_id}/plots/{plot_id}").json()["harvest_locked"] is False)

            check("cannot delete a plot used by a batch -> 409",
                  api.delete(f"/api/farmers/{farmer_id}/plots/{plot_id}").status_code == 409)
            check("DELETE batch -> 204", api.delete(f"/api/farmers/{farmer_id}/batches/{batch_id}").status_code == 204)
            check("DELETE plot -> 204", api.delete(f"/api/farmers/{farmer_id}/plots/{plot_id}").status_code == 204)
        finally:
            if farmer_id:
                check("DELETE farmer -> 204", api.delete(f"/api/farmers/{farmer_id}").status_code == 204)
                check("deleted farmer -> 404", api.get(f"/api/farmers/{farmer_id}").status_code == 404)


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify the PattuThozhan Phase 1 backend.")
    parser.add_argument("--api", default="http://127.0.0.1:8000", help="API base URL")
    args = parser.parse_args()

    print("== Database & seed data ==")
    check_database()
    print("\n== API ==")
    check_api(args.api.rstrip("/"))

    print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
    if FAILED:
        print("Failed checks:", *FAILED, sep="\n  - ")
        sys.exit(1)


if __name__ == "__main__":
    main()
