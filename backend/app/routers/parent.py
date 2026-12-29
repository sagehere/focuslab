import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models import ChildProfile, ReadingQuestion, TrainingSession
from app.routers.profiles import _build_profile_out
from app.schemas import (
    DailyProgressPoint,
    ModuleStatOut,
    MoodCorrelationOut,
    ParentDashboardOut,
    ParentPinVerifyRequest,
    ProgressDeltasOut,
    ReadingQuestionCreate,
    ReadingQuestionOut,
    ReadingSegment,
    SessionTrendPoint,
)

router = APIRouter(prefix="/api/parent", tags=["parent"])

MOOD_LABELS = {
    "energetic": "精力充沛",
    "calm": "平静专注",
    "tired": "有点疲惫",
    "frustrated": "有些烦躁",
    "unknown": "未签到",
}

MOD_LABELS = {
    "brake": "刹车舱（冲动抑制）",
    "reading": "审题舱（关键词抓取）",
    "math_switch": "稳算舱（符号切换）",
    "recitation": "记忆舱（阶梯背诵）",
}


def verify_parent_pin_header(x_parent_pin: str = Header(default="")):
    if x_parent_pin != settings.parent_pin:
        raise HTTPException(status_code=401, detail="家长 PIN 码不正确")


@router.post("/verify-pin")
async def verify_pin(payload: ParentPinVerifyRequest):
    if payload.pin != settings.parent_pin:
        raise HTTPException(status_code=401, detail="PIN 码错误，请重试（默认 1234）")
    return {"verified": True}


def _session_accuracy(s: TrainingSession) -> float:
    return round((s.correct_trials / s.total_trials) * 100, 1) if s.total_trials > 0 else 100.0


def _session_impulsive_rate(s: TrainingSession) -> float:
    return round((s.impulsive_errors / s.total_trials) * 100, 1) if s.total_trials > 0 else 0.0


async def compute_parent_analytics(
    db: AsyncSession,
    profile: ChildProfile,
    window_days: int = 30,
) -> dict[str, Any]:
    """Compute comprehensive performance analytics for interactive charts and AI diagnosis."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=window_days)
    res = await db.execute(
        select(TrainingSession)
        .where(
            TrainingSession.profile_id == profile.id,
            TrainingSession.ended_at.is_not(None),
            TrainingSession.started_at >= cutoff,
        )
        .order_by(desc(TrainingSession.started_at))
        .limit(120)
    )
    sessions = res.scalars().all()
    chronological = list(reversed(sessions))

    total_sessions = len(sessions)
    total_seconds = sum(s.duration_seconds for s in sessions)
    total_trials = sum(s.total_trials for s in sessions)
    total_correct = sum(s.correct_trials for s in sessions)
    total_impulsive = sum(s.impulsive_errors for s in sessions)
    total_calm_breaks = sum(s.calm_breaks_used for s in sessions)
    total_rage_clicks = sum(s.rage_click_events for s in sessions)

    rt_sds = [s.rt_sd_ms for s in sessions if s.rt_sd_ms is not None]
    avg_rt_sd = round(sum(rt_sds) / len(rt_sds), 1) if rt_sds else None

    overall_acc = round((total_correct / total_trials) * 100, 1) if total_trials > 0 else 0.0
    overall_imp = round((total_impulsive / total_trials) * 100, 1) if total_trials > 0 else 0.0

    # Per-module breakdown
    grouped: dict[str, list[TrainingSession]] = defaultdict(list)
    for s in sessions:
        grouped[s.module].append(s)

    module_stats: list[ModuleStatOut] = []
    highest_stress_module = None
    highest_stress_count = 0
    for mod, items in grouped.items():
        m_trials = sum(x.total_trials for x in items)
        m_correct = sum(x.correct_trials for x in items)
        m_imp = sum(x.impulsive_errors for x in items)
        m_rts = [x.avg_rt_ms for x in items if x.avg_rt_ms is not None]
        m_sds = [x.rt_sd_ms for x in items if x.rt_sd_ms is not None]
        stress = sum(x.calm_breaks_used + x.rage_click_events for x in items)
        if stress > highest_stress_count:
            highest_stress_count = stress
            highest_stress_module = mod

        module_stats.append(
            ModuleStatOut(
                module=mod,
                sessions=len(items),
                accuracy_pct=round((m_correct / m_trials) * 100, 1) if m_trials > 0 else 0.0,
                avg_rt_ms=round(sum(m_rts) / len(m_rts), 1) if m_rts else None,
                rt_sd_ms=round(sum(m_sds) / len(m_sds), 1) if m_sds else None,
                impulsive_rate_pct=round((m_imp / m_trials) * 100, 1) if m_trials > 0 else 0.0,
            )
        )

    # Daily summaries (chronological)
    by_day: dict[str, list[TrainingSession]] = defaultdict(list)
    for s in chronological:
        day_key = s.started_at.strftime("%Y-%m-%d")
        by_day[day_key].append(s)

    daily_summaries: list[DailyProgressPoint] = []
    for day_key in sorted(by_day.keys()):
        day_items = by_day[day_key]
        d_trials = sum(x.total_trials for x in day_items)
        d_correct = sum(x.correct_trials for x in day_items)
        d_imp = sum(x.impulsive_errors for x in day_items)
        d_rts = [x.avg_rt_ms for x in day_items if x.avg_rt_ms is not None]
        d_sds = [x.rt_sd_ms for x in day_items if x.rt_sd_ms is not None]
        daily_summaries.append(
            DailyProgressPoint(
                date=day_key,
                label=day_key[5:],
                sessions=len(day_items),
                minutes=max(1, round(sum(x.duration_seconds for x in day_items) / 60)),
                total_trials=d_trials,
                accuracy_pct=round((d_correct / d_trials) * 100, 1) if d_trials > 0 else 100.0,
                impulsive_rate_pct=round((d_imp / d_trials) * 100, 1) if d_trials > 0 else 0.0,
                avg_rt_ms=round(sum(d_rts) / len(d_rts), 1) if d_rts else None,
                avg_rt_sd_ms=round(sum(d_sds) / len(d_sds), 1) if d_sds else None,
                calm_breaks=sum(x.calm_breaks_used for x in day_items),
                rage_clicks=sum(x.rage_click_events for x in day_items),
            )
        )

    # Mood-to-performance correlation
    by_mood: dict[str, list[TrainingSession]] = defaultdict(list)
    for s in sessions:
        mood_key = s.mood_before if s.mood_before in MOOD_LABELS else "unknown"
        by_mood[mood_key].append(s)

    mood_order = ["energetic", "calm", "tired", "frustrated", "unknown"]
    mood_correlations: list[MoodCorrelationOut] = []
    for mk in mood_order:
        items = by_mood.get(mk)
        if not items:
            continue
        m_trials = sum(x.total_trials for x in items)
        m_correct = sum(x.correct_trials for x in items)
        m_imp = sum(x.impulsive_errors for x in items)
        m_sds = [x.rt_sd_ms for x in items if x.rt_sd_ms is not None]
        mood_correlations.append(
            MoodCorrelationOut(
                mood=mk,
                label=MOOD_LABELS[mk],
                sessions=len(items),
                accuracy_pct=round((m_correct / m_trials) * 100, 1) if m_trials > 0 else 100.0,
                impulsive_rate_pct=round((m_imp / m_trials) * 100, 1) if m_trials > 0 else 0.0,
                avg_rt_sd_ms=round(sum(m_sds) / len(m_sds), 1) if m_sds else None,
                stress_events=sum(x.calm_breaks_used + x.rage_click_events for x in items),
            )
        )

    # Progress deltas: early half vs recent half of chronological sessions
    if len(chronological) >= 4:
        mid = len(chronological) // 2
        early = chronological[:mid]
        recent = chronological[mid:]
        e_trials = sum(x.total_trials for x in early)
        r_trials = sum(x.total_trials for x in recent)
        e_acc = (sum(x.correct_trials for x in early) / e_trials * 100) if e_trials > 0 else 0.0
        r_acc = (sum(x.correct_trials for x in recent) / r_trials * 100) if r_trials > 0 else 0.0
        e_imp = (sum(x.impulsive_errors for x in early) / e_trials * 100) if e_trials > 0 else 0.0
        r_imp = (sum(x.impulsive_errors for x in recent) / r_trials * 100) if r_trials > 0 else 0.0
        e_sds = [x.rt_sd_ms for x in early if x.rt_sd_ms is not None]
        r_sds = [x.rt_sd_ms for x in recent if x.rt_sd_ms is not None]

        acc_delta = round(r_acc - e_acc, 1)
        imp_delta = round(r_imp - e_imp, 1)
        sd_delta = (
            round((sum(r_sds) / len(r_sds)) - (sum(e_sds) / len(e_sds)), 1)
            if e_sds and r_sds
            else None
        )

        parts: list[str] = []
        if acc_delta >= 2:
            parts.append(f"正确率较前期提升 {acc_delta:+.1f}%")
        elif acc_delta <= -2:
            parts.append(f"正确率较前期回落 {acc_delta:.1f}%（可能难度已自动升档或近期疲劳）")
        else:
            parts.append("正确率保持平稳")

        if imp_delta <= -2:
            parts.append(f"冲动误触率下降 {abs(imp_delta):.1f}%")
        elif imp_delta >= 2:
            parts.append(f"冲动误触率上升 {imp_delta:+.1f}%")

        if sd_delta is not None and sd_delta <= -15:
            parts.append(f"注意力波动 RT-SD 改善 {abs(sd_delta):.0f}ms")

        progress_deltas = ProgressDeltasOut(
            comparable=True,
            accuracy_delta_pct=acc_delta,
            impulsive_delta_pct=imp_delta,
            rt_sd_delta_ms=sd_delta,
            summary="；".join(parts) + "。",
        )
    else:
        progress_deltas = ProgressDeltasOut(
            comparable=False,
            summary="累计完成 4 轮以上训练后，将自动展示前后阶段进展对比。",
        )

    if total_sessions == 0:
        insight = "暂无完整训练记录。建议陪孩子先完成 1 次 10–15 分钟的轻松热身。"
    elif highest_stress_module:
        insight = (
            f"情绪波动主要集中在「{MOD_LABELS.get(highest_stress_module, highest_stress_module)}」"
            f"（累计触发冷静/躁动事件 {highest_stress_count} 次）。"
            "建议在日常写作业遇到同类题型时，提前口头约定“觉得难就先停 30 秒”，并多肯定孩子主动暂停的行为。"
        )
    elif overall_imp > 15:
        insight = (
            f"当前冲动误触率为 {overall_imp}%，说明大脑容易抢跑。建议未来一周重点多练「刹车舱」和「审题舱」，强化“先看清再出手”的停顿习惯。"
        )
    else:
        insight = "近期情绪耐受度良好，未出现明显躁动崩溃信号。可维持每天 12–15 分钟的短时高频节奏，稳步巩固前额叶控制力。"

    trends = [
        SessionTrendPoint(
            session_id=s.id,
            date=s.started_at.strftime("%m-%d %H:%M"),
            iso_date=s.started_at.strftime("%Y-%m-%d"),
            module=s.module,
            difficulty=s.final_difficulty,
            total_trials=s.total_trials,
            correct_trials=s.correct_trials,
            duration_seconds=s.duration_seconds,
            mood_before=s.mood_before,
            accuracy_pct=_session_accuracy(s),
            impulsive_rate_pct=_session_impulsive_rate(s),
            avg_rt_ms=s.avg_rt_ms,
            rt_sd_ms=s.rt_sd_ms,
            impulsive_errors=s.impulsive_errors,
            calm_breaks_used=s.calm_breaks_used,
            rage_click_events=s.rage_click_events,
        )
        for s in chronological[-60:]
    ]

    return {
        "window_days": window_days,
        "total_sessions": total_sessions,
        "total_minutes": round(total_seconds / 60),
        "overall_accuracy_pct": overall_acc,
        "overall_impulsive_rate_pct": overall_imp,
        "avg_rt_sd_ms": avg_rt_sd,
        "total_calm_breaks": total_calm_breaks,
        "total_rage_clicks": total_rage_clicks,
        "emotion_trigger_insight": insight,
        "module_stats": module_stats,
        "recent_trends": trends,
        "daily_summaries": daily_summaries,
        "mood_correlations": mood_correlations,
        "progress_deltas": progress_deltas,
    }


@router.get("/dashboard/{profile_id}", response_model=ParentDashboardOut)
async def get_parent_dashboard(
    profile_id: int,
    days: int = Query(default=30, ge=7, le=180),
    _: None = Depends(verify_parent_pin_header),
    db: AsyncSession = Depends(get_db),
):
    profile = await db.get(ChildProfile, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="孩子档案不存在")

    analytics = await compute_parent_analytics(db, profile, window_days=days)
    return ParentDashboardOut(
        profile=await _build_profile_out(db, profile),
        **analytics,
    )


@router.post("/reading-questions", response_model=ReadingQuestionOut, status_code=201)
async def create_custom_reading_question(
    payload: ReadingQuestionCreate,
    _: None = Depends(verify_parent_pin_header),
    db: AsyncSession = Depends(get_db),
):
    if payload.correct_option_index >= len(payload.options):
        raise HTTPException(status_code=400, detail="正确选项索引超出范围")
    if not any(s.is_trap for s in payload.segments):
        raise HTTPException(status_code=400, detail="请至少标记 1 个审题陷阱词")

    q = ReadingQuestion(
        age_group=payload.age_group,
        subject=payload.subject,
        difficulty=payload.difficulty,
        segments_json=json.dumps([s.model_dump() for s in payload.segments], ensure_ascii=False),
        options_json=json.dumps(payload.options, ensure_ascii=False),
        correct_option_index=payload.correct_option_index,
        explanation=payload.explanation,
        lock_seconds=payload.lock_seconds,
        is_custom=True,
    )
    db.add(q)
    await db.commit()
    await db.refresh(q)
    return ReadingQuestionOut(
        id=q.id,
        age_group=q.age_group,
        subject=q.subject,
        difficulty=q.difficulty,
        segments=[ReadingSegment(**s) for s in json.loads(q.segments_json)],
        options=json.loads(q.options_json),
        correct_option_index=q.correct_option_index,
        explanation=q.explanation,
        lock_seconds=q.lock_seconds,
        is_custom=q.is_custom,
    )
