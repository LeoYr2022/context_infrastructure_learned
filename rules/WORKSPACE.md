# WORKSPACE.md - 目录路由速查

目标：让 AI 每轮 session 都能快速知道"去哪里找/放什么"。**找任何文件前先查这里。**

## 路由规则

### 项目与代码
- 写代码 / 跑脚本 / 一次性项目：`adhoc_jobs/<project>/`
- 工具脚本（邮件、语义搜索、分享报告等）：`tools/`
- 定时任务：`periodic_jobs/`

### 知识与记录
- 通用调研报告：`contexts/survey_sessions/`
- 思考 / 复盘 / 方法论：`contexts/thought_review/`
- 每日日志：`contexts/daily_records/`
- AI 会话归档：`contexts/ai_sessions/<source>/`（使用 ai_session_export 生成；搜索流程见 `rules/skills/ai_session_search_archive.md`）

### 系统与规则
- 可复用技术方案 / Skill：`rules/skills/`
- 核心公理（Axioms）：`rules/axioms/`
- 记忆系统：`contexts/memory/` + `periodic_jobs/ai_heartbeat/`（摩擦日志：`contexts/memory/FRICTION_LOG.md`）

## 命名规则
- 目录和文件名：小写 + 下划线 (snake_case)
- 临时一次性项目：`tmp_<name>/`
- 仓库内 Markdown 文档交叉引用统一使用相对路径，禁止硬编码本机盘符目录（如 `file:///d:/...`），避免目录改名后失效

## 本地环境与工具链
- 根目录 `.venv/` 为工作区级环境，用 `uv pip install` 管理依赖
- 需要隔离时在 `adhoc_jobs/<project>/.venv/` 建独立环境
- Windows Python 3.14 环境下避免默认安装 `matplotlib`（易在依赖/构建阶段超时阻塞）；需要图表时优先用库原生图表
- 本机生成 PPTX 或对接 Presentations / Google Slides 时，先读 `rules/skills/bestpractice_windows_presentations_and_slides.md`（因企业 DLP 透明加密磁盘 `.pptx` 模板，本机默认使用 Node.js `pptxgenjs` 替代 `python-pptx`，禁用 PowerPoint COM 导图核验）
- 本机离线 Tcl 静态与 Mock 校验解释器：`C:\ActiveTcl\bin\tclsh.exe`（`ActiveTcl 8.6.13`）
- 商业 EDA 手册库统一存放于 `adhoc_jobs/userguide/`，扩展名为 `.pda`（实为标准 PDF 原件 `%PDF-1.5`，用于适配本机环境；检索与解析直接按 PDF 按页读取即可，无需先改扩展名）

## 快速查询

- `userguide` → `adhoc_jobs/userguide/`（本地商业 EDA 官方手册库：`genus_dftuser.pda`、`tshell_mbist_user.pda`）
- `2010` → `adhoc_jobs/2010/`（Genus DFT 分块接链脚本深度专题、`DFT-001`–`DFT-019` 缺陷清单与 ActiveTcl 验证脚本）
- `tessent_shared_bus` → `contexts/survey_sessions/tessent_shared_bus_*` + `contexts/thought_review/tessent_shared_bus_tcd_retrospective_20261210.md`（Tessent MemoryBIST Shared Bus TCD 语法、RTL 映射与复盘）
- `tessent_mbist_low_power` → `contexts/survey_sessions/tessent_mbist_low_power_*`（Tessent MemoryBIST 低功耗设计：电源域、单步功耗预算、TestStep 批次、BISR 分域）
- `tessent_mbist_low_power_impl` → `contexts/survey_sessions/tessent_mbist_low_power_impl_20261215.md`（Tessent MBIST 低功耗实现方案：分岛→内部 Step→制造批次→PSRT/BISR 验收，含贯穿追踪表与 Q6 复算）
- `mbist_benchmark` → `adhoc_jobs/mbist_benchmark/`（Balanced 证据采集四模型同题测试：题本、原件检查点、评分与复跑说明）
- `memory_bist_low_power` → `contexts/survey_sessions/memory_bist_low_power_design_20261215.md`（通用 Memory BIST 低功耗：预算分级、跨厂商能力、排程算例、单宏手段、放行清单）
- `dft_article_summary_deck` → `adhoc_jobs/dft_article_summary_deck/`（基于 `pptxgenjs` + 几何审计的 DFT 专题演示稿工程）
- `reddit_twitter_digest` → `periodic_jobs/reddit_twitter_digest/`（每 3 天 Reddit 精选书评/笑话/幽默/少量科技并通过 Typefully API 推送至 Twitter/X）
- `ai_heartbeat` → `periodic_jobs/ai_heartbeat/`（每日 observer + 每周 reflector 记忆系统；Windows 启动步骤见目录内 `README.md`）
- `llmrelay_shim` → `tools/llmrelay_shim/`（llmrelay.site Claude 中转的 Claude Code 指纹改写代理，监听 `127.0.0.1:8317`；OpenCode `llmrelay/*` 模型依赖它运行，细节见目录内 `README.md`）

<!-- 随着你的项目增长，在这里添加活跃项目的快捷路由 -->
<!-- 格式：- `project-name` → `adhoc_jobs/project_name/` (说明) -->
<!-- 示例：- `weather monitor` / `weather_monitor` → `adhoc_jobs/weather_monitor/`（家庭气象数据采集与告警） -->
