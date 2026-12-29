# 静思实验室 FocusLab（7–16 岁前额叶执行功能训练系统）

面向多动、爱做小动作、计算粗心、审题不清、遇难情绪易崩溃、背书慢的 7–16 岁儿童与青少年，采用**分龄双主题 + 80% 胜任区自适应难度 + 全站防崩溃情绪护栏 + 家长诊断看板**设计的自托管 Web 应用。

## 核心功能
1. **双年龄段主题自动适配**：
   - `7–10 岁`：温暖柔和的「探索者模式」（Explorer）
   - `11–16 岁`：沉稳去卡通化的「专注力实验室」（Focus Lab）
2. **四大专项训练舱**：
   - **刹车舱（Stop-Signal / Go-No-Go）**：绿灯快按、红灯立刻刹停，专练动作抑制与持续注意。
   - **审题舱（先圈词、后解锁）**：强制锁定答题按钮 5–7 秒，必须先圈出题干中的单位/否定词/限定条件才解锁作答。
   - **稳算舱（变色符号高频切换）**：加减乘符号高频变色切换，自动识别“惯性看错符号”错误。
   - **记忆舱（阶梯挖空 + 间隔重复）**：支持导入学校真实古诗、文言文、英语段落，自动生成 4 级渐进挖空并按 SM-2 算法安排复习。
3. **全站防崩溃情绪护栏**：
   - 每日 15 秒情绪签到（疲惫/烦躁自动降低起步难度 1 档）
   - 80% 胜任区阶梯算法（连对 3 题温和升档，连错 2 题立即降档保护信心，连错 3 题自动弹出呼吸冷静舱）
   - 狂点躁动监测（1 秒内高频点击 ≥5 次自动触发 4-4-4 呼吸引导冷静舱）
   - 主动冷静奖励「情绪觉察徽章」
4. **科学每日训练计划（支持自由编辑与自定义）**：
   - 基于「抑制热身 → 黄金主训 → 认知切换 → 间隔巩固」三段式前额叶激活节律，内置 4 套分龄科学方案模板（均衡全能 / 专攻粗心审题 / 静心控冲动 / 8 分钟轻量护航）
   - 支持自由增删训练步骤、拖拽/上下调整顺序、自定义时长与目标题量、设定每周训练日与习惯锚点时段，并附实时科学合理性体检
   - 训练结束自动打卡同步计划进度并衔接“继续下一项”，状态疲惫/烦躁时支持一键切换轻量护航
5. **家长专享看板（PIN 码隔离）**：
   - **交互式成绩进展图表**：支持按 7/30/90 天与四大训练舱切换钻取，直观查看「正确率 vs 冲动误触率（含 80% 胜任区绿带）」「反应时 RT 与波动性 RT-SD」「每日专注时长达标柱状图」「情绪状态 × 表现关联」及前后阶段进展对比
   - 支持直接为孩子调整每日训练计划，并用 `[[陷阱词]]` 语法一键导入孩子平时的审题错题
6. **AI 成绩诊断与练习工坊（OpenAI 兼容服务接入）**：
   - 支持在家长看板或 `.env` 中接入任意 OpenAI 兼容接口（OpenAI、DeepSeek、通义千问、硅基流动、OpenRouter、本地 Ollama/vLLM 等），并提供一键连通测试与密钥脱敏存储
   - **AI 成绩深度分析与处方**：综合孩子近期正确率、冲动率、RT-SD、情绪关联与当前计划，自动输出分模块诊断、**可直接一键带入 AI 工坊的靶向出题建议**，以及**可一键采纳或载入编辑器微调的每日科学训练计划**（分析结论也会自动注入后续 AI 出题提示词）
   - 支持为**审题舱 / 记忆舱 / 稳算舱 / 刹车舱**四大训练舱生成结构化定制练习，内置后台算式验算与神经科学安全边界护栏，采用「草稿预览 → 家长微调审核 → 一键发布至孩子端」闭环流程（详见 `docs/ai-exercise-generation.md`）

---

## VPS + Docker 一键部署

### 前置要求
- 一台 Linux VPS（推荐 **2 vCPU / 2GB RAM** 及以上）
- 已安装 Docker 和 Docker Compose 插件

### 方式一：直接拉取 GitHub Container Registry 预编译镜像（推荐，支持 x86_64 与 ARM64）
无需在 VPS 上编译前后端，默认映射宿主机 `8080` 端口，**不会与 Nginx Proxy Manager（NPM）占用的 80/443 端口冲突**：
```bash
git clone https://github.com/sagehere/focuslab.git
cd focuslab
cp .env.example .env
# 编辑 .env 修改 POSTGRES_PASSWORD、PARENT_PIN 和 WEB_PORT（默认 8080）
nano .env
docker compose -f docker-compose.ghcr.yml up -d
```

在 **Nginx Proxy Manager (NPM)** 中新增一个 **Proxy Host**：
- **Domain Names**：你的域名（如 `focus.yourdomain.com`）
- **Scheme**：`http`
- **Forward Hostname / IP**：VPS 内网 IP（或 Docker 网关 IP，如 `172.17.0.1`）
- **Forward Port**：`8080`（与 `.env` 中的 `WEB_PORT` 一致）
- **SSL**：在 NPM 中正常勾选申请 Let's Encrypt 证书并开启 Force SSL

### 方式二：在 VPS 上本地构建启动
```bash
cp .env.example .env
nano .env
docker compose up -d --build
docker compose ps
```

启动完成后：
- 通过 NPM 配置的域名访问（或直接 `http://<VPS公网IP>:8080` 测试）。
- 平板端（iPad / 安卓平板）可在浏览器菜单选择**“添加到主屏幕”**，以 PWA 全屏无干扰模式运行。
- 家长看板默认 PIN 码为 `1234`（可在 `.env` 的 `PARENT_PIN` 中修改）。

### 数据备份（PostgreSQL）
```bash
docker compose exec db pg_dump -U focuslab focuslab > backup_$(date +%F).sql
```

---

## 本地开发运行
```bash
# 后端
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# 前端（另开终端）
cd frontend
npm install
npm run dev
```
