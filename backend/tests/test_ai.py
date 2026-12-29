import json
import os
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_focuslab.db"
os.environ["PARENT_PIN"] = "1234"

from app.ai_service import extract_json_payload, validate_and_normalize_item
from app.database import AsyncSessionLocal, Base, engine
from app.main import app
from app.seed import seed_initial_data


@pytest.fixture(autouse=True)
async def setup_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSessionLocal() as db:
        await seed_initial_data(db)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


def test_extract_json_handles_think_tags_and_fences():
    raw = """<think>Let me craft two math questions carefully.</think>
```json
{"items": [{"a": 12, "b": 5, "op": "+", "answer": 17}]}
```"""
    parsed = extract_json_payload(raw)
    assert len(parsed["items"]) == 1
    assert parsed["items"][0]["answer"] == 17


def test_math_validator_auto_corrects_llm_arithmetic_error():
    title, subj, diff, tags, payload, notes = validate_and_normalize_item(
        module="math_switch",
        raw_item={
            "title": "退位减法",
            "a": 43,
            "b": 18,
            "op": "-",
            "answer": 35,  # intentionally wrong LLM arithmetic!
            "choices": [35, 61, 35, 24],  # duplicate and missing real answer 25
            "trap_type": "退位借1易错",
            "hint": "个位不够减要借1",
        },
        age_group="junior",
        default_subject="数学",
        default_difficulty=2,
        prev_op="+",
    )
    assert subj == "数学"
    assert diff == 2
    assert payload["answer"] == 25
    assert 25 in payload["choices"]
    assert len(set(payload["choices"])) == 4
    assert payload["switched_from_prev"] is True
    assert any("自动修正" in n for n in notes)


def test_brake_validator_clamps_unsafe_timing_and_dedups_cues():
    title, _, _, _, payload, notes = validate_and_normalize_item(
        module="brake",
        raw_item={
            "title": "极速测试",
            "rule_summary": "看到绿灯词就按，红灯词立刻刹住",
            "go_cues": ["通行", "绿灯", "安全", "安全"],
            "stop_cues": ["红灯", "通行", "警报", "禁止"],  # "通行" overlaps with go_cues
            "stop_ratio": 0.9,  # unsafe -> should clamp to 0.42
            "ssd_ms": 50,  # unsafe -> should clamp to 160
            "response_window_ms": 400,  # unsafe -> should clamp to 1050
        },
        age_group="junior",
        default_subject="专注力训练",
        default_difficulty=2,
    )
    assert title == "极速测试"
    assert payload["stop_ratio"] == 0.42
    assert payload["ssd_ms"] == 160
    assert payload["response_window_ms"] == 1050
    assert "通行" not in payload["stop_cues"]
    assert any("安全区间" in n for n in notes)


@pytest.mark.asyncio
async def test_ai_config_crud_and_pin_protection():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Unauthorized without PIN
        unauth = await client.get("/api/ai/config")
        assert unauth.status_code == 401

        headers = {"X-Parent-Pin": "1234"}
        cfg = await client.get("/api/ai/config", headers=headers)
        assert cfg.status_code == 200
        assert len(cfg.json()["presets"]) >= 5

        # Update config with API key
        upd = await client.put(
            "/api/ai/config",
            headers=headers,
            json={
                "enabled": True,
                "provider_name": "DeepSeek",
                "base_url": "https://api.deepseek.com/v1",
                "api_key": "sk-test-1234567890abcd",
                "model": "deepseek-chat",
                "temperature": 0.6,
                "timeout_seconds": 45,
                "max_tokens": 2400,
            },
        )
        assert upd.status_code == 200
        data = upd.json()
        assert data["is_ready"] is True
        assert data["has_api_key"] is True
        assert "1234567890" not in data["api_key_masked"]
        assert data["api_key_masked"].startswith("sk-t")
        assert data["api_key_masked"].endswith("abcd")

        # Updating without api_key preserves existing key
        upd2 = await client.put(
            "/api/ai/config",
            headers=headers,
            json={
                "enabled": True,
                "provider_name": "DeepSeek",
                "base_url": "https://api.deepseek.com/v1",
                "model": "deepseek-chat",
                "temperature": 0.5,
                "timeout_seconds": 50,
                "max_tokens": 2400,
            },
        )
        assert upd2.status_code == 200
        assert upd2.json()["has_api_key"] is True

        # Test connection with mocked upstream chat call
        mock_test = AsyncMock(
            return_value={
                "ok": True,
                "latency_ms": 182,
                "model_used": "deepseek-chat",
                "endpoint": "https://api.deepseek.com/v1/chat/completions",
                "message": "连接成功！",
            }
        )
        with patch("app.routers.ai.test_openai_compatible_connection", mock_test):
            test_res = await client.post("/api/ai/config/test", headers=headers, json={})
            assert test_res.status_code == 200
            assert test_res.json()["ok"] is True
            assert test_res.json()["latency_ms"] == 182


@pytest.mark.asyncio
async def test_full_ai_generation_review_publish_and_child_consumption():
    headers = {"X-Parent-Pin": "1234"}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        profiles = (await client.get("/api/profiles")).json()
        junior_id = next(p["id"] for p in profiles if p["age"] <= 10)

        # Configure AI service
        await client.put(
            "/api/ai/config",
            headers=headers,
            json={
                "enabled": True,
                "provider_name": "Test OpenAI",
                "base_url": "https://api.example.com/v1",
                "api_key": "sk-mock-key-123456",
                "model": "gpt-4o-mini",
            },
        )

        # 1. Prompt preview includes diagnostic context & schema
        prev = await client.post(
            "/api/ai/prompts/preview",
            headers=headers,
            json={
                "profile_id": junior_id,
                "module": "reading",
                "subject": "数学",
                "topic": "单位换算陷阱",
                "difficulty": 2,
                "count": 2,
            },
        )
        assert prev.status_code == 200
        assert "审题舱" in prev.json()["system_prompt"]
        assert prev.json()["diagnostic_context"]["profile_id"] == junior_id

        # 2. Generate READING exercises -> review/edit -> publish -> visible in /api/training/reading-questions
        reading_mock = AsyncMock(
            return_value={
                "content": json.dumps(
                    {
                        "items": [
                            {
                                "title": "分米与厘米换算",
                                "subject": "数学",
                                "difficulty": 2,
                                "trap_type": "单位换算",
                                "segments": [
                                    {"text": "一支铅笔长 ", "is_trap": False},
                                    {"text": "2分米", "is_trap": True},
                                    {"text": "，用去 ", "is_trap": False},
                                    {"text": "4厘米", "is_trap": True},
                                    {"text": "，还剩多少", "is_trap": False},
                                    {"text": "厘米", "is_trap": True},
                                    {"text": "？", "is_trap": False},
                                ],
                                "options": ["16厘米", "2厘米", "24厘米", "160厘米"],
                                "correct_option_index": 0,
                                "explanation": "2分米 = 20厘米，20 - 4 = 16厘米。",
                                "lock_seconds": 5,
                                "tags": ["单位换算"],
                            },
                            {
                                "title": "多余的待剔除题",
                                "subject": "数学",
                                "difficulty": 2,
                                "trap_type": "否定词",
                                "segments": [
                                    {"text": "下面哪个数", "is_trap": False},
                                    {"text": "不是", "is_trap": True},
                                    {"text": "偶数？", "is_trap": False},
                                ],
                                "options": ["2", "4", "7", "8"],
                                "correct_option_index": 2,
                                "explanation": "7 是奇数不是偶数。",
                                "lock_seconds": 5,
                            },
                        ]
                    },
                    ensure_ascii=False,
                ),
                "model": "gpt-4o-mini",
                "endpoint": "https://api.example.com/v1/chat/completions",
                "latency_ms": 620,
                "prompt_tokens": 500,
                "completion_tokens": 280,
            }
        )
        with patch("app.routers.ai.call_openai_compatible_chat", reading_mock):
            gen_r = await client.post(
                "/api/ai/generate",
                headers=headers,
                json={
                    "profile_id": junior_id,
                    "module": "reading",
                    "subject": "数学",
                    "topic": "单位换算",
                    "difficulty": 2,
                    "count": 2,
                },
            )
        assert gen_r.status_code == 201
        batch = gen_r.json()
        assert batch["status"] == "draft"
        assert len(batch["items"]) == 2
        keep_id = batch["items"][0]["id"]
        reject_id = batch["items"][1]["id"]

        # Parent rejects second draft
        rej = await client.post(
            f"/api/ai/exercises/{reject_id}/status",
            headers=headers,
            json={"status": "rejected"},
        )
        assert rej.status_code == 200
        assert rej.json()["status"] == "rejected"

        # Parent edits first draft explanation
        edited_payload = dict(batch["items"][0]["payload"])
        edited_payload["explanation"] = "家长微调解析：2分米=20厘米，20-4=16厘米。"
        edit_res = await client.put(
            f"/api/ai/exercises/{keep_id}",
            headers=headers,
            json={"payload": edited_payload},
        )
        assert edit_res.status_code == 200
        assert "家长微调" in edit_res.json()["payload"]["explanation"]

        # Publish remaining draft
        pub_r = await client.post(
            f"/api/ai/batches/{batch['id']}/publish",
            headers=headers,
            json={"exercise_ids": [keep_id]},
        )
        assert pub_r.status_code == 200
        assert pub_r.json()["published_count"] == 1

        # Verify child reading-questions endpoint returns it first!
        rqs = (await client.get("/api/training/reading-questions?age_group=junior")).json()
        assert rqs[0]["is_custom"] is True
        assert "家长微调" in rqs[0]["explanation"]

        # 3. Generate MATH_SWITCH with auto_publish=True -> verify arithmetic auto-fix & child endpoint
        math_mock = AsyncMock(
            return_value={
                "content": json.dumps(
                    {
                        "items": [
                            {
                                "title": "进位加",
                                "a": 27,
                                "b": 15,
                                "op": "+",
                                "answer": 42,
                                "choices": [42, 12, 32, 43],
                                "trap_type": "进位",
                                "hint": "个位7+5进1",
                                "difficulty": 2,
                            },
                            {
                                "title": "退位减",
                                "a": 51,
                                "b": 19,
                                "op": "-",
                                "answer": 42,  # wrong, backend must auto-correct to 32!
                                "choices": [42, 70, 31, 33],
                                "trap_type": "减法看成加法",
                                "hint": "注意已切换为减号",
                                "difficulty": 2,
                            },
                        ]
                    },
                    ensure_ascii=False,
                ),
                "model": "gpt-4o-mini",
                "endpoint": "https://api.example.com/v1/chat/completions",
                "latency_ms": 480,
                "prompt_tokens": 410,
                "completion_tokens": 190,
            }
        )
        with patch("app.routers.ai.call_openai_compatible_chat", math_mock):
            gen_m = await client.post(
                "/api/ai/generate",
                headers=headers,
                json={
                    "profile_id": junior_id,
                    "module": "math_switch",
                    "subject": "数学",
                    "difficulty": 2,
                    "count": 2,
                    "auto_publish": True,
                },
            )
        assert gen_m.status_code == 201
        assert gen_m.json()["status"] == "published"

        math_pool = (
            await client.get(f"/api/training/math-exercises?age_group=junior&profile_id={junior_id}")
        ).json()
        assert len(math_pool) == 2
        sub_item = next(m for m in math_pool if m["op"] == "-")
        assert sub_item["answer"] == 32
        assert 32 in sub_item["choices"]
        assert sub_item["switched_from_prev"] is True

        # 4. Generate RECITATION & BRAKE -> publish -> verify child endpoints
        rec_mock = AsyncMock(
            return_value={
                "content": json.dumps(
                    {
                        "items": [
                            {
                                "title": "《山行》杜牧",
                                "subject": "语文",
                                "difficulty": 2,
                                "content": "远上寒山石径斜，白云生处有人家。\n停车坐爱枫林晚，霜叶红于二月花。",
                                "memory_tip": "先看远山白云，再停步看红叶。",
                                "key_points": ["石径斜", "坐爱枫林晚"],
                            }
                        ]
                    },
                    ensure_ascii=False,
                ),
                "model": "gpt-4o-mini",
                "endpoint": "https://api.example.com/v1/chat/completions",
                "latency_ms": 510,
                "prompt_tokens": 390,
                "completion_tokens": 160,
            }
        )
        with patch("app.routers.ai.call_openai_compatible_chat", rec_mock):
            gen_rec = await client.post(
                "/api/ai/generate",
                headers=headers,
                json={
                    "profile_id": junior_id,
                    "module": "recitation",
                    "subject": "语文",
                    "difficulty": 2,
                    "count": 1,
                    "auto_publish": True,
                },
            )
        assert gen_rec.status_code == 201
        recs = (await client.get(f"/api/recitation?profile_id={junior_id}&age_group=junior")).json()
        assert any(r["title"] == "《山行》杜牧" for r in recs)

        brake_mock = AsyncMock(
            return_value={
                "content": json.dumps(
                    {
                        "items": [
                            {
                                "title": "太空陨石拦截站",
                                "rule_summary": "看到绿灯航道快按，出现陨石警报立刻刹停！",
                                "go_label": "航道安全 · 点！",
                                "stop_label": "陨石警报 · 刹住！",
                                "go_cues": ["安全航道", "能量补给", "星际绿灯", "护盾就绪"],
                                "stop_cues": ["陨石警报", "黑洞禁区", "危险障碍"],
                                "stop_ratio": 0.34,
                                "ssd_ms": 230,
                                "response_window_ms": 1450,
                                "coaching_tip": "手指轻放按键，留半拍确认。",
                                "difficulty": 2,
                            }
                        ]
                    },
                    ensure_ascii=False,
                ),
                "model": "gpt-4o-mini",
                "endpoint": "https://api.example.com/v1/chat/completions",
                "latency_ms": 490,
                "prompt_tokens": 380,
                "completion_tokens": 175,
            }
        )
        with patch("app.routers.ai.call_openai_compatible_chat", brake_mock):
            gen_b = await client.post(
                "/api/ai/generate",
                headers=headers,
                json={
                    "profile_id": junior_id,
                    "module": "brake",
                    "subject": "专注力训练",
                    "difficulty": 2,
                    "count": 1,
                    "auto_publish": True,
                },
            )
        assert gen_b.status_code == 201
        scenarios = (
            await client.get(f"/api/training/brake-scenarios?age_group=junior&profile_id={junior_id}")
        ).json()
        assert len(scenarios) == 1
        assert scenarios[0]["title"] == "太空陨石拦截站"

        # 5. Batches history lists all 4 generated batches
        batches = (await client.get(f"/api/ai/batches?profile_id={junior_id}", headers=headers)).json()
        assert len(batches) == 4

        # 6. Deleting a published reading exercise removes its ReadingQuestion too
        del_res = await client.delete(f"/api/ai/exercises/{keep_id}", headers=headers)
        assert del_res.status_code == 204
        rqs_after = (await client.get("/api/training/reading-questions?age_group=junior")).json()
        assert not any("家长微调" in q["explanation"] for q in rqs_after)


@pytest.mark.asyncio
async def test_parent_analytics_charts_and_ai_learner_analysis_closed_loop():
    headers = {"X-Parent-Pin": "1234"}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        profiles = (await client.get("/api/profiles")).json()
        profile_id = profiles[0]["id"]

        # Create 4 training sessions across moods and modules to trigger progress_deltas & mood_correlations
        session_specs = [
            ("tired", "brake", [(False, True, 220), (True, False, 520), (True, False, 490)]),
            ("calm", "reading", [(True, False, 3200), (False, False, 4100), (True, False, 3400)]),
            ("energetic", "math_switch", [(True, False, 900), (True, False, 860), (True, False, 820)]),
            ("calm", "brake", [(True, False, 410), (True, False, 420), (True, False, 430)]),
        ]
        for mood, mod, trials in session_specs:
            await client.post(f"/api/profiles/{profile_id}/mood", json={"mood": mood})
            st = await client.post("/api/training/sessions/start", json={"profile_id": profile_id, "module": mod})
            sid = st.json()["session_id"]
            for idx, (ok, imp, rt) in enumerate(trials, start=1):
                await client.post(
                    f"/api/training/sessions/{sid}/trial",
                    json={
                        "trial_index": idx,
                        "difficulty": 2,
                        "is_correct": ok,
                        "is_impulsive_error": imp,
                        "reaction_time_ms": rt,
                    },
                )
            await client.post(
                f"/api/training/sessions/{sid}/end",
                json={"final_difficulty": 2, "calm_breaks_used": 0, "rage_click_events": 0, "duration_seconds": 180},
            )

        # 1. Verify rich dashboard analytics for interactive charts
        dash_res = await client.get(f"/api/parent/dashboard/{profile_id}?days=30", headers=headers)
        assert dash_res.status_code == 200
        dash = dash_res.json()
        assert dash["window_days"] == 30
        assert dash["total_sessions"] == 4
        assert len(dash["daily_summaries"]) >= 1
        assert len(dash["mood_correlations"]) == 3
        assert dash["progress_deltas"]["comparable"] is True
        assert dash["progress_deltas"]["accuracy_delta_pct"] > 0

        # 2. Configure AI service and preview analysis prompt
        await client.put(
            "/api/ai/config",
            headers=headers,
            json={
                "enabled": True,
                "provider_name": "Mock AI",
                "base_url": "https://api.example.com/v1",
                "api_key": "sk-test-analysis-9999",
                "model": "gpt-4o-mini",
            },
        )
        prev = await client.post(
            "/api/ai/analysis/preview",
            headers=headers,
            json={"profile_id": profile_id, "window_days": 30, "parent_focus_note": "最近数学总看漏单位"},
        )
        assert prev.status_code == 200
        assert "最近数学总看漏单位" in prev.json()["user_prompt"]
        assert prev.json()["metrics_snapshot"]["overview"]["total_sessions"] == 4

        # 3. Generate AI analysis report
        analysis_mock = AsyncMock(
            return_value={
                "content": json.dumps(
                    {
                        "headline": "近期正确率显著提升，审题单位细节仍需强化。",
                        "overall_stage": "稳步上升期",
                        "strengths": ["刹车舱与稳算舱近期均达到较高正确率。"],
                        "risk_signals": ["疲惫状态下易出现冲动抢跑。"],
                        "module_insights": [
                            {
                                "module": "reading",
                                "status": "needs_focus",
                                "summary": "审题舱对单位换算仍有失误。",
                                "next_action": "未来一周强化米/厘米单位换算与否定词圈画。",
                            }
                        ],
                        "recommended_exercises": [
                            {
                                "module": "reading",
                                "subject": "数学",
                                "topic": "长度单位换算陷阱",
                                "difficulty": 2,
                                "count": 3,
                                "rationale": "针对审题舱易漏看单位的问题进行专项强化。",
                                "user_instruction": "重点出米和厘米混合换算的题，每题 2 个单位陷阱词。",
                            }
                        ],
                        "recommended_plan": {
                            "recommended_preset_key": "anti_careless",
                            "title": "AI 建议：稳审防粗心 12 分钟计划",
                            "preferred_time": "放学后 17:30",
                            "active_days": [1, 2, 3, 4, 5, 6],
                            "science_note": "先刹车热身再攻审题与稳算。",
                            "parent_coaching_tips": ["做题前先圈出单位词。"],
                            "steps": [
                                {
                                    "module": "brake",
                                    "phase": "warmup",
                                    "title": "静心刹车热身",
                                    "target_minutes": 3,
                                    "target_trials": 10,
                                    "note": "先稳住手",
                                    "enabled": True,
                                },
                                {
                                    "module": "reading",
                                    "phase": "core",
                                    "title": "单位审题专攻",
                                    "target_minutes": 5,
                                    "target_trials": 5,
                                    "note": "圈出单位再算",
                                    "enabled": True,
                                },
                                {
                                    "module": "math_switch",
                                    "phase": "switch",
                                    "title": "变号稳算巩固",
                                    "target_minutes": 4,
                                    "target_trials": 10,
                                    "note": "看清加减号",
                                    "enabled": True,
                                },
                            ],
                        },
                    },
                    ensure_ascii=False,
                ),
                "model": "gpt-4o-mini",
                "endpoint": "https://api.example.com/v1/chat/completions",
                "latency_ms": 740,
                "prompt_tokens": 680,
                "completion_tokens": 410,
            }
        )
        with patch("app.routers.ai.call_openai_compatible_chat", analysis_mock):
            gen_ana = await client.post(
                "/api/ai/analysis/generate",
                headers=headers,
                json={"profile_id": profile_id, "window_days": 30, "parent_focus_note": "最近数学总看漏单位"},
            )
        assert gen_ana.status_code == 201
        ana = gen_ana.json()
        assert ana["analysis"]["overall_stage"] == "稳步上升期"
        assert len(ana["analysis"]["recommended_exercises"]) == 1
        assert ana["plan_science_evaluation"]["total_minutes"] == 12

        # 4. List historical analyses
        listed = await client.get(f"/api/ai/analysis/{profile_id}", headers=headers)
        assert listed.status_code == 200
        assert len(listed.json()) == 1

        # 5. Verify AI exercise generation prompt automatically incorporates latest AI analysis!
        ex_prev = await client.post(
            "/api/ai/prompts/preview",
            headers=headers,
            json={"profile_id": profile_id, "module": "reading", "subject": "数学", "difficulty": 2, "count": 2},
        )
        assert ex_prev.status_code == 200
        assert ex_prev.json()["diagnostic_context"]["latest_analysis_id"] == ana["id"]
        assert "未来一周强化米/厘米单位换算" in ex_prev.json()["user_prompt"]

        # 6. Verify recommended plan can be directly adopted via PUT /api/plans/{profile_id}
        rec_plan = ana["analysis"]["recommended_plan"]
        apply_res = await client.put(
            f"/api/plans/{profile_id}",
            json={
                "title": rec_plan["title"],
                "preset_key": rec_plan["recommended_preset_key"],
                "preferred_time": rec_plan["preferred_time"],
                "active_days": rec_plan["active_days"],
                "science_note": rec_plan["science_note"],
                "steps": rec_plan["steps"],
            },
        )
        assert apply_res.status_code == 200
        assert apply_res.json()["title"] == "AI 建议：稳审防粗心 12 分钟计划"
        assert apply_res.json()["total_planned_minutes"] == 12

