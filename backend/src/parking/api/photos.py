"""Photo upload. Upload first, then reference the returned photo_id in POST /v1/checks."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status

from parking.api.deps import get_photo_store
from parking.domain.common import DomainModel
from parking.settings import get_settings
from parking.storage import ALLOWED_MEDIA_TYPES, PhotoStore

router = APIRouter(prefix="/v1/photos", tags=["photos"])


class PhotoUploaded(DomainModel):
    photo_id: str
    media_type: str
    size_bytes: int
    stored_at: datetime


@router.post("", status_code=status.HTTP_201_CREATED)
async def upload_photo(file: UploadFile, store: Annotated[PhotoStore, Depends(get_photo_store)]) -> PhotoUploaded:
    if file.content_type not in ALLOWED_MEDIA_TYPES:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, f"allowed types: {sorted(ALLOWED_MEDIA_TYPES)}")
    limit = get_settings().max_photo_bytes
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"max {limit} bytes")
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "empty file")
    meta = store.put(data, file.content_type)
    return PhotoUploaded(
        photo_id=meta.photo_id,
        media_type=meta.media_type,
        size_bytes=meta.size_bytes,
        stored_at=meta.stored_at,
    )
