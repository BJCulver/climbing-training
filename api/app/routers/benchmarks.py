import uuid

from fastapi import APIRouter, HTTPException

from ..domain import TestCheckpoint, TestResult
from ..repositories import benchmarks as benchmarks_repo
from ..schemas import TestCheckpointRead, TestResultCreate, TestResultRead

router = APIRouter(prefix="/benchmarks", tags=["benchmarks"])


@router.get("/checkpoints", response_model=list[TestCheckpointRead])
def list_checkpoints(
    user_id: uuid.UUID,  # TODO(Phase 1): from the authenticated-user dependency
) -> list[TestCheckpoint]:
    return benchmarks_repo.list_checkpoints(user_id)


@router.post("/results", response_model=TestResultRead, status_code=201)
def record_result(
    body: TestResultCreate,
    user_id: uuid.UUID,  # TODO(Phase 1): from the authenticated-user dependency
) -> TestResult:
    if benchmarks_repo.get_checkpoint(user_id, body.checkpoint_id) is None:
        raise HTTPException(status_code=422, detail="checkpoint_id does not exist")
    return benchmarks_repo.put_result(TestResult(user_id=user_id, **body.model_dump()))


@router.get("/results", response_model=list[TestResultRead])
def list_results(
    user_id: uuid.UUID,  # TODO(Phase 1): from the authenticated-user dependency
    test_name: str | None = None,
) -> list[TestResult]:
    return benchmarks_repo.list_results(user_id, test_name=test_name)
