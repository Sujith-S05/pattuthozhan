"""Roboflow adapter and deterministic local image-analysis fallback."""
from io import BytesIO
import re
from typing import Any

import httpx
from fastapi import HTTPException, status
from PIL import Image, UnidentifiedImageError

MAX_IMAGE_PIXELS = 25_000_000
DEFECT_LABELS = ("defect", "bad", "stain", "double", "malformed", "damaged", "flimsy", "thin", "melted")
GOOD_LABELS = ("good", "healthy", "normal", "acceptable", "sound", "non_defect", "non-defect")


def validate_image(content: bytes) -> None:
    try:
        with Image.open(BytesIO(content)) as image:
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Image dimensions exceed the 25-megapixel limit.")
            image.verify()
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Upload a valid JPEG, PNG, or WebP image.") from exc


def demo_grade(content: bytes) -> tuple[float, float]:
    """Estimate visible dark/saturated pixel share; this is a demo heuristic, not diagnosis."""
    with Image.open(BytesIO(content)) as source:
        image = source.convert("RGB")
        image.thumbnail((160, 160))
        pixel_data = image.load()
        pixels = (pixel_data[x, y] for y in range(image.height) for x in range(image.width))
        pixel_count = image.width * image.height

    if not pixel_count:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "The image contains no readable pixels.")

    dark_count = 0
    saturated_count = 0
    brightness_sum = 0.0
    for red, green, blue in pixels:
        brightness = (0.299 * red + 0.587 * green + 0.114 * blue) / 255
        saturation = (max(red, green, blue) - min(red, green, blue)) / max(max(red, green, blue), 1)
        brightness_sum += brightness
        dark_count += brightness < 0.22
        saturated_count += saturation > 0.55

    count = pixel_count
    dark_ratio = dark_count / count
    saturated_ratio = saturated_count / count
    mean_brightness = brightness_sum / count
    defect = 5 + 45 * dark_ratio + 15 * saturated_ratio + 25 * max(0, 0.62 - mean_brightness)
    defective_percentage = round(min(80.0, max(2.0, defect)), 1)
    return round(100.0 - defective_percentage, 1), defective_percentage


def parse_roboflow_predictions(payload: dict[str, Any]) -> tuple[float, float, int]:
    predictions = payload.get("predictions")
    if not isinstance(predictions, list) or not predictions:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "The grading model returned no cocoon predictions.")

    good_count = 0
    defect_count = 0
    for prediction in predictions:
        label = prediction.get("class") if isinstance(prediction, dict) else None
        if not isinstance(label, str) or not label.strip():
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, "The grading model returned a prediction without a class label.")
        normalized = re.sub(r"[\s-]+", "_", label.strip().lower())
        if any(token in normalized for token in GOOD_LABELS):
            good_count += 1
        elif any(token in normalized for token in DEFECT_LABELS):
            defect_count += 1
        else:
            raise HTTPException(
                status.HTTP_502_BAD_GATEWAY,
                f"Unsupported grading class '{label}'. Configure model classes using good/healthy or defect labels.",
            )

    total = good_count + defect_count
    good_percentage = round(good_count / total * 100, 1)
    return good_percentage, round(100.0 - good_percentage, 1), total


async def roboflow_grade(content: bytes, filename: str, content_type: str, api_key: str, model_id: str) -> tuple[float, float, int]:
    if not model_id.strip():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "ROBOFLOW_MODEL_ID is required when ROBOFLOW_API_KEY is configured.")
    url = f"https://serverless.roboflow.com/{model_id.strip()}"
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                url,
                params={"api_key": api_key},
                files={"file": (filename, content, content_type)},
            )
            response.raise_for_status()
            payload = response.json()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"Roboflow returned HTTP {exc.response.status_code}.") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not reach the Roboflow grading service.") from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Roboflow returned invalid JSON.") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Roboflow returned an unexpected response.")
    return parse_roboflow_predictions(payload)
