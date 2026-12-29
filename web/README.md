# web

React + TypeScript PWA (Vite). Talks to the `api/` backend; see `../docs/architecture.md`.

## Local dev

```
../scripts/setup.sh && source ../scripts/env.sh
npm run dev
```

Uses the live API and your real data (`.env`). For a local API, copy `.env.example` to `.env.local`.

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
npm run check:live     # sign in to the live site as the guest, as the scheduled check does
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

Needs JDK 21 (`JAVA_HOME`) and the Android SDK (`ANDROID_HOME`, platform 37). `scripts/setup.sh` doesn't install them. API URL and Cognito settings come from `.env` at build time, same as `npm run build`.

Inside the app, pages are served from `https://localhost`. Cognito's sign-in page loads in the same WebView (`server.allowNavigation` in `capacitor.config.ts`), so its redirect to `https://localhost/callback` lands back in the app. That origin must be in Terraform's `callback_urls`, `logout_urls` and `cors_allowed_origins` (it is, in `infra/envs/dev/variables.tf`).

## Layout

```
src/
  App.tsx         sign-in, navigation, the read-only banner
  lib/
    api.ts        typed client for the API
    errors.ts     the kinds of error the app expects
    report.ts     what to tell the person, and sending bugs to CloudWatch
    auth.ts       Cognito sign-in and token renewal
    recorder.ts   voice-note recording
    today.ts      today's date, and refreshing when the app is reopened
    details.ts    a session's number fields, to and from form text
    sessionTypes.ts  the user's session types: context, names, short codes
    calendar.ts, planGrid.ts  data shaping for History and Plan
  pages/
    ThisWeekPage  this week's targets and progress
    HistoryPage   calendar of done sessions, colored by pain or effort
    PlanPage      planned vs. done by week; edit targets
    LogPage       form, typed note and voice note
    ReviewPage    check, edit and confirm AI drafts
    TestsPage     benchmark test results
    SettingsPage  add, edit, hide and delete session types
  test/           vitest setup, mock API, recording mocks
```

## Dependency note

`npm audit` reports 4 moderate issues in `vite-plugin-pwa`'s build tooling, which isn't shipped to the browser. Its suggested fix is a breaking downgrade, so it's left alone until the plugin updates.
