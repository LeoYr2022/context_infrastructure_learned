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

## Python 环境
- 根目录 `.venv/` 为工作区级环境，用 `uv pip install` 管理依赖
- 需要隔离时在 `adhoc_jobs/<project>/.venv/` 建独立环境
- Windows Python 3.14 环境下避免默认安装 `matplotlib`（易在依赖/构建阶段超时阻塞）；需要图表时优先用库原生图表
- 本机生成 PPTX 或对接 Presentations / Google Slides 时，先读 `rules/skills/bestpractice_windows_presentations_and_slides.md`（因企业 DLP 透明加密磁盘 `.pptx` 模板，本机默认使用 Node.js `pptxgenjs` 替代 `python-pptx`，禁用 PowerPoint COM 导图核验）

## 快速查询

- `reddit_twitter_digest` → `periodic_jobs/reddit_twitter_digest/`（每 3 天 Reddit 精选书评/笑话/幽默/少量科技并通过 Typefully API 推送至 Twitter/X）
- `2010` → `adhoc_jobs/2010/`（Genus DFT 扫链脚本学习与手册阅读）

<!-- 随着你的项目增长，在这里添加活跃项目的快捷路由 -->
<!-- 格式：- `project-name` → `adhoc_jobs/project_name/` (说明) -->
<!-- 示例：- `weather monitor` / `weather_monitor` → `adhoc_jobs/weather_monitor/`（家庭气象数据采集与告警） -->
