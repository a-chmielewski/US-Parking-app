"""Load hand-written rule-evaluation cases (fixtures/cases/*.yaml) and compare engine output to expectations.

Case format (all local times are in the case's `time_zone`):

    - id: unique-case-id
      description: what it checks
      time_zone: America/Los_Angeles
      stay: ["2026-12-07T08:00", "2026-12-07T10:00"]
      vehicle: {permits: ["Area R"]}            # optional VehicleProfile fields
      evidence_sufficient: true                 # optional, default false
      holidays: {us-sf: ["2026-11-26"]}         # optional calendars supplied to the engine
      rules:
        - rule_id: meter
          rule_type: payment_required
          schedule: {windows: [{days: Mon-Sat, start: "09:00", end: "18:00"}]}   # time_zone filled in
          price_per_hour: 300                   # cents shorthand
          # evidence_ids defaults to ["ev-<rule_id>"]
      expect:                                   # every key optional
        parking: allowed
        payment: required
        must_leave_by: "2026-12-07T19:00"       # or null
        recheck_at: ...
        total_price_cents: 450                  # or null
        max_stay_minutes: 120
        segments: ["2026-12-07T08:00 2026-12-07T09:00 allowed not_required", ...]
        missing_context: [eligibility]          # kinds that must be present
        conflicts: 1
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import yaml

from parking.domain.common import LocalizedInterval
from parking.domain.request import VehicleProfile
from parking.domain.rule import Rule, Weekday
from parking.engine import Evaluation, evaluate

_DAY_NAMES = {d.name.capitalize(): d for d in Weekday}
_LOCAL_FMT = "%Y-%m-%dT%H:%M"


def parse_days(spec: str | list[int | str]) -> list[int]:
    """'Mon-Sat', 'Mon,Wed,Fri', 'all', or a list of ISO weekday numbers/names."""
    if isinstance(spec, list):
        return [int(x) if isinstance(x, int) else _DAY_NAMES[x].value for x in spec]
    spec = spec.strip()
    if spec.lower() == "all":
        return [d.value for d in Weekday]
    out: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = (_DAY_NAMES[p.strip()].value for p in part.split("-"))
            out.extend(range(a, b + 1) if a <= b else [*range(a, 8), *range(1, b + 1)])
        else:
            out.append(_DAY_NAMES[part].value)
    return out


def _local(s: str, tz: ZoneInfo) -> datetime:
    return datetime.strptime(s, _LOCAL_FMT).replace(tzinfo=tz)


def _fmt_local(dt: datetime | None, tz: ZoneInfo) -> str | None:
    return None if dt is None else dt.astimezone(tz).strftime(_LOCAL_FMT)


def build_rule(raw: dict[str, Any], time_zone: str) -> Rule:
    raw = dict(raw)
    schedule = dict(raw.get("schedule") or {})
    schedule.setdefault("time_zone", time_zone)
    schedule["windows"] = [
        {**w, "days": parse_days(w.get("days", "all"))} for w in schedule.get("windows", [])
    ]
    raw["schedule"] = schedule
    raw.setdefault("evidence_ids", [f"ev-{raw['rule_id']}"])
    if isinstance(raw.get("price_per_hour"), int):
        raw["price_per_hour"] = {"amount_cents": raw["price_per_hour"]}
    return Rule.model_validate(raw)


def load_cases(directory: Path) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    for path in sorted(directory.glob("*.yaml")):
        for case in yaml.safe_load(path.read_text(encoding="utf-8")) or []:
            case["_file"] = path.name
            cases.append(case)
    ids = [c["id"] for c in cases]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise ValueError(f"duplicate case ids: {sorted(dupes)}")
    return cases


def run_case(case: dict[str, Any]) -> Evaluation:
    tz_name = case["time_zone"]
    tz = ZoneInfo(tz_name)
    start, end = (_local(s, tz) for s in case["stay"])
    stay = LocalizedInterval(start=start, end=end, time_zone=tz_name)
    holidays = {
        k: frozenset(date.fromisoformat(str(d)) for d in v) for k, v in (case.get("holidays") or {}).items()
    }
    return evaluate(
        [build_rule(r, tz_name) for r in case.get("rules") or []],
        stay,
        VehicleProfile.model_validate(case.get("vehicle") or {}),
        evidence_sufficient=bool(case.get("evidence_sufficient", False)),
        holidays=holidays,
    )


def check_case(case: dict[str, Any]) -> tuple[Evaluation, list[str]]:
    """Run a case; return the evaluation and a list of human-readable mismatches (empty = pass)."""
    tz = ZoneInfo(case["time_zone"])
    ev = run_case(case)
    exp = case.get("expect") or {}
    errors: list[str] = []

    def cmp(name: str, actual: Any) -> None:
        if name in exp and exp[name] != actual:
            errors.append(f"{name}: expected {exp[name]!r}, got {actual!r}")

    cmp("parking", ev.parking_status.value)
    cmp("payment", ev.payment_status.value)
    cmp("must_leave_by", _fmt_local(ev.must_leave_by, tz))
    cmp("recheck_at", _fmt_local(ev.recheck_at, tz))
    cmp("total_price_cents", ev.total_price.amount_cents if ev.total_price else None)
    cmp("max_stay_minutes", ev.max_stay_minutes)
    cmp("conflicts", len(ev.conflicts))
    cmp(
        "segments",
        [
            f"{_fmt_local(s.interval.start, tz)} {_fmt_local(s.interval.end, tz)} "
            f"{s.parking_status.value} {s.payment_status.value}"
            for s in ev.segments
        ],
    )
    if "missing_context" in exp:
        present = {m.kind.value for m in ev.missing_context}
        absent = [k for k in exp["missing_context"] if k not in present]
        if absent:
            errors.append(f"missing_context: expected kinds {absent} not in {sorted(present)}")
    return ev, errors
