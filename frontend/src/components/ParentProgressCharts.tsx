import { useMemo, useState } from 'react';
import type { ModuleType, ParentDashboardData } from '../types';

interface ParentProgressChartsProps {
  data: ParentDashboardData;
  windowDays: number;
  onWindowDaysChange: (days: number) => void;
  dailyGoalMinutes: number;
}

type ChartMode = 'accuracy_impulse' | 'rt_stability' | 'daily_minutes';
type ModuleFilter = 'all' | ModuleType;

const MODULE_META: Record<ModuleType, { short: string; label: string }> = {
  brake: { short: '刹车舱', label: '刹车舱（冲动抑制）' },
  reading: { short: '审题舱', label: '审题舱（关键词抓取）' },
  math_switch: { short: '稳算舱', label: '稳算舱（符号切换）' },
  recitation: { short: '记忆舱', label: '记忆舱（阶梯背诵）' },
};

const MOOD_LABELS: Record<string, string> = {
  energetic: '精力充沛',
  calm: '平静专注',
  tired: '有点疲惫',
  frustrated: '有些烦躁',
};

const CHART_W = 680;
const CHART_H = 240;
const PAD = { top: 20, right: 24, bottom: 34, left: 46 };
const INNER_W = CHART_W - PAD.left - PAD.right;
const INNER_H = CHART_H - PAD.top - PAD.bottom;

function xForIndex(idx: number, total: number): number {
  if (total <= 1) return PAD.left + INNER_W / 2;
  return PAD.left + (idx / (total - 1)) * INNER_W;
}

function buildPolyline(coords: { x: number; y: number }[]): string {
  return coords.map((c) => `${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(' ');
}

function buildAreaPath(coords: { x: number; y: number }[], baselineY: number): string {
  if (coords.length === 0) return '';
  const start = `M ${coords[0].x.toFixed(1)} ${baselineY.toFixed(1)}`;
  const line = coords.map((c) => `L ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(' ');
  const end = `L ${coords[coords.length - 1].x.toFixed(1)} ${baselineY.toFixed(1)} Z`;
  return `${start} ${line} ${end}`;
}

export function ParentProgressCharts({
  data,
  windowDays,
  onWindowDaysChange,
  dailyGoalMinutes,
}: ParentProgressChartsProps) {
  const [chartMode, setChartMode] = useState<ChartMode>('accuracy_impulse');
  const [moduleFilter, setModuleFilter] = useState<ModuleFilter>('all');
  const [activeIndex, setActiveIndex] = useState<number | null>(null);

  const filteredSessions = useMemo(() => {
    const list =
      moduleFilter === 'all'
        ? data.recent_trends
        : data.recent_trends.filter((t) => t.module === moduleFilter);
    return list;
  }, [data.recent_trends, moduleFilter]);

  const rtSessions = useMemo(
    () => filteredSessions.filter((t) => t.avg_rt_ms !== null || t.rt_sd_ms !== null),
    [filteredSessions],
  );

  const activePointCount =
    chartMode === 'daily_minutes'
      ? data.daily_summaries.length
      : chartMode === 'rt_stability'
        ? rtSessions.length
        : filteredSessions.length;

  const safeIdx =
    activePointCount === 0
      ? null
      : activeIndex !== null && activeIndex < activePointCount
        ? activeIndex
        : activePointCount - 1;

  // Render interactive dual-line chart for Accuracy % vs Impulsive Rate %
  const renderAccuracyImpulseChart = () => {
    if (filteredSessions.length === 0) {
      return (
        <div className="chart-empty">
          当前筛选条件下暂无训练记录，孩子完成练习后这里会自动绘制进展曲线。
        </div>
      );
    }

    const yForPct = (pct: number) => PAD.top + INNER_H - (Math.max(0, Math.min(100, pct)) / 100) * INNER_H;
    const accCoords = filteredSessions.map((p, i) => ({
      x: xForIndex(i, filteredSessions.length),
      y: yForPct(p.accuracy_pct),
    }));
    const impCoords = filteredSessions.map((p, i) => ({
      x: xForIndex(i, filteredSessions.length),
      y: yForPct(p.impulsive_rate_pct ?? 0),
    }));

    const zoneTop = yForPct(90);
    const zoneBottom = yForPct(75);
    const selected = safeIdx !== null ? filteredSessions[safeIdx] : null;
    const labelStep = Math.max(1, Math.ceil(filteredSessions.length / 6));

    return (
      <>
        <div className="chart-legend-row">
          <span className="chart-legend-item">
            <span className="chart-dot" style={{ background: 'var(--primary)' }} />
            正确率 (%)
          </span>
          <span className="chart-legend-item">
            <span className="chart-dot" style={{ background: 'var(--amber)' }} />
            冲动误触率 (%)
          </span>
          <span className="chart-legend-item">
            <span className="chart-band-swatch" />
            80% 科学胜任区 (75%–90%)
          </span>
        </div>

        <svg
          viewBox={`0 0 ${CHART_W} ${CHART_H}`}
          className="chart-svg"
          role="img"
          aria-label="正确率与冲动误触率趋势图"
        >
          {/* 80% competence zone highlight band */}
          <rect
            x={PAD.left}
            y={zoneTop}
            width={INNER_W}
            height={zoneBottom - zoneTop}
            fill="var(--success-soft)"
            opacity="0.65"
          />

          {/* Horizontal grid lines */}
          {[0, 25, 50, 75, 100].map((tick) => {
            const y = yForPct(tick);
            return (
              <g key={tick}>
                <line
                  x1={PAD.left}
                  y1={y}
                  x2={CHART_W - PAD.right}
                  y2={y}
                  stroke="var(--border)"
                  strokeDasharray={tick === 0 ? undefined : '3 4'}
                />
                <text x={PAD.left - 8} y={y + 4} textAnchor="end" className="chart-axis-text">
                  {tick}%
                </text>
              </g>
            );
          })}

          {/* Accuracy soft area + line */}
          {accCoords.length > 1 && (
            <>
              <path d={buildAreaPath(accCoords, yForPct(0))} fill="var(--primary-soft)" opacity="0.55" />
              <polyline
                fill="none"
                stroke="var(--primary)"
                strokeWidth="2.6"
                strokeLinejoin="round"
                strokeLinecap="round"
                points={buildPolyline(accCoords)}
              />
              <polyline
                fill="none"
                stroke="var(--amber)"
                strokeWidth="2.2"
                strokeDasharray="6 4"
                strokeLinejoin="round"
                strokeLinecap="round"
                points={buildPolyline(impCoords)}
              />
            </>
          )}

          {/* Crosshair on selected point */}
          {safeIdx !== null && (
            <line
              x1={accCoords[safeIdx].x}
              y1={PAD.top}
              x2={accCoords[safeIdx].x}
              y2={PAD.top + INNER_H}
              stroke="var(--primary)"
              strokeWidth="1.2"
              strokeDasharray="3 3"
              opacity="0.6"
            />
          )}

          {/* Interactive hit targets & points */}
          {filteredSessions.map((pt, i) => {
            const isSel = i === safeIdx;
            const x = accCoords[i].x;
            return (
              <g
                key={pt.session_id ?? i}
                style={{ cursor: 'pointer' }}
                onMouseEnter={() => setActiveIndex(i)}
                onClick={() => setActiveIndex(i)}
              >
                <rect
                  x={x - Math.max(12, INNER_W / Math.max(2, filteredSessions.length) / 2)}
                  y={PAD.top}
                  width={Math.max(24, INNER_W / Math.max(1, filteredSessions.length))}
                  height={INNER_H}
                  fill="transparent"
                />
                <circle
                  cx={x}
                  cy={accCoords[i].y}
                  r={isSel ? 6 : 3.8}
                  fill="var(--primary)"
                  stroke="var(--surface)"
                  strokeWidth="2"
                />
                <circle
                  cx={x}
                  cy={impCoords[i].y}
                  r={isSel ? 5.2 : 3.2}
                  fill="var(--amber)"
                  stroke="var(--surface)"
                  strokeWidth="1.8"
                />
                {(i % labelStep === 0 || i === filteredSessions.length - 1) && (
                  <text x={x} y={CHART_H - 10} textAnchor="middle" className="chart-axis-text">
                    {pt.date.slice(0, 5)}
                  </text>
                )}
              </g>
            );
          })}
        </svg>

        {selected && (
          <div className="chart-inspector">
            <div>
              <strong className="mono">{selected.date}</strong> ·{' '}
              <span>{MODULE_META[selected.module]?.short || selected.module}</span>
              {selected.difficulty ? <span className="tag tag-neutral" style={{ marginLeft: '0.4rem' }}>Lv.{selected.difficulty}</span> : null}
              {selected.mood_before && (
                <span className="tag tag-neutral" style={{ marginLeft: '0.35rem' }}>
                  心情：{MOOD_LABELS[selected.mood_before] || selected.mood_before}
                </span>
              )}
            </div>
            <div className="mono" style={{ display: 'flex', gap: '0.9rem', flexWrap: 'wrap', fontSize: '0.84rem' }}>
              <span style={{ color: 'var(--primary)', fontWeight: 700 }}>
                正确率 {selected.accuracy_pct}%
                {selected.total_trials ? ` (${selected.correct_trials}/${selected.total_trials})` : ''}
              </span>
              <span style={{ color: 'var(--amber)', fontWeight: 700 }}>
                冲动率 {selected.impulsive_rate_pct ?? 0}% ({selected.impulsive_errors}次)
              </span>
              {selected.rt_sd_ms !== null && (
                <span className="muted">RT-SD ±{selected.rt_sd_ms}ms</span>
              )}
              {(selected.calm_breaks_used > 0 || selected.rage_click_events > 0) && (
                <span className="muted">
                  冷静 {selected.calm_breaks_used} / 躁动 {selected.rage_click_events}
                </span>
              )}
            </div>
          </div>
        )}
      </>
    );
  };

  // Render interactive RT Mean & RT-SD stability chart
  const renderRtStabilityChart = () => {
    if (rtSessions.length === 0) {
      return (
        <div className="chart-empty">
          当前筛选下暂无反应时（RT）记录（刹车舱、审题舱、稳算舱会自动记录毫秒级反应时）。
        </div>
      );
    }

    const maxVal = Math.max(
      400,
      ...rtSessions.map((p) => Math.max(p.avg_rt_ms ?? 0, p.rt_sd_ms ?? 0)),
    );
    const yMax = Math.ceil(maxVal / 200) * 200;
    const yForMs = (ms: number) => PAD.top + INNER_H - (Math.max(0, ms) / yMax) * INNER_H;

    const rtCoords = rtSessions.map((p, i) => ({
      x: xForIndex(i, rtSessions.length),
      y: yForMs(p.avg_rt_ms ?? 0),
    }));
    const sdCoords = rtSessions.map((p, i) => ({
      x: xForIndex(i, rtSessions.length),
      y: yForMs(p.rt_sd_ms ?? 0),
    }));
    const selected = safeIdx !== null ? rtSessions[safeIdx] : null;
    const labelStep = Math.max(1, Math.ceil(rtSessions.length / 6));

    return (
      <>
        <div className="chart-legend-row">
          <span className="chart-legend-item">
            <span className="chart-dot" style={{ background: 'var(--primary)' }} />
            平均反应时 RT (ms)
          </span>
          <span className="chart-legend-item">
            <span className="chart-dot" style={{ background: 'var(--stop)' }} />
            反应时波动 RT-SD (ms，越低越专注稳定)
          </span>
        </div>

        <svg
          viewBox={`0 0 ${CHART_W} ${CHART_H}`}
          className="chart-svg"
          role="img"
          aria-label="反应时与波动性趋势图"
        >
          {[0, 0.25, 0.5, 0.75, 1].map((ratio) => {
            const val = Math.round(yMax * ratio);
            const y = yForMs(val);
            return (
              <g key={ratio}>
                <line
                  x1={PAD.left}
                  y1={y}
                  x2={CHART_W - PAD.right}
                  y2={y}
                  stroke="var(--border)"
                  strokeDasharray={ratio === 0 ? undefined : '3 4'}
                />
                <text x={PAD.left - 8} y={y + 4} textAnchor="end" className="chart-axis-text">
                  {val}
                </text>
              </g>
            );
          })}

          {rtCoords.length > 1 && (
            <>
              <polyline
                fill="none"
                stroke="var(--primary)"
                strokeWidth="2.4"
                strokeLinejoin="round"
                points={buildPolyline(rtCoords)}
              />
              <path d={buildAreaPath(sdCoords, yForMs(0))} fill="var(--stop-soft)" opacity="0.55" />
              <polyline
                fill="none"
                stroke="var(--stop)"
                strokeWidth="2.4"
                strokeLinejoin="round"
                points={buildPolyline(sdCoords)}
              />
            </>
          )}

          {safeIdx !== null && (
            <line
              x1={rtCoords[safeIdx].x}
              y1={PAD.top}
              x2={rtCoords[safeIdx].x}
              y2={PAD.top + INNER_H}
              stroke="var(--primary)"
              strokeWidth="1.2"
              strokeDasharray="3 3"
              opacity="0.6"
            />
          )}

          {rtSessions.map((pt, i) => {
            const isSel = i === safeIdx;
            const x = rtCoords[i].x;
            return (
              <g
                key={pt.session_id ?? i}
                style={{ cursor: 'pointer' }}
                onMouseEnter={() => setActiveIndex(i)}
                onClick={() => setActiveIndex(i)}
              >
                <rect
                  x={x - Math.max(12, INNER_W / Math.max(2, rtSessions.length) / 2)}
                  y={PAD.top}
                  width={Math.max(24, INNER_W / Math.max(1, rtSessions.length))}
                  height={INNER_H}
                  fill="transparent"
                />
                <circle
                  cx={x}
                  cy={rtCoords[i].y}
                  r={isSel ? 5.5 : 3.5}
                  fill="var(--primary)"
                  stroke="var(--surface)"
                  strokeWidth="2"
                />
                <circle
                  cx={x}
                  cy={sdCoords[i].y}
                  r={isSel ? 5.5 : 3.5}
                  fill="var(--stop)"
                  stroke="var(--surface)"
                  strokeWidth="2"
                />
                {(i % labelStep === 0 || i === rtSessions.length - 1) && (
                  <text x={x} y={CHART_H - 10} textAnchor="middle" className="chart-axis-text">
                    {pt.date.slice(0, 5)}
                  </text>
                )}
              </g>
            );
          })}
        </svg>

        {selected && (
          <div className="chart-inspector">
            <div>
              <strong className="mono">{selected.date}</strong> ·{' '}
              <span>{MODULE_META[selected.module]?.short || selected.module}</span>
            </div>
            <div className="mono" style={{ display: 'flex', gap: '0.9rem', flexWrap: 'wrap', fontSize: '0.84rem' }}>
              <span style={{ color: 'var(--primary)', fontWeight: 700 }}>
                平均 RT {selected.avg_rt_ms ?? '—'} ms
              </span>
              <span style={{ color: 'var(--stop)', fontWeight: 700 }}>
                波动 RT-SD ±{selected.rt_sd_ms ?? '—'} ms
              </span>
              <span className="muted">正确率 {selected.accuracy_pct}%</span>
            </div>
          </div>
        )}
      </>
    );
  };

  // Render interactive daily focus minutes bar chart
  const renderDailyMinutesChart = () => {
    const days = data.daily_summaries;
    if (days.length === 0) {
      return (
        <div className="chart-empty">
          近 {windowDays} 天暂无每日训练时长数据，完成 1 轮训练即可看到坚持曲线。
        </div>
      );
    }

    const maxMin = Math.max(dailyGoalMinutes + 4, ...days.map((d) => d.minutes));
    const yMax = Math.ceil(maxMin / 5) * 5;
    const yForMin = (m: number) => PAD.top + INNER_H - (m / yMax) * INNER_H;
    const goalY = yForMin(dailyGoalMinutes);
    const barSlot = INNER_W / Math.max(1, days.length);
    const barW = Math.min(34, Math.max(10, barSlot * 0.56));
    const selected = safeIdx !== null ? days[safeIdx] : null;
    const labelStep = Math.max(1, Math.ceil(days.length / 7));

    return (
      <>
        <div className="chart-legend-row">
          <span className="chart-legend-item">
            <span className="chart-dot" style={{ background: 'var(--primary)' }} />
            当日专注时长 (分钟)
          </span>
          <span className="chart-legend-item">
            <span className="chart-dot" style={{ background: 'var(--success)' }} />
            已达每日目标 ({dailyGoalMinutes} 分钟)
          </span>
        </div>

        <svg
          viewBox={`0 0 ${CHART_W} ${CHART_H}`}
          className="chart-svg"
          role="img"
          aria-label="每日专注时长柱状图"
        >
          {[0, 0.5, 1].map((ratio) => {
            const val = Math.round(yMax * ratio);
            const y = yForMin(val);
            return (
              <g key={ratio}>
                <line
                  x1={PAD.left}
                  y1={y}
                  x2={CHART_W - PAD.right}
                  y2={y}
                  stroke="var(--border)"
                  strokeDasharray={ratio === 0 ? undefined : '3 4'}
                />
                <text x={PAD.left - 8} y={y + 4} textAnchor="end" className="chart-axis-text">
                  {val}分
                </text>
              </g>
            );
          })}

          {/* Daily goal line */}
          <line
            x1={PAD.left}
            y1={goalY}
            x2={CHART_W - PAD.right}
            y2={goalY}
            stroke="var(--success)"
            strokeWidth="1.5"
            strokeDasharray="5 4"
          />
          <text x={CHART_W - PAD.right - 4} y={goalY - 5} textAnchor="end" className="chart-axis-text" style={{ fill: 'var(--success)' }}>
            目标 {dailyGoalMinutes} 分
          </text>

          {days.map((d, i) => {
            const cx = PAD.left + barSlot * i + barSlot / 2;
            const y = yForMin(d.minutes);
            const h = Math.max(3, PAD.top + INNER_H - y);
            const reached = d.minutes >= dailyGoalMinutes;
            const isSel = i === safeIdx;
            return (
              <g
                key={d.date}
                style={{ cursor: 'pointer' }}
                onMouseEnter={() => setActiveIndex(i)}
                onClick={() => setActiveIndex(i)}
              >
                <rect
                  x={cx - barW / 2}
                  y={y}
                  width={barW}
                  height={h}
                  rx="5"
                  fill={reached ? 'var(--success)' : 'var(--primary)'}
                  opacity={isSel ? 1 : 0.72}
                  stroke={isSel ? 'var(--text)' : 'none'}
                  strokeWidth={isSel ? 1.5 : 0}
                />
                {(i % labelStep === 0 || i === days.length - 1) && (
                  <text x={cx} y={CHART_H - 10} textAnchor="middle" className="chart-axis-text">
                    {d.label}
                  </text>
                )}
              </g>
            );
          })}
        </svg>

        {selected && (
          <div className="chart-inspector">
            <div>
              <strong className="mono">{selected.date}</strong> · 共完成{' '}
              <strong className="mono">{selected.sessions}</strong> 轮（{selected.total_trials} 题）
            </div>
            <div className="mono" style={{ display: 'flex', gap: '0.9rem', flexWrap: 'wrap', fontSize: '0.84rem' }}>
              <span style={{ color: 'var(--primary)', fontWeight: 700 }}>
                专注 {selected.minutes} 分钟
              </span>
              <span style={{ color: 'var(--success)', fontWeight: 700 }}>
                日均正确率 {selected.accuracy_pct}%
              </span>
              <span style={{ color: 'var(--amber)' }}>
                冲动率 {selected.impulsive_rate_pct}%
              </span>
            </div>
          </div>
        )}
      </>
    );
  };

  return (
    <div style={{ display: 'grid', gap: '1.1rem' }}>
      {/* Main Interactive Trend Chart Card */}
      <div className="panel" style={{ display: 'grid', gap: '0.9rem' }}>
        <div className="arena-header" style={{ marginBottom: 0 }}>
          <div>
            <h2 style={{ marginBottom: '0.2rem' }}>成绩进展交互图表</h2>
            <p className="muted" style={{ margin: 0, fontSize: '0.85rem' }}>
              悬停或点击图表节点可查看单次明细；点击下方模块卡片可按训练舱钻取过滤。
            </p>
          </div>
          <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
            {[7, 30, 90].map((d) => (
              <button
                key={d}
                type="button"
                className={`btn btn-sm ${windowDays === d ? 'btn-primary' : ''}`}
                onClick={() => {
                  onWindowDaysChange(d);
                  setActiveIndex(null);
                }}
              >
                近 {d} 天
              </button>
            ))}
          </div>
        </div>

        {/* Stage-over-stage Progress Deltas */}
        <div className="panel-subtle" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.6rem' }}>
          <div style={{ fontSize: '0.86rem' }}>
            <strong>阶段进展对比：</strong>
            <span className="muted">{data.progress_deltas.summary}</span>
          </div>
          {data.progress_deltas.comparable && (
            <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
              {data.progress_deltas.accuracy_delta_pct !== null && (
                <span className={`tag mono ${data.progress_deltas.accuracy_delta_pct >= 0 ? 'tag-success' : 'tag-amber'}`}>
                  正确率 {data.progress_deltas.accuracy_delta_pct >= 0 ? '+' : ''}
                  {data.progress_deltas.accuracy_delta_pct}%
                </span>
              )}
              {data.progress_deltas.impulsive_delta_pct !== null && (
                <span className={`tag mono ${data.progress_deltas.impulsive_delta_pct <= 0 ? 'tag-success' : 'tag-amber'}`}>
                  冲动率 {data.progress_deltas.impulsive_delta_pct >= 0 ? '+' : ''}
                  {data.progress_deltas.impulsive_delta_pct}%
                </span>
              )}
              {data.progress_deltas.rt_sd_delta_ms !== null && (
                <span className={`tag mono ${data.progress_deltas.rt_sd_delta_ms <= 0 ? 'tag-success' : 'tag-amber'}`}>
                  RT-SD {data.progress_deltas.rt_sd_delta_ms >= 0 ? '+' : ''}
                  {data.progress_deltas.rt_sd_delta_ms}ms
                </span>
              )}
            </div>
          )}
        </div>

        {/* Chart Metric Tabs + Module Filter */}
        <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.6rem', alignItems: 'center' }}>
          <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
            <button
              id="chart-mode-acc"
              type="button"
              className={`btn btn-sm ${chartMode === 'accuracy_impulse' ? 'btn-primary' : ''}`}
              onClick={() => {
                setChartMode('accuracy_impulse');
                setActiveIndex(null);
              }}
            >
              正确率 & 冲动率
            </button>
            <button
              id="chart-mode-rt"
              type="button"
              className={`btn btn-sm ${chartMode === 'rt_stability' ? 'btn-primary' : ''}`}
              onClick={() => {
                setChartMode('rt_stability');
                setActiveIndex(null);
              }}
            >
              反应时 & 稳定度(RT-SD)
            </button>
            <button
              id="chart-mode-days"
              type="button"
              className={`btn btn-sm ${chartMode === 'daily_minutes' ? 'btn-primary' : ''}`}
              onClick={() => {
                setChartMode('daily_minutes');
                setActiveIndex(null);
              }}
            >
              每日专注时长
            </button>
          </div>

          {chartMode !== 'daily_minutes' && (
            <div className="quick-chip-row" style={{ marginTop: 0 }}>
              {(['all', 'brake', 'reading', 'math_switch', 'recitation'] as ModuleFilter[]).map((mod) => (
                <button
                  key={mod}
                  type="button"
                  className={`quick-chip ${moduleFilter === mod ? 'active' : ''}`}
                  onClick={() => {
                    setModuleFilter(mod);
                    setActiveIndex(null);
                  }}
                >
                  {mod === 'all' ? '全部模块' : MODULE_META[mod].short}
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="chart-canvas-wrap">
          {chartMode === 'accuracy_impulse' && renderAccuracyImpulseChart()}
          {chartMode === 'rt_stability' && renderRtStabilityChart()}
          {chartMode === 'daily_minutes' && renderDailyMinutesChart()}
        </div>
      </div>

      {/* Bottom 2-column Interactive Breakdown: Module Ability + Mood Correlation */}
      <div className="charts-split-grid">
        <div className="panel" style={{ display: 'grid', gap: '0.75rem', alignContent: 'start' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <h3 style={{ margin: 0 }}>四大训练舱表现对比</h3>
            {moduleFilter !== 'all' && (
              <button
                type="button"
                className="btn btn-sm btn-ghost"
                onClick={() => setModuleFilter('all')}
              >
                清除筛选
              </button>
            )}
          </div>
          {data.module_stats.length === 0 ? (
            <p className="muted" style={{ fontSize: '0.86rem', margin: 0 }}>
              暂无分模块记录。
            </p>
          ) : (
            <div style={{ display: 'grid', gap: '0.65rem' }}>
              {data.module_stats.map((ms) => {
                const isSelected = moduleFilter === ms.module;
                const stability = Math.max(0, Math.round(100 - ms.impulsive_rate_pct));
                return (
                  <button
                    key={ms.module}
                    type="button"
                    className={`module-stat-row ${isSelected ? 'selected' : ''}`}
                    onClick={() => {
                      setModuleFilter(isSelected ? 'all' : ms.module);
                      setActiveIndex(null);
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.86rem', marginBottom: '0.35rem' }}>
                      <strong>{MODULE_META[ms.module]?.label || ms.module}</strong>
                      <span className="mono muted">{ms.sessions} 轮</span>
                    </div>
                    <div className="mini-bar-row">
                      <span className="muted" style={{ fontSize: '0.76rem', width: '48px' }}>正确率</span>
                      <div className="progress-track" style={{ flex: 1, height: '8px' }}>
                        <div className="progress-fill" style={{ width: `${ms.accuracy_pct}%` }} />
                      </div>
                      <span className="mono" style={{ fontSize: '0.78rem', width: '44px', textAlign: 'right' }}>
                        {ms.accuracy_pct}%
                      </span>
                    </div>
                    <div className="mini-bar-row" style={{ marginTop: '0.25rem' }}>
                      <span className="muted" style={{ fontSize: '0.76rem', width: '48px' }}>稳度</span>
                      <div className="progress-track" style={{ flex: 1, height: '8px' }}>
                        <div
                          className="progress-fill"
                          style={{
                            width: `${stability}%`,
                            background: ms.impulsive_rate_pct > 15 ? 'var(--amber)' : 'var(--success)',
                          }}
                        />
                      </div>
                      <span className="mono" style={{ fontSize: '0.78rem', width: '44px', textAlign: 'right' }}>
                        {stability}%
                      </span>
                    </div>
                    {ms.rt_sd_ms !== null && (
                      <div className="muted mono" style={{ fontSize: '0.74rem', marginTop: '0.25rem', textAlign: 'left' }}>
                        平均 RT {ms.avg_rt_ms ?? '—'}ms · 波动 ±{ms.rt_sd_ms}ms · 冲动率 {ms.impulsive_rate_pct}%
                      </div>
                    )}
                  </button>
                );
              })}
            </div>
          )}
        </div>

        <div className="panel" style={{ display: 'grid', gap: '0.75rem', alignContent: 'start' }}>
          <h3 style={{ margin: 0 }}>情绪状态 × 表现关联</h3>
          <p className="muted" style={{ fontSize: '0.82rem', margin: 0 }}>
            观察不同情绪签到下的正确率与冲动率，帮家长判断何时适合攻坚、何时适合轻量护航。
          </p>
          {data.mood_correlations.length === 0 ? (
            <p className="muted" style={{ fontSize: '0.86rem', margin: 0 }}>
              暂无情绪关联数据，完成情绪签到与训练后自动生成。
            </p>
          ) : (
            <div style={{ display: 'grid', gap: '0.6rem' }}>
              {data.mood_correlations.map((mc) => (
                <div key={mc.mood} className="panel-subtle" style={{ padding: '0.7rem 0.9rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.35rem' }}>
                    <strong style={{ fontSize: '0.88rem' }}>{mc.label}</strong>
                    <span className="mono muted" style={{ fontSize: '0.78rem' }}>
                      {mc.sessions} 轮 · 冷静/躁动 {mc.stress_events} 次
                    </span>
                  </div>
                  <div className="mini-bar-row">
                    <span className="muted" style={{ fontSize: '0.76rem', width: '48px' }}>正确率</span>
                    <div className="progress-track" style={{ flex: 1, height: '8px' }}>
                      <div className="progress-fill" style={{ width: `${mc.accuracy_pct}%` }} />
                    </div>
                    <span className="mono" style={{ fontSize: '0.78rem', width: '44px', textAlign: 'right' }}>
                      {mc.accuracy_pct}%
                    </span>
                  </div>
                  <div className="mini-bar-row" style={{ marginTop: '0.25rem' }}>
                    <span className="muted" style={{ fontSize: '0.76rem', width: '48px' }}>冲动率</span>
                    <div className="progress-track" style={{ flex: 1, height: '8px' }}>
                      <div
                        className="progress-fill"
                        style={{
                          width: `${Math.min(100, mc.impulsive_rate_pct)}%`,
                          background: 'var(--amber)',
                        }}
                      />
                    </div>
                    <span className="mono" style={{ fontSize: '0.78rem', width: '44px', textAlign: 'right' }}>
                      {mc.impulsive_rate_pct}%
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
