from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import ChildProfile, TrainingSession
from app.schemas import MoodCheckInRequest, ProfileCreate, ProfileOut

router = APIRouter(prefix="/api/profiles", tags=["profiles"])


async def _build_profile_out(db: AsyncSession, profile: ChildProfile) -> ProfileOut:
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    res = await db.execute(
        select(TrainingSession).where(
            TrainingSession.profile_id == profile.id,
            TrainingSession.ended_at.is_not(None),
        )
    )
    sessions = res.scalars().all()
    today_seconds = 0
    today_count = 0
    for s in sessions:
        ts = s.started_at
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        if ts >= today_start:
            today_seconds += s.duration_seconds
            today_count += 1

    return ProfileOut(
        id=profile.id,
        name=profile.name,
        age=profile.age,
        theme_mode=profile.theme_mode,
        daily_goal_minutes=profile.daily_goal_minutes,
        calm_badges=profile.calm_badges,
        focus_points=profile.focus_points,
        current_mood=profile.current_mood,
        mood_updated_at=profile.mood_updated_at,
        today_minutes=round(today_seconds / 60),
        today_sessions=today_count,
    )


@router.get("", response_model=list[ProfileOut])
async def list_profiles(db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(ChildProfile).order_by(ChildProfile.id.asc()))
    profiles = res.scalars().all()
    return [await _build_profile_out(db, p) for p in profiles]


@router.post("", response_model=ProfileOut, status_code=201)
async def create_profile(payload: ProfileCreate, db: AsyncSession = Depends(get_db)):
    theme_mode = "explorer" if payload.age <= 10 else "lab"
    profile = ChildProfile(
        name=payload.name.strip(),
        age=payload.age,
        theme_mode=theme_mode,
        daily_goal_minutes=payload.daily_goal_minutes,
    )
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    from app.routers.plans import ensure_daily_plan

    await ensure_daily_plan(db, profile)
    await db.refresh(profile)
    return await _build_profile_out(db, profile)


@router.post("/{profile_id}/mood", response_model=ProfileOut)
async def checkin_mood(
    profile_id: int,
    payload: MoodCheckInRequest,
    db: AsyncSession = Depends(get_db),
):
    profile = await db.get(ChildProfile, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="孩子档案不存在")

    profile.current_mood = payload.mood
    profile.mood_updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(profile)
    return await _build_profile_out(db, profile)
