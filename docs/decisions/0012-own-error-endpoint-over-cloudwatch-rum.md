# 0012 — Our own error endpoint over CloudWatch RUM

**Context:** Errors in the web app happen in the browser, so nobody heard about them. They needed to reach CloudWatch, where the alarms are. AWS has a product for this, CloudWatch RUM. The alternative was a small route on the existing API.

**Decision:** The web app sends bugs to `POST /client-errors`, which writes them to the API's log. A metric filter and alarm treat them like any other failure.

**Why:** It's a few dozen lines and reuses the sign-in, log and alarms already here. RUM needs its own library in the app, and a way for browsers to send to AWS without signing in: usually a Cognito identity pool with a guest role. It also measures page speed and visits, which one person's training log doesn't need.

**Cost accepted:** Reports need a signed-in user, so errors before or during sign-in only reach the browser's console. RUM would catch those. Stack traces come from the minified build. We decide what counts as a bug (`web/src/lib/report.ts`) and limit how often it's called. If sign-in problems or page speed start to matter, reconsider RUM.
