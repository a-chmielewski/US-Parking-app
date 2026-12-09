"""Evidence: a raw observation or source record, with provenance and distinct timestamps (brief §7–8)."""

from __future__ import annotations

from enum import StrEnum

from pydantic import AwareDatetime, Field, HttpUrl

from parking.domain.common import DomainModel


class EvidenceKind(StrEnum):
    PHOTO_EXTRACTION = "photo_extraction"
    SOURCE_RECORD = "source_record"
    OFFICIAL_NOTICE = "official_notice"
    USER_STATEMENT = "user_statement"


class Applicability(StrEnum):
    """Result of the applicability filter. Unrelated records must not enter evaluation."""

    APPLIES = "applies"
    DOES_NOT_APPLY = "does_not_apply"
    UNCERTAIN = "uncertain"
    NOT_ASSESSED = "not_assessed"


class EvidenceTimestamps(DomainModel):
    """Kept distinct on purpose. Leave a field None when the source does not supply it — never invent."""

    observed_at: AwareDatetime | None = Field(
        default=None, description="When someone saw it at the curb/photo."
    )
    retrieved_at: AwareDatetime | None = Field(default=None, description="When we downloaded it.")
    source_updated_at: AwareDatetime | None = Field(default=None, description="Source's own update time.")
    effective_from: AwareDatetime | None = None
    effective_to: AwareDatetime | None = None
    last_verified_at: AwareDatetime | None = Field(
        default=None, description="Only if the source genuinely reports field verification."
    )


class ExtractionDetails(DomainModel):
    """For model-extracted evidence: what produced it, so results are reproducible."""

    provider: str
    model: str
    prompt_version: str
    photo_id: str
    region_hint: str | None = Field(default=None, description="Which sign/plate in the photo, if multiple.")
    unreadable_parts: list[str] = Field(default_factory=list)
    validation_errors: list[str] = Field(default_factory=list)


class QualityComponents(DomainModel):
    """Per-fact quality signals (0–1 heuristics, not calibrated probabilities). None = not assessed."""

    authority: float | None = Field(default=None, ge=0, le=1)
    spatial_precision: float | None = Field(default=None, ge=0, le=1)
    freshness: float | None = Field(default=None, ge=0, le=1)
    extraction_reliability: float | None = Field(default=None, ge=0, le=1)
    completeness: float | None = Field(default=None, ge=0, le=1)
    notes: list[str] = Field(default_factory=list)


class Evidence(DomainModel):
    evidence_id: str
    kind: EvidenceKind
    source_id: str = Field(description="Key into the source registry.")
    upstream_source_ids: list[str] = Field(
        default_factory=list, description="Origin of copied data; used to avoid double-counting."
    )
    raw_text: str | None = Field(default=None, description="Verbatim sign text / record excerpt.")
    raw_reference: str | None = Field(default=None, description="Record id, snapshot key, or photo id.")
    url: HttpUrl | None = None
    content_hash: str | None = None
    timestamps: EvidenceTimestamps = Field(default_factory=EvidenceTimestamps)
    extraction: ExtractionDetails | None = None
    place_id: str | None = None
    applicability: Applicability = Applicability.NOT_ASSESSED
    applicability_reasons: list[str] = Field(default_factory=list)
    quality: QualityComponents = Field(default_factory=QualityComponents)
