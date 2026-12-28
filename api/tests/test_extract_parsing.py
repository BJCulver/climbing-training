"""
build_extraction_prompt/parse_extraction_response are the pure core of
the AI-logging pipeline — no AWS calls, fast, deterministic. This is
what actually gets exercised on every commit; the real Claude call is
only checked by the separate @pytest.mark.eval suite.
"""

import json

import pytest

from app.domain import SessionTypeDef
from app.services.extract import (
    ExtractionParseError,
    build_extraction_prompt,
    parse_extraction_response,
)
from app.session_types import DEFAULT_SESSION_TYPES


def test_prompt_includes_the_transcript_and_schema():
    prompt = build_extraction_prompt(
        "felt strong today, did some limit boulders", DEFAULT_SESSION_TYPES
    )
    assert "felt strong today" in prompt
    assert "session_type" in prompt  # a field from ExtractedSession's schema


def test_parses_well_formed_model_output():
    raw = json.dumps(
        {
            "session_type": "limit_boulder",
            "duration_min": 90,
            "effort": 8,
            "pain": 0,
            "notes": "felt strong",
            "workout_entries": [
                {"exercise": "limit boulder", "metrics": {"top_grade": "V6"}, "rpe": 8}
            ],
        }
    )
    extracted = parse_extraction_response(raw, DEFAULT_SESSION_TYPES)
    assert extracted.session_type == "limit_boulder"
    assert extracted.workout_entries[0].exercise == "limit boulder"
    assert extracted.workout_entries[0].metrics == {"top_grade": "V6"}


def test_rejects_non_json_output():
    with pytest.raises(ExtractionParseError):
        parse_extraction_response("sure, here's the session: it went great!", DEFAULT_SESSION_TYPES)


def test_rejects_json_that_doesnt_match_schema():
    # effort=99 is out of the 1-10 range ExtractedSession enforces
    with pytest.raises(ExtractionParseError):
        parse_extraction_response(json.dumps({"effort": 99}), DEFAULT_SESSION_TYPES)


def test_rejects_invented_session_type_not_in_the_users_list():
    with pytest.raises(ExtractionParseError):
        parse_extraction_response(json.dumps({"session_type": "trampoline"}), DEFAULT_SESSION_TYPES)


CUSTOM = [
    SessionTypeDef(key="campus", label="Campus board", abbr="CB"),
    SessionTypeDef(key="old_yoga", label="Yoga", abbr="YG", archived=True),
]


def test_prompt_offers_the_users_types_but_not_archived_ones():
    prompt = build_extraction_prompt("campus day", CUSTOM)
    assert "- campus: Campus board" in prompt
    assert '"enum": ["campus"]' in prompt
    assert "old_yoga" not in prompt
    assert "limit_boulder" not in prompt


@pytest.mark.parametrize(
    "payload",
    [
        {"session_type": "limit_boulder"},  # a default, but not in this user's list
        {"session_type": "old_yoga"},  # archived
        {"session_type": "campus", "extra_types": ["trampoline"]},
    ],
)
def test_rejects_types_outside_the_users_current_list(payload):
    with pytest.raises(ExtractionParseError):
        parse_extraction_response(json.dumps(payload), CUSTOM)


def test_accepts_the_users_own_types():
    raw = json.dumps({"session_type": "campus"})
    assert parse_extraction_response(raw, CUSTOM).session_type == "campus"


def test_json_in_a_code_fence_is_accepted():
    raw = '```json\n{"effort": 5}\n```'
    assert parse_extraction_response(raw, DEFAULT_SESSION_TYPES).effort == 5
