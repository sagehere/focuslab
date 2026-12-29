import os
import pytest
from httpx import ASGITransport, AsyncClient

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_focuslab.db"
os.environ["PARENT_PIN"] = "1234"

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


@pytest.mark.asyncio
async def test_health_and_seeded_profiles():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.get("/api/health")
        assert res.status_code == 200
        assert res.json()["status"] == "ok"

        profiles = await client.get("/api/profiles")
        assert profiles.status_code == 200
        data = profiles.json()
        assert len(data) == 2
        assert {p["theme_mode"] for p in data} == {"explorer", "lab"}


@pytest.mark.asyncio
async def test_mood_adjustment_and_adaptive_staircase():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Create a 13yo child
        p_res = await client.post("/api/profiles", json={"name": "小宇", "age": 13, "daily_goal_minutes": 15})
        assert p_res.status_code == 201
        profile_id = p_res.json()["id"]
        assert p_res.json()["theme_mode"] == "lab"

        # Check in frustrated mood -> should drop starting difficulty by 1
        mood_res = await client.post(f"/api/profiles/{profile_id}/mood", json={"mood": "frustrated"})
        assert mood_res.status_code == 200

        start_res = await client.post(
            "/api/training/sessions/start",
            json={"profile_id": profile_id, "module": "brake"},
        )
        assert start_res.status_code == 200
        start_data = start_res.json()
        assert start_data["mood_adjusted"] is True
        assert start_data["recommended_difficulty"] == 1
        session_id = start_data["session_id"]

        # 3 consecutive correct -> difficulty steps up to 2
        for idx in range(1, 4):
            t = await client.post(
                f"/api/training/sessions/{session_id}/trial",
                json={
                    "trial_index": idx,
                    "difficulty": 1,
                    "is_correct": True,
                    "is_impulsive_error": False,
                    "reaction_time_ms": 420 + idx * 15,
                },
            )
            assert t.status_code == 200
        assert t.json()["next_difficulty"] == 2

        # 3 consecutive wrong -> difficulty drops & suggests calm break
        for idx in range(4, 7):
            t = await client.post(
                f"/api/training/sessions/{session_id}/trial",
                json={
                    "trial_index": idx,
                    "difficulty": 2,
                    "is_correct": False,
                    "is_impulsive_error": True,
                    "reaction_time_ms": 210,
                },
            )
            assert t.status_code == 200
        assert t.json()["next_difficulty"] == 1
        assert t.json()["suggest_calm_break"] is True

        # End session
        end_res = await client.post(
            f"/api/training/sessions/{session_id}/end",
            json={
                "final_difficulty": 1,
                "calm_breaks_used": 1,
                "rage_click_events": 1,
                "duration_seconds": 180,
            },
        )
        assert end_res.status_code == 200
        summary = end_res.json()
        assert summary["calm_badges_earned"] == 1
        assert summary["rt_sd_ms"] is not None

        # Verify parent dashboard
        unauth = await client.get(f"/api/parent/dashboard/{profile_id}", headers={"X-Parent-Pin": "9999"})
        assert unauth.status_code == 401

        dash = await client.get(f"/api/parent/dashboard/{profile_id}", headers={"X-Parent-Pin": "1234"})
        assert dash.status_code == 200
        d = dash.json()
        assert d["total_sessions"] == 1
        assert d["total_calm_breaks"] == 1
        assert d["total_rage_clicks"] == 1


@pytest.mark.asyncio
async def test_recitation_and_custom_reading_question():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # List reading questions
        rq = await client.get("/api/training/reading-questions?age_group=junior")
        assert rq.status_code == 200
        assert len(rq.json()) >= 4

        # Add custom reading question
        custom_res = await client.post(
            "/api/parent/reading-questions",
            headers={"X-Parent-Pin": "1234"},
            json={
                "age_group": "junior",
                "subject": "数学",
                "difficulty": 2,
                "segments": [
                    {"text": "选择", "is_trap": False},
                    {"text": "错误", "is_trap": True},
                    {"text": "的算式：", "is_trap": False},
                ],
                "options": ["2+2=4", "3+5=9"],
                "correct_option_index": 1,
                "explanation": "注意问的是错误的算式。",
                "lock_seconds": 5,
            },
        )
        assert custom_res.status_code == 201

        # Create and review recitation item
        rec_res = await client.post(
            "/api/recitation",
            json={
                "title": "《静夜思》",
                "subject": "语文",
                "age_group": "junior",
                "content": "床前明月光，疑是地上霜。\n举头望明月，低头思故乡。",
            },
        )
        assert rec_res.status_code == 201
        rec_id = rec_res.json()["id"]

        rev = await client.post(
            f"/api/recitation/{rec_id}/review",
            json={"quality": 2, "stage_completed": 2},
        )
        assert rev.status_code == 200
        assert rev.json()["repetitions"] == 1
        assert rev.json()["mastery_stage"] == 2


@pytest.mark.asyncio
async def test_scientific_daily_plan_customization_and_session_sync():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Presets are age-calibrated
        junior_presets = await client.get("/api/plans/presets?age=9")
        senior_presets = await client.get("/api/plans/presets?age=14")
        assert junior_presets.status_code == 200
        assert senior_presets.status_code == 200
        assert len(junior_presets.json()) == 4
        assert junior_presets.json()[0]["total_minutes"] < senior_presets.json()[0]["total_minutes"]

        # 2. Seeded profile has a balanced scientific default plan
        profiles = (await client.get("/api/profiles")).json()
        profile_id = profiles[0]["id"]
        plan_res = await client.get(f"/api/plans/{profile_id}?plan_date=2026-12-29")
        assert plan_res.status_code == 200
        plan = plan_res.json()
        assert plan["preset_key"] == "balanced"
        assert plan["science_evaluation"]["grade"] == "科学均衡"
        assert len(plan["steps"]) == 4
        assert plan["steps"][0]["module"] == "brake"

        # 3. Completing a brake session automatically marks step 1 completed
        start = await client.post(
            "/api/training/sessions/start",
            json={"profile_id": profile_id, "module": "brake"},
        )
        sid = start.json()["session_id"]
        await client.post(
            f"/api/training/sessions/{sid}/trial",
            json={"trial_index": 1, "difficulty": 1, "is_correct": True, "reaction_time_ms": 380},
        )
        end = await client.post(
            f"/api/training/sessions/{sid}/end",
            json={
                "final_difficulty": 1,
                "calm_breaks_used": 0,
                "rage_click_events": 0,
                "duration_seconds": 180,
                "plan_step_id": plan["steps"][0]["id"],
                "plan_date": "2026-12-29",
            },
        )
        assert end.status_code == 200

        plan_after = (await client.get(f"/api/plans/{profile_id}?plan_date=2026-12-29")).json()
        assert plan_after["completed_steps"] == 1
        assert plan_after["steps"][0]["today_status"] == "completed"
        assert plan_after["streak_days"] == 1

        # 4. Customize plan: reorder, edit minutes/trials, keep existing step 1 ID so checkin persists
        step0 = plan_after["steps"][0]
        step2 = plan_after["steps"][2]
        update_res = await client.put(
            f"/api/plans/{profile_id}?plan_date=2026-12-29",
            json={
                "title": "我的考前稳算定制计划",
                "preset_key": "custom",
                "preferred_time": "晚饭后 19:30",
                "active_days": [1, 2, 3, 4, 5],
                "science_note": "先稳住手，再专攻变号算术。",
                "steps": [
                    {
                        "id": step0["id"],
                        "module": "brake",
                        "phase": "warmup",
                        "title": "2 分钟静心刹车",
                        "target_minutes": 2,
                        "target_trials": 8,
                        "note": "热身用",
                        "enabled": True,
                    },
                    {
                        "id": step2["id"],
                        "module": "math_switch",
                        "phase": "core",
                        "title": "高频变号强化",
                        "target_minutes": 6,
                        "target_trials": 16,
                        "note": "注意加减号",
                        "enabled": True,
                    },
                    {
                        "module": "recitation",
                        "phase": "consolidate",
                        "title": "轻松背古诗",
                        "target_minutes": 3,
                        "target_trials": 1,
                        "note": "",
                        "enabled": True,
                    },
                ],
            },
        )
        assert update_res.status_code == 200
        customized = update_res.json()
        assert customized["is_customized"] is True
        assert customized["title"] == "我的考前稳算定制计划"
        assert customized["total_planned_minutes"] == 11
        assert customized["steps"][0]["today_status"] == "completed"
        assert customized["steps"][1]["target_trials"] == 16

        # 5. Skip step 2 for today and restore it
        skip_res = await client.post(
            f"/api/plans/{profile_id}/steps/{customized['steps'][1]['id']}/status",
            json={"status": "skipped", "plan_date": "2026-12-29"},
        )
        assert skip_res.status_code == 200
        assert skip_res.json()["steps"][1]["today_status"] == "skipped"

        restore_res = await client.post(
            f"/api/plans/{profile_id}/steps/{customized['steps'][1]['id']}/status",
            json={"status": "pending", "plan_date": "2026-12-29"},
        )
        assert restore_res.status_code == 200
        assert restore_res.json()["steps"][1]["today_status"] == "pending"

        # 6. Mood check-in tired -> suggests light mode; applying light_recovery preset works
        await client.post(f"/api/profiles/{profile_id}/mood", json={"mood": "tired"})
        tired_plan = (await client.get(f"/api/plans/{profile_id}?plan_date=2026-12-29")).json()
        assert tired_plan["mood_advice"]["suggest_light_mode"] is True

        light_res = await client.post(
            f"/api/plans/{profile_id}/apply-preset?plan_date=2026-12-29",
            json={"preset_key": "light_recovery"},
        )
        assert light_res.status_code == 200
        assert light_res.json()["preset_key"] == "light_recovery"
        assert light_res.json()["total_planned_minutes"] == 8
