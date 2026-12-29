import type {
  AIAnalysisPromptPreview,
  AIConnectionTestResult,
  AIGeneratedExercise,
  AIGenerationBatch,
  AILearnerAnalysis,
  AIModuleTemplate,
  AIPromptPreview,
  AIPublishResponse,
  AIServiceConfig,
  BrakeScenario,
  ChildProfile,
  DailyPlan,
  DailyPlanStepDraft,
  MathSwitchExercise,
  ModuleType,
  MoodType,
  ParentDashboardData,
  PlanPreset,
  PlanStepStatus,
  ReadingQuestion,
  ReadingSegment,
  RecitationItem,
  SessionStartResponse,
  SessionSummary,
  TrialSubmitResponse,
} from './types';

export function getLocalDateString(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  const d = String(now.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(path, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
  });
  if (!res.ok) {
    let msg = `请求失败 (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) msg = String(body.detail);
    } catch {
      // ignore non-json error
    }
    throw new Error(msg);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export const api = {
  listProfiles: () => request<ChildProfile[]>('/api/profiles'),

  createProfile: (payload: { name: string; age: number; daily_goal_minutes: number }) =>
    request<ChildProfile>('/api/profiles', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  checkinMood: (profileId: number, mood: MoodType) =>
    request<ChildProfile>(`/api/profiles/${profileId}/mood`, {
      method: 'POST',
      body: JSON.stringify({ mood }),
    }),

  startSession: (profileId: number, module: ModuleType) =>
    request<SessionStartResponse>('/api/training/sessions/start', {
      method: 'POST',
      body: JSON.stringify({ profile_id: profileId, module }),
    }),

  submitTrial: (
    sessionId: number,
    payload: {
      trial_index: number;
      difficulty: number;
      is_correct: boolean;
      is_impulsive_error?: boolean;
      reaction_time_ms?: number;
      meta?: Record<string, unknown>;
    },
  ) =>
    request<TrialSubmitResponse>(`/api/training/sessions/${sessionId}/trial`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  endSession: (
    sessionId: number,
    payload: {
      final_difficulty: number;
      calm_breaks_used: number;
      rage_click_events: number;
      duration_seconds: number;
      plan_step_id?: number;
      plan_date?: string;
    },
  ) =>
    request<SessionSummary>(`/api/training/sessions/${sessionId}/end`, {
      method: 'POST',
      body: JSON.stringify({
        ...payload,
        plan_date: payload.plan_date || getLocalDateString(),
      }),
    }),

  getReadingQuestions: (ageGroup: 'junior' | 'senior') =>
    request<ReadingQuestion[]>(`/api/training/reading-questions?age_group=${ageGroup}`),

  listRecitations: (profileId: number, ageGroup: 'junior' | 'senior') =>
    request<RecitationItem[]>(`/api/recitation?profile_id=${profileId}&age_group=${ageGroup}`),

  createRecitation: (payload: {
    profile_id?: number;
    title: string;
    subject: string;
    age_group: 'junior' | 'senior';
    content: string;
  }) =>
    request<RecitationItem>('/api/recitation', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  reviewRecitation: (
    itemId: number,
    profileId: number,
    payload: { quality: number; stage_completed: number },
  ) =>
    request<RecitationItem>(`/api/recitation/${itemId}/review?profile_id=${profileId}`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  deleteRecitation: (itemId: number) =>
    request<void>(`/api/recitation/${itemId}`, { method: 'DELETE' }),

  verifyParentPin: (pin: string) =>
    request<{ verified: boolean }>('/api/parent/verify-pin', {
      method: 'POST',
      body: JSON.stringify({ pin }),
    }),

  getParentDashboard: (profileId: number, pin: string, days = 30) =>
    request<ParentDashboardData>(`/api/parent/dashboard/${profileId}?days=${days}`, {
      headers: { 'X-Parent-Pin': pin },
    }),

  createCustomReadingQuestion: (
    pin: string,
    payload: {
      age_group: 'junior' | 'senior';
      subject: string;
      difficulty: number;
      segments: ReadingSegment[];
      options: string[];
      correct_option_index: number;
      explanation: string;
      lock_seconds: number;
    },
  ) =>
    request<ReadingQuestion>('/api/parent/reading-questions', {
      method: 'POST',
      headers: { 'X-Parent-Pin': pin },
      body: JSON.stringify(payload),
    }),

  listPlanPresets: (age: number) =>
    request<PlanPreset[]>(`/api/plans/presets?age=${age}`),

  getDailyPlan: (profileId: number, planDate?: string) =>
    request<DailyPlan>(`/api/plans/${profileId}?plan_date=${planDate || getLocalDateString()}`),

  updateDailyPlan: (
    profileId: number,
    payload: {
      title: string;
      preset_key: string;
      preferred_time: string;
      active_days: number[];
      science_note: string;
      steps: DailyPlanStepDraft[];
    },
    planDate?: string,
  ) =>
    request<DailyPlan>(`/api/plans/${profileId}?plan_date=${planDate || getLocalDateString()}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  applyPlanPreset: (
    profileId: number,
    presetKey: PlanPreset['key'],
    planDate?: string,
  ) =>
    request<DailyPlan>(
      `/api/plans/${profileId}/apply-preset?plan_date=${planDate || getLocalDateString()}`,
      {
        method: 'POST',
        body: JSON.stringify({ preset_key: presetKey }),
      },
    ),

  updatePlanStepStatus: (
    profileId: number,
    stepId: number,
    payload: {
      status: PlanStepStatus;
      session_id?: number;
      plan_date?: string;
    },
  ) =>
    request<DailyPlan>(`/api/plans/${profileId}/steps/${stepId}/status`, {
      method: 'POST',
      body: JSON.stringify({
        ...payload,
        plan_date: payload.plan_date || getLocalDateString(),
      }),
    }),

  // ---------- Child AI Exercise Pools ----------

  getMathExercises: (profileId: number, ageGroup: 'junior' | 'senior') =>
    request<MathSwitchExercise[]>(
      `/api/training/math-exercises?profile_id=${profileId}&age_group=${ageGroup}`,
    ),

  getBrakeScenarios: (profileId: number, ageGroup: 'junior' | 'senior') =>
    request<BrakeScenario[]>(
      `/api/training/brake-scenarios?profile_id=${profileId}&age_group=${ageGroup}`,
    ),

  // ---------- Parent AI Studio APIs ----------

  getAIConfig: (pin: string) =>
    request<AIServiceConfig>('/api/ai/config', {
      headers: { 'X-Parent-Pin': pin },
    }),

  updateAIConfig: (
    pin: string,
    payload: {
      enabled: boolean;
      provider_name: string;
      base_url: string;
      api_key?: string;
      clear_api_key?: boolean;
      model: string;
      temperature: number;
      timeout_seconds: number;
      max_tokens: number;
    },
  ) =>
    request<AIServiceConfig>('/api/ai/config', {
      method: 'PUT',
      headers: { 'X-Parent-Pin': pin },
      body: JSON.stringify(payload),
    }),

  testAIConfig: (
    pin: string,
    payload: {
      base_url?: string;
      api_key?: string;
      model?: string;
      timeout_seconds?: number;
    },
  ) =>
    request<AIConnectionTestResult>('/api/ai/config/test', {
      method: 'POST',
      headers: { 'X-Parent-Pin': pin },
      body: JSON.stringify(payload),
    }),

  listAITemplates: (pin: string) =>
    request<AIModuleTemplate[]>('/api/ai/templates', {
      headers: { 'X-Parent-Pin': pin },
    }),

  previewAIPrompt: (
    pin: string,
    payload: {
      profile_id?: number;
      module: ModuleType;
      age_group?: 'junior' | 'senior';
      subject: string;
      topic: string;
      difficulty: number;
      count: number;
      user_instruction: string;
      use_diagnostic_context: boolean;
    },
  ) =>
    request<AIPromptPreview>('/api/ai/prompts/preview', {
      method: 'POST',
      headers: { 'X-Parent-Pin': pin },
      body: JSON.stringify(payload),
    }),

  generateAIExercises: (
    pin: string,
    payload: {
      profile_id?: number;
      module: ModuleType;
      age_group?: 'junior' | 'senior';
      subject: string;
      topic: string;
      difficulty: number;
      count: number;
      user_instruction: string;
      use_diagnostic_context: boolean;
      auto_publish?: boolean;
    },
  ) =>
    request<AIGenerationBatch>('/api/ai/generate', {
      method: 'POST',
      headers: { 'X-Parent-Pin': pin },
      body: JSON.stringify(payload),
    }),

  listAIBatches: (pin: string, profileId?: number) => {
    const qs = profileId ? `?profile_id=${profileId}` : '';
    return request<AIGenerationBatch[]>(`/api/ai/batches${qs}`, {
      headers: { 'X-Parent-Pin': pin },
    });
  },

  updateAIExercise: (
    pin: string,
    exerciseId: number,
    payload: {
      title?: string;
      subject?: string;
      difficulty?: number;
      tags?: string[];
      payload: Record<string, unknown>;
    },
  ) =>
    request<AIGeneratedExercise>(`/api/ai/exercises/${exerciseId}`, {
      method: 'PUT',
      headers: { 'X-Parent-Pin': pin },
      body: JSON.stringify(payload),
    }),

  setAIExerciseStatus: (
    pin: string,
    exerciseId: number,
    status: 'draft' | 'rejected' | 'archived',
  ) =>
    request<AIGeneratedExercise>(`/api/ai/exercises/${exerciseId}/status`, {
      method: 'POST',
      headers: { 'X-Parent-Pin': pin },
      body: JSON.stringify({ status }),
    }),

  publishAIBatch: (pin: string, batchId: number, exerciseIds?: number[]) =>
    request<AIPublishResponse>(`/api/ai/batches/${batchId}/publish`, {
      method: 'POST',
      headers: { 'X-Parent-Pin': pin },
      body: JSON.stringify({ exercise_ids: exerciseIds ?? null }),
    }),

  deleteAIExercise: (pin: string, exerciseId: number) =>
    request<void>(`/api/ai/exercises/${exerciseId}`, {
      method: 'DELETE',
      headers: { 'X-Parent-Pin': pin },
    }),

  // ---------- AI Learner Performance Analysis ----------

  previewAIAnalysisPrompt: (
    pin: string,
    payload: { profile_id: number; window_days: number; parent_focus_note: string },
  ) =>
    request<AIAnalysisPromptPreview>('/api/ai/analysis/preview', {
      method: 'POST',
      headers: { 'X-Parent-Pin': pin },
      body: JSON.stringify(payload),
    }),

  generateAIAnalysis: (
    pin: string,
    payload: { profile_id: number; window_days: number; parent_focus_note: string },
  ) =>
    request<AILearnerAnalysis>('/api/ai/analysis/generate', {
      method: 'POST',
      headers: { 'X-Parent-Pin': pin },
      body: JSON.stringify(payload),
    }),

  listAIAnalyses: (pin: string, profileId: number) =>
    request<AILearnerAnalysis[]>(`/api/ai/analysis/${profileId}`, {
      headers: { 'X-Parent-Pin': pin },
    }),

  deleteAIAnalysis: (pin: string, analysisId: number) =>
    request<void>(`/api/ai/analysis/${analysisId}`, {
      method: 'DELETE',
      headers: { 'X-Parent-Pin': pin },
    }),
};
