from fastapi import FastAPI
from mangum import Mangum

from .routers import (
    benchmarks,
    client_errors,
    me,
    plan,
    schedule,
    session_types,
    sessions,
    uploads,
    workouts,
)

app = FastAPI(title="Climbing Training API")

app.include_router(sessions.router)
app.include_router(session_types.router)
app.include_router(workouts.router)
app.include_router(schedule.router)
app.include_router(plan.router)
app.include_router(benchmarks.router)
app.include_router(uploads.router)
app.include_router(me.router)
app.include_router(client_errors.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


# Lambda entry point (infra/modules/api sets handler = "app.main.handler").
handler = Mangum(app)
