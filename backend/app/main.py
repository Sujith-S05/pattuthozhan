"""FastAPI application entry point.

Run locally (from the backend/ folder):
    uvicorn app.main:app --reload --port 8000

Run on Render:
    uvicorn app.main:app --host 0.0.0.0 --port $PORT
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo.errors import AutoReconnect, DuplicateKeyError

from app import __version__
from app.config import get_settings
from app.db import close_db, init_db
from app.routers import (
    auth,
    chat,
    farmers,
    health,
    markets,
    prices,
    reference,
    sales,
    schemes,
    shared_passbooks,
    vision,
    worms,
)

logger = logging.getLogger("pattuthozhan")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    await init_db(settings)
    logger.info("PattuThozhan API %s started (env=%s)", __version__, settings.app_env)
    try:
        yield
    finally:
        await close_db()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="PattuThozhan API (TN-SeriSmart)",
        description="Bilingual (Tamil + English) bivoltine sericulture assistant for Tamil Nadu.",
        version=__version__,
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=False,  # token/header auth only, no cookies
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(reference.router)
    app.include_router(farmers.router)
    app.include_router(shared_passbooks.router)
    app.include_router(auth.router)
    app.include_router(chat.router)
    app.include_router(worms.router)
    app.include_router(sales.router)
    app.include_router(prices.router)
    app.include_router(markets.router)
    app.include_router(schemes.router)
    app.include_router(vision.router)

    @app.exception_handler(DuplicateKeyError)
    async def duplicate_key_handler(_: Request, exc: DuplicateKeyError) -> JSONResponse:
        key_pattern = (getattr(exc, "details", None) or {}).get("keyPattern", {})
        fields = ", ".join(sorted(key_pattern)) or "unique value"
        return JSONResponse(
            status_code=409,
            content={"detail": f"A record with the same {fields} already exists."},
        )

    @app.exception_handler(AutoReconnect)
    async def database_unavailable_handler(_: Request, exc: AutoReconnect) -> JSONResponse:
        logger.error("Database unavailable: %s", exc)
        return JSONResponse(status_code=503, content={"detail": "Database temporarily unavailable."})

    @app.get("/", include_in_schema=False)
    async def root() -> dict[str, str]:
        return {"service": "PattuThozhan API", "version": __version__, "docs": "/api/docs"}

    return app


app = create_app()
