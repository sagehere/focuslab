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
  date: string;
  module: ModuleType;
  accuracy_pct: number;
  avg_rt_ms: number | null;
  rt_sd_ms: number | null;
  impulsive_errors: number;
  calm_breaks_used: number;
  rage_click_events: number;
}

export interface ParentDashboardData {
  profile: ChildProfile;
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
