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
    session_id: Optional[int] = None
    date: str
    iso_date: str = ""
    module: str
    difficulty: int = 2
    total_trials: int = 0
    correct_trials: int = 0
    duration_seconds: int = 0
    mood_before: Optional[str] = None
    accuracy_pct: float
    impulsive_rate_pct: float = 0.0
    avg_rt_ms: Optional[float]
    rt_sd_ms: Optional[float]
    impulsive_errors: int
    calm_breaks_used: int
    rage_click_events: int


class DailyProgressPoint(BaseModel):
    date: str  # YYYY-MM-DD
    label: str  # MM-DD
    sessions: int
    minutes: int
    total_trials: int
    accuracy_pct: float
    impulsive_rate_pct: float
    avg_rt_ms: Optional[float] = None
    avg_rt_sd_ms: Optional[float] = None
    calm_breaks: int = 0
    rage_clicks: int = 0


class MoodCorrelationOut(BaseModel):
    mood: str  # energetic | calm | tired | frustrated | unknown
    label: str
    sessions: int
    accuracy_pct: float
    impulsive_rate_pct: float
    avg_rt_sd_ms: Optional[float] = None
    stress_events: int = 0


class ProgressDeltasOut(BaseModel):
    comparable: bool = False
    accuracy_delta_pct: Optional[float] = None
    impulsive_delta_pct: Optional[float] = None
    rt_sd_delta_ms: Optional[float] = None
    summary: str = ""


class ParentDashboardOut(BaseModel):
    profile: ProfileOut
    window_days: int = 30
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
    daily_summaries: list[DailyProgressPoint] = Field(default_factory=list)
    mood_correlations: list[MoodCorrelationOut] = Field(default_factory=list)
    progress_deltas: ProgressDeltasOut = Field(default_factory=ProgressDeltasOut)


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


# ---------- AI Service & Exercise Generation Schemas ----------


class AIProviderPresetOut(BaseModel):
    key: str
    name: str
    base_url: str
    default_model: str
    note: str


class AIServiceConfigOut(BaseModel):
    enabled: bool
    provider_name: str
    base_url: str
    model: str
    temperature: float
    timeout_seconds: int
    max_tokens: int
    has_api_key: bool
    api_key_masked: str
    source: str  # db | env
    is_ready: bool
    updated_at: Optional[datetime] = None
    presets: list[AIProviderPresetOut] = Field(default_factory=list)


class AIServiceConfigUpdate(BaseModel):
    enabled: bool = True
    provider_name: str = Field(default="OpenAI 兼容服务", min_length=1, max_length=80)
    base_url: str = Field(min_length=1, max_length=255)
    api_key: Optional[str] = None
    clear_api_key: bool = False
    model: str = Field(min_length=1, max_length=120)
    temperature: float = Field(default=0.7, ge=0.0, le=1.5)
    timeout_seconds: int = Field(default=60, ge=10, le=180)
    max_tokens: int = Field(default=2800, ge=256, le=8192)


class AIConnectionTestRequest(BaseModel):
    base_url: Optional[str] = Field(default=None, max_length=255)
    api_key: Optional[str] = None
    model: Optional[str] = Field(default=None, max_length=120)
    timeout_seconds: Optional[int] = Field(default=None, ge=5, le=120)


class AIConnectionTestResponse(BaseModel):
    ok: bool
    latency_ms: int
    model_used: str
    endpoint: str
    message: str


class AIReadingPayload(BaseModel):
    subject: str = Field(default="数学", max_length=32)
    difficulty: int = Field(default=2, ge=1, le=5)
    trap_type: str = Field(default="关键词与限定条件陷阱", max_length=80)
    segments: list[ReadingSegment] = Field(min_length=2)
    options: list[str] = Field(min_length=2, max_length=6)
    correct_option_index: int = Field(ge=0)
    explanation: str = Field(min_length=2, max_length=500)
    lock_seconds: int = Field(default=6, ge=3, le=15)
    tags: list[str] = Field(default_factory=list)


class AIRecitationPayload(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    subject: str = Field(default="语文", max_length=32)
    difficulty: int = Field(default=2, ge=1, le=5)
    content: str = Field(min_length=8, max_length=1500)
    memory_tip: str = Field(default="", max_length=300)
    key_points: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class AIMathSwitchPayload(BaseModel):
    a: int
    b: int
    op: str = Field(pattern=r"^(\+|-|×)$")
    answer: int
    choices: list[int] = Field(min_length=4, max_length=4)
    switched_from_prev: bool = False
    trap_type: str = Field(default="符号切换与细心验算", max_length=80)
    hint: str = Field(default="", max_length=260)
    difficulty: int = Field(default=2, ge=1, le=5)
    tags: list[str] = Field(default_factory=list)


class AIBrakeScenarioPayload(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    rule_summary: str = Field(min_length=4, max_length=240)
    go_label: str = Field(default="放行 · 快点！", max_length=24)
    stop_label: str = Field(default="红灯 · 刹住！", max_length=24)
    go_cues: list[str] = Field(min_length=3, max_length=10)
    stop_cues: list[str] = Field(min_length=3, max_length=8)
    stop_ratio: float = Field(default=0.32, ge=0.25, le=0.42)
    ssd_ms: int = Field(default=240, ge=160, le=340)
    response_window_ms: int = Field(default=1450, ge=1050, le=1900)
    coaching_tip: str = Field(default="", max_length=220)
    difficulty: int = Field(default=2, ge=1, le=5)
    tags: list[str] = Field(default_factory=list)


class AIGenerateRequest(BaseModel):
    profile_id: Optional[int] = None
    module: str = Field(pattern="^(reading|recitation|math_switch|brake)$")
    age_group: Optional[str] = Field(default=None, pattern="^(junior|senior)$")
    subject: str = Field(default="数学", max_length=32)
    topic: str = Field(default="", max_length=160)
    difficulty: int = Field(default=2, ge=1, le=5)
    count: int = Field(default=3, ge=1, le=12)
    user_instruction: str = Field(default="", max_length=2000)
    use_diagnostic_context: bool = True
    auto_publish: bool = False


class AIModuleTemplateOut(BaseModel):
    module: str
    label: str
    cognitive_target: str
    description: str
    default_subject: str
    suggested_subjects: list[str]
    default_count: int
    max_count: int
    example_topics: dict[str, list[str]]
    publish_target: str
    validation_rules: list[str]
    output_schema_summary: dict[str, Any]


class AIPromptPreviewResponse(BaseModel):
    prompt_version: str
    module: str
    age_group: str
    system_prompt: str
    user_prompt: str
    output_schema_summary: dict[str, Any]
    diagnostic_context: Optional[dict[str, Any]] = None


class AIGeneratedExerciseOut(BaseModel):
    id: int
    batch_id: int
    profile_id: Optional[int] = None
    module: str
    age_group: str
    subject: str
    difficulty: int
    title: str
    tags: list[str]
    payload: dict[str, Any]
    validation_notes: list[str]
    status: str
    published_target_type: Optional[str] = None
    published_target_id: Optional[int] = None
    created_at: datetime
    published_at: Optional[datetime] = None


class AIGeneratedExerciseUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=140)
    subject: Optional[str] = Field(default=None, max_length=32)
    difficulty: Optional[int] = Field(default=None, ge=1, le=5)
    tags: Optional[list[str]] = None
    payload: dict[str, Any]


class AIGeneratedExerciseStatusRequest(BaseModel):
    status: str = Field(pattern="^(draft|rejected|archived)$")


class AIGenerationBatchOut(BaseModel):
    id: int
    profile_id: Optional[int] = None
    module: str
    age_group: str
    subject: str
    topic: str
    difficulty: int
    requested_count: int
    generated_count: int
    provider_model: str
    prompt_version: str
    diagnostic_context: Optional[dict[str, Any]] = None
    user_instruction: str
    status: str
    error_message: Optional[str] = None
    latency_ms: Optional[int] = None
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    created_at: datetime
    draft_count: int = 0
    published_count: int = 0
    rejected_count: int = 0
    items: list[AIGeneratedExerciseOut] = Field(default_factory=list)


class AIPublishRequest(BaseModel):
    exercise_ids: Optional[list[int]] = None


class AIPublishResponse(BaseModel):
    batch_id: int
    published_count: int
    published_ids: list[int]
    target_summary: str
    batch: AIGenerationBatchOut


class MathSwitchExerciseOut(BaseModel):
    id: int
    title: str
    subject: str
    difficulty: int
    a: int
    b: int
    op: str
    answer: int
    choices: list[int]
    switched_from_prev: bool
    trap_type: str
    hint: str
    tags: list[str]


class BrakeScenarioOut(BaseModel):
    id: int
    title: str
    difficulty: int
    rule_summary: str
    go_label: str
    stop_label: str
    go_cues: list[str]
    stop_cues: list[str]
    stop_ratio: float
    ssd_ms: int
    response_window_ms: int
    coaching_tip: str
    tags: list[str]


# ---------- AI Performance Analysis & Prescription Schemas ----------


class AIAnalysisRequest(BaseModel):
    profile_id: int
    window_days: int = Field(default=30, ge=7, le=180)
    parent_focus_note: str = Field(default="", max_length=1000)


class AIAnalysisPromptPreviewResponse(BaseModel):
    prompt_version: str
    profile_id: int
    window_days: int
    system_prompt: str
    user_prompt: str
    metrics_snapshot: dict[str, Any]


class AIAnalysisModuleInsight(BaseModel):
    module: str = Field(pattern="^(brake|reading|math_switch|recitation)$")
    status: str = Field(default="steady", pattern="^(strong|steady|needs_focus|insufficient_data)$")
    summary: str = Field(min_length=2, max_length=320)
    next_action: str = Field(min_length=2, max_length=240)


class AIAnalysisExerciseRecommendation(BaseModel):
    module: str = Field(pattern="^(brake|reading|math_switch|recitation)$")
    subject: str = Field(default="数学", max_length=32)
    topic: str = Field(min_length=1, max_length=160)
    difficulty: int = Field(default=2, ge=1, le=5)
    count: int = Field(default=3, ge=1, le=12)
    rationale: str = Field(min_length=2, max_length=320)
    user_instruction: str = Field(default="", max_length=800)


class AIAnalysisPlanRecommendation(BaseModel):
    recommended_preset_key: str = Field(
        default="balanced",
        pattern="^(balanced|anti_careless|impulse_control|light_recovery|custom)$",
    )
    title: str = Field(min_length=1, max_length=100)
    preferred_time: str = Field(default="放学后 17:30", max_length=48)
    active_days: list[int] = Field(min_length=1, max_length=7)
    science_note: str = Field(default="", max_length=500)
    parent_coaching_tips: list[str] = Field(default_factory=list)
    steps: list[DailyPlanStepInput] = Field(min_length=1, max_length=8)


class AILearnerAnalysisPayload(BaseModel):
    headline: str = Field(min_length=2, max_length=200)
    overall_stage: str = Field(default="稳步适应期", max_length=60)
    strengths: list[str] = Field(default_factory=list)
    risk_signals: list[str] = Field(default_factory=list)
    module_insights: list[AIAnalysisModuleInsight] = Field(default_factory=list)
    recommended_exercises: list[AIAnalysisExerciseRecommendation] = Field(default_factory=list)
    recommended_plan: AIAnalysisPlanRecommendation


class AILearnerAnalysisOut(BaseModel):
    id: int
    profile_id: int
    window_days: int
    provider_model: str
    prompt_version: str
    parent_focus_note: str
    metrics_snapshot: dict[str, Any]
    analysis: AILearnerAnalysisPayload
    plan_science_evaluation: PlanScienceEvaluation
    latency_ms: Optional[int] = None
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    created_at: datetime

