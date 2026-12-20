"""Authentication, invitation, and account-profile payloads."""
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.models.auth import AccountRole
from app.models.common import PhoneStr
from app.schemas.farmer import FarmerCreate


class OtpRequestIn(BaseModel):
    phone: PhoneStr
    role: AccountRole


class OtpRequestOut(BaseModel):
    message: str
    needs_profile: bool
    expires_in_seconds: int
    dev_otp: Optional[str] = None


class BuyerProfileCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    village: Optional[str] = Field(default=None, min_length=2, max_length=120)
    preferred_market_code: Optional[str] = Field(default=None, pattern=r"^TN_[A-Z_]+$")


class BuyerOut(BaseModel):
    id: str
    name: str
    phone: str
    village: Optional[str]
    preferred_market_code: Optional[str]


class OtpVerifyIn(BaseModel):
    phone: PhoneStr
    role: AccountRole
    otp: str = Field(min_length=4, max_length=8, pattern=r"^\d{4,8}$")
    farmer_profile: Optional[FarmerCreate] = None
    buyer_profile: Optional[BuyerProfileCreate] = None


class AdminLoginIn(BaseModel):
    admin_api_key: str = Field(min_length=1, max_length=256)


class AuthenticatedProfile(BaseModel):
    token: str
    token_type: str = "bearer"
    role: AccountRole
    profile: dict[str, Any]
    expires_at: str


class InvitationCreate(BaseModel):
    phone: PhoneStr
    role: AccountRole


class InvitationOut(BaseModel):
    phone: str
    role: AccountRole
    expires_at: str
    accepted: bool
