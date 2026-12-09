# U.S. Parking Assistant

Phone app for visitors to U.S. locations: photograph a parking sign/space, confirm location and intended stay, get told
(separately) whether parking is **permitted** and whether **payment** is required, with evidence and uncertainty.

Full context: `docs/product_brief.md` (domain, requirements) and `docs/technical_brief.md` (stack, phases, budget).
Read them before making design decisions. They distinguish confirmed requirements from proposals and open choices —
do not present open choices as settled.

## Layout

- `backend/` — Python 3.13, FastAPI, Pydantic v2, managed with `uv`. Package `parking` under `backend/src/`.
  - `parking/domain/` — domain records (Request, Place, Evidence, Rule, Decision, Coverage, Source registry).
  - `parking/engine/` — deterministic rule evaluation (no I/O, no model calls): schedule expansion,
    vehicle binding, suspensions, time limits, stay segmentation. Assumptions are documented in module docstrings.
  - `parking/extraction/` — provider-neutral sign-extraction schema (`schema.py`), versioned prompt (`prompt.py`),
    `SignExtractor` protocol + validation (`base.py`), offline `FixtureExtractor` (replays labels; simulated).
    Real model adapters implement `SignExtractor` and are selected via `PARKING_EXTRACTOR` in `settings.py`.
  - `parking/interpret/` — validated sign observations → Evidence + Rules (arrows, legibility, completeness).
  - `parking/pipeline.py` + `parking/decide.py` — check flow and user-facing Decision (explanation, next actions).
  - `parking/evaluation/` — rule-case checker (`rule_cases.py`) and extraction-vs-label comparison (`extraction_eval.py`).
  - `parking/api/` — HTTP routes (`/v1/photos`, `/v1/checks`). The Pydantic models are the authoritative API contract.
- `contract/openapi.json` — exported OpenAPI schema; the mobile TS client is generated from it. Regenerate after any
  API/model change: `cd backend && uv run python scripts/export_openapi.py`, then `cd mobile && npm run gen:api`.
- `mobile/` — Expo SDK 58 + React Native + TypeScript app (see `mobile/README.md` and `mobile/AGENTS.md`). API types
  in `mobile/src/api/schema.ts` are generated (`npm run gen:api`); never edit them by hand.
- `fixtures/cases/*.yaml` — hand-written rule-evaluation cases (format in `rule_cases.py` docstring). Add a
  case for every bug fixed or scenario supported.
- `fixtures/signs/*.yaml` — labelled sign photos (format in `extraction/sign_cases.py`); record source URL and
  licence for every real photo. `fixtures/photos/` holds the images (gitignored). `00_illustrative.yaml` is invented
  text for format/tests only — never count it in accuracy.
- `docs/` — briefs and design notes.

## Commands (from `backend/`)

- `uv sync` — install
- `uv run pytest` — tests
- `uv run ruff check . && uv run ruff format --check .` — lint/format
- `uv run python scripts/eval_extraction.py` — per-field extraction accuracy vs labelled signs
- `uv run uvicorn parking.main:app --reload --host 0.0.0.0` — dev server (use LAN IP from a phone; phone localhost ≠ laptop)

## Non-negotiable domain rules

1. **Never infer "free" or "permitted" from absence**: missing dataset row, empty/failed provider response, missing OSM
   tag, no sign in the photo, other parked cars, or a backend error/timeout. These yield `unknown`, never `not_required`/`allowed`.
2. **Permission and payment are independent outputs.** Paying never establishes permission to park.
3. **Evaluate the requested stay interval**, in the parking location's IANA time zone — not "now", not the phone's zone.
   Split the stay at every rule transition.
4. **Never average final verdicts.** Weight evidence *about facts*, filter for applicability, then evaluate rules
   deterministically. Many weak sources must not outvote a decisive applicable restriction. Copies of one upstream
   record are not independent confirmations.
5. **Model output is untrusted input.** The model extracts candidate observations into a strict schema; Python
   validates them and Python logic evaluates rules. Unreadable values stay unreadable — never invented.
6. **Keep timestamps distinct**: observed, retrieved, source-updated, effective-from/to, last-verified. Never fabricate
   one that a source did not provide.
7. **Contradictions are surfaced, not silently resolved.** Precedence (e.g. temporary signs) is jurisdiction-specific.
8. **Confidence is a category with reasons**, not an uncalibrated percentage.
9. Simulated/mock results must be labelled (`simulated: true`).

## Conventions

- All datetimes are timezone-aware; naive datetimes are rejected at the model boundary.
- Compare and subtract instants in UTC: Python uses wall-clock arithmetic for same-tzinfo datetimes (wrong across DST).
- Distances in meters via PostGIS geography, never raw degrees.
- Keep model providers and data-source adapters behind small interfaces so they are replaceable.
- No secrets, precise locations, or images in logs. No license plates collected.
- Don't add queues, orchestration, custom model training or paid infrastructure without a demonstrated need.
