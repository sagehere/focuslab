import { useEffect, useState } from 'react';
import { api } from '../api';
import type { ChildProfile, DailyPlan, ParentDashboardData, ReadingSegment } from '../types';
import { DailyPlanEditor } from './DailyPlanEditor';

interface ParentDashboardProps {
  profile: ChildProfile;
  dailyPlan?: DailyPlan | null;
  onPlanUpdated?: (updated: DailyPlan) => void;
  onExit: () => void;
}

const MODULE_LABELS: Record<string, string> = {
  brake: '刹车舱（冲动抑制）',
  reading: '审题舱（关键词抓取）',
  math_switch: '稳算舱（符号切换）',
  recitation: '记忆舱（阶梯背诵）',
};

function parseBracketTemplate(template: string): ReadingSegment[] {
  const parts = template.split(/(\[\[.*?\]\])/g).filter(Boolean);
  return parts.map((p) => {
    if (p.startsWith('[[') && p.endsWith(']]')) {
      return { text: p.slice(2, -2), is_trap: true };
    }
    return { text: p, is_trap: false };
  });
}

export function ParentDashboard({
  profile,
  dailyPlan,
  onPlanUpdated,
  onExit,
}: ParentDashboardProps) {
  const [pin, setPin] = useState('');
  const [unlockedPin, setUnlockedPin] = useState<string | null>(null);
  const [pinError, setPinError] = useState('');
  const [data, setData] = useState<ParentDashboardData | null>(null);
  const [editingPlan, setEditingPlan] = useState(false);

  // Custom reading trap question form
  const [subject, setSubject] = useState('数学');
  const [template, setTemplate] = useState('一根绳子长[[3米]]，剪去[[50厘米]]，还剩多少[[厘米]]？');
  const [optionsText, setOptionsText] = useState('250厘米\n47厘米\n25厘米\n350厘米');
  const [correctIndex, setCorrectIndex] = useState(0);
  const [explanation, setExplanation] = useState('先统一单位：3米 = 300厘米，300 - 50 = 250厘米。');
  const [saveMsg, setSaveMsg] = useState('');

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    setPinError('');
    try {
      await api.verifyParentPin(pin);
      setUnlockedPin(pin);
    } catch (err) {
      setPinError(err instanceof Error ? err.message : 'PIN 验证失败');
    }
  };

  useEffect(() => {
    if (!unlockedPin) return;
    api.getParentDashboard(profile.id, unlockedPin).then(setData).catch(() => {});
  }, [profile.id, unlockedPin]);

  const handleAddQuestion = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!unlockedPin) return;
    setSaveMsg('');
    const segments = parseBracketTemplate(template);
    const options = optionsText
      .split('\n')
      .map((s) => s.trim())
      .filter(Boolean);

    try {
      await api.createCustomReadingQuestion(unlockedPin, {
        age_group: profile.age <= 10 ? 'junior' : 'senior',
        subject,
        difficulty: 2,
        segments,
        options,
        correct_option_index: correctIndex,
        explanation,
        lock_seconds: 5,
      });
      setSaveMsg('已加入自定义审题题库！孩子下次进入「审题舱」将优先刷到这道题。');
    } catch (err) {
      setSaveMsg(err instanceof Error ? err.message : '保存失败');
    }
  };

  if (!unlockedPin) {
    return (
      <div className="panel" style={{ maxWidth: '420px', margin: '2rem auto', textAlign: 'center' }}>
        <span className="tag">家长专享区 · PIN 码隔离</span>
        <h2 style={{ marginTop: '0.65rem' }}>请输入家长 PIN 码</h2>
        <p className="muted" style={{ fontSize: '0.88rem' }}>
          避免孩子因过度关注报表指标产生焦虑（默认 PIN 为 <code className="mono">1234</code>，可在 .env 修改）。
        </p>
        <form onSubmit={handleVerify} style={{ display: 'grid', gap: '0.75rem', marginTop: '1rem' }}>
          <input
            id="input-parent-pin"
            type="password"
            className="input mono"
            style={{ textAlign: 'center', fontSize: '1.2rem', letterSpacing: '0.25em' }}
            placeholder="••••"
            value={pin}
            onChange={(e) => setPin(e.target.value)}
            autoFocus
          />
          {pinError && <div className="feedback-banner feedback-hint">{pinError}</div>}
          <div style={{ display: 'flex', gap: '0.5rem', justifyContent: 'center' }}>
            <button id="btn-parent-unlock" type="submit" className="btn btn-primary">
              进入家长看板
            </button>
            <button type="button" className="btn" onClick={onExit}>
              返回训练页
            </button>
          </div>
        </form>
      </div>
    );
  }

  if (editingPlan && dailyPlan) {
    return (
      <DailyPlanEditor
        profile={profile}
        plan={dailyPlan}
        onSaved={(updated) => {
          onPlanUpdated?.(updated);
          setEditingPlan(false);
        }}
        onCancel={() => setEditingPlan(false)}
      />
    );
  }

  return (
    <div style={{ display: 'grid', gap: '1.25rem' }}>
      <div className="panel">
        <div className="arena-header">
          <div>
            <span className="tag">家长诊断看板 · {profile.name} ({profile.age}岁)</span>
            <h2 style={{ marginTop: '0.35rem' }}>执行功能稳定性与情绪耐受报告</h2>
          </div>
          <button id="btn-parent-back" className="btn" onClick={onExit}>
            返回孩子端
          </button>
        </div>

        {data && (
          <>
            <div className="panel-subtle" style={{ marginBottom: '1rem' }}>
              <strong>情绪与冲动洞察：</strong> {data.emotion_trigger_insight}
            </div>

            <div className="kpi-grid">
              <div className="kpi-card">
                <div className="muted" style={{ fontSize: '0.82rem' }}>反应时变异性 (RT-SD)</div>
                <div className="kpi-val mono">
                  {data.avg_rt_sd_ms !== null ? `${data.avg_rt_sd_ms} ms` : '—'}
                </div>
                <div className="muted" style={{ fontSize: '0.76rem' }}>越低说明注意力越不易“断片”</div>
              </div>
              <div className="kpi-card">
                <div className="muted" style={{ fontSize: '0.82rem' }}>冲动误触率</div>
                <div className="kpi-val mono">{data.overall_impulsive_rate_pct}%</div>
                <div className="muted" style={{ fontSize: '0.76rem' }}>抢跑 / 看错符号占比</div>
              </div>
              <div className="kpi-card">
                <div className="muted" style={{ fontSize: '0.82rem' }}>情绪冷静 / 狂点触发</div>
                <div className="kpi-val mono">
                  {data.total_calm_breaks} / {data.total_rage_clicks}
                </div>
                <div className="muted" style={{ fontSize: '0.76rem' }}>主动冷静次数 / 躁动点击</div>
              </div>
              <div className="kpi-card">
                <div className="muted" style={{ fontSize: '0.82rem' }}>累计完成 / 平均正确率</div>
                <div className="kpi-val mono">
                  {data.total_sessions} 次 · {data.overall_accuracy_pct}%
                </div>
                <div className="muted" style={{ fontSize: '0.76rem' }}>总训练 {data.total_minutes} 分钟</div>
              </div>
            </div>

            {data.recent_trends.length > 0 && (
              <div style={{ overflowX: 'auto' }}>
                <h3 style={{ marginBottom: '0.5rem' }}>近期训练明细</h3>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>时间</th>
                      <th>模块</th>
                      <th>正确率</th>
                      <th>平均RT / 波动(SD)</th>
                      <th>冲动误触</th>
                      <th>冷静/躁动</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.recent_trends.map((row, idx) => (
                      <tr key={idx}>
                        <td className="mono">{row.date}</td>
                        <td>{MODULE_LABELS[row.module] || row.module}</td>
                        <td className="mono">{row.accuracy_pct}%</td>
                        <td className="mono">
                          {row.avg_rt_ms ? `${row.avg_rt_ms}ms / ±${row.rt_sd_ms ?? 0}ms` : '—'}
                        </td>
                        <td className="mono">{row.impulsive_errors}</td>
                        <td className="mono">
                          {row.calm_breaks_used} / {row.rage_click_events}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}
      </div>

      {dailyPlan && (
        <div className="panel">
          <div className="arena-header" style={{ marginBottom: '0.75rem' }}>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                <h2 style={{ margin: 0 }}>当前每日科学计划配置</h2>
                <span className="tag">{dailyPlan.science_evaluation.grade}</span>
              </div>
              <p className="muted" style={{ margin: '0.25rem 0 0', fontSize: '0.88rem' }}>
                {dailyPlan.title} · 每日约 {dailyPlan.total_planned_minutes} 分钟 · 推荐时段 {dailyPlan.preferred_time}
              </p>
            </div>
            <button
              id="btn-parent-edit-plan"
              type="button"
              className="btn btn-primary"
              onClick={() => setEditingPlan(true)}
            >
              为孩子调整每日计划
            </button>
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
            {dailyPlan.steps
              .filter((s) => s.enabled)
              .map((s, idx) => (
                <div key={s.id} className="panel-subtle" style={{ padding: '0.55rem 0.85rem', fontSize: '0.85rem' }}>
                  <strong className="mono">{idx + 1}.</strong> {s.title}（{s.target_minutes} 分钟 · {s.target_trials} {s.unit}）
                </div>
              ))}
          </div>
        </div>
      )}

      <div className="panel">
        <h2>自定义导入“审题陷阱题”（同步孩子平时错题）</h2>
        <p className="muted" style={{ fontSize: '0.88rem', marginTop: 0 }}>
          用双中括号 <code className="mono">[[关键词]]</code> 标出孩子最容易看漏的限定词或单位，保存后孩子需先圈出才能解锁选项。
        </p>
        <form onSubmit={handleAddQuestion} style={{ display: 'grid', gap: '0.8rem' }}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 3fr', gap: '0.75rem' }}>
            <input className="input" value={subject} onChange={(e) => setSubject(e.target.value)} placeholder="学科" />
            <input
              id="input-custom-template"
              className="input"
              value={template}
              onChange={(e) => setTemplate(e.target.value)}
              placeholder="题干（用 [[陷阱词]] 标记）"
            />
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '0.75rem' }}>
            <textarea
              className="textarea"
              style={{ minHeight: '88px' }}
              value={optionsText}
              onChange={(e) => setOptionsText(e.target.value)}
              placeholder="每行一个选项"
            />
            <div style={{ display: 'grid', gap: '0.5rem', alignContent: 'start' }}>
              <label style={{ fontSize: '0.85rem' }}>
                正确选项序号（从 0 开始，0=A，1=B）
                <input
                  type="number"
                  min={0}
                  max={5}
                  className="input"
                  value={correctIndex}
                  onChange={(e) => setCorrectIndex(Number(e.target.value))}
                />
              </label>
              <input
                className="input"
                value={explanation}
                onChange={(e) => setExplanation(e.target.value)}
                placeholder="错因解析"
              />
            </div>
          </div>
          <div>
            <button id="btn-save-custom-q" type="submit" className="btn btn-primary">
              保存到审题舱题库
            </button>
          </div>
          {saveMsg && <div className="feedback-banner feedback-ok">{saveMsg}</div>}
        </form>
      </div>
    </div>
  );
}
