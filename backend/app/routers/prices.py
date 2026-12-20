"""Admin ingestion and staleness-aware cocoon-market price reads."""
from datetime import date, timedelta
import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field
from pdfplumber.utils.exceptions import PdfminerException

from app.config import get_settings
from app.models import CocoonMarket, CocoonMarketPrice
from app.models.common import IsoDate, SilkwormVariety, SourceTier
from app.security import require_admin_key
from app.services.price_pipeline import enrich_and_upsert, parse_price_pdf, rolling_average, validate_price_rows
from app.utils.time import today_ist
from jobs.ingest_prices import fetch_daily_rows

router = APIRouter(tags=["Cocoon market prices"])
MAX_PRICE_UPLOAD_BYTES = 10 * 1024 * 1024


class ManualPriceRow(BaseModel):
    market_code: str = Field(pattern=r"^TN_[A-Z_]+$")
    variety: SilkwormVariety
    min_rate_inr: float
    max_rate_inr: float
    avg_rate_inr: float
    qty_transacted_kg: float = Field(default=0, ge=0)
    defective_qty_kg: float = Field(default=0, ge=0)
    source_confidence: float = Field(default=0.5, ge=0, le=1)


class ManualPriceSubmission(BaseModel):
    auction_date: IsoDate
    rows: list[ManualPriceRow] = Field(min_length=1, max_length=500)


async def _market_price_snapshot(
    market_code: str, variety: SilkwormVariety
) -> tuple[CocoonMarketPrice | None, float | None]:
    candidates = await CocoonMarketPrice.find(
        {"market_code": market_code, "variety": variety.value, "anomaly_flagged": False}
    ).sort("-auction_date").limit(30).to_list()
    latest = candidates[0] if candidates else None
    return latest, rolling_average(candidates)


def _price_out(price: CocoonMarketPrice, seven_day_avg: float | None) -> dict:
    age = max(0, (today_ist() - date.fromisoformat(price.auction_date)).days)
    return {
        "market_code": price.market_code,
        "auction_date": price.auction_date,
        "variety": price.variety.value,
        "min_rate_inr": price.min_rate_inr,
        "max_rate_inr": price.max_rate_inr,
        "avg_rate_inr": price.avg_rate_inr,
        "qty_transacted_kg": price.qty_transacted_kg,
        "source_tier": price.source_tier.value,
        "source_confidence": price.source_confidence,
        "verified": price.verified,
        "anomaly_flagged": price.anomaly_flagged,
        "is_stale": age > 0,
        "days_old": age,
        "seven_day_avg": seven_day_avg,
    }


@router.get("/api/prices/latest")
async def latest_prices(
    variety: SilkwormVariety = Query(...),
    market_code: str | None = Query(default=None, pattern=r"^TN_[A-Z_]+$"),
) -> dict:
    markets = (
        [await CocoonMarket.find_one({"market_code": market_code})]
        if market_code
        else await CocoonMarket.find({"is_active": True}).sort("name_en").to_list()
    )
    if market_code and markets[0] is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cocoon market not found.")
    results: list[dict] = []
    for market in markets:
        if market is None:
            continue
        latest, average = await _market_price_snapshot(market.market_code, variety)
        if latest is not None:
            results.append({"market": market.model_dump(mode="json", exclude={"id", "revision_id"}),
                            "price": _price_out(latest, average)})
    if market_code and not results:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No valid auction price is available for this market.")
    return {"variety": variety.value, "count": len(results), "prices": results}


@router.post("/api/admin/prices/fetch")
async def fetch_official_prices(
    _: None = Depends(require_admin_key),
) -> dict[str, int | str]:
    source_url = get_settings().tn_seri_price_url.strip()
    if not source_url:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The official price bulletin URL is not configured.")
    try:
        rows = await fetch_daily_rows(today_ist() - timedelta(days=1), source_url, None)
    except (ValueError, httpx.HTTPError, OSError, PdfminerException) as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"Could not fetch the official price bulletin: {exc}") from exc
    if not rows:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "The official bulletin contains no parseable market price rows.")
    upserted = await enrich_and_upsert(rows)
    return {
        "accepted": len(rows),
        "upserted": upserted,
        "auction_date": rows[0]["auction_date"],
    }


@router.post("/api/admin/prices/manual", status_code=status.HTTP_200_OK)
async def submit_manual_prices(
    payload: ManualPriceSubmission,
    _: None = Depends(require_admin_key),
) -> dict:
    rows = [
        {
            **item.model_dump(),
            "auction_date": payload.auction_date,
            "source_tier": SourceTier.ADMIN_MANUAL,
            "source_confidence": item.source_confidence,
            "verified": True,
        }
        for item in payload.rows
    ]
    try:
        valid = validate_price_rows(rows)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    changed = await enrich_and_upsert(valid)
    return {"accepted": len(valid), "upserted": changed, "auction_date": payload.auction_date}


@router.post("/api/admin/prices/upload", status_code=status.HTTP_200_OK)
async def upload_price_pdf(
    auction_date: IsoDate = Form(...),
    file: UploadFile = File(...),
    _: None = Depends(require_admin_key),
) -> dict:
    if file.content_type not in {"application/pdf", "application/octet-stream"} and not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Upload a PDF file.")
    content = await file.read(MAX_PRICE_UPLOAD_BYTES + 1)
    if len(content) > MAX_PRICE_UPLOAD_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "PDF exceeds the 10 MB upload limit.")
    try:
        rows = parse_price_pdf(content, auction_date)
    except (ValueError, OSError, PdfminerException) as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Could not parse PDF price tables: {exc}") from exc
    changed = await enrich_and_upsert(rows)
    return {"accepted": len(rows), "upserted": changed, "auction_date": auction_date}
