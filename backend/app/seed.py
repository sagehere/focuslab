import json
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ChildProfile, ReadingQuestion, RecitationItem

SEED_READING_QUESTIONS = [
    # ---------- 7-10 岁 (junior) ----------
    {
        "age_group": "junior",
        "subject": "数学",
        "difficulty": 1,
        "segments": [
            {"text": "一根绳子长 ", "is_trap": False},
            {"text": "2米", "is_trap": True},
            {"text": "，第一次剪去 ", "is_trap": False},
            {"text": "40厘米", "is_trap": True},
            {"text": "，还剩下多少", "is_trap": False},
            {"text": "厘米", "is_trap": True},
            {"text": "？", "is_trap": False},
        ],
        "options": ["160厘米", "38厘米", "16厘米", "240厘米"],
        "correct_option_index": 0,
        "explanation": "陷阱在单位不统一：2米 = 200厘米，200 - 40 = 160厘米。",
        "lock_seconds": 5,
    },
    {
        "age_group": "junior",
        "subject": "语文",
        "difficulty": 1,
        "segments": [
            {"text": "下列词语中，书写", "is_trap": False},
            {"text": "不正确", "is_trap": True},
            {"text": "的一项是哪一个？", "is_trap": False},
        ],
        "options": ["已经", "自己", "兴高采列", "春暖花开"],
        "correct_option_index": 2,
        "explanation": "注意题目问的是“不正确”！“兴高采烈”被写成了“兴高采列”。",
        "lock_seconds": 5,
    },
    {
        "age_group": "junior",
        "subject": "数学",
        "difficulty": 2,
        "segments": [
            {"text": "每条小船", "is_trap": False},
            {"text": "最多", "is_trap": True},
            {"text": "坐 4 人，18 位同学去划船，", "is_trap": False},
            {"text": "至少", "is_trap": True},
            {"text": "需要租几条船？", "is_trap": False},
        ],
        "options": ["4条", "5条", "6条", "3条"],
        "correct_option_index": 1,
        "explanation": "18 ÷ 4 = 4条余2人，剩下的2人也需要1条船，所以“至少”要 5 条（进一法）。",
        "lock_seconds": 6,
    },
    {
        "age_group": "junior",
        "subject": "数学",
        "difficulty": 2,
        "segments": [
            {"text": "小明排队买票，从前往后数他排第 5，从后往前数他也排第 5，这一队", "is_trap": False},
            {"text": "一共有", "is_trap": True},
            {"text": "多少人？（注意小明", "is_trap": False},
            {"text": "被数了两次", "is_trap": True},
            {"text": "）", "is_trap": False},
        ],
        "options": ["10人", "9人", "8人", "11人"],
        "correct_option_index": 1,
        "explanation": "5 + 5 - 1 = 9人，小明自己不能重复算两次。",
        "lock_seconds": 6,
    },
    {
        "age_group": "junior",
        "subject": "数学",
        "difficulty": 3,
        "segments": [
            {"text": "把一根木头锯成 ", "is_trap": False},
            {"text": "4段", "is_trap": True},
            {"text": "，每锯", "is_trap": False},
            {"text": "一次", "is_trap": True},
            {"text": "需要 3 分钟，全部锯完需要几分钟？", "is_trap": False},
        ],
        "options": ["12分钟", "9分钟", "15分钟", "6分钟"],
        "correct_option_index": 1,
        "explanation": "锯成 4 段只需要锯 3 次（段数 - 1），3 × 3 = 9 分钟。",
        "lock_seconds": 6,
    },
    # ---------- 11-16 岁 (senior) ----------
    {
        "age_group": "senior",
        "subject": "数学",
        "difficulty": 2,
        "segments": [
            {"text": "解方程 ", "is_trap": False},
            {"text": "2 - (x - 3) = 7", "is_trap": True},
            {"text": "，去括号后下列变形", "is_trap": False},
            {"text": "正确", "is_trap": True},
            {"text": "的是？", "is_trap": False},
        ],
        "options": ["2 - x - 3 = 7", "2 - x + 3 = 7", "2 + x - 3 = 7", "2 - x = 4"],
        "correct_option_index": 1,
        "explanation": "括号前是负号，去括号时括号内每一项都要变号：-(x - 3) = -x + 3。",
        "lock_seconds": 6,
    },
    {
        "age_group": "senior",
        "subject": "物理",
        "difficulty": 2,
        "segments": [
            {"text": "一辆汽车以 ", "is_trap": False},
            {"text": "72 km/h", "is_trap": True},
            {"text": " 的速度匀速行驶，经过 ", "is_trap": False},
            {"text": "10 秒", "is_trap": True},
            {"text": "行驶的路程是多少", "is_trap": False},
            {"text": "米", "is_trap": True},
            {"text": "？", "is_trap": False},
        ],
        "options": ["720米", "200米", "20米", "7200米"],
        "correct_option_index": 1,
        "explanation": "必须先统一单位：72 km/h = 20 m/s，20 m/s × 10 s = 200 米。",
        "lock_seconds": 6,
    },
    {
        "age_group": "senior",
        "subject": "语文",
        "difficulty": 3,
        "segments": [
            {"text": "下列句子中，", "is_trap": False},
            {"text": "没有语病", "is_trap": True},
            {"text": "的一项是？（警惕", "is_trap": False},
            {"text": "否定失当", "is_trap": True},
            {"text": "）", "is_trap": False},
        ],
        "options": [
            "为了防止不再发生类似事故，学校加强了安全教育。",
            "能否坚持每天运动，是保持精力充沛的关键。",
            "通过这次系统训练，他的审题准确率明显提高了。",
            "他的学习成绩不仅在全校拔尖，而且在班里也名列前茅。",
        ],
        "correct_option_index": 2,
        "explanation": "A“防止不再”双重否定反了；B“能否”两面对一面；D递进语序颠倒。",
        "lock_seconds": 7,
    },
    {
        "age_group": "senior",
        "subject": "数学",
        "difficulty": 3,
        "segments": [
            {"text": "若关于 x 的方程 ", "is_trap": False},
            {"text": "(m - 2)x² + 3x - 1 = 0", "is_trap": True},
            {"text": " 是", "is_trap": False},
            {"text": "一元二次方程", "is_trap": True},
            {"text": "，则 m 满足的条件是？", "is_trap": False},
        ],
        "options": ["m = 2", "m ≠ 2", "m > 2", "m 为任意实数"],
        "correct_option_index": 1,
        "explanation": "一元二次方程的隐含前提是二次项系数不为 0，即 m - 2 ≠ 0，故 m ≠ 2。",
        "lock_seconds": 6,
    },
    {
        "age_group": "senior",
        "subject": "数学",
        "difficulty": 4,
        "segments": [
            {"text": "已知 |x - 3| = 5，且 ", "is_trap": False},
            {"text": "x < 0", "is_trap": True},
            {"text": "，求 x 的", "is_trap": False},
            {"text": "相反数", "is_trap": True},
            {"text": "是多少？", "is_trap": False},
        ],
        "options": ["-2", "2", "8", "-8"],
        "correct_option_index": 1,
        "explanation": "双重陷阱：|x - 3| = 5 得 x = 8 或 -2；结合 x < 0 得 x = -2；最后问的是相反数，即 2。",
        "lock_seconds": 7,
    },
]

SEED_RECITATIONS = [
    {
        "title": "《望庐山瀑布》李白",
        "subject": "语文",
        "age_group": "junior",
        "content": "日照香炉生紫烟，遥看瀑布挂前川。\n飞流直下三千尺，疑是银河落九天。",
    },
    {
        "title": "《饮湖上初晴后雨》苏轼",
        "subject": "语文",
        "age_group": "junior",
        "content": "水光潋滟晴方好，山色空蒙雨亦奇。\n欲把西湖比西子，淡妆浓抹总相宜。",
    },
    {
        "title": "《陋室铭》（节选）刘禹锡",
        "subject": "语文",
        "age_group": "senior",
        "content": "山不在高，有仙则名。水不在深，有龙则灵。\n斯是陋室，惟吾德馨。苔痕上阶绿，草色入帘青。\n谈笑有鸿儒，往来无白丁。",
    },
    {
        "title": "初中英语高频句型（习惯与专注）",
        "subject": "英语",
        "age_group": "senior",
        "content": "Success is the sum of small efforts repeated day in and day out.\nWhen a problem feels too big, break it into smaller steps and solve one at a time.",
    },
]


async def seed_initial_data(db: AsyncSession) -> None:
    # 1. Seed default demo profiles if none exist
    profile_count = await db.scalar(select(func.count(ChildProfile.id)))
    if not profile_count:
        db.add_all(
            [
                ChildProfile(
                    name="乐乐（探索者示例）",
                    age=9,
                    theme_mode="explorer",
                    daily_goal_minutes=12,
                ),
                ChildProfile(
                    name="林宇（实验室示例）",
                    age=13,
                    theme_mode="lab",
                    daily_goal_minutes=15,
                ),
            ]
        )

    # 2. Seed reading trap questions if none exist
    q_count = await db.scalar(select(func.count(ReadingQuestion.id)))
    if not q_count:
        for item in SEED_READING_QUESTIONS:
            db.add(
                ReadingQuestion(
                    age_group=item["age_group"],
                    subject=item["subject"],
                    difficulty=item["difficulty"],
                    segments_json=json.dumps(item["segments"], ensure_ascii=False),
                    options_json=json.dumps(item["options"], ensure_ascii=False),
                    correct_option_index=item["correct_option_index"],
                    explanation=item["explanation"],
                    lock_seconds=item["lock_seconds"],
                    is_custom=False,
                )
            )

    # 3. Seed recitation items if none exist
    r_count = await db.scalar(select(func.count(RecitationItem.id)))
    if not r_count:
        now = datetime.now(timezone.utc)
        for rec in SEED_RECITATIONS:
            db.add(
                RecitationItem(
                    profile_id=None,
                    title=rec["title"],
                    subject=rec["subject"],
                    age_group=rec["age_group"],
                    content=rec["content"],
                    mastery_stage=0,
                    next_review_at=now,
                )
            )

    await db.commit()

    # 4. Ensure every profile has an age-calibrated scientific daily plan
    from app.routers.plans import ensure_daily_plan

    all_profiles = (await db.execute(select(ChildProfile))).scalars().all()
    for prof in all_profiles:
        await ensure_daily_plan(db, prof)
