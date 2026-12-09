# U.S. Parking Assistant

Photograph a parking sign, confirm where you parked and how long you'll stay, and get a clear answer:
**may I park here** and **do I need to pay** — with the evidence and what's still uncertain.

Status: M3 — mobile app (Expo) runs the full flow against the backend: photo → stay details → explained result. No model provider is connected yet: an offline fixture extractor replays labelled signs, and results are marked simulated.

## Roadmap

| Milestone | Scope |
|---|---|
| **M0** | Repo, `CLAUDE.md`, backend skeleton, Pydantic domain models, mock `/v1/checks`, OpenAPI export |
| M1 | Deterministic rule engine + fixture cases (time zones, DST, overnight, mid-stay transitions, permits, holidays) |
| M2 | Sign extraction adapter (photo-only mode, nationwide) + first labelled photo set |
| M3 | Expo mobile thin slice: camera → location/stay → result |
| M4 | PostGIS matching + first city dataset (location-backed mode) |
| M5 | Hosted POC (Render + Supabase), usage caps, evaluation report |

## Quick start (backend)

```powershell
cd backend
uv sync
uv run pytest
uv run uvicorn parking.main:app --reload --host 0.0.0.0
```

API docs at http://localhost:8000/docs.

Mobile app: see `mobile/README.md` (Expo Go on your phone, same Wi-Fi as the backend).

See `CLAUDE.md` for conventions and `docs/` for the product and technical briefs.
