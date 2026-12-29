"""
sessions: PK session_id (the AI pipeline looks sessions up by bare id).
GSI user_date-index (user_id, date_sk = "<date>#<session_id>") serves
"list a user's sessions by date".
"""

import uuid
from collections.abc import Collection, Iterable

from boto3.dynamodb.conditions import Attr, Key

from ..domain import AiStatus, Session, WorkoutEntry
from ..dynamo import ConflictError, from_item, query_all, table, to_item, write_together
from . import workouts as workouts_repo


def _item(session: Session) -> dict:
    return to_item(session, date_sk=f"{session.date.isoformat()}#{session.session_id}")


def put(session: Session) -> Session:
    table("sessions").put_item(Item=_item(session))
    return session


def create(session: Session) -> Session:
    """ConflictError if a session with this id already exists."""
    tbl = table("sessions")
    try:
        tbl.put_item(Item=_item(session), ConditionExpression=Attr("session_id").not_exists())
    except tbl.meta.client.exceptions.ConditionalCheckFailedException as exc:
        raise ConflictError from exc
    return session


def replace(
    session: Session,
    *,
    if_status: Collection[AiStatus],
    remove: Iterable[WorkoutEntry] = (),
    add: Iterable[WorkoutEntry] = (),
) -> Session:
    """
    Save a session and its measurements in one step, only if it still exists
    with one of these statuses. Otherwise nothing changes and this raises
    ConflictError: someone confirmed, discarded or already processed it.
    """
    statuses = {f":s{i}": status.value for i, status in enumerate(if_status)}
    write_together(
        [
            {
                "Put": {
                    "TableName": table("sessions").name,
                    "Item": _item(session),
                    "ConditionExpression": f"ai_status IN ({', '.join(statuses)})",
                    "ExpressionAttributeValues": statuses,
                }
            },
            *(workouts_repo.delete_request(e) for e in remove),
            *(workouts_repo.put_request(e) for e in add),
        ]
    )
    return session


def get(session_id: uuid.UUID) -> Session | None:
    item = (
        table("sessions")
        .get_item(Key={"session_id": str(session_id)}, ConsistentRead=True)
        .get("Item")
    )
    return from_item(Session, item) if item else None


def list_for_user(user_id: uuid.UUID, *, newest_first: bool = True) -> list[Session]:
    items = query_all(
        table("sessions"),
        IndexName="user_date-index",
        KeyConditionExpression=Key("user_id").eq(str(user_id)),
        ScanIndexForward=not newest_first,
    )
    return [from_item(Session, i) for i in items]


def delete(session_id: uuid.UUID) -> None:
    table("sessions").delete_item(Key={"session_id": str(session_id)})
