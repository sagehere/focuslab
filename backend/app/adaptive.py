import math
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.models import TrialLog


def compute_next_difficulty(
    current_difficulty: int,
    recent_trials: list[TrialLog],
    min_level: int = 1,
    max_level: int = 5,
) -> tuple[int, bool, str]:
    """
    80% Competence-Zone Adaptive Staircase Algorithm:
    - 3 consecutive correct -> gentle step up (+1)
    - 2 consecutive wrong -> immediate step down (-1) + gentle encouragement
    - 3 consecutive wrong -> step down + suggest 30s breathing calm break
    """
    if not recent_trials:
        return current_difficulty, False, "稳住节奏，先看清再出手。"

    last_three = recent_trials[-3:]
    last_two = recent_trials[-2:]

    # 3 consecutive wrong -> suggest calm break + drop difficulty
    if len(last_three) == 3 and all(not t.is_correct for t in last_three):
        next_diff = max(min_level, current_difficulty - 1)
        return (
            next_diff,
            True,
            "刚才这几题有点绕，我们先深呼吸 30 秒，再换个轻松一点的节奏。",
        )

    # 2 consecutive wrong -> protect confidence immediately
    if len(last_two) == 2 and all(not t.is_correct for t in last_two):
        next_diff = max(min_level, current_difficulty - 1)
        return (
            next_diff,
            False,
            "发现一个小陷阱，没关系，我把节奏放慢半拍，我们稳稳拿下来。",
        )

    # 3 consecutive correct -> step up gently
    if len(last_three) == 3 and all(t.is_correct for t in last_three):
        next_diff = min(max_level, current_difficulty + 1)
        if next_diff > current_difficulty:
            return next_diff, False, "非常稳！刚才连续 3 次精准命中，稍微加一点点挑战。"
        return next_diff, False, "已经处在最高稳定档，继续保持这份专注力！"

    if recent_trials[-1].is_correct:
        return current_difficulty, False, "漂亮，节奏很稳！"
    return current_difficulty, False, "慢半秒看清细节，下一题就能抓住它。"


def compute_rt_stats(rts: list[float]) -> tuple[Optional[float], Optional[float]]:
    """Compute mean reaction time and standard deviation (RT-SD) in ms."""
    valid = [r for r in rts if r is not None and r > 0]
    if not valid:
        return None, None
    mean = sum(valid) / len(valid)
    if len(valid) < 2:
        return round(mean, 1), 0.0
    variance = sum((x - mean) ** 2 for x in valid) / (len(valid) - 1)
    return round(mean, 1), round(math.sqrt(variance), 1)


def update_sm2_schedule(
    repetitions: int,
    interval_days: int,
    ease_factor: float,
    quality: int,
) -> tuple[int, int, float, datetime]:
    """
    Simplified SM-2 spaced repetition update for recitation items.
    quality: 0 (reset), 1 (hard), 2 (good), 3 (easy)
    """
    now = datetime.now(timezone.utc)
    if quality == 0:
        return 0, 1, max(1.3, ease_factor - 0.2), now + timedelta(hours=12)

    q_score = {1: 3, 2: 4, 3: 5}[quality]
    new_ef = max(1.3, ease_factor + (0.1 - (5 - q_score) * (0.08 + (5 - q_score) * 0.02)))
    new_reps = repetitions + 1

    if new_reps == 1:
        new_interval = 1
    elif new_reps == 2:
        new_interval = 3
    else:
        new_interval = max(1, round(interval_days * new_ef))

    if quality == 1:
        new_interval = max(1, round(new_interval * 0.7))

    return new_reps, new_interval, round(new_ef, 2), now + timedelta(days=new_interval)
