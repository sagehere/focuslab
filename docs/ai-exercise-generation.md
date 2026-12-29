# FocusLab AI 练习生成服务架构与规范（OpenAI 兼容）

本文档说明 FocusLab 静思实验室的 **OpenAI 兼容 AI 服务接入架构**、**三层提示词工程规范**、**四大训练舱的数据结构与校验护栏**，以及**从生成到孩子端训练的完整应用流程**。

---

## 1. OpenAI 兼容 AI 服务接入设计

### 1.1 协议兼容与免重依赖
- 后端通过异步 HTTP 客户端（`httpx.AsyncClient`）直接对接标准 OpenAI Chat Completions 协议（`POST {base_url}/chat/completions`），无需引入体积庞大的第三方 SDK。
- 兼容任意 OpenAI 格式服务商：
  - OpenAI 官方（`https://api.openai.com/v1`）
  - DeepSeek（`https://api.deepseek.com/v1`）
  - 阿里云百炼 / 通义千问（`https://dashscope.aliyuncs.com/compatible-mode/v1`）
  - 硅基流动 SiliconFlow（`https://api.siliconflow.cn/v1`）
  - OpenRouter（`https://openrouter.ai/api/v1`）
  - 本地私有部署 Ollama / vLLM / OneAPI（`http://host.docker.internal:11434/v1`）
- **结构化输出容错**：
  - 默认附带 `response_format: {"type": "json_object"}`；若兼容网关返回 400/422 提示不支持 `response_format`，客户端自动降级重试一次。
  - JSON 解析器（`extract_json_payload`）自动剥离推理模型的 `<think>...</think>` 思考块及 Markdown 代码块围栏，提取合法 JSON 对象。

### 1.2 双层配置与安全隔离
- **配置优先级**：数据库持久化配置（`ai_service_configs`）优先；若未在页面保存过，则自动回退读取 `.env` 环境变量（`AI_ENABLED`、`AI_BASE_URL`、`AI_API_KEY`、`AI_MODEL` 等）。
- **家长 PIN 码隔离**：所有 `/api/ai/*` 配置、提示词预览、生成、审核、发布与删除接口均受 `X-Parent-Pin` 保护，防止孩子误触消耗额度或改动题库。
- **密钥脱敏**：API Key 仅在服务端保存，读取接口仅返回 `has_api_key` 与脱敏片段 `api_key_masked`（如 `sk-a••••••••9f2c`）；更新其他参数时留空密钥即可沿用原密钥。

---

## 2. 提示词（Prompt）工程规划

提示词引擎集中在 `backend/app/ai_prompts.py`（当前版本 `v1.0`），采用**三层装配架构**，并支持通过 `POST /api/ai/prompts/preview` 在调用模型前实时预览最终组装结果。

### 第一层：全局教研与安全 System Core（`BASE_SYSTEM_PROMPT`）
限定角色为 **7–16 岁前额叶执行功能训练与学科教研专家**，强制 5 条红线：
1. **80% 胜任区原则**：严格按 `junior`（7–10 岁）与 `senior`（11–16 岁）以及 `Lv.1–Lv.5` 难度梯度命题，杜绝超纲。
2. **正向零挫败原则**：解析与提示温和鼓励，禁用“马虎”“太笨”等责备措辞。
3. **科学严谨原则**：学科知识、古诗词原文、数学算式 100% 准确无歧义。
4. **内容安全原则**：积极健康，无暴力、恐怖或焦虑诱导元素。
5. **严格 JSON 输出协议**：仅返回顶层键为 `items` 的合法 UTF-8 JSON 对象。

### 第二层：专项模块规范 + 分龄 Few-Shot 示例
针对 4 大训练舱分别提供专属训练目标说明、字段契约以及 `junior` / `senior` 双分龄高质量 Few-Shot 示范：
- `reading`（审题舱）：强调 `segments` 拼接完整通顺、陷阱词精炼（1–3 处）、干扰项贴合真实粗心错因。
- `recitation`（记忆舱）：强调合理断句换行以适配 4 级渐进挖空、附带 `memory_tip` 与 `key_points`。
- `math_switch`（稳算舱）：强调相邻题目高频切换 `+ / - / ×`、干扰项刻意包含“惯性看错符号”和“进退位差 10”。
- `brake`（刹车舱）：强调短促清晰（≤6 字）的放行词/刹停词与科学反应时窗口。

### 第三层：动态任务参数 + 学习者诊断上下文 + 去重列表
每次生成时，后端自动组装 User Prompt：
- **基础规格**：目标模块、年龄段、学科、知识点/主题、难度档位描述、生成数量。
- **学习者诊断上下文**（可选勾选，来自 `ChildProfile` 与近 20 轮 `TrainingSession`）：
  - 当前心情（若疲惫/烦躁，提示题干更简洁友好）
  - 总体与本模块历史正确率、冲动误触率、平均 RT-SD
  - 自动生成的靶向建议（如正确率 <75% 则放缓坡度，冲动率 ≥15% 则强化停顿与惯性陷阱提示）
- **家长补充要求**：支持直接粘贴孩子平时作业错题、老师划的背诵重点，实现“一题举一反三”。
- **已有题库去重**：自动提取当前孩子/年龄段最近 8 条已存在题干或标题，要求模型避免重复。

---

## 3. 数据结构设计

### 3.1 数据库表结构（零破坏性新增表）

| 表名 | 作用 | 核心字段 |
| --- | --- | --- |
| `ai_service_configs` | OpenAI 兼容服务配置 | `provider_name`, `base_url`, `api_key`, `model`, `temperature`, `timeout_seconds`, `max_tokens`, `enabled` |
| `ai_generation_batches` | AI 生成批次与审计追踪 | `profile_id`, `module`, `age_group`, `subject`, `topic`, `difficulty`, `requested_count`, `generated_count`, `provider_model`, `prompt_version`, `diagnostic_context_json`, `status`, `latency_ms`, `prompt_tokens`, `completion_tokens` |
| `ai_generated_exercises` | 生成的练习条目（草稿→发布全生命周期） | `batch_id`, `profile_id`, `module`, `age_group`, `subject`, `difficulty`, `title`, `tags_json`, `payload_json`, `validation_notes_json`, `status` (`draft`/`published`/`rejected`/`archived`), `published_target_type`, `published_target_id` |

### 3.2 四大训练舱结构化 Payload 契约与自动校验护栏

#### A. 审题舱（`reading` → `AIReadingPayload`）
```json
{
  "subject": "数学",
  "difficulty": 2,
  "trap_type": "单位换算陷阱",
  "segments": [
    {"text": "一条彩带长 ", "is_trap": false},
    {"text": "2米", "is_trap": true},
    {"text": "，用去 ", "is_trap": false},
    {"text": "65厘米", "is_trap": true},
    {"text": "，还剩多少", "is_trap": false},
    {"text": "厘米", "is_trap": true},
    {"text": "？", "is_trap": false}
  ],
  "options": ["135厘米", "63厘米", "145厘米", "265厘米"],
  "correct_option_index": 0,
  "explanation": "先统一单位：2米 = 200厘米，200 - 65 = 135厘米。",
  "lock_seconds": 5,
  "tags": ["单位换算", "退位减法"]
}
```
- **校验护栏**：至少 2 个片段且含 1–5 处陷阱词（禁止整题全标）；选项去重且 `correct_option_index` 合法；`lock_seconds` 校准在 4–10 秒。

#### B. 记忆舱（`recitation` → `AIRecitationPayload`）
```json
{
  "title": "《山行》杜牧",
  "subject": "语文",
  "difficulty": 2,
  "content": "远上寒山石径斜，白云生处有人家。\n停车坐爱枫林晚，霜叶红于二月花。",
  "memory_tip": "按视线移动记忆：先望远处寒山与人家，再停步看眼前枫林与霜叶。",
  "key_points": ["石径斜", "白云生处", "坐爱枫林晚", "红于二月花"],
  "tags": ["唐诗", "写景"]
}
```
- **校验护栏**：规范换行符、校验正文长度与标题完整性，直接兼容前端 4 级挖空分词器。

#### C. 稳算舱（`math_switch` → `AIMathSwitchPayload`）
```json
{
  "a": 43,
  "b": 18,
  "op": "-",
  "answer": 25,
  "choices": [25, 61, 35, 24],
  "switched_from_prev": true,
  "trap_type": "减法误算成加法 + 退位漏借1",
  "hint": "先盯紧减号「-」，个位不够减要向十位借 1。",
  "difficulty": 2,
  "tags": ["退位减法", "符号切换"]
}
```
- **后台算式验算护栏（防大模型算错数）**：
  - 统一规范运算符为 `+` / `-` / `×`，小学低龄减法保证 `a >= b`；
  - 服务端严格计算 `expected = a op b`，若模型给出的 `answer` 有误则**自动修正并写入校验说明**；
  - 保证 `choices` 恰好 4 个不重复整数且包含 `expected`，不足时自动补全经典“看错符号/差10/差1”干扰项；
  - 按批次内连续顺序自动标记 `switched_from_prev`。

#### D. 刹车舱（`brake` → `AIBrakeScenarioPayload`）
```json
{
  "title": "太空陨石拦截站",
  "rule_summary": "看到绿灯航道快按推进键；一旦闪红出现陨石警报，立刻刹住手不要点！",
  "go_label": "航道安全 · 点！",
  "stop_label": "陨石警报 · 刹住！",
  "go_cues": ["安全航道", "能量补给", "星际绿灯", "护盾就绪"],
  "stop_cues": ["陨石警报", "黑洞禁区", "危险障碍"],
  "stop_ratio": 0.32,
  "ssd_ms": 240,
  "response_window_ms": 1450,
  "coaching_tip": "手腕放松轻放桌面，留半拍确认再出手。",
  "difficulty": 2,
  "tags": ["视觉抑制", "主题情境"]
}
```
- **神经科学安全边界护栏**：强制将 `stop_ratio` 限制在 `[0.25, 0.42]`、`ssd_ms` 限制在 `[160, 340]`、`response_window_ms` 限制在 `[1050, 1900]`，并自动剔除 `go_cues` 与 `stop_cues` 的重叠项。

---

## 4. 生成练习的端到端应用流程

```mermaid
flowchart TD
    A["1. 家长进入「家长看板 → AI 练习工坊」<br/>配置 OpenAI 兼容服务并测试连通"] --> B["2. 选择训练舱、知识点、难度与数量<br/>（自动带入孩子分龄与近期诊断上下文）"]
    B --> C["3. 后端 Prompt 引擎装配三层提示词<br/>调用 OpenAI 兼容 /chat/completions"]
    C --> D["4. JSON 容错提取 + Pydantic 强校验<br/>（稳算后台验算 / 刹车参数安全限幅）"]
    D --> E["5. 落库为草稿批次 (draft)<br/>家长逐题可视化预览、编辑微调或剔除"]
    E --> F["6. 一键发布至孩子端题库"]
    F --> G1["审题舱 → reading_questions<br/>（优先推送先圈词后解锁）"]
    F --> G2["记忆舱 → recitation_items<br/>（立即进入 4 级挖空 + SM-2 复习）"]
    F --> G3["稳算舱 → /api/training/math-exercises<br/>（优先出 AI 靶向题，用完衔接随机题）"]
    F --> G4["刹车舱 → /api/training/brake-scenarios<br/>（启动页切换 AI 主题方案或经典模式）"]
    G1 & G2 & G3 & G4 --> H["7. 孩子完成训练 → 自动打卡每日计划<br/>训练数据回流至下次 AI 生成诊断上下文"]
```

---

## 5. API 接口清单

### 家长端管理接口（需请求头 `X-Parent-Pin`）
- `GET /api/ai/config`：获取当前 AI 配置（含密钥脱敏状态与常见服务商快捷预设）
- `PUT /api/ai/config`：保存/更新 OpenAI 兼容服务配置
- `POST /api/ai/config/test`：实时测试接口连通性与延迟
- `GET /api/ai/templates`：获取 4 大模块模板元数据、示例主题与校验规则
- `POST /api/ai/prompts/preview`：预览完整组装的 System/User Prompt 与诊断上下文
- `POST /api/ai/generate`：调用 AI 生成练习草稿（支持 `auto_publish`）
- `GET /api/ai/batches` / `GET /api/ai/batches/{batch_id}`：查看生成历史批次与详情
- `PUT /api/ai/exercises/{exercise_id}`：编辑微调单题（自动重新校验并同步已发布记录）
- `POST /api/ai/exercises/{exercise_id}/status`：将草稿标记为 `rejected` / 恢复为 `draft` / `archived`
- `POST /api/ai/batches/{batch_id}/publish`：批量发布选中草稿至孩子端对应模块
- `DELETE /api/ai/exercises/{exercise_id}`：删除练习条目（若已发布，同步清理对应题库记录）
- `POST /api/ai/analysis/preview`：预览 AI 成绩分析提示词与完整训练指标快照
- `POST /api/ai/analysis/generate`：执行 AI 成绩深度诊断，落库 `ai_learner_analyses` 并返回附带科学体检评分的出题建议与每日计划建议
- `GET /api/ai/analysis/{profile_id}` / `DELETE /api/ai/analysis/{analysis_id}`：查询/删除孩子历史 AI 成绩诊断报告

### 孩子端只读消费接口（免 PIN）
- `GET /api/training/reading-questions?age_group=...`：已发布审题舱 AI 题自动置顶优先出现
- `GET /api/recitation?profile_id=...&age_group=...`：已发布记忆舱 AI 素材自动出现并标记待复习
- `GET /api/training/math-exercises?profile_id=...&age_group=...`：拉取已发布的稳算舱 AI 定制题池
- `GET /api/training/brake-scenarios?profile_id=...&age_group=...`：拉取已发布的刹车舱 AI 主题方案

---

## 6. AI 成绩诊断与双向闭环联动

1. **数据聚合层（`GET /api/parent/dashboard/{profile_id}?days=30`）**：
   - 输出 `recent_trends`（单次明细）、`daily_summaries`（按日汇总时长/正确率/冲动率）、`mood_correlations`（不同情绪签到下的表现关联）与 `progress_deltas`（窗口前后半段对比差值），同时驱动家长端交互式 SVG 图表与 AI 诊断输入快照。
2. **结构化诊断报告（`AILearnerAnalysisPayload`）**：
   - 包含 `headline`、`overall_stage`、`strengths`、`risk_signals`、`module_insights`、`recommended_exercises` 与 `recommended_plan`（经过服务端 `validate_and_normalize_analysis` 严格校验与参数限幅）。
3. **双端一键落地**：
   - **赋能 AI 出题**：前端点击「一键带入 AI 工坊出题」自动预填模块/知识点/难度/数量与出题指令；同时后端 `build_learner_diagnostic_context` 会自动读取该孩子最新一份 `ai_learner_analyses` 结论注入后续出题提示词。
   - **赋能每日计划**：家长可对 AI 建议计划「一键采纳为当前计划」或「载入编辑器微调」，实时复用 `evaluate_plan_science` 进行分龄科学性体检。
