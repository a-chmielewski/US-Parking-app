from datetime import datetime, time

import pytest
from pydantic import ValidationError

from parking.domain import (
    CheckRequest,
    GeoPoint,
    LocalizedInterval,
    RecurringWindow,
    Rule,
    RuleType,
    Schedule,
    VehicleLocation,
    Weekday,
)

TZ = "America/Los_Angeles"


def stay(start: str = "2026-12-09T10:00:00-08:00", end: str = "2026-12-09T12:00:00-08:00") -> dict:
    return {"start": start, "end": end, "time_zone": TZ}


def test_interval_rejects_naive_datetimes():
    with pytest.raises(ValidationError):
        LocalizedInterval(start=datetime(2026, 12, 9, 10), end=datetime(2026, 12, 9, 12), time_zone=TZ)  # noqa: DTZ001


def test_interval_rejects_end_before_start():
    with pytest.raises(ValidationError):
        LocalizedInterval.model_validate(stay(end="2026-12-09T09:00:00-08:00"))


def test_interval_rejects_unknown_time_zone():
    with pytest.raises(ValidationError):
        LocalizedInterval.model_validate({**stay(), "time_zone": "Mars/Olympus"})


def test_request_requires_photo_or_location():
    with pytest.raises(ValidationError):
        CheckRequest.model_validate({"stay": stay()})


def test_request_defaults_to_visible_passenger_no_permit_assumption():
    req = CheckRequest(
        stay=LocalizedInterval.model_validate(stay()),
        vehicle_location=VehicleLocation(point=GeoPoint(lat=37.77, lon=-122.42)),
    )
    assert req.vehicle.category == "passenger"
    assert req.vehicle.permits == []


def test_request_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        CheckRequest.model_validate(
            {"stay": stay(), "vehicle_location": {"point": {"lat": 1, "lon": 1}}, "license_plate": "X"}
        )


def test_rule_must_trace_to_evidence():
    schedule = Schedule(
        time_zone=TZ,
        windows=[RecurringWindow(days=frozenset({Weekday.MON}), start=time(9), end=time(18))],
    )
    with pytest.raises(ValidationError):
        Rule(rule_id="r1", rule_type=RuleType.PAYMENT_REQUIRED, schedule=schedule, evidence_ids=[])
    Rule(rule_id="r1", rule_type=RuleType.PAYMENT_REQUIRED, schedule=schedule, evidence_ids=["e1"])
