"""`schemes` collection - database-driven subsidy rules (never hardcoded in the frontend)."""
from typing import Optional, Self

from beanie import Document
from pydantic import BaseModel, Field, model_validator
from pymongo import ASCENDING, IndexModel

from app.models.common import (
    IsoDate,
    Purpose,
    SericultureCategory,
    ShedStatus,
    SocialCategory,
    UtcDatetime,
)
from app.utils.time import utcnow


class FundingPattern(BaseModel):
    """Who pays what, in percent. Order of the split: Centre : State : Beneficiary."""

    label: str
    social_categories: list[SocialCategory]
    central_pct: float = Field(ge=0, le=100)
    state_pct: float = Field(ge=0, le=100)
    beneficiary_pct: float = Field(ge=0, le=100)

    @model_validator(mode="after")
    def _must_total_100(self) -> Self:
        total = self.central_pct + self.state_pct + self.beneficiary_pct
        if abs(total - 100.0) > 0.01:
            raise ValueError(f"funding split must add up to 100 (got {total})")
        return self


class EligibilityRules(BaseModel):
    """An empty list / null / false means 'no restriction' for that rule."""

    social_categories: list[SocialCategory] = Field(default_factory=list)
    purposes: list[Purpose] = Field(default_factory=list)
    min_acreage: Optional[float] = Field(default=None, ge=0)
    max_acreage: Optional[float] = Field(default=None, ge=0)
    shed_statuses: list[ShedStatus] = Field(default_factory=list)
    requires_irrigated_plot: bool = False
    requires_seed_act_reg: bool = False
    requires_soil_health_card: bool = False


class GoReference(BaseModel):
    """Government Order reference. Leave go_number null until an admin enters the real one."""

    go_number: Optional[str] = None
    go_date: Optional[IsoDate] = None
    department: str = "Department of Sericulture, Government of Tamil Nadu"
    remarks: Optional[str] = None


class Scheme(Document):
    scheme_code: str = Field(pattern=r"^[A-Z0-9_]{3,60}$")
    scheme_family: str
    name_en: str
    name_ta: str
    description_en: str
    description_ta: str
    sericulture_categories: list[SericultureCategory]
    funding_patterns: list[FundingPattern] = Field(default_factory=list)
    eligibility: EligibilityRules = Field(default_factory=EligibilityRules)
    components_en: list[str] = Field(default_factory=list)
    components_ta: list[str] = Field(default_factory=list)
    go_reference: GoReference = Field(default_factory=GoReference)
    source_url: Optional[str] = None
    is_active: bool = True
    # False until an admin has checked the rule against the current G.O. / scheme guidelines.
    verified: bool = False
    admin_note: Optional[str] = None
    valid_from: Optional[IsoDate] = None
    valid_to: Optional[IsoDate] = None
    created_at: UtcDatetime = Field(default_factory=utcnow)
    updated_at: UtcDatetime = Field(default_factory=utcnow)

    class Settings:
        name = "schemes"
        indexes = [
            IndexModel([("scheme_code", ASCENDING)], name="uq_scheme_code", unique=True),
            IndexModel(
                [("is_active", ASCENDING), ("sericulture_categories", ASCENDING)],
                name="ix_active_category",
            ),
        ]
