"""
schedule_weeks: PK user_id, SK week_start_date (ISO strings sort
chronologically). See resolve_week for the one non-obvious query.
"""

import uuid
from datetime import date

from boto3.dynamodb.conditions import Key

from ..domain import ScheduleWeek
from ..dynamo import from_item, query_all, table, to_item


def put_week(week: ScheduleWeek) -> ScheduleWeek:
    table("schedule_weeks").put_item(Item=to_item(week))
    return week


def list_weeks(user_id: uuid.UUID) -> list[ScheduleWeek]:
    items = query_all(
        table("schedule_weeks"), KeyConditionExpression=Key("user_id").eq(str(user_id))
    )
    return [from_item(ScheduleWeek, i) for i in items]


def resolve_week(user_id: uuid.UUID, on_date: date) -> ScheduleWeek | None:
    """
    The week covering `on_date`, or None. DynamoDB can't express
    "start <= d <= end" in one key condition, so: take the latest week
    that *starts* on or before d, then check its end in code. This also
    correctly returns None for gaps between weeks, which the Google
    Sheet's approximate-match VLOOKUP this replaces did not.
    """
    response = table("schedule_weeks").query(
        KeyConditionExpression=Key("user_id").eq(str(user_id))
        & Key("week_start_date").lte(on_date.isoformat()),
        ScanIndexForward=False,
        Limit=1,
    )
    if not response["Items"]:
        return None
    week = from_item(ScheduleWeek, response["Items"][0])
    return week if week.week_end_date >= on_date else None
