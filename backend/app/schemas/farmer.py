"""Request/response schemas for the Farmer + Passbook API."""
import math
from datetime import date, datetime
from typing import Optional, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.common import (
    BatchStatus,
    Irrigation,
    IsoDate,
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
)
from app.models.farmer import ActiveBatch, Farmer, MulberryPlot
from app.services import schedule as crop_schedule
from app.services.reference_data import cluster_codes
from app.utils.time import utcnow

_STRIP = ConfigDict(str_strip_whitespace=True)

# Fields that may be explicitly set to null in a PATCH body.
_FARMER_NULLABLE = {"seed_act_reg_no"}
_PLOT_NULLABLE = {"pesticide_lockout_until"}


def _check_cluster(value: Optional[str]) -> Optional[str]:
    if value is None:
        return value
    code = value.strip().upper()
    if code not in cluster_codes():
        raise ValueError(f"unknown taluk_cluster '{value}' - see GET /api/reference/taluk-clusters")
    return code


def _reject_nulls(model: BaseModel, nullable: set[str]) -> None:
    for field in model.model_fields_set:
        if field not in nullable and getattr(model, field) is None:
            raise ValueError(f"'{field}' cannot be null")


# ------------------------------------------------------------------------------ farmer
class FarmerCreate(BaseModel):
    model_config = _STRIP

    name: str = Field(min_length=2, max_length=120)
    phone: PhoneStr
    village: str = Field(min_length=2, max_length=120)
    taluk_cluster: str
    language_pref: Language = Language.TA
    sericulture_category: SericultureCategory = SericultureCategory.MULBERRY
    purpose: Purpose = Purpose.REELING_COCOON
    seed_act_reg_no: Optional[SeedActRegNo] = None
    insurance_active: bool = False
    soil_health_card: bool = False
    social_category: SocialCategory = SocialCategory.GENERAL
    shed_status: ShedStatus = ShedStatus.NONE

    @field_validator("taluk_cluster")
    @classmethod
    def _cluster(cls, value: str) -> str:
        return _check_cluster(value)  # type: ignore[return-value]


class FarmerUpdate(BaseModel):
    """PATCH body: send only the fields you want to change."""

    model_config = _STRIP

    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[PhoneStr] = None
    village: Optional[str] = Field(default=None, min_length=2, max_length=120)
    taluk_cluster: Optional[str] = None
    language_pref: Optional[Language] = None
    sericulture_category: Optional[SericultureCategory] = None
    purpose: Optional[Purpose] = None
    seed_act_reg_no: Optional[SeedActRegNo] = None
    insurance_active: Optional[bool] = None
    soil_health_card: Optional[bool] = None
    social_category: Optional[SocialCategory] = None
    shed_status: Optional[ShedStatus] = None

    @field_validator("taluk_cluster")
    @classmethod
    def _cluster(cls, value: Optional[str]) -> Optional[str]:
        return _check_cluster(value)

    @model_validator(mode="after")
    def _no_nulls(self) -> Self:
        _reject_nulls(self, _FARMER_NULLABLE)
        return self


class FarmerOut(BaseModel):
    id: str
    name: str
    phone: str
    village: str
    taluk_cluster: str
    language_pref: Language
    sericulture_category: SericultureCategory
    purpose: Purpose
    seed_act_reg_no: Optional[str]
    insurance_active: bool
    soil_health_card: bool
    social_category: SocialCategory
    shed_status: ShedStatus
    total_acreage: float
    plot_count: int
    active_batch_count: int
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_doc(cls, farmer: Farmer) -> "FarmerOut":
        running = (BatchStatus.ACTIVE, BatchStatus.SPINNING)
        return cls(
            id=str(farmer.id),
            name=farmer.name,
            phone=farmer.phone,
            village=farmer.village,
            taluk_cluster=farmer.taluk_cluster,
            language_pref=farmer.language_pref,
            sericulture_category=farmer.sericulture_category,
            purpose=farmer.purpose,
            seed_act_reg_no=farmer.seed_act_reg_no,
            insurance_active=farmer.insurance_active,
            soil_health_card=farmer.soil_health_card,
            social_category=farmer.social_category,
            shed_status=farmer.shed_status,
            total_acreage=farmer.total_acreage,
            plot_count=len(farmer.mulberry_plots),
            active_batch_count=sum(1 for b in farmer.active_batches if b.status in running),
            created_at=farmer.created_at,
            updated_at=farmer.updated_at,
        )


class FarmerListOut(BaseModel):
    items: list[FarmerOut]
    total: int
    skip: int
    limit: int


# ------------------------------------------------------------------------------- plots
class PlotCreate(BaseModel):
    model_config = _STRIP

    survey_no: str = Field(min_length=1, max_length=40)
    acreage: float = Field(gt=0, le=500)
    irrigation: Irrigation
    soil_type: str = Field(min_length=2, max_length=60)
    variety: MulberryVariety
    spacing: str = Field(min_length=3, max_length=40)
    rearing_type: RearingType
    pesticide_lockout_until: Optional[UtcDatetime] = None


class PlotUpdate(BaseModel):
    model_config = _STRIP

    survey_no: Optional[str] = Field(default=None, min_length=1, max_length=40)
    acreage: Optional[float] = Field(default=None, gt=0, le=500)
    irrigation: Optional[Irrigation] = None
    soil_type: Optional[str] = Field(default=None, min_length=2, max_length=60)
    variety: Optional[MulberryVariety] = None
    spacing: Optional[str] = Field(default=None, min_length=3, max_length=40)
    rearing_type: Optional[RearingType] = None
    # Send an ISO datetime to start a lockout, or null to clear it.
    pesticide_lockout_until: Optional[UtcDatetime] = None

    @model_validator(mode="after")
    def _no_nulls(self) -> Self:
        _reject_nulls(self, _PLOT_NULLABLE)
        return self


class PlotOut(BaseModel):
    plot_id: str
    survey_no: str
    acreage: float
    irrigation: Irrigation
    soil_type: str
    variety: MulberryVariety
    spacing: str
    rearing_type: RearingType
    pesticide_lockout_until: Optional[datetime]
    harvest_locked: bool
    lockout_days_remaining: int

    @classmethod
    def from_plot(cls, plot: MulberryPlot, now: Optional[datetime] = None) -> "PlotOut":
        now = now or utcnow()
        locked = plot.is_harvest_locked(now)
        remaining = 0
        if locked and plot.pesticide_lockout_until is not None:
            remaining = math.ceil((plot.pesticide_lockout_until - now).total_seconds() / 86400)
        return cls(
            plot_id=plot.plot_id,
            survey_no=plot.survey_no,
            acreage=plot.acreage,
            irrigation=plot.irrigation,
            soil_type=plot.soil_type,
            variety=plot.variety,
            spacing=plot.spacing,
            rearing_type=plot.rearing_type,
            pesticide_lockout_until=plot.pesticide_lockout_until,
            harvest_locked=locked,
            lockout_days_remaining=remaining,
        )


# ------------------------------------------------------------------------------ batches
class BatchCreate(BaseModel):
    model_config = _STRIP

    chawki_arrival_date: IsoDate
    dfl_count: int = Field(gt=0, le=100_000)
    variety: SilkwormVariety
    plot_id: str = Field(min_length=3, max_length=40)


class BatchUpdate(BaseModel):
    model_config = _STRIP

    chawki_arrival_date: Optional[IsoDate] = None
    dfl_count: Optional[int] = Field(default=None, gt=0, le=100_000)
    variety: Optional[SilkwormVariety] = None
    plot_id: Optional[str] = Field(default=None, min_length=3, max_length=40)
    status: Optional[BatchStatus] = None

    @model_validator(mode="after")
    def _no_nulls(self) -> Self:
        _reject_nulls(self, set())
        return self


class BatchOut(BaseModel):
    batch_id: str
    chawki_arrival_date: str
    dfl_count: int
    variety: SilkwormVariety
    plot_id: str
    status: BatchStatus
    crop_day: int
    stage_code: str
    stage_name_en: str
    stage_name_ta: str
    days_to_harvest: int

    @classmethod
    def from_batch(cls, batch: ActiveBatch, today: Optional[date] = None) -> "BatchOut":
        day = crop_schedule.crop_day(batch.chawki_arrival_date, today)
        stage = crop_schedule.stage_for_day(day)
        return cls(
            batch_id=batch.batch_id,
            chawki_arrival_date=batch.chawki_arrival_date,
            dfl_count=batch.dfl_count,
            variety=batch.variety,
            plot_id=batch.plot_id,
            status=batch.status,
            crop_day=day,
            stage_code=stage["code"],
            stage_name_en=stage["name_en"],
            stage_name_ta=stage["name_ta"],
            days_to_harvest=max(0, crop_schedule.total_days() - day),
        )


# ----------------------------------------------------------------------------- passbook
class PassbookSummary(BaseModel):
    total_acreage: float
    irrigated_acreage: float
    rainfed_acreage: float
    plot_count: int
    locked_plot_count: int
    active_batch_count: int
    active_dfl_total: int


class PassbookOut(BaseModel):
    farmer: FarmerOut
    plots: list[PlotOut]
    batches: list[BatchOut]
    summary: PassbookSummary
    generated_at: datetime

    @classmethod
    def from_farmer(cls, farmer: Farmer) -> "PassbookOut":
        now = utcnow()
        plots = [PlotOut.from_plot(p, now) for p in farmer.mulberry_plots]
        batches = [BatchOut.from_batch(b) for b in farmer.active_batches]
        running = [b for b in farmer.active_batches if b.status in (BatchStatus.ACTIVE, BatchStatus.SPINNING)]
        irrigated = sum(p.acreage for p in farmer.mulberry_plots if p.irrigation == Irrigation.IRRIGATED)
        summary = PassbookSummary(
            total_acreage=farmer.total_acreage,
            irrigated_acreage=round(irrigated, 3),
            rainfed_acreage=round(farmer.total_acreage - irrigated, 3),
            plot_count=len(plots),
            locked_plot_count=sum(1 for p in plots if p.harvest_locked),
            active_batch_count=len(running),
            active_dfl_total=sum(b.dfl_count for b in running),
        )
        return cls(
            farmer=FarmerOut.from_doc(farmer),
            plots=plots,
            batches=batches,
            summary=summary,
            generated_at=now,
        )
