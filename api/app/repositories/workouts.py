"""
workout_entries: PK user_id, SK date_sk = "<date>#<entry_id>".
GSI exercise-index (user_id, exercise_sk = "<exercise>#<date>#<entry_id>")
serves "progression over time for one exercise" — no screen uses it yet.
"""

import uuid
from datetime import date

from boto3.dynamodb.conditions import Key

from ..domain import WorkoutEntry
from ..dynamo import from_item, query_all, table, to_item


def _key(entry: WorkoutEntry) -> dict:
    return {"user_id": str(entry.user_id), "date_sk": f"{entry.date.isoformat()}#{entry.entry_id}"}


def _item(entry: WorkoutEntry) -> dict:
    date_sk = _key(entry)["date_sk"]
    return to_item(entry, date_sk=date_sk, exercise_sk=f"{entry.exercise}#{date_sk}")


def put(entry: WorkoutEntry) -> WorkoutEntry:
    table("workout_entries").put_item(Item=_item(entry))
    return entry


def put_request(entry: WorkoutEntry) -> dict:
    """The same write, for dynamo.write_together."""
    return {"Put": {"TableName": table("workout_entries").name, "Item": _item(entry)}}


def delete_request(entry: WorkoutEntry) -> dict:
    return {"Delete": {"TableName": table("workout_entries").name, "Key": _key(entry)}}


def list_for_user(user_id: uuid.UUID, exercise: str | None = None) -> list[WorkoutEntry]:
    """Newest first. With `exercise`, uses the GSI rather than filtering the whole partition."""
    tbl = table("workout_entries")
    if exercise is None:
        items = query_all(
            tbl, KeyConditionExpression=Key("user_id").eq(str(user_id)), ScanIndexForward=False
        )
    else:
        items = query_all(
            tbl,
            IndexName="exercise-index",
            KeyConditionExpression=Key("user_id").eq(str(user_id))
            & Key("exercise_sk").begins_with(f"{exercise}#"),
            ScanIndexForward=False,
        )
    return [from_item(WorkoutEntry, i) for i in items]


def list_for_session(user_id: uuid.UUID, session_id: uuid.UUID, day: date) -> list[WorkoutEntry]:
    """A session's entries share its date, so this is one date-prefixed query, not a scan."""
    items = query_all(
        table("workout_entries"),
        KeyConditionExpression=Key("user_id").eq(str(user_id))
        & Key("date_sk").begins_with(f"{day.isoformat()}#"),
    )
    return [e for e in (from_item(WorkoutEntry, i) for i in items) if e.session_id == session_id]


def delete(entry: WorkoutEntry) -> None:
    table("workout_entries").delete_item(Key=_key(entry))
