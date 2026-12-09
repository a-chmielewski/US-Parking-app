"""Place: the curb segment / space / facility a request is about, and how sure we are of the match."""

from __future__ import annotations

from enum import StrEnum

from pydantic import Field

from parking.domain.common import DomainModel, GeoPoint, IanaTimeZone, ParkingContext, StreetSide


class PlaceKind(StrEnum):
    CURB_SEGMENT = "curb_segment"
    SPACE = "space"
    PAYMENT_ZONE = "payment_zone"
    FACILITY = "facility"
    UNKNOWN = "unknown"


class MatchMethod(StrEnum):
    USER_CONFIRMED = "user_confirmed"
    IDENTIFIER_FROM_PHOTO = "identifier_from_photo"
    SPATIAL_PROXIMITY = "spatial_proximity"
    UNMATCHED = "unmatched"


class Place(DomainModel):
    place_id: str | None = Field(
        default=None, description="Internal id once matched to a known spatial entity."
    )
    kind: PlaceKind = PlaceKind.UNKNOWN
    context: ParkingContext = ParkingContext.UNKNOWN
    external_ids: dict[str, str] = Field(
        default_factory=dict, description="e.g. {'sf.meter_id': '...', 'nyc.order_no': '...'}"
    )
    representative_point: GeoPoint | None = None
    geometry_wkt: str | None = Field(
        default=None, description="WGS84 geometry; PostGIS is the source of truth."
    )
    street_side: StreetSide = StreetSide.UNKNOWN
    street_name: str | None = None
    jurisdiction: str | None = Field(default=None, examples=["US-CA-San Francisco"])
    managing_party: str | None = Field(default=None, description="Authority or operator that sets the rules.")
    time_zone: IanaTimeZone | None = None

    match_method: MatchMethod = MatchMethod.UNMATCHED
    match_uncertainty_m: float | None = Field(default=None, ge=0)
    alternative_place_ids: list[str] = Field(
        default_factory=list,
        description="Other plausible matches; non-empty means confirmation may be needed.",
    )
