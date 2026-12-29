# 0012 — Our own error endpoint over CloudWatch RUM

**Context:** Errors in the web app happen in the browser, so nobody heard about them. They needed to reach CloudWatch, where the alarms are. AWS has a product for this, CloudWatch RUM. The alternative was a small route on the existing API.

**Decision:** The web app sends bugs to `POST /client-errors`, which writes them to the API's log. A metric filter and alarm treat them like any other failure.

**Why:** It's a few dozen lines and reuses the sign-in, log and alarms already here. RUM shows how an app behaves for its visitors; this app mostly needs to know when something breaks.

| | CloudWatch RUM | Our endpoint |
|---|---|---|
| Errors before sign-in | Sent straight away | Saved in the browser, sent after the next sign-in |
| Context | Pages visited, browser, device | Where it happened, message, stack |
| Page speed and visits | Yes, with dashboards | No |
| Added to the app | A library to keep updated | Nothing |
| Who can send | Anyone, usually through a Cognito identity pool's guest role | Signed-in users, rate limited |
| What it sends | Whatever goes wrong | Only what `web/src/lib/report.ts` counts as a bug |

Cost didn't decide it: RUM would be close to free at this size.

**Cost accepted:** If someone can never sign in, or never comes back, their error is never sent. A scheduled sign-in as the guest covers a complete outage (`infra/modules/guest-check`). Stack traces come from the minified build. Reconsider RUM, or a dedicated tool such as Sentry, if the app gets many users or page speed starts to matter.
