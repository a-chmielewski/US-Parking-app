"""Assemble the user-facing Decision: plain-language explanation, next actions, confidence, coverage."""

from __future__ import annotations

import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

from parking.domain.common import Money, ParkingStatus, PaymentStatus
from parking.domain.decision import (
    AnswerMode,
    ConfidenceCategory,
    CoverageAssessment,
    Decision,
    EvidenceSummary,
    MissingContext,
    MissingContextKind,
    NextAction,
    NextActionType,
)
from parking.domain.evidence import Applicability, Evidence
from parking.domain.request import CheckRequest
from parking.engine import ENGINE_VERSION, Evaluation

_ACTION_FOR_MISSING: dict[MissingContextKind, tuple[NextActionType, str]] = {
    MissingContextKind.CURB_SIDE: (
        NextActionType.ANSWER_QUESTION,
        "Facing the sign, is your vehicle to the left or right of the pole?",
    ),
    MissingContextKind.ADJACENT_SIGNS: (
        NextActionType.TAKE_PHOTO,
        "Photograph the whole sign pole from top to bottom, and check for other signs along the block.",
    ),
    MissingContextKind.UNREADABLE_SIGN: (
        NextActionType.TAKE_PHOTO,
        "Retake the photo closer and straight on, avoiding glare.",
    ),
    MissingContextKind.HOLIDAY_CALENDAR: (
        NextActionType.CHECK_CONDITION,
        "This sign exempts holidays. Check whether today is a local holiday.",
    ),
    MissingContextKind.INCOMPLETE_EVIDENCE: (
        NextActionType.ANSWER_QUESTION,
        "Is this the only sign that governs your space?",
    ),
    MissingContextKind.CONFLICT: (
        NextActionType.CHECK_CONDITION,
        "The price is unclear. Check the rate shown on the meter or pay station.",
    ),
    MissingContextKind.SOURCE_UNAVAILABLE: (
        NextActionType.TAKE_PHOTO,
        "Take a photo of the parking sign for your space.",
    ),
}


def _clock(dt: datetime, tz: ZoneInfo, with_day: bool) -> str:
    local = dt.astimezone(tz)
    h = local.hour % 12 or 12
    text = f"{h}:{local.minute:02d} {'AM' if local.hour < 12 else 'PM'}"
    return f"{local:%a} {text}" if with_day else text


def _money(m: Money) -> str:
    return f"${m.amount_cents / 100:.2f}"


def _explain(ev: Evaluation, tz: ZoneInfo) -> str:
    multi_day = ev.evaluated_interval.start.astimezone(tz).date() != ev.evaluated_interval.end.astimezone(tz).date()

    def t(dt: datetime) -> str:
        return _clock(dt, tz, multi_day)

    parts: list[str] = []
    if ev.parking_status is ParkingStatus.PROHIBITED:
        parts.append("Parking is not permitted here at your arrival time.")
    match ev.payment_status:
        case PaymentStatus.REQUIRED:
            ranges: list[list[datetime]] = []
            for s in ev.segments:
                if s.payment_status is PaymentStatus.REQUIRED:
                    if ranges and ranges[-1][1] == s.interval.start:
                        ranges[-1][1] = s.interval.end
                    else:
                        ranges.append([s.interval.start, s.interval.end])
            when = ", ".join(f"{t(a)}–{t(b)}" for a, b in ranges)
            price = f" Estimated cost: {_money(ev.total_price)}." if ev.total_price else ""
            parts.append(f"Payment is required during your stay ({when}).{price}")
        case PaymentStatus.NOT_REQUIRED:
            parts.append("No payment is required for your stay according to the sign you photographed.")
        case PaymentStatus.CONDITIONAL:
            parts.append("Payment may be required, depending on an exemption we could not confirm.")
        case PaymentStatus.UNKNOWN:
            parts.append("We can't confirm whether payment is required.")
        case PaymentStatus.NOT_APPLICABLE:
            pass

    if ev.parking_status is ParkingStatus.ALLOWED:
        parts.append("Parking is permitted for your whole requested stay.")
    elif ev.parking_status is ParkingStatus.CONDITIONAL and ev.must_leave_by is None:
        parts.append("Parking is permitted only if a condition we could not confirm is met.")
    elif ev.parking_status is ParkingStatus.UNKNOWN:
        parts.append("We can't confirm that parking is permitted; other signs or rules may apply.")
    if ev.must_leave_by is not None and ev.parking_status is not ParkingStatus.PROHIBITED:
        parts.append(f"You must move the vehicle by {t(ev.must_leave_by)}.")
    if ev.conflicts:
        parts.append("Sources disagree on the price, so no price is shown.")
    return " ".join(parts)


def _explain_insufficient(evidence: list[Evidence]) -> str:
    if evidence:
        return (
            "We found a parking sign but couldn't read the parts needed to answer (such as the hours), "
            "so we can't tell whether you may park or must pay."
        )
    return (
        "We couldn't find a readable parking sign, so we can't tell whether you may park or must pay. "
        "A photo without a sign is not evidence that parking is free."
    )


def _confidence(
    mode: AnswerMode, ev: Evaluation, missing: list[MissingContext]
) -> tuple[ConfidenceCategory, list[str]]:
    if mode is AnswerMode.INSUFFICIENT_EVIDENCE:
        return ConfidenceCategory.NONE, ["No readable parking rules were found."]
    blocking = [m for m in missing if m.could_change_outcome]
    if ev.evidence_sufficient and not blocking:
        return ConfidenceCategory.MEDIUM, [
            "Complete, legible sign stack confirmed as the only sign for this space.",
            "Photo-only: not cross-checked against official data or temporary notices.",
        ]
    return ConfidenceCategory.LOW, [f"Unresolved: {m.detail}" for m in blocking] or ["Photo-only evidence."]


def _actions(ev: Evaluation, missing: list[MissingContext], tz: ZoneInfo, req: CheckRequest) -> list[NextAction]:
    actions: list[NextAction] = []
    if ev.parking_status is ParkingStatus.PROHIBITED:
        actions.append(NextAction(action=NextActionType.MOVE_BY, prompt="Don't park here.", deadline=req.stay.start))
    elif ev.must_leave_by is not None:
        actions.append(
            NextAction(
                action=NextActionType.MOVE_BY,
                prompt=f"Move your vehicle by {_clock(ev.must_leave_by, tz, True)}.",
                deadline=ev.must_leave_by,
            )
        )
    if ev.payment_status is PaymentStatus.REQUIRED:
        actions.append(
            NextAction(
                action=NextActionType.PAY,
                prompt="Pay at the meter or pay station, or with the payment method posted on the sign.",
            )
        )
    seen: set[str] = set()
    for m in missing:
        if m.kind is MissingContextKind.ELIGIBILITY:
            act = (NextActionType.ANSWER_QUESTION, f"Please confirm: {m.detail}")
        elif m.kind is MissingContextKind.INCOMPLETE_EVIDENCE and (
            req.user_confirms_only_signs or all(not s.rule_ids for s in ev.segments)
        ):
            continue
        elif m.kind in _ACTION_FOR_MISSING:
            act = _ACTION_FOR_MISSING[m.kind]
        else:
            continue
        if act[1] not in seen:
            seen.add(act[1])
            actions.append(NextAction(action=act[0], prompt=act[1]))
    return actions or [NextAction(action=NextActionType.NONE, prompt="Nothing else needed.")]


def build_decision(
    req: CheckRequest,
    ev: Evaluation,
    evidence: list[Evidence],
    missing: list[MissingContext],
    *,
    rules_extracted: int,
    simulated: bool,
    evaluated_at: datetime,
) -> Decision:
    tz = ZoneInfo(req.stay.time_zone)
    mode = AnswerMode.SIGN_BASED if rules_extracted else AnswerMode.INSUFFICIENT_EVIDENCE
    confidence, reasons = _confidence(mode, ev, missing)
    if simulated:
        reasons = ["Simulated: sign reading came from offline fixtures, not a model.", *reasons]

    summaries = [
        EvidenceSummary(
            evidence_id=e.evidence_id,
            source_id=e.source_id,
            label=f"Photo {e.raw_reference}, {e.extraction.region_hint}" if e.extraction else e.source_id,
            observed_text=e.raw_text,
        )
        for e in evidence
        if e.applicability is not Applicability.DOES_NOT_APPLY
    ]

    explanation = _explain(ev, tz) if mode is AnswerMode.SIGN_BASED else _explain_insufficient(evidence)
    if simulated:
        explanation = "[Simulated] " + explanation

    return Decision(
        decision_id=str(uuid.uuid4()),
        evaluated_at=evaluated_at,
        simulated=simulated,
        evaluated_interval=req.stay,
        assumptions=req.vehicle,
        parking_status=ev.parking_status,
        payment_status=ev.payment_status,
        segments=ev.segments,
        total_price=ev.total_price,
        max_stay_minutes=ev.max_stay_minutes,
        must_leave_by=ev.must_leave_by,
        recheck_at=ev.recheck_at,
        answer_mode=mode,
        confidence=confidence,
        confidence_reasons=reasons,
        explanation=explanation,
        evidence=summaries,
        conflicts=ev.conflicts,
        missing_context=missing,
        next_actions=_actions(ev, missing, tz, req),
        coverage=CoverageAssessment(
            sources_checked=["user_photo"] if req.photos else [],
            sources_unavailable=["official/municipal data (not integrated until M4)"],
            known_omissions=["temporary notices", "holiday calendars", "signs not in the photo"],
            basis=f"{mode.value}: {rules_extracted} rule(s) read from {len(req.photos)} photo(s).",
        ),
        rules_version=ENGINE_VERSION,
    )
