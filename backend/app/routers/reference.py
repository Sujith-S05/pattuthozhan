"""Read-only reference data served from the JSON files in app/data/.

Lets the frontend build dropdowns and the Crop Guard timeline without hardcoding them.
"""
from typing import Any

from fastapi import APIRouter

from app.services.reference_data import load_instar_schedule, load_taluk_clusters

router = APIRouter(prefix="/api/reference", tags=["Reference data"])


@router.get("/taluk-clusters")
async def taluk_clusters() -> dict[str, Any]:
    """The ~18 taluk clusters used for farmer registration and weather lookups."""
    clusters = load_taluk_clusters()
    return {"count": len(clusters), "clusters": clusters}


@router.get("/instar-schedule")
async def instar_schedule() -> dict[str, Any]:
    """The 28-day bivoltine rearing schedule (stages, daily tasks, leaf estimates)."""
    return load_instar_schedule()
