"""Parking-check endpoints: run the photo → extraction → rule-engine pipeline.

Decisions are kept in memory for now (lost on restart); persistence comes with the hosted POC (M5).
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import Field

from parking.api.deps import get_extractor, get_photo_store
from parking.domain import CheckRequest, Decision
from parking.domain.common import DomainModel
from parking.extraction.base import SignExtractor
from parking.pipeline import run_check
from parking.storage import PhotoStore

router = APIRouter(prefix="/v1/checks", tags=["checks"])

_decisions: dict[str, Decision] = {}
_idempotency: dict[str, tuple[CheckRequest, str]] = {}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_check(
    req: CheckRequest,
    store: Annotated[PhotoStore, Depends(get_photo_store)],
    extractor: Annotated[SignExtractor, Depends(get_extractor)],
    idempotency_key: Annotated[str | None, Header(max_length=128)] = None,
) -> Decision:
    """Evaluate a parking situation.

    Send an `Idempotency-Key` header so mobile retries don't duplicate work.
    """
    if idempotency_key is not None and idempotency_key in _idempotency:
        prior_req, decision_id = _idempotency[idempotency_key]
        if prior_req != req:
            raise HTTPException(status.HTTP_409_CONFLICT, "Idempotency-Key reused with a different request")
        return _decisions[decision_id]

    decision = run_check(req, store, extractor)
    _decisions[decision.decision_id] = decision
    if idempotency_key is not None:
        _idempotency[idempotency_key] = (req, decision.decision_id)
    return decision


@router.get("/{decision_id}")
def get_check(decision_id: str) -> Decision:
    decision = _decisions.get(decision_id)
    if decision is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "decision not found")
    return decision


class FeedbackVerdict(StrEnum):
    CORRECT = "correct"
    WRONG_PARKING_STATUS = "wrong_parking_status"
    WRONG_PAYMENT_STATUS = "wrong_payment_status"
    WRONG_LOCATION = "wrong_location"
    WRONG_PRICE_OR_TIME = "wrong_price_or_time"
    OTHER = "other"


class Feedback(DomainModel):
    verdict: FeedbackVerdict
    comment: str | None = Field(default=None, max_length=1000)
    received_ticket: bool | None = None


@router.post("/{decision_id}/feedback", status_code=status.HTTP_202_ACCEPTED)
def submit_feedback(decision_id: str, feedback: Feedback) -> dict[str, str]:
    if decision_id not in _decisions:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "decision not found")
    # Accepted but not persisted yet. Persist to feedback/evaluation tables in M5.
    return {"status": "accepted"}
