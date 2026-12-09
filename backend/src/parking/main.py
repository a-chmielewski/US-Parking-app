"""FastAPI application entry point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from parking.api.checks import router as checks_router
from parking.api.photos import router as photos_router
from parking.settings import get_settings

app = FastAPI(
    title="U.S. Parking Assistant API",
    version="0.1.0",
    description=(
        "Determines, separately, whether parking is permitted and whether payment is required "
        "for a requested stay, with evidence and explicit uncertainty."
    ),
)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=get_settings().cors_origin_regex,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Idempotency-Key"],
)
app.include_router(photos_router)
app.include_router(checks_router)


@app.get("/healthz", tags=["ops"])
def healthz() -> dict[str, str]:
    return {"status": "ok"}
