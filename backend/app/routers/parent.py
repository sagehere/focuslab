import json
from collections import defaultdict

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models import ChildProfile, ReadingQuestion, TrainingSession
from app.routers.profiles import _build_profile_out
from app.schemas import (
    ModuleStatOut,
    ParentDashboardOut,
    ParentPinVerifyRequest,
    ReadingQuestionCreate,
    ReadingQuestionOut,
    ReadingSegment,
    SessionTrendPoint,
)

router = APIRouter(prefix="/api/parent", tags=["parent"])


def verify_parent_pin_header(x_parent_pin: str = Header(default="")):
    if x_parent_pin != settings.parent_pin:
        raise HTTPException(status_code=401, detail="家长 PIN 码不正确")


@router.post("/verify-pin")
async def verify_pin(payload: ParentPinVerifyRequest):
    if payload.pin != settings.parent_pin:
        raise HTTPException(status_code=401, detail="PIN 码错误，请重试（默认 1234）")
    return {"verified": True}


@router.get("/dashboard/{profile_id}", response_model=ParentDashboardOut)
async def get_parent_dashboard(
    profile_id: int,
    _: None = Depends(verify_parent_pin_header),
    db: AsyncSession = Depends(get_db),
):
    profile = await db.get(ChildProfile, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="孩子档案不存在")

    res = await db.execute(
        select(TrainingSession)
        .where(
            TrainingSession.profile_id == profile_id,
            TrainingSession.ended_at.is_not(None),
        )
        .order_by(desc(TrainingSession.started_at))
        .limit(50)
    )
    sessions = res.scalars().all()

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

    mod_labels = {
        "brake": "刹车舱（冲动抑制）",
        "reading": "审题舱（关键词抓取）",
        "math_switch": "稳算舱（符号切换）",
        "recitation": "记忆舱（阶梯背诵）",
    }

    if total_sessions == 0:
        insight = "暂无完整训练记录。建议陪孩子先完成 1 次 10–15 分钟的轻松热身。"
    elif highest_stress_module:
        insight = (
            f"情绪波动主要集中在「{mod_labels.get(highest_stress_module, highest_stress_module)}」"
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
            date=s.started_at.strftime("%m-%d %H:%M"),
            module=s.module,
            accuracy_pct=round((s.correct_trials / s.total_trials) * 100, 1)
            if s.total_trials > 0
            else 100.0,
            avg_rt_ms=s.avg_rt_ms,
            rt_sd_ms=s.rt_sd_ms,
            impulsive_errors=s.impulsive_errors,
            calm_breaks_used=s.calm_breaks_used,
            rage_click_events=s.rage_click_events,
        )
        for s in reversed(sessions[:15])
    ]

    return ParentDashboardOut(
        profile=await _build_profile_out(db, profile),
        total_sessions=total_sessions,
        total_minutes=round(total_seconds / 60),
        overall_accuracy_pct=overall_acc,
        overall_impulsive_rate_pct=overall_imp,
        avg_rt_sd_ms=avg_rt_sd,
        total_calm_breaks=total_calm_breaks,
        total_rage_clicks=total_rage_clicks,
        emotion_trigger_insight=insight,
        module_stats=module_stats,
        recent_trends=trends,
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
