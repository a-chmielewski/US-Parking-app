"""Deterministic rule evaluation over a requested stay.

Pipeline: expand schedules → vehicle binding → apply suspensions → derive time-limit violations →
split the stay at every boundary → per-segment permission/payment → aggregate.

Key guarantees (see CLAUDE.md):
- No rule found never yields allowed/not_required unless the caller asserts `evidence_sufficient=True`.
- A prohibition always wins over payment; payment does not grant permission (payment is not_applicable there).
- Unknown eligibility yields `conditional`, never an exemption.
- Uncertain activity (e.g. missing holiday calendar) assumes the rule is in force and says so.

Documented assumptions to revisit per jurisdiction:
- A time limit counts from max(arrival, start of the limit window) and resets at each separate window.
- Prices are pro-rated per second and rounded to the cent; real meters may bill in increments.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, Field

from parking.domain.common import (
    DomainModel,
    LocalizedInterval,
    Money,
    ParkingStatus,
    PaymentStatus,
    TimeInterval,
    VehicleCategory,
)
from parking.domain.decision import Conflict, MissingContext, MissingContextKind, Segment
from parking.domain.request import VehicleProfile
from parking.domain.rule import Rule, RuleType
from parking.engine.applicability import Binding, rule_binding
from parking.engine.schedule import HolidayCalendars, Span, expand, subtract

_PROHIBITING = frozenset(
    {
        RuleType.PARKING_PROHIBITED,
        RuleType.STOPPING_PROHIBITED,
        RuleType.PERMIT_REQUIRED,
        RuleType.VEHICLE_RESTRICTED,
        RuleType.LOADING_ONLY,
    }
)
_MODIFIERS = frozenset({RuleType.SUSPENSION, RuleType.EXCEPTION})


class Evaluation(DomainModel):
    """Engine output. The Decision layer adds place, evidence summaries, coverage and next actions."""

    evaluated_interval: LocalizedInterval
    evidence_sufficient: bool
    parking_status: ParkingStatus
    payment_status: PaymentStatus
    segments: list[Segment] = Field(min_length=1)
    must_leave_by: AwareDatetime | None = None
    recheck_at: AwareDatetime | None = None
    total_price: Money | None = None
    max_stay_minutes: int | None = None
    conflicts: list[Conflict] = Field(default_factory=list)
    missing_context: list[MissingContext] = Field(default_factory=list)
    summary: list[str] = Field(default_factory=list)


@dataclass(frozen=True, slots=True)
class _Active:
    span: Span
    rule: Rule
    binding: Binding
    kind: Literal["rule", "limit"]


def evaluate(
    rules: Sequence[Rule],
    stay: LocalizedInterval,
    vehicle: VehicleProfile,
    *,
    evidence_sufficient: bool = False,
    holidays: HolidayCalendars | None = None,
) -> Evaluation:
    holidays = holidays or {}
    tz = ZoneInfo(stay.time_zone)
    s0, s1 = stay.start.astimezone(UTC), stay.end.astimezone(UTC)
    missing: list[MissingContext] = []

    ids = [r.rule_id for r in rules]
    if len(ids) != len(set(ids)):
        raise ValueError("rule_id values must be unique")

    # 1. Expand schedules over the stay.
    spans: dict[str, list[Span]] = {}
    for r in rules:
        spans[r.rule_id], uncertain_dates = expand(r.schedule, s0, s1, holidays)
        if uncertain_dates:
            days = ", ".join(d.isoformat() for d in uncertain_dates)
            missing.append(
                MissingContext(
                    kind=MissingContextKind.HOLIDAY_CALENDAR,
                    detail=f"Holiday calendar {r.schedule.holiday_calendar_id!r} unavailable; "
                    f"rule {r.rule_id!r} assumed in force on {days}.",
                )
            )

    # 2. Does each rule bind this vehicle?
    bindings = {r.rule_id: rule_binding(r, vehicle) for r in rules}
    for r in rules:
        b = bindings[r.rule_id]
        if b.binding is Binding.UNKNOWN and r.location_uncertain is None:  # location gaps reported upstream
            missing.append(
                MissingContext(
                    kind=MissingContextKind.ELIGIBILITY, detail=f"Rule {r.rule_id!r}: {'; '.join(b.reasons)}."
                )
            )

    # 3. Suspensions/exceptions remove their targets' active time. Only certain, binding suspensions apply.
    for r in rules:
        if r.rule_type not in _MODIFIERS:
            continue
        binding = bindings[r.rule_id].binding
        holes = [s for s in spans[r.rule_id] if s.certain]
        if binding is not Binding.BINDS or len(holes) != len(spans[r.rule_id]):
            missing.append(
                MissingContext(
                    kind=MissingContextKind.ELIGIBILITY,
                    detail=f"{r.rule_type} {r.rule_id!r} not applied: applicability not established.",
                )
            )
            if binding is not Binding.BINDS:
                continue
        for target in r.target_rule_ids:
            if target not in spans:
                missing.append(
                    MissingContext(
                        kind=MissingContextKind.RULE_REFERENCE,
                        detail=f"{r.rule_id!r} targets unknown rule {target!r}.",
                        could_change_outcome=False,
                    )
                )
                continue
            spans[target] = subtract(spans[target], holes)

    # 4. Active entries, including derived time-limit violations.
    actives: list[_Active] = []
    for r in rules:
        binding = bindings[r.rule_id].binding
        if r.rule_type in _MODIFIERS or binding is Binding.EXEMPT:
            continue
        for sp in spans[r.rule_id]:
            actives.append(_Active(sp, r, binding, "rule"))
            if r.max_stay_minutes is not None:
                deadline = max(s0, sp.start) + timedelta(minutes=r.max_stay_minutes)
                if deadline < sp.end:
                    actives.append(_Active(Span(deadline, sp.end, sp.certain), r, binding, "limit"))

    # 5. Split the stay at every boundary and evaluate each segment.
    points = sorted({s0, s1} | {t for a in actives for t in (a.span.start, a.span.end) if s0 < t < s1})
    segments: list[Segment] = []
    conflicts: dict[frozenset[str], Conflict] = {}
    for a, b in zip(points, points[1:], strict=False):
        here = [x for x in actives if x.span.start <= a and x.span.end >= b]
        segments.append(_evaluate_segment(a, b, tz, here, vehicle, evidence_sufficient, conflicts))

    if not evidence_sufficient and any(
        s.parking_status is ParkingStatus.UNKNOWN or s.payment_status is PaymentStatus.UNKNOWN for s in segments
    ):
        missing.append(
            MissingContext(
                kind=MissingContextKind.INCOMPLETE_EVIDENCE,
                detail="No applicable restriction found for part of the stay, but the evidence is not "
                "established as complete; that is not proof parking is free or permitted.",
            )
        )
    for c in conflicts.values():
        missing.append(MissingContext(kind=MissingContextKind.CONFLICT, detail=c.description))

    return _aggregate(stay, segments, actives, evidence_sufficient, list(conflicts.values()), missing, tz)


def _prohibits(a: _Active, vehicle: VehicleProfile) -> bool:
    if a.kind == "limit":
        return True
    if a.rule.rule_type is RuleType.LOADING_ONLY:
        return vehicle.category is not VehicleCategory.COMMERCIAL
    return a.rule.rule_type in _PROHIBITING


def _describe(a: _Active, vehicle: VehicleProfile) -> str:
    r = a.rule
    if a.kind == "limit":
        text = f"{r.max_stay_minutes}-minute limit exceeded ({r.rule_id})"
    elif r.rule_type is RuleType.PAYMENT_REQUIRED:
        price = f" at {_fmt_money(r.price_per_hour)}/hour" if r.price_per_hour else ""
        text = f"payment required{price} ({r.rule_id})"
    elif r.rule_type is RuleType.LOADING_ONLY and vehicle.category is VehicleCategory.COMMERCIAL:
        text = f"loading only — permitted only while actively loading ({r.rule_id})"
    elif r.rule_type is RuleType.MAXIMUM_STAY:
        text = f"{r.max_stay_minutes}-minute limit in force ({r.rule_id})"
    else:
        text = f"{r.rule_type.replace('_', ' ')} ({r.rule_id})"
    if a.binding is Binding.UNKNOWN:
        text += (
            f" — may not apply to your space ({r.location_uncertain})"
            if r.location_uncertain
            else " — applies unless an unconfirmed exemption holds"
        )
    if not a.span.certain:
        text += " — assumed in force; could not rule out a holiday"
    return text


def _evaluate_segment(
    a: datetime,
    b: datetime,
    tz: ZoneInfo,
    here: list[_Active],
    vehicle: VehicleProfile,
    evidence_sufficient: bool,
    conflicts: dict[frozenset[str], Conflict],
) -> Segment:
    reasons = [_describe(x, vehicle) for x in here]

    prohibiting = [x for x in here if _prohibits(x, vehicle)]
    loading_conditional = [
        x
        for x in here
        if x.kind == "rule"
        and x.rule.rule_type is RuleType.LOADING_ONLY
        and vehicle.category is VehicleCategory.COMMERCIAL
    ]
    if any(x.binding is Binding.BINDS for x in prohibiting):
        parking = ParkingStatus.PROHIBITED
    elif prohibiting or loading_conditional:
        parking = ParkingStatus.CONDITIONAL
    elif evidence_sufficient:
        parking = ParkingStatus.ALLOWED
    else:
        parking = ParkingStatus.UNKNOWN

    payments = [x for x in here if x.kind == "rule" and x.rule.rule_type is RuleType.PAYMENT_REQUIRED]
    binding_payments = [x for x in payments if x.binding is Binding.BINDS]
    price: Money | None = None
    if parking is ParkingStatus.PROHIBITED:
        payment = PaymentStatus.NOT_APPLICABLE
        if payments:
            reasons.append("parking is prohibited; paying does not make parking permitted")
    elif binding_payments:
        payment = PaymentStatus.REQUIRED
        prices = {x.rule.price_per_hour for x in binding_payments}
        if len(prices) == 1:
            price = next(iter(prices))
        elif len({p for p in prices if p is not None}) > 1:
            key = frozenset(x.rule.rule_id for x in binding_payments)
            if key not in conflicts:
                conflicts[key] = Conflict(
                    evidence_ids=[e for x in binding_payments for e in x.rule.evidence_ids],
                    description="Different hourly prices apply at the same time: "
                    + ", ".join(f"{x.rule.rule_id}={_fmt_money(x.rule.price_per_hour)}" for x in binding_payments),
                )
    elif payments:
        payment = PaymentStatus.CONDITIONAL
    elif evidence_sufficient:
        payment = PaymentStatus.NOT_REQUIRED
    else:
        payment = PaymentStatus.UNKNOWN

    if not here:
        reasons.append(
            "no applicable restriction found"
            + ("" if evidence_sufficient else " in the available evidence (not proof of free/permitted)")
        )

    return Segment(
        interval=TimeInterval(start=a.astimezone(tz), end=b.astimezone(tz)),
        parking_status=parking,
        payment_status=payment,
        price_per_hour=price,
        rule_ids=sorted({x.rule.rule_id for x in here}),
        reasons=reasons,
    )


def _aggregate(
    stay: LocalizedInterval,
    segments: list[Segment],
    actives: list[_Active],
    evidence_sufficient: bool,
    conflicts: list[Conflict],
    missing: list[MissingContext],
    tz: ZoneInfo,
) -> Evaluation:
    p = [s.parking_status for s in segments]
    if p[0] is ParkingStatus.PROHIBITED:
        parking = ParkingStatus.PROHIBITED
    elif ParkingStatus.UNKNOWN in p:
        parking = ParkingStatus.UNKNOWN
    elif ParkingStatus.PROHIBITED in p or ParkingStatus.CONDITIONAL in p:
        parking = ParkingStatus.CONDITIONAL
    else:
        parking = ParkingStatus.ALLOWED

    q = [s.payment_status for s in segments]
    if PaymentStatus.REQUIRED in q:
        payment = PaymentStatus.REQUIRED
    elif PaymentStatus.CONDITIONAL in q:
        payment = PaymentStatus.CONDITIONAL
    elif PaymentStatus.UNKNOWN in q:
        payment = PaymentStatus.UNKNOWN
    elif all(x is PaymentStatus.NOT_APPLICABLE for x in q):
        payment = PaymentStatus.NOT_APPLICABLE
    else:
        payment = PaymentStatus.NOT_REQUIRED

    must_leave_by = next((s.interval.start for s in segments if s.parking_status is ParkingStatus.PROHIBITED), None)
    recheck_at = segments[1].interval.start if len(segments) > 1 else None

    total: Money | None = None
    paid = [s for s in segments if s.payment_status is PaymentStatus.REQUIRED]
    if paid and all(s.price_per_hour is not None for s in paid):
        cents = sum(
            Decimal(s.price_per_hour.amount_cents)  # type: ignore[union-attr]
            * Decimal(_seconds(s.interval))
            / Decimal(3600)
            for s in paid
        )
        total = Money(amount_cents=int(cents.quantize(Decimal(1), rounding=ROUND_HALF_UP)))

    limits = [a.rule.max_stay_minutes for a in actives if a.kind == "rule" and a.rule.max_stay_minutes]
    summary = [
        f"{s.interval.start.astimezone(tz):%a %H:%M}–{s.interval.end.astimezone(tz):%a %H:%M}: "
        f"parking {s.parking_status}, payment {s.payment_status}"
        + (f" ({_fmt_money(s.price_per_hour)}/hour)" if s.price_per_hour else "")
        for s in segments
    ]

    return Evaluation(
        evaluated_interval=stay,
        evidence_sufficient=evidence_sufficient,
        parking_status=parking,
        payment_status=payment,
        segments=segments,
        must_leave_by=must_leave_by,
        recheck_at=recheck_at,
        total_price=total,
        max_stay_minutes=min(limits) if limits else None,
        conflicts=conflicts,
        missing_context=missing,
        summary=summary,
    )


def _fmt_money(m: Money | None) -> str:
    if m is None:
        return "unpriced"
    return f"${m.amount_cents / 100:.2f}" if m.currency == "USD" else f"{m.amount_cents / 100:.2f} {m.currency}"


def _seconds(interval: TimeInterval) -> float:
    """Real elapsed seconds. Same-tzinfo subtraction in Python uses wall clock, which is wrong across DST."""
    return (interval.end.astimezone(UTC) - interval.start.astimezone(UTC)).total_seconds()
