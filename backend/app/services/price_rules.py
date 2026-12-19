"""Pure validation rules for cocoon auction rates (shared by ingestion, admin entry and seeding)."""
from collections.abc import Iterable
from statistics import fmean

from app.constants import (
    ANOMALY_DEVIATION_PCT,
    ANOMALY_MIN_HISTORY,
    MAX_VALID_RATE_INR,
    MIN_VALID_RATE_INR,
)


def validate_rates(min_rate: float, avg_rate: float, max_rate: float) -> list[str]:
    """Return a list of problems (empty list = valid).

    Rules: every rate within Rs 100-1,500/kg, and min <= avg <= max.
    """
    problems: list[str] = []
    for label, value in (("min", min_rate), ("avg", avg_rate), ("max", max_rate)):
        if not (MIN_VALID_RATE_INR <= value <= MAX_VALID_RATE_INR):
            problems.append(
                f"{label} rate {value} is outside the valid range "
                f"{MIN_VALID_RATE_INR:.0f}-{MAX_VALID_RATE_INR:.0f} INR/kg"
            )
    if not (min_rate <= avg_rate <= max_rate):
        problems.append("rates must satisfy min <= avg <= max")
    return problems


def deviation_pct(value: float, baseline: float) -> float:
    """Absolute relative deviation, e.g. 0.30 = 30 % away from the baseline."""
    return abs(value - baseline) / baseline


def is_anomalous(
    avg_rate: float,
    recent_avgs: Iterable[float],
    threshold: float = ANOMALY_DEVIATION_PCT,
    min_points: int = ANOMALY_MIN_HISTORY,
) -> bool:
    """True if avg_rate deviates by more than `threshold` from the mean of `recent_avgs`.

    `recent_avgs` should be the average rates of the previous 7 calendar days for the same
    market + variety. With fewer than `min_points` past auctions we cannot judge, so we return False.
    """
    history = list(recent_avgs)
    if len(history) < min_points:
        return False
    baseline = fmean(history)
    return baseline > 0 and deviation_pct(avg_rate, baseline) > threshold
