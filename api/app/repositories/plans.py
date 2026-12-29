"""Cycles and block templates — the plan definitions (rarely written, read often)."""

import uuid

from boto3.dynamodb.conditions import Attr, Key

from ..domain import BlockTemplate, Cycle
from ..dynamo import ConflictError, from_item, query_all, table, to_item


def put_cycle(cycle: Cycle) -> Cycle:
    table("cycles").put_item(Item=to_item(cycle))
    return cycle


def list_cycles(user_id: uuid.UUID) -> list[Cycle]:
    items = query_all(table("cycles"), KeyConditionExpression=Key("user_id").eq(str(user_id)))
    return [from_item(Cycle, i) for i in items]


def find_cycle_by_label(user_id: uuid.UUID, label: str) -> Cycle | None:
    return next((c for c in list_cycles(user_id) if c.label == label), None)


def put_template(template: BlockTemplate) -> BlockTemplate:
    template.weeks.sort(key=lambda w: w.week_number)
    table("block_templates").put_item(Item=to_item(template))
    return template


def replace_template(template: BlockTemplate) -> BlockTemplate:
    """Save an edit to a template read earlier. ConflictError if it has changed since."""
    tbl = table("block_templates")
    unchanged = Attr("version").eq(template.version)
    if template.version == 0:  # saved before templates had versions
        unchanged |= Attr("version").not_exists() & Attr("template_id").exists()
    updated = template.model_copy(update={"version": template.version + 1})
    try:
        tbl.put_item(Item=to_item(updated), ConditionExpression=unchanged)
    except tbl.meta.client.exceptions.ConditionalCheckFailedException as exc:
        raise ConflictError from exc
    return updated


def get_template(user_id: uuid.UUID, template_id: uuid.UUID) -> BlockTemplate | None:
    item = (
        table("block_templates")
        .get_item(
            Key={"user_id": str(user_id), "template_id": str(template_id)}, ConsistentRead=True
        )
        .get("Item")
    )
    return from_item(BlockTemplate, item) if item else None


def list_templates(user_id: uuid.UUID) -> list[BlockTemplate]:
    items = query_all(
        table("block_templates"), KeyConditionExpression=Key("user_id").eq(str(user_id))
    )
    return [from_item(BlockTemplate, i) for i in items]


def find_template_by_name(user_id: uuid.UUID, name: str) -> BlockTemplate | None:
    return next((t for t in list_templates(user_id) if t.name == name), None)
