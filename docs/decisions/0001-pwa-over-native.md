# 0001 — Mobile-first PWA over a native app

**Context:** Needed a mobile interface for voice-memo/text session logging. Ben has strong full-stack web experience but has never built a mobile app.

**Decision:** Build a React PWA (installable, browser mic via MediaRecorder) rather than a native app (Expo/React Native).

**Why:** Reuses 100% of existing web skills, no app-store review/signing needed to start, and browser mic capture is sufficient for the voice-memo use case. If native distribution is ever wanted, Capacitor can wrap the same React UI later with near-zero rework — the backend, data model, and UI are all unaffected by that choice, so starting with a PWA doesn't foreclose it.
