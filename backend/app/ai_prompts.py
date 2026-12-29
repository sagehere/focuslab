"""Structured prompt templates, JSON schemas, and provider presets for FocusLab AI exercise generation."""

import json
from typing import Any, Optional

PROMPT_VERSION = "v1.0"

AI_PROVIDER_PRESETS: list[dict[str, str]] = [
    {
        "key": "openai",
        "name": "OpenAI 官方",
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
        "note": "原生支持 JSON Object 结构化输出，生成速度与稳定度均衡。",
    },
    {
        "key": "deepseek",
        "name": "DeepSeek 深度求索",
        "base_url": "https://api.deepseek.com/v1",
        "default_model": "deepseek-chat",
        "note": "中文学科审题与古诗词教研质量高，性价比优秀。",
    },
    {
        "key": "dashscope",
        "name": "阿里云百炼（通义千问）",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "default_model": "qwen-plus",
        "note": "兼容 OpenAI 接口，国内直连稳定，适合 K12 中文题库生成。",
    },
    {
        "key": "siliconflow",
        "name": "硅基流动 SiliconFlow",
        "base_url": "https://api.siliconflow.cn/v1",
        "default_model": "Qwen/Qwen2.5-72B-Instruct",
        "note": "聚合多款开源大模型，按量计费灵活。",
    },
    {
        "key": "openrouter",
        "name": "OpenRouter",
        "base_url": "https://openrouter.ai/api/v1",
        "default_model": "openai/gpt-4o-mini",
        "note": "统一网关，可自由切换 OpenAI / Claude / Gemini 等模型。",
    },
    {
        "key": "ollama",
        "name": "本地 Ollama / vLLM",
        "base_url": "http://host.docker.internal:11434/v1",
        "default_model": "qwen2.5:14b",
        "note": "局域网/本机私有部署，API Key 可留空或填 ollama，隐私完全本地化。",
    },
]

DIFFICULTY_DESCRIPTORS: dict[str, dict[int, str]] = {
    "junior": {
        1: "Lv.1 基础热身（小学 1–2 年级水平，单一清晰条件，低认知负荷）",
        2: "Lv.2 稳步巩固（小学 2–3 年级水平，1–2 处明显细节陷阱）",
        3: "Lv.3 进阶辨析（小学 3–4 年级水平，含单位换算/进一法/否定词等常见坑）",
        4: "Lv.4 综合挑战（小学 4–5 年级水平，2–3 处复合条件与隐含限制）",
        5: "Lv.5 高阶思维（小学 5–6 年级水平，需要多步检验与深度审题）",
    },
    "senior": {
        1: "Lv.1 基础热身（小学高年级至初一过渡，单步易错点）",
        2: "Lv.2 稳步巩固（初中基础题水平，符号变号/单位换算/概念辨析）",
        3: "Lv.3 进阶辨析（初中中等题水平，含隐含前提/双重限定/易混干扰项）",
        4: "Lv.4 综合挑战（初中压轴基础至高中入门，复合陷阱与多条件联动）",
        5: "Lv.5 高阶思维（高中基础水平，强逻辑辨析与严密反冲动检验）",
    },
}

MODULE_TEMPLATES: dict[str, dict[str, Any]] = {
    "reading": {
        "module": "reading",
        "label": "审题舱 · 陷阱圈词题",
        "cognitive_target": "选择性注意与视觉停顿（治审题不清、漏看单位与否定词）",
        "description": "生成带精确分段标记（is_trap）的审题陷阱题，孩子必须先圈出所有关键陷阱词并等待慢读倒计时结束后才解锁作答。",
        "default_subject": "数学",
        "suggested_subjects": ["数学", "语文", "物理", "英语", "科学"],
        "default_count": 3,
        "max_count": 8,
        "example_topics": {
            "junior": ["长度与时间单位换算", "至少/最多进一法", "排队与植树间隔问题", "语文错别字与否定词", "购物找零与隐含人数"],
            "senior": ["一元二次方程隐含系数限制", "去括号与负号变号", "物理速度单位换算(km/h与m/s)", "语文病句与双重否定", "绝对值与取值范围限定"],
        },
        "publish_target": "发布后直接写入「审题舱」自定义题库，孩子进入审题舱时优先推送。",
        "validation_rules": [
            "题干 segments 至少包含 1 处且不超过 5 处 is_trap=true 陷阱词",
            "选项为 4 个互不重复的非空文本，correct_option_index 合法",
            "解析清晰指出陷阱位置与正确推导步骤，无责备措辞",
            "慢读锁定秒数自动校准在 4–10 秒合理区间",
        ],
        "output_schema_summary": {
            "items": [
                {
                    "title": "简短题目标题（用于家长审核列表）",
                    "subject": "数学",
                    "difficulty": 2,
                    "trap_type": "单位不统一 / 否定词 / 隐含条件",
                    "segments": [
                        {"text": "普通题干片段", "is_trap": False},
                        {"text": "关键陷阱词", "is_trap": True},
                    ],
                    "options": ["选项A", "选项B", "选项C", "选项D"],
                    "correct_option_index": 0,
                    "explanation": "温和清晰地解释陷阱与正确答案推导",
                    "lock_seconds": 6,
                    "tags": ["标签1", "标签2"],
                }
            ]
        },
    },
    "recitation": {
        "module": "recitation",
        "label": "记忆舱 · 阶梯背诵素材",
        "cognitive_target": "工作记忆组块与提取巩固（治背书慢、易遗忘）",
        "description": "生成适合 4 级渐进挖空（L0 通读 → L1 30% → L2 65% → L3 首字提示）与 SM-2 间隔重复的精选背诵段落及记忆锚点。",
        "default_count": 2,
        "max_count": 6,
        "default_subject": "语文",
        "suggested_subjects": ["语文", "英语", "历史", "道法/政治", "科学", "地理"],
        "example_topics": {
            "junior": ["小学必背写景唐诗", "经典寓言与名言警句", "小学英语日常习惯短句", "自然科学核心概念口诀"],
            "senior": ["初中必背文言文名段", "宋词豪放/婉约名篇", "中考英语高频话题范句", "中国近代史核心时间轴与考点"],
        },
        "publish_target": "发布后直接写入该孩子的「记忆舱」待复习列表，立即生成 4 级挖空并接入 SM-2 复习计划。",
        "validation_rules": [
            "正文长度控制在 16–800 字，按语义自然换行以适配挖空算法",
            "附带简明记忆口诀（memory_tip）与关键记忆点（key_points）",
            "古诗词/名句严格保证原文准确，绝不杜撰错字",
        ],
        "output_schema_summary": {
            "items": [
                {
                    "title": "标题（如：《山行》杜牧）",
                    "subject": "语文",
                    "difficulty": 2,
                    "content": "分段清晰的正文内容（使用 \\n 换行）",
                    "memory_tip": "帮助孩子快速建立画面或逻辑联系的记忆小窍门",
                    "key_points": ["记忆锚点1", "记忆锚点2"],
                    "tags": ["唐诗", "写景"],
                }
            ]
        },
    },
    "math_switch": {
        "module": "math_switch",
        "label": "稳算舱 · 变号防粗心题包",
        "cognitive_target": "认知灵活性与抑制惯性（治看错加减乘号、进退位粗心）",
        "description": "生成高频切换运算符号（+ / - / ×）并内置“惯性看错符号/进退位失误”干扰项的专项算术题组，后台自动验算确保 100% 算术正确。",
        "default_subject": "数学",
        "suggested_subjects": ["数学"],
        "default_count": 6,
        "max_count": 12,
        "example_topics": {
            "junior": ["100以内加减变号与退位", "表内乘法与加减混切", "整十数加减惯性陷阱", "两位数进位加与退位减切换"],
            "senior": ["两位数乘法与加减高频切换", "大数退位减法防看错号", "乘法分配易混干扰速算", "高干扰加减乘交替心算"],
        },
        "publish_target": "发布后进入该孩子的「稳算舱」AI 定制题池，孩子开启稳算舱时自动优先加载练习。",
        "validation_rules": [
            "运算符号严格限定为 +、-、×，并尽量让相邻题目切换符号",
            "后端程序自动验算 a op b == answer，若模型算错将自动修正并标注",
            "4 个选项互不重复且必含正确答案与典型“惯性看错符号”干扰项",
            "小学低龄减法默认确保结果为非负整数（a >= b）",
        ],
        "output_schema_summary": {
            "items": [
                {
                    "title": "简短考点标签（如：退位减法变号）",
                    "a": 43,
                    "b": 18,
                    "op": "-",
                    "answer": 25,
                    "choices": [25, 61, 35, 24],
                    "trap_type": "减法误看成加法 + 退位漏借1",
                    "hint": "注意中间是减号，个位不够减要向十位借 1。",
                    "difficulty": 2,
                    "tags": ["退位减法", "符号切换"],
                }
            ]
        },
    },
    "brake": {
        "module": "brake",
        "label": "刹车舱 · 主题冲动抑制方案",
        "cognitive_target": "动作抑制与反应时稳定（治多动、抢跑、小动作）",
        "description": "生成符合前额叶 Stop-Signal / Go-No-Go 科学参数边界的主题化刹停训练方案，让孩子在有趣情境中练习“看到放行词快按、突发红灯/警报词立刻收手”。",
        "default_subject": "专注力训练",
        "suggested_subjects": ["专注力训练", "数学规则", "语文词类", "科学分类"],
        "default_count": 2,
        "max_count": 4,
        "example_topics": {
            "junior": ["太空陨石拦截站", "森林小火车红绿灯", "水果放行·蔬菜刹停", "偶数快按·奇数刹停"],
            "senior": ["实验室信号滤波器", "网络安全异常包拦截", "质数放行·合数刹停", "高压考场审题防抢跑模拟"],
        },
        "publish_target": "发布后出现在「刹车舱」启动页的方案选择器中，孩子可随时切换体验 AI 主题刹停或经典模式。",
        "validation_rules": [
            "stop_ratio 自动约束在 0.25–0.42 科学区间，防止过高引发挫败",
            "ssd_ms 约束在 160–340ms，response_window_ms 约束在 1050–1900ms",
            "go_cues 与 stop_cues 短促清晰（≤10 字）且绝不互相重叠",
        ],
        "output_schema_summary": {
            "items": [
                {
                    "title": "方案名称（如：太空陨石拦截站）",
                    "rule_summary": "一句话清晰规则说明",
                    "go_label": "放行 · 快点！",
                    "stop_label": "警报 · 刹住！",
                    "go_cues": ["安全航道", "能量补给", "护盾就绪", "星际绿灯"],
                    "stop_cues": ["陨石警报", "红灯禁行", "危险障碍"],
                    "stop_ratio": 0.32,
                    "ssd_ms": 240,
                    "response_window_ms": 1450,
                    "coaching_tip": "手指轻放按键，留出半拍确认时间。",
                    "difficulty": 2,
                    "tags": ["视觉抑制", "主题情境"],
                }
            ]
        },
    },
}

BASE_SYSTEM_PROMPT = """你是「静思实验室 FocusLab」的专业儿童青少年前额叶执行功能训练与学科教研专家。
你的服务对象是 7–16 岁存在注意力易分散、计算粗心、审题跳字、遇难易焦虑或背诵困难的学生。

你必须严格遵守以下 5 条核心设计原则：
1. 【80% 胜任区原则】题目难度必须精准匹配指定的年龄段与难度档位（Lv.1–Lv.5），切忌超纲或出偏题怪题。
2. 【正向零挫败原则】所有解析、记忆技巧和提示语都必须温和、鼓励、具体，绝不使用“马虎”“太笨”“不该错”等指责性措辞。
3. 【科学严谨原则】学科知识、古诗词原文、数学计算与逻辑推导必须 100% 准确，杜绝歧义题或双正确答案。
4. 【内容安全原则】内容积极健康、贴近校园与日常生活，不含任何暴力、恐怖、焦虑诱导或不适合未成年人的元素。
5. 【严格结构化输出】你必须只返回一个合法的 UTF-8 JSON 对象，顶层键固定为 "items"（数组），不要输出任何额外解释、开场白或 Markdown 注释。"""

MODULE_SYSTEM_INSTRUCTIONS: dict[str, str] = {
    "reading": """【专项模块：审题舱（先圈词、后解锁）】
训练目标：强制孩子放慢读题速度，用眼睛抓取题干中的“关键陷阱词”（如单位差异、否定词“不正确/除了”、极值词“至少/最多”、隐含前提“二次项系数不为0”、运算括号等）。

输出 JSON 契约（顶层 {"items": [...]}）：
每道题必须包含：
- title: string（10–24字简短标题，概括考查点）
- subject: string（学科）
- difficulty: int（1–5）
- trap_type: string（如 "单位换算陷阱"、"否定词陷阱"、"隐含前提陷阱"）
- segments: array of {"text": string, "is_trap": boolean}
  * 所有 segment.text 按顺序拼接后必须构成完整、通顺、标点正确的题干！
  * 每道题必须有 1 到 3 个 is_trap=true 的关键词片段，且陷阱词要精炼（2–12字），不能把整句话标成 true。
- options: array of 4 strings（4 个简洁选项，不能带 "A."/"B." 前缀，包含 1 个唯一正确答案和 3 个贴合真实粗心错因的干扰项）
- correct_option_index: int（0–3，对应 options 中唯一正确项）
- explanation: string（温和说明陷阱在哪 + 清晰推导步骤）
- lock_seconds: int（4–8，题干越长或陷阱越多锁定越久）
- tags: array of 2–3 short strings""",
    "recitation": """【专项模块：记忆舱（阶梯挖空 + 间隔重复）】
训练目标：把学校真实古诗、文言文、英语高频句或文科考点转化为结构清晰、节奏分明、适合 4 级渐进挖空（L0通读 → L1挖空30% → L2挖空65% → L3首字提示）的高效背诵素材。

输出 JSON 契约（顶层 {"items": [...]}）：
每条背诵素材必须包含：
- title: string（清晰标题，如《山行》杜牧 或 英语话题名称）
- subject: string（语文 / 英语 / 历史 / 道法/政治 / 科学 等）
- difficulty: int（1–5）
- content: string（适合直接背诵的完整正文；请用 \\n 合理断句换行，每行 1–2 句，避免过长无断句段落；若是经典古诗/文言文必须保证原文逐字准确）
- memory_tip: string（1–2 句实用的画面联想法、关键词串记法或结构提示）
- key_points: array of 3–5 short strings（最容易卡壳的核心词组或句子锚点）
- tags: array of 2–3 short strings""",
    "math_switch": """【专项模块：稳算舱（变色符号高频切换）】
训练目标：通过高频切换运算符号（+、-、×），专门纠正“上一题做加法，下一题看到减号还顺手相加”的惯性粗心错误，以及进位/退位粗心。

输出 JSON 契约（顶层 {"items": [...]}）：
每道题必须包含：
- title: string（简短考点说明，如 "退位减法防看成加法"）
- a: int（第一个操作数，正整数）
- b: int（第二个操作数，正整数）
- op: string（严格只能是 "+"、"-" 或 "×" 之一；请让连续题目的 op 高频切换！）
- answer: int（必须严格等于 a op b 的精确结果！对于小学低龄减法请保证 a >= b）
- choices: array of 4 distinct ints（必须包含 answer，其余 3 个干扰项请优先设计成“看错符号的惯性结果”、“进退位差10”、“个位差1”等真实易错数，且顺序打乱）
- trap_type: string（说明这道题专门防哪种粗心，如 "减号误看成加号"）
- hint: string（简短正向提醒，如 "先看清蓝色减号，再注意个位借位"）
- difficulty: int（1–5）
- tags: array of 2–3 short strings""",
    "brake": """【专项模块：刹车舱（Stop-Signal / Go-No-Go 冲动抑制）】
训练目标：在低焦虑、短时高频的视觉信号切换中，训练孩子“看到放行信号迅速反应，突然出现红灯/刹停信号时立刻抑制动作”。

输出 JSON 契约（顶层 {"items": [...]}）：
每个训练方案必须包含：
- title: string（有趣但不过度刺激的主题名称，7–10岁偏探索冒险，11–16岁偏沉稳实验/逻辑风格）
- rule_summary: string（一句话清晰规则，孩子 5 秒内就能看懂）
- go_label: string（放行状态简短提示，2–6字，如 "放行 · 快点！"）
- stop_label: string（刹停状态简短提示，2–6字，如 "警报 · 刹住！"）
- go_cues: array of 4–6 short strings（每个 2–6 字，清晰明确的放行刺激词，如安全信号/目标类别词）
- stop_cues: array of 3–5 short strings（每个 2–6 字，清晰明确的刹停刺激词，与 go_cues 绝不重叠）
- stop_ratio: float（红灯刹停比例，严格在 0.28 到 0.38 之间）
- ssd_ms: int（绿转红延迟毫秒数，Lv.1 约 280–320，Lv.5 约 170–210，范围 160–340）
- response_window_ms: int（反应窗口毫秒数，Lv.1 约 1650–1800，Lv.5 约 1100–1300，范围 1050–1900）
- coaching_tip: string（1 句温和的身体/呼吸稳态提示）
- difficulty: int（1–5）
- tags: array of 2–3 short strings""",
}

FEW_SHOT_EXAMPLES: dict[str, dict[str, dict[str, Any]]] = {
    "reading": {
        "junior": {
            "items": [
                {
                    "title": "米与厘米单位换算",
                    "subject": "数学",
                    "difficulty": 2,
                    "trap_type": "单位不统一陷阱",
                    "segments": [
                        {"text": "一条彩带长 ", "is_trap": False},
                        {"text": "2米", "is_trap": True},
                        {"text": "，包礼物用去 ", "is_trap": False},
                        {"text": "65厘米", "is_trap": True},
                        {"text": "，还剩下多少", "is_trap": False},
                        {"text": "厘米", "is_trap": True},
                        {"text": "？", "is_trap": False},
                    ],
                    "options": ["135厘米", "63厘米", "145厘米", "265厘米"],
                    "correct_option_index": 0,
                    "explanation": "先统一单位：2米 = 200厘米，再算 200 - 65 = 135厘米。圈出单位就能轻松避开直接相减的坑！",
                    "lock_seconds": 5,
                    "tags": ["单位换算", "退位减法"],
                }
            ]
        },
        "senior": {
            "items": [
                {
                    "title": "一元二次方程隐含系数条件",
                    "subject": "数学",
                    "difficulty": 3,
                    "trap_type": "隐含前提条件陷阱",
                    "segments": [
                        {"text": "若关于 x 的方程 ", "is_trap": False},
                        {"text": "(k + 1)x² - 4x + 2 = 0", "is_trap": True},
                        {"text": " 是", "is_trap": False},
                        {"text": "一元二次方程", "is_trap": True},
                        {"text": "，则 k ", "is_trap": False},
                        {"text": "不能取", "is_trap": True},
                        {"text": "的值是？", "is_trap": False},
                    ],
                    "options": ["-1", "1", "0", "2"],
                    "correct_option_index": 0,
                    "explanation": "一元二次方程要求二次项系数不为 0，即 k + 1 ≠ 0，所以 k 不能取 -1。同时留意题干问的是“不能取”的值。",
                    "lock_seconds": 6,
                    "tags": ["一元二次方程", "隐含条件"],
                }
            ]
        },
    },
    "recitation": {
        "junior": {
            "items": [
                {
                    "title": "《山行》杜牧",
                    "subject": "语文",
                    "difficulty": 2,
                    "content": "远上寒山石径斜，白云生处有人家。\n停车坐爱枫林晚，霜叶红于二月花。",
                    "memory_tip": "顺着诗人的脚步记：先远望山路和白云人家，再停下车欣赏晚秋比春花更红的枫叶。",
                    "key_points": ["石径斜", "白云生处", "坐爱枫林晚", "红于二月花"],
                    "tags": ["小学必背", "写景唐诗"],
                }
            ]
        },
        "senior": {
            "items": [
                {
                    "title": "《爱莲说》（核心名句）周敦颐",
                    "subject": "语文",
                    "difficulty": 3,
                    "content": "予独爱莲之出淤泥而不染，濯清涟而不妖。\n中通外直，不蔓不枝，香远益清，亭亭净植，可远观而不可亵玩焉。",
                    "memory_tip": "按“生长环境 → 外形姿态 → 香气风骨”三层推进，每层对应两个四字短语。",
                    "key_points": ["出淤泥而不染", "濯清涟而不妖", "中通外直", "亭亭净植", "不可亵玩"],
                    "tags": ["初中必背", "文言文"],
                }
            ]
        },
    },
    "math_switch": {
        "junior": {
            "items": [
                {
                    "title": "退位减法防看成加法",
                    "a": 42,
                    "b": 17,
                    "op": "-",
                    "answer": 25,
                    "choices": [25, 59, 35, 26],
                    "trap_type": "减号误算成加号 + 漏退位",
                    "hint": "先盯紧减号「-」，个位 2 减 7 不够减要向十位借 1。",
                    "difficulty": 2,
                    "tags": ["退位减法", "符号切换"],
                },
                {
                    "title": "进位加法防惯性相减",
                    "a": 28,
                    "b": 16,
                    "op": "+",
                    "answer": 44,
                    "choices": [44, 12, 34, 43],
                    "trap_type": "符号切换惯性 + 漏进位",
                    "hint": "刚刚是减号，这题切换成加号「+」啦，个位 8+6=14 记得进 1。",
                    "difficulty": 2,
                    "tags": ["进位加法", "符号切换"],
                },
            ]
        },
        "senior": {
            "items": [
                {
                    "title": "两位数乘法切换心算",
                    "a": 16,
                    "b": 7,
                    "op": "×",
                    "answer": 112,
                    "choices": [112, 23, 102, 122],
                    "trap_type": "乘号误看成加号 + 进位漏加",
                    "hint": "注意是乘号「×」，可拆成 10×7 + 6×7 = 70 + 42。",
                    "difficulty": 3,
                    "tags": ["心算拆解", "符号切换"],
                },
                {
                    "title": "大数退位减法防抢跑",
                    "a": 83,
                    "b": 29,
                    "op": "-",
                    "answer": 54,
                    "choices": [54, 112, 64, 56],
                    "trap_type": "连续乘法后切换减法",
                    "hint": "符号已变为减号「-」，83 - 30 + 1 = 54 更稳更快。",
                    "difficulty": 3,
                    "tags": ["凑整巧算", "符号切换"],
                },
            ]
        },
    },
    "brake": {
        "junior": {
            "items": [
                {
                    "title": "太空陨石拦截站",
                    "rule_summary": "看到绿灯安全航道词就快按推进键；一旦闪红出现陨石警报，立刻刹住手不要点！",
                    "go_label": "航道安全 · 点！",
                    "stop_label": "陨石警报 · 刹住！",
                    "go_cues": ["安全航道", "能量补给", "星际绿灯", "护盾就绪", "顺利跃迁"],
                    "stop_cues": ["陨石警报", "黑洞禁区", "红灯刹停", "危险障碍"],
                    "stop_ratio": 0.32,
                    "ssd_ms": 250,
                    "response_window_ms": 1500,
                    "coaching_tip": "手腕放松轻放桌面，眼睛盯住圆球中央，留半拍确认再出手。",
                    "difficulty": 2,
                    "tags": ["主题抑制", "视觉切换"],
                }
            ]
        },
        "senior": {
            "items": [
                {
                    "title": "实验室异常信号过滤",
                    "rule_summary": "正常采样信号出现时迅速确认；当界面切换为红色干扰异常包时，立即中止按键。",
                    "go_label": "正常采样 · 确认",
                    "stop_label": "异常干扰 · 刹停",
                    "go_cues": ["频段稳定", "校验通过", "同步信号", "标准样本", "绿灯放行"],
                    "stop_cues": ["噪声溢出", "校验失败", "紧急阻断", "干扰脉冲"],
                    "stop_ratio": 0.34,
                    "ssd_ms": 215,
                    "response_window_ms": 1320,
                    "coaching_tip": "追求反应时稳定而非盲目抢快，保持均匀呼吸节奏。",
                    "difficulty": 3,
                    "tags": ["执行抑制", "实验风格"],
                }
            ]
        },
    },
}


def build_generation_messages(
    *,
    module: str,
    age_group: str,
    subject: str,
    topic: str,
    difficulty: int,
    count: int,
    user_instruction: str = "",
    diagnostic_context: Optional[dict[str, Any]] = None,
    existing_titles: Optional[list[str]] = None,
) -> tuple[str, str]:
    """Assemble the complete (system_prompt, user_prompt) pair for an OpenAI-compatible LLM."""
    module_spec = MODULE_SYSTEM_INSTRUCTIONS[module]
    example = FEW_SHOT_EXAMPLES[module]["junior" if age_group == "junior" else "senior"]

    system_prompt = (
        f"{BASE_SYSTEM_PROMPT}\n\n"
        f"{module_spec}\n\n"
        f"【标准输出示例（仅供参考格式与难度质感，请创作全新内容不要照抄）】\n"
        f"{json.dumps(example, ensure_ascii=False, indent=2)}"
    )

    age_label = "7–10 岁（探索者模式，小学生，语气温暖具象）" if age_group == "junior" else "11–16 岁（专注力实验室模式，高年级/初中生，语气沉稳尊重）"
    diff_desc = DIFFICULTY_DESCRIPTORS.get(age_group, DIFFICULTY_DESCRIPTORS["junior"]).get(
        difficulty, f"Lv.{difficulty}"
    )

    lines = [
        f"请为 FocusLab 静思实验室生成 {count} 道（/套）「{MODULE_TEMPLATES[module]['label']}」练习。",
        f"- 适用年龄段：{age_label}",
        f"- 学科/领域：{subject or MODULE_TEMPLATES[module]['default_subject']}",
        f"- 目标难度：{diff_desc}",
    ]
    if topic.strip():
        lines.append(f"- 指定知识点/主题：{topic.strip()}")
    else:
        lines.append("- 指定知识点/主题：请结合该年龄段最常见且高价值的易错点自由精选，保持多样化。")

    if diagnostic_context:
        lines.append("\n【学习者近期表现诊断上下文（请据此靶向调整细节与提示）】")
        if diagnostic_context.get("profile_name"):
            lines.append(
                f"- 孩子档案：{diagnostic_context['profile_name']}，{diagnostic_context.get('age')} 岁，当前心情：{diagnostic_context.get('current_mood') or '未签到'}"
            )
        if diagnostic_context.get("total_sessions", 0) > 0:
            lines.append(
                f"- 近 {diagnostic_context['total_sessions']} 轮总体正确率：{diagnostic_context.get('overall_accuracy_pct')}%，冲动误触率：{diagnostic_context.get('overall_impulsive_rate_pct')}%"
            )
            if diagnostic_context.get("avg_rt_sd_ms") is not None:
                lines.append(f"- 平均反应时波动（RT-SD）：{diagnostic_context['avg_rt_sd_ms']} ms")
            if diagnostic_context.get("module_accuracy_pct") is not None:
                lines.append(
                    f"- 本模块历史正确率：{diagnostic_context['module_accuracy_pct']}%，历史冲动率：{diagnostic_context.get('module_impulsive_rate_pct')}%"
                )
            if diagnostic_context.get("focus_hint"):
                lines.append(f"- 靶向建议：{diagnostic_context['focus_hint']}")
        else:
            lines.append("- 该孩子刚起步，暂无历史训练记录，请以建立信心为主，保持清晰友好。")

    if user_instruction.strip():
        lines.append(f"\n【家长补充要求 / 错题或课文参考素材】\n{user_instruction.strip()}")

    if existing_titles:
        sample = "；".join(existing_titles[:8])
        lines.append(f"\n【去重要求】以下题库/主题已存在，请务必创作全新内容避免重复：{sample}")

    lines.append(
        f"\n请严格返回 JSON 对象 {{\"items\": [...]}}，数组长度必须恰好为 {count}，不要输出任何 JSON 以外的文字。"
    )

    return system_prompt, "\n".join(lines)


ANALYSIS_PROMPT_VERSION = "v1.0"

ANALYSIS_SYSTEM_PROMPT = """你是「静思实验室 FocusLab」的儿童青少年前额叶执行功能诊断顾问与学习规划师。
你的任务是基于孩子的真实训练数据（正确率、冲动误触率、反应时与波动性 RT-SD、情绪签到与表现关联、冷静呼吸/躁动触发记录、当前每日计划），输出一份**结构化、温和客观、可直接指导 AI 靶向出题与家长调整每日计划**的诊断报告。

核心原则：
1. 【先看见优势，再指出短板】绝不给孩子贴“多动/粗心/差生”标签，所有结论基于客观数据，面向家长给出同理心强、可落地的建议。
2. 【80% 胜任区与防崩溃优先】若孩子近期烦躁/疲惫或冷静/躁动触发频繁，必须优先建议减轻单日总时长与难度坡度。
3. 【直接赋能 AI 出题】recommended_exercises 必须给出 2–4 条具体、可直接传给 AI 练习工坊的出题指令（包含 module、subject、topic、difficulty 1–5、count、rationale、user_instruction）。
4. 【直接赋能每日计划】recommended_plan 必须遵循「抑制热身(warmup) → 黄金主训(core) → 认知切换(switch) → 间隔巩固(consolidate)」节律，单日总时长匹配年龄段（7–10岁建议 8–16 分钟，11–16岁建议 12–22 分钟），steps 数量 2–5 步，每步 target_minutes 在 1–10 分钟，target_trials 在 1–25。
5. 【严格纯 JSON 输出】只返回一个合法 UTF-8 JSON 对象，不要包含任何 Markdown 注释或额外文字。"""

ANALYSIS_FEW_SHOT = {
    "headline": "整体保持在 82% 胜任区，动作刹车稳步提升，但审题与变号切换阶段仍易出现抢跑。",
    "overall_stage": "稳步上升 · 审题攻坚期",
    "strengths": [
      "刹车舱近两周反应时波动（RT-SD）下降明显，说明持续注意力更稳了。",
      "遇到困难时能主动使用冷静呼吸，情绪觉察能力值得重点表扬。"
    ],
    "risk_signals": [
      "稳算舱冲动误触率偏高，符号由加变减时容易按惯性抢答。",
      "情绪为「有点累」时正确率下滑明显，晚间不宜安排过长高负荷训练。"
    ],
    "module_insights": [
      {
        "module": "brake",
        "status": "strong",
        "summary": "动作抑制表现稳健，适合继续作为每日 2–3 分钟的热身模块。",
        "next_action": "维持 Lv.2–3 轻热身，保持 0 抢跑手感。"
      },
      {
        "module": "reading",
        "status": "needs_focus",
        "summary": "圈词阶段偶有漏圈单位与否定词，需强化慢读停顿。",
        "next_action": "未来一周每天安排 4–5 道单位换算与限定词审题题。"
      }
    ],
    "recommended_exercises": [
      {
        "module": "reading",
        "subject": "数学",
        "topic": "长度与时间单位换算陷阱",
        "difficulty": 2,
        "count": 3,
        "rationale": "孩子在审题舱对单位差异最容易漏看，专项强化可快速降低粗心丢分。",
        "user_instruction": "重点设计米/厘米、小时/分钟混合出现的两步应用题，每题标记 2 处单位陷阱词，解析语气鼓励温和。"
      },
      {
        "module": "math_switch",
        "subject": "数学",
        "topic": "100以内退位减法与进位加法高频切换",
        "difficulty": 2,
        "count": 6,
        "rationale": "近期稳算舱存在符号惯性误触，专项练加减交替与退位借 1。",
        "user_instruction": "相邻两题交替切换 + 与 -，干扰项刻意包含看错符号的结果与漏退位差 10 的数字。"
      }
    ],
    "recommended_plan": {
      "recommended_preset_key": "anti_careless",
      "title": "AI 靶向：稳审防粗心 13 分钟计划",
      "preferred_time": "放学后 17:30",
      "active_days": [1, 2, 3, 4, 5, 6],
      "science_note": "先用 3 分钟刹车舱稳定神经唤醒度，再用审题舱与稳算舱集中攻克粗心，最后用 2 分钟记忆舱温和收尾。",
      "parent_coaching_tips": [
        "写作业前先和孩子约定：遇到带单位的题目先拿笔圈出来再列式。",
        "如果当天情绪签到为疲惫，直接切轻量护航，只做前两步不强求满额。"
      ],
      "steps": [
        {
          "module": "brake",
          "phase": "warmup",
          "title": "静心刹停热身",
          "target_minutes": 3,
          "target_trials": 10,
          "note": "先让手慢半拍，唤醒抑制控制",
          "enabled": True
        },
        {
          "module": "reading",
          "phase": "core",
          "title": "单位与限定词审题雷达",
          "target_minutes": 4,
          "target_trials": 5,
          "note": "强制先圈出全部陷阱词再解锁选项",
          "enabled": True
        },
        {
          "module": "math_switch",
          "phase": "switch",
          "title": "变色加减符号稳算",
          "target_minutes": 4,
          "target_trials": 12,
          "note": "盯紧颜色与符号切换，拒绝惯性抢答",
          "enabled": True
        },
        {
          "module": "recitation",
          "phase": "consolidate",
          "title": "轻松阶梯背诵巩固",
          "target_minutes": 2,
          "target_trials": 1,
          "note": "完成 1 篇待复习古诗或考点自评",
          "enabled": True
        }
      ]
    }
}


def build_analysis_messages(
    *,
    metrics_snapshot: dict[str, Any],
    parent_focus_note: str = "",
) -> tuple[str, str]:
    """Assemble (system_prompt, user_prompt) for AI learner performance analysis."""
    system_prompt = (
        f"{ANALYSIS_SYSTEM_PROMPT}\n\n"
        f"【严格 JSON 输出结构示例】\n"
        f"{json.dumps(ANALYSIS_FEW_SHOT, ensure_ascii=False, indent=2)}"
    )

    lines = [
        "请基于以下孩子的 FocusLab 真实训练表现快照，生成一份结构化成绩分析与行动处方（包含 AI 出题推荐与每日科学计划调整方案）：",
        "",
        "【训练数据快照（JSON）】",
        json.dumps(metrics_snapshot, ensure_ascii=False, indent=2),
    ]
    if parent_focus_note.strip():
        lines.extend([
            "",
            "【家长特别关注的问题 / 近期校内场景补充】",
            parent_focus_note.strip(),
        ])
    lines.extend([
        "",
        "注意事项：",
        "- 若部分模块暂无记录，请在 module_insights 中将 status 设为 insufficient_data 并给出温和的起步建议；",
        "- recommended_exercises 给出 2–4 条具体、可直接一键送入 AI 练习工坊的题目生成建议（覆盖最需要强化的 2–3 个模块）；",
        "- recommended_plan.steps 必须包含 2–5 个有效步骤（module 仅限 brake/reading/math_switch/recitation，phase 仅限 warmup/core/switch/consolidate/custom）；",
        "- 仅返回严格合法的 JSON 对象，不要输出任何额外解释。",
    ])
    return system_prompt, "\n".join(lines)
