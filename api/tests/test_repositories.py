"""Repository behaviors not already exercised through the API tests."""

import uuid
from decimal import Decimal

import pytest
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from app import dynamo
from app.domain import BlockTemplate, Prescription, TemplateWeek
from app.dynamo import _from_ddb, _to_ddb, query_all, table
from app.repositories import plans as plans_repo
from app.repositories import users as users_repo


def test_user_lookup_by_cognito_sub(sample_user):
    assert users_repo.get_by_cognito_sub(sample_user.cognito_sub) == sample_user
    assert users_repo.get_by_cognito_sub("nobody") is None


def test_user_get_round_trips(sample_user):
    assert users_repo.get(sample_user.user_id) == sample_user
    assert users_repo.get(uuid.uuid4()) is None


def test_template_weeks_are_stored_sorted(sample_user):
    template = BlockTemplate(
        user_id=sample_user.user_id,
        name="t",
        weeks=[
            TemplateWeek(week_number=2, prescription=Prescription(notes="b")),
            TemplateWeek(week_number=1, prescription=Prescription(notes="a")),
        ],
    )
    plans_repo.put_template(template)

    stored = plans_repo.get_template(sample_user.user_id, template.template_id)
    assert [w.week_number for w in stored.weeks] == [1, 2]
    assert plans_repo.get_template(sample_user.user_id, uuid.uuid4()) is None


def test_decimal_conversion_round_trips_nested_values():
    original = {"a": 1.5, "b": [2, 3.25], "c": {"d": 4}}
    stored = _to_ddb(original)
    assert stored == {"a": Decimal("1.5"), "b": [2, Decimal("3.25")], "c": {"d": 4}}
    back = _from_ddb(
        {"a": Decimal("1.5"), "b": [Decimal("2"), Decimal("3.25")], "c": {"d": Decimal("4")}}
    )
    assert back == original
    assert isinstance(back["c"]["d"], int)


def test_query_all_follows_pagination():
    """Small pages force LastEvaluatedKey; every item must still come back."""
    user_id = uuid.uuid4()
    tbl = table("cycles")
    for i in range(7):
        tbl.put_item(Item={"user_id": str(user_id), "cycle_id": f"c{i}"})

    items = list(query_all(tbl, KeyConditionExpression=Key("user_id").eq(str(user_id)), Limit=2))
    assert sorted(i["cycle_id"] for i in items) == [f"c{i}" for i in range(7)]


def test_the_env_file_can_redirect_the_database(monkeypatch, tmp_path):
    """boto3 reads only real environment variables, so .env has to go through Settings:
    without that, local work would use the live tables."""
    monkeypatch.delenv("AWS_ENDPOINT_URL_DYNAMODB")
    (tmp_path / ".env").write_text("AWS_ENDPOINT_URL_DYNAMODB=http://localhost:8001\n")
    monkeypatch.chdir(tmp_path)
    dynamo.reset_clients()
    assert dynamo.dynamodb().meta.client.meta.endpoint_url == "http://localhost:8001"


def test_a_refusal_that_is_not_a_conflict_is_not_mistaken_for_one():
    with pytest.raises(ClientError):
        dynamo.write_together([{"Put": {"TableName": "nope", "Item": {"id": "x"}}}])
