"""Farmer profile + Passbook (mulberry plots and active batches) CRUD.

Phase 1 note: these endpoints are open (no login). Farmer authentication is not part of the
brief; only the Phase 2 admin endpoints are protected (by ADMIN_API_KEY).
"""
import re
from datetime import date
from typing import Any, Optional

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.models import Alert, ActiveBatch, Farmer, MulberryPlot
from app.models.common import BatchStatus, SericultureCategory, normalise_phone
from app.security import require_farmer_owner
from app.schemas.farmer import (
    BatchCreate,
    BatchOut,
    BatchUpdate,
    FarmerCreate,
    FarmerListOut,
    FarmerOut,
    FarmerUpdate,
    PassbookOut,
    PlotCreate,
    PlotOut,
    PlotUpdate,
)
from app.utils.time import today_ist

router = APIRouter(
    prefix="/api/farmers",
    tags=["Farmers & Passbook"],
    dependencies=[Depends(require_farmer_owner)],
)

# Sanity window for chawki_arrival_date, to catch typos such as the wrong year.
MAX_ARRIVAL_OFFSET_DAYS = 90


# ----------------------------------------------------------------------------- helpers
async def _get_farmer(farmer_id: PydanticObjectId) -> Farmer:
    farmer = await Farmer.get(farmer_id)
    if farmer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Farmer not found.")
    return farmer


def _get_plot(farmer: Farmer, plot_id: str) -> MulberryPlot:
    plot = farmer.find_plot(plot_id)
    if plot is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Plot not found for this farmer.")
    return plot


def _get_batch(farmer: Farmer, batch_id: str) -> ActiveBatch:
    batch = farmer.find_batch(batch_id)
    if batch is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Batch not found for this farmer.")
    return batch


def _require_plot_id(farmer: Farmer, plot_id: str) -> None:
    if farmer.find_plot(plot_id) is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "plot_id does not match any plot in this farmer's passbook.",
        )


def _check_arrival_date(value: str) -> None:
    offset = abs((date.fromisoformat(value) - today_ist()).days)
    if offset > MAX_ARRIVAL_OFFSET_DAYS:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"chawki_arrival_date is more than {MAX_ARRIVAL_OFFSET_DAYS} days from today - please check the date.",
        )


# ------------------------------------------------------------------------------ farmers
@router.post("", response_model=FarmerOut, status_code=status.HTTP_201_CREATED)
async def create_farmer(payload: FarmerCreate) -> FarmerOut:
    farmer = Farmer(**payload.model_dump())
    await farmer.insert()  # a duplicate phone / seed_act_reg_no becomes HTTP 409 (see main.py)
    return FarmerOut.from_doc(farmer)


@router.get("", response_model=FarmerListOut)
async def list_farmers(
    taluk_cluster: Optional[str] = Query(default=None, description="Exact cluster code"),
    village: Optional[str] = Query(default=None, description="Case-insensitive prefix match"),
    phone: Optional[str] = Query(default=None, description="Any common Indian phone format"),
    sericulture_category: Optional[SericultureCategory] = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
) -> FarmerListOut:
    query: dict[str, Any] = {}
    if taluk_cluster:
        query["taluk_cluster"] = taluk_cluster.strip().upper()
    if village:
        query["village"] = {"$regex": f"^{re.escape(village.strip())}", "$options": "i"}
    if phone:
        try:
            query["phone"] = normalise_phone(phone)
        except ValueError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"phone {exc}") from exc
    if sericulture_category:
        query["sericulture_category"] = sericulture_category.value

    total = await Farmer.find(query).count()
    farmers = await Farmer.find(query).sort("-created_at").skip(skip).limit(limit).to_list()
    return FarmerListOut(
        items=[FarmerOut.from_doc(f) for f in farmers], total=total, skip=skip, limit=limit
    )


@router.get("/{farmer_id}", response_model=FarmerOut)
async def get_farmer(farmer_id: PydanticObjectId) -> FarmerOut:
    return FarmerOut.from_doc(await _get_farmer(farmer_id))


@router.patch("/{farmer_id}", response_model=FarmerOut)
async def update_farmer(farmer_id: PydanticObjectId, payload: FarmerUpdate) -> FarmerOut:
    farmer = await _get_farmer(farmer_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(farmer, key, value)
    farmer.touch()
    await farmer.save()
    return FarmerOut.from_doc(farmer)


@router.delete("/{farmer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_farmer(farmer_id: PydanticObjectId) -> Response:
    farmer = await _get_farmer(farmer_id)
    await Alert.find({"farmer_id": farmer.id}).delete()
    await farmer.delete()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------------------ passbook
@router.get("/{farmer_id}/passbook", response_model=PassbookOut)
async def get_passbook(farmer_id: PydanticObjectId) -> PassbookOut:
    """Profile + plots (with pesticide-lockout status) + batches (with today's crop day & stage)."""
    return PassbookOut.from_farmer(await _get_farmer(farmer_id))


# --------------------------------------------------------------------------------- plots
@router.get("/{farmer_id}/plots", response_model=list[PlotOut])
async def list_plots(farmer_id: PydanticObjectId) -> list[PlotOut]:
    farmer = await _get_farmer(farmer_id)
    return [PlotOut.from_plot(p) for p in farmer.mulberry_plots]


@router.post("/{farmer_id}/plots", response_model=PlotOut, status_code=status.HTTP_201_CREATED)
async def add_plot(farmer_id: PydanticObjectId, payload: PlotCreate) -> PlotOut:
    farmer = await _get_farmer(farmer_id)
    if any(p.survey_no.lower() == payload.survey_no.lower() for p in farmer.mulberry_plots):
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Survey number '{payload.survey_no}' is already in this passbook."
        )
    plot = MulberryPlot(**payload.model_dump())
    farmer.mulberry_plots.append(plot)
    farmer.touch()
    await farmer.save()
    return PlotOut.from_plot(plot)


@router.get("/{farmer_id}/plots/{plot_id}", response_model=PlotOut)
async def get_plot(farmer_id: PydanticObjectId, plot_id: str) -> PlotOut:
    farmer = await _get_farmer(farmer_id)
    return PlotOut.from_plot(_get_plot(farmer, plot_id))


@router.patch("/{farmer_id}/plots/{plot_id}", response_model=PlotOut)
async def update_plot(farmer_id: PydanticObjectId, plot_id: str, payload: PlotUpdate) -> PlotOut:
    farmer = await _get_farmer(farmer_id)
    plot = _get_plot(farmer, plot_id)
    changes = payload.model_dump(exclude_unset=True)
    new_survey = changes.get("survey_no")
    if new_survey and any(
        p.plot_id != plot_id and p.survey_no.lower() == new_survey.lower() for p in farmer.mulberry_plots
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Survey number '{new_survey}' is already in this passbook."
        )
    for key, value in changes.items():
        setattr(plot, key, value)
    farmer.touch()
    await farmer.save()
    return PlotOut.from_plot(plot)


@router.delete("/{farmer_id}/plots/{plot_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_plot(farmer_id: PydanticObjectId, plot_id: str) -> Response:
    farmer = await _get_farmer(farmer_id)
    plot = _get_plot(farmer, plot_id)
    if any(b.plot_id == plot_id for b in farmer.active_batches):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This plot is used by one or more batches. Delete or reassign those batches first.",
        )
    farmer.mulberry_plots.remove(plot)
    farmer.touch()
    await farmer.save()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------------------- batches
@router.get("/{farmer_id}/batches", response_model=list[BatchOut])
async def list_batches(
    farmer_id: PydanticObjectId, batch_status: Optional[BatchStatus] = Query(default=None, alias="status")
) -> list[BatchOut]:
    farmer = await _get_farmer(farmer_id)
    return [
        BatchOut.from_batch(b)
        for b in farmer.active_batches
        if batch_status is None or b.status == batch_status
    ]


@router.post("/{farmer_id}/batches", response_model=BatchOut, status_code=status.HTTP_201_CREATED)
async def add_batch(farmer_id: PydanticObjectId, payload: BatchCreate) -> BatchOut:
    farmer = await _get_farmer(farmer_id)
    _require_plot_id(farmer, payload.plot_id)
    _check_arrival_date(payload.chawki_arrival_date)
    batch = ActiveBatch(**payload.model_dump())
    farmer.active_batches.append(batch)
    farmer.touch()
    await farmer.save()
    return BatchOut.from_batch(batch)


@router.get("/{farmer_id}/batches/{batch_id}", response_model=BatchOut)
async def get_batch(farmer_id: PydanticObjectId, batch_id: str) -> BatchOut:
    farmer = await _get_farmer(farmer_id)
    return BatchOut.from_batch(_get_batch(farmer, batch_id))


@router.patch("/{farmer_id}/batches/{batch_id}", response_model=BatchOut)
async def update_batch(farmer_id: PydanticObjectId, batch_id: str, payload: BatchUpdate) -> BatchOut:
    farmer = await _get_farmer(farmer_id)
    batch = _get_batch(farmer, batch_id)
    changes = payload.model_dump(exclude_unset=True)
    if "plot_id" in changes:
        _require_plot_id(farmer, changes["plot_id"])
    if "chawki_arrival_date" in changes:
        _check_arrival_date(changes["chawki_arrival_date"])
    for key, value in changes.items():
        setattr(batch, key, value)
    farmer.touch()
    await farmer.save()
    return BatchOut.from_batch(batch)


@router.delete("/{farmer_id}/batches/{batch_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_batch(farmer_id: PydanticObjectId, batch_id: str) -> Response:
    farmer = await _get_farmer(farmer_id)
    batch = _get_batch(farmer, batch_id)
    farmer.active_batches.remove(batch)
    farmer.touch()
    await farmer.save()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
