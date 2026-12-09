"""Labelled sign cases (fixtures/signs/*.yaml): photo, provenance/licence, and ground-truth observation.

    - id: unique-id
      photo: some-file.jpg            # in fixtures/photos/ (gitignored); may be absent locally
      source:
        kind: wikimedia | own | contributed | synthetic | illustrative
        url: https://...              # where it came from
        license: CC BY-SA 4.0         # must allow our use; record before adding
        attribution: "Author name"
      location_hint: {city: San Francisco, state: CA, time_zone: America/Los_Angeles}
      truth: { ... SignObservation ... }   # reviewed by a person, not copied from model output
      review: {labelled_by: initials, reviewed_by: initials, notes: ...}

`illustrative` cases have no photo; they document the format and exercise the interpreter.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from parking.extraction.schema import SignObservation


def load_sign_cases(directory: Path) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    if not directory.is_dir():
        return cases
    for path in sorted(directory.glob("*.yaml")):
        for case in yaml.safe_load(path.read_text(encoding="utf-8")) or []:
            case["_file"] = path.name
            SignObservation.model_validate(case["truth"])  # labels must satisfy the schema too
            cases.append(case)
    ids = [c["id"] for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate sign case ids")
    return cases
