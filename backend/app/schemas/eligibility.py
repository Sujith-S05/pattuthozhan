"""Request and response models for scheme eligibility checks."""
from typing import Optional

from pydantic import BaseModel, Field


class SchemeCheckRequest(BaseModel):
    farmer_id: str = Field(min_length=1, max_length=64)
    landholding_acreage: Optional[float] = Field(default=None, ge=0, le=500)


class FundingPatternOut(BaseModel):
    label: str
    central_pct: float
    state_pct: float
    beneficiary_pct: float


class SchemeMatchOut(BaseModel):
    scheme_code: str
    scheme_family: str
    name_en: str
    name_ta: str
    description_en: str
    description_ta: str
    components_en: list[str]
    components_ta: list[str]
    eligible: bool
    reasons_en: list[str]
    reasons_ta: list[str]
    funding_pattern: Optional[FundingPatternOut]
    verified: bool
    go_number: Optional[str]
    source_url: Optional[str]


class SchemeCheckOut(BaseModel):
    farmer_id: str
    farmer_name: str
    landholding_acreage: float
    schemes: list[SchemeMatchOut]
    disclaimer_en: str
    disclaimer_ta: str
