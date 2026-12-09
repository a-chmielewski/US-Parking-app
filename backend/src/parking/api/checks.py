"""Parking-check endpoints. M0: returns a clearly simulated, conservative `unknown` decision.

The real pipeline (extraction → matching → rule evaluation) replaces `_mock_decision` in later milestones.
Storage is in-memory for M0; it is lost on restart.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, status
from pydantic import Field

from parking.domain import (
    AnswerMode,
    CheckRequest,
    ConfidenceCategory,
    CoverageAssessment,
    Decision,
    MissingContext,
    MissingContextKind,
    NextAction,
    NextActionType,
    ParkingStatus,
    PaymentStatus,
)
from parking.domain.common import DomainModel

router = APIRouter(prefix="/v1/checks", tags=["checks"])

_decisions: dict[str, Decision] = {}
_idempotency: dict[str, tuple[CheckRequest, str]] = {}


def _mock_decision(req: CheckRequest) -> Decision:
    """Safe placeholder: never claims parking is free or permitted."""
    return Decision(
        decision_id=str(uuid.uuid4()),
        evaluated_at=datetime.now(UTC),
        simulated=True,
        evaluated_interval=req.stay,
        assumptions=req.vehicle,
        parking_status=ParkingStatus.UNKNOWN,
        payment_status=PaymentStatus.UNKNOWN,
        answer_mode=AnswerMode.INSUFFICIENT_EVIDENCE,
        confidence=ConfidenceCategory.NONE,
        confidence_reasons=["Simulated response: no extraction or rule evaluation is implemented yet."],
        explanation=(
            "This is a simulated result. The app cannot yet determine whether you may park or must pay."
        ),
        missing_context=[
            MissingContext(
                kind=MissingContextKind.SOURCE_UNAVAILABLE,
                detail="Sign extraction and data sources are not implemented (milestone M0).",
            )
        ],
        next_actions=[
            NextAction(
                action=NextActionType.CHECK_CONDITION,
                prompt="Read the posted signs yourself; this result is not real.",
            )
        ],
        coverage=CoverageAssessment(basis="M0 mock: no sources checked."),
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_check(
    req: CheckRequest,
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

    decision = _mock_decision(req)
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
    # M0: accepted but not persisted. Persist to feedback/evaluation tables in M5.
    return {"status": "accepted"}
