"""Sericulture officer accounts provisioned by an administrator."""
from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, IndexModel

from app.models.common import UtcDatetime
from app.utils.time import utcnow


class SericultureOfficer(Document):
    name: str = Field(min_length=2, max_length=120)
    taluk_cluster: str = Field(min_length=3, max_length=40)
    is_active: bool = True
    created_at: UtcDatetime = Field(default_factory=utcnow)

    class Settings:
        name = "sericulture_officers"
        indexes = [IndexModel([("taluk_cluster", ASCENDING), ("is_active", ASCENDING)], name="ix_officer_cluster")]
