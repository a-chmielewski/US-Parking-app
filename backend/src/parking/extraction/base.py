"""Extractor interface, result envelope, and validation of raw model output."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from pydantic import ValidationError

from parking.extraction.schema import SignObservation


@dataclass(frozen=True, slots=True)
class ExtractionResult:
    """Raw output plus metadata. `raw_output` is untrusted until validated."""

    provider: str
    model: str
    prompt_version: str
    raw_output: dict[str, Any] | None = None
    error: str | None = None
    simulated: bool = False
    latency_ms: int | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class ValidatedExtraction:
    result: ExtractionResult
    observation: SignObservation | None
    errors: list[str] = field(default_factory=list)


class SignExtractor(Protocol):
    """Implement one per model provider. Must not raise for model/network failures: return `error` instead."""

    name: str

    def extract(self, image: bytes, media_type: str, photo_id: str) -> ExtractionResult: ...


def validate_extraction(result: ExtractionResult) -> ValidatedExtraction:
    if result.error is not None or result.raw_output is None:
        return ValidatedExtraction(result, None, [result.error or "no output"])
    try:
        return ValidatedExtraction(result, SignObservation.model_validate(result.raw_output))
    except ValidationError as exc:
        errors = [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()]
        return ValidatedExtraction(result, None, errors)
