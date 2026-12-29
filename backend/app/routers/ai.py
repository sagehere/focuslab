import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.ai_prompts import (
    AI_PROVIDER_PRESETS,
    ANALYSIS_PROMPT_VERSION,
    MODULE_TEMPLATES,
    PROMPT_VERSION,
    build_analysis_messages,
    build_generation_messages,
)
from app.ai_service import (
    AIServiceError,
    build_analysis_metrics_snapshot,
    build_learner_diagnostic_context,
    call_openai_compatible_chat,
    extract_json_payload,
    get_effective_ai_config,
    mask_api_key,
    publish_exercise_item,
    recompute_batch_status,
    test_openai_compatible_connection,
    validate_and_normalize_analysis,
    validate_and_normalize_item,
)
from app.database import get_db
from app.models import (
    AIGeneratedExercise,
    AIGenerationBatch,
    AILearnerAnalysis,
    AIServiceConfig,
    ChildProfile,
    ReadingQuestion,
    RecitationItem,
)
from app.plan_science import evaluate_plan_science
from app.routers.parent import verify_parent_pin_header
from app.schemas import (
    AIAnalysisPromptPreviewResponse,
    AIAnalysisRequest,
    AIConnectionTestRequest,
    AIConnectionTestResponse,
    AIGeneratedExerciseOut,
    AIGeneratedExerciseStatusRequest,
    AIGeneratedExerciseUpdate,
    AIGenerateRequest,
    AIGenerationBatchOut,
    AILearnerAnalysisOut,
    AILearnerAnalysisPayload,
    AIModuleTemplateOut,
    AIPromptPreviewResponse,
    AIProviderPresetOut,
    AIPublishRequest,
    AIPublishResponse,
    AIServiceConfigOut,
    AIServiceConfigUpdate,
    PlanScienceEvaluation,
)

router = APIRouter(prefix="/api/ai", tags=["ai"])


def _serialize_exercise(item: AIGeneratedExercise) -> AIGeneratedExerciseOut:
    return AIGeneratedExerciseOut(
        id=item.id,
        batch_id=item.batch_id,
        profile_id=item.profile_id,
        module=item.module,
        age_group=item.age_group,
        subject=item.subject,
        difficulty=item.difficulty,
        title=item.title,
        tags=json.loads(item.tags_json or "[]"),
        payload=json.loads(item.payload_json or "{}"),
        validation_notes=json.loads(item.validation_notes_json or "[]"),
        status=item.status,
        published_target_type=item.published_target_type,
        published_target_id=item.published_target_id,
        created_at=item.created_at,
        published_at=item.published_at,
    )


def _serialize_batch(batch: AIGenerationBatch) -> AIGenerationBatchOut:
    items = batch.items or []
    return AIGenerationBatchOut(
        id=batch.id,
        profile_id=batch.profile_id,
        module=batch.module,
        age_group=batch.age_group,
        subject=batch.subject,
        topic=batch.topic,
        difficulty=batch.difficulty,
        requested_count=batch.requested_count,
        generated_count=batch.generated_count,
        provider_model=batch.provider_model,
        prompt_version=batch.prompt_version,
        diagnostic_context=json.loads(batch.diagnostic_context_json)
        if batch.diagnostic_context_json
        else None,
        user_instruction=batch.user_instruction,
        status=batch.status,
        error_message=batch.error_message,
        latency_ms=batch.latency_ms,
        prompt_tokens=batch.prompt_tokens,
        completion_tokens=batch.completion_tokens,
        created_at=batch.created_at,
        draft_count=sum(1 for i in items if i.status == "draft"),
        published_count=sum(1 for i in items if i.status == "published"),
        rejected_count=sum(1 for i in items if i.status == "rejected"),
        items=[_serialize_exercise(i) for i in items],
    )


async def _resolve_age_group(
    db: AsyncSession, profile_id: Optional[int], requested_age_group: Optional[str]
) -> str:
    if requested_age_group in ("junior", "senior"):
        return requested_age_group
    if profile_id is not None:
        profile = await db.get(ChildProfile, profile_id)
        if profile:
            return "junior" if profile.age <= 10 else "senior"
    return "junior"


def _build_config_out(cfg: dict) -> AIServiceConfigOut:
    key = cfg["api_key"] or ""
    return AIServiceConfigOut(
        enabled=cfg["enabled"],
        provider_name=cfg["provider_name"],
        base_url=cfg["base_url"],
        model=cfg["model"],
        temperature=cfg["temperature"],
        timeout_seconds=cfg["timeout_seconds"],
        max_tokens=cfg["max_tokens"],
        has_api_key=bool(key),
        api_key_masked=mask_api_key(key),
        source=cfg["source"],
        is_ready=cfg["is_ready"],
        updated_at=cfg["updated_at"],
        presets=[AIProviderPresetOut(**p) for p in AI_PROVIDER_PRESETS],
    )


@router.get("/config", response_model=AIServiceConfigOut)
async def get_ai_config(
    _: None = Depends(verify_parent_pin_header),
    db: AsyncSession = Depends(get_db),
):
    cfg = await get_effective_ai_config(db)
    return _build_config_out(cfg)


@router.put("/config", response_model=AIServiceConfigOut)
async def update_ai_config(
    payload: AIServiceConfigUpdate,
    _: None = Depends(verify_parent_pin_header),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(AIServiceConfig).order_by(AIServiceConfig.id.asc()).limit(1))
    row = res.scalar_one_or_none()
    effective_prev = await get_effective_ai_config(db)

    if payload.clear_api_key:
        final_key = ""
    elif payload.api_key is not None and payload.api_key.strip() != "":
        final_key = payload.api_key.strip()
    else:
        final_key = effective_prev["api_key"]

    now = datetime.now(timezone.utc)
    if row is None:
        row = AIServiceConfig(
            provider_name=payload.provider_name.strip(),
            base_url=payload.base_url.strip(),
            api_key=final_key,
            model=payload.model.strip(),
            temperature=payload.temperature,
            timeout_seconds=payload.timeout_seconds,
            max_tokens=payload.max_tokens,
            enabled=payload.enabled,
            updated_at=now,
        )
        db.add(row)
    else:
        row.provider_name = payload.provider_name.strip()
        row.base_url = payload.base_url.strip()
        row.api_key = final_key
        row.model = payload.model.strip()
        row.temperature = payload.temperature
        row.timeout_seconds = payload.timeout_seconds
        row.max_tokens = payload.max_tokens
        row.enabled = payload.enabled
        row.updated_at = now

    await db.commit()
    cfg = await get_effective_ai_config(db)
    return _build_config_out(cfg)


@router.post("/config/test", response_model=AIConnectionTestResponse)
async def test_ai_config(
    payload: AIConnectionTestRequest,
    _: None = Depends(verify_parent_pin_header),
    db: AsyncSession = Depends(get_db),
):
    cfg = await get_effective_ai_config(db)
    base_url = (payload.base_url or cfg["base_url"]).strip()
    model = (payload.model or cfg["model"]).strip()
    api_key = (
        payload.api_key.strip()
        if payload.api_key is not None and payload.api_key.strip() != ""
        else cfg["api_key"]
    )
    timeout_seconds = payload.timeout_seconds or min(30, cfg["timeout_seconds"])

    result = await test_openai_compatible_connection(
        base_url=base_url,
        api_key=api_key,
        model=model,
        timeout_seconds=timeout_seconds,
    )
    return AIConnectionTestResponse(**result)


@router.get("/templates", response_model=list[AIModuleTemplateOut])
async def list_ai_templates(_: None = Depends(verify_parent_pin_header)):
    return [AIModuleTemplateOut(**tpl) for tpl in MODULE_TEMPLATES.values()]


@router.post("/prompts/preview", response_model=AIPromptPreviewResponse)
async def preview_generation_prompt(
    payload: AIGenerateRequest,
    _: None = Depends(verify_parent_pin_header),
    db: AsyncSession = Depends(get_db),
):
    tpl = MODULE_TEMPLATES[payload.module]
    age_group = await _resolve_age_group(db, payload.profile_id, payload.age_group)
    count = min(payload.count, tpl["max_count"])
    subject = payload.subject.strip() or tpl["default_subject"]

    diagnostic, existing_titles = (
        await build_learner_diagnostic_context(db, payload.profile_id, payload.module)
        if payload.use_diagnostic_context
        else (None, [])
    )
    system_prompt, user_prompt = build_generation_messages(
        module=payload.module,
        age_group=age_group,
        subject=subject,
        topic=payload.topic,
        difficulty=payload.difficulty,
        count=count,
        user_instruction=payload.user_instruction,
        diagnostic_context=diagnostic,
        existing_titles=existing_titles,
    )
    return AIPromptPreviewResponse(
        prompt_version=PROMPT_VERSION,
        module=payload.module,
        age_group=age_group,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        output_schema_summary=tpl["output_schema_summary"],
        diagnostic_context=diagnostic,
    )


@router.post("/generate", response_model=AIGenerationBatchOut, status_code=201)
async def generate_exercises(
    payload: AIGenerateRequest,
    _: None = Depends(verify_parent_pin_header),
    db: AsyncSession = Depends(get_db),
):
    cfg = await get_effective_ai_config(db)
    if not cfg["is_ready"]:
        raise HTTPException(
            status_code=400,
            detail="AI 服务尚未就绪，请先在「AI 服务配置」中开启服务并填写 Base URL、模型名与 API Key。",
        )

    tpl = MODULE_TEMPLATES[payload.module]
    age_group = await _resolve_age_group(db, payload.profile_id, payload.age_group)
    count = min(payload.count, tpl["max_count"])
    subject = payload.subject.strip() or tpl["default_subject"]

    diagnostic, existing_titles = (
        await build_learner_diagnostic_context(db, payload.profile_id, payload.module)
        if payload.use_diagnostic_context
        else (None, [])
    )
    system_prompt, user_prompt = build_generation_messages(
        module=payload.module,
        age_group=age_group,
        subject=subject,
        topic=payload.topic,
        difficulty=payload.difficulty,
        count=count,
        user_instruction=payload.user_instruction,
        diagnostic_context=diagnostic,
        existing_titles=existing_titles,
    )

    batch = AIGenerationBatch(
        profile_id=payload.profile_id,
        module=payload.module,
        age_group=age_group,
        subject=subject,
        topic=payload.topic.strip(),
        difficulty=payload.difficulty,
        requested_count=count,
        generated_count=0,
        provider_model=cfg["model"],
        prompt_version=PROMPT_VERSION,
        diagnostic_context_json=json.dumps(diagnostic, ensure_ascii=False) if diagnostic else None,
        user_instruction=payload.user_instruction.strip(),
        status="draft",
    )
    db.add(batch)
    await db.flush()

    try:
        llm_res = await call_openai_compatible_chat(
            base_url=cfg["base_url"],
            api_key=cfg["api_key"],
            model=cfg["model"],
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=cfg["temperature"],
            max_tokens=cfg["max_tokens"],
            timeout_seconds=cfg["timeout_seconds"],
            expect_json=True,
        )
        parsed_obj = extract_json_payload(llm_res["content"])
        raw_items = parsed_obj.get("items")
        if not isinstance(raw_items, list) or not raw_items:
            raise AIServiceError("AI 返回的 JSON 缺少非空的 items 数组，请重试。", status_code=502)

        prev_op: Optional[str] = None
        valid_records: list[AIGeneratedExercise] = []
        parse_errors: list[str] = []

        for idx, raw_item in enumerate(raw_items[:count]):
            if not isinstance(raw_item, dict):
                parse_errors.append(f"第 {idx + 1} 项不是 JSON 对象")
                continue
            try:
                title, item_subj, item_diff, tags, norm_payload, notes = validate_and_normalize_item(
                    module=payload.module,
                    raw_item=raw_item,
                    age_group=age_group,
                    default_subject=subject,
                    default_difficulty=payload.difficulty,
                    prev_op=prev_op,
                )
                if payload.module == "math_switch":
                    prev_op = norm_payload.get("op")
                valid_records.append(
                    AIGeneratedExercise(
                        batch_id=batch.id,
                        profile_id=payload.profile_id,
                        module=payload.module,
                        age_group=age_group,
                        subject=item_subj,
                        difficulty=item_diff,
                        title=title,
                        tags_json=json.dumps(tags, ensure_ascii=False),
                        payload_json=json.dumps(norm_payload, ensure_ascii=False),
                        validation_notes_json=json.dumps(notes, ensure_ascii=False),
                        status="draft",
                    )
                )
            except Exception as item_exc:
                parse_errors.append(f"第 {idx + 1} 项校验未通过：{item_exc}")

        if not valid_records:
            raise AIServiceError(
                f"AI 生成的练习均未通过质量校验：{'；'.join(parse_errors[:3])}",
                status_code=502,
            )

        db.add_all(valid_records)
        await db.flush()

        batch.generated_count = len(valid_records)
        batch.provider_model = llm_res["model"]
        batch.latency_ms = llm_res["latency_ms"]
        batch.prompt_tokens = llm_res["prompt_tokens"]
        batch.completion_tokens = llm_res["completion_tokens"]
        if parse_errors:
            batch.error_message = "部分题目已自动过滤：" + "；".join(parse_errors[:3])

        if payload.auto_publish:
            for rec in valid_records:
                await publish_exercise_item(db, rec)
            batch.status = "published"
        else:
            batch.status = "draft"

        await db.commit()
    except AIServiceError as exc:
        batch.status = "failed"
        batch.error_message = exc.message
        await db.commit()
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    res = await db.execute(
        select(AIGenerationBatch)
        .options(selectinload(AIGenerationBatch.items))
        .where(AIGenerationBatch.id == batch.id)
    )
    return _serialize_batch(res.scalar_one())


@router.get("/batches", response_model=list[AIGenerationBatchOut])
async def list_generation_batches(
    profile_id: Optional[int] = Query(default=None),
    module: Optional[str] = Query(default=None, pattern="^(reading|recitation|math_switch|brake)$"),
    limit: int = Query(default=15, ge=1, le=50),
    _: None = Depends(verify_parent_pin_header),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(AIGenerationBatch).options(selectinload(AIGenerationBatch.items))
    if profile_id is not None:
        stmt = stmt.where(AIGenerationBatch.profile_id == profile_id)
    if module is not None:
        stmt = stmt.where(AIGenerationBatch.module == module)
    stmt = stmt.order_by(desc(AIGenerationBatch.created_at), desc(AIGenerationBatch.id)).limit(limit)
    res = await db.execute(stmt)
    return [_serialize_batch(b) for b in res.scalars().all()]


@router.get("/batches/{batch_id}", response_model=AIGenerationBatchOut)
async def get_generation_batch(
    batch_id: int,
    _: None = Depends(verify_parent_pin_header),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(AIGenerationBatch)
        .options(selectinload(AIGenerationBatch.items))
        .where(AIGenerationBatch.id == batch_id)
    )
    batch = res.scalar_one_or_none()
    if not batch:
        raise HTTPException(status_code=404, detail="生成批次不存在")
    return _serialize_batch(batch)


@router.put("/exercises/{exercise_id}", response_model=AIGeneratedExerciseOut)
async def update_generated_exercise(
    exercise_id: int,
    payload: AIGeneratedExerciseUpdate,
    _: None = Depends(verify_parent_pin_header),
    db: AsyncSession = Depends(get_db),
):
    item = await db.get(AIGeneratedExercise, exercise_id)
    if not item:
        raise HTTPException(status_code=404, detail="练习条目不存在")

    raw_merged = dict(payload.payload)
    if payload.title is not None:
        raw_merged["title"] = payload.title
    if payload.subject is not None:
        raw_merged["subject"] = payload.subject
    if payload.difficulty is not None:
        raw_merged["difficulty"] = payload.difficulty
    if payload.tags is not None:
        raw_merged["tags"] = payload.tags

    try:
        title, subject, difficulty, tags, norm_payload, notes = validate_and_normalize_item(
            module=item.module,
            raw_item=raw_merged,
            age_group=item.age_group,
            default_subject=item.subject,
            default_difficulty=item.difficulty,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"练习数据校验失败：{exc}") from exc

    item.title = payload.title.strip() if payload.title else title
    item.subject = subject
    item.difficulty = difficulty
    item.tags_json = json.dumps(tags, ensure_ascii=False)
    item.payload_json = json.dumps(norm_payload, ensure_ascii=False)
    item.validation_notes_json = json.dumps(notes + ["已由家长审核微调"], ensure_ascii=False)

    # Keep published native records in sync when editing published reading/recitation items
    if item.status == "published" and item.published_target_id:
        if item.published_target_type == "reading_question":
            rq = await db.get(ReadingQuestion, item.published_target_id)
            if rq:
                rq.subject = subject
                rq.difficulty = difficulty
                rq.segments_json = json.dumps(norm_payload["segments"], ensure_ascii=False)
                rq.options_json = json.dumps(norm_payload["options"], ensure_ascii=False)
                rq.correct_option_index = norm_payload["correct_option_index"]
                rq.explanation = norm_payload["explanation"]
                rq.lock_seconds = norm_payload["lock_seconds"]
        elif item.published_target_type == "recitation_item":
            rec = await db.get(RecitationItem, item.published_target_id)
            if rec:
                rec.title = norm_payload["title"]
                rec.subject = norm_payload["subject"]
                rec.content = norm_payload["content"]

    await db.commit()
    await db.refresh(item)
    return _serialize_exercise(item)


@router.post("/exercises/{exercise_id}/status", response_model=AIGeneratedExerciseOut)
async def set_exercise_status(
    exercise_id: int,
    payload: AIGeneratedExerciseStatusRequest,
    _: None = Depends(verify_parent_pin_header),
    db: AsyncSession = Depends(get_db),
):
    item = await db.get(AIGeneratedExercise, exercise_id)
    if not item:
        raise HTTPException(status_code=404, detail="练习条目不存在")

    if item.status == "published" and payload.status != "archived":
        raise HTTPException(status_code=400, detail="已发布的练习仅支持归档或删除")

    item.status = payload.status
    await db.flush()

    b_res = await db.execute(
        select(AIGenerationBatch)
        .options(selectinload(AIGenerationBatch.items))
        .where(AIGenerationBatch.id == item.batch_id)
    )
    batch = b_res.scalar_one_or_none()
    if batch:
        batch.status = recompute_batch_status(batch)

    await db.commit()
    await db.refresh(item)
    return _serialize_exercise(item)


@router.post("/batches/{batch_id}/publish", response_model=AIPublishResponse)
async def publish_batch_exercises(
    batch_id: int,
    payload: AIPublishRequest,
    _: None = Depends(verify_parent_pin_header),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(AIGenerationBatch)
        .options(selectinload(AIGenerationBatch.items))
        .where(AIGenerationBatch.id == batch_id)
    )
    batch = res.scalar_one_or_none()
    if not batch:
        raise HTTPException(status_code=404, detail="生成批次不存在")

    selected_set = set(payload.exercise_ids) if payload.exercise_ids is not None else None
    targets = [
        item
        for item in batch.items
        if item.status == "draft" and (selected_set is None or item.id in selected_set)
    ]
    if not targets:
        raise HTTPException(status_code=400, detail="没有可发布的草稿练习，请检查勾选状态。")

    published_ids: list[int] = []
    for item in targets:
        await publish_exercise_item(db, item)
        published_ids.append(item.id)

    batch.status = recompute_batch_status(batch)
    await db.commit()

    refreshed = await db.execute(
        select(AIGenerationBatch)
        .options(selectinload(AIGenerationBatch.items))
        .where(AIGenerationBatch.id == batch_id)
    )
    batch_out = _serialize_batch(refreshed.scalar_one())

    target_labels = {
        "reading": "审题舱题库",
        "recitation": "记忆舱背诵库",
        "math_switch": "稳算舱 AI 定制题池",
        "brake": "刹车舱 AI 主题方案库",
    }
    return AIPublishResponse(
        batch_id=batch.id,
        published_count=len(published_ids),
        published_ids=published_ids,
        target_summary=f"已发布 {len(published_ids)} 项练习至「{target_labels.get(batch.module, batch.module)}」，孩子端现已可直接使用。",
        batch=batch_out,
    )


@router.delete("/exercises/{exercise_id}", status_code=204)
async def delete_generated_exercise(
    exercise_id: int,
    _: None = Depends(verify_parent_pin_header),
    db: AsyncSession = Depends(get_db),
):
    item = await db.get(AIGeneratedExercise, exercise_id)
    if not item:
        raise HTTPException(status_code=404, detail="练习条目不存在")

    batch_id = item.batch_id
    if item.published_target_type == "reading_question" and item.published_target_id:
        rq = await db.get(ReadingQuestion, item.published_target_id)
        if rq:
            await db.delete(rq)
    elif item.published_target_type == "recitation_item" and item.published_target_id:
        rec = await db.get(RecitationItem, item.published_target_id)
        if rec:
            await db.delete(rec)

    await db.delete(item)
    await db.flush()

    b_res = await db.execute(
        select(AIGenerationBatch)
        .options(selectinload(AIGenerationBatch.items))
        .where(AIGenerationBatch.id == batch_id)
    )
    batch = b_res.scalar_one_or_none()
    if batch:
        batch.status = recompute_batch_status(batch)

    await db.commit()


# ---------- AI Learner Performance Analysis Endpoints ----------


def _serialize_analysis(record: AILearnerAnalysis, profile_age: int) -> AILearnerAnalysisOut:
    analysis = AILearnerAnalysisPayload(**json.loads(record.analysis_json))
    metrics_snapshot = json.loads(record.metrics_snapshot_json or "{}")
    science_eval = evaluate_plan_science(
        profile_age,
        [
            {
                "module": s.module,
                "target_minutes": s.target_minutes,
                "enabled": s.enabled,
            }
            for s in analysis.recommended_plan.steps
        ],
    )
    return AILearnerAnalysisOut(
        id=record.id,
        profile_id=record.profile_id,
        window_days=record.window_days,
        provider_model=record.provider_model,
        prompt_version=record.prompt_version,
        parent_focus_note=record.parent_focus_note,
        metrics_snapshot=metrics_snapshot,
        analysis=analysis,
        plan_science_evaluation=PlanScienceEvaluation(**science_eval),
        latency_ms=record.latency_ms,
        prompt_tokens=record.prompt_tokens,
        completion_tokens=record.completion_tokens,
        created_at=record.created_at,
    )


@router.post("/analysis/preview", response_model=AIAnalysisPromptPreviewResponse)
async def preview_learner_analysis_prompt(
    payload: AIAnalysisRequest,
    _: None = Depends(verify_parent_pin_header),
    db: AsyncSession = Depends(get_db),
):
    profile = await db.get(ChildProfile, payload.profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="孩子档案不存在")

    snapshot = await build_analysis_metrics_snapshot(db, profile, window_days=payload.window_days)
    system_prompt, user_prompt = build_analysis_messages(
        metrics_snapshot=snapshot,
        parent_focus_note=payload.parent_focus_note,
    )
    return AIAnalysisPromptPreviewResponse(
        prompt_version=ANALYSIS_PROMPT_VERSION,
        profile_id=profile.id,
        window_days=payload.window_days,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        metrics_snapshot=snapshot,
    )


@router.post("/analysis/generate", response_model=AILearnerAnalysisOut, status_code=201)
async def generate_learner_analysis(
    payload: AIAnalysisRequest,
    _: None = Depends(verify_parent_pin_header),
    db: AsyncSession = Depends(get_db),
):
    cfg = await get_effective_ai_config(db)
    if not cfg["is_ready"]:
        raise HTTPException(
            status_code=400,
            detail="AI 服务尚未就绪，请先在「AI 练习工坊 → 配置 AI 接口」中开启并填写接口信息。",
        )

    profile = await db.get(ChildProfile, payload.profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="孩子档案不存在")

    snapshot = await build_analysis_metrics_snapshot(db, profile, window_days=payload.window_days)
    system_prompt, user_prompt = build_analysis_messages(
        metrics_snapshot=snapshot,
        parent_focus_note=payload.parent_focus_note,
    )

    try:
        llm_res = await call_openai_compatible_chat(
            base_url=cfg["base_url"],
            api_key=cfg["api_key"],
            model=cfg["model"],
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=min(0.6, cfg["temperature"]),
            max_tokens=cfg["max_tokens"],
            timeout_seconds=cfg["timeout_seconds"],
            expect_json=True,
        )
        raw_obj = extract_json_payload(llm_res["content"])
        validated = validate_and_normalize_analysis(raw_obj, profile)
    except AIServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI 成绩分析结果校验失败：{exc}") from exc

    record = AILearnerAnalysis(
        profile_id=profile.id,
        window_days=payload.window_days,
        provider_model=llm_res["model"],
        prompt_version=ANALYSIS_PROMPT_VERSION,
        parent_focus_note=payload.parent_focus_note.strip(),
        metrics_snapshot_json=json.dumps(snapshot, ensure_ascii=False),
        analysis_json=json.dumps(validated.model_dump(), ensure_ascii=False),
        latency_ms=llm_res["latency_ms"],
        prompt_tokens=llm_res["prompt_tokens"],
        completion_tokens=llm_res["completion_tokens"],
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return _serialize_analysis(record, profile.age)


@router.get("/analysis/{profile_id}", response_model=list[AILearnerAnalysisOut])
async def list_learner_analyses(
    profile_id: int,
    limit: int = Query(default=10, ge=1, le=30),
    _: None = Depends(verify_parent_pin_header),
    db: AsyncSession = Depends(get_db),
):
    profile = await db.get(ChildProfile, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="孩子档案不存在")

    res = await db.execute(
        select(AILearnerAnalysis)
        .where(AILearnerAnalysis.profile_id == profile_id)
        .order_by(desc(AILearnerAnalysis.created_at), desc(AILearnerAnalysis.id))
        .limit(limit)
    )
    return [_serialize_analysis(rec, profile.age) for rec in res.scalars().all()]


@router.delete("/analysis/{analysis_id}", status_code=204)
async def delete_learner_analysis(
    analysis_id: int,
    _: None = Depends(verify_parent_pin_header),
    db: AsyncSession = Depends(get_db),
):
    record = await db.get(AILearnerAnalysis, analysis_id)
    if not record:
        raise HTTPException(status_code=404, detail="分析报告不存在")
    await db.delete(record)
    await db.commit()
