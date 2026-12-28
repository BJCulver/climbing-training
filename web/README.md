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

End-to-end tests run the real app in Chrome against the real API, with AWS faked in memory (`../api/scripts/e2e_server.py`):

```
npm run e2e            # needs Chrome, and ../api/.venv set up (see ../api/README.md)
npm run e2e -- --ui    # step through them
```

They start their own servers on ports 8010 and 5183 with a fresh database, so they never touch your dev servers or a real AWS account. Everything else below is about the unit tests.

API calls are mocked at the network boundary with MSW (`src/test/msw-handlers.ts`) — components call the real `lib/api.ts` functions, nothing component-level is stubbed. `MediaRecorder`/`getUserMedia` are mocked in `src/test/media-mocks.ts` since jsdom doesn't implement either.

## Build

```
npm run build    # tsc -b && vite build — also generates the PWA manifest/service worker
```

## Android app (Capacitor)

The same React app, wrapped as an Android app (`android/`, appId `com.bjculver.climbing`).

```
npm run build:android                       # vite build --mode capacitor (no service worker) + cap sync
cd android && ./gradlew assembleDebug       # -> app/build/outputs/apk/debug/app-debug.apk
```

Needs JDK 21 (`JAVA_HOME`) and the Android SDK (`ANDROID_HOME`, platform 37). In this dev box they live in `~/.local/jdk/` and `~/Android/Sdk/`. API URL and Cognito settings come from `.env.local` at build time, same as `npm run build`.

Inside the app, pages are served from `https://localhost`. Cognito's sign-in page loads in the same WebView (`server.allowNavigation` in `capacitor.config.ts`), so its redirect to `https://localhost/callback` lands back in the app. That origin must be in Terraform's `callback_urls`, `logout_urls` and `cors_allowed_origins` (it is, in `infra/envs/dev/variables.tf`).

## Layout

```
src/
  lib/
    api.ts        typed client for the FastAPI backend
    recorder.ts   MediaRecorder wrapper for voice-memo capture
    sessionTypes.ts  the user's session types: context, names, short codes
  pages/
    LogPage.tsx   manual logging form + recent sessions + voice-note recording
    HistoryPage.tsx  week-by-day calendar of done sessions (type codes, colored by pain or effort)
    SettingsPage.tsx  add, edit, hide and delete session types
  test/           vitest setup, MSW server/handlers, MediaRecorder/getUserMedia mocks
```

## Known gaps (later phases, not yet done)

- No auth — `VITE_DEV_USER_ID` stands in for the signed-in user until the Cognito Hosted UI (OAuth2 Authorization Code + PKCE) flow is wired up.
- No Review page yet — the backend's AI-extraction pipeline (`api/app/services/extract.py`) writes a draft onto the `sessions` row, but there's no UI to show/confirm it, and no API endpoint to edit/confirm it either (both Phase 3 scope per the plan).
- No Dashboard/charts yet (Phase 4).

## Dependency note

`vite-plugin-pwa` pulls in `workbox-build`, which currently depends on vulnerable transitive versions of `glob`/`minimatch` (moderate severity, build-tooling-only — not shipped to the browser bundle). `npm audit fix --force` "fixes" this by downgrading to a much older `vite-plugin-pwa` that pulls in a *high*-severity `serialize-javascript` RCE instead — worse, not better. Left as-is; revisit when workbox-build updates its own dependency.
