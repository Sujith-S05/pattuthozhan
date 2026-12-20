"""Silkworm DFL supplier and order API payloads."""
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.buyer import WormOrderStatus
from app.models.common import IsoDate


class WormSupplierOut(BaseModel):
    id: str
    username: str
    name: str
    village: str
    taluk_cluster: str


class WormOrderCreate(BaseModel):
    supplier_id: str = Field(min_length=1, max_length=40)
    quantity_dfls: int = Field(gt=0, le=100_000)
    requested_date: IsoDate


class WormOrderStatusUpdate(BaseModel):
    status: WormOrderStatus


class WormOrderOut(BaseModel):
    id: str
    farmer_username: str
    farmer_name: str
    farmer_village: str
    farmer_taluk_cluster: str
    supplier_username: str
    supplier_name: str
    quantity_dfls: int
    requested_date: str
    status: WormOrderStatus
    created_at: datetime
    updated_at: datetime
