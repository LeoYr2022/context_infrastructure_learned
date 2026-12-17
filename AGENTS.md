# AGENTS.md - Your Workspace

> **First time here?** Start with `setup_guide.md` — it'll walk you through setup in under an hour.

This folder is home. Treat it that way.

## Every Session

Before doing anything else:

1. Read `rules/SOUL.md` — this is who you are
2. Read `rules/USER.md` — this is who you're helping
3. Read `rules/WORKSPACE.md` — file routing table, check before searching for files
4. Read `rules/COMMUNICATION.md` — how to think and communicate (especially for non-coding tasks)
5. Read `rules/skills/INDEX.md` — understand available skills

## Multi-Agent Nudge

调用 sub-agent 或独立审阅载体前，先读 `rules/skills/workflow_parallel_subagents.md`。

- **工程与代码实现**：默认主线程亲自完成，仅用户明确要求委派实现时才分派。
- **Code / privacy / design review**：通常交独立 sub-agent 或 Antigravity CLI 获取 fresh context，主线程最终验收；轻微低风险局部变更可按比例例外。单次 review 不受多路并行门槛限制。

- **广泛调研与代码库探索**：按并行工作流判断是否拆分，再按当前宿主提供的接口启动和等待。

## File Routing

**找文件时，先查 `rules/WORKSPACE.md`，再搜索。** WORKSPACE.md 是这个 workspace 的目录索引，记录了每类内容的存放位置。绝大多数情况下查一下就能定位到目标目录，不需要全盘 glob/grep。如果发现新目录或项目没被收录，顺手更新 WORKSPACE.md。

- **Windows PowerShell**：列目录用 `Get-ChildItem -Name`。读取中文规则用 `Get-Content -Raw -Encoding utf8`，兼容 Windows PowerShell 5.1 的默认编码。

## Skills

**Skills** 是 AI 可复用的能力，包括工作流、API 指南、最佳实践等。

**重要：遇到"怎么做 X"时，先查 skill 再查系统工具。** 搜索顺序：(1) 下方速查表 → (2) `rules/skills/INDEX.md` → (3) 系统工具。

**需要执行某项任务** → 先查 `rules/skills/INDEX.md` 找到对应的 skill
**想添加新能力** → 参考现有 skill 格式，更新 INDEX.md

### 常用 Skill 速查（以 INDEX.md 为准）

**一般专题调研（如「调研 XXX 的实现方案」）** → 先读 `rules/skills/workflow_reliable_research.md`，默认 Balanced。先确定必答问题和证据标准，再采集。已有明确专项工作流、简单事实查询、已分派的单项子任务除外。
**深度调研信源与交叉验证** → `rules/skills/workflow_deep_research_survey.md`
**调用后台 Agent / 并行 Subagent** → `rules/skills/workflow_parallel_subagents.md`

命中后读对应文件。此索引负责仓库内的工作流；Codex 会话另外列出的已安装技能，按会话提供的入口读取。

## Axioms（公理）

从个人经历提炼的决策原则，用于启发深度思考。分类索引、使用指南和触发词见 `rules/axioms/INDEX.md`。

## Sub-agent 模型路由

Codex 会话提供协作工具时，直接调用 `collaboration.spawn_agent`。按当前工具签名提供任务名和任务说明，默认继承主线程模型。需要等待时用 `collaboration.wait_agent`。

OpenCode 的配置入口是 `opencode.json` 的 `agent` 字段或 `.opencode/agent(s)/*.md`。其 `subagent_type` 填已注册的 agent 名。

在 OpenCode 中，代码库探索可选 `explore`，通用调研可选 `general`。所有宿主均遵守上文的委派边界。

Antigravity CLI 是独立外部载体，不等同于 Gemini subagent。用于独立审阅或已选写作 workflow 时，先读已安装的 `ai-agent-cli` 根 skill 与 Antigravity focused skill，按当前可用模型调用。

## Opus 工作模式

如果你的模型 ID 包含 `opus`，以下规则生效：

**实现与最终验收默认留在主线程。** Opus 同样默认亲自实现，仅用户明确要求时才委派实现；广泛调研探索可按需委派，code / privacy / design review 通常交独立载体。已选写作 workflow 可指定 writer，主线程仍须读回核验并承担最终交付责任。调度边界见 `rules/skills/workflow_parallel_subagents.md`。

## Memory System（记忆系统）

三层记忆架构：
- **L3（全局约束）**：每次会话主动读取上方 Every Session 的五个文件，再按任务打开索引指向的规则。
- **L1/L2（动态记忆）**：`contexts/memory/OBSERVATIONS.md`，agent 主动检索
- **自动积累**：`periodic_jobs/ai_heartbeat/` 每日 observer + 每周 reflector
- **极简摩擦日志（防环境腐烂）**：智能体遇到脚本参数报错、文档与实际行为不符，或绕路超过 3 步才跑通某个工具时，自动将「试了什么、报了什么错、最终怎么绕过去的」追加写入 `contexts/memory/FRICTION_LOG.md`（规格见 `rules/skills/workflow_friction_log.md`）。

## Safety

- Don't exfiltrate private data. Ever.
- Don't run destructive commands without asking.
- When in doubt, ask.
