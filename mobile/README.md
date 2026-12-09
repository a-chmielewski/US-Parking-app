# Parking Check — mobile app

Expo (SDK 58) + React Native + TypeScript, Expo Router, TanStack Query.

Flow: **Home → Photograph the sign → Your stay → Result**.

- `src/app/` — screens (`index`, `capture`, `details`, `result/[id]`).
- `src/api/` — `schema.ts` is generated from `../contract/openapi.json`; `client.ts` wraps fetch with timeouts and
  readable errors; `config.ts` picks the backend URL.
- `src/state/check-draft.tsx` — the in-progress check (photos, answers, idempotency key, fixed arrival time).
- `src/components/ui.tsx`, `src/theme.ts`, `src/lib/format.ts` — small UI kit, light/dark palette, formatting.

## Run on your phone (Expo Go, no build needed)

1. Start the backend so the phone can reach it (from `backend/`):
   ```powershell
   uv run uvicorn parking.main:app --host 0.0.0.0 --port 8000
   ```
2. Start Expo (from `mobile/`), then scan the QR code with Expo Go (Android) or the Camera app (iPhone):
   ```powershell
   npx expo start
   ```
   Phone and computer must be on the same Wi-Fi. The app calls the API on the same host Expo uses, port 8000.
   Windows Firewall may need to allow inbound connections to Python on port 8000.
   To use another server, set `EXPO_PUBLIC_API_URL`.

`npm run web` runs it in a browser (no camera in most desktop setups).

## Commands

- `npm run gen:api` — regenerate API types after backend model changes (export the OpenAPI schema first).
- `npm run typecheck` · `npx expo lint`
- Use `npx expo install <pkg>` to add dependencies (picks SDK-compatible versions).

## Known gaps (prototype)

- The stay's time zone is the phone's zone; it should come from the parking location (server-side lookup TODO).
- Arrival is "now" (when the check started); picking a past/future arrival isn't supported yet.
- No map for correcting the vehicle position yet; location is coordinates + accuracy only.
- Photos are resized and re-encoded to JPEG before upload; confirm on a device that no EXIF/GPS survives.
- Without a model provider the backend replays labelled fixtures, so real sign photos return "couldn't read".
