"""
Key schemas for the 8 tables, mirroring infra/modules/data/main.tf, so
tests (via moto) and local dev (via DynamoDB Local) create the same
shapes Terraform does. tests/test_table_specs.py fails if this drifts
from the Terraform.

Local dev:
    AWS_ENDPOINT_URL_DYNAMODB=http://localhost:8001 python -m scripts.local_tables
"""

from typing import Any

from app.config import get_settings

# logical name -> (hash key, range key | None, [GSIs as (name, hash, range | None)])
TABLE_SPECS: dict[str, tuple[str, str | None, list[tuple[str, str, str | None]]]] = {
    "users": ("user_id", None, [("cognito_sub-index", "cognito_sub", None)]),
    "cycles": ("user_id", "cycle_id", []),
    "block_templates": ("user_id", "template_id", []),
    "schedule_weeks": ("user_id", "week_start_date", []),
    "sessions": ("session_id", None, [("user_date-index", "user_id", "date_sk")]),
    "workout_entries": ("user_id", "date_sk", [("exercise-index", "user_id", "exercise_sk")]),
    "test_checkpoints": ("user_id", "checkpoint_sk", []),
    "test_results": ("user_id", "result_sk", []),
}


def _key_schema(hash_key: str, range_key: str | None) -> list[dict[str, str]]:
    schema = [{"AttributeName": hash_key, "KeyType": "HASH"}]
    if range_key:
        schema.append({"AttributeName": range_key, "KeyType": "RANGE"})
    return schema


def create_tables(dynamodb: Any) -> None:
    settings = get_settings()
    for logical, (hash_key, range_key, gsis) in TABLE_SPECS.items():
        attrs = {hash_key, *([range_key] if range_key else [])}
        for _, gsi_hash, gsi_range in gsis:
            attrs |= {gsi_hash, *([gsi_range] if gsi_range else [])}

        kwargs: dict[str, Any] = {
            "TableName": getattr(settings, f"table_{logical}"),
            "KeySchema": _key_schema(hash_key, range_key),
            "AttributeDefinitions": [
                {"AttributeName": a, "AttributeType": "S"} for a in sorted(attrs)
            ],
            "BillingMode": "PAY_PER_REQUEST",
        }
        if gsis:
            kwargs["GlobalSecondaryIndexes"] = [
                {
                    "IndexName": name,
                    "KeySchema": _key_schema(gsi_hash, gsi_range),
                    "Projection": {"ProjectionType": "ALL"},
                }
                for name, gsi_hash, gsi_range in gsis
            ]
        dynamodb.create_table(**kwargs)


if __name__ == "__main__":
    import boto3

    create_tables(boto3.resource("dynamodb", region_name=get_settings().aws_region))
    print("Created tables:", ", ".join(TABLE_SPECS))
