import type {
  ChildProfile,
  DailyPlan,
  DailyPlanStepDraft,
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

  getParentDashboard: (profileId: number, pin: string) =>
    request<ParentDashboardData>(`/api/parent/dashboard/${profileId}`, {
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
};
