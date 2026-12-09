"""Fixture-driven rule-engine tests (fixtures/cases/*.yaml) plus engine-wide invariants."""

from pathlib import Path

import pytest

from parking.domain import ParkingStatus, PaymentStatus
from parking.evaluation.rule_cases import check_case, load_cases, run_case

CASES_DIR = Path(__file__).resolve().parents[2] / "fixtures" / "cases"
CASES = load_cases(CASES_DIR)


def test_cases_found():
    assert len(CASES) >= 30


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_case(case):
    ev, errors = check_case(case)
    assert not errors, (
        f"{case['_file']}::{case['id']}\n" + "\n".join(errors) + "\nsummary:\n" + "\n".join(ev.summary)
    )


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_invariant_insufficient_evidence_never_claims_free_or_allowed(case):
    """Whatever the rules, without asserted-complete evidence the engine never says allowed / not_required."""
    ev = run_case({**case, "evidence_sufficient": False})
    statuses = [(s.parking_status, s.payment_status) for s in ev.segments]
    assert all(p is not ParkingStatus.ALLOWED for p, _ in statuses)
    assert all(q is not PaymentStatus.NOT_REQUIRED for _, q in statuses)
    assert ev.parking_status is not ParkingStatus.ALLOWED
    assert ev.payment_status is not PaymentStatus.NOT_REQUIRED


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_invariant_segments_tile_the_stay(case):
    ev = run_case(case)
    segs = ev.segments
    assert segs[0].interval.start == ev.evaluated_interval.start
    assert segs[-1].interval.end == ev.evaluated_interval.end
    for a, b in zip(segs, segs[1:], strict=False):
        assert a.interval.end == b.interval.start


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_invariant_prohibited_means_payment_not_applicable(case):
    for s in run_case(case).segments:
        if s.parking_status is ParkingStatus.PROHIBITED:
            assert s.payment_status is PaymentStatus.NOT_APPLICABLE


def test_duplicate_rule_ids_rejected():
    case = next(c for c in CASES if c["id"] == "agreeing-prices-no-conflict")
    rules = case["rules"]
    with pytest.raises(ValueError, match="unique"):
        run_case({**case, "rules": [rules[0], rules[0]]})
