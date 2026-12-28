import uuid

from boto3.dynamodb.conditions import Key

from ..domain import User
from ..dynamo import from_item, table, to_item


def put(user: User) -> User:
    table("users").put_item(Item=to_item(user))
    return user


def get(user_id: uuid.UUID) -> User | None:
    # Consistent, unlike the cognito_sub index: edits to a user start from this read.
    item = table("users").get_item(Key={"user_id": str(user_id)}, ConsistentRead=True).get("Item")
    return from_item(User, item) if item else None


def get_by_cognito_sub(cognito_sub: str) -> User | None:
    items = table("users").query(
        IndexName="cognito_sub-index", KeyConditionExpression=Key("cognito_sub").eq(cognito_sub)
    )["Items"]
    return from_item(User, items[0]) if items else None
