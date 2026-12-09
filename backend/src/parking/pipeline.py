"""Check pipeline: photos → extraction → validation → interpretation → rule engine → Decision.

M2 is photo-only ("sign-based" mode). Location-backed sources arrive in M4.
"""

from __future__ import annotations

from datetime import UTC, datetime

from parking.decide import build_decision
from parking.domain.decision import Decision, MissingContext, MissingContextKind
from parking.domain.evidence import Evidence
from parking.domain.request import CheckRequest
from parking.domain.rule import Rule
from parking.engine import evaluate
from parking.extraction.base import SignExtractor, validate_extraction
from parking.interpret.signs import interpret_photo
from parking.storage import PhotoStore

_BLOCKING = {MissingContextKind.UNREADABLE_SIGN, MissingContextKind.CURB_SIDE}


def run_check(
    req: CheckRequest,
    store: PhotoStore,
    extractor: SignExtractor,
    *,
    now: datetime | None = None,
) -> Decision:
    evidence: list[Evidence] = []
    rules: list[Rule] = []
    missing: list[MissingContext] = []
    simulated = False
    photo_sufficient = False

    for ref in req.photos:
        got = store.get(ref.photo_id)
        if got is None:
            missing.append(
                MissingContext(kind=MissingContextKind.UNREADABLE_SIGN, detail=f"Photo {ref.photo_id} not found.")
            )
            continue
        meta, data = got
        result = extractor.extract(data, meta.media_type, ref.photo_id)
        simulated = simulated or result.simulated
        interp = interpret_photo(
            validate_extraction(result),
            ref,
            req.stay.time_zone,
            req.side_of_sign,
            req.user_confirms_only_signs,
        )
        evidence += interp.evidence
        rules += interp.rules
        missing += interp.missing
        photo_sufficient = photo_sufficient or interp.evidence_sufficient

    if not req.photos:
        missing.append(
            MissingContext(
                kind=MissingContextKind.SOURCE_UNAVAILABLE,
                detail="No photo provided, and location-based parking data is not integrated yet.",
            )
        )

    sufficient = photo_sufficient and not any(m.kind in _BLOCKING for m in missing)
    if sufficient:  # another photo showed the complete stack
        missing = [m for m in missing if m.kind is not MissingContextKind.ADJACENT_SIGNS]

    evaluation = evaluate(rules, req.stay, req.vehicle, evidence_sufficient=sufficient, holidays={})

    seen: set[tuple[str, str]] = set()
    merged: list[MissingContext] = []
    for m in [*missing, *evaluation.missing_context]:
        if (m.kind, m.detail) not in seen:
            seen.add((m.kind, m.detail))
            merged.append(m)

    return build_decision(
        req,
        evaluation,
        evidence,
        merged,
        rules_extracted=len(rules),
        simulated=simulated,
        evaluated_at=now or datetime.now(UTC),
    )
