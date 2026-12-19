"""Crop-day / instar-stage lookups against the 28-day schedule (stdlib only)."""
from datetime import date
from typing import Any, Optional

from app.services.reference_data import load_instar_schedule
from app.utils.time import today_ist

_PRE_ARRIVAL = {
    "code": "PRE_ARRIVAL",
    "name_en": "Not started yet",
    "name_ta": "இன்னும் தொடங்கவில்லை",
}
_PAST_CYCLE = {
    "code": "PAST_CYCLE",
    "name_en": "Past the 28-day cycle",
    "name_ta": "28 நாள் சுழற்சியைக் கடந்துவிட்டது",
}


def total_days() -> int:
    return int(load_instar_schedule()["_meta"]["total_days"])


def crop_day(chawki_arrival_date: str, today: Optional[date] = None) -> int:
    """1 on the arrival date, 2 the next day... Zero or negative means 'not arrived yet'."""
    arrival = date.fromisoformat(chawki_arrival_date)
    return ((today or today_ist()) - arrival).days + 1


def stage_for_day(day: int) -> dict[str, Any]:
    if day < 1:
        return _PRE_ARRIVAL
    for stage in load_instar_schedule()["stages"]:
        if stage["start_day"] <= day <= stage["end_day"]:
            return stage
    return _PAST_CYCLE
