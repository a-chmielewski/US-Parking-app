"""Runtime configuration from environment variables (prefix PARKING_) or backend/.env."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PARKING_", env_file=".env", extra="ignore")

    photo_dir: Path = _REPO / "backend" / ".data" / "photos"
    max_photo_bytes: int = 10 * 1024 * 1024
    # "fixture": offline ground-truth replay (simulated). Real providers are added as new options.
    extractor: Literal["fixture"] = "fixture"
    sign_cases_dir: Path = _REPO / "fixtures" / "signs"
    fixture_photos_dir: Path = _REPO / "fixtures" / "photos"
    # Browser origins allowed to call the API (Expo web dev server on any local port). Native apps don't need CORS.
    cors_origin_regex: str = r"^http://(localhost|127\.0\.0\.1)(:\d+)?$"


@lru_cache
def get_settings() -> Settings:
    return Settings()
