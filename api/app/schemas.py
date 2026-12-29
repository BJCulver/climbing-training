"""Pydantic request/response schemas — the API's actual contract."""

import uuid
from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from .domain import AiStatus, CheckpointStatus, SessionTypeKey

# A mistyped year would stretch the calendar to that year.
Day = Annotated[date, Field(ge=date(2000, 1, 1), le=date(2100, 1, 1))]

# Long enough for any training note, short enough that Claude can answer in time.
MAX_NOTE_LENGTH = 20_000


class SessionCreate(BaseModel):
    date: Day
    session_type: SessionTypeKey | None = None
    extra_types: list[SessionTypeKey] = Field(default_factory=list)
    duration_min: int | None = Field(default=None, ge=0)
    effort: int | None = Field(default=None, ge=1, le=10)
    pain: int | None = Field(default=None, ge=0, le=10)
    notes: str | None = None


class SessionUpdate(SessionCreate):
    """Every field of a logged session, replacing what was there."""


class SessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    session_id: uuid.UUID
    date: date
    schedule_week_start: date | None
    session_type: SessionTypeKey | None
    extra_types: list[SessionTypeKey]
    duration_min: int | None
    effort: int | None
    pain: int | None
    notes: str | None
    raw_input_text: str | None
    ai_processed: bool
    ai_status: AiStatus


class WorkoutEntryCreate(BaseModel):
    date: Day
    session_id: uuid.UUID | None = None
    exercise: str
    metrics: dict = Field(default_factory=dict)
    rpe: int | None = Field(default=None, ge=1, le=10)
    notes: str | None = None


class WorkoutEntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    entry_id: uuid.UUID
    date: date
    session_id: uuid.UUID | None
    exercise: str
    metrics: dict
    rpe: int | None
    notes: str | None


class ScheduleWeekRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    week_start_date: date
    week_end_date: date
    cycle_id: uuid.UUID
    block_template_id: uuid.UUID
    week_number: int
    label: str
    notes: str | None


class TestResultCreate(BaseModel):
    checkpoint_id: uuid.UUID
    test_name: str
    result: str | None = None
    unit: str | None = None
    notes: str | None = None
    recorded_date: Day | None = None


class TestResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    result_id: uuid.UUID
    checkpoint_id: uuid.UUID
    test_name: str
    result: str | None
    unit: str | None
    notes: str | None
    recorded_date: date | None


class TestCheckpointRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    checkpoint_id: uuid.UUID
    cycle_id: uuid.UUID
    planned_date: date
    checkpoint_label: str
    status: CheckpointStatus


class UploadUrlRequest(BaseModel):
    content_type: str = Field(default="audio/webm")
    # The session's date in the *client's* timezone. Lambda runs in UTC, so
    # defaulting to the server's today would log an evening session as tomorrow.
    session_date: Day | None = None


class UploadUrlResponse(BaseModel):
    upload_url: str
    s3_key: str


class ExtractedWorkoutEntry(BaseModel):
    """One exercise entry as extracted from a transcript by Claude."""

    exercise: str
    metrics: dict = Field(default_factory=dict)
    rpe: int | None = Field(default=None, ge=1, le=10)
    notes: str | None = None


class ExtractedSession(BaseModel):
    """
    The structured shape the extraction prompt must fill in.
    This is also the schema `parse_extraction_response` validates
    against — if the model's output doesn't fit this, extraction is
    treated as failed rather than silently writing something wrong.
    """

    session_type: SessionTypeKey | None = None
    extra_types: list[SessionTypeKey] = Field(default_factory=list)
    duration_min: int | None = Field(default=None, ge=0)
    effort: int | None = Field(default=None, ge=1, le=10)
    pain: int | None = Field(default=None, ge=0, le=10)
    notes: str | None = None
    # Capped so a session and its measurements fit in one DynamoDB transaction.
    workout_entries: list[ExtractedWorkoutEntry] = Field(default_factory=list, max_length=40)


class SessionConfirm(ExtractedSession):
    """The reviewed draft: whatever the user kept or corrected. Entries replace the draft's."""


class NoteCreate(BaseModel):
    date: Day
    text: str = Field(min_length=1, max_length=MAX_NOTE_LENGTH)
