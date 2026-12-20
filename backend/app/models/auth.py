"""Username credentials and revocable bearer sessions."""
from enum import Enum
from typing import Optional

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, IndexModel

from app.models.common import PhoneStr, UtcDatetime
from app.utils.time import utcnow


class AccountRole(str, Enum):
    FARMER = "FARMER"
    BUYER = "BUYER"
    WORM_SUPPLIER = "WORM_SUPPLIER"
    SERICULTURE_OFFICER = "SERICULTURE_OFFICER"
    ADMIN = "ADMIN"


class AuthSession(Document):
    token_hash: str
    role: AccountRole
    profile_id: Optional[str] = None
    phone: Optional[PhoneStr] = None
    created_at: UtcDatetime = Field(default_factory=utcnow)
    expires_at: UtcDatetime

    class Settings:
        name = "auth_sessions"
        indexes = [
            IndexModel([("token_hash", ASCENDING)], name="uq_session_token_hash", unique=True),
            IndexModel([("expires_at", ASCENDING)], name="ttl_session_expiry", expireAfterSeconds=0),
        ]


class UsernameCredential(Document):
    username: str
    password_hash: str
    role: AccountRole
    profile_id: str
    failed_attempts: int = Field(default=0, ge=0)
    locked_until: Optional[UtcDatetime] = None
    created_at: UtcDatetime = Field(default_factory=utcnow)

    class Settings:
        name = "username_credentials"
        indexes = [
            IndexModel([("username", ASCENDING)], name="uq_username", unique=True),
            IndexModel([("role", ASCENDING), ("profile_id", ASCENDING)], name="uq_credential_profile", unique=True),
        ]
