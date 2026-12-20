"""Pure hourly weather rules and deduplicated alert persistence."""
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from pymongo import UpdateOne

from app.config import get_settings
from app.db import get_client
from app.models import Alert, Farmer, WeatherCache
from app.models.common import AlertSeverity, AlertType, BatchStatus
from app.services.schedule import stage_for_day

IST = ZoneInfo("Asia/Kolkata")

_ALERT_TEXT = {
    AlertType.CHAWKI_LOW_TEMP: ("Chawki temperature is low", "சாக்கி புழுக்களுக்கு வெப்பம் குறைவு", "Increase room warmth and check ventilation.", "அறையின் வெப்பத்தை உயர்த்தி காற்றோட்டத்தைச் சரிபார்க்கவும்."),
    AlertType.CHAWKI_LOW_HUMIDITY: ("Chawki humidity is low", "சாக்கி புழுக்களுக்கு ஈரப்பதம் குறைவு", "Raise rearing-room humidity and avoid dry airflow.", "வளர்ப்பு அறையின் ஈரப்பதத்தை உயர்த்தி உலர் காற்றைத் தவிர்க்கவும்."),
    AlertType.HEATWAVE_SHIELD: ("Heat stress risk", "வெப்ப அழுத்த அபாயம்", "Use shade and improve ventilation during the hot hours.", "வெப்ப நேரங்களில் நிழல் மற்றும் காற்றோட்டத்தை அதிகரிக்கவும்."),
    AlertType.MUSCARDINE_FUNGAL_RISK: ("Fungal disease risk", "பூஞ்சை நோய் அபாயம்", "Keep beds dry, improve ventilation and avoid excess moisture.", "படுக்கைகளை உலர வைத்துக் காற்றோட்டத்தை மேம்படுத்தவும்."),
    AlertType.COCOON_QUALITY_RISK: ("Spinning-room conditions may affect cocoon quality", "கூடு தரம் பாதிக்கப்படலாம்", "Keep the mountages dry and protect them from heat.", "மவுண்டேஜ்களை உலர வைத்து வெப்பத்திலிருந்து பாதுகாக்கவும்."),
}


def _hour_datetime(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _has_consecutive(hours: list[dict], predicate, count: int) -> bool:
    streak = 0
    previous: datetime | None = None
    for hour in hours:
        timestamp = _hour_datetime(hour["time"])
        if predicate(hour) and (previous is None or timestamp - previous == timedelta(hours=1)):
            streak += 1
        elif predicate(hour):
            streak = 1
        else:
            streak = 0
        if streak >= count:
            return True
        previous = timestamp
    return False


def evaluate_weather_alerts(hourly: list[dict], stage_code: str) -> set[AlertType]:
    """Return alert types justified by the supplied forecast hours and crop stage."""
    alerts: set[AlertType] = set()
    if stage_code in {"INSTAR_1", "INSTAR_2"}:
        if any(hour.get("temperature_c") is not None and hour["temperature_c"] < 23 for hour in hourly):
            alerts.add(AlertType.CHAWKI_LOW_TEMP)
        if any(hour.get("relative_humidity_pct") is not None and hour["relative_humidity_pct"] < 70 for hour in hourly):
            alerts.add(AlertType.CHAWKI_LOW_HUMIDITY)
    if stage_code in {"INSTAR_3", "INSTAR_4", "INSTAR_5"}:
        daytime = [hour for hour in hourly if hour.get("is_day") is True]
        if _has_consecutive(
            daytime,
            lambda hour: hour.get("temperature_c") is not None and hour["temperature_c"] > 31,
            3,
        ):
            alerts.add(AlertType.HEATWAVE_SHIELD)
    if _has_consecutive(
        hourly,
        lambda hour: hour.get("relative_humidity_pct") is not None
        and hour["relative_humidity_pct"] > 85
        and hour.get("precipitation_probability_pct") is not None
        and hour["precipitation_probability_pct"] >= 50,
        6,
    ):
        alerts.add(AlertType.MUSCARDINE_FUNGAL_RISK)
    if stage_code == "SPINNING" and any(
        (hour.get("relative_humidity_pct") is not None and hour["relative_humidity_pct"] > 80)
        or (hour.get("temperature_c") is not None and hour["temperature_c"] > 35)
        for hour in hourly
    ):
        alerts.add(AlertType.COCOON_QUALITY_RISK)
    return alerts


async def generate_cluster_alerts(cache: WeatherCache) -> int:
    """Evaluate every active batch in this cluster, upserting alerts idempotently."""
    farmers = await Farmer.find(
        {"taluk_cluster": cache.cluster_code, "active_batches.status": {"$in": [BatchStatus.ACTIVE.value, BatchStatus.SPINNING.value]}}
    ).to_list()
    grouped: dict[date, list[dict]] = defaultdict(list)
    for forecast in cache.hourly:
        local_time = _hour_datetime(forecast.time).astimezone(IST)
        grouped[local_time.date()].append(
            {
                "time": forecast.time,
                "temperature_c": forecast.temperature_c,
                "relative_humidity_pct": forecast.relative_humidity_pct,
                "precipitation_probability_pct": forecast.precipitation_probability_pct,
                "is_day": forecast.is_day,
            }
        )

    operations: list[UpdateOne] = []
    for farmer in farmers:
        for batch in farmer.active_batches:
            if batch.status not in {BatchStatus.ACTIVE, BatchStatus.SPINNING}:
                continue
            for forecast_date, hours in grouped.items():
                days_from_arrival = (forecast_date - date.fromisoformat(batch.chawki_arrival_date)).days
                stage = stage_for_day(days_from_arrival + 1)["code"]
                if stage in {"PRE_ARRIVAL", "PAST_CYCLE", "HARVEST"}:
                    continue
                for alert_type in evaluate_weather_alerts(hours, stage):
                    title_en, title_ta, message_en, message_ta = _ALERT_TEXT[alert_type]
                    alert = Alert(
                        farmer_id=farmer.id,
                        batch_id=batch.batch_id,
                        alert_type=alert_type,
                        target_date=forecast_date.isoformat(),
                        severity=AlertSeverity.CRITICAL if alert_type in {AlertType.HEATWAVE_SHIELD, AlertType.MUSCARDINE_FUNGAL_RISK} else AlertSeverity.WARNING,
                        stage=stage,
                        title_en=title_en,
                        title_ta=title_ta,
                        message_en=message_en,
                        message_ta=message_ta,
                        data={"cluster_code": cache.cluster_code},
                    )
                    operations.append(
                        UpdateOne(
                            {
                                "farmer_id": farmer.id,
                                "batch_id": batch.batch_id,
                                "alert_type": alert_type.value,
                                "target_date": forecast_date.isoformat(),
                            },
                            {"$setOnInsert": alert.model_dump(exclude={"id", "revision_id"})},
                            upsert=True,
                        )
                    )
    if not operations:
        return 0
    collection = get_client().get_default_database(default=get_settings().mongodb_db_name)["alerts"]
    result = await collection.bulk_write(operations, ordered=False)
    return result.upserted_count
