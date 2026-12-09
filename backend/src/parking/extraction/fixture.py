"""Offline extractor: returns the labelled ground truth for known photos (matched by SHA-256 of the bytes).

Used for development, tests and pipeline demos without a model provider. Results are marked simulated.
Unknown photos yield an error result — never an empty observation (which could read as "no signs").
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from parking.extraction.base import ExtractionResult
from parking.extraction.prompt import PROMPT_VERSION
from parking.extraction.sign_cases import load_sign_cases


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class FixtureExtractor:
    name = "fixture"

    def __init__(self, by_hash: dict[str, dict[str, Any]] | None = None) -> None:
        self._by_hash: dict[str, dict[str, Any]] = dict(by_hash or {})

    @classmethod
    def from_directories(cls, cases_dir: Path, photos_dir: Path) -> FixtureExtractor:
        """Index every labelled sign case whose photo file is present locally."""
        by_hash: dict[str, dict[str, Any]] = {}
        for case in load_sign_cases(cases_dir):
            photo = case.get("photo")
            if photo and (photos_dir / photo).is_file():
                by_hash[sha256_hex((photos_dir / photo).read_bytes())] = case["truth"]
        return cls(by_hash)

    def register(self, image: bytes, observation: dict[str, Any]) -> None:
        self._by_hash[sha256_hex(image)] = observation

    def extract(self, image: bytes, media_type: str, photo_id: str) -> ExtractionResult:
        truth = self._by_hash.get(sha256_hex(image))
        return ExtractionResult(
            provider="fixture",
            model="ground-truth-replay",
            prompt_version=PROMPT_VERSION,
            raw_output=truth,
            error=None if truth is not None else "no labelled fixture for this photo",
            simulated=True,
        )
