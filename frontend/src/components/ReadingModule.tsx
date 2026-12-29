import { useEffect, useRef, useState } from 'react';
import { api } from '../api';
import { useGuardrail } from '../hooks/useGuardrail';
import type { ChildProfile, DailyPlanStep, ReadingQuestion, SessionSummary } from '../types';
import { sound } from '../utils/sound';
import { BreathingModal } from './BreathingModal';

interface ReadingModuleProps {
  profile: ChildProfile;
  planStep?: DailyPlanStep | null;
  onComplete: (summary: SessionSummary) => void;
  onExit: () => void;
}

export function ReadingModule({ profile, planStep, onComplete, onExit }: ReadingModuleProps) {
  const targetQuestions = Math.max(1, planStep?.target_trials ?? 5);
  const [questions, setQuestions] = useState<ReadingQuestion[]>([]);
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [qIdx, setQIdx] = useState(0);
  const [markedIndices, setMarkedIndices] = useState<Set<number>>(new Set());
  const [lockRemaining, setLockRemaining] = useState(5);
  const [answered, setAnswered] = useState<number | null>(null);
  const [feedback, setFeedback] = useState<{ ok: boolean; text: string } | null>(null);
  const [difficulty, setDifficulty] = useState(2);

  const guardrail = useGuardrail();
  const sessionStartRef = useRef<number>(Date.now());
  const questionStartRef = useRef<number>(performance.now());

  useEffect(() => {
    const ageGroup = profile.age <= 10 ? 'junior' : 'senior';
    Promise.all([
      api.getReadingQuestions(ageGroup),
      api.startSession(profile.id, 'reading'),
    ]).then(([qs, sess]) => {
      setQuestions(qs.slice(0, targetQuestions));
      setSessionId(sess.session_id);
      setDifficulty(sess.recommended_difficulty);
      if (qs[0]) {
        setLockRemaining(qs[0].lock_seconds);
      }
      sessionStartRef.current = Date.now();
      questionStartRef.current = performance.now();
    });
  }, [profile.age, profile.id, targetQuestions]);

  const currentQ = questions[qIdx];

  // Countdown lock timer to stop impulsive answering
  useEffect(() => {
    if (!currentQ || answered !== null || guardrail.calmOpen) return;
    if (lockRemaining <= 0) return;
    const t = window.setTimeout(() => setLockRemaining((s) => Math.max(0, s - 1)), 1000);
    return () => window.clearTimeout(t);
  }, [currentQ, lockRemaining, answered, guardrail.calmOpen]);

  const trapIndices = currentQ
    ? currentQ.segments.map((s, i) => (s.is_trap ? i : -1)).filter((i) => i >= 0)
    : [];

  const allTrapsMarked =
    trapIndices.length > 0 && trapIndices.every((idx) => markedIndices.has(idx));
  const unlocked = lockRemaining === 0 && allTrapsMarked;

  const toggleSegment = (idx: number) => {
    guardrail.registerClick();
    if (answered !== null) return;
    setMarkedIndices((prev) => {
      const next = new Set(prev);
      if (next.has(idx)) next.delete(idx);
      else next.add(idx);
      return next;
    });
  };

  const handleSelectOption = async (optIdx: number) => {
    guardrail.registerClick();
    if (!currentQ || !sessionId || !unlocked || answered !== null) return;

    setAnswered(optIdx);
    const isCorrect = optIdx === currentQ.correct_option_index;
    const rt = Math.round(performance.now() - questionStartRef.current);

    if (isCorrect) sound.correct();
    else sound.gentleHint();

    const res = await api.submitTrial(sessionId, {
      trial_index: qIdx + 1,
      difficulty: currentQ.difficulty,
      is_correct: isCorrect,
      is_impulsive_error: false,
      reaction_time_ms: rt,
      meta: { question_id: currentQ.id },
    });
    setDifficulty(res.next_difficulty);
    setFeedback({
      ok: isCorrect,
      text: isCorrect
        ? `审题精准！${currentQ.explanation}`
        : `这里有个小坑：${currentQ.explanation}`,
    });

    if (res.suggest_calm_break) {
      guardrail.openCalmBreak(res.encouragement);
    }
  };

  const handleNext = async () => {
    if (!sessionId) return;
    if (qIdx + 1 >= questions.length) {
      const durationSeconds = Math.max(15, Math.round((Date.now() - sessionStartRef.current) / 1000));
      const summary = await api.endSession(sessionId, {
        final_difficulty: difficulty,
        calm_breaks_used: guardrail.calmBreaksUsed,
        rage_click_events: guardrail.rageClickEvents,
        duration_seconds: durationSeconds,
        plan_step_id: planStep?.id,
      });
      onComplete(summary);
      return;
    }
    const nextIdx = qIdx + 1;
    setQIdx(nextIdx);
    setMarkedIndices(new Set());
    setAnswered(null);
    setFeedback(null);
    setLockRemaining(questions[nextIdx].lock_seconds);
    questionStartRef.current = performance.now();
  };

  if (!currentQ) {
    return (
      <div className="panel" style={{ textAlign: 'center', padding: '3rem' }}>
        <p className="muted">正在加载分龄审题题库...</p>
      </div>
    );
  }

  return (
    <div className="panel">
      <div className="arena-header">
        <div>
          <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
            <span className="tag">审题舱 · 先圈词后解锁</span>
            {planStep && <span className="tag tag-amber">{planStep.phase_label}</span>}
          </div>
          <h2 style={{ marginTop: '0.35rem' }}>
            {currentQ.subject}审题陷阱雷达 ({qIdx + 1}/{questions.length})
          </h2>
        </div>
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          <button
            id="btn-reading-sos"
            className="btn btn-sos"
            onClick={() => guardrail.openCalmBreak('遇到绕口的题干先喘口气，冷静下来再读一遍！')}
          >
            暂停冷静
          </button>
          <button id="btn-reading-back" className="btn" onClick={onExit}>
            返回
          </button>
        </div>
      </div>

      <div className="progress-track">
        <div className="progress-fill" style={{ width: `${((qIdx + (answered !== null ? 1 : 0)) / questions.length) * 100}%` }} />
      </div>

      <div className="arena-stage" style={{ minHeight: '290px' }}>
        <div className="panel-subtle" style={{ width: '100%', maxWidth: '680px', textAlign: 'left', fontSize: '0.9rem' }}>
          <strong>第 1 步：</strong>点击下方题干中的<strong>关键限定词 / 单位 / 陷阱词</strong>（需标出 {trapIndices.length} 处）
          {lockRemaining > 0 && (
            <span className="tag tag-amber" style={{ marginLeft: '0.6rem' }}>
              强制慢读锁定 {lockRemaining}s
            </span>
          )}
          {lockRemaining === 0 && !allTrapsMarked && (
            <span className="tag tag-amber" style={{ marginLeft: '0.6rem' }}>
              还差 {trapIndices.filter((i) => !markedIndices.has(i)).length} 处关键陷阱词未圈出
            </span>
          )}
          {unlocked && (
            <span className="tag" style={{ marginLeft: '0.6rem' }}>
              审题已解锁，可以作答
            </span>
          )}
        </div>

        <div className="reading-box">
          {currentQ.segments.map((seg, idx) => {
            const isMarked = markedIndices.has(idx);
            const showMissed = answered !== null && seg.is_trap && !isMarked;
            return (
              <span
                key={idx}
                className={`seg-token ${isMarked ? 'seg-marked' : ''} ${showMissed ? 'seg-missed' : ''}`}
                onClick={() => toggleSegment(idx)}
              >
                {seg.text}
              </span>
            );
          })}
        </div>

        <div className="options-grid">
          {currentQ.options.map((opt, idx) => (
            <button
              key={idx}
              id={`reading-opt-${idx}`}
              type="button"
              className="option-btn"
              disabled={!unlocked || answered !== null}
              onClick={() => handleSelectOption(idx)}
              style={
                answered !== null
                  ? idx === currentQ.correct_option_index
                    ? { borderColor: 'var(--success)', background: 'var(--success-soft)' }
                    : idx === answered
                      ? { borderColor: 'var(--amber)', background: 'var(--amber-soft)' }
                      : undefined
                  : undefined
              }
            >
              {String.fromCharCode(65 + idx)}. {opt}
            </button>
          ))}
        </div>

        {feedback && (
          <div className={`feedback-banner ${feedback.ok ? 'feedback-ok' : 'feedback-hint'}`} style={{ maxWidth: '680px' }}>
            {feedback.text}
          </div>
        )}

        {answered !== null && (
          <button id="btn-reading-next" className="btn btn-primary btn-lg" onClick={handleNext}>
            {qIdx + 1 >= questions.length ? '完成审题训练，查看成果' : '下一题'}
          </button>
        )}
      </div>

      <BreathingModal
        open={guardrail.calmOpen}
        reason={guardrail.calmReason}
        onResume={guardrail.closeCalmBreak}
        onSaveAndExit={onExit}
      />
    </div>
  );
}
