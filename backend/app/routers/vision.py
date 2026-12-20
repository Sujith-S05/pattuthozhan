"""Image grading endpoint for cocoon tray photos."""
from datetime import date
from fastapi import APIRouter, File, HTTPException, UploadFile, status

from app.config import get_settings
from app.constants import SEED_TAG
from app.models import CocoonMarket, CocoonMarketPrice
from app.schemas.vision import CocoonGradeOut
from app.services.cocoon_grading import demo_grade, roboflow_grade, validate_image
from app.utils.time import today_ist

router = APIRouter(prefix="/api/vision", tags=["Cocoon Pre-Grader"])
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


async def _floor_market() -> tuple[CocoonMarketPrice, CocoonMarket, int, bool]:
    prices = await CocoonMarketPrice.find({"variety": "BIVOLTINE_CSR"}).sort("-auction_date").limit(500).to_list()
    latest_real_by_market: dict[str, CocoonMarketPrice] = {}
    latest_demo_by_market: dict[str, CocoonMarketPrice] = {}
    for price in prices:
        if not (100 <= price.min_rate_inr <= price.avg_rate_inr <= price.max_rate_inr <= 1500):
            continue
        is_demo = bool(price.remarks and price.remarks.startswith(SEED_TAG))
        latest_by_market = latest_demo_by_market if is_demo else latest_real_by_market
        if price.market_code not in latest_by_market:
            latest_by_market[price.market_code] = price

    use_demo = not latest_real_by_market
    latest_by_market = latest_demo_by_market if use_demo else latest_real_by_market
    if not latest_by_market:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "No valid Bivoltine CSR market prices are available.")

    price = min(latest_by_market.values(), key=lambda item: (item.min_rate_inr, item.market_code))
    market = await CocoonMarket.find_one({"market_code": price.market_code})
    if market is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The market for the latest cocoon price is not configured.")
    days_old = max(0, (today_ist() - date.fromisoformat(price.auction_date)).days)
    return price, market, days_old, use_demo


@router.post("/grade-cocoon", response_model=CocoonGradeOut)
async def grade_cocoon(file: UploadFile = File(...)) -> CocoonGradeOut:
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if not content:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "The uploaded image is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Image must be 10 MB or smaller.")
    validate_image(content)

    settings = get_settings()
    if settings.roboflow_api_key:
        good, defective, detected = await roboflow_grade(
            content,
            file.filename or "cocoon-tray.jpg",
            file.content_type or "application/octet-stream",
            settings.roboflow_api_key,
            settings.roboflow_model_id,
        )
        method = "ROBOFLOW"
        is_demo = False
        notice_en = "AI estimate only. Confirm cocoon quality at the government market."
        notice_ta = "இது AI மதிப்பீடு மட்டுமே. அரசு சந்தையில் கூடு தரத்தை உறுதிப்படுத்தவும்."
    else:
        good, defective = demo_grade(content)
        detected = None
        method = "DEMO_IMAGE_HEURISTIC"
        is_demo = True
        notice_en = "Demo image heuristic only; not a trained cocoon grader or official quality assessment."
        notice_ta = "இது மாதிரி படக் கணிப்பு மட்டுமே; பயிற்சியளிக்கப்பட்ட கூடு தரச் சோதனையோ அதிகாரப்பூர்வ மதிப்பீடோ அல்ல."

    price, market, days_old, price_is_demo = await _floor_market()
    return CocoonGradeOut(
        good_percentage=good,
        defective_percentage=defective,
        detected_count=detected,
        grading_method=method,
        is_demo=is_demo,
        expected_floor_price_inr_per_kg=float(price.min_rate_inr),
        floor_market_code=market.market_code,
        floor_market_name_en=market.name_en,
        floor_market_name_ta=market.name_ta,
        floor_auction_date=price.auction_date,
        floor_price_verified=price.verified and not price_is_demo,
        floor_price_source_tier=price.source_tier.value,
        floor_price_is_demo=price_is_demo,
        floor_price_is_stale=days_old > 0,
        floor_price_days_old=days_old,
        notice_en=notice_en,
        notice_ta=notice_ta,
    )
