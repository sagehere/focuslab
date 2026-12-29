"""OpenAI-compatible AI client, learner diagnostic context builder, strict exercise validators, and publishing helpers."""

import json
import random
import re
import time
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
from sqlalchemy import desc, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai_prompts import MODULE_TEMPLATES
from app.config import settings
from app.models import (
    AIGeneratedExercise,
    AIGenerationBatch,
    AILearnerAnalysis,
    AIServiceConfig,
    ChildProfile,
    ReadingQuestion,
    RecitationItem,
    TrainingSession,
)
from app.plan_science import get_preset_by_key
from app.schemas import (
    AIAnalysisExerciseRecommendation,
    AIAnalysisModuleInsight,
    AIAnalysisPlanRecommendation,
    AIBrakeScenarioPayload,
    AILearnerAnalysisPayload,
    AIMathSwitchPayload,
    AIReadingPayload,
    AIRecitationPayload,
    DailyPlanStepInput,
    ReadingSegment,
)


class AIServiceError(Exception):
    """Domain error for AI configuration, network, or structured output issues."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def mask_api_key(api_key: str) -> str:
    cleaned = (api_key or "").strip()
    if not cleaned:
        return ""
    if len(cleaned) <= 8:
        return "•" * len(cleaned)
    return f"{cleaned[:4]}{'•' * 8}{cleaned[-4:]}"


def normalize_chat_completions_url(base_url: str) -> str:
    url = (base_url or "").strip().rstrip("/")
    if not url:
        raise AIServiceError("请先配置 OpenAI 兼容服务的 Base URL", status_code=400)
    if url.endswith("/chat/completions"):
        return url
    return f"{url}/chat/completions"


async def get_effective_ai_config(db: AsyncSession) -> dict[str, Any]:
    """Resolve active AI config from DB (if saved) with fallback to environment variables."""
    res = await db.execute(select(AIServiceConfig).order_by(AIServiceConfig.id.asc()).limit(1))
    row = res.scalar_one_or_none()
    if row is not None:
        base_url = row.base_url.strip()
        model = row.model.strip()
        api_key = row.api_key.strip()
        is_local = any(h in base_url.lower() for h in ("localhost", "127.0.0.1", "host.docker.internal", "ollama"))
        is_ready = bool(row.enabled and base_url and model and (api_key or is_local))
        return {
            "source": "db",
            "enabled": row.enabled,
            "provider_name": row.provider_name,
            "base_url": base_url,
            "api_key": api_key,
            "model": model,
            "temperature": row.temperature,
            "timeout_seconds": row.timeout_seconds,
            "max_tokens": row.max_tokens,
            "updated_at": row.updated_at,
            "is_ready": is_ready,
        }

    base_url = settings.ai_base_url.strip()
    model = settings.ai_model.strip()
    api_key = settings.ai_api_key.strip()
    enabled = bool(settings.ai_enabled or api_key)
    is_local = any(h in base_url.lower() for h in ("localhost", "127.0.0.1", "host.docker.internal", "ollama"))
    is_ready = bool(enabled and base_url and model and (api_key or is_local))
    return {
        "source": "env",
        "enabled": enabled,
        "provider_name": settings.ai_provider_name,
        "base_url": base_url,
        "api_key": api_key,
        "model": model,
        "temperature": settings.ai_temperature,
        "timeout_seconds": settings.ai_timeout_seconds,
        "max_tokens": settings.ai_max_tokens,
        "updated_at": None,
        "is_ready": is_ready,
    }


async def call_openai_compatible_chat(
    *,
    base_url: str,
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    temperature: float = 0.7,
    max_tokens: int = 2800,
    timeout_seconds: int = 60,
    expect_json: bool = True,
) -> dict[str, Any]:
    """Call any OpenAI-compatible /chat/completions endpoint via httpx."""
    endpoint = normalize_chat_completions_url(base_url)
    headers = {"Content-Type": "application/json"}
    if api_key.strip():
        headers["Authorization"] = f"Bearer {api_key.strip()}"

    body: dict[str, Any] = {
        "model": model.strip(),
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if expect_json:
        body["response_format"] = {"type": "json_object"}

    started = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(float(timeout_seconds))) as client:
            resp = await client.post(endpoint, headers=headers, json=body)
            # Graceful fallback if provider rejects response_format=json_object
            if (
                expect_json
                and resp.status_code in (400, 422)
                and "response_format" in resp.text.lower()
            ):
                body.pop("response_format", None)
                resp = await client.post(endpoint, headers=headers, json=body)
    except httpx.TimeoutException as exc:
        raise AIServiceError(
            f"AI 服务请求超时（超过 {timeout_seconds} 秒），请检查网络或适当调大超时时间。",
            status_code=504,
        ) from exc
    except httpx.RequestError as exc:
        raise AIServiceError(
            f"无法连接到 AI 服务（{endpoint}）：{exc}",
            status_code=502,
        ) from exc

    latency_ms = int((time.perf_counter() - started) * 1000)

    if resp.status_code in (401, 403):
        raise AIServiceError("AI 服务鉴权失败（401/403），请检查 API Key 是否正确或已过期。", status_code=400)
    if resp.status_code == 404:
        raise AIServiceError(
            f"AI 接口地址或模型不存在（404），请核对 Base URL（{endpoint}）与模型名称（{model}）。",
            status_code=400,
        )
    if resp.status_code == 429:
        raise AIServiceError("AI 服务触发限流或额度不足（429），请稍后再试或检查账户余额。", status_code=429)
    if resp.status_code >= 400:
        snippet = resp.text.strip()[:260]
        raise AIServiceError(f"AI 服务返回错误（HTTP {resp.status_code}）：{snippet}", status_code=502)

    try:
        data = resp.json()
    except Exception as exc:
        raise AIServiceError("AI 服务返回的不是合法 JSON 响应体。", status_code=502) from exc

    choices = data.get("choices") or []
    if not choices:
        raise AIServiceError("AI 服务未返回有效的 choices 内容。", status_code=502)

    msg = choices[0].get("message") or {}
    content = msg.get("content")
    if isinstance(content, list):
        # Some OpenAI-compatible APIs return multi-part content blocks
        content = "".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        )
    if not isinstance(content, str) or not content.strip():
        raise AIServiceError("AI 服务返回内容为空，请重试或更换模型。", status_code=502)

    usage = data.get("usage") or {}
    return {
        "content": content,
        "model": data.get("model") or model,
        "endpoint": endpoint,
        "latency_ms": latency_ms,
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
    }


async def test_openai_compatible_connection(
    *,
    base_url: str,
    api_key: str,
    model: str,
    timeout_seconds: int = 20,
) -> dict[str, Any]:
    """Verify connectivity and credentials against the configured OpenAI-compatible endpoint."""
    endpoint = normalize_chat_completions_url(base_url)
    try:
        result = await call_openai_compatible_chat(
            base_url=base_url,
            api_key=api_key,
            model=model,
            messages=[
                {"role": "system", "content": "You are a connectivity check assistant."},
                {"role": "user", "content": "Reply with OK only."},
            ],
            temperature=0.0,
            max_tokens=16,
            timeout_seconds=timeout_seconds,
            expect_json=False,
        )
        return {
            "ok": True,
            "latency_ms": result["latency_ms"],
            "model_used": result["model"],
            "endpoint": result["endpoint"],
            "message": f"连接成功！模型 {result['model']} 响应正常（耗时 {result['latency_ms']} ms）。",
        }
    except AIServiceError as exc:
        return {
            "ok": False,
            "latency_ms": 0,
            "model_used": model,
            "endpoint": endpoint,
            "message": exc.message,
        }


def extract_json_payload(raw_text: str) -> dict[str, Any]:
    """Extract a JSON object from LLM text, handling <think> blocks and markdown fences."""
    cleaned = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL | re.IGNORECASE).strip()

    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, flags=re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    candidates = [cleaned]
    obj_start = cleaned.find("{")
    obj_end = cleaned.rfind("}")
    if obj_start != -1 and obj_end > obj_start:
        candidates.append(cleaned[obj_start : obj_end + 1])

    arr_start = cleaned.find("[")
    arr_end = cleaned.rfind("]")
    if arr_start != -1 and arr_end > arr_start:
        candidates.append(cleaned[arr_start : arr_end + 1])

    for cand in candidates:
        try:
            parsed = json.loads(cand)
            if isinstance(parsed, dict):
                return parsed
            if isinstance(parsed, list):
                return {"items": parsed}
        except json.JSONDecodeError:
            continue

    raise AIServiceError("无法从 AI 返回结果中解析出合法的 JSON 数据结构，请重试或换用支持 JSON 输出的模型。", status_code=502)


def _normalize_tags(raw_tags: Any, fallback: list[str]) -> list[str]:
    if not isinstance(raw_tags, list):
        return fallback
    cleaned: list[str] = []
    for t in raw_tags:
        s = str(t).strip()
        if s and s not in cleaned:
            cleaned.append(s[:24])
    return cleaned[:5] or fallback


def validate_and_normalize_item(
    *,
    module: str,
    raw_item: dict[str, Any],
    age_group: str,
    default_subject: str,
    default_difficulty: int,
    prev_op: Optional[str] = None,
) -> tuple[str, str, int, list[str], dict[str, Any], list[str]]:
    """
    Validate and normalize a single generated exercise item.
    Returns: (title, subject, difficulty, tags, normalized_payload, validation_notes).
    """
    notes: list[str] = []
    difficulty = int(raw_item.get("difficulty") or default_difficulty)
    difficulty = max(1, min(5, difficulty))
    subject = str(raw_item.get("subject") or default_subject).strip()[:32] or default_subject

    if module == "reading":
        raw_segments = raw_item.get("segments") or []
        segments: list[ReadingSegment] = []
        for seg in raw_segments:
            if not isinstance(seg, dict):
                continue
            txt = str(seg.get("text", ""))
            if not txt:
                continue
            segments.append(ReadingSegment(text=txt, is_trap=bool(seg.get("is_trap", False))))

        trap_count = sum(1 for s in segments if s.is_trap)
        if len(segments) < 2 or trap_count < 1:
            raise ValueError("审题题干至少需要 2 个片段且至少标记 1 处陷阱词")
        if trap_count == len(segments):
            raise ValueError("不能将整道题干全部标记为陷阱词")
        if trap_count > 5:
            notes.append(f"陷阱词较多（{trap_count} 处），建议家长审核时适当精简")

        raw_options = raw_item.get("options") or []
        options: list[str] = []
        for opt in raw_options:
            s = re.sub(r"^[A-F][\.、\)]\s*", "", str(opt).strip())
            if s:
                options.append(s)
        if len(options) < 2:
            raise ValueError("选项数量不足 2 个")
        if len(set(options)) != len(options):
            raise ValueError("存在重复选项")

        correct_idx = int(raw_item.get("correct_option_index", 0))
        if correct_idx < 0 or correct_idx >= len(options):
            raise ValueError("correct_option_index 超出选项范围")

        raw_lock = int(raw_item.get("lock_seconds") or (5 if age_group == "junior" else 6))
        lock_seconds = max(4, min(10, raw_lock))
        if lock_seconds != raw_lock:
            notes.append(f"锁定秒数已校准为 {lock_seconds}s")

        explanation = str(raw_item.get("explanation") or "").strip()
        if len(explanation) < 2:
            raise ValueError("缺少错因解析")

        trap_type = str(raw_item.get("trap_type") or "关键条件陷阱").strip()[:80]
        tags = _normalize_tags(raw_item.get("tags"), [subject, trap_type[:12]])

        payload_model = AIReadingPayload(
            subject=subject,
            difficulty=difficulty,
            trap_type=trap_type,
            segments=segments,
            options=options[:6],
            correct_option_index=correct_idx,
            explanation=explanation[:500],
            lock_seconds=lock_seconds,
            tags=tags,
        )
        full_stem = "".join(s.text for s in segments).strip()
        title = str(raw_item.get("title") or "").strip()[:140] or f"{subject}审题：{full_stem[:28]}"
        notes.append(f"陷阱词校验通过（共 {trap_count} 处 · 锁定 {lock_seconds}s）")
        return title, subject, difficulty, tags, payload_model.model_dump(), notes

    if module == "recitation":
        title = str(raw_item.get("title") or "").strip()[:120]
        content = str(raw_item.get("content") or "").replace("\r\n", "\n").strip()
        if not title or len(content) < 8:
            raise ValueError("背诵素材标题或正文过短")
        memory_tip = str(raw_item.get("memory_tip") or "").strip()[:300]
        raw_kp = raw_item.get("key_points") or []
        key_points = [str(k).strip()[:40] for k in raw_kp if str(k).strip()][:6]
        tags = _normalize_tags(raw_item.get("tags"), [subject, "阶梯挖空"])

        payload_model = AIRecitationPayload(
            title=title,
            subject=subject,
            difficulty=difficulty,
            content=content[:1500],
            memory_tip=memory_tip,
            key_points=key_points,
            tags=tags,
        )
        line_cnt = len([ln for ln in content.split("\n") if ln.strip()])
        notes.append(f"字数 {len(content)} 字（{line_cnt} 行），适配 4 级挖空引擎")
        return title, subject, difficulty, tags, payload_model.model_dump(), notes

    if module == "math_switch":
        raw_op = str(raw_item.get("op") or "+").strip()
        op_map = {"+": "+", "-": "-", "−": "-", "×": "×", "*": "×", "x": "×", "X": "×"}
        op = op_map.get(raw_op)
        if op is None:
            raise ValueError(f"不支持的运算符号: {raw_op}")

        a = int(raw_item.get("a"))
        b = int(raw_item.get("b"))
        if age_group == "junior" and op == "-" and a < b:
            a, b = b, a
            notes.append("小学低龄减法已自动调整为非负结果")

        expected = a + b if op == "+" else (a - b if op == "-" else a * b)
        raw_ans = raw_item.get("answer")
        if raw_ans is None or int(raw_ans) != expected:
            notes.append(f"后台算式验算已自动修正答案（{a} {op} {b} = {expected}）")
        else:
            notes.append(f"后台算式验算通过（{a} {op} {b} = {expected}）")

        # Build clean, unique 4-option choices guaranteed to contain expected answer
        raw_choices = raw_item.get("choices") or []
        distractors: list[int] = []
        for c in raw_choices:
            try:
                val = int(c)
            except (TypeError, ValueError):
                continue
            if val != expected and val not in distractors:
                distractors.append(val)

        # Supplement with classic sign-inertia & carry/borrow distractors if fewer than 3
        fallbacks: list[int] = []
        if op == "-":
            fallbacks.append(a + b)
        elif op == "+":
            fallbacks.append(abs(a - b))
        elif op == "×":
            fallbacks.append(a + b)
        fallbacks.extend([expected + 10, expected - 10, expected + 1, expected - 1, expected + 2])
        for fb in fallbacks:
            if len(distractors) >= 3:
                break
            if fb != expected and fb not in distractors and (age_group != "junior" or fb >= 0):
                distractors.append(fb)

        step = 3
        while len(distractors) < 3:
            cand = expected + step
            if cand != expected and cand not in distractors:
                distractors.append(cand)
            step += 1

        choices = [expected] + distractors[:3]
        rng = random.Random(a * 97 + b * 31 + expected)
        rng.shuffle(choices)

        switched = prev_op is not None and prev_op != op
        trap_type = str(raw_item.get("trap_type") or "符号切换与细心验算").strip()[:80]
        hint = str(raw_item.get("hint") or f"先看清符号「{op}」，稳稳算出 {a} {op} {b}。").strip()[:260]
        tags = _normalize_tags(raw_item.get("tags"), ["符号切换", f"Lv.{difficulty}"])

        payload_model = AIMathSwitchPayload(
            a=a,
            b=b,
            op=op,
            answer=expected,
            choices=choices,
            switched_from_prev=switched,
            trap_type=trap_type,
            hint=hint,
            difficulty=difficulty,
            tags=tags,
        )
        raw_title = str(raw_item.get("title") or "").strip()[:80]
        title = f"{a} {op} {b} · {raw_title}" if raw_title else f"{a} {op} {b}（{trap_type}）"
        return title[:140], "数学", difficulty, tags, payload_model.model_dump(), notes

    if module == "brake":
        title = str(raw_item.get("title") or "").strip()[:100]
        rule_summary = str(raw_item.get("rule_summary") or "").strip()[:240]
        if not title or len(rule_summary) < 4:
            raise ValueError("刹车舱方案缺少标题或规则说明")

        go_label = str(raw_item.get("go_label") or "放行 · 快点！").strip()[:24]
        stop_label = str(raw_item.get("stop_label") or "红灯 · 刹住！").strip()[:24]

        raw_go = [str(x).strip()[:12] for x in (raw_item.get("go_cues") or []) if str(x).strip()]
        raw_stop = [str(x).strip()[:12] for x in (raw_item.get("stop_cues") or []) if str(x).strip()]
        go_cues = list(dict.fromkeys(raw_go))[:10]
        go_set = set(go_cues)
        stop_cues = [c for c in dict.fromkeys(raw_stop) if c not in go_set][:8]
        if len(go_cues) < 3 or len(stop_cues) < 3:
            raise ValueError("go_cues 与 stop_cues 各至少需要 3 个不重叠的短促提示词")

        raw_ratio = float(raw_item.get("stop_ratio") or 0.32)
        stop_ratio = round(max(0.25, min(0.42, raw_ratio)), 2)
        raw_ssd = int(raw_item.get("ssd_ms") or max(170, 310 - difficulty * 28))
        ssd_ms = max(160, min(340, raw_ssd))
        raw_win = int(raw_item.get("response_window_ms") or max(1100, 1780 - difficulty * 130))
        response_window_ms = max(1050, min(1900, raw_win))

        if (stop_ratio != round(raw_ratio, 2)) or (ssd_ms != raw_ssd) or (response_window_ms != raw_win):
            notes.append("神经科学参数已自动校准至防挫败安全区间")
        else:
            notes.append(f"参数合规（红灯 {int(stop_ratio * 100)}% · SSD {ssd_ms}ms · 窗口 {response_window_ms}ms）")

        coaching_tip = str(raw_item.get("coaching_tip") or "手腕放松，留出半拍确认时间再点击。").strip()[:220]
        tags = _normalize_tags(raw_item.get("tags"), ["冲动抑制", "主题方案"])

        payload_model = AIBrakeScenarioPayload(
            title=title,
            rule_summary=rule_summary,
            go_label=go_label,
            stop_label=stop_label,
            go_cues=go_cues,
            stop_cues=stop_cues,
            stop_ratio=stop_ratio,
            ssd_ms=ssd_ms,
            response_window_ms=response_window_ms,
            coaching_tip=coaching_tip,
            difficulty=difficulty,
            tags=tags,
        )
        return title, subject, difficulty, tags, payload_model.model_dump(), notes

    raise ValueError(f"不支持的训练模块: {module}")


async def build_learner_diagnostic_context(
    db: AsyncSession,
    profile_id: Optional[int],
    module: str,
) -> tuple[Optional[dict[str, Any]], list[str]]:
    """Build compact learner performance summary + existing title list for duplicate avoidance."""
    diagnostic: Optional[dict[str, Any]] = None
    existing_titles: list[str] = []

    profile: Optional[ChildProfile] = None
    if profile_id is not None:
        profile = await db.get(ChildProfile, profile_id)

    age_group = "junior" if (profile and profile.age <= 10) else ("senior" if profile else "junior")

    if profile is not None:
        sess_res = await db.execute(
            select(TrainingSession)
            .where(
                TrainingSession.profile_id == profile.id,
                TrainingSession.ended_at.is_not(None),
            )
            .order_by(desc(TrainingSession.started_at))
            .limit(20)
        )
        sessions = sess_res.scalars().all()
        total_trials = sum(s.total_trials for s in sessions)
        total_correct = sum(s.correct_trials for s in sessions)
        total_imp = sum(s.impulsive_errors for s in sessions)
        rt_sds = [s.rt_sd_ms for s in sessions if s.rt_sd_ms is not None]

        mod_sessions = [s for s in sessions if s.module == module]
        mod_trials = sum(s.total_trials for s in mod_sessions)
        mod_correct = sum(s.correct_trials for s in mod_sessions)
        mod_imp = sum(s.impulsive_errors for s in mod_sessions)

        overall_acc = round((total_correct / total_trials) * 100, 1) if total_trials > 0 else None
        overall_imp = round((total_imp / total_trials) * 100, 1) if total_trials > 0 else None
        mod_acc = round((mod_correct / mod_trials) * 100, 1) if mod_trials > 0 else None
        mod_imp_pct = round((mod_imp / mod_trials) * 100, 1) if mod_trials > 0 else None

        hints: list[str] = []
        if profile.current_mood in ("tired", "frustrated"):
            hints.append("孩子当前情绪偏疲惫或烦躁，题干需更简洁友好，解析多肯定小进步。")
        if overall_imp is not None and overall_imp >= 15:
            hints.append("近期冲动误触偏高，建议增加醒目的慢读停顿提示与经典惯性干扰辨析。")
        if mod_acc is not None and mod_acc < 75:
            hints.append("本模块近期正确率低于 80% 胜任区，请放缓坡度、减少复合陷阱数量。")
        elif mod_acc is not None and mod_acc >= 92:
            hints.append("本模块近期表现很稳，可加入 1 处更精巧的细节辨析以保持新鲜感。")

        # Also pull the latest persisted AI performance analysis so exercise generation stays aligned
        latest_ana_res = await db.execute(
            select(AILearnerAnalysis)
            .where(AILearnerAnalysis.profile_id == profile.id)
            .order_by(desc(AILearnerAnalysis.created_at), desc(AILearnerAnalysis.id))
            .limit(1)
        )
        latest_ana = latest_ana_res.scalar_one_or_none()
        latest_ai_note = ""
        if latest_ana:
            try:
                ana_data = json.loads(latest_ana.analysis_json)
                mod_ins = next(
                    (m for m in ana_data.get("module_insights", []) if m.get("module") == module),
                    None,
                )
                parts_note = []
                if ana_data.get("headline"):
                    parts_note.append(f"最近 AI 成绩总评：{ana_data['headline']}")
                if mod_ins and mod_ins.get("next_action"):
                    parts_note.append(f"本模块建议：{mod_ins['next_action']}")
                elif ana_data.get("risk_signals"):
                    parts_note.append(f"重点风险点：{ana_data['risk_signals'][0]}")
                latest_ai_note = " ".join(parts_note)
            except Exception:
                latest_ai_note = ""

        if latest_ai_note:
            hints.append(latest_ai_note)

        diagnostic = {
            "profile_id": profile.id,
            "profile_name": profile.name,
            "age": profile.age,
            "age_group": age_group,
            "current_mood": profile.current_mood,
            "total_sessions": len(sessions),
            "overall_accuracy_pct": overall_acc,
            "overall_impulsive_rate_pct": overall_imp,
            "avg_rt_sd_ms": round(sum(rt_sds) / len(rt_sds), 1) if rt_sds else None,
            "module_sessions": len(mod_sessions),
            "module_accuracy_pct": mod_acc,
            "module_impulsive_rate_pct": mod_imp_pct,
            "focus_hint": " ".join(hints) if hints else "保持 80% 胜任区平稳挑战节奏。",
            "latest_analysis_id": latest_ana.id if latest_ana else None,
        }

    # Gather recent existing titles/stems to avoid duplicates
    if module == "reading":
        q_res = await db.execute(
            select(ReadingQuestion)
            .where(ReadingQuestion.age_group == age_group)
            .order_by(desc(ReadingQuestion.id))
            .limit(8)
        )
        for q in q_res.scalars().all():
            segs = json.loads(q.segments_json)
            existing_titles.append("".join(s.get("text", "") for s in segs)[:26])
    elif module == "recitation":
        stmt = select(RecitationItem).order_by(desc(RecitationItem.id)).limit(8)
        if profile is not None:
            stmt = stmt.where(
                or_(RecitationItem.profile_id == profile.id, RecitationItem.profile_id.is_(None))
            )
        r_res = await db.execute(stmt)
        existing_titles = [r.title for r in r_res.scalars().all()]
    else:
        e_res = await db.execute(
            select(AIGeneratedExercise.title)
            .where(
                AIGeneratedExercise.module == module,
                AIGeneratedExercise.status == "published",
            )
            .order_by(desc(AIGeneratedExercise.id))
            .limit(8)
        )
        existing_titles = [row[0] for row in e_res.all()]

    return diagnostic, existing_titles


async def publish_exercise_item(db: AsyncSession, item: AIGeneratedExercise) -> tuple[str, int]:
    """Publish a single validated AIGeneratedExercise into its live module target."""
    if item.status == "published" and item.published_target_type and item.published_target_id:
        return item.published_target_type, item.published_target_id

    payload = json.loads(item.payload_json)
    now = datetime.now(timezone.utc)

    if item.module == "reading":
        parsed = AIReadingPayload(**payload)
        q = ReadingQuestion(
            age_group=item.age_group,
            subject=parsed.subject,
            difficulty=item.difficulty,
            segments_json=json.dumps([s.model_dump() for s in parsed.segments], ensure_ascii=False),
            options_json=json.dumps(parsed.options, ensure_ascii=False),
            correct_option_index=parsed.correct_option_index,
            explanation=parsed.explanation,
            lock_seconds=parsed.lock_seconds,
            is_custom=True,
        )
        db.add(q)
        await db.flush()
        item.status = "published"
        item.published_target_type = "reading_question"
        item.published_target_id = q.id
        item.published_at = now
        return "reading_question", q.id

    if item.module == "recitation":
        parsed = AIRecitationPayload(**payload)
        rec = RecitationItem(
            profile_id=item.profile_id,
            title=parsed.title,
            subject=parsed.subject,
            age_group=item.age_group,
            content=parsed.content,
            mastery_stage=0,
            next_review_at=now,
        )
        db.add(rec)
        await db.flush()
        item.status = "published"
        item.published_target_type = "recitation_item"
        item.published_target_id = rec.id
        item.published_at = now
        return "recitation_item", rec.id

    if item.module == "math_switch":
        AIMathSwitchPayload(**payload)
        item.status = "published"
        item.published_target_type = "math_switch_pool"
        item.published_target_id = item.id
        item.published_at = now
        return "math_switch_pool", item.id

    if item.module == "brake":
        AIBrakeScenarioPayload(**payload)
        item.status = "published"
        item.published_target_type = "brake_scenario_pool"
        item.published_target_id = item.id
        item.published_at = now
        return "brake_scenario_pool", item.id

    raise AIServiceError(f"不支持发布模块：{item.module}", status_code=400)


def recompute_batch_status(batch: AIGenerationBatch) -> str:
    if batch.status == "failed":
        return "failed"
    items = batch.items or []
    if not items:
        return "archived"
    pub = sum(1 for i in items if i.status == "published")
    draft = sum(1 for i in items if i.status == "draft")
    if pub > 0 and draft == 0:
        return "published"
    if pub > 0 and draft > 0:
        return "partially_published"
    if draft > 0:
        return "draft"
    return "archived"


async def build_analysis_metrics_snapshot(
    db: AsyncSession,
    profile: ChildProfile,
    window_days: int = 30,
) -> dict[str, Any]:
    """Assemble comprehensive, JSON-serializable learner metrics snapshot for AI diagnosis."""
    from app.routers.parent import compute_parent_analytics
    from app.routers.plans import ensure_daily_plan

    analytics = await compute_parent_analytics(db, profile, window_days=window_days)
    plan = await ensure_daily_plan(db, profile)

    age_group = "junior" if profile.age <= 10 else "senior"
    now = datetime.now(timezone.utc)
    rec_res = await db.execute(
        select(RecitationItem).where(
            or_(RecitationItem.profile_id == profile.id, RecitationItem.profile_id.is_(None)),
            or_(RecitationItem.profile_id == profile.id, RecitationItem.age_group == age_group),
        )
    )
    due_recitations = 0
    for r in rec_res.scalars().all():
        nr = r.next_review_at
        if nr.tzinfo is None:
            nr = nr.replace(tzinfo=timezone.utc)
        if nr <= now:
            due_recitations += 1

    active_days = json.loads(plan.active_days_json or "[1,2,3,4,5,6,7]")
    plan_steps = [
        {
            "module": s.module,
            "phase": s.phase,
            "title": s.title,
            "target_minutes": s.target_minutes,
            "target_trials": s.target_trials,
            "enabled": s.enabled,
        }
        for s in sorted(plan.steps, key=lambda x: x.step_order)
    ]

    return {
        "profile": {
            "id": profile.id,
            "name": profile.name,
            "age": profile.age,
            "age_group": age_group,
            "theme_mode": profile.theme_mode,
            "current_mood": profile.current_mood,
            "daily_goal_minutes": profile.daily_goal_minutes,
            "calm_badges": profile.calm_badges,
            "focus_points": profile.focus_points,
        },
        "window_days": window_days,
        "overview": {
            "total_sessions": analytics["total_sessions"],
            "total_minutes": analytics["total_minutes"],
            "overall_accuracy_pct": analytics["overall_accuracy_pct"],
            "overall_impulsive_rate_pct": analytics["overall_impulsive_rate_pct"],
            "avg_rt_sd_ms": analytics["avg_rt_sd_ms"],
            "total_calm_breaks": analytics["total_calm_breaks"],
            "total_rage_clicks": analytics["total_rage_clicks"],
            "due_recitations_count": due_recitations,
        },
        "progress_deltas": analytics["progress_deltas"].model_dump(),
        "module_stats": [m.model_dump() for m in analytics["module_stats"]],
        "mood_correlations": [m.model_dump() for m in analytics["mood_correlations"]],
        "daily_summaries_recent": [d.model_dump() for d in analytics["daily_summaries"][-14:]],
        "current_daily_plan": {
            "title": plan.title,
            "preset_key": plan.preset_key,
            "preferred_time": plan.preferred_time,
            "active_days": active_days,
            "total_minutes": sum(s["target_minutes"] for s in plan_steps if s["enabled"]),
            "steps": plan_steps,
        },
    }


def validate_and_normalize_analysis(
    raw_obj: dict[str, Any],
    profile: ChildProfile,
) -> AILearnerAnalysisPayload:
    """Strictly validate and normalize AI learner analysis so exercise & plan prescriptions are always safe to apply."""
    valid_modules = {"brake", "reading", "math_switch", "recitation"}
    valid_phases = {"warmup", "core", "switch", "consolidate", "custom"}
    valid_statuses = {"strong", "steady", "needs_focus", "insufficient_data"}
    valid_presets = {"balanced", "anti_careless", "impulse_control", "light_recovery", "custom"}

    headline = str(raw_obj.get("headline") or "").strip()[:200]
    if len(headline) < 2:
        raise ValueError("AI 分析报告缺少核心总评 headline")

    overall_stage = str(raw_obj.get("overall_stage") or "稳步适应期").strip()[:60]
    strengths = [str(s).strip()[:220] for s in (raw_obj.get("strengths") or []) if str(s).strip()][:5]
    risk_signals = [str(s).strip()[:220] for s in (raw_obj.get("risk_signals") or []) if str(s).strip()][:5]

    module_insights: list[AIAnalysisModuleInsight] = []
    seen_mods: set[str] = set()
    for mi in raw_obj.get("module_insights") or []:
        if not isinstance(mi, dict):
            continue
        mod = str(mi.get("module") or "").strip()
        if mod not in valid_modules or mod in seen_mods:
            continue
        st = str(mi.get("status") or "steady").strip()
        if st not in valid_statuses:
            st = "steady"
        summary = str(mi.get("summary") or "").strip()[:320]
        next_action = str(mi.get("next_action") or "").strip()[:240]
        if len(summary) >= 2 and len(next_action) >= 2:
            module_insights.append(
                AIAnalysisModuleInsight(
                    module=mod,
                    status=st,
                    summary=summary,
                    next_action=next_action,
                )
            )
            seen_mods.add(mod)

    rec_exercises: list[AIAnalysisExerciseRecommendation] = []
    for ex in raw_obj.get("recommended_exercises") or []:
        if not isinstance(ex, dict):
            continue
        mod = str(ex.get("module") or "").strip()
        if mod not in valid_modules:
            continue
        tpl = MODULE_TEMPLATES[mod]
        subj = str(ex.get("subject") or tpl["default_subject"]).strip()[:32] or tpl["default_subject"]
        topic = str(ex.get("topic") or "").strip()[:160]
        if not topic:
            continue
        diff = max(1, min(5, int(ex.get("difficulty") or (2 if profile.age <= 10 else 3))))
        cnt = max(1, min(tpl["max_count"], int(ex.get("count") or tpl["default_count"])))
        rationale = str(ex.get("rationale") or "结合近期训练表现的针对性巩固。").strip()[:320]
        user_inst = str(ex.get("user_instruction") or "").strip()[:800]
        rec_exercises.append(
            AIAnalysisExerciseRecommendation(
                module=mod,
                subject=subj,
                topic=topic,
                difficulty=diff,
                count=cnt,
                rationale=rationale,
                user_instruction=user_inst,
            )
        )
        if len(rec_exercises) >= 4:
            break

    raw_plan = raw_obj.get("recommended_plan") if isinstance(raw_obj.get("recommended_plan"), dict) else {}
    preset_key = str(raw_plan.get("recommended_preset_key") or "balanced").strip()
    if preset_key not in valid_presets:
        preset_key = "balanced"

    raw_days = raw_plan.get("active_days") or [1, 2, 3, 4, 5, 6]
    active_days = sorted({int(d) for d in raw_days if isinstance(d, (int, float, str)) and str(d).isdigit() and 1 <= int(d) <= 7})
    if not active_days:
        active_days = [1, 2, 3, 4, 5, 6]

    steps: list[DailyPlanStepInput] = []
    for st in raw_plan.get("steps") or []:
        if not isinstance(st, dict):
            continue
        mod = str(st.get("module") or "").strip()
        if mod not in valid_modules:
            continue
        phase = str(st.get("phase") or "core").strip()
        if phase not in valid_phases:
            phase = "core"
        title = str(st.get("title") or MODULE_TEMPLATES[mod]["label"]).strip()[:80]
        mins = max(1, min(20, int(st.get("target_minutes") or 3)))
        trials = max(1, min(40, int(st.get("target_trials") or 8)))
        note = str(st.get("note") or "").strip()[:240]
        enabled = bool(st.get("enabled", True))
        steps.append(
            DailyPlanStepInput(
                module=mod,
                phase=phase,
                title=title,
                target_minutes=mins,
                target_trials=trials,
                note=note,
                enabled=enabled,
            )
        )
        if len(steps) >= 6:
            break

    # Safe fallback to scientific age-calibrated preset if AI returned no valid steps
    if not steps or not any(s.enabled for s in steps):
        fallback_key = preset_key if preset_key != "custom" else "balanced"
        preset = get_preset_by_key(profile.age, fallback_key) or get_preset_by_key(profile.age, "balanced")
        assert preset is not None
        steps = [
            DailyPlanStepInput(
                module=s["module"],
                phase=s["phase"],
                title=s["title"],
                target_minutes=s["target_minutes"],
                target_trials=s["target_trials"],
                note=s["note"],
                enabled=True,
            )
            for s in preset["steps"]
        ]

    coaching_tips = [
        str(t).strip()[:220] for t in (raw_plan.get("parent_coaching_tips") or []) if str(t).strip()
    ][:4]

    plan_rec = AIAnalysisPlanRecommendation(
        recommended_preset_key=preset_key,
        title=str(raw_plan.get("title") or f"AI 定制：{profile.name}科学专注计划").strip()[:100],
        preferred_time=str(raw_plan.get("preferred_time") or "放学后 17:30").strip()[:48],
        active_days=active_days,
        science_note=str(raw_plan.get("science_note") or "基于近期训练表现与 80% 胜任区原则生成的每日节奏。").strip()[:500],
        parent_coaching_tips=coaching_tips,
        steps=steps,
    )

    return AILearnerAnalysisPayload(
        headline=headline,
        overall_stage=overall_stage,
        strengths=strengths,
        risk_signals=risk_signals,
        module_insights=module_insights,
        recommended_exercises=rec_exercises,
        recommended_plan=plan_rec,
    )
