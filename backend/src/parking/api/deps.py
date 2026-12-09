"""Shared dependencies. Overridable in tests via app.dependency_overrides."""

from functools import lru_cache

from parking.extraction.base import SignExtractor
from parking.extraction.fixture import FixtureExtractor
from parking.settings import get_settings
from parking.storage import LocalPhotoStore, PhotoStore


@lru_cache
def get_photo_store() -> PhotoStore:
    return LocalPhotoStore(get_settings().photo_dir)


@lru_cache
def get_extractor() -> SignExtractor:
    s = get_settings()
    match s.extractor:
        case "fixture":
            return FixtureExtractor.from_directories(s.sign_cases_dir, s.fixture_photos_dir)
