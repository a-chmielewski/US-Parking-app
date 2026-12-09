"""Extraction schema validation and sign interpretation."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from conftest import SIGN_CASES
from pydantic import ValidationError

from parking.domain import LocalizedInterval, ParkingStatus, PaymentStatus, VehicleProfile
from parking.domain.decision import MissingContextKind
from parking.domain.request import PhotoRef, SideOfSign
from parking.engine import evaluate
from parking.extraction.base import ExtractionResult, validate_extraction
from parking.extraction.schema import SignObservation, TimeWindowObs
from parking.interpret.signs import interpret_photo

LA = "America/Los_Angeles"
NY = "America/New_York"


def _validated(case_id: str):
    return validate_extraction(
        ExtractionResult(provider="test", model="t", prompt_version="v", raw_output=SIGN_CASES[case_id]["truth"])
    )


def _interp(case_id, tz=LA, side=SideOfSign.UNKNOWN, confirm=True):
    return interpret_photo(_validated(case_id), PhotoRef(photo_id="p1"), tz, side, confirm)


def _stay(start, end, tz):
    z = ZoneInfo(tz)
    return LocalizedInterval(
        start=datetime.fromisoformat(start).replace(tzinfo=z),
        end=datetime.fromisoformat(end).replace(tzinfo=z),
        time_zone=tz,
    )


@pytest.mark.parametrize(
    "window",
    [
        {"days": ["Monday"], "start": "08:00", "end": "18:00"},
        {"days": ["Mon"], "start": "8am", "end": "18:00"},
        {"days": ["Mon"], "start": "08:00", "end": None},
        {"days": [], "start": "08:00", "end": "18:00"},
    ],
)
def test_schema_rejects_malformed_windows(window):
    with pytest.raises(ValidationError):
        TimeWindowObs.model_validate(window)


def test_schema_rejects_clear_panel_with_unreadable_parts():
    truth = SIGN_CASES["illus-partially-unreadable-tow-away"]["truth"]
    bad = {**truth, "panels": [{**truth["panels"][0], "legibility": "clear"}]}
    with pytest.raises(ValidationError):
        SignObservation.model_validate(bad)


def test_invalid_model_output_is_reported_not_raised():
    v = validate_extraction(ExtractionResult(provider="t", model="t", prompt_version="v", raw_output={"x": 1}))
    assert v.observation is None and v.errors


def test_meter_and_limit_without_permit():
    i = _interp("illus-meter-2hr-except-permit")
    assert i.evidence_sufficient and len(i.rules) == 2
    ev = evaluate(
        i.rules,
        _stay("2026-12-07T10:00", "2026-12-07T15:00", LA),
        VehicleProfile(),
        evidence_sufficient=i.evidence_sufficient,
    )
    assert ev.parking_status is ParkingStatus.CONDITIONAL
    assert ev.payment_status is PaymentStatus.REQUIRED
    assert ev.must_leave_by.astimezone(ZoneInfo(LA)).hour == 12


def test_meter_and_limit_with_permit():
    i = _interp("illus-meter-2hr-except-permit")
    ev = evaluate(
        i.rules,
        _stay("2026-12-07T10:00", "2026-12-07T15:00", LA),
        VehicleProfile(permits=["Area R"]),
        evidence_sufficient=i.evidence_sufficient,
    )
    assert ev.parking_status is ParkingStatus.ALLOWED
    assert ev.total_price.amount_cents == 1500


def test_arrows_unknown_side_keeps_all_panels_and_asks():
    i = _interp("illus-street-cleaning-and-meter-with-arrows", NY)
    assert len(i.rules) == 3
    assert not i.evidence_sufficient
    assert any(m.kind is MissingContextKind.CURB_SIDE for m in i.missing)


def test_arrows_known_side_drops_panel_pointing_away():
    # Facing the sign, vehicle is LEFT of the pole → the RIGHT-arrow "no standing" panel does not apply.
    i = _interp("illus-street-cleaning-and-meter-with-arrows", NY, side=SideOfSign.LEFT)
    assert len(i.rules) == 2
    assert i.evidence_sufficient
    ev = evaluate(
        i.rules, _stay("2026-12-08T09:00", "2026-12-08T10:00", NY), VehicleProfile(), evidence_sufficient=True
    )  # Tuesday
    assert ev.parking_status is ParkingStatus.PROHIBITED  # street cleaning until 09:30


def test_partially_unreadable_hours_are_not_invented():
    i = _interp("illus-partially-unreadable-tow-away")
    assert i.rules == []
    assert not i.evidence_sufficient
    kinds = {m.kind for m in i.missing}
    assert {MissingContextKind.UNREADABLE_SIGN, MissingContextKind.ADJACENT_SIGNS} <= kinds


def test_without_user_confirmation_never_sufficient():
    i = _interp("illus-meter-2hr-except-permit", confirm=False)
    assert not i.evidence_sufficient


def test_arrow_ambiguous_prohibition_is_conditional_not_prohibited():
    # Wednesday evening: only the RIGHT-arrow "no standing anytime" panel is active; side unknown.
    i = _interp("illus-street-cleaning-and-meter-with-arrows", NY)
    ev = evaluate(
        i.rules, _stay("2026-12-09T20:00", "2026-12-09T21:00", NY), VehicleProfile(), evidence_sufficient=False
    )
    assert ev.parking_status is ParkingStatus.CONDITIONAL
    assert ev.must_leave_by is None
