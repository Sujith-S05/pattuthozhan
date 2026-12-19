"""Liveness endpoint for Render, uptime pingers and the frontend."""
from fastapi import APIRouter, HTTPException

from app import __version__
from app.config import get_settings
from app.constants import SERVICE_NAME
from app.db import get_client
from app.utils.time import utcnow

router = APIRouter(tags=["Health"])


@router.api_route("/api/health", methods=["GET", "HEAD"])
async def health(deep: bool = False) -> dict[str, str]:
    """Lightweight by default (no database call) so keep-warm pings are cheap.

    Pass `?deep=true` to also ping MongoDB.
    """
    settings = get_settings()
    payload = {
        "status": "ok",
        "service": SERVICE_NAME,
        "version": __version__,
        "environment": settings.app_env,
        "time_utc": utcnow().isoformat(),
    }
    if deep:
        try:
            await get_client().admin.command("ping")
        except Exception as exc:  # noqa: BLE001 - any failure means "not healthy"
            raise HTTPException(status_code=503, detail="Database ping failed.") from exc
        payload["database"] = "ok"
    return payload
