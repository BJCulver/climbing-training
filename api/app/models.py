"""
SQLAlchemy models. This is the implementation of docs/data-model.md —
when the two disagree, that doc is wrong and should be updated to match
here, not the other way around.

JSON columns (BlockTemplateWeek.prescription, WorkoutEntry.metrics) use
Postgres's native JSONB in production and fall back to SQLite's JSON
type in tests, via `.with_variant(...)`, so the same models/tests work
against both without a real Postgres instance for quick local runs.
"""

import enum
import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.types import JSON as SQLITE_JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

JSONVariant = JSONB().with_variant(SQLITE_JSON(), "sqlite")


class Base(DeclarativeBase):
    pass


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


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


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = _uuid_pk()
    email: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    cognito_sub: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Cycle(Base):
    __tablename__ = "cycles"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    label: Mapped[str] = mapped_column(String, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (CheckConstraint("end_date >= start_date", name="ck_cycle_dates"),)


class BlockTemplate(Base):
    __tablename__ = "block_templates"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    source: Mapped[TemplateSource] = mapped_column(
        String, default=TemplateSource.hand_authored, nullable=False
    )
    status: Mapped[TemplateStatus] = mapped_column(
        String, default=TemplateStatus.active, nullable=False
    )
    parent_template_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("block_templates.id"))

    weeks: Mapped[list["BlockTemplateWeek"]] = relationship(
        back_populates="template", order_by="BlockTemplateWeek.week_number"
    )


class BlockTemplateWeek(Base):
    __tablename__ = "block_template_weeks"

    id: Mapped[uuid.UUID] = _uuid_pk()
    block_template_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("block_templates.id"), nullable=False
    )
    week_number: Mapped[int] = mapped_column(Integer, nullable=False)
    # {"sessions": [{"role", "description", "progression_rule"}, ...],
    #  "fingerboard": {...}, "prehab": {...}, "notes": "..."}
    prescription: Mapped[dict] = mapped_column(JSONVariant, nullable=False)

    template: Mapped[BlockTemplate] = relationship(back_populates="weeks")

    __table_args__ = (
        UniqueConstraint("block_template_id", "week_number", name="uq_template_week"),
    )


class ScheduleWeek(Base):
    __tablename__ = "schedule_weeks"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    cycle_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cycles.id"), nullable=False)
    week_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    week_end_date: Mapped[date] = mapped_column(Date, nullable=False)
    block_template_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("block_templates.id"), nullable=False
    )
    week_number: Mapped[int] = mapped_column(Integer, nullable=False)
    label: Mapped[str] = mapped_column(String, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        CheckConstraint("week_end_date >= week_start_date", name="ck_schedule_week_dates"),
    )


class Session(Base):
    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    schedule_week_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("schedule_weeks.id"))
    session_type: Mapped[SessionType | None] = mapped_column(String)
    duration_min: Mapped[int | None] = mapped_column(Integer)
    effort: Mapped[int | None] = mapped_column(Integer)
    pain: Mapped[int | None] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(Text)

    raw_input_text: Mapped[str | None] = mapped_column(Text)
    raw_input_audio_s3_key: Mapped[str | None] = mapped_column(String)
    ai_processed: Mapped[bool] = mapped_column(default=False, nullable=False)
    ai_status: Mapped[AiStatus] = mapped_column(String, default=AiStatus.none, nullable=False)

    workout_entries: Mapped[list["WorkoutEntry"]] = relationship(back_populates="session")

    __table_args__ = (
        CheckConstraint("effort IS NULL OR (effort BETWEEN 1 AND 10)", name="ck_session_effort"),
        CheckConstraint("pain IS NULL OR (pain BETWEEN 0 AND 10)", name="ck_session_pain"),
    )


class WorkoutEntry(Base):
    __tablename__ = "workout_entries"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    session_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sessions.id"))
    date: Mapped[date] = mapped_column(Date, nullable=False)
    exercise: Mapped[str] = mapped_column(String, nullable=False)
    # e.g. {"added_weight_lb": 25, "hang_duration_sec": 10}
    metrics: Mapped[dict] = mapped_column(JSONVariant, nullable=False, default=dict)
    rpe: Mapped[int | None] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(Text)

    session: Mapped[Session | None] = relationship(back_populates="workout_entries")

    __table_args__ = (
        CheckConstraint("rpe IS NULL OR (rpe BETWEEN 1 AND 10)", name="ck_workout_rpe"),
    )


class TestCheckpoint(Base):
    __test__ = (
        False  # not a pytest test class — "Test" prefix collides with pytest's default discovery
    )
    __tablename__ = "test_checkpoints"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    cycle_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cycles.id"), nullable=False)
    planned_date: Mapped[date] = mapped_column(Date, nullable=False)
    checkpoint_label: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[CheckpointStatus] = mapped_column(
        String, default=CheckpointStatus.planned, nullable=False
    )

    results: Mapped[list["TestResult"]] = relationship(back_populates="checkpoint")


class TestResult(Base):
    __test__ = (
        False  # not a pytest test class — "Test" prefix collides with pytest's default discovery
    )
    __tablename__ = "test_results"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    checkpoint_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("test_checkpoints.id"), nullable=False
    )
    test_name: Mapped[str] = mapped_column(String, nullable=False)
    result: Mapped[str | None] = mapped_column(String)
    unit: Mapped[str | None] = mapped_column(String)
    notes: Mapped[str | None] = mapped_column(Text)
    recorded_date: Mapped[date | None] = mapped_column(Date)

    checkpoint: Mapped[TestCheckpoint] = relationship(back_populates="results")
