"""Cocoon buyer accounts and farmer-recorded sales."""
from typing import Optional

from beanie import Document
from pydantic import Field, model_validator
from pymongo import ASCENDING, DESCENDING, IndexModel

from app.models.common import IsoDate, PhoneStr, SilkwormVariety, UtcDatetime
from app.utils.time import utcnow


class CocoonBuyer(Document):
    name: str = Field(min_length=2, max_length=120)
    phone: PhoneStr
    village: Optional[str] = Field(default=None, max_length=120)
    preferred_market_code: Optional[str] = Field(default=None, pattern=r"^TN_[A-Z_]+$")
    created_at: UtcDatetime = Field(default_factory=utcnow)
    updated_at: UtcDatetime = Field(default_factory=utcnow)

    class Settings:
        name = "cocoon_buyers"
        indexes = [IndexModel([("phone", ASCENDING)], name="uq_buyer_phone", unique=True)]


class CocoonSale(Document):
    farmer_id: str
    farmer_name: str
    buyer_id: Optional[str] = None
    buyer_phone: Optional[PhoneStr] = None
    market_code: str = Field(pattern=r"^TN_[A-Z_]+$")
    auction_date: IsoDate
    variety: SilkwormVariety
    weight_kg: float = Field(gt=0, le=100_000)
    rate_per_kg: float = Field(gt=0, le=100_000)
    total_amount_inr: float = Field(gt=0)
    created_at: UtcDatetime = Field(default_factory=utcnow)

    @model_validator(mode="after")
    def _check_total(self) -> "CocoonSale":
        expected = round(self.weight_kg * self.rate_per_kg, 2)
        if abs(self.total_amount_inr - expected) > 0.02:
            raise ValueError("total_amount_inr must equal weight_kg multiplied by rate_per_kg")
        return self

    class Settings:
        name = "cocoon_sales"
        indexes = [
            IndexModel([("farmer_id", ASCENDING), ("auction_date", DESCENDING)], name="ix_sales_farmer_date"),
            IndexModel([("buyer_id", ASCENDING), ("auction_date", DESCENDING)], name="ix_sales_buyer_date"),
            IndexModel([("market_code", ASCENDING), ("auction_date", DESCENDING)], name="ix_sales_market_date"),
        ]
