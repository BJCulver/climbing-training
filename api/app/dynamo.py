"""
DynamoDB plumbing shared by every repository: table lookup, and
conversion between Pydantic models and DynamoDB items. boto3's resource
API rejects Python floats (it wants Decimal) and returns every number as
Decimal, so both directions need a translation step.
"""

from collections.abc import Iterator
from decimal import Decimal
from functools import lru_cache
from typing import Any, TypeVar

import boto3
from pydantic import BaseModel

from .config import get_settings

M = TypeVar("M", bound=BaseModel)


@lru_cache
def dynamodb():
    settings = get_settings()
    return boto3.resource(
        "dynamodb",
        region_name=settings.aws_region,
        endpoint_url=settings.aws_endpoint_url_dynamodb or None,
    )


def table(logical_name: str):
    """`table("sessions")` -> the boto3 Table named by TABLE_SESSIONS."""
    return dynamodb().Table(getattr(get_settings(), f"table_{logical_name}"))


def reset_clients() -> None:
    """Drop cached boto3 resources/settings — tests call this between moto contexts."""
    dynamodb.cache_clear()
    get_settings.cache_clear()


def _to_ddb(value: Any) -> Any:
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: _to_ddb(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_to_ddb(v) for v in value]
    return value


def _from_ddb(value: Any) -> Any:
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, dict):
        return {k: _from_ddb(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_from_ddb(v) for v in value]
    return value


def to_item(model: BaseModel, **keys: str) -> dict:
    """Model -> DynamoDB item, plus any extra key attributes (e.g. date_sk=...)."""
    return _to_ddb({**model.model_dump(mode="json"), **keys})


def from_item(model_cls: type[M], item: dict) -> M:
    return model_cls.model_validate(_from_ddb(item))


class ConflictError(Exception):
    """The item changed since it was read, so nothing was written."""


def write_together(writes: list[dict]) -> None:
    """All of these writes or none (DynamoDB allows 100). ConflictError if a condition fails."""
    client = dynamodb().meta.client
    try:
        client.transact_write_items(TransactItems=writes)
    except client.exceptions.TransactionCanceledException as exc:
        codes = {r["Code"] for r in exc.response["CancellationReasons"]}
        if codes & {"ConditionalCheckFailed", "TransactionConflict"}:
            raise ConflictError from exc
        raise


def query_all(tbl, **kwargs) -> Iterator[dict]:
    """Query, following LastEvaluatedKey so callers never silently get page 1 only."""
    while True:
        response = tbl.query(**kwargs)
        yield from response["Items"]
        last = response.get("LastEvaluatedKey")
        if not last:
            return
        kwargs["ExclusiveStartKey"] = last
