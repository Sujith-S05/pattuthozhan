"""Opaque bearer-session authentication and role dependencies."""
import hashlib
import hmac
import secrets
from collections.abc import Callable

from fastapi import Depends, Header, HTTPException, Request, status

from app.config import get_settings
from app.models.auth import AccountRole, AuthSession
from app.utils.time import utcnow

PASSWORD_HASH_ITERATIONS = 310_000


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_HASH_ITERATIONS
    )
    return f"pbkdf2_sha256${PASSWORD_HASH_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded_hash: str) -> bool:
    try:
        algorithm, iteration_text, salt_hex, digest_hex = encoded_hash.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iteration_text)
        if iterations < 100_000 or iterations > 1_000_000:
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except (ValueError, TypeError):
        return False
    supplied = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iterations
    )
    return hmac.compare_digest(expected, supplied)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


async def session_from_token(token: str) -> AuthSession:
    session = await AuthSession.find_one(
        {"token_hash": hash_token(token), "expires_at": {"$gt": utcnow()}}
    )
    if session is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired. Sign in again.")
    return session


async def get_current_session(
    authorization: str = Header(default="", alias="Authorization"),
) -> AuthSession:
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in to continue.")
    return await session_from_token(token.strip())


def require_roles(*roles: AccountRole) -> Callable:
    async def dependency(session: AuthSession = Depends(get_current_session)) -> AuthSession:
        if session.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "This account does not have permission for this action.")
        return session

    return dependency


async def require_farmer_owner(
    request: Request,
    session: AuthSession = Depends(get_current_session),
) -> AuthSession:
    if session.role == AccountRole.ADMIN:
        return session
    if session.role != AccountRole.FARMER:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "A farmer account is required.")
    path_farmer_id = request.path_params.get("farmer_id")
    if not path_farmer_id or str(session.profile_id) != str(path_farmer_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only access your own farmer passbook.")
    return session


async def require_admin_key(
    x_admin_api_key: str = Header(default="", alias="X-Admin-API-Key"),
    authorization: str = Header(default="", alias="Authorization"),
) -> None:
    configured = get_settings().admin_api_key
    if configured and hmac.compare_digest(x_admin_api_key, configured):
        return
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() == "bearer" and token.strip():
        session = await session_from_token(token.strip())
        if session.role == AccountRole.ADMIN:
            return
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "A valid admin session is required.")
