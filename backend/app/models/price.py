"""`cocoon_market_prices` collection - one row per (market, auction date, variety)."""
from typing import Optional, Self

from beanie import Document
from pydantic import Field, model_validator
from pymongo import ASCENDING, DESCENDING, IndexModel

from app.constants import MAX_VALID_RATE_INR, MIN_VALID_RATE_INR
from app.models.common import IsoDate, SilkwormVariety, SourceTier, UtcDatetime
from app.services.price_rules import validate_rates
from app.utils.time import utcnow


class CocoonMarketPrice(Document):
    market_code: str = Field(pattern=r"^TN_[A-Z_]+$")
    auction_date: IsoDate
    variety: SilkwormVariety
    min_rate_inr: float = Field(ge=MIN_VALID_RATE_INR, le=MAX_VALID_RATE_INR)
    max_rate_inr: float = Field(ge=MIN_VALID_RATE_INR, le=MAX_VALID_RATE_INR)
    avg_rate_inr: float = Field(ge=MIN_VALID_RATE_INR, le=MAX_VALID_RATE_INR)
    qty_transacted_kg: float = Field(ge=0)
    defective_qty_kg: float = Field(default=0.0, ge=0)
    source_tier: SourceTier
    source_confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    # True when avg deviates > 25 % from the 7-day rolling mean; needs admin review.
    anomaly_flagged: bool = False
    verified: bool = False
    remarks: Optional[str] = Field(default=None, max_length=300)
    ingested_at: UtcDatetime = Field(default_factory=utcnow)

    @model_validator(mode="after")
    def _check_consistency(self) -> Self:
        problems = validate_rates(self.min_rate_inr, self.avg_rate_inr, self.max_rate_inr)
        if self.defective_qty_kg > self.qty_transacted_kg:
            problems.append("defective_qty_kg cannot exceed qty_transacted_kg")
        if problems:
            raise ValueError("; ".join(problems))
        return self

    class Settings:
        name = "cocoon_market_prices"
        indexes = [
            IndexModel(
                [("market_code", ASCENDING), ("auction_date", ASCENDING), ("variety", ASCENDING)],
                name="uq_market_date_variety",
                unique=True,
            ),
            # "latest price for this market + variety" lookups and 7-day rolling windows.
            IndexModel(
                [("market_code", ASCENDING), ("variety", ASCENDING), ("auction_date", DESCENDING)],
                name="ix_market_variety_date_desc",
            ),
            IndexModel([("auction_date", DESCENDING)], name="ix_auction_date_desc"),
        ]
