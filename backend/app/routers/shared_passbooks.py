"""Authenticated, read-only farmer passbook directory for all account roles."""
import re

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.models import AccountRole, AuthSession, Farmer
from app.models.common import BatchStatus, Irrigation
from app.schemas.farmer import BatchOut, PassbookSummary
from app.schemas.shared_passbooks import (
    SharedPassbookDirectoryOut,
    SharedPassbookOut,
    SharedPassbookPlotOut,
    SharedPassbookProfileOut,
)
from app.security import require_roles
from app.utils.time import utcnow

router = APIRouter(prefix="/api/passbooks", tags=["Shared farmer passbooks"])
PASSBOOK_VIEW_ROLES = (
    AccountRole.FARMER,
    AccountRole.BUYER,
    AccountRole.WORM_SUPPLIER,
    AccountRole.SERICULTURE_OFFICER,
    AccountRole.ADMIN,
)


def _profile_out(farmer: Farmer) -> SharedPassbookProfileOut:
    running = [batch for batch in farmer.active_batches if batch.status in (BatchStatus.ACTIVE, BatchStatus.SPINNING)]
    return SharedPassbookProfileOut(
        id=str(farmer.id),
        name=farmer.name,
        village=farmer.village,
        taluk_cluster=farmer.taluk_cluster,
        sericulture_category=farmer.sericulture_category,
        total_acreage=farmer.total_acreage,
        plot_count=len(farmer.mulberry_plots),
        active_batch_count=len(running),
        active_dfl_total=sum(batch.dfl_count for batch in running),
    )


def _passbook_out(farmer: Farmer) -> SharedPassbookOut:
    now = utcnow()
    plots = [
        SharedPassbookPlotOut(
            plot_id=plot.plot_id,
            acreage=plot.acreage,
            irrigation=plot.irrigation,
            soil_type=plot.soil_type,
            variety=plot.variety,
            spacing=plot.spacing,
            rearing_type=plot.rearing_type,
            harvest_locked=plot.is_harvest_locked(now),
        )
        for plot in farmer.mulberry_plots
    ]
    batches = [BatchOut.from_batch(batch) for batch in farmer.active_batches]
    running = [batch for batch in farmer.active_batches if batch.status in (BatchStatus.ACTIVE, BatchStatus.SPINNING)]
    irrigated = sum(plot.acreage for plot in farmer.mulberry_plots if plot.irrigation == Irrigation.IRRIGATED)
    summary = PassbookSummary(
        total_acreage=farmer.total_acreage,
        irrigated_acreage=round(irrigated, 3),
        rainfed_acreage=round(farmer.total_acreage - irrigated, 3),
        plot_count=len(plots),
        locked_plot_count=sum(plot.harvest_locked for plot in plots),
        active_batch_count=len(running),
        active_dfl_total=sum(batch.dfl_count for batch in running),
    )
    return SharedPassbookOut(
        farmer=_profile_out(farmer),
        plots=plots,
        batches=batches,
        summary=summary,
        generated_at=now,
    )


@router.get("", response_model=SharedPassbookDirectoryOut)
async def list_shared_passbooks(
    search: str | None = Query(default=None, min_length=1, max_length=80),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    _: AuthSession = Depends(require_roles(*PASSBOOK_VIEW_ROLES)),
) -> SharedPassbookDirectoryOut:
    query: dict = {}
    if search:
        term = re.escape(search.strip())
        query = {
            "$or": [
                {"name": {"$regex": term, "$options": "i"}},
                {"village": {"$regex": term, "$options": "i"}},
                {"taluk_cluster": {"$regex": term, "$options": "i"}},
            ]
        }
    total = await Farmer.find(query).count()
    farmers = await Farmer.find(query).sort("name").skip(skip).limit(limit).to_list()
    return SharedPassbookDirectoryOut(
        items=[_profile_out(farmer) for farmer in farmers],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{farmer_id}", response_model=SharedPassbookOut)
async def read_shared_passbook(
    farmer_id: PydanticObjectId,
    _: AuthSession = Depends(require_roles(*PASSBOOK_VIEW_ROLES)),
) -> SharedPassbookOut:
    farmer = await Farmer.get(farmer_id)
    if farmer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Farmer passbook not found.")
    return _passbook_out(farmer)
