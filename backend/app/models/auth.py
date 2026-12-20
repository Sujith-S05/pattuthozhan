"""Invitations, OTP challenges, and revocable bearer sessions."""
from enum import Enum
from typing import Optional

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel

from app.models.common import PhoneStr, UtcDatetime
from app.utils.time import utcnow


class AccountRole(str, Enum):
    FARMER = "FARMER"
    BUYER = "BUYER"
    ADMIN = "ADMIN"


class AccountInvitation(Document):
    phone: PhoneStr
    role: AccountRole
    created_at: UtcDatetime = Field(default_factory=utcnow)
    expires_at: UtcDatetime
    accepted_at: Optional[UtcDatetime] = None

    class Settings:
        name = "account_invitations"
        indexes = [
            IndexModel([("phone", ASCENDING)], name="uq_invitation_phone", unique=True),
            IndexModel([("role", ASCENDING), ("expires_at", ASCENDING)], name="ix_invitation_role_expiry"),
        ]


class OtpAttempt(Document):
    phone: PhoneStr
    role: AccountRole
    provider: str
    code_hash: Optional[str] = None
    requested_at: UtcDatetime = Field(default_factory=utcnow)
    expires_at: UtcDatetime
    failed_attempts: int = Field(default=0, ge=0)

    class Settings:
        name = "otp_attempts"
        indexes = [
            IndexModel([("phone", ASCENDING), ("role", ASCENDING), ("requested_at", DESCENDING)], name="ix_otp_phone_role_time"),
            IndexModel([("expires_at", ASCENDING)], name="ttl_otp_expiry", expireAfterSeconds=0),
        ]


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
