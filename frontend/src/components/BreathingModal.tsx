import { useEffect, useState } from 'react';
import { sound } from '../utils/sound';

interface BreathingModalProps {
  open: boolean;
  reason: string;
  onResume: () => void;
  onSaveAndExit?: () => void;
}

type Phase = 'inhale' | 'hold' | 'exhale';

const PHASE_LABELS: Record<Phase, string> = {
  inhale: '慢慢吸气',
  hold: '轻轻屏住',
  exhale: '缓缓呼气',
};

export function BreathingModal({ open, reason, onResume, onSaveAndExit }: BreathingModalProps) {
  const [secondsLeft, setSecondsLeft] = useState(24);
  const [phase, setPhase] = useState<Phase>('inhale');

  useEffect(() => {
    if (!open) return;
    setSecondsLeft(24);
    setPhase('inhale');
    sound.breathe();

    const timer = window.setInterval(() => {
      setSecondsLeft((prev) => {
        if (prev <= 1) {
          window.clearInterval(timer);
          return 0;
        }
        const next = prev - 1;
        const elapsed = 24 - next;
        const cyclePos = elapsed % 12;
        if (cyclePos === 0) {
          setPhase('inhale');
          sound.breathe();
        } else if (cyclePos === 4) {
          setPhase('hold');
        } else if (cyclePos === 8) {
          setPhase('exhale');
          sound.breathe();
        }
        return next;
      });
    }, 1000);

    return () => window.clearInterval(timer);
  }, [open]);

  if (!open) return null;

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="calm-modal-title">
      <div className="modal-card">
        <span className="tag tag-amber">情绪冷静舱 · +1 情绪觉察徽章</span>
        <h2 id="calm-modal-title" style={{ marginTop: '0.75rem' }}>
          先停一停，给大脑降降温
        </h2>
        <p className="muted" style={{ fontSize: '0.92rem', margin: '0.4rem 0 0' }}>
          {reason || '能在觉得烦躁前按下暂停键，本身就是前额叶非常厉害的控制力！'}
        </p>

        <div className={`breathe-circle ${phase}`}>
          <strong style={{ fontSize: '1.1rem' }}>{PHASE_LABELS[phase]}</strong>
          <span className="mono muted" style={{ fontSize: '0.95rem', marginTop: '0.25rem' }}>
            {secondsLeft > 0 ? `${secondsLeft}s` : '完成'}
          </span>
        </div>

        <p className="muted" style={{ fontSize: '0.84rem', marginBottom: '1.25rem' }}>
          4 秒吸气 · 4 秒停顿 · 4 秒呼气（肩膀放松，双手离开键盘）
        </p>

        <div style={{ display: 'flex', gap: '0.65rem', justifyContent: 'center', flexWrap: 'wrap' }}>
          <button id="btn-calm-resume" className="btn btn-primary" onClick={onResume}>
            {secondsLeft > 0 ? '我感觉稳住了，继续' : '状态已恢复，继续训练'}
          </button>
          {onSaveAndExit && (
            <button id="btn-calm-exit" className="btn" onClick={onSaveAndExit}>
              今天就到这，保存进度
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
