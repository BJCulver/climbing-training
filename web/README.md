# web

React + TypeScript PWA (Vite). Talks to the `api/` backend; see `../docs/architecture.md`.

## Local dev

```
npm install
cp .env.example .env.local
npm run dev
```

## Tests

```
npm run test           # once
npm run test:watch     # watch mode
npm run coverage       # with coverage (same 85%/85%/85%/75% gate CI enforces)
```

API calls are mocked at the network boundary with MSW (`src/test/msw-handlers.ts`) — components call the real `lib/api.ts` functions, nothing component-level is stubbed. `MediaRecorder`/`getUserMedia` are mocked in `src/test/media-mocks.ts` since jsdom doesn't implement either.

## Build

```
npm run build    # tsc -b && vite build — also generates the PWA manifest/service worker
```

## Layout

```
src/
  lib/
    api.ts        typed client for the FastAPI backend
    recorder.ts   MediaRecorder wrapper for voice-memo capture
  pages/
    LogPage.tsx   manual logging form + recent sessions + voice-note recording
  test/           vitest setup, MSW server/handlers, MediaRecorder/getUserMedia mocks
```

## Known gaps (later phases, not yet done)

- No auth — `VITE_DEV_USER_ID` stands in for the signed-in user until the Cognito Hosted UI (OAuth2 Authorization Code + PKCE) flow is wired up.
- No Review page yet — the backend's AI-extraction pipeline (`api/app/services/extract.py`) writes a draft onto the `sessions` row, but there's no UI to show/confirm it, and no API endpoint to edit/confirm it either (both Phase 3 scope per the plan).
- No Dashboard/charts yet (Phase 4).

## Dependency note

`vite-plugin-pwa` pulls in `workbox-build`, which currently depends on vulnerable transitive versions of `glob`/`minimatch` (moderate severity, build-tooling-only — not shipped to the browser bundle). `npm audit fix --force` "fixes" this by downgrading to a much older `vite-plugin-pwa` that pulls in a *high*-severity `serialize-javascript` RCE instead — worse, not better. Left as-is; revisit when workbox-build updates its own dependency.
