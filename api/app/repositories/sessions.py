"""
sessions: PK session_id (the AI pipeline looks sessions up by bare id).
GSI user_date-index (user_id, date_sk = "<date>#<session_id>") serves
"list a user's sessions by date".
"""

import uuid

from boto3.dynamodb.conditions import Key

from ..domain import Session
from ..dynamo import from_item, query_all, table, to_item


def put(session: Session) -> Session:
    table("sessions").put_item(
        Item=to_item(session, date_sk=f"{session.date.isoformat()}#{session.session_id}")
    )
    return session


def get(session_id: uuid.UUID) -> Session | None:
    item = table("sessions").get_item(Key={"session_id": str(session_id)}).get("Item")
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
