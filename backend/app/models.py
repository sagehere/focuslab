from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ChildProfile(Base):
    __tablename__ = "child_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    # explorer (7-10) or lab (11-16)
    theme_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="explorer")
    daily_goal_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    calm_badges: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    focus_points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_mood: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    mood_updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    sessions: Mapped[list["TrainingSession"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan"
    )
    recitations: Mapped[list["RecitationItem"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan"
    )
    daily_plan: Mapped[Optional["DailyPlan"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", uselist=False
    )


class TrainingSession(Base):
    __tablename__ = "training_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True)
    # brake | reading | math_switch | recitation
    module: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    initial_difficulty: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    final_difficulty: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    mood_before: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    total_trials: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    correct_trials: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    impulsive_errors: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    calm_breaks_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rage_click_events: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    avg_rt_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rt_sd_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    profile: Mapped["ChildProfile"] = relationship(back_populates="sessions")
    trials: Mapped[list["TrialLog"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class TrialLog(Base):
    __tablename__ = "trial_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("training_sessions.id", ondelete="CASCADE"), index=True)
    trial_index: Mapped[int] = mapped_column(Integer, nullable=False)
    difficulty: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    is_impulsive_error: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reaction_time_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    # Optional JSON metadata (e.g., error_type, operator_switched, trap_missed)
    meta_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    session: Mapped["TrainingSession"] = relationship(back_populates="trials")


class ReadingQuestion(Base):
    __tablename__ = "reading_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    # junior (7-10) | senior (11-16)
    age_group: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    subject: Mapped[str] = mapped_column(String(32), nullable=False, default="数学")
    difficulty: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    # JSON list of tokens: [{"text": "...", "is_trap": true/false}, ...]
    segments_json: Mapped[str] = mapped_column(Text, nullable=False)
    # JSON list of option strings
    options_json: Mapped[str] = mapped_column(Text, nullable=False)
    correct_option_index: Mapped[int] = mapped_column(Integer, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    lock_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    is_custom: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RecitationItem(Base):
    __tablename__ = "recitation_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    profile_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("child_profiles.id", ondelete="CASCADE"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    subject: Mapped[str] = mapped_column(String(32), nullable=False, default="语文")
    age_group: Mapped[str] = mapped_column(String(16), nullable=False, default="junior")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # 0=全文通读, 1=挖空30%, 2=挖空65%, 3=首字提示
    mastery_stage: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # SM-2 / FSRS simplified fields
    repetitions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    interval_days: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    ease_factor: Mapped[float] = mapped_column(Float, nullable=False, default=2.5)
    next_review_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    profile: Mapped[Optional["ChildProfile"]] = relationship(back_populates="recitations")


class DailyPlan(Base):
    __tablename__ = "daily_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("child_profiles.id", ondelete="CASCADE"), unique=True, index=True
    )
    title: Mapped[str] = mapped_column(String(100), nullable=False, default="科学每日专注计划")
    # balanced | anti_careless | impulse_control | light_recovery | custom
    preset_key: Mapped[str] = mapped_column(String(32), nullable=False, default="balanced")
    preferred_time: Mapped[str] = mapped_column(String(48), nullable=False, default="放学后 17:30")
    # JSON list of ISO weekdays (1=Mon .. 7=Sun)
    active_days_json: Mapped[str] = mapped_column(Text, nullable=False, default="[1,2,3,4,5,6,7]")
    science_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_customized: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    profile: Mapped["ChildProfile"] = relationship(back_populates="daily_plan")
    steps: Mapped[list["DailyPlanStep"]] = relationship(
        back_populates="plan",
        cascade="all, delete-orphan",
        order_by="DailyPlanStep.step_order.asc()",
    )


class DailyPlanStep(Base):
    __tablename__ = "daily_plan_steps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("daily_plans.id", ondelete="CASCADE"), index=True)
    step_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # brake | reading | math_switch | recitation
    module: Mapped[str] = mapped_column(String(32), nullable=False)
    # warmup | core | switch | consolidate | custom
    phase: Mapped[str] = mapped_column(String(32), nullable=False, default="core")
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    target_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    target_trials: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    note: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    plan: Mapped["DailyPlan"] = relationship(back_populates="steps")
    checkins: Mapped[list["DailyPlanCheckin"]] = relationship(
        back_populates="step", cascade="all, delete-orphan"
    )


class DailyPlanCheckin(Base):
    __tablename__ = "daily_plan_checkins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True)
    step_id: Mapped[int] = mapped_column(ForeignKey("daily_plan_steps.id", ondelete="CASCADE"), index=True)
    # YYYY-MM-DD local date string
    plan_date: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    # completed | skipped
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="completed")
    session_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("training_sessions.id", ondelete="SET NULL"), nullable=True
    )
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    step: Mapped["DailyPlanStep"] = relationship(back_populates="checkins")
