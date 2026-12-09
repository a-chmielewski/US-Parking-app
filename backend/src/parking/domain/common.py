"""Shared value types: time intervals, geometry, enums used across domain records."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class DomainModel(BaseModel):
    """Base for all domain records: immutable, strict about unknown fields."""

    model_config = ConfigDict(frozen=True, extra="forbid")


def _validate_iana_zone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(f"not a valid IANA time zone: {value!r}") from exc
    return value


IanaTimeZone = Annotated[str, AfterValidator(_validate_iana_zone), Field(examples=["America/Los_Angeles"])]


class TimeInterval(DomainModel):
    """Half-open interval [start, end) of timezone-aware instants."""

    start: AwareDatetime
    end: AwareDatetime

    @model_validator(mode="after")
    def _end_after_start(self) -> TimeInterval:
        if self.end <= self.start:
            raise ValueError("interval end must be after start")
        return self

    def contains(self, instant: datetime) -> bool:
        return self.start <= instant < self.end


class LocalizedInterval(TimeInterval):
    """An interval plus the IANA zone of the *parking location* used to interpret local rules."""

    time_zone: IanaTimeZone


class GeoPoint(DomainModel):
    """WGS84 point. Distances must be computed in meters (PostGIS geography), never in degrees."""

    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class StreetSide(StrEnum):
    LEFT = "left"
    RIGHT = "right"
    UNKNOWN = "unknown"


class ParkingContext(StrEnum):
    """Supported parking context — rules and authoritative sources differ by context."""

    ON_STREET = "on_street"
    MUNICIPAL_FACILITY = "municipal_facility"
    PRIVATE_LOT = "private_lot"
    AIRPORT = "airport"
    CAMPUS = "campus"
    PARK = "park"
    OTHER = "other"
    UNKNOWN = "unknown"


class ParkingStatus(StrEnum):
    ALLOWED = "allowed"
    PROHIBITED = "prohibited"
    CONDITIONAL = "conditional"
    UNKNOWN = "unknown"


class PaymentStatus(StrEnum):
    REQUIRED = "required"
    NOT_REQUIRED = "not_required"
    CONDITIONAL = "conditional"
    UNKNOWN = "unknown"
    NOT_APPLICABLE = "not_applicable"


class VehicleCategory(StrEnum):
    PASSENGER = "passenger"
    MOTORCYCLE = "motorcycle"
    COMMERCIAL = "commercial"
    RV_OR_OVERSIZE = "rv_or_oversize"
    OTHER = "other"


class Money(DomainModel):
    amount_cents: int = Field(ge=0)
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")
