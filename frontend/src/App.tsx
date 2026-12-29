import { useCallback, useEffect, useState } from 'react';
import { api } from './api';
import { BrakeModule } from './components/BrakeModule';
import { DailyPlanBoard } from './components/DailyPlanBoard';
import { DailyPlanEditor } from './components/DailyPlanEditor';
import { MathSwitchModule } from './components/MathSwitchModule';
import { MoodCheckIn } from './components/MoodCheckIn';
import { ParentDashboard } from './components/ParentDashboard';
import { ReadingModule } from './components/ReadingModule';
import { RecitationModule } from './components/RecitationModule';
import type {
  ChildProfile,
  DailyPlan,
  DailyPlanStep,
  ModuleType,
  MoodType,
  PlanStepStatus,
  SessionSummary,
} from './types';

type ViewMode = 'home' | ModuleType | 'summary' | 'parent' | 'plan_editor';

const MODULE_LABELS: Record<ModuleType, string> = {
  brake: '刹车舱',
  reading: '审题舱',
  math_switch: '稳算舱',
  recitation: '记忆舱',
};

export default function App() {
  const [profiles, setProfiles] = useState<ChildProfile[]>([]);
  const [activeProfileId, setActiveProfileId] = useState<number | null>(null);
  const [dailyPlan, setDailyPlan] = useState<DailyPlan | null>(null);
  const [activePlanStep, setActivePlanStep] = useState<DailyPlanStep | null>(null);
  const [view, setView] = useState<ViewMode>('home');
  const [lastSummary, setLastSummary] = useState<SessionSummary | null>(null);
  const [showNewProfile, setShowNewProfile] = useState(false);
  const [newName, setNewName] = useState('');
  const [newAge, setNewAge] = useState(10);
  const [switchingLight, setSwitchingLight] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadProfiles = useCallback(async () => {
    try {
      const list = await api.listProfiles();
      setProfiles(list);
      setActiveProfileId((prev) => (prev === null && list.length > 0 ? list[0].id : prev));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : '无法连接后端服务');
    }
  }, []);

  const loadDailyPlan = useCallback(async (profileId: number) => {
    try {
      const plan = await api.getDailyPlan(profileId);
      setDailyPlan(plan);
    } catch (err) {
      setError(err instanceof Error ? err.message : '无法加载每日计划');
    }
  }, []);

  useEffect(() => {
    loadProfiles();
  }, [loadProfiles]);

  const activeProfile = profiles.find((p) => p.id === activeProfileId) || profiles[0] || null;
  const themeMode = activeProfile?.theme_mode || 'explorer';

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', themeMode);
  }, [themeMode]);

  useEffect(() => {
    if (activeProfile) {
      loadDailyPlan(activeProfile.id);
    }
  }, [activeProfile?.id, loadDailyPlan]);

  const handleMoodSelect = async (mood: MoodType) => {
    if (!activeProfile) return;
    const updated = await api.checkinMood(activeProfile.id, mood);
    setProfiles((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
    await loadDailyPlan(activeProfile.id);
  };

  const handleCreateProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    const created = await api.createProfile({
      name: newName.trim(),
      age: newAge,
      daily_goal_minutes: newAge <= 10 ? 12 : 15,
    });
    setProfiles((prev) => [...prev, created]);
    setActiveProfileId(created.id);
    setNewName('');
    setShowNewProfile(false);
  };

  const handleStartPlanStep = (step: DailyPlanStep) => {
    setActivePlanStep(step);
    setView(step.module);
  };

  const handleStartFreeModule = (mod: ModuleType) => {
    setActivePlanStep(null);
    setView(mod);
  };

  const handleToggleStepStatus = async (stepId: number, status: PlanStepStatus) => {
    if (!activeProfile) return;
    const updated = await api.updatePlanStepStatus(activeProfile.id, stepId, { status });
    setDailyPlan(updated);
  };

  const handleSwitchLightMode = async () => {
    if (!activeProfile) return;
    setSwitchingLight(true);
    try {
      const updated = await api.applyPlanPreset(activeProfile.id, 'light_recovery');
      setDailyPlan(updated);
      await loadProfiles();
    } finally {
      setSwitchingLight(false);
    }
  };

  const handleSessionComplete = async (summary: SessionSummary) => {
    setLastSummary(summary);
    setActivePlanStep(null);
    setView('summary');
    await loadProfiles();
    if (activeProfile) {
      await loadDailyPlan(activeProfile.id);
    }
  };

  const goalMinutes = dailyPlan?.total_planned_minutes || activeProfile?.daily_goal_minutes || 15;
  const goalPct = activeProfile
    ? Math.min(100, Math.round((activeProfile.today_minutes / Math.max(1, goalMinutes)) * 100))
    : 0;

  const nextPendingStep =
    dailyPlan?.steps.find((s) => s.enabled && s.today_status === 'pending') || null;
  const allPlanDone =
    Boolean(dailyPlan) &&
    (dailyPlan?.total_enabled_steps ?? 0) > 0 &&
    !nextPendingStep &&
    (dailyPlan?.completed_steps ?? 0) > 0;

  return (
    <div className="app-shell">
      <header className="topbar">
        <div
          className="brand"
          onClick={() => {
            setActivePlanStep(null);
            setView('home');
          }}
          role="button"
          tabIndex={0}
        >
          <div className="brand-mark">FL</div>
          <div>
            <div className="brand-title">静思实验室 FocusLab</div>
            <div className="brand-sub">
              {themeMode === 'explorer' ? '7–10岁 探索者模式' : '11–16岁 专注力实验室'}
            </div>
          </div>
        </div>

        <div className="topbar-actions">
          {profiles.length > 0 && (
            <select
              id="select-profile"
              className="select"
              style={{ width: 'auto', padding: '0.45rem 0.75rem' }}
              value={activeProfile?.id || ''}
              onChange={(e) => {
                setActiveProfileId(Number(e.target.value));
                setDailyPlan(null);
                setActivePlanStep(null);
                setView('home');
              }}
              aria-label="切换孩子档案"
            >
              {profiles.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.age}岁)
                </option>
              ))}
            </select>
          )}
          <button
            id="btn-topbar-plan"
            className="btn"
            onClick={() => setView('plan_editor')}
            disabled={!dailyPlan}
          >
            定制计划
          </button>
          <button id="btn-new-profile" className="btn" onClick={() => setShowNewProfile((s) => !s)}>
            + 新建档案
          </button>
          <button id="btn-parent-mode" className="btn" onClick={() => setView('parent')}>
            家长看板
          </button>
        </div>
      </header>

      <main className="main-container">
        {error && (
          <div className="feedback-banner feedback-hint" style={{ marginBottom: '1rem' }}>
            {error}
          </div>
        )}

        {showNewProfile && (
          <form
            onSubmit={handleCreateProfile}
            className="panel"
            style={{ marginBottom: '1.25rem', display: 'flex', gap: '0.75rem', flexWrap: 'wrap', alignItems: 'center' }}
          >
            <input
              id="input-profile-name"
              className="input"
              style={{ flex: '1 1 180px' }}
              placeholder="孩子昵称"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              required
            />
            <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.9rem' }}>
              年龄 (7-16):
              <input
                id="input-profile-age"
                type="number"
                min={7}
                max={16}
                className="input"
                style={{ width: '80px' }}
                value={newAge}
                onChange={(e) => setNewAge(Number(e.target.value))}
              />
            </label>
            <button id="btn-profile-submit" type="submit" className="btn btn-primary">
              创建并自动适配主题与计划
            </button>
          </form>
        )}

        {!activeProfile ? (
          <div className="panel" style={{ textAlign: 'center', padding: '3rem' }}>
            <p className="muted">正在连接 FocusLab 实验室...</p>
          </div>
        ) : view === 'home' ? (
          <div style={{ display: 'grid', gap: '1.25rem' }}>
            <section className="panel">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '1rem' }}>
                <div>
                  <h1>
                    {themeMode === 'explorer'
                      ? `欢迎回来，${activeProfile.name}！`
                      : `${activeProfile.name} · 今日执行功能训练台`}
                  </h1>
                  <p className="muted" style={{ margin: 0 }}>
                    科学三段式节律（抑制热身 → 黄金主训 → 间隔巩固），每天短时高频稳步提升前额叶控制力。
                  </p>
                </div>
                <div style={{ display: 'flex', gap: '0.65rem', flexWrap: 'wrap' }}>
                  <div className="panel-subtle" style={{ padding: '0.55rem 0.9rem' }}>
                    <span className="muted" style={{ fontSize: '0.78rem' }}>专注能量</span>
                    <div className="mono" style={{ fontWeight: 700, fontSize: '1.1rem' }}>
                      {activeProfile.focus_points}
                    </div>
                  </div>
                  <div className="panel-subtle" style={{ padding: '0.55rem 0.9rem' }}>
                    <span className="muted" style={{ fontSize: '0.78rem' }}>情绪觉察徽章</span>
                    <div className="mono" style={{ fontWeight: 700, fontSize: '1.1rem', color: 'var(--amber)' }}>
                      {activeProfile.calm_badges}
                    </div>
                  </div>
                </div>
              </div>

              <div style={{ marginTop: '1.15rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.84rem', marginBottom: '0.35rem' }}>
                  <span>今日累计专注时长</span>
                  <span className="mono">
                    {activeProfile.today_minutes} / {goalMinutes} 分钟（已完成 {activeProfile.today_sessions} 轮）
                  </span>
                </div>
                <div className="progress-track">
                  <div className="progress-fill" style={{ width: `${goalPct}%` }} />
                </div>
              </div>
            </section>

            <MoodCheckIn
              currentMood={activeProfile.current_mood}
              themeMode={themeMode}
              onSelect={handleMoodSelect}
            />

            {dailyPlan && (
              <DailyPlanBoard
                plan={dailyPlan}
                themeMode={themeMode}
                onStartStep={handleStartPlanStep}
                onToggleStepStatus={handleToggleStepStatus}
                onEditPlan={() => setView('plan_editor')}
                onSwitchLightMode={handleSwitchLightMode}
                switchingLight={switchingLight}
              />
            )}

            <section>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', flexWrap: 'wrap', gap: '0.5rem' }}>
                <h2>{themeMode === 'explorer' ? '3. 自由专项训练舱（随时自选）' : '03 / 自由专项训练舱'}</h2>
                <span className="muted" style={{ fontSize: '0.84rem' }}>
                  自由进入任意模块完成训练，也会自动计入今日计划进度
                </span>
              </div>
              <div className="module-grid">
                <button id="card-brake" className="module-card" onClick={() => handleStartFreeModule('brake')}>
                  <div>
                    <span className="tag">治多动 · 小动作</span>
                    <h3 style={{ marginTop: '0.65rem' }}>刹车舱：极速刹停</h3>
                    <p className="muted" style={{ fontSize: '0.88rem', margin: 0 }}>
                      Stop-Signal 冲动抑制训练。绿灯快按、红灯立刻收手，锻炼前额叶动作刹车力。
                    </p>
                  </div>
                  <span className="btn" style={{ width: '100%' }}>自由进入 (3分钟)</span>
                </button>

                <button id="card-reading" className="module-card" onClick={() => handleStartFreeModule('reading')}>
                  <div>
                    <span className="tag tag-amber">治审题不清</span>
                    <h3 style={{ marginTop: '0.65rem' }}>审题舱：先圈词后解锁</h3>
                    <p className="muted" style={{ fontSize: '0.88rem', margin: 0 }}>
                      答题键强制锁定 5 秒，必须先圈出题干中的单位/否定词/限定条件才能作答。
                    </p>
                  </div>
                  <span className="btn" style={{ width: '100%' }}>自由开启雷达</span>
                </button>

                <button id="card-math" className="module-card" onClick={() => handleStartFreeModule('math_switch')}>
                  <div>
                    <span className="tag">治计算粗心</span>
                    <h3 style={{ marginTop: '0.65rem' }}>稳算舱：变色符号切换</h3>
                    <p className="muted" style={{ fontSize: '0.88rem', margin: 0 }}>
                      加减乘符号高频变色切换，自动捕捉“惯性看错符号”错误，专治粗心丢分。
                    </p>
                  </div>
                  <span className="btn" style={{ width: '100%' }}>自由稳算练习</span>
                </button>

                <button id="card-recitation" className="module-card" onClick={() => handleStartFreeModule('recitation')}>
                  <div>
                    <span className="tag">治背书慢</span>
                    <h3 style={{ marginTop: '0.65rem' }}>记忆舱：阶梯挖空背诵</h3>
                    <p className="muted" style={{ fontSize: '0.88rem', margin: 0 }}>
                      支持粘贴学校真实课文/古诗/英语，自动生成 4 级挖空并按间隔重复安排复习。
                    </p>
                  </div>
                  <span className="btn" style={{ width: '100%' }}>自由背诵工具</span>
                </button>
              </div>
            </section>
          </div>
        ) : view === 'plan_editor' && dailyPlan ? (
          <DailyPlanEditor
            profile={activeProfile}
            plan={dailyPlan}
            onSaved={(updated) => {
              setDailyPlan(updated);
              loadProfiles();
              setView('home');
            }}
            onCancel={() => setView('home')}
          />
        ) : view === 'brake' ? (
          <BrakeModule
            profile={activeProfile}
            planStep={activePlanStep}
            onComplete={handleSessionComplete}
            onExit={() => {
              setActivePlanStep(null);
              setView('home');
            }}
          />
        ) : view === 'reading' ? (
          <ReadingModule
            profile={activeProfile}
            planStep={activePlanStep}
            onComplete={handleSessionComplete}
            onExit={() => {
              setActivePlanStep(null);
              setView('home');
            }}
          />
        ) : view === 'math_switch' ? (
          <MathSwitchModule
            profile={activeProfile}
            planStep={activePlanStep}
            onComplete={handleSessionComplete}
            onExit={() => {
              setActivePlanStep(null);
              setView('home');
            }}
          />
        ) : view === 'recitation' ? (
          <RecitationModule
            profile={activeProfile}
            planStep={activePlanStep}
            onComplete={handleSessionComplete}
            onExit={() => {
              setActivePlanStep(null);
              setView('home');
            }}
            onProfileUpdated={loadProfiles}
          />
        ) : view === 'parent' ? (
          <ParentDashboard
            profile={activeProfile}
            dailyPlan={dailyPlan}
            onPlanUpdated={(updated) => {
              setDailyPlan(updated);
              loadProfiles();
            }}
            onExit={() => setView('home')}
          />
        ) : view === 'summary' && lastSummary ? (
          <section className="panel" style={{ maxWidth: '580px', margin: '1rem auto', textAlign: 'center' }}>
            <span className="tag">本轮训练完成 · {MODULE_LABELS[lastSummary.module]}</span>
            <h2 style={{ marginTop: '0.65rem' }}>太稳了，给你今天的进步点赞！</h2>
            <p style={{ fontSize: '1.02rem', margin: '0.75rem 0 1.25rem' }}>{lastSummary.highlight_message}</p>

            <div className="kpi-grid">
              <div className="kpi-card">
                <div className="muted" style={{ fontSize: '0.82rem' }}>正确率</div>
                <div className="kpi-val mono">{lastSummary.accuracy_pct}%</div>
              </div>
              <div className="kpi-card">
                <div className="muted" style={{ fontSize: '0.82rem' }}>获得专注能量</div>
                <div className="kpi-val mono">+{lastSummary.points_earned}</div>
              </div>
              <div className="kpi-card">
                <div className="muted" style={{ fontSize: '0.82rem' }}>冲动误触</div>
                <div className="kpi-val mono">{lastSummary.impulsive_errors} 次</div>
              </div>
            </div>

            {dailyPlan && (
              <div className="panel-subtle" style={{ marginTop: '1rem', textAlign: 'left' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.86rem', marginBottom: '0.35rem' }}>
                  <span>今日科学计划进度</span>
                  <span className="mono">
                    {dailyPlan.completed_steps} / {dailyPlan.total_enabled_steps} 步（{dailyPlan.completion_pct}%）
                  </span>
                </div>
                <div className="progress-track">
                  <div className="progress-fill" style={{ width: `${dailyPlan.completion_pct}%` }} />
                </div>
                {allPlanDone && (
                  <p style={{ margin: '0.6rem 0 0', fontSize: '0.9rem', color: 'var(--success)', fontWeight: 600 }}>
                    今日科学每日计划已全部达成！前额叶训练圆满收官。
                  </p>
                )}
              </div>
            )}

            <div style={{ display: 'flex', gap: '0.75rem', justifyContent: 'center', flexWrap: 'wrap', marginTop: '1.5rem' }}>
              {nextPendingStep && (
                <button
                  id="btn-summary-next-step"
                  className="btn btn-primary btn-lg"
                  onClick={() => handleStartPlanStep(nextPendingStep)}
                >
                  继续下一项：{nextPendingStep.title}
                </button>
              )}
              <button
                id="btn-summary-home"
                className={`btn ${nextPendingStep ? '' : 'btn-primary'} btn-lg`}
                onClick={() => setView('home')}
              >
                返回训练大厅
              </button>
            </div>
          </section>
        ) : null}
      </main>
    </div>
  );
}
