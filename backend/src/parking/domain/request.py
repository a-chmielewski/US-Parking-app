"""Check request: what the user observed, where, for which stay and vehicle (product brief §3)."""

from __future__ import annotations

from enum import StrEnum

from pydantic import AwareDatetime, Field, model_validator

from parking.domain.common import DomainModel, GeoPoint, LocalizedInterval, StreetSide, VehicleCategory


class PhotoRole(StrEnum):
    SIGN_CLOSEUP = "sign_closeup"
    SIGN_STACK_WIDE = "sign_stack_wide"
    SURROUNDINGS = "surroundings"
    METER = "meter"
    SPACE_OR_ZONE_ID = "space_or_zone_id"
    LOT_ENTRANCE = "lot_entrance"
    CURB_MARKING = "curb_marking"
    OTHER = "other"


class PhotoRef(DomainModel):
    """Reference to an uploaded photo. Image bytes live in object storage, never in the DB or logs."""

    photo_id: str
    role: PhotoRole = PhotoRole.OTHER
    captured_at: AwareDatetime | None = None


class DeviceFix(DomainModel):
    """Where the *phone* was. Not necessarily where the vehicle is."""

    point: GeoPoint
    accuracy_m: float | None = Field(default=None, ge=0)
    captured_at: AwareDatetime


class VehicleLocation(DomainModel):
    """Where the *vehicle* is, as confirmed or adjusted by the user."""

    point: GeoPoint
    street_side: StreetSide = StreetSide.UNKNOWN
    user_confirmed: bool = False
    selected_place_id: str | None = None


class VehicleProfile(DomainModel):
    """Default: ordinary passenger vehicle, no permits. Shown to the user and editable — never silent."""

    category: VehicleCategory = VehicleCategory.PASSENGER
    permits: list[str] = Field(default_factory=list, description="Permit names as they appear on signs, e.g. 'Area R'.")
    accessible_parking_placard: bool = False
    customer_or_guest_of: str | None = Field(default=None, description="For private-lot validation conditions.")


class SideOfSign(StrEnum):
    """Where the vehicle is relative to the sign pole, as seen by someone *facing* the sign."""

    LEFT = "left"
    RIGHT = "right"
    UNKNOWN = "unknown"


class CheckRequest(DomainModel):
    photos: list[PhotoRef] = Field(default_factory=list, max_length=6)
    device_fix: DeviceFix | None = None
    vehicle_location: VehicleLocation | None = None
    stay: LocalizedInterval = Field(
        description="Arrival → intended departure, interpreted in the parking location's time zone."
    )
    vehicle: VehicleProfile = Field(default_factory=VehicleProfile)
    side_of_sign: SideOfSign = Field(
        default=SideOfSign.UNKNOWN, description="Resolves arrows; asked only when arrows matter."
    )
    user_confirms_only_signs: bool = Field(
        default=False,
        description="User states the photographed sign stack is the only one governing their space. "
        "Required (with a complete, legible stack) before a photo-only check may say allowed/not required.",
    )
    notes: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def _needs_some_evidence(self) -> CheckRequest:
        if not self.photos and self.vehicle_location is None and self.device_fix is None:
            raise ValueError("provide at least one photo or a location")
        return self
