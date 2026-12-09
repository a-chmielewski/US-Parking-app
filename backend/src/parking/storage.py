"""Photo storage behind a small interface (local disk now; Supabase Storage / GCS later).

Only references and metadata belong in the database; image bytes stay here. Never log image bytes.
TODO before inviting testers: strip EXIF GPS/device metadata, define retention and deletion.
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from parking.extraction.fixture import sha256_hex

ALLOWED_MEDIA_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/heic": ".heic",
}
_ID = re.compile(r"^[0-9a-f]{32}$")


@dataclass(frozen=True, slots=True)
class StoredPhoto:
    photo_id: str
    media_type: str
    size_bytes: int
    sha256: str
    stored_at: datetime


class PhotoStore(Protocol):
    def put(self, data: bytes, media_type: str) -> StoredPhoto: ...
    def get(self, photo_id: str) -> tuple[StoredPhoto, bytes] | None: ...


class LocalPhotoStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        root.mkdir(parents=True, exist_ok=True)

    def put(self, data: bytes, media_type: str) -> StoredPhoto:
        if media_type not in ALLOWED_MEDIA_TYPES:
            raise ValueError(f"unsupported media type {media_type!r}")
        meta = StoredPhoto(
            photo_id=uuid.uuid4().hex,
            media_type=media_type,
            size_bytes=len(data),
            sha256=sha256_hex(data),
            stored_at=datetime.now(UTC),
        )
        (self.root / f"{meta.photo_id}{ALLOWED_MEDIA_TYPES[media_type]}").write_bytes(data)
        (self.root / f"{meta.photo_id}.json").write_text(
            json.dumps({**asdict(meta), "stored_at": meta.stored_at.isoformat()}), encoding="utf-8"
        )
        return meta

    def get(self, photo_id: str) -> tuple[StoredPhoto, bytes] | None:
        if not _ID.match(photo_id):
            return None
        meta_path = self.root / f"{photo_id}.json"
        if not meta_path.is_file():
            return None
        raw = json.loads(meta_path.read_text(encoding="utf-8"))
        meta = StoredPhoto(**{**raw, "stored_at": datetime.fromisoformat(raw["stored_at"])})
        return meta, (self.root / f"{photo_id}{ALLOWED_MEDIA_TYPES[meta.media_type]}").read_bytes()
