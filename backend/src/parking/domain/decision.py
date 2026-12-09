"""Decision and coverage assessment: the answer returned to the user (product brief §2, tech brief §4)."""

from __future__ import annotations

from enum import StrEnum

from pydantic import AwareDatetime, Field

from parking.domain.common import (
    DomainModel,
    LocalizedInterval,
    Money,
    ParkingStatus,
    PaymentStatus,
    TimeInterval,
)
from parking.domain.place import Place
from parking.domain.request import VehicleProfile


class AnswerMode(StrEnum):
    """Describes evidence coverage — not a legal guarantee or accuracy percentage."""

    LOCATION_BACKED = "location_backed"
    SIGN_BASED = "sign_based"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class ConfidenceCategory(StrEnum):
    """Conservative category with reasons; not a calibrated probability."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


class NextActionType(StrEnum):
    PAY = "pay"
    MOVE_BY = "move_by"
    CONFIRM_LOCATION = "confirm_location"
    TAKE_PHOTO = "take_photo"
    ANSWER_QUESTION = "answer_question"
    CHECK_CONDITION = "check_condition"
    NONE = "none"


class MissingContextKind(StrEnum):
    CURB_SIDE = "curb_side"
    PLACE_MATCH = "place_match"
    UNREADABLE_SIGN = "unreadable_sign"
    ADJACENT_SIGNS = "adjacent_signs"
    PAYMENT_ZONE_ID = "payment_zone_id"
    STAY_DURATION = "stay_duration"
    ELIGIBILITY = "eligibility"
    SOURCE_UNAVAILABLE = "source_unavailable"
    UNSUPPORTED_AREA = "unsupported_area"
    CONFLICT = "conflict"
    INCOMPLETE_EVIDENCE = "incomplete_evidence"
    HOLIDAY_CALENDAR = "holiday_calendar"
    RULE_REFERENCE = "rule_reference"


class MissingContext(DomainModel):
    kind: MissingContextKind
    detail: str
    could_change_outcome: bool = True


class NextAction(DomainModel):
    action: NextActionType
    prompt: str = Field(examples=["Include the bottom sign in the photo."])
    deadline: AwareDatetime | None = None


class Segment(DomainModel):
    """Findings for a sub-interval of the stay during which no known rule changes."""

    interval: TimeInterval
    parking_status: ParkingStatus
    payment_status: PaymentStatus
    price_per_hour: Money | None = None
    rule_ids: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)


class Conflict(DomainModel):
    """A contradiction that was not resolved. Surfaced, never silently decided."""

    evidence_ids: list[str] = Field(min_length=2)
    description: str
    resolution: str | None = Field(default=None, description="Jurisdiction rule applied, if any.")


class CoverageAssessment(DomainModel):
    sources_checked: list[str] = Field(default_factory=list)
    sources_unavailable: list[str] = Field(default_factory=list)
    known_omissions: list[str] = Field(default_factory=list)
    unresolved: list[str] = Field(default_factory=list)
    basis: str = Field(description="Why this answer mode was returned.")


class EvidenceSummary(DomainModel):
    """User-facing pointer into the evidence used."""

    evidence_id: str
    source_id: str
    label: str
    observed_text: str | None = None
    url: str | None = None
    effective_or_retrieved: str | None = None


class Decision(DomainModel):
    decision_id: str
    evaluated_at: AwareDatetime = Field(
        description="'Evaluated as of' — future unannounced changes not covered."
    )
    simulated: bool = Field(default=False, description="True for mock/fixture output. Never shown as real.")

    evaluated_interval: LocalizedInterval
    place: Place | None = None
    assumptions: VehicleProfile

    parking_status: ParkingStatus
    payment_status: PaymentStatus
    segments: list[Segment] = Field(default_factory=list)

    total_price: Money | None = Field(default=None, description="Only if verified tariff supports it.")
    max_stay_minutes: int | None = None
    must_leave_by: AwareDatetime | None = Field(
        default=None, description="Earliest applicable departure deadline."
    )
    recheck_at: AwareDatetime | None = Field(
        default=None, description="Next known rule change or freshness limit."
    )

    answer_mode: AnswerMode
    confidence: ConfidenceCategory
    confidence_reasons: list[str] = Field(default_factory=list)
    explanation: str
    evidence: list[EvidenceSummary] = Field(default_factory=list)
    conflicts: list[Conflict] = Field(default_factory=list)
    missing_context: list[MissingContext] = Field(default_factory=list)
    next_actions: list[NextAction] = Field(default_factory=list)
    coverage: CoverageAssessment

    rules_version: str | None = None
