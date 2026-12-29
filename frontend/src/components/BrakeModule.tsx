import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../api';
import { useGuardrail } from '../hooks/useGuardrail';
import type { ChildProfile, DailyPlanStep, SessionSummary } from '../types';
import { sound } from '../utils/sound';
import { BreathingModal } from './BreathingModal';

interface BrakeModuleProps {
  profile: ChildProfile;
  planStep?: DailyPlanStep | null;
  onComplete: (summary: SessionSummary) => void;
  onExit: () => void;
}

type OrbState = 'idle' | 'wait' | 'go' | 'stop';

export function BrakeModule({ profile, planStep, onComplete, onExit }: BrakeModuleProps) {
  const totalTrials = Math.max(4, planStep?.target_trials ?? 14);
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [difficulty, setDifficulty] = useState(2);
  const [trialIndex, setTrialIndex] = useState(0);
  const [orbState, setOrbState] = useState<OrbState>('idle');
  const [feedback, setFeedback] = useState<{ ok: boolean; text: string } | null>(null);
  const [started, setStarted] = useState(false);

  const guardrail = useGuardrail();
  const sessionStartRef = useRef<number>(Date.now());
  const stimulusTimeRef = useRef<number>(0);
  const respondedRef = useRef<boolean>(false);
  const isStopTrialRef = useRef<boolean>(false);
  const timersRef = useRef<number[]>([]);

  const clearTimers = useCallback(() => {
    timersRef.current.forEach((id) => window.clearTimeout(id));
    timersRef.current = [];
  }, []);

  useEffect(() => {
    return () => clearTimers();
  }, [clearTimers]);

  const finishSession = useCallback(
    async (sid: number, finalDiff: number) => {
      clearTimers();
      const durationSeconds = Math.max(10, Math.round((Date.now() - sessionStartRef.current) / 1000));
      const summary = await api.endSession(sid, {
        final_difficulty: finalDiff,
        calm_breaks_used: guardrail.calmBreaksUsed,
        rage_click_events: guardrail.rageClickEvents,
        duration_seconds: durationSeconds,
        plan_step_id: planStep?.id,
      });
      onComplete(summary);
    },
    [clearTimers, guardrail.calmBreaksUsed, guardrail.rageClickEvents, onComplete, planStep?.id],
  );

  const scheduleNextTrial = useCallback(
    (sid: number, nextIdx: number, diff: number) => {
      clearTimers();
      if (nextIdx > totalTrials) {
        finishSession(sid, diff);
        return;
      }

      setTrialIndex(nextIdx);
      setOrbState('wait');
      respondedRef.current = false;

      // 30% Stop-Signal / No-Go trials
      const willBeStop = Math.random() < 0.32;
      isStopTrialRef.current = willBeStop;

      const waitDelay = 700 + Math.random() * 800;
      const responseWindow = Math.max(950, 1750 - diff * 160);
      // For Stop-Signal: initially flashes GO then switches to STOP after SSD
      const ssd = Math.max(160, 320 - diff * 30);

      const t1 = window.setTimeout(() => {
        stimulusTimeRef.current = performance.now();
        setOrbState('go');

        if (willBeStop) {
          const tStop = window.setTimeout(() => {
            if (!respondedRef.current) {
              setOrbState('stop');
              sound.stopCue();
            }
          }, ssd);
          timersRef.current.push(tStop);
        }

        const tEnd = window.setTimeout(async () => {
          if (respondedRef.current) return;
          respondedRef.current = true;

          if (willBeStop) {
            // Successfully held back!
            sound.correct();
            const res = await api.submitTrial(sid, {
              trial_index: nextIdx,
              difficulty: diff,
              is_correct: true,
              is_impulsive_error: false,
              meta: { type: 'stop_success' },
            });
            setDifficulty(res.next_difficulty);
            setFeedback({ ok: true, text: '刹住车了！非常稳的冲动控制。' });
            const tNext = window.setTimeout(() => scheduleNextTrial(sid, nextIdx + 1, res.next_difficulty), 850);
            timersRef.current.push(tNext);
          } else {
            // Missed a GO signal
            sound.gentleHint();
            const res = await api.submitTrial(sid, {
              trial_index: nextIdx,
              difficulty: diff,
              is_correct: false,
              is_impulsive_error: false,
              meta: { type: 'go_miss' },
            });
            setDifficulty(res.next_difficulty);
            setFeedback({ ok: false, text: '刚才稍微走神错过绿灯了，下一轮集中眼神。' });
            if (res.suggest_calm_break) {
              guardrail.openCalmBreak(res.encouragement);
            } else {
              const tNext = window.setTimeout(() => scheduleNextTrial(sid, nextIdx + 1, res.next_difficulty), 950);
              timersRef.current.push(tNext);
            }
          }
        }, responseWindow);
        timersRef.current.push(tEnd);
      }, waitDelay);

      timersRef.current.push(t1);
    },
    [clearTimers, finishSession, guardrail, totalTrials],
  );

  const handleStart = async () => {
    const res = await api.startSession(profile.id, 'brake');
    setSessionId(res.session_id);
    setDifficulty(res.recommended_difficulty);
    setFeedback({ ok: true, text: res.message });
    sessionStartRef.current = Date.now();
    setStarted(true);
    scheduleNextTrial(res.session_id, 1, res.recommended_difficulty);
  };

  const handleOrbClick = async () => {
    guardrail.registerClick();
    if (!sessionId || !started || guardrail.calmOpen) return;

    if (orbState === 'wait') {
      // Premature impulsive click before light turned on
      sound.gentleHint();
      setFeedback({ ok: false, text: '还没亮灯就抢跑啦，手先稳稳放好。' });
      return;
    }

    if (respondedRef.current) return;
    respondedRef.current = true;
    clearTimers();

    const rt = Math.round(performance.now() - stimulusTimeRef.current);

    if (isStopTrialRef.current) {
      // Failed to brake!
      sound.gentleHint();
      const res = await api.submitTrial(sessionId, {
        trial_index: trialIndex,
        difficulty,
        is_correct: false,
        is_impulsive_error: true,
        reaction_time_ms: rt,
        meta: { type: 'stop_fail' },
      });
      setDifficulty(res.next_difficulty);
      setFeedback({ ok: false, text: '红灯刹停没收住手，没关系，下次留半拍余量。' });
      if (res.suggest_calm_break) {
        guardrail.openCalmBreak(res.encouragement);
      } else {
        const tNext = window.setTimeout(() => scheduleNextTrial(sessionId, trialIndex + 1, res.next_difficulty), 1000);
        timersRef.current.push(tNext);
      }
    } else {
      // Correct GO click
      sound.correct();
      const res = await api.submitTrial(sessionId, {
        trial_index: trialIndex,
        difficulty,
        is_correct: true,
        is_impulsive_error: false,
        reaction_time_ms: rt,
        meta: { type: 'go_hit' },
      });
      setDifficulty(res.next_difficulty);
      setFeedback({ ok: true, text: `精准命中 (${rt}ms) · ${res.encouragement}` });
      const tNext = window.setTimeout(() => scheduleNextTrial(sessionId, trialIndex + 1, res.next_difficulty), 800);
      timersRef.current.push(tNext);
    }
  };

  // Spacebar shortcut for desktop
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.code === 'Space' && started && !guardrail.calmOpen) {
        e.preventDefault();
        handleOrbClick();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  });

  const handleResumeFromCalm = () => {
    guardrail.closeCalmBreak();
    if (sessionId) {
      scheduleNextTrial(sessionId, trialIndex + 1, difficulty);
    }
  };

  return (
    <div className="panel">
      <div className="arena-header">
        <div>
          <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
            <span className="tag">刹车舱 · 冲动抑制 (Stop-Signal)</span>
            {planStep && <span className="tag tag-amber">{planStep.phase_label}</span>}
          </div>
          <h2 style={{ marginTop: '0.35rem' }}>{planStep ? planStep.title : '极速刹停训练'}</h2>
        </div>
        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
          <span className="mono muted" style={{ fontSize: '0.88rem' }}>
            难度 Lv.{difficulty} · {Math.min(trialIndex, totalTrials)}/{totalTrials}
          </span>
          <button
            id="btn-brake-sos"
            className="btn btn-sos"
            onClick={() => {
              clearTimers();
              guardrail.openCalmBreak('主动按下暂停冷静，给大脑充 24 秒电！');
            }}
          >
            暂停冷静
          </button>
          <button id="btn-brake-back" className="btn" onClick={onExit}>
            返回
          </button>
        </div>
      </div>

      <div className="progress-track">
        <div className="progress-fill" style={{ width: `${(trialIndex / totalTrials) * 100}%` }} />
      </div>

      <div className="arena-stage">
        {!started ? (
          <>
            <p style={{ maxWidth: '520px', fontSize: '1.02rem' }}>
              看到<strong>青绿色信号</strong>时快速点击圆球（或按空格键）；
              <br />
              但如果它突然变成<strong>红色并响起提示音</strong>，必须立刻<strong>刹住手不要点</strong>！
            </p>
            <button id="btn-brake-start" className="btn btn-primary btn-lg" onClick={handleStart}>
              准备好了，开始热身
            </button>
          </>
        ) : (
          <>
            <button
              id="btn-brake-orb"
              type="button"
              className={`stimulus-orb stimulus-${orbState}`}
              onClick={handleOrbClick}
            >
              {orbState === 'wait' && '等待...'}
              {orbState === 'go' && '点！'}
              {orbState === 'stop' && '刹住！'}
            </button>
            <p className="muted" style={{ fontSize: '0.85rem', margin: 0 }}>
              支持点击圆球或按键盘空格键
            </p>
          </>
        )}

        {feedback && (
          <div className={`feedback-banner ${feedback.ok ? 'feedback-ok' : 'feedback-hint'}`}>
            {feedback.text}
          </div>
        )}
      </div>

      <BreathingModal
        open={guardrail.calmOpen}
        reason={guardrail.calmReason}
        onResume={handleResumeFromCalm}
        onSaveAndExit={sessionId ? () => finishSession(sessionId, difficulty) : onExit}
      />
    </div>
  );
}
