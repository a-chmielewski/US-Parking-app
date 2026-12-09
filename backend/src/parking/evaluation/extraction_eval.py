"""Compare an extractor's output against labelled sign cases, field by field.

Panels are matched by panel_index. Per-field results are reported separately (never one overall number).
Illustrative cases (no photo) are skipped. A missing/invalid extraction counts as a miss for every field.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from parking.extraction.base import SignExtractor, validate_extraction
from parking.extraction.schema import SignObservation, SignPanel
from parking.extraction.sign_cases import load_sign_cases

PANEL_FIELDS = (
    "kind",
    "arrow",
    "legibility",
    "applies_at_all_times",
    "windows",
    "price_per_hour_cents",
    "max_stay_minutes",
    "exempt_permits",
    "applies_to_vehicles",
    "except_holidays",
)
_MEDIA = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


@dataclass
class ExtractionReport:
    cases: int = 0
    skipped: list[str] = field(default_factory=list)
    invalid: list[str] = field(default_factory=list)
    panel_count_mismatch: list[str] = field(default_factory=list)
    stack_complete_errors: list[str] = field(default_factory=list)
    field_correct: Counter[str] = field(default_factory=Counter)
    field_total: Counter[str] = field(default_factory=Counter)
    mismatches: list[str] = field(default_factory=list)

    def lines(self) -> list[str]:
        out = [f"cases evaluated: {self.cases}, skipped (no photo): {len(self.skipped)}"]
        out.append(f"invalid/failed extractions: {len(self.invalid)} {self.invalid}")
        out.append(f"panel count mismatches: {len(self.panel_count_mismatch)}")
        out.append(f"sign_stack_complete errors: {len(self.stack_complete_errors)}")
        for f in PANEL_FIELDS:
            tot = self.field_total[f]
            if tot:
                out.append(f"  {f:<22} {self.field_correct[f]:>4}/{tot:<4} ({self.field_correct[f] / tot:.0%})")
        return out


def _norm(panel: SignPanel, name: str) -> Any:
    v = getattr(panel, name)
    if name == "windows":
        return sorted((tuple(sorted(w.days)), w.start, w.end) for w in v)
    if isinstance(v, list):
        return sorted(str(x).casefold() for x in v)
    return v


def compare(truth: SignObservation, got: SignObservation | None, case_id: str, report: ExtractionReport) -> None:
    got_panels = {p.panel_index: p for p in got.panels} if got else {}
    if got is not None:
        if len(got.panels) != len(truth.panels):
            report.panel_count_mismatch.append(case_id)
        if got.sign_stack_complete != truth.sign_stack_complete:
            report.stack_complete_errors.append(case_id)
    for tp in truth.panels:
        gp = got_panels.get(tp.panel_index)
        for f in PANEL_FIELDS:
            report.field_total[f] += 1
            if gp is not None and _norm(gp, f) == _norm(tp, f):
                report.field_correct[f] += 1
            else:
                report.mismatches.append(
                    f"{case_id} p{tp.panel_index}.{f}: truth={_norm(tp, f)!r} got={_norm(gp, f) if gp else None!r}"
                )


def evaluate_extractor(extractor: SignExtractor, cases_dir: Path, photos_dir: Path) -> ExtractionReport:
    report = ExtractionReport()
    for case in load_sign_cases(cases_dir):
        photo = case.get("photo")
        path = photos_dir / photo if photo else None
        if path is None or not path.is_file():
            report.skipped.append(case["id"])
            continue
        report.cases += 1
        media = _MEDIA.get(path.suffix.lower(), "application/octet-stream")
        v = validate_extraction(extractor.extract(path.read_bytes(), media, case["id"]))
        if v.observation is None:
            report.invalid.append(case["id"])
        compare(SignObservation.model_validate(case["truth"]), v.observation, case["id"], report)
    return report
