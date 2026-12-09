"""Turn a validated SignObservation into Evidence, Rules and missing-context items.

Conservative choices (documented, revisit with real data):
- Panels whose arrow points away from the vehicle are dropped only when the user told us which side they are on;
  otherwise the panel is kept as `location_uncertain`, which makes its effect conditional, and we ask.
- Panels without readable hours are not turned into rules (never invent hours); they are flagged.
- "Holidays excepted" uses an unresolved local calendar id, so the engine assumes the rule is in force and says so.
- Photo-only evidence is "sufficient" only if the stack is complete, every panel is clear, arrows are resolved,
  and the user confirms this is the only sign governing their space.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, time

from parking.domain.common import IanaTimeZone
from parking.domain.decision import MissingContext, MissingContextKind
from parking.domain.evidence import (
    Applicability,
    Evidence,
    EvidenceKind,
    EvidenceTimestamps,
    ExtractionDetails,
)
from parking.domain.request import PhotoRef, SideOfSign
from parking.domain.rule import RecurringWindow, Rule, RuleConditions, RuleType, Schedule, Weekday
from parking.extraction.base import ValidatedExtraction
from parking.extraction.schema import DAY_CODES, Arrow, Completeness, Legibility, PanelKind, SignPanel

UNRESOLVED_HOLIDAY_CALENDAR = "local-holidays-unresolved"
PHOTO_SOURCE_ID = "user_photo"

_KIND_TO_RULE = {
    PanelKind.PAYMENT_REQUIRED: RuleType.PAYMENT_REQUIRED,
    PanelKind.PARKING_PROHIBITED: RuleType.PARKING_PROHIBITED,
    PanelKind.STOPPING_PROHIBITED: RuleType.STOPPING_PROHIBITED,
    PanelKind.PERMIT_REQUIRED: RuleType.PERMIT_REQUIRED,
    PanelKind.MAXIMUM_STAY: RuleType.MAXIMUM_STAY,
    PanelKind.LOADING_ONLY: RuleType.LOADING_ONLY,
    PanelKind.VEHICLE_RESTRICTED: RuleType.VEHICLE_RESTRICTED,
}
_AWAY = {SideOfSign.LEFT: Arrow.RIGHT, SideOfSign.RIGHT: Arrow.LEFT}


@dataclass
class SignInterpretation:
    evidence: list[Evidence] = field(default_factory=list)
    rules: list[Rule] = field(default_factory=list)
    missing: list[MissingContext] = field(default_factory=list)
    panels_used: int = 0
    evidence_sufficient: bool = False


def _parse_time(s: str) -> time:
    return time(0) if s == "24:00" else time.fromisoformat(s)


def _schedule(panel: SignPanel, tz: str) -> Schedule | None:
    windows: list[RecurringWindow] = []
    for w in panel.windows:
        days = frozenset(Weekday(DAY_CODES.index(d) + 1) for d in w.days)
        if w.start is None or w.end is None:
            windows.append(RecurringWindow(days=days, start=time(0), end=time(0)))
        else:
            windows.append(RecurringWindow(days=days, start=_parse_time(w.start), end=_parse_time(w.end)))
    if not windows and not panel.applies_at_all_times:
        return None
    return Schedule(
        time_zone=tz,
        windows=windows,
        effective_from=date.fromisoformat(panel.effective_from) if panel.effective_from else None,
        effective_to=date.fromisoformat(panel.effective_to) if panel.effective_to else None,
        holiday_calendar_id=UNRESOLVED_HOLIDAY_CALENDAR if panel.except_holidays else None,
    )


def interpret_photo(
    extraction: ValidatedExtraction,
    photo: PhotoRef,
    time_zone: IanaTimeZone,
    side_of_sign: SideOfSign,
    user_confirms_only_signs: bool,
) -> SignInterpretation:
    out = SignInterpretation()
    obs = extraction.observation
    if obs is None:
        out.missing.append(
            MissingContext(
                kind=MissingContextKind.UNREADABLE_SIGN,
                detail=f"Photo {photo.photo_id}: sign could not be read ({'; '.join(extraction.errors)}).",
            )
        )
        return out
    if not obs.is_parking_sign_photo or not obs.panels:
        out.missing.append(
            MissingContext(
                kind=MissingContextKind.ADJACENT_SIGNS,
                detail=f"Photo {photo.photo_id}: no parking sign found. A photo without a sign is not "
                "evidence that parking is free.",
            )
        )
        return out

    sufficient = user_confirms_only_signs and obs.sign_stack_complete is Completeness.YES
    if obs.sign_stack_complete is not Completeness.YES:
        out.missing.append(
            MissingContext(
                kind=MissingContextKind.ADJACENT_SIGNS,
                detail="The whole sign pole may not be in the photo; a panel above or below could change the answer.",
            )
        )

    unclear_arrow_asked = False
    for panel in sorted(obs.panels, key=lambda p: p.panel_index):
        ev_id = f"{photo.photo_id}#p{panel.panel_index}"
        r = extraction.result
        evidence = Evidence(
            evidence_id=ev_id,
            kind=EvidenceKind.PHOTO_EXTRACTION,
            source_id=PHOTO_SOURCE_ID,
            raw_text=panel.raw_text,
            raw_reference=photo.photo_id,
            timestamps=EvidenceTimestamps(observed_at=photo.captured_at),
            extraction=ExtractionDetails(
                provider=r.provider,
                model=r.model,
                prompt_version=r.prompt_version,
                photo_id=photo.photo_id,
                region_hint=f"panel {panel.panel_index}",
                unreadable_parts=panel.unreadable_parts,
            ),
        )

        if panel.legibility is not Legibility.CLEAR:
            sufficient = False
            out.missing.append(
                MissingContext(
                    kind=MissingContextKind.UNREADABLE_SIGN,
                    detail=f"Panel {panel.panel_index} is {panel.legibility}: "
                    + (", ".join(panel.unreadable_parts) or "text not fully readable"),
                )
            )
        if panel.legibility is Legibility.ILLEGIBLE:
            out.evidence.append(evidence.model_copy(update={"applicability": Applicability.UNCERTAIN}))
            continue

        location_uncertain: str | None = None
        if panel.arrow is Arrow.UNCLEAR or (
            panel.arrow in (Arrow.LEFT, Arrow.RIGHT) and side_of_sign is SideOfSign.UNKNOWN
        ):
            sufficient = False
            location_uncertain = (
                "arrow direction unclear"
                if panel.arrow is Arrow.UNCLEAR
                else f"arrow points {panel.arrow}; your side of the pole is unknown"
            )
            if not unclear_arrow_asked:
                out.missing.append(
                    MissingContext(
                        kind=MissingContextKind.CURB_SIDE,
                        detail="Sign arrows limit where panels apply; vehicle position relative to the pole unknown.",
                    )
                )
                unclear_arrow_asked = True
        elif side_of_sign in _AWAY and panel.arrow is _AWAY[side_of_sign]:
            out.evidence.append(
                evidence.model_copy(
                    update={
                        "applicability": Applicability.DOES_NOT_APPLY,
                        "applicability_reasons": [f"arrow points {panel.arrow}; vehicle is {side_of_sign} of pole"],
                    }
                )
            )
            continue

        rule_type = _KIND_TO_RULE.get(panel.kind)
        if rule_type is None:
            out.evidence.append(evidence)
            if panel.kind is PanelKind.UNCLEAR:
                sufficient = False
                out.missing.append(
                    MissingContext(
                        kind=MissingContextKind.UNREADABLE_SIGN,
                        detail=f"Panel {panel.panel_index}: meaning unclear ({panel.raw_text!r}).",
                    )
                )
            continue

        schedule = _schedule(panel, time_zone)
        if schedule is None:
            sufficient = False
            out.evidence.append(evidence)
            out.missing.append(
                MissingContext(
                    kind=MissingContextKind.UNREADABLE_SIGN,
                    detail=f"Panel {panel.panel_index}: hours not visible ({panel.raw_text!r}).",
                )
            )
            continue

        out.evidence.append(evidence.model_copy(update={"applicability": Applicability.APPLIES}))
        out.rules.append(
            Rule(
                rule_id=f"rule:{ev_id}",
                rule_type=rule_type,
                schedule=schedule,
                conditions=RuleConditions(
                    exempt_permits=panel.exempt_permits,
                    applies_to_vehicle_categories=panel.applies_to_vehicles,
                ),
                price_per_hour={"amount_cents": panel.price_per_hour_cents}
                if panel.price_per_hour_cents is not None
                else None,
                max_stay_minutes=panel.max_stay_minutes,
                location_uncertain=location_uncertain,
                evidence_ids=[ev_id],
            )
        )
        out.panels_used += 1

    if out.panels_used == 0:
        sufficient = False
    if not user_confirms_only_signs:
        out.missing.append(
            MissingContext(
                kind=MissingContextKind.ADJACENT_SIGNS,
                detail="Other signs on this block face may also apply to your space.",
            )
        )
    out.evidence_sufficient = sufficient
    return out
