import json
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import (
    ChildProfile,
    DailyPlan,
    DailyPlanCheckin,
    DailyPlanStep,
    RecitationItem,
    TrainingSession,
)
from app.plan_science import (
    MODULE_DEFAULTS,
    PHASE_LABELS,
    build_mood_recommendation,
    build_scientific_presets,
    evaluate_plan_science,
    get_age_group,
    get_preset_by_key,
)
from app.schemas import (
    DailyPlanApplyPresetRequest,
    DailyPlanOut,
    DailyPlanStepOut,
    DailyPlanStepStatusRequest,
    DailyPlanUpdateRequest,
    PlanMoodAdvice,
    PlanPresetOut,
    PlanPresetStepOut,
    PlanScienceEvaluation,
)

router = APIRouter(prefix="/api/plans", tags=["plans"])


def _resolve_plan_date(plan_date: Optional[str]) -> str:
    if plan_date:
        try:
            date.fromisoformat(plan_date)
            return plan_date
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="无效的日期格式，需为 YYYY-MM-DD") from exc
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _parse_active_days(raw: str) -> list[int]:
    try:
        parsed = json.loads(raw)
        days = sorted({int(d) for d in parsed if 1 <= int(d) <= 7})
        return days or [1, 2, 3, 4, 5, 6, 7]
    except Exception:
        return [1, 2, 3, 4, 5, 6, 7]


async def ensure_daily_plan(db: AsyncSession, profile: ChildProfile) -> DailyPlan:
    """Load existing plan for profile, or create the age-calibrated scientific default."""
    res = await db.execute(
        select(DailyPlan)
        .options(selectinload(DailyPlan.steps))
        .where(DailyPlan.profile_id == profile.id)
    )
    plan = res.scalar_one_or_none()
    if plan:
        return plan

    preset = get_preset_by_key(profile.age, "balanced")
    assert preset is not None

    plan = DailyPlan(
        profile_id=profile.id,
        title=preset["name"],
        preset_key=preset["key"],
        preferred_time=preset["recommended_time"],
        active_days_json=json.dumps(preset["active_days"]),
        science_note=preset["science_basis"],
        is_customized=False,
    )
    for idx, step in enumerate(preset["steps"]):
        plan.steps.append(
            DailyPlanStep(
                step_order=idx,
                module=step["module"],
                phase=step["phase"],
                title=step["title"],
                target_minutes=step["target_minutes"],
                target_trials=step["target_trials"],
                note=step["note"],
                enabled=True,
            )
        )

    total_mins = sum(s["target_minutes"] for s in preset["steps"])
    profile.daily_goal_minutes = max(5, min(60, total_mins))

    db.add(plan)
    await db.commit()

    res = await db.execute(
        select(DailyPlan)
        .options(selectinload(DailyPlan.steps))
        .where(DailyPlan.profile_id == profile.id)
    )
    return res.scalar_one()


async def record_plan_step_completion(
    db: AsyncSession,
    profile_id: int,
    module: str,
    session_id: int,
    plan_step_id: Optional[int] = None,
    plan_date: Optional[str] = None,
) -> None:
    """Mark matching daily plan step completed when a training session finishes."""
    profile = await db.get(ChildProfile, profile_id)
    if not profile:
        return

    plan = await ensure_daily_plan(db, profile)
    target_date = _resolve_plan_date(plan_date)

    steps = sorted(plan.steps, key=lambda s: s.step_order)
    step_ids = [s.id for s in steps]
    if not step_ids:
        return

    checkins_res = await db.execute(
        select(DailyPlanCheckin).where(
            DailyPlanCheckin.profile_id == profile_id,
            DailyPlanCheckin.plan_date == target_date,
            DailyPlanCheckin.step_id.in_(step_ids),
        )
    )
    checkins_by_step = {c.step_id: c for c in checkins_res.scalars().all()}

    target_step: Optional[DailyPlanStep] = None
    if plan_step_id is not None:
        for s in steps:
            if s.id == plan_step_id:
                target_step = s
                break

    if target_step is None:
        # Auto-match first enabled step of the same module that isn't already completed today
        for s in steps:
            if not s.enabled or s.module != module:
                continue
            existing = checkins_by_step.get(s.id)
            if not existing or existing.status != "completed":
                target_step = s
                break

    if target_step is None:
        return

    existing = checkins_by_step.get(target_step.id)
    now = datetime.now(timezone.utc)
    if existing:
        existing.status = "completed"
        existing.session_id = session_id
        existing.completed_at = now
    else:
        db.add(
            DailyPlanCheckin(
                profile_id=profile_id,
                step_id=target_step.id,
                plan_date=target_date,
                status="completed",
                session_id=session_id,
                completed_at=now,
            )
        )


async def _compute_streak_days(
    db: AsyncSession,
    profile_id: int,
    active_days: list[int],
    ref_date_str: str,
) -> int:
    """Count consecutive scheduled days with at least 1 completed plan step."""
    res = await db.execute(
        select(DailyPlanCheckin.plan_date)
        .where(
            DailyPlanCheckin.profile_id == profile_id,
            DailyPlanCheckin.status == "completed",
        )
        .distinct()
    )
    completed_dates = {row[0] for row in res.all()}
    if not completed_dates:
        return 0

    ref_date = date.fromisoformat(ref_date_str)
    streak = 0
    cursor = ref_date

    # If today hasn't been completed yet, still allow counting streak ending yesterday
    if cursor.isoformat() not in completed_dates:
        cursor -= timedelta(days=1)

    for _ in range(90):
        iso = cursor.isoformat()
        if iso in completed_dates:
            streak += 1
        elif cursor.isoweekday() in active_days:
            break
        cursor -= timedelta(days=1)

    return streak


async def _build_daily_plan_out(
    db: AsyncSession,
    profile: ChildProfile,
    plan: DailyPlan,
    plan_date: str,
) -> DailyPlanOut:
    steps = sorted(plan.steps, key=lambda s: s.step_order)
    step_ids = [s.id for s in steps]
    active_days = _parse_active_days(plan.active_days_json)

    checkins_by_step: dict[int, DailyPlanCheckin] = {}
    sessions_by_id: dict[int, TrainingSession] = {}

    if step_ids:
        c_res = await db.execute(
            select(DailyPlanCheckin).where(
                DailyPlanCheckin.profile_id == profile.id,
                DailyPlanCheckin.plan_date == plan_date,
                DailyPlanCheckin.step_id.in_(step_ids),
            )
        )
        for c in c_res.scalars().all():
            checkins_by_step[c.step_id] = c

        session_ids = [c.session_id for c in checkins_by_step.values() if c.session_id is not None]
        if session_ids:
            s_res = await db.execute(
                select(TrainingSession).where(TrainingSession.id.in_(session_ids))
            )
            sessions_by_id = {s.id: s for s in s_res.scalars().all()}

    # Count due recitation items for contextual badge
    now = datetime.now(timezone.utc)
    age_group = get_age_group(profile.age)
    rec_res = await db.execute(
        select(RecitationItem).where(
            or_(RecitationItem.profile_id == profile.id, RecitationItem.profile_id.is_(None)),
            or_(RecitationItem.profile_id == profile.id, RecitationItem.age_group == age_group),
        )
    )
    due_recitations = 0
    for item in rec_res.scalars().all():
        nr = item.next_review_at
        if nr.tzinfo is None:
            nr = nr.replace(tzinfo=timezone.utc)
        if nr <= now:
            due_recitations += 1

    steps_out: list[DailyPlanStepOut] = []
    enabled_steps = [s for s in steps if s.enabled]
    total_planned_minutes = sum(s.target_minutes for s in enabled_steps)
    completed_minutes = 0
    completed_steps = 0
    effective_total_steps = 0

    for s in steps:
        c = checkins_by_step.get(s.id)
        status = c.status if c else "pending"
        acc_pct: Optional[float] = None
        if c and c.session_id and c.session_id in sessions_by_id:
            sess = sessions_by_id[c.session_id]
            acc_pct = (
                round((sess.correct_trials / sess.total_trials) * 100, 1)
                if sess.total_trials > 0
                else 100.0
            )

        if s.enabled:
            if status != "skipped":
                effective_total_steps += 1
            if status == "completed":
                completed_steps += 1
                completed_minutes += s.target_minutes

        mod_info = MODULE_DEFAULTS.get(s.module, {})
        steps_out.append(
            DailyPlanStepOut(
                id=s.id,
                step_order=s.step_order,
                module=s.module,
                phase=s.phase,
                phase_label=PHASE_LABELS.get(s.phase, "自定义强化"),
                title=s.title,
                target_minutes=s.target_minutes,
                target_trials=s.target_trials,
                unit=mod_info.get("unit", "题"),
                note=s.note,
                enabled=s.enabled,
                today_status=status,
                completed_session_id=c.session_id if c else None,
                completed_accuracy_pct=acc_pct,
                completed_at=c.completed_at if c else None,
            )
        )

    completion_pct = (
        round((completed_steps / effective_total_steps) * 100)
        if effective_total_steps > 0
        else (100 if enabled_steps else 0)
    )

    ref_weekday = date.fromisoformat(plan_date).isoweekday()
    is_rest_day = ref_weekday not in active_days
    streak_days = await _compute_streak_days(db, profile.id, active_days, plan_date)

    science_eval_dict = evaluate_plan_science(
        profile.age,
        [
            {
                "module": s.module,
                "target_minutes": s.target_minutes,
                "enabled": s.enabled,
            }
            for s in steps
        ],
    )
    mood_advice_dict = build_mood_recommendation(profile.current_mood, total_planned_minutes)

    return DailyPlanOut(
        id=plan.id,
        profile_id=plan.profile_id,
        title=plan.title,
        preset_key=plan.preset_key,
        preferred_time=plan.preferred_time,
        active_days=active_days,
        science_note=plan.science_note,
        is_customized=plan.is_customized,
        plan_date=plan_date,
        is_rest_day=is_rest_day,
        streak_days=streak_days,
        total_planned_minutes=total_planned_minutes,
        completed_minutes=completed_minutes,
        completed_steps=completed_steps,
        total_enabled_steps=effective_total_steps,
        completion_pct=completion_pct,
        due_recitations_count=due_recitations,
        mood_advice=PlanMoodAdvice(**mood_advice_dict),
        science_evaluation=PlanScienceEvaluation(**science_eval_dict),
        steps=steps_out,
    )


@router.get("/presets", response_model=list[PlanPresetOut])
async def list_plan_presets(age: int = Query(default=10, ge=7, le=16)):
    presets = build_scientific_presets(age)
    out: list[PlanPresetOut] = []
    for p in presets:
        total_min = sum(s["target_minutes"] for s in p["steps"])
        out.append(
            PlanPresetOut(
                key=p["key"],
                name=p["name"],
                badge=p["badge"],
                summary=p["summary"],
                science_basis=p["science_basis"],
                recommended_time=p["recommended_time"],
                active_days=p["active_days"],
                total_minutes=total_min,
                steps=[PlanPresetStepOut(**s) for s in p["steps"]],
            )
        )
    return out


@router.get("/{profile_id}", response_model=DailyPlanOut)
async def get_daily_plan(
    profile_id: int,
    plan_date: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    profile = await db.get(ChildProfile, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="孩子档案不存在")

    resolved_date = _resolve_plan_date(plan_date)
    plan = await ensure_daily_plan(db, profile)
    return await _build_daily_plan_out(db, profile, plan, resolved_date)


@router.put("/{profile_id}", response_model=DailyPlanOut)
async def update_daily_plan(
    profile_id: int,
    payload: DailyPlanUpdateRequest,
    plan_date: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    profile = await db.get(ChildProfile, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="孩子档案不存在")

    valid_days = sorted({d for d in payload.active_days if 1 <= d <= 7})
    if not valid_days:
        raise HTTPException(status_code=400, detail="请至少选择 1 个训练日（周一至周日）")
    if not any(s.enabled for s in payload.steps):
        raise HTTPException(status_code=400, detail="请至少保留 1 项启用的训练步骤")

    resolved_date = _resolve_plan_date(plan_date)
    plan = await ensure_daily_plan(db, profile)

    plan.title = payload.title.strip()
    plan.preset_key = payload.preset_key.strip() or "custom"
    plan.preferred_time = payload.preferred_time.strip() or "放学后 17:30"
    plan.active_days_json = json.dumps(valid_days)
    plan.science_note = payload.science_note.strip()
    plan.is_customized = True
    plan.updated_at = datetime.now(timezone.utc)

    # Preserve existing step IDs when matched so today's check-ins stay intact
    existing_by_id = {s.id: s for s in plan.steps}
    retained_ids: set[int] = set()
    new_steps_list: list[DailyPlanStep] = []

    for idx, step_in in enumerate(payload.steps):
        if step_in.id is not None and step_in.id in existing_by_id:
            st = existing_by_id[step_in.id]
            st.step_order = idx
            st.module = step_in.module
            st.phase = step_in.phase
            st.title = step_in.title.strip()
            st.target_minutes = step_in.target_minutes
            st.target_trials = step_in.target_trials
            st.note = step_in.note.strip()
            st.enabled = step_in.enabled
            retained_ids.add(st.id)
            new_steps_list.append(st)
        else:
            st = DailyPlanStep(
                plan_id=plan.id,
                step_order=idx,
                module=step_in.module,
                phase=step_in.phase,
                title=step_in.title.strip(),
                target_minutes=step_in.target_minutes,
                target_trials=step_in.target_trials,
                note=step_in.note.strip(),
                enabled=step_in.enabled,
            )
            new_steps_list.append(st)

    for old_step in list(plan.steps):
        if old_step.id not in retained_ids:
            await db.delete(old_step)

    plan.steps = new_steps_list

    # Sync profile daily_goal_minutes to sum of enabled steps
    enabled_minutes = sum(s.target_minutes for s in payload.steps if s.enabled)
    profile.daily_goal_minutes = max(5, min(60, enabled_minutes))

    await db.commit()

    res = await db.execute(
        select(DailyPlan)
        .options(selectinload(DailyPlan.steps))
        .where(DailyPlan.profile_id == profile.id)
    )
    refreshed_plan = res.scalar_one()
    return await _build_daily_plan_out(db, profile, refreshed_plan, resolved_date)


@router.post("/{profile_id}/apply-preset", response_model=DailyPlanOut)
async def apply_plan_preset(
    profile_id: int,
    payload: DailyPlanApplyPresetRequest,
    plan_date: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    profile = await db.get(ChildProfile, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="孩子档案不存在")

    preset = get_preset_by_key(profile.age, payload.preset_key)
    if not preset:
        raise HTTPException(status_code=404, detail="未找到对应的科学计划模板")

    resolved_date = _resolve_plan_date(plan_date)
    plan = await ensure_daily_plan(db, profile)

    for old_step in list(plan.steps):
        await db.delete(old_step)
    await db.flush()

    plan.title = preset["name"]
    plan.preset_key = preset["key"]
    plan.preferred_time = preset["recommended_time"]
    plan.active_days_json = json.dumps(preset["active_days"])
    plan.science_note = preset["science_basis"]
    plan.is_customized = False
    plan.updated_at = datetime.now(timezone.utc)
    plan.steps = [
        DailyPlanStep(
            plan_id=plan.id,
            step_order=idx,
            module=s["module"],
            phase=s["phase"],
            title=s["title"],
            target_minutes=s["target_minutes"],
            target_trials=s["target_trials"],
            note=s["note"],
            enabled=True,
        )
        for idx, s in enumerate(preset["steps"])
    ]

    total_mins = sum(s["target_minutes"] for s in preset["steps"])
    profile.daily_goal_minutes = max(5, min(60, total_mins))

    await db.commit()

    res = await db.execute(
        select(DailyPlan)
        .options(selectinload(DailyPlan.steps))
        .where(DailyPlan.profile_id == profile.id)
    )
    refreshed_plan = res.scalar_one()
    return await _build_daily_plan_out(db, profile, refreshed_plan, resolved_date)


@router.post("/{profile_id}/steps/{step_id}/status", response_model=DailyPlanOut)
async def update_step_status(
    profile_id: int,
    step_id: int,
    payload: DailyPlanStepStatusRequest,
    db: AsyncSession = Depends(get_db),
):
    profile = await db.get(ChildProfile, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="孩子档案不存在")

    resolved_date = _resolve_plan_date(payload.plan_date)
    plan = await ensure_daily_plan(db, profile)

    step = next((s for s in plan.steps if s.id == step_id), None)
    if not step:
        raise HTTPException(status_code=404, detail="计划步骤不存在")

    existing_res = await db.execute(
        select(DailyPlanCheckin).where(
            DailyPlanCheckin.profile_id == profile.id,
            DailyPlanCheckin.step_id == step_id,
            DailyPlanCheckin.plan_date == resolved_date,
        )
    )
    existing = existing_res.scalar_one_or_none()

    if payload.status == "pending":
        if existing:
            await db.delete(existing)
    else:
        now = datetime.now(timezone.utc)
        if existing:
            existing.status = payload.status
            if payload.session_id is not None:
                existing.session_id = payload.session_id
            existing.completed_at = now
        else:
            db.add(
                DailyPlanCheckin(
                    profile_id=profile.id,
                    step_id=step_id,
                    plan_date=resolved_date,
                    status=payload.status,
                    session_id=payload.session_id,
                    completed_at=now,
                )
            )

    await db.commit()
    return await _build_daily_plan_out(db, profile, plan, resolved_date)
