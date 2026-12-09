"""What any sign-extraction model must return. Provider-neutral; validated before use.

The model transcribes and structures what is *visible*. It does not decide whether parking is free or allowed —
that is the rule engine's job. Unreadable values must be reported as unreadable, never guessed.
"""

from __future__ import annotations

import re
from enum import StrEnum

from pydantic import Field, field_validator, model_validator

from parking.domain.common import DomainModel, VehicleCategory

_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$|^24:00$")
DAY_CODES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


class Arrow(StrEnum):
    """Arrow direction as seen by a viewer *facing* the sign."""

    LEFT = "left"
    RIGHT = "right"
    BOTH = "both"
    NONE = "none"
    UNCLEAR = "unclear"


class PanelKind(StrEnum):
    PAYMENT_REQUIRED = "payment_required"
    PARKING_PROHIBITED = "parking_prohibited"
    STOPPING_PROHIBITED = "stopping_prohibited"
    PERMIT_REQUIRED = "permit_required"
    MAXIMUM_STAY = "maximum_stay"
    LOADING_ONLY = "loading_only"
    VEHICLE_RESTRICTED = "vehicle_restricted"
    INFORMATIONAL = "informational"
    UNCLEAR = "unclear"


class Legibility(StrEnum):
    CLEAR = "clear"
    PARTIAL = "partial"
    ILLEGIBLE = "illegible"


class Completeness(StrEnum):
    YES = "yes"
    NO = "no"
    UNCLEAR = "unclear"


class TimeWindowObs(DomainModel):
    days: list[str] = Field(min_length=1, description=f"Explicit day codes from {DAY_CODES}.")
    start: str | None = Field(default=None, description="HH:MM 24h local; null with end=null means all day.")
    end: str | None = Field(default=None, description="HH:MM 24h local; 24:00 allowed for midnight.")

    @field_validator("days")
    @classmethod
    def _days(cls, v: list[str]) -> list[str]:
        bad = [d for d in v if d not in DAY_CODES]
        if bad:
            raise ValueError(f"unknown day codes {bad}; use {DAY_CODES}")
        return v

    @field_validator("start", "end")
    @classmethod
    def _hhmm(cls, v: str | None) -> str | None:
        if v is not None and not _HHMM.match(v):
            raise ValueError(f"time must be HH:MM 24h, got {v!r}")
        return v

    @model_validator(mode="after")
    def _both_or_neither(self) -> TimeWindowObs:
        if (self.start is None) != (self.end is None):
            raise ValueError("start and end must both be set, or both null for all day")
        return self


class SignPanel(DomainModel):
    panel_index: int = Field(ge=0, description="0 = top panel of the stack.")
    raw_text: str = Field(description="Verbatim visible text; use [?] for unreadable characters.")
    kind: PanelKind
    arrow: Arrow = Arrow.NONE
    legibility: Legibility
    applies_at_all_times: bool = Field(
        default=False,
        description="True only if the sign says so (e.g. 'ANYTIME') or shows no hours by design.",
    )
    windows: list[TimeWindowObs] = Field(default_factory=list)
    price_per_hour_cents: int | None = Field(default=None, ge=0, le=10_000)
    max_stay_minutes: int | None = Field(default=None, gt=0, le=7 * 24 * 60)
    exempt_permits: list[str] = Field(default_factory=list, description="e.g. 'Area R' in 'except Area R permits'.")
    applies_to_vehicles: list[VehicleCategory] = Field(default_factory=list)
    effective_from: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    effective_to: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    except_holidays: bool | None = Field(default=None, description="True if the sign states holidays exempt.")
    unreadable_parts: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _consistency(self) -> SignPanel:
        if self.applies_at_all_times and self.windows:
            raise ValueError("applies_at_all_times and windows are mutually exclusive")
        if self.legibility is Legibility.CLEAR and self.unreadable_parts:
            raise ValueError("clear panels cannot list unreadable parts")
        return self


class SignObservation(DomainModel):
    panels: list[SignPanel] = Field(default_factory=list)
    meter_or_zone_ids: list[str] = Field(default_factory=list)
    sign_stack_complete: Completeness = Field(
        description="Is the whole pole visible, top to bottom, with nothing cut off?"
    )
    is_parking_sign_photo: bool = Field(description="False if the photo shows no parking regulation at all.")
    notes: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def _unique_indices(self) -> SignObservation:
        idx = [p.panel_index for p in self.panels]
        if len(idx) != len(set(idx)):
            raise ValueError("panel_index values must be unique")
        return self
