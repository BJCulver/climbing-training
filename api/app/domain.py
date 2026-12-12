"""
Item shapes for each DynamoDB table — the implementation of
docs/data-model.md. Key attributes that exist only to make a query
possible (date_sk, exercise_sk, ...) are computed in the repositories
on write and ignored on read; they aren't part of these models.
"""

import enum
import uuid
from datetime import UTC, date, datetime

from pydantic import BaseModel, Field


class TemplateSource(str, enum.Enum):
    hand_authored = "hand_authored"
    ai_generated = "ai_generated"


class TemplateStatus(str, enum.Enum):
    active = "active"
    proposed = "proposed"
    archived = "archived"


class SessionType(str, enum.Enum):
    aerobic_arc = "aerobic_arc"
    rope_day = "rope_day"
    limit_boulder = "limit_boulder"
    strength_board = "strength_board"
    power_endurance = "power_endurance"
    fingerboard = "fingerboard"
    prehab = "prehab"
    rest = "rest"
    other = "other"


class AiStatus(str, enum.Enum):
    none = "none"
    transcribing = "transcribing"
    ready_for_review = "ready_for_review"
    confirmed = "confirmed"
    extraction_failed = "extraction_failed"


class CheckpointStatus(str, enum.Enum):
    planned = "planned"
    done = "done"


class User(BaseModel):
    user_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    email: str
    cognito_sub: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class Cycle(BaseModel):
    user_id: uuid.UUID
    cycle_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    label: str
    start_date: date
    end_date: date
    notes: str | None = None


class TemplateWeek(BaseModel):
    week_number: int
    # {"sessions": [{"role", "description", "progression_rule"}, ...],
    #  "fingerboard": {...}, "prehab": {...}, "progression_rule": "...", "notes": "..."}
    prescription: dict


class BlockTemplate(BaseModel):
    user_id: uuid.UUID
    template_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    name: str
    source: TemplateSource = TemplateSource.hand_authored
    status: TemplateStatus = TemplateStatus.active
    parent_template_id: uuid.UUID | None = None
    weeks: list[TemplateWeek] = Field(default_factory=list)


class ScheduleWeek(BaseModel):
    """Identified by (user_id, week_start_date) — that pair is the table's key."""

    user_id: uuid.UUID
    week_start_date: date
    week_end_date: date
    cycle_id: uuid.UUID
    block_template_id: uuid.UUID
    week_number: int
    label: str
    notes: str | None = None


class Session(BaseModel):
    session_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    user_id: uuid.UUID
    date: date
    schedule_week_start: date | None = None
    session_type: SessionType | None = None
    duration_min: int | None = None
    effort: int | None = Field(default=None, ge=1, le=10)
    pain: int | None = Field(default=None, ge=0, le=10)
    notes: str | None = None
    raw_input_text: str | None = None
    raw_input_audio_s3_key: str | None = None
    ai_processed: bool = False
    ai_status: AiStatus = AiStatus.none


class WorkoutEntry(BaseModel):
    entry_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    user_id: uuid.UUID
    session_id: uuid.UUID | None = None
    date: date
    exercise: str
    metrics: dict = Field(default_factory=dict)
    rpe: int | None = Field(default=None, ge=1, le=10)
    notes: str | None = None


class TestCheckpoint(BaseModel):
    __test__ = False  # "Test" prefix collides with pytest's default class discovery

    checkpoint_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    user_id: uuid.UUID
    cycle_id: uuid.UUID
    planned_date: date
    checkpoint_label: str
    status: CheckpointStatus = CheckpointStatus.planned


class TestResult(BaseModel):
    __test__ = False  # "Test" prefix collides with pytest's default class discovery

    result_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    user_id: uuid.UUID
    checkpoint_id: uuid.UUID
    test_name: str
    result: str | None = None
    unit: str | None = None
    notes: str | None = None
    recorded_date: date | None = None
