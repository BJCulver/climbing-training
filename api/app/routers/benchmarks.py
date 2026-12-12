from fastapi import APIRouter, Depends, HTTPException

from ..auth import current_user
from ..domain import TestCheckpoint, TestResult, User
from ..repositories import benchmarks as benchmarks_repo
from ..schemas import TestCheckpointRead, TestResultCreate, TestResultRead

router = APIRouter(prefix="/benchmarks", tags=["benchmarks"])


@router.get("/checkpoints", response_model=list[TestCheckpointRead])
def list_checkpoints(user: User = Depends(current_user)) -> list[TestCheckpoint]:
    return benchmarks_repo.list_checkpoints(user.user_id)


@router.post("/results", response_model=TestResultRead, status_code=201)
def record_result(body: TestResultCreate, user: User = Depends(current_user)) -> TestResult:
    if benchmarks_repo.get_checkpoint(user.user_id, body.checkpoint_id) is None:
        raise HTTPException(status_code=422, detail="checkpoint_id does not exist")
    return benchmarks_repo.put_result(TestResult(user_id=user.user_id, **body.model_dump()))


@router.get("/results", response_model=list[TestResultRead])
def list_results(
    test_name: str | None = None, user: User = Depends(current_user)
) -> list[TestResult]:
    return benchmarks_repo.list_results(user.user_id, test_name=test_name)
