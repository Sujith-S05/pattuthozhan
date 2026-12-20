"""Username/password authentication and account-profile payloads."""
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.auth import AccountRole
from app.models.common import PhoneStr
from app.schemas.farmer import FarmerCreate
from app.services.reference_data import cluster_codes


class BuyerProfileCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    village: Optional[str] = Field(default=None, min_length=2, max_length=120)
    preferred_market_code: Optional[str] = Field(default=None, pattern=r"^TN_[A-Z_]+$")


class BuyerRegistrationProfileCreate(BuyerProfileCreate):
    phone: PhoneStr


class BuyerOut(BaseModel):
    id: str
    name: str
    phone: str
    village: Optional[str]
    preferred_market_code: Optional[str]


class WormSupplierProfileCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    phone: PhoneStr
    village: str = Field(min_length=2, max_length=120)
    taluk_cluster: str

    @field_validator("taluk_cluster")
    @classmethod
    def _valid_cluster(cls, value: str) -> str:
        cluster = value.strip().upper()
        if cluster not in cluster_codes():
            raise ValueError("Select a valid taluk cluster.")
        return cluster


class UsernameRegisterIn(BaseModel):
    role: AccountRole
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9._-]+$")
    password: str = Field(min_length=6, max_length=128)
    farmer_profile: Optional[FarmerCreate] = None
    buyer_profile: Optional[BuyerRegistrationProfileCreate] = None
    supplier_profile: Optional[WormSupplierProfileCreate] = None

    @field_validator("username")
    @classmethod
    def _normalise_username(cls, value: str) -> str:
        return value.strip().lower()

    @model_validator(mode="after")
    def _role_profile_matches(self) -> "UsernameRegisterIn":
        supplied = {
            AccountRole.FARMER: self.farmer_profile,
            AccountRole.BUYER: self.buyer_profile,
            AccountRole.WORM_SUPPLIER: self.supplier_profile,
        }
        if self.role == AccountRole.ADMIN or supplied.get(self.role) is None:
            raise ValueError("A profile matching the selected account type is required.")
        if sum(profile is not None for profile in (self.farmer_profile, self.buyer_profile, self.supplier_profile)) != 1:
            raise ValueError("Submit exactly one account profile.")
        return self


class PasswordLoginIn(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9._-]+$")
    password: str = Field(min_length=1, max_length=128)

    @field_validator("username")
    @classmethod
    def _normalise_username(cls, value: str) -> str:
        return value.strip().lower()


class CredentialSetupIn(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9._-]+$")
    password: str = Field(min_length=6, max_length=128)

    @field_validator("username")
    @classmethod
    def _normalise_username(cls, value: str) -> str:
        return value.strip().lower()


class AdminLoginIn(BaseModel):
    admin_api_key: str = Field(min_length=1, max_length=256)


class AdminOfficerCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9._-]+$")
    password: str = Field(min_length=6, max_length=128)
    taluk_cluster: str

    @field_validator("username")
    @classmethod
    def _normalise_username(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("taluk_cluster")
    @classmethod
    def _valid_cluster(cls, value: str) -> str:
        cluster = value.strip().upper()
        if cluster not in cluster_codes():
            raise ValueError("Select a valid taluk cluster.")
        return cluster


class AdminOfficerOut(BaseModel):
    id: str
    name: str
    username: str
    taluk_cluster: str


class AuthenticatedProfile(BaseModel):
    token: str
    token_type: str = "bearer"
    role: AccountRole
    profile: dict[str, Any]
    expires_at: str
