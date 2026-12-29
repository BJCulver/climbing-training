"""
Item shapes for each DynamoDB table — the implementation of
docs/data-model.md. Key attributes that exist only to make a query
possible (date_sk, exercise_sk, ...) are computed in the repositories
on write and ignored on read; they aren't part of these models.
"""

import enum
import uuid
from datetime import UTC, date, datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, model_validator


class TemplateSource(str, enum.Enum):
    hand_authored = "hand_authored"
    ai_generated = "ai_generated"


class TemplateStatus(str, enum.Enum):
    active = "active"
    proposed = "proposed"
    archived = "archived"


# A session type is a key into the user's own list (`User.session_types`,
# defaults in app/session_types.py). Keys are stable identifiers stored on
# sessions and plan targets; labels/abbreviations can change freely.
SessionTypeKey = Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]{1,40}$")]


class SessionTypeDef(BaseModel):
    key: SessionTypeKey
    label: str = Field(min_length=1, max_length=40)
    abbr: str = Field(min_length=1, max_length=4)
    # Tracked types are plan columns and get called out when done unplanned;
    # untracked ones (rest, other) are loggable but never a deviation.
    tracked: bool = True
    # Hidden from pickers; kept so past sessions and plans still render.
    archived: bool = False


class AiStatus(str, enum.Enum):
    none = "none"
    transcribing = "transcribing"
    ready_for_review = "ready_for_review"
    confirmed = "confirmed"
    extraction_failed = "extraction_failed"


DRAFT_STATUSES = frozenset(
    {AiStatus.transcribing, AiStatus.ready_for_review, AiStatus.extraction_failed}
)
LOGGED_STATUSES = frozenset(AiStatus) - DRAFT_STATUSES


class CheckpointStatus(str, enum.Enum):
    planned = "planned"
    done = "done"


class User(BaseModel):
    user_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    email: str
    cognito_sub: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    # None until the user first edits their types; until then the defaults apply.
    session_types: list[SessionTypeDef] | None = None
    # For the public demo account: it can look at everything and change nothing.
    read_only: bool = False


class Cycle(BaseModel):
    user_id: uuid.UUID
    cycle_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    label: str
    start_date: date
    end_date: date
    notes: str | None = None


class PlanTarget(BaseModel):
    """
    "Do `count` sessions of this type this week, on whatever days suit" —
    no day-of-week assignment, by design. `max_count` (optional) is a cap
    worth flagging when exceeded, e.g. PE sessions or anything in a deload.
    """

    session_type: SessionTypeKey
    count: int = Field(ge=0)
    max_count: int | None = Field(default=None, ge=0)
    description: str = ""

    @model_validator(mode="after")
    def _cap_not_below_target(self) -> "PlanTarget":
        if self.max_count is not None and self.max_count < self.count:
            raise ValueError("max_count can't be below count")
        return self


class Prescription(BaseModel):
    targets: list[PlanTarget] = Field(default_factory=list)
    progression_rule: str = ""
    notes: str = ""

    @model_validator(mode="after")
    def _one_target_per_type(self) -> "Prescription":
        types = [t.session_type for t in self.targets]
        if len(types) != len(set(types)):
            raise ValueError("at most one target per session type")
        return self


class TemplateWeek(BaseModel):
    week_number: int
    prescription: Prescription


class BlockTemplate(BaseModel):
    user_id: uuid.UUID
    template_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    name: str
    source: TemplateSource = TemplateSource.hand_authored
    status: TemplateStatus = TemplateStatus.active
    parent_template_id: uuid.UUID | None = None
    weeks: list[TemplateWeek] = Field(default_factory=list)
    # Goes up with each edit, so an edit can tell if another got there first.
    version: int = 0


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
    session_type: SessionTypeKey | None = None
    # "Also did" — one gym visit often covers limit bouldering + fingerboard
    # + prehab. Plan adherence counts the primary type and these.
    extra_types: list[SessionTypeKey] = Field(default_factory=list)
    duration_min: int | None = None
    effort: int | None = Field(default=None, ge=1, le=10)
    pain: int | None = Field(default=None, ge=0, le=10)
    notes: str | None = None
    raw_input_text: str | None = None
    raw_input_audio_s3_key: str | None = None
    ai_processed: bool = False
    ai_status: AiStatus = AiStatus.none

    @property
    def all_types(self) -> set[str]:
        return ({self.session_type} if self.session_type else set()) | set(self.extra_types)

    @property
    def is_draft(self) -> bool:
        """AI-extracted and not yet confirmed — doesn't count toward the plan."""
        return self.ai_status in DRAFT_STATUSES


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
