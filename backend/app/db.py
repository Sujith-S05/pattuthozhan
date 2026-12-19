"""MongoDB connection (PyMongo Async API) and Beanie initialisation.

Used by the FastAPI lifespan, the seed script and (in Phase 2) the standalone CLI jobs.
"""
import logging

from beanie import init_beanie
from pymongo import AsyncMongoClient
from pymongo.errors import PyMongoError

from app.config import Settings, get_settings
from app.models import ALL_DOCUMENT_MODELS

logger = logging.getLogger("pattuthozhan.db")

_client: AsyncMongoClient | None = None


async def init_db(settings: Settings | None = None) -> AsyncMongoClient:
    """Connect to MongoDB, bind every Beanie document and create/verify all indexes."""
    global _client
    if _client is not None:
        return _client

    settings = settings or get_settings()
    client = AsyncMongoClient(
        settings.mongodb_uri,
        tz_aware=True,  # datetimes come back as timezone-aware UTC
        serverSelectionTimeoutMS=settings.mongodb_server_selection_timeout_ms,
        appname="pattuthozhan",
    )
    # Uses the database named in the URI path; falls back to MONGODB_DB_NAME (typical for Atlas URIs).
    database = client.get_default_database(default=settings.mongodb_db_name)
    try:
        await init_beanie(database=database, document_models=ALL_DOCUMENT_MODELS)
    except PyMongoError:
        logger.error(
            "Could not initialise MongoDB (%s). Is MongoDB running and is MONGODB_URI correct?",
            database.name,
        )
        await client.close()
        raise

    _client = client
    logger.info("Connected to MongoDB database '%s'", database.name)
    return client


def get_client() -> AsyncMongoClient:
    if _client is None:
        raise RuntimeError("Database is not initialised; call init_db() first.")
    return _client


async def close_db() -> None:
    global _client
    if _client is not None:
        await _client.close()
        _client = None
