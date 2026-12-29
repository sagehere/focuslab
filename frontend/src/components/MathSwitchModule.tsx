import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../api';
import { useGuardrail } from '../hooks/useGuardrail';
import type { ChildProfile, DailyPlanStep, MathSwitchExercise, SessionSummary } from '../types';
import { sound } from '../utils/sound';
import { BreathingModal } from './BreathingModal';

interface MathSwitchModuleProps {
  profile: ChildProfile;
  planStep?: DailyPlanStep | null;
  onComplete: (summary: SessionSummary) => void;
  onExit: () => void;
}

type Op = '+' | '-' | '×';

interface MathTask {
  a: number;
  b: number;
  op: Op;
  answer: number;
  choices: number[];
  switchedFromPrev: boolean;
  aiExerciseId?: number;
  trapType?: string;
  hint?: string;
}

function fromAIExercise(ex: MathSwitchExercise, prevOp: Op | null): MathTask {
  return {
    a: ex.a,
    b: ex.b,
    op: ex.op,
    answer: ex.answer,
    choices: ex.choices,
    switchedFromPrev: prevOp !== null ? prevOp !== ex.op : ex.switched_from_prev,
    aiExerciseId: ex.id,
    trapType: ex.trap_type,
    hint: ex.hint,
  };
}

function generateMathTask(difficulty: number, age: number, prevOp: Op | null): MathTask {
  const ops: Op[] = difficulty >= 3 || age >= 11 ? ['+', '-', '×'] : ['+', '-'];
  // 70% chance to switch operator to train cognitive flexibility & prevent inertia errors
  let op: Op = ops[Math.floor(Math.random() * ops.length)];
  if (prevOp && Math.random() < 0.72) {
    const others = ops.filter((o) => o !== prevOp);
    op = others[Math.floor(Math.random() * others.length)];
  }

  let a = 10;
  let b = 5;
  if (op === '×') {
    const maxA = age <= 10 ? 9 + difficulty : 12 + difficulty * 2;
    const maxB = 9;
    a = 3 + Math.floor(Math.random() * (maxA - 2));
    b = 2 + Math.floor(Math.random() * (maxB - 1));
  } else {
    const maxNum = age <= 10 ? 18 + difficulty * 12 : 30 + difficulty * 20;
    a = 8 + Math.floor(Math.random() * maxNum);
    b = 4 + Math.floor(Math.random() * Math.min(a - 1, 15 + difficulty * 8));
  }

  const answer = op === '+' ? a + b : op === '-' ? a - b : a * b;

  // Include classic "careless inertia" distractor (e.g., doing + instead of - or off by 10)
  const distractors = new Set<number>();
  if (op === '-') distractors.add(a + b);
  if (op === '+') distractors.add(Math.abs(a - b));
  distractors.add(answer + 10);
  if (answer > 10) distractors.add(answer - 10);
  distractors.add(answer + 1);
  if (answer > 1) distractors.add(answer - 1);
  distractors.delete(answer);

  const picked = Array.from(distractors).slice(0, 3);
  while (picked.length < 3) {
    const cand = answer + Math.floor(Math.random() * 9) + 2;
    if (cand !== answer && !picked.includes(cand)) picked.push(cand);
  }

  const choices = [answer, ...picked].sort(() => Math.random() - 0.5);
  return { a, b, op, answer, choices, switchedFromPrev: prevOp !== null && prevOp !== op };
}

export function MathSwitchModule({ profile, planStep, onComplete, onExit }: MathSwitchModuleProps) {
  const totalTrials = Math.max(4, planStep?.target_trials ?? 12);
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [difficulty, setDifficulty] = useState(2);
  const [trialIndex, setTrialIndex] = useState(1);
  const [task, setTask] = useState<MathTask | null>(null);
  const [aiPoolCount, setAiPoolCount] = useState(0);
  const [feedback, setFeedback] = useState<{ ok: boolean; text: string } | null>(null);
  const [locked, setLocked] = useState(false);

  const guardrail = useGuardrail();
  const sessionStartRef = useRef<number>(Date.now());
  const trialStartRef = useRef<number>(performance.now());
  const aiPoolRef = useRef<MathSwitchExercise[]>([]);
  const aiCursorRef = useRef<number>(0);

  const nextTask = useCallback(
    (diff: number, prevOp: Op | null): MathTask => {
      if (aiCursorRef.current < aiPoolRef.current.length) {
        const picked = aiPoolRef.current[aiCursorRef.current];
        aiCursorRef.current += 1;
        return fromAIExercise(picked, prevOp);
      }
      return generateMathTask(diff, profile.age, prevOp);
    },
    [profile.age],
  );

  useEffect(() => {
    const ageGroup = profile.age <= 10 ? 'junior' : 'senior';
    Promise.all([
      api.startSession(profile.id, 'math_switch'),
      api.getMathExercises(profile.id, ageGroup).catch(() => []),
    ]).then(([sess, pool]) => {
      aiPoolRef.current = pool;
      aiCursorRef.current = 0;
      setAiPoolCount(pool.length);
      setSessionId(sess.session_id);
      setDifficulty(sess.recommended_difficulty);
      setTask(nextTask(sess.recommended_difficulty, null));
      sessionStartRef.current = Date.now();
      trialStartRef.current = performance.now();
    });
  }, [nextTask, profile.age, profile.id]);

  const finish = useCallback(
    async (sid: number, finalDiff: number) => {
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
    [guardrail.calmBreaksUsed, guardrail.rageClickEvents, onComplete, planStep?.id],
  );

  const handleChoice = async (val: number) => {
    guardrail.registerClick();
    if (!sessionId || !task || locked) return;
    setLocked(true);

    const isCorrect = val === task.answer;
    const rt = Math.round(performance.now() - trialStartRef.current);
    // Detect classic sign-inertia error (did + instead of - or vice versa)
    const signInertia =
      !isCorrect &&
      ((task.op === '-' && val === task.a + task.b) || (task.op === '+' && val === Math.abs(task.a - task.b)));

    if (isCorrect) sound.correct();
    else sound.gentleHint();

    const res = await api.submitTrial(sessionId, {
      trial_index: trialIndex,
      difficulty,
      is_correct: isCorrect,
      is_impulsive_error: signInertia || rt < 550,
      reaction_time_ms: rt,
      meta: {
        op: task.op,
        switched: task.switchedFromPrev,
        sign_inertia: signInertia,
        ai_exercise_id: task.aiExerciseId,
      },
    });

    setDifficulty(res.next_difficulty);
    setFeedback({
      ok: isCorrect,
      text: isCorrect
        ? `稳稳算对 (${rt}ms) · ${res.encouragement}`
        : signInertia
          ? `抓到一个“惯性看错符号”小坑！这道题是「${task.op}」，正确答案是 ${task.answer}。${task.hint ? ` ${task.hint}` : ''}`
          : `差点就对了，正确答案是 ${task.answer}。${task.hint || '看清颜色和符号再来！'}`,
    });

    if (res.suggest_calm_break) {
      guardrail.openCalmBreak(res.encouragement);
    }

    window.setTimeout(() => {
      if (trialIndex >= totalTrials) {
        finish(sessionId, res.next_difficulty);
      } else {
        setTrialIndex((i) => i + 1);
        setTask(nextTask(res.next_difficulty, task.op));
        trialStartRef.current = performance.now();
        setLocked(false);
      }
    }, isCorrect ? 650 : 1300);
  };

  const opClass = task?.op === '+' ? 'op-add' : task?.op === '-' ? 'op-sub' : 'op-mul';

  return (
    <div className="panel">
      <div className="arena-header">
        <div>
          <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
            <span className="tag">稳算舱 · 符号高频切换</span>
            {planStep && <span className="tag tag-amber">{planStep.phase_label}</span>}
            {aiPoolCount > 0 && (
              <span className="tag tag-success">
                {task?.aiExerciseId ? 'AI 靶向定制题' : `含 ${aiPoolCount} 道 AI 定制题`}
              </span>
            )}
          </div>
          <h2 style={{ marginTop: '0.35rem' }}>
            先看符号，再动脑 ({trialIndex}/{totalTrials})
          </h2>
        </div>
        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
          <span className="mono muted" style={{ fontSize: '0.88rem' }}>
            难度 Lv.{difficulty}
          </span>
          <button
            id="btn-math-sos"
            className="btn btn-sos"
            onClick={() => guardrail.openCalmBreak('算得有点晕？先深呼吸 24 秒清空脑子！')}
          >
            暂停冷静
          </button>
          <button id="btn-math-back" className="btn" onClick={onExit}>
            返回
          </button>
        </div>
      </div>

      <div className="progress-track">
        <div className="progress-fill" style={{ width: `${((trialIndex - 1) / totalTrials) * 100}%` }} />
      </div>

      <div className="arena-stage">
        {task && (
          <>
            {task.switchedFromPrev && <span className="tag tag-amber">注意：运算符号已切换！</span>}
            <div className="math-card">
              <div className="math-expr mono">
                {task.a}
                <span className={`op-badge ${opClass}`}>{task.op}</span>
                {task.b} = ?
              </div>
            </div>

            <div className="options-grid" style={{ maxWidth: '460px' }}>
              {task.choices.map((c, idx) => (
                <button
                  key={`${trialIndex}-${idx}`}
                  id={`math-choice-${idx}`}
                  type="button"
                  className="option-btn mono"
                  style={{ textAlign: 'center', fontSize: '1.35rem', fontWeight: 700 }}
                  disabled={locked}
                  onClick={() => handleChoice(c)}
                >
                  {c}
                </button>
              ))}
            </div>
          </>
        )}

        {feedback && (
          <div className={`feedback-banner ${feedback.ok ? 'feedback-ok' : 'feedback-hint'}`} style={{ maxWidth: '520px' }}>
            {feedback.text}
          </div>
        )}
      </div>

      <BreathingModal
        open={guardrail.calmOpen}
        reason={guardrail.calmReason}
        onResume={guardrail.closeCalmBreak}
        onSaveAndExit={sessionId ? () => finish(sessionId, difficulty) : onExit}
      />
    </div>
  );
}
