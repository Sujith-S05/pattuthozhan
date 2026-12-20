"""Invite-only phone OTP login for farmers and cocoon buyers."""
from datetime import timedelta
import hashlib
import hmac
import secrets

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.config import get_settings
from app.models import AccountInvitation, AccountRole, AuthSession, CocoonBuyer, CocoonMarket, CocoonSale, Farmer, OtpAttempt
from app.schemas.auth import (
    AdminLoginIn,
    AuthenticatedProfile,
    BuyerOut,
    InvitationCreate,
    InvitationOut,
    OtpRequestIn,
    OtpRequestOut,
    OtpVerifyIn,
)
from app.schemas.farmer import FarmerOut
from app.security import get_current_session, hash_token, require_admin_key
from app.services.sms_otp import send_otp, verify_otp
from app.models.common import normalise_phone
from app.utils.time import utcnow

OTP_TTL_MINUTES = 5
OTP_MAX_ATTEMPTS = 5
OTP_COOLDOWN_SECONDS = 60
OTP_HOURLY_LIMIT = 5
INVITATION_TTL_DAYS = 7

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
admin_router = APIRouter(prefix="/api/admin", tags=["Admin accounts"])


def _normalise(value: str) -> str:
    try:
        return normalise_phone(value)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Invalid phone number: {exc}") from exc


def _validate_role(role: AccountRole) -> None:
    if role not in (AccountRole.FARMER, AccountRole.BUYER):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Phone OTP is only available to farmers and buyers.")


async def _invitation(phone: str, role: AccountRole) -> AccountInvitation:
    invite = await AccountInvitation.find_one({"phone": phone, "role": role.value})
    if invite is None or (invite.accepted_at is None and invite.expires_at <= utcnow()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "There is no active invitation for this phone number and role.")
    return invite


async def _profile_for(phone: str, role: AccountRole) -> Farmer | CocoonBuyer | None:
    if role == AccountRole.FARMER:
        return await Farmer.find_one({"phone": phone})
    return await CocoonBuyer.find_one({"phone": phone})


async def _new_session(role: AccountRole, profile_id: str | None, phone: str | None, profile: dict) -> AuthenticatedProfile:
    raw_token = secrets.token_urlsafe(32)
    expires_at = utcnow() + timedelta(hours=12)
    await AuthSession(
        token_hash=hash_token(raw_token),
        role=role,
        profile_id=profile_id,
        phone=phone,
        expires_at=expires_at,
    ).insert()
    return AuthenticatedProfile(
        token=raw_token,
        role=role,
        profile=profile,
        expires_at=expires_at.isoformat(),
    )


def _profile_dict(profile: Farmer | CocoonBuyer) -> tuple[str, dict]:
    if isinstance(profile, Farmer):
        return str(profile.id), FarmerOut.from_doc(profile).model_dump(mode="json")
    return str(profile.id), BuyerOut(
        id=str(profile.id),
        name=profile.name,
        phone=profile.phone,
        village=profile.village,
        preferred_market_code=profile.preferred_market_code,
    ).model_dump(mode="json")


@router.post("/otp/request", response_model=OtpRequestOut)
async def request_otp(payload: OtpRequestIn) -> OtpRequestOut:
    _validate_role(payload.role)
    phone = _normalise(payload.phone)
    invite = await _invitation(phone, payload.role)
    profile = await _profile_for(phone, payload.role)
    now = utcnow()
    recent = await OtpAttempt.find(
        {"phone": phone, "role": payload.role.value, "requested_at": {"$gte": now - timedelta(hours=1)}}
    ).sort("-requested_at").to_list()
    if recent and (now - recent[0].requested_at).total_seconds() < OTP_COOLDOWN_SECONDS:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Wait one minute before requesting another code.")
    if len(recent) >= OTP_HOURLY_LIMIT:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many OTP requests. Try again in an hour.")

    settings = get_settings()
    has_msg91_config = bool(settings.msg91_auth_key and settings.msg91_template_id)
    has_partial_msg91_config = bool(settings.msg91_auth_key) != bool(settings.msg91_template_id)
    if has_partial_msg91_config:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Configure both MSG91_AUTH_KEY and MSG91_TEMPLATE_ID.")

    expires_at = now + timedelta(minutes=OTP_TTL_MINUTES)
    debug_code = None
    code_hash = None
    if has_msg91_config:
        await send_otp(phone)
        provider = "MSG91"
    elif settings.dev_otp_mode and not settings.is_production:
        debug_code = f"{secrets.randbelow(1_000_000):06d}"
        code_hash = hashlib.sha256(debug_code.encode("ascii")).hexdigest()
        provider = "DEV"
    else:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "SMS login is not configured. Set MSG91 credentials or enable local-only DEV_OTP_MODE.",
        )

    await OtpAttempt(
        phone=phone,
        role=payload.role,
        provider=provider,
        code_hash=code_hash,
        expires_at=expires_at,
    ).insert()
    return OtpRequestOut(
        message="Code sent." if provider == "MSG91" else "Local development code generated; do not enable this mode in production.",
        needs_profile=profile is None,
        expires_in_seconds=OTP_TTL_MINUTES * 60,
        dev_otp=debug_code,
    )


@router.post("/otp/verify", response_model=AuthenticatedProfile)
async def verify_login_otp(payload: OtpVerifyIn) -> AuthenticatedProfile:
    _validate_role(payload.role)
    phone = _normalise(payload.phone)
    invite = await _invitation(phone, payload.role)
    now = utcnow()
    challenge = await OtpAttempt.find(
        {"phone": phone, "role": payload.role.value, "expires_at": {"$gt": now}}
    ).sort("-requested_at").first_or_none()
    if challenge is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Request a new code before signing in.")
    if challenge.failed_attempts >= OTP_MAX_ATTEMPTS:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many incorrect codes. Request a new one.")

    if challenge.provider == "DEV":
        supplied_hash = hashlib.sha256(payload.otp.encode("ascii")).hexdigest()
        valid = bool(challenge.code_hash) and hmac.compare_digest(challenge.code_hash, supplied_hash)
    else:
        valid = await verify_otp(phone, payload.otp)
    if not valid:
        challenge.failed_attempts += 1
        await challenge.save()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "The code is incorrect or expired.")

    profile = await _profile_for(phone, payload.role)
    if profile is None and payload.role == AccountRole.FARMER:
        if payload.farmer_profile is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Complete the farmer profile after phone verification.")
        if _normalise(payload.farmer_profile.phone) != phone:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Farmer profile phone must match the verified phone.")
        profile_data = payload.farmer_profile.model_dump()
        profile_data["phone"] = phone
        profile = Farmer(**profile_data)
        await profile.insert()
    elif profile is None:
        if payload.buyer_profile is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Complete the buyer profile after phone verification.")
        if payload.buyer_profile.preferred_market_code and not await CocoonMarket.find_one(
            {"market_code": payload.buyer_profile.preferred_market_code, "is_active": True}
        ):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Preferred market is not active.")
        profile = CocoonBuyer(phone=phone, **payload.buyer_profile.model_dump())
        await profile.insert()

    if payload.role == AccountRole.BUYER and isinstance(profile, CocoonBuyer):
        await CocoonSale.find({"buyer_phone": phone, "buyer_id": None}).update(
            {"$set": {"buyer_id": str(profile.id)}}
        )
    if invite.accepted_at is None:
        invite.accepted_at = utcnow()
        await invite.save()
    await OtpAttempt.find({"phone": phone, "role": payload.role.value}).delete()
    profile_id, profile_data = _profile_dict(profile)
    return await _new_session(payload.role, profile_id, phone, profile_data)


@router.post("/admin/login", response_model=AuthenticatedProfile)
async def admin_login(payload: AdminLoginIn) -> AuthenticatedProfile:
    configured = get_settings().admin_api_key
    if not configured:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Admin login is not configured on the backend.")
    if not hmac.compare_digest(payload.admin_api_key, configured):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Admin key is invalid.")
    return await _new_session(AccountRole.ADMIN, None, None, {"name": "Administrator"})


@router.get("/me")
async def current_profile(session: AuthSession = Depends(get_current_session)) -> dict:
    if session.role == AccountRole.ADMIN:
        return {"role": session.role.value, "profile": {"name": "Administrator"}}
    if session.profile_id is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session has no account profile.")
    profile = await _profile_for(session.phone or "", session.role)
    if profile is None or str(profile.id) != session.profile_id:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account no longer exists.")
    _, profile_data = _profile_dict(profile)
    return {"role": session.role.value, "profile": profile_data}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(session: AuthSession = Depends(get_current_session)) -> Response:
    await session.delete()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@admin_router.post("/invitations", response_model=InvitationOut, status_code=status.HTTP_201_CREATED)
async def create_invitation(
    payload: InvitationCreate,
    _: None = Depends(require_admin_key),
) -> InvitationOut:
    _validate_role(payload.role)
    phone = _normalise(payload.phone)
    conflicting_profile = (
        await CocoonBuyer.find_one({"phone": phone})
        if payload.role == AccountRole.FARMER
        else await Farmer.find_one({"phone": phone})
    )
    if conflicting_profile is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This phone already belongs to the other account role.")
    current = await AccountInvitation.find_one({"phone": phone})
    now = utcnow()
    expires_at = now + timedelta(days=INVITATION_TTL_DAYS)
    if current and current.accepted_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This phone already has an accepted account invitation.")
    if current:
        current.role = payload.role
        current.created_at = now
        current.expires_at = expires_at
        await current.save()
        invitation = current
    else:
        invitation = AccountInvitation(phone=phone, role=payload.role, expires_at=expires_at)
        await invitation.insert()
    return InvitationOut(
        phone=invitation.phone,
        role=invitation.role,
        expires_at=invitation.expires_at.isoformat(),
        accepted=invitation.accepted_at is not None,
    )


@admin_router.get("/invitations", response_model=list[InvitationOut])
async def list_invitations(_: None = Depends(require_admin_key)) -> list[InvitationOut]:
    invitations = await AccountInvitation.find_all().sort("-created_at").limit(100).to_list()
    return [
        InvitationOut(
            phone=item.phone,
            role=item.role,
            expires_at=item.expires_at.isoformat(),
            accepted=item.accepted_at is not None,
        )
        for item in invitations
    ]
