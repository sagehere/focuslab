import { useCallback, useEffect, useState } from 'react';
import { api } from '../api';
import type {
  AIAnalysisExerciseRecommendation,
  AIAnalysisPlanRecommendation,
  AIAnalysisPromptPreview,
  AILearnerAnalysis,
  AIServiceConfig,
  ChildProfile,
  DailyPlan,
  ModuleType,
} from '../types';

interface AIAnalysisPanelProps {
  profile: ChildProfile;
  parentPin: string;
  windowDays: number;
  onApplyToExerciseStudio: (rec: AIAnalysisExerciseRecommendation) => void;
  onPlanUpdated: (updated: DailyPlan) => void;
  onEditRecommendedPlan: (planRec: AIAnalysisPlanRecommendation) => void;
  onOpenAIConfig: () => void;
}

const MODULE_LABELS: Record<ModuleType, string> = {
  brake: '刹车舱（冲动抑制）',
  reading: '审题舱（关键词抓取）',
  math_switch: '稳算舱（符号切换）',
  recitation: '记忆舱（阶梯背诵）',
};

const STATUS_META: Record<string, { label: string; cls: string }> = {
  strong: { label: '表现突出', cls: 'tag-success' },
  steady: { label: '稳步推进', cls: 'tag-neutral' },
  needs_focus: { label: '建议强化', cls: 'tag-amber' },
  insufficient_data: { label: '待起步', cls: 'tag-neutral' },
};

const WEEKDAY_SHORT: Record<number, string> = {
  1: '一',
  2: '二',
  3: '三',
  4: '四',
  5: '五',
  6: '六',
  7: '日',
};

export function AIAnalysisPanel({
  profile,
  parentPin,
  windowDays,
  onApplyToExerciseStudio,
  onPlanUpdated,
  onEditRecommendedPlan,
  onOpenAIConfig,
}: AIAnalysisPanelProps) {
  const [aiConfig, setAiConfig] = useState<AIServiceConfig | null>(null);
  const [analyses, setAnalyses] = useState<AILearnerAnalysis[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [focusNote, setFocusNote] = useState('');
  const [generating, setGenerating] = useState(false);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [promptPreview, setPromptPreview] = useState<AIAnalysisPromptPreview | null>(null);
  const [applyingPlan, setApplyingPlan] = useState(false);
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    const [cfg, list] = await Promise.all([
      api.getAIConfig(parentPin),
      api.listAIAnalyses(parentPin, profile.id),
    ]);
    setAiConfig(cfg);
    setAnalyses(list);
    setSelectedId((prev) => (prev && list.some((a) => a.id === prev) ? prev : list[0]?.id ?? null));
  }, [parentPin, profile.id]);

  useEffect(() => {
    loadData().catch(() => {});
  }, [loadData]);

  const activeReport = analyses.find((a) => a.id === selectedId) || analyses[0] || null;

  const handlePreviewPrompt = async () => {
    if (promptPreview) {
      setPromptPreview(null);
      return;
    }
    setLoadingPreview(true);
    setError(null);
    try {
      const prev = await api.previewAIAnalysisPrompt(parentPin, {
        profile_id: profile.id,
        window_days: windowDays,
        parent_focus_note: focusNote,
      });
      setPromptPreview(prev);
    } catch (err) {
      setError(err instanceof Error ? err.message : '无法加载提示词预览');
    } finally {
      setLoadingPreview(false);
    }
  };

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setGenerating(true);
    setError(null);
    setNotice(null);
    try {
      const created = await api.generateAIAnalysis(parentPin, {
        profile_id: profile.id,
        window_days: windowDays,
        parent_focus_note: focusNote,
      });
      setAnalyses((prev) => [created, ...prev]);
      setSelectedId(created.id);
      setPromptPreview(null);
      setNotice({
        ok: true,
        text: 'AI 成绩深度诊断已完成！结论已自动关联至「AI 练习工坊」，下方可直接一键带入出题或采纳调整每日计划。',
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'AI 成绩分析失败');
    } finally {
      setGenerating(false);
    }
  };

  const handleAdoptPlan = async (planRec: AIAnalysisPlanRecommendation) => {
    setApplyingPlan(true);
    setNotice(null);
    setError(null);
    try {
      const updated = await api.updateDailyPlan(profile.id, {
        title: planRec.title,
        preset_key: planRec.recommended_preset_key,
        preferred_time: planRec.preferred_time,
        active_days: planRec.active_days,
        science_note: planRec.science_note,
        steps: planRec.steps,
      });
      onPlanUpdated(updated);
      setNotice({
        ok: true,
        text: `已将 AI 推荐方案「${updated.title}」设为孩子当前的每日科学训练计划（共 ${updated.total_planned_minutes} 分钟）。`,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : '采纳每日计划失败');
    } finally {
      setApplyingPlan(false);
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await api.deleteAIAnalysis(parentPin, id);
      const next = analyses.filter((a) => a.id !== id);
      setAnalyses(next);
      setSelectedId(next[0]?.id ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : '删除报告失败');
    }
  };

  return (
    <div style={{ display: 'grid', gap: '1.1rem' }}>
      {/* Trigger & Context Form */}
      <form onSubmit={handleGenerate} className="panel" style={{ display: 'grid', gap: '0.85rem' }}>
        <div className="arena-header" style={{ marginBottom: 0 }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', flexWrap: 'wrap' }}>
              <span className="tag">AI 成绩诊断引擎</span>
              {aiConfig?.is_ready ? (
                <span className="tag tag-success">
                  {aiConfig.provider_name} · {aiConfig.model}
                </span>
              ) : (
                <span className="tag tag-amber">AI 服务未就绪</span>
              )}
              <span className="tag tag-neutral">分析窗口：近 {windowDays} 天</span>
            </div>
            <h2 style={{ marginTop: '0.35rem', marginBottom: '0.2rem' }}>
              用 AI 诊断「{profile.name}」近期表现，指导靶向出题与每日计划
            </h2>
            <p className="muted" style={{ margin: 0, fontSize: '0.85rem' }}>
              自动综合正确率、冲动误触率、反应时波动 (RT-SD)、情绪关联与当前每日计划，输出可直接一键执行的出题处方与计划调整方案。
            </p>
          </div>
          {!aiConfig?.is_ready && (
            <button type="button" className="btn btn-primary btn-sm" onClick={onOpenAIConfig}>
              去配置 AI 接口
            </button>
          )}
        </div>

        <label className="field-label">
          家长关注重点 / 近期校内作业场景补充（可选）
          <input
            id="input-ai-analysis-focus"
            className="input"
            value={focusNote}
            onChange={(e) => setFocusNote(e.target.value)}
            placeholder="例如：最近数学应用题总看漏单位，两周后要期中考试，希望控制每天在 15 分钟内..."
          />
        </label>

        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.6rem' }}>
          <span className="muted" style={{ fontSize: '0.82rem' }}>
            最新分析结论会自动注入「AI 练习工坊」出题提示词，让每次出题都更懂孩子。
          </span>
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            <button
              id="btn-analysis-preview"
              type="button"
              className="btn btn-sm"
              disabled={loadingPreview}
              onClick={handlePreviewPrompt}
            >
              {loadingPreview ? '组装中...' : promptPreview ? '隐藏数据快照与提示词' : '预览分析数据与提示词'}
            </button>
            <button
              id="btn-analysis-generate"
              type="submit"
              className="btn btn-primary"
              disabled={generating || !aiConfig?.is_ready}
            >
              {generating ? 'AI 深度分析中...' : `开始 AI 成绩分析（近 ${windowDays} 天）`}
            </button>
          </div>
        </div>

        {error && <div className="feedback-banner feedback-hint">{error}</div>}
        {notice && <div className={`feedback-banner ${notice.ok ? 'feedback-ok' : 'feedback-hint'}`}>{notice.text}</div>}

        {promptPreview && (
          <div className="panel-subtle" style={{ display: 'grid', gap: '0.65rem' }}>
            <strong>分析提示词与指标快照（版本 {promptPreview.prompt_version}）</strong>
            <pre className="ai-code-block">{promptPreview.user_prompt}</pre>
          </div>
        )}
      </form>

      {/* Historical Selector + Active Report */}
      {activeReport && (
        <div className="panel" style={{ display: 'grid', gap: '1rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
            <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
              {analyses.map((rep) => (
                <button
                  key={rep.id}
                  type="button"
                  className={`btn btn-sm ${rep.id === activeReport.id ? 'btn-primary' : ''}`}
                  onClick={() => setSelectedId(rep.id)}
                >
                  #{rep.id} · {rep.analysis.overall_stage}（{new Date(rep.created_at).toLocaleDateString()}）
                </button>
              ))}
            </div>
            <button
              type="button"
              className="btn btn-sm btn-ghost"
              onClick={() => handleDelete(activeReport.id)}
            >
              删除此报告
            </button>
          </div>

          {/* Headline Banner */}
          <div className="panel-subtle" style={{ display: 'grid', gap: '0.45rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
              <span className="tag tag-success">{activeReport.analysis.overall_stage}</span>
              <span className="mono muted" style={{ fontSize: '0.78rem' }}>
                近 {activeReport.window_days} 天 · {activeReport.provider_model}
                {activeReport.latency_ms ? ` · ${activeReport.latency_ms}ms` : ''}
                {activeReport.prompt_tokens != null
                  ? ` · Token ${activeReport.prompt_tokens}+${activeReport.completion_tokens ?? 0}`
                  : ''}
              </span>
            </div>
            <div style={{ fontSize: '1.05rem', fontWeight: 700, lineHeight: 1.5 }}>
              {activeReport.analysis.headline}
            </div>
          </div>

          {/* Strengths & Risk Signals */}
          <div className="charts-split-grid">
            <div className="panel-subtle" style={{ display: 'grid', gap: '0.45rem', alignContent: 'start' }}>
              <strong style={{ color: 'var(--success)', fontSize: '0.92rem' }}>核心亮点与进步</strong>
              <ul className="ai-bullet-list">
                {activeReport.analysis.strengths.map((s, idx) => (
                  <li key={idx}>{s}</li>
                ))}
              </ul>
            </div>
            <div className="panel-subtle" style={{ display: 'grid', gap: '0.45rem', alignContent: 'start' }}>
              <strong style={{ color: 'var(--amber)', fontSize: '0.92rem' }}>需重点关注的薄弱信号</strong>
              <ul className="ai-bullet-list">
                {activeReport.analysis.risk_signals.map((r, idx) => (
                  <li key={idx}>{r}</li>
                ))}
              </ul>
            </div>
          </div>

          {/* Module-by-Module Insights */}
          {activeReport.analysis.module_insights.length > 0 && (
            <div style={{ display: 'grid', gap: '0.6rem' }}>
              <h3 style={{ margin: 0 }}>分模块诊断解读</h3>
              <div className="preset-grid" style={{ marginTop: 0 }}>
                {activeReport.analysis.module_insights.map((mi) => {
                  const st = STATUS_META[mi.status] || STATUS_META.steady;
                  return (
                    <div key={mi.module} className="editor-step-card" style={{ gap: '0.45rem' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.4rem' }}>
                        <strong style={{ fontSize: '0.9rem' }}>{MODULE_LABELS[mi.module]}</strong>
                        <span className={`tag ${st.cls}`}>{st.label}</span>
                      </div>
                      <p className="muted" style={{ margin: 0, fontSize: '0.84rem' }}>{mi.summary}</p>
                      <div style={{ fontSize: '0.83rem' }}>
                        <strong>下一步动作：</strong>{mi.next_action}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Actionable Prescription 1: AI Exercise Generation */}
          {activeReport.analysis.recommended_exercises.length > 0 && (
            <div style={{ display: 'grid', gap: '0.65rem' }}>
              <div>
                <h3 style={{ margin: 0 }}>处方一：AI 靶向出题建议（直接用于 AI 练习工坊）</h3>
                <p className="muted" style={{ margin: '0.15rem 0 0', fontSize: '0.84rem' }}>
                  点击任意建议卡，系统将自动跳转到「AI 练习工坊」并填好模块、知识点、难度、数量与出题指令。
                </p>
              </div>
              <div style={{ display: 'grid', gap: '0.65rem' }}>
                {activeReport.analysis.recommended_exercises.map((rec, idx) => (
                  <div key={idx} className="editor-step-card" style={{ gap: '0.5rem' }}>
                    <div className="editor-step-head">
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', flexWrap: 'wrap' }}>
                        <span className="tag">{MODULE_LABELS[rec.module]}</span>
                        <strong>{rec.topic}</strong>
                        <span className="tag tag-neutral">{rec.subject} · Lv.{rec.difficulty} · {rec.count} 项</span>
                      </div>
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() => onApplyToExerciseStudio(rec)}
                      >
                        一键带入 AI 工坊出题 →
                      </button>
                    </div>
                    <div className="muted" style={{ fontSize: '0.85rem' }}>
                      <strong>诊断依据：</strong>{rec.rationale}
                    </div>
                    {rec.user_instruction && (
                      <div className="panel-subtle" style={{ padding: '0.45rem 0.7rem', fontSize: '0.82rem' }}>
                        <strong>预填出题指令：</strong>{rec.user_instruction}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Actionable Prescription 2: Daily Scientific Plan */}
          <div style={{ display: 'grid', gap: '0.7rem' }}>
            <div className="arena-header" style={{ marginBottom: 0 }}>
              <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', flexWrap: 'wrap' }}>
                  <h3 style={{ margin: 0 }}>处方二：AI 建议每日科学训练计划</h3>
                  <span className="tag tag-success">{activeReport.plan_science_evaluation.grade}</span>
                  <span className="tag tag-neutral mono">
                    每日约 {activeReport.plan_science_evaluation.total_minutes} 分钟
                  </span>
                </div>
                <p className="muted" style={{ margin: '0.2rem 0 0', fontSize: '0.85rem' }}>
                  {activeReport.analysis.recommended_plan.title} · 推荐时段 {activeReport.analysis.recommended_plan.preferred_time} · 训练日：周
                  {activeReport.analysis.recommended_plan.active_days.map((d) => WEEKDAY_SHORT[d]).join('、')}
                </p>
              </div>
              <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                <button
                  id="btn-ai-edit-plan"
                  type="button"
                  className="btn btn-sm"
                  onClick={() => onEditRecommendedPlan(activeReport.analysis.recommended_plan)}
                >
                  载入编辑器微调
                </button>
                <button
                  id="btn-ai-adopt-plan"
                  type="button"
                  className="btn btn-primary btn-sm"
                  disabled={applyingPlan}
                  onClick={() => handleAdoptPlan(activeReport.analysis.recommended_plan)}
                >
                  {applyingPlan ? '应用中...' : '一键采纳为当前计划'}
                </button>
              </div>
            </div>

            <div className="panel-subtle" style={{ fontSize: '0.86rem' }}>
              <strong>科学排布依据：</strong>{activeReport.analysis.recommended_plan.science_note}
            </div>

            <div style={{ display: 'grid', gap: '0.45rem' }}>
              {activeReport.analysis.recommended_plan.steps.map((s, idx) => (
                <div key={idx} className="editor-step-card" style={{ padding: '0.65rem 0.9rem', gap: '0.25rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.4rem', fontSize: '0.88rem' }}>
                    <span>
                      <strong className="mono">{idx + 1}.</strong> {s.title}
                      <span className="tag tag-neutral" style={{ marginLeft: '0.45rem' }}>{MODULE_LABELS[s.module]}</span>
                    </span>
                    <span className="mono muted">{s.target_minutes} 分钟 · {s.target_trials} 题/次</span>
                  </div>
                  {s.note && <div className="muted" style={{ fontSize: '0.81rem' }}>{s.note}</div>}
                </div>
              ))}
            </div>

            {activeReport.analysis.recommended_plan.parent_coaching_tips.length > 0 && (
              <div className="panel-subtle" style={{ display: 'grid', gap: '0.35rem' }}>
                <strong style={{ fontSize: '0.86rem' }}>家长日常陪练话术建议：</strong>
                <ul className="ai-bullet-list">
                  {activeReport.analysis.recommended_plan.parent_coaching_tips.map((tip, idx) => (
                    <li key={idx}>{tip}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
