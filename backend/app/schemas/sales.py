"""Farmer sale entry and role-scoped transaction history models."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.models.common import IsoDate, PhoneStr, SilkwormVariety


class SaleCreate(BaseModel):
    buyer_phone: Optional[PhoneStr] = None
    market_code: str = Field(pattern=r"^TN_[A-Z_]+$")
    auction_date: IsoDate
    variety: SilkwormVariety
    weight_kg: float = Field(gt=0, le=100_000)
    rate_per_kg: float = Field(ge=100, le=1500)


class SaleOut(BaseModel):
    id: str
    farmer_id: str
    farmer_name: str
    buyer_id: Optional[str]
    buyer_phone: Optional[str]
    market_code: str
    auction_date: str
    variety: SilkwormVariety
    weight_kg: float
    rate_per_kg: float
    total_amount_inr: float
    created_at: datetime


class SaleHistoryOut(BaseModel):
    items: list[SaleOut]
    total: int
