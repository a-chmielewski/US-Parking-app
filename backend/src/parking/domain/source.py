"""Source registry: what each evidence source is, covers, and may be used for (product brief §6)."""

from __future__ import annotations

from enum import StrEnum

from pydantic import AwareDatetime, Field, HttpUrl

from parking.domain.common import DomainModel, ParkingContext


class SourceType(StrEnum):
    MUNICIPAL_DATASET = "municipal_dataset"
    OFFICIAL_NOTICE = "official_notice"
    COMMERCIAL_PROVIDER = "commercial_provider"
    PAYMENT_OPERATOR = "payment_operator"
    OPENSTREETMAP = "openstreetmap"
    USER_PHOTO = "user_photo"
    USER_SUBMISSION = "user_submission"
    STREET_IMAGERY = "street_imagery"


class AccessStatus(StrEnum):
    """Documentation existing is not integration readiness."""

    DOCUMENTED_ONLY = "documented_only"
    SAMPLE_OBTAINED = "sample_obtained"
    INTEGRATED = "integrated"
    UNAVAILABLE = "unavailable"


class SourceHealth(StrEnum):
    OK = "ok"
    DEGRADED = "degraded"
    FAILING = "failing"
    UNKNOWN = "unknown"


class FieldReliability(DomainModel):
    """Measured reliability for one field in one jurisdiction. Reliability is never a single global scalar."""

    jurisdiction: str
    field: str = Field(examples=["hourly_rate", "temporary_restrictions"])
    evaluated_cases: int = Field(ge=0)
    error_rate: float | None = Field(default=None, ge=0, le=1)
    notes: str | None = None


class SourceRegistryEntry(DomainModel):
    source_id: str = Field(pattern=r"^[a-z0-9_.-]+$", examples=["sf.meter_policies"])
    name: str
    source_type: SourceType
    responsible_party: str = Field(description="Authority or operator responsible for the data.")
    documentation_url: HttpUrl | None = None

    coverage_description: str
    jurisdictions: list[str] = Field(default_factory=list)
    parking_contexts: list[ParkingContext] = Field(default_factory=list)

    fields_supplied: list[str] = Field(default_factory=list)
    known_omissions: list[str] = Field(default_factory=list)
    stable_identifiers: list[str] = Field(
        default_factory=list,
        description="Identifier kinds offered: meter_id, zone_id, sign_id, blockface_id…",
    )
    spatial_resolution: str | None = None

    access_status: AccessStatus = AccessStatus.DOCUMENTED_ONLY
    update_cadence: str | None = Field(default=None, description="As published by the source; not verified.")
    historical_semantics: str | None = Field(
        default=None, description="How effective dates / removed records are represented."
    )
    upstream_source_ids: list[str] = Field(
        default_factory=list, description="Sources this one copies from; copies are not independent evidence."
    )

    license: str | None = None
    attribution: str | None = None
    usage_rights_verified: bool = False

    health: SourceHealth = SourceHealth.UNKNOWN
    health_checked_at: AwareDatetime | None = None
    fallback_behavior: str = "Report the source as unavailable; never treat as absence of restrictions."
    measured_reliability: list[FieldReliability] = Field(default_factory=list)
