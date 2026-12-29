"""The AI-draft review flow: list drafts, paste a note, confirm, discard."""

import json
import uuid
from datetime import date

import boto3
import pytest

from app.config import Settings, get_settings
from app.domain import AiStatus, Session, WorkoutEntry
from app.main import app
from app.repositories import sessions as sessions_repo
from app.repositories import workouts as workouts_repo
from app.services import extract as extract_module
from app.services.transcribe import job_name_for_session

BUCKET = "test-audio-bucket"


@pytest.fixture()
def draft(sample_user) -> Session:
    session = sessions_repo.put(
        Session(
            user_id=sample_user.user_id,
            date=date(2027, 1, 6),
            session_type="limit_boulder",
            raw_input_text="did limit boulders",
            ai_processed=True,
            ai_status=AiStatus.ready_for_review,
        )
    )
    workouts_repo.put(
        WorkoutEntry(
            user_id=sample_user.user_id,
            session_id=session.session_id,
            date=session.date,
            exercise="limit boulder",
            metrics={"top_grade": "V5"},
        )
    )
    return session


@pytest.fixture()
def fake_claude(monkeypatch):
    def _set(output: str):
        monkeypatch.setattr(extract_module, "ask_claude", lambda *a, **k: output)

    return _set


def test_drafts_are_listed_separately_from_logged_sessions(auth_client, draft):
    auth_client.post("/sessions", json={"date": "2027-01-07", "session_type": "rest"})

    logged = auth_client.get("/sessions").json()
    drafts = auth_client.get("/sessions", params={"drafts": "true"}).json()

    assert [s["session_type"] for s in logged] == ["rest"]
    assert [s["session_id"] for s in drafts] == [str(draft.session_id)]
    assert drafts[0]["raw_input_text"] == "did limit boulders"


def test_draft_entries_are_retrievable(auth_client, draft):
    entries = auth_client.get(f"/sessions/{draft.session_id}/workout-entries").json()
    assert [(e["exercise"], e["metrics"]) for e in entries] == [
        ("limit boulder", {"top_grade": "V5"})
    ]


def test_confirm_applies_edits_and_replaces_entries(auth_client, draft):
    response = auth_client.post(
        f"/sessions/{draft.session_id}/confirm",
        json={
            "session_type": "limit_boulder",
            "extra_types": ["prehab"],
            "effort": 8,
            "workout_entries": [
                {"exercise": "limit boulder", "metrics": {"top_grade": "V6"}},
                {"exercise": "Max Hang - Half Crimp 20mm", "metrics": {"added_weight_lb": 25}},
            ],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ai_status"] == "confirmed"
    assert body["extra_types"] == ["prehab"]
    assert body["raw_input_text"] == "did limit boulders"  # kept

    entries = auth_client.get(f"/sessions/{draft.session_id}/workout-entries").json()
    assert sorted(e["metrics"].get("top_grade", "") for e in entries) == ["", "V6"]
    assert len(entries) == 2  # the V5 draft entry is gone, not duplicated

    assert auth_client.get("/sessions", params={"drafts": "true"}).json() == []
    assert [s["session_id"] for s in auth_client.get("/sessions").json()] == [str(draft.session_id)]


def test_confirm_rejects_a_session_that_isnt_a_draft(auth_client):
    manual = auth_client.post("/sessions", json={"date": "2027-01-06"}).json()
    response = auth_client.post(f"/sessions/{manual['session_id']}/confirm", json={})
    assert response.status_code == 409


def test_confirm_another_users_draft_is_404(client, act_as, other_user, draft):
    act_as(other_user)
    assert client.post(f"/sessions/{draft.session_id}/confirm", json={}).status_code == 404


def test_failed_extraction_can_still_be_confirmed_manually(auth_client, sample_user):
    failed = sessions_repo.put(
        Session(
            user_id=sample_user.user_id,
            date=date(2027, 1, 6),
            raw_input_text="mumble",
            ai_status=AiStatus.extraction_failed,
        )
    )
    response = auth_client.post(
        f"/sessions/{failed.session_id}/confirm", json={"session_type": "rope_day"}
    )
    assert response.status_code == 200
    assert response.json()["session_type"] == "rope_day"


@pytest.fixture()
def audio_settings():
    app.dependency_overrides[get_settings] = lambda: Settings(
        audio_bucket=BUCKET, aws_region="us-east-1"
    )
    yield
    app.dependency_overrides.pop(get_settings, None)


def test_delete_removes_session_entries_and_audio(auth_client, sample_user, audio_settings):
    s3 = boto3.client("s3", region_name="us-east-1")
    s3.create_bucket(Bucket=BUCKET)
    session = sessions_repo.put(
        Session(
            user_id=sample_user.user_id,
            date=date(2027, 1, 6),
            raw_input_audio_s3_key=f"uploads/{sample_user.user_id}/2027-01-06/a.webm",
            ai_status=AiStatus.ready_for_review,
        )
    )
    transcript_key = f"transcripts/{job_name_for_session(session.session_id)}.json"
    s3.put_object(Bucket=BUCKET, Key=session.raw_input_audio_s3_key, Body=b"audio")
    s3.put_object(Bucket=BUCKET, Key=transcript_key, Body=b"{}")
    workouts_repo.put(
        WorkoutEntry(
            user_id=sample_user.user_id,
            session_id=session.session_id,
            date=session.date,
            exercise="x",
        )
    )

    assert auth_client.delete(f"/sessions/{session.session_id}").status_code == 204

    assert sessions_repo.get(session.session_id) is None
    assert workouts_repo.list_for_user(sample_user.user_id) == []
    assert s3.list_objects_v2(Bucket=BUCKET).get("KeyCount", 0) == 0


def test_delete_manual_session_without_audio(auth_client):
    manual = auth_client.post("/sessions", json={"date": "2027-01-06"}).json()
    assert auth_client.delete(f"/sessions/{manual['session_id']}").status_code == 204
    assert auth_client.get(f"/sessions/{manual['session_id']}").status_code == 404


def test_delete_leaves_other_sessions_entries_alone(auth_client, sample_user, draft):
    other = auth_client.post("/sessions", json={"date": "2027-01-06"}).json()
    auth_client.post(
        "/workout-entries",
        json={"date": "2027-01-06", "exercise": "keep me", "session_id": other["session_id"]},
    )
    auth_client.delete(f"/sessions/{draft.session_id}")
    assert [e.exercise for e in workouts_repo.list_for_user(sample_user.user_id)] == ["keep me"]


def test_cannot_delete_another_users_session(client, act_as, other_user, draft):
    act_as(other_user)
    assert client.delete(f"/sessions/{draft.session_id}").status_code == 404
    assert sessions_repo.get(draft.session_id) is not None


def test_note_becomes_a_reviewable_draft(
    auth_client, sample_user, sample_schedule_week, fake_claude
):
    fake_claude(
        json.dumps(
            {
                "session_type": "aerobic_arc",
                "extra_types": ["prehab"],
                "duration_min": 40,
                "workout_entries": [{"exercise": "ARC", "metrics": {"duration_min": 30}}],
            }
        )
    )
    response = auth_client.post(
        "/sessions/from-note", json={"date": "2027-01-06", "text": "30 min ARC then prehab"}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["ai_status"] == "ready_for_review"
    assert body["raw_input_text"] == "30 min ARC then prehab"
    assert body["extra_types"] == ["prehab"]
    assert body["schedule_week_start"] == "2027-01-04"
    entries = auth_client.get(f"/sessions/{body['session_id']}/workout-entries").json()
    assert [e["exercise"] for e in entries] == ["ARC"]


def test_note_with_unusable_model_output_is_a_failed_draft(auth_client, fake_claude):
    fake_claude("not json")
    body = auth_client.post(
        "/sessions/from-note", json={"date": "2027-01-06", "text": "hmm"}
    ).json()
    assert body["ai_status"] == "extraction_failed"
    assert body["raw_input_text"] == "hmm"


def test_empty_note_is_rejected(auth_client):
    assert (
        auth_client.post("/sessions/from-note", json={"date": "2027-01-06", "text": ""}).status_code
        == 422
    )


def test_unknown_session_entries_is_404(auth_client):
    assert auth_client.get(f"/sessions/{uuid.uuid4()}/workout-entries").status_code == 404


def test_claude_not_set_up_yields_a_failed_draft_not_a_500(auth_client):
    response = auth_client.post(
        "/sessions/from-note", json={"date": "2027-01-06", "text": "ARC 30"}
    )
    assert response.status_code == 201
    assert response.json()["ai_status"] == "extraction_failed"
    assert response.json()["raw_input_text"] == "ARC 30"


def test_a_draft_still_transcribing_can_be_filled_in_by_hand(auth_client, sample_user):
    stuck = sessions_repo.put(
        Session(user_id=sample_user.user_id, date=date(2027, 1, 6), ai_status=AiStatus.transcribing)
    )
    response = auth_client.post(f"/sessions/{stuck.session_id}/confirm", json={"effort": 5})
    assert response.status_code == 200
    assert response.json()["ai_status"] == "confirmed"


def test_two_confirms_at_once_save_the_measurements_once(auth_client, draft, monkeypatch):
    url = f"/sessions/{draft.session_id}/confirm"
    body = {"workout_entries": [{"exercise": "limit boulder"}]}
    real = workouts_repo.list_for_session
    other = []

    def confirmed_meanwhile(*args):
        entries = real(*args)
        if not other:
            other.append("started")
            other.append(auth_client.post(url, json=body).status_code)
        return entries

    monkeypatch.setattr(workouts_repo, "list_for_session", confirmed_meanwhile)
    response = auth_client.post(url, json=body)

    assert (other[1], response.status_code) == (200, 409)
    assert "already confirmed" in response.json()["detail"]
    assert len(workouts_repo.list_for_user(draft.user_id)) == 1


def test_a_note_is_saved_before_claude_is_asked(auth_client, sample_user, monkeypatch):
    """The API has 29 seconds in all; if Claude takes longer, the text must already be safe."""

    def _cut_off(**_k):
        [saved] = sessions_repo.list_for_user(sample_user.user_id)
        assert saved.raw_input_text == "easy ARC day"
        return "{}"

    monkeypatch.setattr(extract_module, "ask_claude", _cut_off)
    note = {"date": "2027-01-06", "text": "easy ARC day"}
    assert auth_client.post("/sessions/from-note", json=note).status_code == 201


def test_long_notes_are_kept_whole(auth_client, fake_claude):
    fake_claude("{}")
    text = "a" * 20_000
    response = auth_client.post("/sessions/from-note", json={"date": "2027-01-06", "text": text})
    assert response.json()["raw_input_text"] == text
    too_long = {"date": "2027-01-06", "text": text + "a"}
    assert auth_client.post("/sessions/from-note", json=too_long).status_code == 422
