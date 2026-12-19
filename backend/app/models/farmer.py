"""`farmers` collection - profile + embedded mulberry plots + embedded active silkworm batches."""
from datetime import datetime
from typing import Optional

from beanie import Document
from pydantic import BaseModel, Field
from pymongo import ASCENDING, IndexModel

from app.models.common import (
    BatchStatus,
    IsoDate,
    Irrigation,
    Language,
    MulberryVariety,
    PhoneStr,
    Purpose,
    RearingType,
    SeedActRegNo,
    SericultureCategory,
    ShedStatus,
    SilkwormVariety,
    SocialCategory,
    UtcDatetime,
    new_id,
)
from app.utils.time import utcnow


class MulberryPlot(BaseModel):
    plot_id: str = Field(default_factory=lambda: new_id("plt"))
    survey_no: str = Field(min_length=1, max_length=40)
    acreage: float = Field(gt=0, le=500)
    irrigation: Irrigation
    soil_type: str = Field(min_length=2, max_length=60)
    variety: MulberryVariety
    spacing: str = Field(min_length=3, max_length=40, description='e.g. "3x3 ft" or "5x5x2 ft"')
    rearing_type: RearingType
    # Leaf from this plot must not be harvested until this instant (pesticide waiting period).
    pesticide_lockout_until: Optional[UtcDatetime] = None

    def is_harvest_locked(self, now: Optional[datetime] = None) -> bool:
        if self.pesticide_lockout_until is None:
            return False
        return self.pesticide_lockout_until > (now or utcnow())


class ActiveBatch(BaseModel):
    batch_id: str = Field(default_factory=lambda: new_id("bat"))
    # Day 1 of the 28-day Crop Guard schedule (see app/data/instar_schedule.json).
    chawki_arrival_date: IsoDate
    dfl_count: int = Field(gt=0, le=100_000, description="Disease-free layings received")
    variety: SilkwormVariety
    plot_id: str
    status: BatchStatus = BatchStatus.ACTIVE


class Farmer(Document):
    name: str = Field(min_length=2, max_length=120)
    phone: PhoneStr
    village: str = Field(min_length=2, max_length=120)
    taluk_cluster: str = Field(min_length=3, max_length=40, description="Code from taluk_clusters.json")
    language_pref: Language = Language.TA
    sericulture_category: SericultureCategory = SericultureCategory.MULBERRY
    purpose: Purpose = Purpose.REELING_COCOON
    seed_act_reg_no: Optional[SeedActRegNo] = None
    insurance_active: bool = False
    soil_health_card: bool = False

    # Needed by the subsidy eligibility check (farmer category + shed status).
    social_category: SocialCategory = SocialCategory.GENERAL
    shed_status: ShedStatus = ShedStatus.NONE

    mulberry_plots: list[MulberryPlot] = Field(default_factory=list)
    active_batches: list[ActiveBatch] = Field(default_factory=list)

    created_at: UtcDatetime = Field(default_factory=utcnow)
    updated_at: UtcDatetime = Field(default_factory=utcnow)

    class Settings:
        name = "farmers"
        indexes = [
            IndexModel([("phone", ASCENDING)], name="uq_phone", unique=True),
            # Unique only when a registration number is present (null/missing values are ignored).
            IndexModel(
                [("seed_act_reg_no", ASCENDING)],
                name="uq_seed_act_reg_no",
                unique=True,
                partialFilterExpression={"seed_act_reg_no": {"$type": "string"}},
            ),
            # The weather/alert engine walks farmers cluster by cluster, looking at running batches.
            IndexModel(
                [("taluk_cluster", ASCENDING), ("active_batches.status", ASCENDING)],
                name="ix_cluster_batch_status",
            ),
        ]

    # ----- helpers -----
    @property
    def total_acreage(self) -> float:
        return round(sum(plot.acreage for plot in self.mulberry_plots), 3)

    def find_plot(self, plot_id: str) -> Optional[MulberryPlot]:
        return next((p for p in self.mulberry_plots if p.plot_id == plot_id), None)

    def find_batch(self, batch_id: str) -> Optional[ActiveBatch]:
        return next((b for b in self.active_batches if b.batch_id == batch_id), None)

    def touch(self) -> None:
        self.updated_at = utcnow()
