"""MSG91 OTP API client."""
from typing import Any

import httpx
from fastapi import HTTPException, status

from app.config import get_settings


def _configured() -> tuple[str, str, str]:
    settings = get_settings()
    if not settings.msg91_auth_key or not settings.msg91_template_id:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "MSG91_AUTH_KEY and MSG91_TEMPLATE_ID must be configured for SMS OTP.",
        )
    return (
        settings.msg91_auth_key,
        settings.msg91_template_id,
        settings.msg91_api_base_url.rstrip("/"),
    )


def _mobile_param(phone: str) -> str:
    return phone.lstrip("+")


def _is_success(payload: Any) -> bool:
    return isinstance(payload, dict) and str(payload.get("type", "")).lower() == "success"


async def send_otp(phone: str) -> None:
    auth_key, template_id, base_url = _configured()
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                base_url,
                params={
                    "authkey": auth_key,
                    "template_id": template_id,
                    "mobile": _mobile_param(phone),
                    "otp_length": 6,
                    "otp_expiry": 5,
                },
                json={},
            )
            response.raise_for_status()
            payload = response.json()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            f"MSG91 could not send the OTP (HTTP {exc.response.status_code}).",
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not reach the MSG91 OTP service.") from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "MSG91 returned invalid JSON.") from exc

    if not _is_success(payload):
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "MSG91 rejected the OTP request.")


async def verify_otp(phone: str, otp: str) -> bool:
    auth_key, _, base_url = _configured()
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                f"{base_url}/verify",
                params={"authkey": auth_key, "mobile": _mobile_param(phone), "otp": otp},
            )
            response.raise_for_status()
            payload = response.json()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            f"MSG91 could not verify the OTP (HTTP {exc.response.status_code}).",
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not reach the MSG91 OTP service.") from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "MSG91 returned invalid JSON.") from exc

    return _is_success(payload)
