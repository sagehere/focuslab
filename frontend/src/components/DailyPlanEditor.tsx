import { useEffect, useMemo, useState } from 'react';
import { api } from '../api';
import type {
  AIAnalysisPlanRecommendation,
  ChildProfile,
  DailyPlan,
  DailyPlanStepDraft,
  ModuleType,
  PlanPhase,
  PlanPreset,
} from '../types';

interface DailyPlanEditorProps {
  profile: ChildProfile;
  plan: DailyPlan;
  aiDraftPlan?: AIAnalysisPlanRecommendation | null;
  onSaved: (updated: DailyPlan) => void;
  onCancel: () => void;
}

const MODULE_META: Record<
  ModuleType,
  {
    label: string;
    domain: string;
    unit: string;
    defaultPhase: PlanPhase;
    defaultMinutes: number;
    defaultTrialsJunior: number;
    defaultTrialsSenior: number;
    defaultTitle: string;
    defaultNote: string;
  }
> = {
  brake: {
    label: '刹车舱（冲动抑制）',
    domain: '动作抑制',
    unit: '次信号',
    defaultPhase: 'warmup',
    defaultMinutes: 3,
    defaultTrialsJunior: 12,
    defaultTrialsSenior: 14,
    defaultTitle: '神经热身：极速刹停',
    defaultNote: '绿灯快按、红灯立刻收手，先帮大脑切换进稳态。',
  },
  reading: {
    label: '审题舱（先圈词后解锁）',
    domain: '审题注意',
    unit: '题',
    defaultPhase: 'core',
    defaultMinutes: 4,
    defaultTrialsJunior: 4,
    defaultTrialsSenior: 5,
    defaultTitle: '黄金主训：审题陷阱雷达',
    defaultNote: '强制慢读 5 秒并圈出单位/否定词/限定条件后再作答。',
  },
  math_switch: {
    label: '稳算舱（变色符号切换）',
    domain: '认知切换',
    unit: '题',
    defaultPhase: 'switch',
    defaultMinutes: 4,
    defaultTrialsJunior: 10,
    defaultTrialsSenior: 12,
    defaultTitle: '思维切换：变色符号稳算',
    defaultNote: '盯紧加减乘变色符号，打破惯性抢算造成的粗心。',
  },
  recitation: {
    label: '记忆舱（阶梯挖空背诵）',
    domain: '间隔记忆',
    unit: '篇',
    defaultPhase: 'consolidate',
    defaultMinutes: 3,
    defaultTrialsJunior: 1,
    defaultTrialsSenior: 1,
    defaultTitle: '温和收尾：阶梯挖空复习',
    defaultNote: '优先复习今日到期课文，用成就感结束训练。',
  },
};

const PHASE_OPTIONS: { value: PlanPhase; label: string }[] = [
  { value: 'warmup', label: '阶段一 · 抑制热身' },
  { value: 'core', label: '阶段二 · 黄金主训' },
  { value: 'switch', label: '阶段三 · 认知切换' },
  { value: 'consolidate', label: '阶段四 · 间隔巩固' },
  { value: 'custom', label: '自定义强化' },
];

const WEEKDAY_NAMES = [
  { day: 1, label: '周一' },
  { day: 2, label: '周二' },
  { day: 3, label: '周三' },
  { day: 4, label: '周四' },
  { day: 5, label: '周五' },
  { day: 6, label: '周六' },
  { day: 7, label: '周日' },
];

const TIME_ANCHOR_CHIPS = [
  '放学后 17:30',
  '写作业前 18:30',
  '晚饭后 19:30',
  '睡前 20:30',
];

const MODULE_SHORT: Record<ModuleType, string> = {
  brake: '刹车',
  reading: '审题',
  math_switch: '稳算',
  recitation: '记忆',
};

export function DailyPlanEditor({
  profile,
  plan,
  aiDraftPlan,
  onSaved,
  onCancel,
}: DailyPlanEditorProps) {
  const [presets, setPresets] = useState<PlanPreset[]>([]);
  const [title, setTitle] = useState(aiDraftPlan?.title || plan.title);
  const [presetKey, setPresetKey] = useState(aiDraftPlan?.recommended_preset_key || plan.preset_key);
  const [preferredTime, setPreferredTime] = useState(aiDraftPlan?.preferred_time || plan.preferred_time);
  const [activeDays, setActiveDays] = useState<number[]>(aiDraftPlan?.active_days || plan.active_days);
  const [scienceNote, setScienceNote] = useState(aiDraftPlan?.science_note || plan.science_note);
  const [steps, setSteps] = useState<DailyPlanStepDraft[]>(() =>
    aiDraftPlan
      ? aiDraftPlan.steps.map((s) => ({
          module: s.module,
          phase: s.phase,
          title: s.title,
          target_minutes: s.target_minutes,
          target_trials: s.target_trials,
          note: s.note,
          enabled: s.enabled,
        }))
      : plan.steps.map((s) => ({
          id: s.id,
          module: s.module,
          phase: s.phase,
          title: s.title,
          target_minutes: s.target_minutes,
          target_trials: s.target_trials,
          note: s.note,
          enabled: s.enabled,
        })),
  );
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.listPlanPresets(profile.age).then(setPresets).catch(() => {});
  }, [profile.age]);

  const isJunior = profile.age <= 10;

  // Live scientific evaluation matching backend rules
  const liveEval = useMemo(() => {
    const recMin = isJunior ? 10 : 12;
    const recMax = isJunior ? 18 : 25;
    const enabled = steps.filter((s) => s.enabled);
    const totalMinutes = enabled.reduce((acc, s) => acc + (Number(s.target_minutes) || 0), 0);
    const uniqueMods = Array.from(new Set(enabled.map((s) => s.module)));
    const domains = uniqueMods.map((m) => MODULE_META[m].domain);
    const hasWarmup = enabled.length > 0 && enabled[0].module === 'brake';
    const hasCooldown = enabled.length >= 2 && enabled[enabled.length - 1].module === 'recitation';

    const tips: { level: 'ok' | 'hint'; text: string }[] = [];
    if (enabled.length === 0) {
      return {
        grade: '待配置',
        totalMinutes: 0,
        recMin,
        recMax,
        domains: [],
        tips: [{ level: 'hint' as const, text: '请至少启用 1 项训练步骤后再保存。' }],
      };
    }

    if (totalMinutes < 6) {
      tips.push({
        level: 'hint',
        text: `总时长 ${totalMinutes} 分钟偏短，建议保持在 ${recMin}–${recMax} 分钟黄金专注区间。`,
      });
    } else if (totalMinutes > recMax) {
      tips.push({
        level: 'hint',
        text: `${isJunior ? '7–10 岁' : '11–16 岁'}推荐单次 ${recMin}–${recMax} 分钟，当前 ${totalMinutes} 分钟偏长，谨防前额叶疲劳。`,
      });
    } else {
      tips.push({
        level: 'ok',
        text: `总时长 ${totalMinutes} 分钟，契合${isJunior ? '7–10 岁' : '11–16 岁'}短时高频黄金窗口（${recMin}–${recMax} 分钟）。`,
      });
    }

    if (hasWarmup) {
      tips.push({
        level: 'ok',
        text: '第 1 步以「刹车舱」热身，可先稳住多动冲动，再进入审题/稳算主训。',
      });
    } else {
      tips.push({
        level: 'hint',
        text: '科学建议：将「刹车舱」放在第 1 步热身 2–3 分钟，后续审题和稳算更不易抢答。',
      });
    }

    if (uniqueMods.length >= 3) {
      tips.push({
        level: 'ok',
        text: `已覆盖 ${uniqueMods.length} 大维度（${domains.join(' / ')}），多通道切换减少倦怠。`,
      });
    }
    if (hasCooldown) {
      tips.push({
        level: 'ok',
        text: '以「记忆舱」温和收尾，避免高强度计时后产生紧绷情绪。',
      });
    }

    let grade = '建议微调';
    if (totalMinutes >= recMin && totalMinutes <= recMax && hasWarmup && uniqueMods.length >= 3) {
      grade = '科学均衡';
    } else if (totalMinutes <= recMax && uniqueMods.length >= 2) {
      grade = totalMinutes >= recMin ? '专项聚焦' : '轻量护航';
    }

    return { grade, totalMinutes, recMin, recMax, domains, tips };
  }, [isJunior, steps]);

  const loadPresetIntoDraft = (preset: PlanPreset) => {
    setTitle(preset.name);
    setPresetKey(preset.key);
    setPreferredTime(preset.recommended_time);
    setActiveDays(preset.active_days);
    setScienceNote(preset.science_basis);
    setSteps(
      preset.steps.map((s) => ({
        module: s.module,
        phase: s.phase,
        title: s.title,
        target_minutes: s.target_minutes,
        target_trials: s.target_trials,
        note: s.note,
        enabled: true,
      })),
    );
    setError(null);
  };

  const toggleDay = (day: number) => {
    setActiveDays((prev) => {
      if (prev.includes(day)) {
        if (prev.length <= 1) return prev;
        return prev.filter((d) => d !== day);
      }
      return [...prev, day].sort((a, b) => a - b);
    });
  };

  const updateStep = (index: number, patch: Partial<DailyPlanStepDraft>) => {
    setSteps((prev) =>
      prev.map((step, i) => {
        if (i !== index) return step;
        // When changing module, auto-fill sensible defaults for trials/unit/phase
        if (patch.module && patch.module !== step.module) {
          const meta = MODULE_META[patch.module];
          const oldMeta = MODULE_META[step.module];
          const isDefaultTitle =
            !step.title.trim() || step.title === oldMeta.defaultTitle;
          return {
            ...step,
            ...patch,
            phase: meta.defaultPhase,
            target_minutes: meta.defaultMinutes,
            target_trials: isJunior ? meta.defaultTrialsJunior : meta.defaultTrialsSenior,
            title: isDefaultTitle ? meta.defaultTitle : step.title,
            note: step.note === oldMeta.defaultNote ? meta.defaultNote : step.note,
          };
        }
        return { ...step, ...patch };
      }),
    );
    setPresetKey('custom');
  };

  const moveStep = (index: number, direction: -1 | 1) => {
    const target = index + direction;
    if (target < 0 || target >= steps.length) return;
    setSteps((prev) => {
      const next = [...prev];
      const [item] = next.splice(index, 1);
      next.splice(target, 0, item);
      return next;
    });
    setPresetKey('custom');
  };

  const removeStep = (index: number) => {
    if (steps.length <= 1) return;
    setSteps((prev) => prev.filter((_, i) => i !== index));
    setPresetKey('custom');
  };

  const addStep = (mod: ModuleType) => {
    if (steps.length >= 8) return;
    const meta = MODULE_META[mod];
    setSteps((prev) => [
      ...prev,
      {
        module: mod,
        phase: meta.defaultPhase,
        title: meta.defaultTitle,
        target_minutes: meta.defaultMinutes,
        target_trials: isJunior ? meta.defaultTrialsJunior : meta.defaultTrialsSenior,
        note: meta.defaultNote,
        enabled: true,
      },
    ]);
    setPresetKey('custom');
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!title.trim()) {
      setError('请填写计划名称');
      return;
    }
    if (!steps.some((s) => s.enabled)) {
      setError('请至少保留 1 项启用的训练步骤');
      return;
    }

    setSaving(true);
    try {
      const updated = await api.updateDailyPlan(profile.id, {
        title: title.trim(),
        preset_key: presetKey,
        preferred_time: preferredTime.trim() || '放学后 17:30',
        active_days: activeDays,
        science_note: scienceNote.trim(),
        steps: steps.map((s) => ({
          ...(s.id ? { id: s.id } : {}),
          module: s.module,
          phase: s.phase,
          title: s.title.trim() || MODULE_META[s.module].defaultTitle,
          target_minutes: Math.max(1, Math.min(20, Number(s.target_minutes) || 3)),
          target_trials: Math.max(1, Math.min(40, Number(s.target_trials) || 1)),
          note: s.note.trim(),
          enabled: s.enabled,
        })),
      });
      onSaved(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : '保存失败，请重试');
    } finally {
      setSaving(false);
    }
  };

  const handleResetDefault = async () => {
    setSaving(true);
    setError(null);
    try {
      const updated = await api.applyPlanPreset(profile.id, 'balanced');
      onSaved(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : '恢复默认方案失败');
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={handleSave} style={{ display: 'grid', gap: '1.25rem' }}>
      <section className="panel">
        <div className="arena-header" style={{ marginBottom: '0.5rem' }}>
          <div>
            <span className="tag">每日计划编辑器 · {profile.name} ({profile.age}岁)</span>
            <h2 style={{ marginTop: '0.35rem' }}>自定义你的科学每日训练计划</h2>
            <p className="muted" style={{ margin: 0, fontSize: '0.88rem' }}>
              可先一键套用分龄科学模板，再自由增删模块、调整顺序、时长、题量与每周训练节律。
            </p>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            <button
              id="btn-plan-reset-default"
              type="button"
              className="btn"
              disabled={saving}
              onClick={handleResetDefault}
            >
              恢复科学推荐默认
            </button>
            <button id="btn-plan-editor-cancel" type="button" className="btn" onClick={onCancel}>
              返回
            </button>
          </div>
        </div>

        {/* 1. Scientific Preset Picker */}
        <div style={{ marginTop: '1.1rem' }}>
          <h3>1. 一键套用科学编排模板（可在此基础上微调）</h3>
          <div className="preset-grid">
            {presets.map((p) => (
              <button
                key={p.key}
                id={`preset-${p.key}`}
                type="button"
                className={`preset-card ${presetKey === p.key ? 'selected' : ''}`}
                onClick={() => loadPresetIntoDraft(p)}
              >
                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.4rem' }}>
                    <span className="tag">{p.badge}</span>
                    <span className="mono muted" style={{ fontSize: '0.8rem' }}>
                      约 {p.total_minutes} 分钟
                    </span>
                  </div>
                  <div style={{ fontWeight: 700, marginTop: '0.5rem', fontSize: '0.96rem' }}>
                    {p.name}
                  </div>
                  <p className="muted" style={{ fontSize: '0.82rem', margin: '0.35rem 0 0' }}>
                    {p.summary}
                  </p>
                </div>
                <div className="mono" style={{ fontSize: '0.78rem', color: 'var(--primary)' }}>
                  {p.steps.map((st) => MODULE_SHORT[st.module]).join(' → ')}
                </div>
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* 2. Plan Metadata & Weekly Rhythm */}
      <section className="panel">
        <h3>2. 计划名称与每周习惯锚点</h3>
        <div className="editor-fields-grid" style={{ marginTop: '0.75rem' }}>
          <label className="field-label">
            计划名称
            <input
              id="input-plan-title"
              className="input"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              maxLength={100}
              required
            />
          </label>

          <label className="field-label">
            每日推荐时段（习惯锚点）
            <input
              id="input-plan-time"
              className="input"
              value={preferredTime}
              onChange={(e) => setPreferredTime(e.target.value)}
              placeholder="如：放学后 17:30"
              maxLength={48}
            />
            <div className="quick-chip-row">
              {TIME_ANCHOR_CHIPS.map((chip) => (
                <button
                  key={chip}
                  type="button"
                  className="quick-chip"
                  onClick={() => setPreferredTime(chip)}
                >
                  {chip}
                </button>
              ))}
            </div>
          </label>
        </div>

        <div style={{ marginTop: '0.9rem' }}>
          <div className="field-label" style={{ marginBottom: '0.4rem' }}>
            每周训练日（未勾选日期自动标记为自由休息日，不中断连续打卡）
          </div>
          <div className="weekday-row">
            {WEEKDAY_NAMES.map(({ day, label }) => (
              <button
                key={day}
                id={`weekday-toggle-${day}`}
                type="button"
                className={`weekday-pill ${activeDays.includes(day) ? 'active' : ''}`}
                onClick={() => toggleDay(day)}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        <label className="field-label" style={{ marginTop: '0.9rem' }}>
          科学说明 / 给自己的鼓励语（选填）
          <input
            id="input-plan-note"
            className="input"
            value={scienceNote}
            onChange={(e) => setScienceNote(e.target.value)}
            placeholder="例如：先慢后快，遇到卡壳先呼吸 30 秒"
            maxLength={500}
          />
        </label>
      </section>

      {/* 3. Step-by-Step Arrangement */}
      <section className="panel">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.6rem' }}>
          <div>
            <h3 style={{ margin: 0 }}>3. 自由编排训练步骤（共 {steps.length} 步，最多 8 步）</h3>
            <p className="muted" style={{ margin: '0.2rem 0 0', fontSize: '0.84rem' }}>
              通过上移/下移安排先后顺序，自定义每步的时长与题量，实际进入训练时会自动按此题量执行。
            </p>
          </div>
          <span className="mono tag">预计每日总计 {liveEval.totalMinutes} 分钟</span>
        </div>

        <div className="editor-step-list">
          {steps.map((step, idx) => {
            const modMeta = MODULE_META[step.module];
            return (
              <div
                key={step.id ?? `draft-${idx}`}
                className={`editor-step-card ${step.enabled ? '' : 'disabled-step'}`}
              >
                <div className="editor-step-head">
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <span className="tag mono">第 {idx + 1} 步</span>
                    <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.84rem', cursor: 'pointer' }}>
                      <input
                        type="checkbox"
                        checked={step.enabled}
                        onChange={(e) => updateStep(idx, { enabled: e.target.checked })}
                      />
                      {step.enabled ? '已启用' : '已暂停'}
                    </label>
                  </div>

                  <div style={{ display: 'flex', gap: '0.35rem' }}>
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={idx === 0}
                      onClick={() => moveStep(idx, -1)}
                      aria-label="上移此步骤"
                    >
                      ↑ 上移
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={idx === steps.length - 1}
                      onClick={() => moveStep(idx, 1)}
                      aria-label="下移此步骤"
                    >
                      ↓ 下移
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm btn-ghost"
                      disabled={steps.length <= 1}
                      onClick={() => removeStep(idx)}
                    >
                      删除
                    </button>
                  </div>
                </div>

                <div className="editor-fields-grid">
                  <label className="field-label">
                    训练舱模块
                    <select
                      className="select"
                      value={step.module}
                      onChange={(e) => updateStep(idx, { module: e.target.value as ModuleType })}
                    >
                      {(Object.keys(MODULE_META) as ModuleType[]).map((m) => (
                        <option key={m} value={m}>
                          {MODULE_META[m].label}
                        </option>
                      ))}
                    </select>
                  </label>

                  <label className="field-label">
                    科学阶段定位
                    <select
                      className="select"
                      value={step.phase}
                      onChange={(e) => updateStep(idx, { phase: e.target.value as PlanPhase })}
                    >
                      {PHASE_OPTIONS.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </label>

                  <label className="field-label">
                    步骤名称
                    <input
                      className="input"
                      value={step.title}
                      onChange={(e) => updateStep(idx, { title: e.target.value })}
                      maxLength={80}
                      required
                    />
                  </label>

                  <label className="field-label">
                    计划时长（分钟）
                    <input
                      type="number"
                      min={1}
                      max={20}
                      className="input mono"
                      value={step.target_minutes}
                      onChange={(e) => updateStep(idx, { target_minutes: Number(e.target.value) })}
                    />
                  </label>

                  <label className="field-label">
                    目标量（{modMeta.unit}）
                    <input
                      type="number"
                      min={1}
                      max={step.module === 'recitation' ? 5 : 30}
                      className="input mono"
                      value={step.target_trials}
                      onChange={(e) => updateStep(idx, { target_trials: Number(e.target.value) })}
                    />
                  </label>
                </div>

                <label className="field-label">
                  本步小贴士 / 自定义重点（选填）
                  <input
                    className="input"
                    value={step.note}
                    onChange={(e) => updateStep(idx, { note: e.target.value })}
                    placeholder="如：今天重点看清单位换算"
                    maxLength={240}
                  />
                </label>
              </div>
            );
          })}
        </div>

        {steps.length < 8 && (
          <div style={{ marginTop: '0.9rem', display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
            <span className="muted" style={{ fontSize: '0.84rem' }}>添加训练步骤：</span>
            {(['brake', 'reading', 'math_switch', 'recitation'] as ModuleType[]).map((m) => (
              <button
                key={m}
                id={`btn-add-step-${m}`}
                type="button"
                className="btn btn-sm"
                onClick={() => addStep(m)}
              >
                + {MODULE_SHORT[m]}舱
              </button>
            ))}
          </div>
        )}
      </section>

      {/* 4. Live Scientific Health Check & Save */}
      <section className="panel">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.6rem', marginBottom: '0.75rem' }}>
          <h3 style={{ margin: 0 }}>实时科学合理性体检</h3>
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
            <span className="tag">{liveEval.grade}</span>
            <span className="mono muted" style={{ fontSize: '0.84rem' }}>
              建议区间 {liveEval.recMin}–{liveEval.recMax} 分钟
            </span>
          </div>
        </div>

        <div className="science-tips">
          {liveEval.tips.map((tip, idx) => (
            <div
              key={idx}
              className={`science-tip ${tip.level === 'ok' ? 'science-tip-ok' : 'science-tip-hint'}`}
            >
              <span>{tip.level === 'ok' ? '✓' : '!'}</span>
              <span>{tip.text}</span>
            </div>
          ))}
        </div>

        {error && (
          <div className="feedback-banner feedback-hint" style={{ marginTop: '0.9rem' }}>
            {error}
          </div>
        )}

        <div style={{ display: 'flex', gap: '0.75rem', justifyContent: 'flex-end', flexWrap: 'wrap', marginTop: '1.15rem' }}>
          <button type="button" className="btn" onClick={onCancel}>
            取消
          </button>
          <button
            id="btn-save-daily-plan"
            type="submit"
            className="btn btn-primary btn-lg"
            disabled={saving}
          >
            {saving ? '保存中...' : '保存我的每日计划'}
          </button>
        </div>
      </section>
    </form>
  );
}
