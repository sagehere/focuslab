import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adaptive import compute_next_difficulty, compute_rt_stats
from app.database import get_db
from app.models import (
    AIGeneratedExercise,
    ChildProfile,
    ReadingQuestion,
    TrainingSession,
    TrialLog,
)
from app.routers.plans import record_plan_step_completion
from app.schemas import (
    BrakeScenarioOut,
    MathSwitchExerciseOut,
    ReadingQuestionOut,
    ReadingSegment,
    SessionEndRequest,
    SessionStartRequest,
    SessionStartResponse,
    SessionSummaryOut,
    TrialSubmitRequest,
    TrialSubmitResponse,
)

router = APIRouter(prefix="/api/training", tags=["training"])


@router.post("/sessions/start", response_model=SessionStartResponse)
async def start_session(payload: SessionStartRequest, db: AsyncSession = Depends(get_db)):
    profile = await db.get(ChildProfile, payload.profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="孩子档案不存在")

    # Determine starting difficulty based on last completed session of same module
    last_res = await db.execute(
        select(TrainingSession)
        .where(
            TrainingSession.profile_id == profile.id,
            TrainingSession.module == payload.module,
            TrainingSession.ended_at.is_not(None),
        )
        .order_by(desc(TrainingSession.started_at))
        .limit(1)
    )
    last_session = last_res.scalar_one_or_none()
    base_diff = last_session.final_difficulty if last_session else (1 if profile.age <= 9 else 2)

    mood_adjusted = False
    message = "热身准备就绪，稳稳开始今天的训练吧。"
    if profile.current_mood in ("tired", "frustrated"):
        if base_diff > 1:
            base_diff -= 1
            mood_adjusted = True
        message = "检测到今天状态有点累或烦躁，已自动把起步难度调轻松 1 档，不急，慢慢来。"

    session = TrainingSession(
        profile_id=profile.id,
        module=payload.module,
        initial_difficulty=base_diff,
        final_difficulty=base_diff,
        mood_before=profile.current_mood,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    return SessionStartResponse(
        session_id=session.id,
        module=session.module,
        recommended_difficulty=base_diff,
        mood_adjusted=mood_adjusted,
        message=message,
    )


@router.post("/sessions/{session_id}/trial", response_model=TrialSubmitResponse)
async def submit_trial(
    session_id: int,
    payload: TrialSubmitRequest,
    db: AsyncSession = Depends(get_db),
):
    session = await db.get(TrainingSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="训练会话不存在")

    trial = TrialLog(
        session_id=session.id,
        trial_index=payload.trial_index,
        difficulty=payload.difficulty,
        is_correct=payload.is_correct,
        is_impulsive_error=payload.is_impulsive_error,
        reaction_time_ms=payload.reaction_time_ms,
        meta_json=json.dumps(payload.meta, ensure_ascii=False) if payload.meta else None,
    )
    db.add(trial)
    await db.commit()
    await db.refresh(trial)

    # Pull recent 5 trials for adaptive staircase
    recent_res = await db.execute(
        select(TrialLog)
        .where(TrialLog.session_id == session.id)
        .order_by(TrialLog.trial_index.asc())
    )
    all_trials = recent_res.scalars().all()
    next_diff, suggest_calm, encouragement = compute_next_difficulty(
        payload.difficulty, all_trials
    )

    return TrialSubmitResponse(
        trial_id=trial.id,
        next_difficulty=next_diff,
        suggest_calm_break=suggest_calm,
        encouragement=encouragement,
    )


@router.post("/sessions/{session_id}/end", response_model=SessionSummaryOut)
async def end_session(
    session_id: int,
    payload: SessionEndRequest,
    db: AsyncSession = Depends(get_db),
):
    session = await db.get(TrainingSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="训练会话不存在")

    profile = await db.get(ChildProfile, session.profile_id)
    trials_res = await db.execute(
        select(TrialLog).where(TrialLog.session_id == session.id)
    )
    trials = trials_res.scalars().all()

    total = len(trials)
    correct = sum(1 for t in trials if t.is_correct)
    impulsive = sum(1 for t in trials if t.is_impulsive_error)
    rts = [t.reaction_time_ms for t in trials if t.reaction_time_ms is not None]
    avg_rt, rt_sd = compute_rt_stats(rts)

    session.final_difficulty = payload.final_difficulty
    session.total_trials = total
    session.correct_trials = correct
    session.impulsive_errors = impulsive
    session.calm_breaks_used = payload.calm_breaks_used
    session.rage_click_events = payload.rage_click_events
    session.avg_rt_ms = avg_rt
    session.rt_sd_ms = rt_sd
    session.duration_seconds = payload.duration_seconds
    session.ended_at = datetime.now(timezone.utc)

    accuracy_pct = round((correct / total) * 100, 1) if total > 0 else 100.0
    # Positive reinforcement: calm breaks earn extra emotion-awareness badges & high points!
    calm_badges_earned = payload.calm_breaks_used
    points_earned = correct * 5 + calm_badges_earned * 20 + 10

    if profile:
        profile.focus_points += points_earned
        profile.calm_badges += calm_badges_earned

    await record_plan_step_completion(
        db=db,
        profile_id=session.profile_id,
        module=session.module,
        session_id=session.id,
        plan_step_id=payload.plan_step_id,
        plan_date=payload.plan_date,
    )

    await db.commit()

    if calm_badges_earned > 0:
        highlight = f"特别赞！你在情绪波动前主动使用了 {calm_badges_earned} 次冷静呼吸，获得情绪觉察徽章！"
    elif impulsive == 0 and total >= 5:
        highlight = "本轮 0 次冲动误触，大脑的“刹车系统”非常稳！"
    elif accuracy_pct >= 80:
        highlight = f"正确率达到 {accuracy_pct}%，稳稳保持在高效专注区！"
    else:
        highlight = "你坚持完成了整轮训练，每一次放慢思考都在帮前额叶变强。"

    return SessionSummaryOut(
        session_id=session.id,
        module=session.module,
        total_trials=total,
        correct_trials=correct,
        accuracy_pct=accuracy_pct,
        impulsive_errors=impulsive,
        avg_rt_ms=avg_rt,
        rt_sd_ms=rt_sd,
        calm_breaks_used=payload.calm_breaks_used,
        points_earned=points_earned,
        calm_badges_earned=calm_badges_earned,
        highlight_message=highlight,
    )


@router.get("/reading-questions", response_model=list[ReadingQuestionOut])
async def get_reading_questions(
    age_group: str = Query(default="junior", pattern="^(junior|senior)$"),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(ReadingQuestion)
        .where(ReadingQuestion.age_group == age_group)
        .order_by(ReadingQuestion.is_custom.desc(), ReadingQuestion.id.desc())
    )
    rows = res.scalars().all()
    out: list[ReadingQuestionOut] = []
    for r in rows:
        segs = [ReadingSegment(**s) for s in json.loads(r.segments_json)]
        opts = json.loads(r.options_json)
        out.append(
            ReadingQuestionOut(
                id=r.id,
                age_group=r.age_group,
                subject=r.subject,
                difficulty=r.difficulty,
                segments=segs,
                options=opts,
                correct_option_index=r.correct_option_index,
                explanation=r.explanation,
                lock_seconds=r.lock_seconds,
                is_custom=r.is_custom,
            )
        )
    return out


@router.get("/math-exercises", response_model=list[MathSwitchExerciseOut])
async def get_math_exercises(
    age_group: str = Query(default="junior", pattern="^(junior|senior)$"),
    profile_id: Optional[int] = Query(default=None),
    limit: int = Query(default=24, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(AIGeneratedExercise).where(
        AIGeneratedExercise.module == "math_switch",
        AIGeneratedExercise.status == "published",
        AIGeneratedExercise.age_group == age_group,
    )
    if profile_id is not None:
        stmt = stmt.where(
            or_(
                AIGeneratedExercise.profile_id == profile_id,
                AIGeneratedExercise.profile_id.is_(None),
            )
        )
    stmt = stmt.order_by(desc(AIGeneratedExercise.published_at), desc(AIGeneratedExercise.id)).limit(limit)
    res = await db.execute(stmt)
    out: list[MathSwitchExerciseOut] = []
    for row in res.scalars().all():
        p = json.loads(row.payload_json)
        out.append(
            MathSwitchExerciseOut(
                id=row.id,
                title=row.title,
                subject=row.subject,
                difficulty=row.difficulty,
                a=int(p["a"]),
                b=int(p["b"]),
                op=str(p["op"]),
                answer=int(p["answer"]),
                choices=[int(c) for c in p["choices"]],
                switched_from_prev=bool(p.get("switched_from_prev", False)),
                trap_type=str(p.get("trap_type", "")),
                hint=str(p.get("hint", "")),
                tags=json.loads(row.tags_json or "[]"),
            )
        )
    return out


@router.get("/brake-scenarios", response_model=list[BrakeScenarioOut])
async def get_brake_scenarios(
    age_group: str = Query(default="junior", pattern="^(junior|senior)$"),
    profile_id: Optional[int] = Query(default=None),
    limit: int = Query(default=12, ge=1, le=30),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(AIGeneratedExercise).where(
        AIGeneratedExercise.module == "brake",
        AIGeneratedExercise.status == "published",
        AIGeneratedExercise.age_group == age_group,
    )
    if profile_id is not None:
        stmt = stmt.where(
            or_(
                AIGeneratedExercise.profile_id == profile_id,
                AIGeneratedExercise.profile_id.is_(None),
            )
        )
    stmt = stmt.order_by(desc(AIGeneratedExercise.published_at), desc(AIGeneratedExercise.id)).limit(limit)
    res = await db.execute(stmt)
    out: list[BrakeScenarioOut] = []
    for row in res.scalars().all():
        p = json.loads(row.payload_json)
        out.append(
            BrakeScenarioOut(
                id=row.id,
                title=str(p.get("title") or row.title),
                difficulty=row.difficulty,
                rule_summary=str(p.get("rule_summary", "")),
                go_label=str(p.get("go_label", "放行 · 快点！")),
                stop_label=str(p.get("stop_label", "红灯 · 刹住！")),
                go_cues=list(p.get("go_cues", [])),
                stop_cues=list(p.get("stop_cues", [])),
                stop_ratio=float(p.get("stop_ratio", 0.32)),
                ssd_ms=int(p.get("ssd_ms", 240)),
                response_window_ms=int(p.get("response_window_ms", 1450)),
                coaching_tip=str(p.get("coaching_tip", "")),
                tags=json.loads(row.tags_json or "[]"),
            )
        )
    return out
