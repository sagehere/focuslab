from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class ProfileCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    age: int = Field(ge=7, le=16)
    daily_goal_minutes: int = Field(default=15, ge=5, le=45)


class ProfileOut(BaseModel):
    id: int
    name: str
    age: int
    theme_mode: str
    daily_goal_minutes: int
    calm_badges: int
    focus_points: int
    current_mood: Optional[str] = None
    mood_updated_at: Optional[datetime] = None
    today_minutes: int = 0
    today_sessions: int = 0

    model_config = {"from_attributes": True}


class MoodCheckInRequest(BaseModel):
    # energetic | calm | tired | frustrated
    mood: str = Field(pattern="^(energetic|calm|tired|frustrated)$")


class SessionStartRequest(BaseModel):
    profile_id: int
    module: str = Field(pattern="^(brake|reading|math_switch|recitation)$")


class SessionStartResponse(BaseModel):
    session_id: int
    module: str
    recommended_difficulty: int
    mood_adjusted: bool
    message: str


class TrialSubmitRequest(BaseModel):
    trial_index: int
    difficulty: int = Field(ge=1, le=5)
    is_correct: bool
    is_impulsive_error: bool = False
    reaction_time_ms: Optional[float] = None
    meta: Optional[dict[str, Any]] = None


class TrialSubmitResponse(BaseModel):
    trial_id: int
    next_difficulty: int
    suggest_calm_break: bool
    encouragement: str


class SessionEndRequest(BaseModel):
    final_difficulty: int = Field(ge=1, le=5)
    calm_breaks_used: int = Field(default=0, ge=0)
    rage_click_events: int = Field(default=0, ge=0)
    duration_seconds: int = Field(default=0, ge=0)
    plan_step_id: Optional[int] = None
    plan_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class SessionSummaryOut(BaseModel):
    session_id: int
    module: str
    total_trials: int
    correct_trials: int
    accuracy_pct: float
    impulsive_errors: int
    avg_rt_ms: Optional[float]
    rt_sd_ms: Optional[float]
    calm_breaks_used: int
    points_earned: int
    calm_badges_earned: int
    highlight_message: str


class ReadingSegment(BaseModel):
    text: str
    is_trap: bool = False


class ReadingQuestionOut(BaseModel):
    id: int
    age_group: str
    subject: str
    difficulty: int
    segments: list[ReadingSegment]
    options: list[str]
    correct_option_index: int
    explanation: str
    lock_seconds: int
    is_custom: bool


class ReadingQuestionCreate(BaseModel):
    age_group: str = Field(pattern="^(junior|senior)$")
    subject: str = Field(default="数学", max_length=32)
    difficulty: int = Field(default=2, ge=1, le=5)
    segments: list[ReadingSegment]
    options: list[str] = Field(min_length=2, max_length=6)
    correct_option_index: int = Field(ge=0)
    explanation: str = Field(min_length=1)
    lock_seconds: int = Field(default=5, ge=3, le=15)


class RecitationItemCreate(BaseModel):
    profile_id: Optional[int] = None
    title: str = Field(min_length=1, max_length=120)
    subject: str = Field(default="语文", max_length=32)
    age_group: str = Field(default="junior", pattern="^(junior|senior)$")
    content: str = Field(min_length=4)


class RecitationReviewRequest(BaseModel):
    # 0=需重看, 1=磕绊, 2=顺利, 3=秒背
    quality: int = Field(ge=0, le=3)
    stage_completed: int = Field(ge=0, le=3)


class RecitationItemOut(BaseModel):
    id: int
    profile_id: Optional[int]
    title: str
    subject: str
    age_group: str
    content: str
    mastery_stage: int
    repetitions: int
    interval_days: int
    next_review_at: datetime
    due_now: bool

    model_config = {"from_attributes": True}


class ParentPinVerifyRequest(BaseModel):
    pin: str


class ModuleStatOut(BaseModel):
    module: str
    sessions: int
    accuracy_pct: float
    avg_rt_ms: Optional[float]
    rt_sd_ms: Optional[float]
    impulsive_rate_pct: float


class SessionTrendPoint(BaseModel):
    date: str
    module: str
    accuracy_pct: float
    avg_rt_ms: Optional[float]
    rt_sd_ms: Optional[float]
    impulsive_errors: int
    calm_breaks_used: int
    rage_click_events: int


class ParentDashboardOut(BaseModel):
    profile: ProfileOut
    total_sessions: int
    total_minutes: int
    overall_accuracy_pct: float
    overall_impulsive_rate_pct: float
    avg_rt_sd_ms: Optional[float]
    total_calm_breaks: int
    total_rage_clicks: int
    emotion_trigger_insight: str
    module_stats: list[ModuleStatOut]
    recent_trends: list[SessionTrendPoint]


# ---------- Daily Plan Schemas ----------


class PlanScienceTip(BaseModel):
    level: str  # ok | hint
    text: str


class PlanScienceEvaluation(BaseModel):
    grade: str
    total_minutes: int
    recommended_min_minutes: int
    recommended_max_minutes: int
    has_warmup: bool
    covered_domains: list[str]
    tips: list[PlanScienceTip]


class PlanMoodAdvice(BaseModel):
    suggest_light_mode: bool
    tone: str  # positive | gentle | neutral
    message: str


class DailyPlanStepInput(BaseModel):
    id: Optional[int] = None
    module: str = Field(pattern="^(brake|reading|math_switch|recitation)$")
    phase: str = Field(default="core", pattern="^(warmup|core|switch|consolidate|custom)$")
    title: str = Field(min_length=1, max_length=80)
    target_minutes: int = Field(ge=1, le=20)
    target_trials: int = Field(ge=1, le=40)
    note: str = Field(default="", max_length=240)
    enabled: bool = True


class DailyPlanStepOut(BaseModel):
    id: int
    step_order: int
    module: str
    phase: str
    phase_label: str
    title: str
    target_minutes: int
    target_trials: int
    unit: str
    note: str
    enabled: bool
    today_status: str = "pending"  # pending | completed | skipped
    completed_session_id: Optional[int] = None
    completed_accuracy_pct: Optional[float] = None
    completed_at: Optional[datetime] = None


class DailyPlanUpdateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    preset_key: str = Field(default="custom", max_length=32)
    preferred_time: str = Field(default="放学后 17:30", max_length=48)
    active_days: list[int] = Field(min_length=1, max_length=7)
    science_note: str = Field(default="", max_length=500)
    steps: list[DailyPlanStepInput] = Field(min_length=1, max_length=8)


class DailyPlanApplyPresetRequest(BaseModel):
    preset_key: str = Field(pattern="^(balanced|anti_careless|impulse_control|light_recovery)$")


class DailyPlanStepStatusRequest(BaseModel):
    status: str = Field(pattern="^(pending|completed|skipped)$")
    plan_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    session_id: Optional[int] = None


class DailyPlanOut(BaseModel):
    id: int
    profile_id: int
    title: str
    preset_key: str
    preferred_time: str
    active_days: list[int]
    science_note: str
    is_customized: bool
    plan_date: str
    is_rest_day: bool
    streak_days: int
    total_planned_minutes: int
    completed_minutes: int
    completed_steps: int
    total_enabled_steps: int
    completion_pct: int
    due_recitations_count: int
    mood_advice: PlanMoodAdvice
    science_evaluation: PlanScienceEvaluation
    steps: list[DailyPlanStepOut]


class PlanPresetStepOut(BaseModel):
    module: str
    phase: str
    title: str
    target_minutes: int
    target_trials: int
    note: str


class PlanPresetOut(BaseModel):
    key: str
    name: str
    badge: str
    summary: str
    science_basis: str
    recommended_time: str
    active_days: list[int]
    total_minutes: int
    steps: list[PlanPresetStepOut]
