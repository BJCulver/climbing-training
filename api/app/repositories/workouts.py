"""
workout_entries: PK user_id, SK date_sk = "<date>#<entry_id>".
GSI exercise-index (user_id, exercise_sk = "<exercise>#<date>#<entry_id>")
serves "progression over time for one exercise" — the Dashboard query.
"""

import uuid

from boto3.dynamodb.conditions import Key

from ..domain import WorkoutEntry
from ..dynamo import from_item, query_all, table, to_item


def put(entry: WorkoutEntry) -> WorkoutEntry:
    day = entry.date.isoformat()
    table("workout_entries").put_item(
        Item=to_item(
            entry,
            date_sk=f"{day}#{entry.entry_id}",
            exercise_sk=f"{entry.exercise}#{day}#{entry.entry_id}",
        )
    )
    return entry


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
