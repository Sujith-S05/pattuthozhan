"""Username/password accounts and revocable bearer-session authentication."""
from datetime import timedelta
import hmac
import secrets

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pymongo.errors import DuplicateKeyError

from app.config import get_settings
from app.models import (
    AccountRole,
    AuthSession,
    CocoonBuyer,
    CocoonMarket,
    CocoonSale,
    Farmer,
    SericultureOfficer,
    UsernameCredential,
    WormSupplier,
)
from app.models.common import normalise_phone
from app.schemas.auth import (
    AdminOfficerCreateIn,
    AdminLoginIn,
    AdminOfficerOut,
    AuthenticatedProfile,
    BuyerOut,
    CredentialSetupIn,
    PasswordLoginIn,
    UsernameRegisterIn,
)
from app.schemas.farmer import FarmerOut
from app.security import get_current_session, hash_password, hash_token, require_roles, verify_password
from app.utils.time import utcnow

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _normalise(value: str) -> str:
    try:
        return normalise_phone(value)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Invalid phone number: {exc}") from exc


async def _profile_by_id(
    profile_id: str,
    role: AccountRole,
) -> Farmer | CocoonBuyer | WormSupplier | SericultureOfficer | None:
    try:
        object_id = PydanticObjectId(profile_id)
    except (TypeError, ValueError):
        return None
    if role == AccountRole.FARMER:
        return await Farmer.get(object_id)
    if role == AccountRole.BUYER:
        return await CocoonBuyer.get(object_id)
    if role == AccountRole.WORM_SUPPLIER:
        return await WormSupplier.get(object_id)
    if role == AccountRole.SERICULTURE_OFFICER:
        return await SericultureOfficer.get(object_id)
    return None


async def _new_session(
    role: AccountRole,
    profile_id: str | None,
    phone: str | None,
    profile: dict,
) -> AuthenticatedProfile:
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


def _profile_dict(
    profile: Farmer | CocoonBuyer | WormSupplier | SericultureOfficer,
    username: str | None = None,
) -> tuple[str, dict]:
    if isinstance(profile, Farmer):
        data = FarmerOut.from_doc(profile).model_dump(mode="json")
    elif isinstance(profile, CocoonBuyer):
        data = BuyerOut(
            id=str(profile.id),
            name=profile.name,
            phone=profile.phone,
            village=profile.village,
            preferred_market_code=profile.preferred_market_code,
        ).model_dump(mode="json")
    elif isinstance(profile, WormSupplier):
        data = {
            "id": str(profile.id),
            "name": profile.name,
            "phone": profile.phone,
            "village": profile.village,
            "taluk_cluster": profile.taluk_cluster,
        }
    else:
        data = {
            "id": str(profile.id),
            "name": profile.name,
            "taluk_cluster": profile.taluk_cluster,
        }
    if username:
        data["username"] = username
    return str(profile.id), data


@router.post("/register", response_model=AuthenticatedProfile, status_code=status.HTTP_201_CREATED)
async def register_account(payload: UsernameRegisterIn) -> AuthenticatedProfile:
    if await UsernameCredential.find_one({"username": payload.username}):
        raise HTTPException(status.HTTP_409_CONFLICT, "That username is already taken.")

    if payload.role == AccountRole.FARMER:
        if payload.farmer_profile is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Farmer profile is required.")
        profile_data = payload.farmer_profile.model_dump()
        profile_data["phone"] = _normalise(profile_data["phone"])
        if await CocoonBuyer.find_one({"phone": profile_data["phone"]}) or await WormSupplier.find_one(
            {"phone": profile_data["phone"]}
        ):
            raise HTTPException(status.HTTP_409_CONFLICT, "This phone number already belongs to another account.")
        profile: Farmer | CocoonBuyer | WormSupplier = Farmer(**profile_data)
    elif payload.role == AccountRole.BUYER:
        if payload.buyer_profile is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Buyer profile is required.")
        profile_data = payload.buyer_profile.model_dump()
        if profile_data["preferred_market_code"] and not await CocoonMarket.find_one(
            {"market_code": profile_data["preferred_market_code"], "is_active": True}
        ):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Preferred market is not active.")
        profile_data["phone"] = _normalise(payload.buyer_profile.phone)
        if await Farmer.find_one({"phone": profile_data["phone"]}) or await WormSupplier.find_one(
            {"phone": profile_data["phone"]}
        ):
            raise HTTPException(status.HTTP_409_CONFLICT, "This phone number already belongs to another account.")
        profile = CocoonBuyer(**profile_data)
    elif payload.role == AccountRole.WORM_SUPPLIER:
        if payload.supplier_profile is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Supplier profile is required.")
        profile_data = payload.supplier_profile.model_dump()
        profile_data["phone"] = _normalise(profile_data["phone"])
        if await Farmer.find_one({"phone": profile_data["phone"]}) or await CocoonBuyer.find_one(
            {"phone": profile_data["phone"]}
        ):
            raise HTTPException(status.HTTP_409_CONFLICT, "This phone number already belongs to another account.")
        profile = WormSupplier(**profile_data)
    else:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Choose a farmer, cocoon buyer, or worm supplier account.",
        )

    await profile.insert()
    credential = UsernameCredential(
        username=payload.username,
        password_hash=hash_password(payload.password),
        role=payload.role,
        profile_id=str(profile.id),
    )
    try:
        await credential.insert()
    except DuplicateKeyError as exc:
        await profile.delete()
        raise HTTPException(status.HTTP_409_CONFLICT, "That username is already taken.") from exc

    if payload.role == AccountRole.BUYER and isinstance(profile, CocoonBuyer):
        await CocoonSale.find({"buyer_phone": profile.phone, "buyer_id": None}).update(
            {"$set": {"buyer_id": str(profile.id)}}
        )
    profile_id, profile_data = _profile_dict(profile, payload.username)
    return await _new_session(payload.role, profile_id, profile.phone, profile_data)


@router.post("/password/login", response_model=AuthenticatedProfile)
async def password_login(payload: PasswordLoginIn) -> AuthenticatedProfile:
    credential = await UsernameCredential.find_one({"username": payload.username})
    now = utcnow()
    if credential is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Username or password is incorrect.")
    if credential.locked_until and credential.locked_until > now:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many failed sign-in attempts. Try again later.")
    if not verify_password(payload.password, credential.password_hash):
        credential.failed_attempts += 1
        if credential.failed_attempts >= 5:
            credential.locked_until = now + timedelta(minutes=15)
            credential.failed_attempts = 0
        await credential.save()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Username or password is incorrect.")

    credential.failed_attempts = 0
    credential.locked_until = None
    await credential.save()
    profile = await _profile_by_id(credential.profile_id, credential.role)
    if profile is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account no longer exists.")
    profile_id, profile_data = _profile_dict(profile, credential.username)
    return await _new_session(credential.role, profile_id, getattr(profile, "phone", None), profile_data)


@router.post("/credentials")
async def setup_credentials(
    payload: CredentialSetupIn,
    session: AuthSession = Depends(get_current_session),
) -> dict[str, str]:
    if session.role not in (AccountRole.FARMER, AccountRole.BUYER) or session.profile_id is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only farmer and cocoon buyer accounts can set login credentials.")
    if await UsernameCredential.find_one({"role": session.role.value, "profile_id": session.profile_id}):
        raise HTTPException(status.HTTP_409_CONFLICT, "This account already has a username and password.")
    profile = await _profile_by_id(session.profile_id, session.role)
    if profile is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account no longer exists.")
    credential = UsernameCredential(
        username=payload.username,
        password_hash=hash_password(payload.password),
        role=session.role,
        profile_id=session.profile_id,
    )
    try:
        await credential.insert()
    except DuplicateKeyError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "That username is already taken.") from exc
    return {"username": credential.username}


@router.post("/admin/login", response_model=AuthenticatedProfile)
async def admin_login(payload: AdminLoginIn) -> AuthenticatedProfile:
    configured = get_settings().admin_api_key
    if not configured:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Admin login is not configured on the backend.")
    if not hmac.compare_digest(payload.admin_api_key, configured):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Admin key is invalid.")
    return await _new_session(AccountRole.ADMIN, None, None, {"name": "Administrator"})


@router.post("/admin/officers", response_model=AdminOfficerOut, status_code=status.HTTP_201_CREATED)
async def create_officer_account(
    payload: AdminOfficerCreateIn,
    _: AuthSession = Depends(require_roles(AccountRole.ADMIN)),
) -> AdminOfficerOut:
    if await UsernameCredential.find_one({"username": payload.username}):
        raise HTTPException(status.HTTP_409_CONFLICT, "That username is already taken.")
    officer = SericultureOfficer(name=payload.name, taluk_cluster=payload.taluk_cluster)
    await officer.insert()
    credential = UsernameCredential(
        username=payload.username,
        password_hash=hash_password(payload.password),
        role=AccountRole.SERICULTURE_OFFICER,
        profile_id=str(officer.id),
    )
    try:
        await credential.insert()
    except DuplicateKeyError as exc:
        await officer.delete()
        raise HTTPException(status.HTTP_409_CONFLICT, "That username is already taken.") from exc
    return AdminOfficerOut(
        id=str(officer.id),
        name=officer.name,
        username=credential.username,
        taluk_cluster=officer.taluk_cluster,
    )


@router.get("/me")
async def current_profile(session: AuthSession = Depends(get_current_session)) -> dict:
    if session.role == AccountRole.ADMIN:
        return {"role": session.role.value, "profile": {"name": "Administrator"}}
    if session.profile_id is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session has no account profile.")
    profile = await _profile_by_id(session.profile_id, session.role)
    if profile is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account no longer exists.")
    credential = await UsernameCredential.find_one(
        {"role": session.role.value, "profile_id": session.profile_id}
    )
    _, profile_data = _profile_dict(profile, credential.username if credential else None)
    return {"role": session.role.value, "profile": profile_data}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(session: AuthSession = Depends(get_current_session)) -> Response:
    await session.delete()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
