"""
test_checkpoints: PK user_id, SK checkpoint_sk = "<planned_date>#<checkpoint_id>".
test_results:     PK user_id, SK result_sk = "<test_name>#<recorded_date>#<result_id>"
                  so "all results for test X over time" is begins_with(test_name#).
"""

import uuid

from boto3.dynamodb.conditions import Key

from ..domain import TestCheckpoint, TestResult
from ..dynamo import from_item, query_all, table, to_item


def put_checkpoint(checkpoint: TestCheckpoint) -> TestCheckpoint:
    table("test_checkpoints").put_item(
        Item=to_item(
            checkpoint,
            checkpoint_sk=f"{checkpoint.planned_date.isoformat()}#{checkpoint.checkpoint_id}",
        )
    )
    return checkpoint


def list_checkpoints(user_id: uuid.UUID) -> list[TestCheckpoint]:
    items = query_all(
        table("test_checkpoints"), KeyConditionExpression=Key("user_id").eq(str(user_id))
    )
    return [from_item(TestCheckpoint, i) for i in items]


def get_checkpoint(user_id: uuid.UUID, checkpoint_id: uuid.UUID) -> TestCheckpoint | None:
    """A handful of checkpoints per cycle — scanning one user's partition is fine."""
    return next((c for c in list_checkpoints(user_id) if c.checkpoint_id == checkpoint_id), None)


def put_result(result: TestResult) -> TestResult:
    recorded = result.recorded_date.isoformat() if result.recorded_date else ""
    table("test_results").put_item(
        Item=to_item(result, result_sk=f"{result.test_name}#{recorded}#{result.result_id}")
    )
    return result


def list_results(user_id: uuid.UUID, test_name: str | None = None) -> list[TestResult]:
    condition = Key("user_id").eq(str(user_id))
    if test_name is not None:
        # Trailing "#" so "Bodyweight" doesn't also match a hypothetical "Bodyweight Max".
        condition = condition & Key("result_sk").begins_with(f"{test_name}#")
    items = query_all(table("test_results"), KeyConditionExpression=condition)
    return [from_item(TestResult, i) for i in items]
