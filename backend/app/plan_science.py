"""Scientific Daily Plan Engine for FocusLab (ages 7-16).

Grounds daily prefrontal executive-function training in four evidence-informed principles:
1. Warm-up -> Peak Load -> Consolidation sequence (Inhibition -> Selective Attention / Set-Shifting -> Spaced Recall)
2. Age-calibrated dosage (7-10y: 10-18 min; 11-16y: 12-25 min) to prevent prefrontal fatigue
3. Domain alternation (motor -> verbal/analytical -> numeric switching -> memory) to maintain optimal arousal
4. Habit-cue anchoring (preferred time slot + weekly rhythm) & mood-adaptive recovery days
"""

from typing import Any, Optional

MODULE_DEFAULTS: dict[str, dict[str, Any]] = {
    "brake": {
        "label": "刹车舱：极速刹停",
        "domain": "动作抑制",
        "unit": "次信号",
        "default_phase": "warmup",
        "default_minutes": 3,
        "default_trials_junior": 12,
        "default_trials_senior": 14,
        "min_trials": 6,
        "max_trials": 24,
        "default_note": "绿灯快按、红灯立刻收手，先帮大脑切换进稳态。",
    },
    "reading": {
        "label": "审题舱：先圈词后解锁",
        "domain": "审题注意",
        "unit": "题",
        "default_phase": "core",
        "default_minutes": 4,
        "default_trials_junior": 4,
        "default_trials_senior": 5,
        "min_trials": 2,
        "max_trials": 10,
        "default_note": "强制慢读 5 秒并圈出单位/否定词/限定条件后再作答。",
    },
    "math_switch": {
        "label": "稳算舱：变色符号切换",
        "domain": "认知切换",
        "unit": "题",
        "default_phase": "switch",
        "default_minutes": 4,
        "default_trials_junior": 10,
        "default_trials_senior": 12,
        "min_trials": 6,
        "max_trials": 24,
        "default_note": "盯紧加减乘变色符号，打破惯性抢算造成的粗心。",
    },
    "recitation": {
        "label": "记忆舱：阶梯挖空背诵",
        "domain": "间隔记忆",
        "unit": "篇",
        "default_phase": "consolidate",
        "default_minutes": 3,
        "default_trials_junior": 1,
        "default_trials_senior": 1,
        "min_trials": 1,
        "max_trials": 4,
        "default_note": "优先复习到期的课文或古诗，用阶梯挖空温和收尾。",
    },
}

PHASE_LABELS: dict[str, str] = {
    "warmup": "阶段一 · 抑制热身",
    "core": "阶段二 · 黄金主训",
    "switch": "阶段三 · 认知切换",
    "consolidate": "阶段四 · 间隔巩固",
    "custom": "自定义强化",
}


def get_age_group(age: int) -> str:
    return "junior" if age <= 10 else "senior"


def build_scientific_presets(age: int) -> list[dict[str, Any]]:
    """Return curated, age-calibrated scientific daily training templates."""
    is_junior = age <= 10
    age_tag = "7–10 岁探索者" if is_junior else "11–16 岁实验室"

    return [
        {
            "key": "balanced",
            "name": "科学均衡全能方案（推荐）",
            "badge": "全维度 · 黄金节律",
            "summary": f"针对{age_tag}的神经激活曲线编排：先用刹车舱稳定动作冲动，再进入黄金专注窗口训练审题与符号切换，最后用间隔背诵温和收尾。",
            "science_basis": "遵循「唤醒抑制 → 峰值工作记忆 → 间隔巩固」三段式前额叶训练节律，交替切换视觉、语言与数理通道以防止单通道疲劳。",
            "recommended_time": "放学后 17:30",
            "active_days": [1, 2, 3, 4, 5, 6, 7],
            "steps": [
                {
                    "module": "brake",
                    "phase": "warmup",
                    "title": "神经热身：极速刹停",
                    "target_minutes": 3,
                    "target_trials": 12 if is_junior else 14,
                    "note": "先用 3 分钟收住小动作与抢跑冲动，把大脑调到“稳态”。",
                },
                {
                    "module": "reading",
                    "phase": "core",
                    "title": "黄金主训：审题陷阱雷达",
                    "target_minutes": 4 if is_junior else 5,
                    "target_trials": 4 if is_junior else 5,
                    "note": "趁前额叶最清醒时练“先圈关键词、再解锁作答”。",
                },
                {
                    "module": "math_switch",
                    "phase": "switch",
                    "title": "思维切换：变色符号稳算",
                    "target_minutes": 3 if is_junior else 4,
                    "target_trials": 10 if is_junior else 12,
                    "note": "从文字切回算式，专门克制“看错加减号”的惯性粗心。",
                },
                {
                    "module": "recitation",
                    "phase": "consolidate",
                    "title": "温和收尾：阶梯挖空复习",
                    "target_minutes": 2 if is_junior else 3,
                    "target_trials": 1,
                    "note": "无倒计时压力下完成 1 篇今日到期课文，巩固长时记忆。",
                },
            ],
        },
        {
            "key": "anti_careless",
            "name": "专攻粗心与审题方案",
            "badge": "治看错题 · 治算错号",
            "summary": "适合平时“会做但总看漏条件、把减号看成加号”的孩子，强化慢读停顿与符号切换精度。",
            "science_basis": "短暂抑制热身后集中刺激视觉选择性注意与认知灵活性（Set-Shifting），直接对抗自动化惯性抢答。",
            "recommended_time": "写作业前 18:30",
            "active_days": [1, 2, 3, 4, 5, 6],
            "steps": [
                {
                    "module": "brake",
                    "phase": "warmup",
                    "title": "停顿热身：刹车校准",
                    "target_minutes": 2,
                    "target_trials": 10 if is_junior else 12,
                    "note": "短时激活前额叶刹车信号，建立“先看清再出手”的节奏。",
                },
                {
                    "module": "reading",
                    "phase": "core",
                    "title": "深度审题：陷阱词强化",
                    "target_minutes": 5 if is_junior else 6,
                    "target_trials": 5 if is_junior else 6,
                    "note": "重点捕捉单位换算、否定词和隐含条件，不漏掉任何线索。",
                },
                {
                    "module": "math_switch",
                    "phase": "switch",
                    "title": "精准稳算：高频变号冲刺",
                    "target_minutes": 4 if is_junior else 5,
                    "target_trials": 12 if is_junior else 16,
                    "note": "每次符号变色都先停半拍确认，追求 0 惯性误算。",
                },
            ],
        },
        {
            "key": "impulse_control",
            "name": "静心刹车与控冲动方案",
            "badge": "治多动 · 治坐不住",
            "summary": "适合容易坐不住、手脚小动作多、爱抢答或遇难易急躁的孩子，强调动作抑制与情绪节奏控制。",
            "science_basis": "通过分段式 Stop-Signal 抑制训练配合强制延迟作答（审题锁定），逐步拉长“冲动触发 → 行动输出”之间的前额叶缓冲窗口。",
            "recommended_time": "放学休息后 17:00",
            "active_days": [1, 2, 3, 4, 5, 6, 7],
            "steps": [
                {
                    "module": "brake",
                    "phase": "warmup",
                    "title": "第一轮刹车：动作稳态",
                    "target_minutes": 3,
                    "target_trials": 12 if is_junior else 14,
                    "note": "稳住双手，绿灯果断、红灯立刻收手，追求稳定而非盲快。",
                },
                {
                    "module": "reading",
                    "phase": "core",
                    "title": "延迟作答：5 秒慢读训练",
                    "target_minutes": 4,
                    "target_trials": 3 if is_junior else 4,
                    "note": "练习在锁定倒计时里静下心完整读题，不抢点选项。",
                },
                {
                    "module": "brake",
                    "phase": "switch",
                    "title": "第二轮刹车：持久专注巩固",
                    "target_minutes": 3,
                    "target_trials": 10 if is_junior else 12,
                    "note": "在轻微疲劳后再次练稳反应时波动（RT-SD），强化耐力。",
                },
                {
                    "module": "recitation",
                    "phase": "consolidate",
                    "title": "静心收尾：慢节奏朗读背诵",
                    "target_minutes": 2 if is_junior else 3,
                    "target_trials": 1,
                    "note": "配合平稳呼吸轻声朗读，把安静专注的状态延续到学习中。",
                },
            ],
        },
        {
            "key": "light_recovery",
            "name": "轻量护航方案（疲惫/作业多日）",
            "badge": "8 分钟 · 低压力不断档",
            "summary": "当孩子今天学校作业很重、有点疲惫或情绪偏紧时使用：仅保留 8 分钟最小有效剂量，守住连续习惯且绝不引发挫败。",
            "science_basis": "前额叶在疲惫或高皮质醇状态下不宜高压训练；短时低负荷（80% 胜任区下限）既维持神经习惯回路，又保护情绪耐受度。",
            "recommended_time": "晚饭后 19:30",
            "active_days": [1, 2, 3, 4, 5, 6, 7],
            "steps": [
                {
                    "module": "brake",
                    "phase": "warmup",
                    "title": "轻松热身：短时刹车",
                    "target_minutes": 2,
                    "target_trials": 8 if is_junior else 10,
                    "note": "轻快热身 2 分钟，不追求速度，重在稳住呼吸节奏。",
                },
                {
                    "module": "reading",
                    "phase": "core",
                    "title": "轻量审题：3 题稳稳拿下",
                    "target_minutes": 3,
                    "target_trials": 3,
                    "note": "只做 3 道审题题，圈对陷阱词就是胜利。",
                },
                {
                    "module": "recitation",
                    "phase": "consolidate",
                    "title": "温和巩固：复习 1 篇旧文",
                    "target_minutes": 3,
                    "target_trials": 1,
                    "note": "挑一篇熟悉或到期的课文温习，用成就感结束今天。",
                },
            ],
        },
    ]


def get_preset_by_key(age: int, preset_key: str) -> Optional[dict[str, Any]]:
    for preset in build_scientific_presets(age):
        if preset["key"] == preset_key:
            return preset
    return None


def evaluate_plan_science(age: int, steps: list[dict[str, Any]]) -> dict[str, Any]:
    """Evaluate a custom or preset plan against age-calibrated cognitive training guidelines."""
    is_junior = age <= 10
    rec_min = 10 if is_junior else 12
    rec_max = 18 if is_junior else 25

    enabled_steps = [s for s in steps if s.get("enabled", True)]
    total_minutes = sum(int(s.get("target_minutes", 0)) for s in enabled_steps)
    modules_used = [s["module"] for s in enabled_steps]
    unique_modules = list(dict.fromkeys(modules_used))
    covered_domains = [MODULE_DEFAULTS[m]["domain"] for m in unique_modules if m in MODULE_DEFAULTS]

    has_warmup = bool(enabled_steps and enabled_steps[0]["module"] == "brake")
    has_cooldown = bool(enabled_steps and enabled_steps[-1]["module"] == "recitation")
    tips: list[dict[str, str]] = []

    if not enabled_steps:
        return {
            "grade": "待配置",
            "total_minutes": 0,
            "recommended_min_minutes": rec_min,
            "recommended_max_minutes": rec_max,
            "has_warmup": False,
            "covered_domains": [],
            "tips": [{"level": "hint", "text": "当前没有启用的训练步骤，请至少保留 1 项训练。"}],
        }

    # Duration evaluation
    if total_minutes < 6:
        tips.append({
            "level": "hint",
            "text": f"当前总时长 {total_minutes} 分钟偏短，建议达到 {rec_min}–{rec_max} 分钟以形成完整专注周期。",
        })
    elif total_minutes > rec_max:
        tips.append({
            "level": "hint",
            "text": f"{'7–10 岁' if is_junior else '11–16 岁'}前额叶单次黄金窗口为 {rec_min}–{rec_max} 分钟，当前 {total_minutes} 分钟略长，注意中间多用冷静呼吸或适当减量。",
        })
    else:
        tips.append({
            "level": "ok",
            "text": f"总时长 {total_minutes} 分钟，正好落在{'7–10 岁' if is_junior else '11–16 岁'}短时高频黄金区间（{rec_min}–{rec_max} 分钟）。",
        })

    # Sequence evaluation
    if has_warmup:
        tips.append({
            "level": "ok",
            "text": "以「刹车舱」作为第 1 步热身，能先安定动作冲动、再进入脑力主训。",
        })
    elif "brake" in unique_modules:
        tips.append({
            "level": "hint",
            "text": "小建议：把「刹车舱」移到第 1 步热身，通常能让后续审题和稳算更稳。",
        })
    else:
        tips.append({
            "level": "hint",
            "text": "当前未安排「刹车舱」热身；如孩子容易坐不住或抢答，可加一段 2–3 分钟刹车热身。",
        })

    # Variety & consolidation
    if len(unique_modules) >= 3:
        tips.append({
            "level": "ok",
            "text": f"已覆盖 {len(unique_modules)} 大执行功能维度（{' / '.join(covered_domains)}），多通道交替不易枯燥。",
        })
    else:
        tips.append({
            "level": "ok",
            "text": f"当前聚焦 {' / '.join(covered_domains)} 专项强化，适合短期重点突破。",
        })

    if has_cooldown and len(enabled_steps) >= 2:
        tips.append({
            "level": "ok",
            "text": "以「记忆舱」温和收尾，避免高强度计时结束后情绪紧绷。",
        })

    if rec_min <= total_minutes <= rec_max and has_warmup and len(unique_modules) >= 3:
        grade = "科学均衡"
    elif total_minutes <= rec_max and len(unique_modules) >= 2:
        grade = "专项聚焦" if total_minutes >= rec_min else "轻量护航"
    else:
        grade = "建议微调"

    return {
        "grade": grade,
        "total_minutes": total_minutes,
        "recommended_min_minutes": rec_min,
        "recommended_max_minutes": rec_max,
        "has_warmup": has_warmup,
        "covered_domains": covered_domains,
        "tips": tips,
    }


def build_mood_recommendation(mood: Optional[str], total_minutes: int) -> dict[str, Any]:
    if mood in ("tired", "frustrated"):
        mood_label = "有点累了" if mood == "tired" else "有点烦躁"
        return {
            "suggest_light_mode": total_minutes > 10,
            "tone": "gentle",
            "message": (
                f"今天签到状态为「{mood_label}」：所有训练已自动降低 1 档起步难度。"
                + ("若觉得今天任务偏多，可一键切换或临时跳过 1 项，先保住轻松节奏。" if total_minutes > 10 else "当前计划本身就很轻量，稳稳完成即可。")
            ),
        }
    if mood == "energetic":
        return {
            "suggest_light_mode": False,
            "tone": "positive",
            "message": "今天精力充沛！建议先用刹车舱收拢兴奋感，再按计划顺序攻克核心主训。",
        }
    if mood == "calm":
        return {
            "suggest_light_mode": False,
            "tone": "positive",
            "message": "当前心境平静稳定，非常契合按计划依次推进，稳稳拿到今日全满贯！",
        }
    return {
        "suggest_light_mode": False,
        "tone": "neutral",
        "message": "建议先完成上方 15 秒心情温度校准，再按顺序开启今日科学计划。",
    }
