"""Shared enums and annotated types used by every Beanie document and API schema.

Conventions
-----------
* Calendar dates (auction_date, target_date, chawki_arrival_date ...) are stored as
  ISO strings "YYYY-MM-DD". They sort correctly, index well and avoid BSON date/time-zone surprises.
* Instants (created_at, expires_at, pesticide_lockout_until ...) are timezone-aware UTC datetimes.
  A naive datetime in a request body is interpreted as UTC, so clients should send "...Z" or "+05:30".
"""
import re
from datetime import date, datetime
from enum import StrEnum
from typing import Annotated
from uuid import uuid4

from pydantic import AfterValidator, BeforeValidator, StringConstraints

from app.utils.time import ensure_utc


# --------------------------------------------------------------------------- enums
class Language(StrEnum):
    TA = "ta"
    EN = "en"


class SericultureCategory(StrEnum):
    MULBERRY = "MULBERRY"
    ERI = "ERI"


class Purpose(StrEnum):
    REELING_COCOON = "REELING_COCOON"
    SEED_COCOON = "SEED_COCOON"
    BOTH = "BOTH"


class SocialCategory(StrEnum):
    """Used only for subsidy patterns. GENERAL covers OC/BC/MBC (the 'General' pattern)."""

    GENERAL = "GENERAL"
    SC = "SC"
    ST = "ST"


class ShedStatus(StrEnum):
    NONE = "NONE"
    UNDER_CONSTRUCTION = "UNDER_CONSTRUCTION"
    EXISTING = "EXISTING"


class Irrigation(StrEnum):
    IRRIGATED = "IRRIGATED"
    RAINFED = "RAINFED"


class MulberryVariety(StrEnum):
    V1 = "V1"
    MR2 = "MR2"
    G2 = "G2"
    G4 = "G4"
    S36 = "S36"


class RearingType(StrEnum):
    SHOOT = "SHOOT"
    TRAY = "TRAY"


class SilkwormVariety(StrEnum):
    BIVOLTINE_CSR = "BIVOLTINE_CSR"
    CROSS_BREED = "CROSS_BREED"


class BatchStatus(StrEnum):
    ACTIVE = "ACTIVE"
    SPINNING = "SPINNING"
    HARVESTED = "HARVESTED"
    FAILED = "FAILED"


class SourceTier(StrEnum):
    SCRAPER = "SCRAPER"
    PDF_OCR = "PDF_OCR"
    ADMIN_MANUAL = "ADMIN_MANUAL"


class AlertType(StrEnum):
    CHAWKI_LOW_TEMP = "CHAWKI_LOW_TEMP"
    CHAWKI_LOW_HUMIDITY = "CHAWKI_LOW_HUMIDITY"
    HEATWAVE_SHIELD = "HEATWAVE_SHIELD"
    MUSCARDINE_FUNGAL_RISK = "MUSCARDINE_FUNGAL_RISK"
    COCOON_QUALITY_RISK = "COCOON_QUALITY_RISK"
    MOULTING_REMINDER = "MOULTING_REMINDER"
    DISINFECTION_REMINDER = "DISINFECTION_REMINDER"
    PESTICIDE_LOCKOUT = "PESTICIDE_LOCKOUT"
    HARVEST_READY = "HARVEST_READY"


class AlertSeverity(StrEnum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class VehicleType(StrEnum):
    MINI_TRUCK = "MINI_TRUCK"
    TEMPO = "TEMPO"
    PICKUP = "PICKUP"
    CAR = "CAR"


class TransportStatus(StrEnum):
    OPEN = "OPEN"
    FULL = "FULL"
    DEPARTED = "DEPARTED"
    CANCELLED = "CANCELLED"


# --------------------------------------------------------------------------- validators
def _validate_iso_date(value: str) -> str:
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("must be a real calendar date in YYYY-MM-DD format") from exc
    return value


def normalise_phone(value: object) -> str:
    """Normalise an Indian mobile number to 10 digits ('+91 98765-43210' -> '9876543210')."""
    if not isinstance(value, str):
        raise ValueError("phone must be a string")
    digits = re.sub(r"[\s\-()]", "", value)
    if digits.startswith("+91"):
        digits = digits[3:]
    elif digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    elif digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    if not re.fullmatch(r"[6-9]\d{9}", digits):
        raise ValueError("must be a valid 10-digit Indian mobile number")
    return digits


def _clean_reg_no(value: object) -> object:
    return value.strip().upper() if isinstance(value, str) else value


IsoDate = Annotated[
    str,
    StringConstraints(pattern=r"^\d{4}-\d{2}-\d{2}$"),
    AfterValidator(_validate_iso_date),
]
UtcDatetime = Annotated[datetime, AfterValidator(ensure_utc)]
PhoneStr = Annotated[str, BeforeValidator(normalise_phone)]
# Seed Act registration number, e.g. TN/01/RSP/26025/00006
SeedActRegNo = Annotated[
    str,
    BeforeValidator(_clean_reg_no),
    StringConstraints(pattern=r"^TN/\d{2}/[A-Z]{2,5}/\d{5}/\d{5}$"),
]


def new_id(prefix: str) -> str:
    """Short readable id for embedded sub-documents, e.g. 'plt_3fa91c0b2d'."""
    return f"{prefix}_{uuid4().hex[:10]}"
