from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from parking.api.deps import get_extractor, get_photo_store
from parking.extraction.fixture import FixtureExtractor
from parking.extraction.sign_cases import load_sign_cases
from parking.main import app
from parking.storage import LocalPhotoStore

REPO = Path(__file__).resolve().parents[2]
SIGN_CASES = {c["id"]: c for c in load_sign_cases(REPO / "fixtures" / "signs")}


@pytest.fixture
def extractor() -> FixtureExtractor:
    return FixtureExtractor()


@pytest.fixture
def client(tmp_path, extractor):
    store = LocalPhotoStore(tmp_path / "photos")
    app.dependency_overrides[get_photo_store] = lambda: store
    app.dependency_overrides[get_extractor] = lambda: extractor
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
