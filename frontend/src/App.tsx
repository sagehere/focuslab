import { useEffect, useState } from 'react';
import { api } from './api';
import { BrakeModule } from './components/BrakeModule';
import { MathSwitchModule } from './components/MathSwitchModule';
import { MoodCheckIn } from './components/MoodCheckIn';
import { ParentDashboard } from './components/ParentDashboard';
import { ReadingModule } from './components/ReadingModule';
import { RecitationModule } from './components/RecitationModule';
import type { ChildProfile, ModuleType, MoodType, SessionSummary } from './types';

type ViewMode = 'home' | ModuleType | 'summary' | 'parent';

export default function App() {
  const [profiles, setProfiles] = useState<ChildProfile[]>([]);
  const [activeProfileId, setActiveProfileId] = useState<number | null>(null);
  const [view, setView] = useState<ViewMode>('home');
  const [lastSummary, setLastSummary] = useState<SessionSummary | null>(null);
  const [showNewProfile, setShowNewProfile] = useState(false);
  const [newName, setNewName] = useState('');
  const [newAge, setNewAge] = useState(10);
  const [error, setError] = useState<string | null>(null);

  const loadProfiles = async () => {
    try {
      const list = await api.listProfiles();
      setProfiles(list);
      if (list.length > 0 && activeProfileId === null) {
        setActiveProfileId(list[0].id);
      }
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : '无法连接后端服务');
    }
  };

  useEffect(() => {
    loadProfiles();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const activeProfile = profiles.find((p) => p.id === activeProfileId) || profiles[0] || null;
  const themeMode = activeProfile?.theme_mode || 'explorer';

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', themeMode);
  }, [themeMode]);

  const handleMoodSelect = async (mood: MoodType) => {
    if (!activeProfile) return;
    const updated = await api.checkinMood(activeProfile.id, mood);
    setProfiles((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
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

  const handleSessionComplete = (summary: SessionSummary) => {
    setLastSummary(summary);
    setView('summary');
    loadProfiles();
  };

  const goalPct = activeProfile
    ? Math.min(100, Math.round((activeProfile.today_minutes / activeProfile.daily_goal_minutes) * 100))
    : 0;

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand" onClick={() => setView('home')} role="button" tabIndex={0}>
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
              创建并自动适配主题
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
                    每天短时高频 12–15 分钟：稳住刹车、看清题干、切换算式、阶梯记忆。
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
                  <span>今日黄金训练进度</span>
                  <span className="mono">
                    {activeProfile.today_minutes} / {activeProfile.daily_goal_minutes} 分钟（已完成 {activeProfile.today_sessions} 轮）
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

            <section>
              <h2>{themeMode === 'explorer' ? '2. 选择今天的训练舱' : '02 / 核心专项训练舱'}</h2>
              <div className="module-grid">
                <button id="card-brake" className="module-card" onClick={() => setView('brake')}>
                  <div>
                    <span className="tag">治多动 · 小动作</span>
                    <h3 style={{ marginTop: '0.65rem' }}>刹车舱：极速刹停</h3>
                    <p className="muted" style={{ fontSize: '0.88rem', margin: 0 }}>
                      Stop-Signal 冲动抑制训练。绿灯快按、红灯立刻收手，锻炼前额叶动作刹车力。
                    </p>
                  </div>
                  <span className="btn btn-primary" style={{ width: '100%' }}>进入热身 (3分钟)</span>
                </button>

                <button id="card-reading" className="module-card" onClick={() => setView('reading')}>
                  <div>
                    <span className="tag tag-amber">治审题不清</span>
                    <h3 style={{ marginTop: '0.65rem' }}>审题舱：先圈词后解锁</h3>
                    <p className="muted" style={{ fontSize: '0.88rem', margin: 0 }}>
                      答题键强制锁定 5 秒，必须先圈出题干中的单位/否定词/限定条件才能作答。
                    </p>
                  </div>
                  <span className="btn btn-primary" style={{ width: '100%' }}>开启审题雷达</span>
                </button>

                <button id="card-math" className="module-card" onClick={() => setView('math_switch')}>
                  <div>
                    <span className="tag">治计算粗心</span>
                    <h3 style={{ marginTop: '0.65rem' }}>稳算舱：变色符号切换</h3>
                    <p className="muted" style={{ fontSize: '0.88rem', margin: 0 }}>
                      加减乘符号高频变色切换，自动捕捉“惯性看错符号”错误，专治粗心丢分。
                    </p>
                  </div>
                  <span className="btn btn-primary" style={{ width: '100%' }}>开始稳算训练</span>
                </button>

                <button id="card-recitation" className="module-card" onClick={() => setView('recitation')}>
                  <div>
                    <span className="tag">治背书慢</span>
                    <h3 style={{ marginTop: '0.65rem' }}>记忆舱：阶梯挖空背诵</h3>
                    <p className="muted" style={{ fontSize: '0.88rem', margin: 0 }}>
                      支持粘贴学校真实课文/古诗/英语，自动生成 4 级挖空并按间隔重复安排复习。
                    </p>
                  </div>
                  <span className="btn btn-primary" style={{ width: '100%' }}>进入背诵工具</span>
                </button>
              </div>
            </section>
          </div>
        ) : view === 'brake' ? (
          <BrakeModule
            profile={activeProfile}
            onComplete={handleSessionComplete}
            onExit={() => setView('home')}
          />
        ) : view === 'reading' ? (
          <ReadingModule
            profile={activeProfile}
            onComplete={handleSessionComplete}
            onExit={() => setView('home')}
          />
        ) : view === 'math_switch' ? (
          <MathSwitchModule
            profile={activeProfile}
            onComplete={handleSessionComplete}
            onExit={() => setView('home')}
          />
        ) : view === 'recitation' ? (
          <RecitationModule
            profile={activeProfile}
            onExit={() => setView('home')}
            onProfileUpdated={loadProfiles}
          />
        ) : view === 'parent' ? (
          <ParentDashboard profile={activeProfile} onExit={() => setView('home')} />
        ) : view === 'summary' && lastSummary ? (
          <section className="panel" style={{ maxWidth: '580px', margin: '1rem auto', textAlign: 'center' }}>
            <span className="tag">本轮训练完成</span>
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

            <div style={{ display: 'flex', gap: '0.75rem', justifyContent: 'center', marginTop: '1.5rem' }}>
              <button id="btn-summary-home" className="btn btn-primary btn-lg" onClick={() => setView('home')}>
                返回训练大厅
              </button>
            </div>
          </section>
        ) : null}
      </main>
    </div>
  );
}
