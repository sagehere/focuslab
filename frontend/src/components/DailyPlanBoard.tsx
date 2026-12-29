import { useState } from 'react';
import type {
  DailyPlan,
  DailyPlanStep,
  ModuleType,
  PlanStepStatus,
  ThemeMode,
} from '../types';

interface DailyPlanBoardProps {
  plan: DailyPlan;
  themeMode: ThemeMode;
  onStartStep: (step: DailyPlanStep) => void;
  onToggleStepStatus: (stepId: number, status: PlanStepStatus) => void;
  onEditPlan: () => void;
  onSwitchLightMode: () => void;
  switchingLight?: boolean;
}

const MODULE_SHORT: Record<ModuleType, string> = {
  brake: '刹车舱',
  reading: '审题舱',
  math_switch: '稳算舱',
  recitation: '记忆舱',
};

const WEEKDAY_LABELS = ['一', '二', '三', '四', '五', '六', '日'];

export function DailyPlanBoard({
  plan,
  themeMode,
  onStartStep,
  onToggleStepStatus,
  onEditPlan,
  onSwitchLightMode,
  switchingLight = false,
}: DailyPlanBoardProps) {
  const [showScience, setShowScience] = useState(false);

  const visibleSteps = plan.steps.filter((s) => s.enabled);
  const nextStep = visibleSteps.find((s) => s.today_status === 'pending') || null;
  const allDone = visibleSteps.length > 0 && !nextStep && plan.completed_steps > 0;

  const gradeTagClass =
    plan.science_evaluation.grade === '科学均衡'
      ? 'tag tag-success'
      : plan.science_evaluation.grade === '建议微调'
        ? 'tag tag-amber'
        : 'tag';

  return (
    <section className="panel" aria-label="今日科学训练计划">
      <div className="plan-header">
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
            <h2 style={{ margin: 0 }}>
              {themeMode === 'explorer' ? '2. 今日科学训练计划' : '02 / 今日科学执行计划'}
            </h2>
            <span className={gradeTagClass}>{plan.science_evaluation.grade}</span>
            {plan.is_customized && <span className="tag tag-neutral">已自定义</span>}
          </div>
          <div className="plan-meta-row">
            <span style={{ fontWeight: 600, fontSize: '0.94rem' }}>{plan.title}</span>
            <span className="muted" style={{ fontSize: '0.84rem' }}>
              · 习惯锚点：{plan.preferred_time}
            </span>
            {plan.streak_days > 0 && (
              <span className="tag tag-amber">已连续坚持 {plan.streak_days} 天</span>
            )}
          </div>
        </div>

        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
          <button
            id="btn-edit-plan"
            type="button"
            className="btn"
            onClick={onEditPlan}
          >
            编辑 / 自定义计划
          </button>
        </div>
      </div>

      {plan.is_rest_day && (
        <div className="feedback-banner feedback-ok" style={{ marginTop: '0.9rem', textAlign: 'left' }}>
          今日在你的周节律中设为「自由休息日」——可以安心放松，也可以随时自由选做热身。
        </div>
      )}

      {plan.mood_advice.tone === 'gentle' && (
        <div
          className="panel-subtle"
          style={{
            marginTop: '0.9rem',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '0.75rem',
          }}
        >
          <span style={{ fontSize: '0.88rem' }}>{plan.mood_advice.message}</span>
          {plan.mood_advice.suggest_light_mode && (
            <button
              id="btn-switch-light-plan"
              type="button"
              className="btn btn-sm btn-sos"
              disabled={switchingLight}
              onClick={onSwitchLightMode}
            >
              {switchingLight ? '切换中...' : '一键切为 8 分钟轻量护航'}
            </button>
          )}
        </div>
      )}

      <div className="plan-hero-bar">
        <div className="plan-hero-progress">
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'baseline',
              fontSize: '0.86rem',
              marginBottom: '0.4rem',
              gap: '0.5rem',
            }}
          >
            <span>
              今日计划进度：<strong>{plan.completed_steps}</strong> / {plan.total_enabled_steps} 步
            </span>
            <span className="mono muted">
              {plan.completed_minutes} / {plan.total_planned_minutes} 分钟（{plan.completion_pct}%）
            </span>
          </div>
          <div className="progress-track">
            <div className="progress-fill" style={{ width: `${plan.completion_pct}%` }} />
          </div>
        </div>

        <div>
          {nextStep ? (
            <button
              id="btn-start-daily-plan"
              type="button"
              className="btn btn-primary btn-lg"
              onClick={() => onStartStep(nextStep)}
            >
              {plan.completed_steps > 0
                ? `继续下一项：${MODULE_SHORT[nextStep.module]}`
                : `开始今日计划 · ${MODULE_SHORT[nextStep.module]}`}
            </button>
          ) : allDone ? (
            <span className="tag tag-success" style={{ padding: '0.45rem 0.9rem', fontSize: '0.88rem' }}>
              今日科学计划已全部达成！
            </span>
          ) : (
            <button type="button" className="btn btn-primary" onClick={onEditPlan}>
              调整计划步骤
            </button>
          )}
        </div>
      </div>

      <div className="plan-timeline">
        {visibleSteps.map((step, idx) => {
          const isCurrent = nextStep?.id === step.id;
          const isCompleted = step.today_status === 'completed';
          const isSkipped = step.today_status === 'skipped';

          return (
            <div
              key={step.id}
              id={`plan-step-${idx + 1}`}
              className={`plan-step-row ${isCurrent ? 'is-current' : ''} ${isCompleted ? 'is-completed' : ''} ${isSkipped ? 'is-skipped' : ''}`}
            >
              <div className="plan-step-badge mono" aria-hidden="true">
                {isCompleted ? '✓' : isSkipped ? '—' : idx + 1}
              </div>

              <div className="plan-step-body">
                <div className="plan-step-top">
                  <span className="tag tag-neutral">{step.phase_label}</span>
                  <span className="tag">{MODULE_SHORT[step.module]}</span>
                  <span className="mono muted" style={{ fontSize: '0.8rem' }}>
                    {step.target_minutes} 分钟 · {step.target_trials} {step.unit}
                  </span>
                  {step.module === 'recitation' && plan.due_recitations_count > 0 && !isCompleted && (
                    <span className="tag tag-amber">
                      今日 {plan.due_recitations_count} 篇待复习
                    </span>
                  )}
                  {isCompleted && (
                    <span className="tag tag-success">
                      已完成
                      {step.completed_accuracy_pct !== null
                        ? ` · 正确率 ${step.completed_accuracy_pct}%`
                        : ''}
                    </span>
                  )}
                  {isSkipped && <span className="tag tag-neutral">今日已跳过</span>}
                </div>

                <div className="plan-step-title">{step.title}</div>
                {step.note && <p className="plan-step-note">{step.note}</p>}
              </div>

              <div className="plan-step-actions">
                {isSkipped ? (
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => onToggleStepStatus(step.id, 'pending')}
                  >
                    恢复今日任务
                  </button>
                ) : (
                  <>
                    <button
                      id={`btn-run-step-${step.id}`}
                      type="button"
                      className={`btn btn-sm ${isCurrent ? 'btn-primary' : ''}`}
                      onClick={() => onStartStep(step)}
                    >
                      {isCompleted ? '再练一次' : isCurrent ? '开始训练' : '提前开始'}
                    </button>
                    {!isCompleted && (
                      <button
                        type="button"
                        className="btn btn-ghost"
                        onClick={() => onToggleStepStatus(step.id, 'skipped')}
                        title="仅跳过今天，不影响长期计划"
                      >
                        今日跳过
                      </button>
                    )}
                  </>
                )}
              </div>
            </div>
          );
        })}
      </div>

      <div className="science-strip">
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            flexWrap: 'wrap',
            gap: '0.6rem',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
            <span className="muted" style={{ fontSize: '0.82rem' }}>每周训练日：</span>
            <div className="weekday-row">
              {WEEKDAY_LABELS.map((lbl, i) => {
                const dayNum = i + 1;
                const active = plan.active_days.includes(dayNum);
                return (
                  <span
                    key={dayNum}
                    className={`weekday-pill readonly ${active ? 'active' : ''}`}
                  >
                    {lbl}
                  </span>
                );
              })}
            </div>
          </div>

          <button
            id="btn-toggle-science"
            type="button"
            className="btn btn-ghost"
            onClick={() => setShowScience((s) => !s)}
          >
            {showScience ? '收起科学编排依据' : '查看科学编排依据'}
          </button>
        </div>

        {showScience && (
          <div style={{ display: 'grid', gap: '0.6rem' }}>
            {plan.science_note && (
              <p className="muted" style={{ margin: 0, fontSize: '0.88rem' }}>
                <strong>编排逻辑：</strong>
                {plan.science_note}
              </p>
            )}
            <div className="science-tips">
              {plan.science_evaluation.tips.map((tip, idx) => (
                <div
                  key={idx}
                  className={`science-tip ${tip.level === 'ok' ? 'science-tip-ok' : 'science-tip-hint'}`}
                >
                  <span>{tip.level === 'ok' ? '✓' : '!'}</span>
                  <span>{tip.text}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
