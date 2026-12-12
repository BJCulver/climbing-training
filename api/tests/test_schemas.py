import pytest
from pydantic import ValidationError

from app.schemas import ExtractedSession, SessionCreate


def test_session_create_accepts_valid_effort_and_pain():
    s = SessionCreate(date="2027-01-06", effort=7, pain=2)
    assert s.effort == 7
    assert s.pain == 2


@pytest.mark.parametrize("effort", [0, 11, -1])
def test_session_create_rejects_out_of_range_effort(effort):
    with pytest.raises(ValidationError):
        SessionCreate(date="2027-01-06", effort=effort)


@pytest.mark.parametrize("pain", [-1, 11])
def test_session_create_rejects_out_of_range_pain(pain):
    with pytest.raises(ValidationError):
        SessionCreate(date="2027-01-06", pain=pain)


def test_session_create_rejects_unknown_session_type():
    with pytest.raises(ValidationError):
        SessionCreate(date="2027-01-06", session_type="not_a_real_type")


def test_extracted_session_defaults_to_empty_workout_entries():
    extracted = ExtractedSession.model_validate({})
    assert extracted.workout_entries == []
    assert extracted.session_type is None
