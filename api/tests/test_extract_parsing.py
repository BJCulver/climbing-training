"""
build_extraction_prompt/parse_extraction_response are the pure core of
the AI-logging pipeline — no AWS calls, fast, deterministic. This is
what actually gets exercised on every commit; the real Bedrock call is
only checked by the separate @pytest.mark.eval suite.
"""

import json

import pytest

from app.services.extract import (
    ExtractionParseError,
    build_extraction_prompt,
    parse_extraction_response,
)


def test_prompt_includes_the_transcript_and_schema():
    prompt = build_extraction_prompt("felt strong today, did some limit boulders")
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
    extracted = parse_extraction_response(raw)
    assert extracted.session_type == "limit_boulder"
    assert extracted.workout_entries[0].exercise == "limit boulder"
    assert extracted.workout_entries[0].metrics == {"top_grade": "V6"}


def test_rejects_non_json_output():
    with pytest.raises(ExtractionParseError):
        parse_extraction_response("sure, here's the session: it went great!")


def test_rejects_json_that_doesnt_match_schema():
    # effort=99 is out of the 1-10 range ExtractedSession enforces
    with pytest.raises(ExtractionParseError):
        parse_extraction_response(json.dumps({"effort": 99}))


def test_rejects_invented_session_type_not_in_enum():
    with pytest.raises(ExtractionParseError):
        parse_extraction_response(json.dumps({"session_type": "trampoline"}))
