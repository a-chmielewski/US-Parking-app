"""Run the configured extractor over labelled sign cases and print per-field accuracy.

    uv run python scripts/eval_extraction.py            # uses PARKING_EXTRACTOR (default: fixture)

With the fixture extractor this only checks the plumbing (it replays the labels). It becomes meaningful once a
real model adapter is configured and real photos are in fixtures/photos/.
"""

from parking.api.deps import get_extractor
from parking.evaluation.extraction_eval import evaluate_extractor
from parking.settings import get_settings

if __name__ == "__main__":
    s = get_settings()
    extractor = get_extractor()
    report = evaluate_extractor(extractor, s.sign_cases_dir, s.fixture_photos_dir)
    print(f"extractor: {extractor.name}")
    print("\n".join(report.lines()))
    for m in report.mismatches[:50]:
        print("  mismatch:", m)
