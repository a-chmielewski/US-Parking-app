"""Normalized rules derived from evidence. Starting vocabulary, not a finalized schema (product brief §8)."""

from __future__ import annotations

from datetime import date, time
from enum import IntEnum, StrEnum

from pydantic import Field, model_validator

from parking.domain.common import DomainModel, IanaTimeZone, Money, VehicleCategory


class RuleType(StrEnum):
    PAYMENT_REQUIRED = "payment_required"
    PARKING_PROHIBITED = "parking_prohibited"
    STOPPING_PROHIBITED = "stopping_prohibited"
    PERMIT_REQUIRED = "permit_required"
    MAXIMUM_STAY = "maximum_stay"
    LOADING_ONLY = "loading_only"
    VEHICLE_RESTRICTED = "vehicle_restricted"
    EXCEPTION = "exception"
    SUSPENSION = "suspension"


class Weekday(IntEnum):
    """ISO weekday numbering (Monday=1), matching datetime.isoweekday()."""

    MON = 1
    TUE = 2
    WED = 3
    THU = 4
    FRI = 5
    SAT = 6
    SUN = 7


class RecurringWindow(DomainModel):
    """Local wall-clock window on given weekdays. end <= start means it crosses midnight into the next day.

    start == end == 00:00 means the whole day.
    """

    days: frozenset[Weekday] = Field(min_length=1)
    start: time
    end: time

    @model_validator(mode="after")
    def _naive_times(self) -> RecurringWindow:
        if self.start.tzinfo is not None or self.end.tzinfo is not None:
            raise ValueError("window times are local wall-clock; use Schedule.time_zone")
        return self


class Schedule(DomainModel):
    """When a rule is in force. Empty windows means 'at all times' within the effective dates."""

    time_zone: IanaTimeZone
    windows: list[RecurringWindow] = Field(default_factory=list)
    effective_from: date | None = None
    effective_to: date | None = Field(default=None, description="Inclusive last date.")
    excluded_dates: list[date] = Field(default_factory=list)
    holiday_calendar_id: str | None = Field(
        default=None, description="Calendar whose holidays suspend this rule (jurisdiction-specific)."
    )


class RuleConditions(DomainModel):
    """Who/what the rule applies to or exempts. Empty = applies to everyone."""

    applies_to_vehicle_categories: list[VehicleCategory] = Field(default_factory=list)
    exempt_permits: list[str] = Field(default_factory=list)
    exempt_with_accessible_placard: bool | None = Field(
        default=None, description="None = unknown / jurisdiction default must be looked up."
    )
    customer_only: str | None = None


class Rule(DomainModel):
    rule_id: str
    rule_type: RuleType
    place_id: str | None = None
    schedule: Schedule
    conditions: RuleConditions = Field(default_factory=RuleConditions)

    price_per_hour: Money | None = None
    max_stay_minutes: int | None = Field(default=None, gt=0)
    no_return_minutes: int | None = Field(default=None, gt=0, description="Re-parking restriction if stated.")
    target_rule_ids: list[str] = Field(
        default_factory=list, description="For EXCEPTION/SUSPENSION: the rules it modifies."
    )
    is_temporary: bool = False
    location_uncertain: str | None = Field(
        default=None,
        description="Why this rule may not cover the vehicle's exact space (e.g. arrow direction unresolved). "
        "Such rules yield conditional outcomes instead of definite ones.",
    )

    evidence_ids: list[str] = Field(min_length=1, description="Every rule must trace back to evidence.")
    source_version: str | None = None
