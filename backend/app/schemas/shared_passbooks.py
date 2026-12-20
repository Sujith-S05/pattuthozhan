"""Read-only passbook data shared with authenticated app roles."""
from datetime import datetime

from pydantic import BaseModel

from app.models.common import Irrigation, MulberryVariety, RearingType, SericultureCategory
from app.schemas.farmer import BatchOut, PassbookSummary


class SharedPassbookProfileOut(BaseModel):
    id: str
    name: str
    village: str
    taluk_cluster: str
    sericulture_category: SericultureCategory
    total_acreage: float
    plot_count: int
    active_batch_count: int
    active_dfl_total: int


class SharedPassbookPlotOut(BaseModel):
    plot_id: str
    acreage: float
    irrigation: Irrigation
    soil_type: str
    variety: MulberryVariety
    spacing: str
    rearing_type: RearingType
    harvest_locked: bool


class SharedPassbookOut(BaseModel):
    farmer: SharedPassbookProfileOut
    plots: list[SharedPassbookPlotOut]
    batches: list[BatchOut]
    summary: PassbookSummary
    generated_at: datetime


class SharedPassbookDirectoryOut(BaseModel):
    items: list[SharedPassbookProfileOut]
    total: int
    skip: int
    limit: int
