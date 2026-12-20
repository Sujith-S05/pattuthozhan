"""Application settings, read from environment variables and an optional .env file."""
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Every field can be supplied as an environment variable (names are case-insensitive)."""

    model_config = SettingsConfigDict(
        # Later files override earlier ones; real environment variables override both.
        env_file=(REPO_ROOT / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",  # the shared .env also holds VITE_* keys for the frontend
    )

    app_env: str = "development"
    log_level: str = "INFO"

    mongodb_uri: str = "mongodb://localhost:27017/pattuthozhan"
    mongodb_db_name: str = "pattuthozhan"  # fallback when the URI has no database name
    mongodb_server_selection_timeout_ms: int = Field(default=5000, ge=500)

    # Comma-separated list. Kept as a plain string so Render/GitHub env UIs stay simple.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    admin_api_key: str = ""
    ors_api_key: str = ""
    roboflow_api_key: str = ""
    roboflow_model_id: str = ""
    tn_seri_price_url: str = "https://tnsericulture.tn.gov.in/cocoonmarket"
    weather_cache_ttl_hours: int = Field(default=12, ge=1, le=72)

    @field_validator("tn_seri_price_url", mode="before")
    @classmethod
    def default_price_bulletin_url(cls, value: str | None) -> str:
        if value is None or not str(value).strip():
            return "https://tnsericulture.tn.gov.in/cocoonmarket"
        return str(value).strip()

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() == "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
