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
