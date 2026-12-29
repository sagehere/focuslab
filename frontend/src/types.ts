export type ThemeMode = 'explorer' | 'lab';
export type MoodType = 'energetic' | 'calm' | 'tired' | 'frustrated';
export type ModuleType = 'brake' | 'reading' | 'math_switch' | 'recitation';

export interface ChildProfile {
  id: number;
  name: string;
  age: number;
  theme_mode: ThemeMode;
  daily_goal_minutes: number;
  calm_badges: number;
  focus_points: number;
  current_mood: MoodType | null;
  mood_updated_at: string | null;
  today_minutes: number;
  today_sessions: number;
}

export interface SessionStartResponse {
  session_id: number;
  module: ModuleType;
  recommended_difficulty: number;
  mood_adjusted: boolean;
  message: string;
}

export interface TrialSubmitResponse {
  trial_id: number;
  next_difficulty: number;
  suggest_calm_break: boolean;
  encouragement: string;
}

export interface SessionSummary {
  session_id: number;
  module: ModuleType;
  total_trials: number;
  correct_trials: number;
  accuracy_pct: number;
  impulsive_errors: number;
  avg_rt_ms: number | null;
  rt_sd_ms: number | null;
  calm_breaks_used: number;
  points_earned: number;
  calm_badges_earned: number;
  highlight_message: string;
}

export interface ReadingSegment {
  text: string;
  is_trap: boolean;
}

export interface ReadingQuestion {
  id: number;
  age_group: 'junior' | 'senior';
  subject: string;
  difficulty: number;
  segments: ReadingSegment[];
  options: string[];
  correct_option_index: number;
  explanation: string;
  lock_seconds: number;
  is_custom: boolean;
}

export interface RecitationItem {
  id: number;
  profile_id: number | null;
  title: string;
  subject: string;
  age_group: 'junior' | 'senior';
  content: string;
  mastery_stage: number;
  repetitions: number;
  interval_days: number;
  next_review_at: string;
  due_now: boolean;
}

export interface ModuleStat {
  module: ModuleType;
  sessions: number;
  accuracy_pct: number;
  avg_rt_ms: number | null;
  rt_sd_ms: number | null;
  impulsive_rate_pct: number;
}

export interface SessionTrendPoint {
  session_id?: number;
  date: string;
  iso_date?: string;
  module: ModuleType;
  difficulty?: number;
  total_trials?: number;
  correct_trials?: number;
  duration_seconds?: number;
  mood_before?: MoodType | null;
  accuracy_pct: number;
  impulsive_rate_pct?: number;
  avg_rt_ms: number | null;
  rt_sd_ms: number | null;
  impulsive_errors: number;
  calm_breaks_used: number;
  rage_click_events: number;
}

export interface DailyProgressPoint {
  date: string;
  label: string;
  sessions: number;
  minutes: number;
  total_trials: number;
  accuracy_pct: number;
  impulsive_rate_pct: number;
  avg_rt_ms: number | null;
  avg_rt_sd_ms: number | null;
  calm_breaks: number;
  rage_clicks: number;
}

export interface MoodCorrelation {
  mood: string;
  label: string;
  sessions: number;
  accuracy_pct: number;
  impulsive_rate_pct: number;
  avg_rt_sd_ms: number | null;
  stress_events: number;
}

export interface ProgressDeltas {
  comparable: boolean;
  accuracy_delta_pct: number | null;
  impulsive_delta_pct: number | null;
  rt_sd_delta_ms: number | null;
  summary: string;
}

export interface ParentDashboardData {
  profile: ChildProfile;
  window_days: number;
  total_sessions: number;
  total_minutes: number;
  overall_accuracy_pct: number;
  overall_impulsive_rate_pct: number;
  avg_rt_sd_ms: number | null;
  total_calm_breaks: number;
  total_rage_clicks: number;
  emotion_trigger_insight: string;
  module_stats: ModuleStat[];
  recent_trends: SessionTrendPoint[];
  daily_summaries: DailyProgressPoint[];
  mood_correlations: MoodCorrelation[];
  progress_deltas: ProgressDeltas;
}

export type PlanPhase = 'warmup' | 'core' | 'switch' | 'consolidate' | 'custom';
export type PlanStepStatus = 'pending' | 'completed' | 'skipped';

export interface PlanScienceTip {
  level: 'ok' | 'hint';
  text: string;
}

export interface PlanScienceEvaluation {
  grade: string;
  total_minutes: number;
  recommended_min_minutes: number;
  recommended_max_minutes: number;
  has_warmup: boolean;
  covered_domains: string[];
  tips: PlanScienceTip[];
}

export interface PlanMoodAdvice {
  suggest_light_mode: boolean;
  tone: 'positive' | 'gentle' | 'neutral';
  message: string;
}

export interface DailyPlanStep {
  id: number;
  step_order: number;
  module: ModuleType;
  phase: PlanPhase;
  phase_label: string;
  title: string;
  target_minutes: number;
  target_trials: number;
  unit: string;
  note: string;
  enabled: boolean;
  today_status: PlanStepStatus;
  completed_session_id: number | null;
  completed_accuracy_pct: number | null;
  completed_at: string | null;
}

export interface DailyPlanStepDraft {
  id?: number;
  module: ModuleType;
  phase: PlanPhase;
  title: string;
  target_minutes: number;
  target_trials: number;
  note: string;
  enabled: boolean;
}

export interface DailyPlan {
  id: number;
  profile_id: number;
  title: string;
  preset_key: string;
  preferred_time: string;
  active_days: number[];
  science_note: string;
  is_customized: boolean;
  plan_date: string;
  is_rest_day: boolean;
  streak_days: number;
  total_planned_minutes: number;
  completed_minutes: number;
  completed_steps: number;
  total_enabled_steps: number;
  completion_pct: number;
  due_recitations_count: number;
  mood_advice: PlanMoodAdvice;
  science_evaluation: PlanScienceEvaluation;
  steps: DailyPlanStep[];
}

export interface PlanPresetStep {
  module: ModuleType;
  phase: PlanPhase;
  title: string;
  target_minutes: number;
  target_trials: number;
  note: string;
}

export interface PlanPreset {
  key: 'balanced' | 'anti_careless' | 'impulse_control' | 'light_recovery';
  name: string;
  badge: string;
  summary: string;
  science_basis: string;
  recommended_time: string;
  active_days: number[];
  total_minutes: number;
  steps: PlanPresetStep[];
}

// ---------- AI Exercise Generation Types ----------

export interface AIProviderPreset {
  key: string;
  name: string;
  base_url: string;
  default_model: string;
  note: string;
}

export interface AIServiceConfig {
  enabled: boolean;
  provider_name: string;
  base_url: string;
  model: string;
  temperature: number;
  timeout_seconds: number;
  max_tokens: number;
  has_api_key: boolean;
  api_key_masked: string;
  source: 'db' | 'env';
  is_ready: boolean;
  updated_at: string | null;
  presets: AIProviderPreset[];
}

export interface AIConnectionTestResult {
  ok: boolean;
  latency_ms: number;
  model_used: string;
  endpoint: string;
  message: string;
}

export interface AIModuleTemplate {
  module: ModuleType;
  label: string;
  cognitive_target: string;
  description: string;
  default_subject: string;
  suggested_subjects: string[];
  default_count: number;
  max_count: number;
  example_topics: Record<'junior' | 'senior', string[]>;
  publish_target: string;
  validation_rules: string[];
  output_schema_summary: Record<string, unknown>;
}

export interface AIPromptPreview {
  prompt_version: string;
  module: ModuleType;
  age_group: 'junior' | 'senior';
  system_prompt: string;
  user_prompt: string;
  output_schema_summary: Record<string, unknown>;
  diagnostic_context: Record<string, unknown> | null;
}

export interface AIReadingPayload {
  subject: string;
  difficulty: number;
  trap_type: string;
  segments: ReadingSegment[];
  options: string[];
  correct_option_index: number;
  explanation: string;
  lock_seconds: number;
  tags: string[];
}

export interface AIRecitationPayload {
  title: string;
  subject: string;
  difficulty: number;
  content: string;
  memory_tip: string;
  key_points: string[];
  tags: string[];
}

export interface AIMathSwitchPayload {
  a: number;
  b: number;
  op: '+' | '-' | '×';
  answer: number;
  choices: number[];
  switched_from_prev: boolean;
  trap_type: string;
  hint: string;
  difficulty: number;
  tags: string[];
}

export interface AIBrakeScenarioPayload {
  title: string;
  rule_summary: string;
  go_label: string;
  stop_label: string;
  go_cues: string[];
  stop_cues: string[];
  stop_ratio: number;
  ssd_ms: number;
  response_window_ms: number;
  coaching_tip: string;
  difficulty: number;
  tags: string[];
}

export interface AIGeneratedExercise {
  id: number;
  batch_id: number;
  profile_id: number | null;
  module: ModuleType;
  age_group: 'junior' | 'senior';
  subject: string;
  difficulty: number;
  title: string;
  tags: string[];
  payload: Record<string, unknown>;
  validation_notes: string[];
  status: 'draft' | 'published' | 'rejected' | 'archived';
  published_target_type: string | null;
  published_target_id: number | null;
  created_at: string;
  published_at: string | null;
}

export interface AIGenerationBatch {
  id: number;
  profile_id: number | null;
  module: ModuleType;
  age_group: 'junior' | 'senior';
  subject: string;
  topic: string;
  difficulty: number;
  requested_count: number;
  generated_count: number;
  provider_model: string;
  prompt_version: string;
  diagnostic_context: Record<string, unknown> | null;
  user_instruction: string;
  status: 'draft' | 'partially_published' | 'published' | 'archived' | 'failed';
  error_message: string | null;
  latency_ms: number | null;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  created_at: string;
  draft_count: number;
  published_count: number;
  rejected_count: number;
  items: AIGeneratedExercise[];
}

export interface AIPublishResponse {
  batch_id: number;
  published_count: number;
  published_ids: number[];
  target_summary: string;
  batch: AIGenerationBatch;
}

export interface MathSwitchExercise {
  id: number;
  title: string;
  subject: string;
  difficulty: number;
  a: number;
  b: number;
  op: '+' | '-' | '×';
  answer: number;
  choices: number[];
  switched_from_prev: boolean;
  trap_type: string;
  hint: string;
  tags: string[];
}

export interface BrakeScenario {
  id: number;
  title: string;
  difficulty: number;
  rule_summary: string;
  go_label: string;
  stop_label: string;
  go_cues: string[];
  stop_cues: string[];
  stop_ratio: number;
  ssd_ms: number;
  response_window_ms: number;
  coaching_tip: string;
  tags: string[];
}

export interface AIAnalysisModuleInsight {
  module: ModuleType;
  status: 'strong' | 'steady' | 'needs_focus' | 'insufficient_data';
  summary: string;
  next_action: string;
}

export interface AIAnalysisExerciseRecommendation {
  module: ModuleType;
  subject: string;
  topic: string;
  difficulty: number;
  count: number;
  rationale: string;
  user_instruction: string;
}

export interface AIAnalysisPlanRecommendation {
  recommended_preset_key: 'balanced' | 'anti_careless' | 'impulse_control' | 'light_recovery' | 'custom';
  title: string;
  preferred_time: string;
  active_days: number[];
  science_note: string;
  parent_coaching_tips: string[];
  steps: DailyPlanStepDraft[];
}

export interface AILearnerAnalysisPayload {
  headline: string;
  overall_stage: string;
  strengths: string[];
  risk_signals: string[];
  module_insights: AIAnalysisModuleInsight[];
  recommended_exercises: AIAnalysisExerciseRecommendation[];
  recommended_plan: AIAnalysisPlanRecommendation;
}

export interface AILearnerAnalysis {
  id: number;
  profile_id: number;
  window_days: number;
  provider_model: string;
  prompt_version: string;
  parent_focus_note: string;
  metrics_snapshot: Record<string, unknown>;
  analysis: AILearnerAnalysisPayload;
  plan_science_evaluation: PlanScienceEvaluation;
  latency_ms: number | null;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  created_at: string;
}

export interface AIAnalysisPromptPreview {
  prompt_version: string;
  profile_id: number;
  window_days: number;
  system_prompt: string;
  user_prompt: string;
  metrics_snapshot: Record<string, unknown>;
}
