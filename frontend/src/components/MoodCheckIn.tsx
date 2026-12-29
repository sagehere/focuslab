import type { MoodType, ThemeMode } from '../types';

interface MoodCheckInProps {
  currentMood: MoodType | null;
  themeMode: ThemeMode;
  onSelect: (mood: MoodType) => void;
}

const MOODS: { key: MoodType; label: string; sub: string }[] = [
  { key: 'energetic', label: '精力充沛', sub: '正常起步难度' },
  { key: 'calm', label: '平静稳定', sub: '标准稳态节奏' },
  { key: 'tired', label: '有点累了', sub: '自动调低 1 档起步' },
  { key: 'frustrated', label: '有点烦躁', sub: '轻松起步 + 优先护栏' },
];

export function MoodCheckIn({ currentMood, themeMode, onSelect }: MoodCheckInProps) {
  return (
    <section className="panel" aria-label="每日情绪签到">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
        <div>
          <h2 style={{ marginBottom: '0.15rem' }}>
            {themeMode === 'explorer' ? '1. 先给大脑量量“心情温度”' : '01 / 起始状态校准'}
          </h2>
          <p className="muted" style={{ margin: 0, fontSize: '0.9rem' }}>
            诚实选择此刻状态，如果有点累或烦躁，系统会自动放慢起步节奏。
          </p>
        </div>
        {currentMood && <span className="tag">今日已校准</span>}
      </div>

      <div className="mood-row">
        {MOODS.map((m) => (
          <button
            key={m.key}
            id={`mood-${m.key}`}
            type="button"
            className={`mood-btn ${currentMood === m.key ? 'active' : ''}`}
            onClick={() => onSelect(m.key)}
          >
            <strong style={{ fontSize: '0.98rem' }}>{m.label}</strong>
            <span className="muted" style={{ fontSize: '0.78rem' }}>
              {m.sub}
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}
