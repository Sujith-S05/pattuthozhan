"""Cocoon pre-grading response models."""
from pydantic import BaseModel, Field


class CocoonGradeOut(BaseModel):
    good_percentage: float = Field(ge=0, le=100)
    defective_percentage: float = Field(ge=0, le=100)
    detected_count: int | None
    grading_method: str
    is_demo: bool
    expected_floor_price_inr_per_kg: float
    floor_market_code: str
    floor_market_name_en: str
    floor_market_name_ta: str
    floor_auction_date: str
    floor_price_verified: bool
    floor_price_source_tier: str
    floor_price_is_demo: bool
    floor_price_is_stale: bool
    floor_price_days_old: int
    notice_en: str
    notice_ta: str
