from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adaptive import update_sm2_schedule
from app.database import get_db
from app.models import ChildProfile, RecitationItem
from app.schemas import RecitationItemCreate, RecitationItemOut, RecitationReviewRequest

router = APIRouter(prefix="/api/recitation", tags=["recitation"])


def _to_out(item: RecitationItem) -> RecitationItemOut:
    now = datetime.now(timezone.utc)
    nr = item.next_review_at
    if nr.tzinfo is None:
        nr = nr.replace(tzinfo=timezone.utc)
    return RecitationItemOut(
        id=item.id,
        profile_id=item.profile_id,
        title=item.title,
        subject=item.subject,
        age_group=item.age_group,
        content=item.content,
        mastery_stage=item.mastery_stage,
        repetitions=item.repetitions,
        interval_days=item.interval_days,
        next_review_at=nr,
        due_now=nr <= now,
    )


@router.get("", response_model=list[RecitationItemOut])
async def list_recitations(
    profile_id: Optional[int] = Query(default=None),
    age_group: Optional[str] = Query(default=None, pattern="^(junior|senior)$"),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(RecitationItem)
    if profile_id is not None:
        stmt = stmt.where(
            or_(RecitationItem.profile_id == profile_id, RecitationItem.profile_id.is_(None))
        )
    if age_group is not None:
        stmt = stmt.where(
            or_(RecitationItem.profile_id == profile_id, RecitationItem.age_group == age_group)
        )
    stmt = stmt.order_by(RecitationItem.next_review_at.asc(), RecitationItem.id.desc())
    res = await db.execute(stmt)
    return [_to_out(item) for item in res.scalars().all()]


@router.post("", response_model=RecitationItemOut, status_code=201)
async def create_recitation(payload: RecitationItemCreate, db: AsyncSession = Depends(get_db)):
    item = RecitationItem(
        profile_id=payload.profile_id,
        title=payload.title.strip(),
        subject=payload.subject.strip(),
        age_group=payload.age_group,
        content=payload.content.strip(),
        mastery_stage=0,
        next_review_at=datetime.now(timezone.utc),
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)
    return _to_out(item)


@router.post("/{item_id}/review", response_model=RecitationItemOut)
async def review_recitation(
    item_id: int,
    payload: RecitationReviewRequest,
    profile_id: Optional[int] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    item = await db.get(RecitationItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="背诵条目不存在")

    reps, interval, ef, next_dt = update_sm2_schedule(
        item.repetitions, item.interval_days, item.ease_factor, payload.quality
    )
    item.repetitions = reps
    item.interval_days = interval
    item.ease_factor = ef
    item.next_review_at = next_dt
    item.mastery_stage = max(item.mastery_stage, payload.stage_completed)

    if profile_id is not None:
        profile = await db.get(ChildProfile, profile_id)
        if profile:
            profile.focus_points += 15 if payload.quality >= 2 else 8

    await db.commit()
    await db.refresh(item)
    return _to_out(item)


@router.delete("/{item_id}", status_code=204)
async def delete_recitation(item_id: int, db: AsyncSession = Depends(get_db)):
    item = await db.get(RecitationItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="背诵条目不存在")
    await db.delete(item)
    await db.commit()
