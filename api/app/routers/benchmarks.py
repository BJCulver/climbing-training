import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from ..db import get_db
from ..models import TestCheckpoint, TestResult
from ..schemas import TestCheckpointRead, TestResultCreate, TestResultRead

router = APIRouter(prefix="/benchmarks", tags=["benchmarks"])


@router.get("/checkpoints", response_model=list[TestCheckpointRead])
def list_checkpoints(
    user_id: uuid.UUID,  # TODO(Phase 1): from the authenticated-user dependency
    db: DbSession = Depends(get_db),
) -> list[TestCheckpoint]:
    stmt = (
        select(TestCheckpoint)
        .where(TestCheckpoint.user_id == user_id)
        .order_by(TestCheckpoint.planned_date)
    )
    return list(db.execute(stmt).scalars())


@router.post("/results", response_model=TestResultRead, status_code=201)
def record_result(
    body: TestResultCreate,
    user_id: uuid.UUID,  # TODO(Phase 1): from the authenticated-user dependency
    db: DbSession = Depends(get_db),
) -> TestResult:
    result = TestResult(user_id=user_id, **body.model_dump())
    db.add(result)
    db.commit()
    db.refresh(result)
    return result


@router.get("/results", response_model=list[TestResultRead])
def list_results(
    user_id: uuid.UUID,  # TODO(Phase 1): from the authenticated-user dependency
    test_name: str | None = None,
    db: DbSession = Depends(get_db),
) -> list[TestResult]:
    stmt = select(TestResult).where(TestResult.user_id == user_id)
    if test_name:
        stmt = stmt.where(TestResult.test_name == test_name)
    stmt = stmt.order_by(TestResult.recorded_date)
    return list(db.execute(stmt).scalars())
