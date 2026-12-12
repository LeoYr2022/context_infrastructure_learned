# Memory Observations

这是三层记忆系统的 L1/L2 层。每日观察由 `periodic_jobs/ai_heartbeat/src/v0/observer.py` 自动写入，每周由 `reflector.py` 整理和蒸馏。

## 格式说明

每个日期条目格式如下：

```
Date: YYYY-MM-DD

🔴 High: [方法论/约束] 描述
🟡 Medium: [项目状态/决策] 描述
🟢 Low: [任务流水] 描述
```

### 优先级定义

- **🔴 High**：跨项目通用的经验教训、硬性约束、影响系统架构的重大决策。永久保留，候选晋升为 axiom 或 skill。
- **🟡 Medium**：活跃项目的关键进展、技术决策背景、未来几周仍需参考的信息。
- **🟢 Low**：日常任务流水、瞬时 debug 记录、临时上下文。定期垃圾回收。

## 如何加载记忆

不要全文加载这个文件（可能很大）。按需检索：

```bash
# 搜索特定主题
grep -n "关键词" contexts/memory/OBSERVATIONS.md

# 搜索最近 N 天
grep -A 20 "Date: $(date -v-7d +%Y-%m-%d)" contexts/memory/OBSERVATIONS.md
```

或使用语义搜索做跨日期语义检索（安装 [semantic-search-skill](https://github.com/grapeot/semantic-search-skill)）。

---

<!-- 以下是记录区域，由 observer.py 自动追加 -->

Date: 2026-12-11

🔴 High: [方法论/闭源EDA] 闭源 EDA 工具的语法调研与脚本审计必须先锁定对应版本官方专用手册原件与物理页码，明确声明 L1–L4 成熟度，并用静态不变量或本地解释器单测替代缺证据的 AI 互审；交叉审阅默认两轮封顶且缺证据项挂起为 Pending Evidence（出处：`contexts/thought_review/tessent_shared_bus_tcd_retrospective_20261210.md`、`adhoc_jobs/2010/deep_dive/verification_log.md`）。
🔴 High: [环境约束/Windows] 本机 Windows + 企业 DLP 环境下三项固定工具链约定：商业 EDA 手册以 `.pda`（实为 PDF）集中存放于 `adhoc_jobs/userguide/`；PPTX 默认走 Node.js `pptxgenjs` + 几何审计；离线 Tcl 验证使用 `C:\ActiveTcl\bin\tclsh.exe`（8.6.13）（出处：`rules/WORKSPACE.md`、`contexts/memory/FRICTION_LOG.md`）。
🔴 High: [视觉规范/Mermaid] Markdown 流程图默认纵向 `flowchart TB`（`LR` 仅限 <=3 短节点），统一带 `init` 样式头且节点 <=7、文案 <=2 行，防止预览器等比缩放成蚂蚁字（出处：`rules/COMMUNICATION.md`、`rules/skills/bestpractice_internal_visuals.md`）。
🟡 Medium: [项目状态/Tessent] Tessent MemoryBIST Shared Bus 两篇深度参考（TCD 语法指南 `tessent_shared_bus_tcd_survey_20261209.md` 与 RTL 映射机制 `tessent_shared_bus_tcd_rtl_mapping_20261210.md`）已完成 L3 静态闭环与跨文档语法对齐，待具备商业 Tessent License 后补 L4 实机验证。
🟡 Medium: [项目状态/2010] Genus 扫链脚本深潜专题（`adhoc_jobs/2010/deep_dive/`）完成 3 篇专题拆解、`DFT-001`–`DFT-019` 分级清单及 30/30 本地 ActiveTcl/Mock 验证；其中 `DFT-006`–`DFT-010` 及 `bist_brc.sdc` 匹配率待 Genus/STA 实机确认。
🟡 Medium: [流程试点/Context] Context Infrastructure 本地试点路线已定义（`contexts/thought_review/context_infrastructure_best_practices.md`）：先积累真实决策记录与出处，以“跨时间、>=2 个独立场景、有明确反例”作为规则晋升门槛。

Date: 2026-12-12

🔴 High: [工具链/记忆系统] ai_heartbeat 心跳链路完成 OpenCode V2 迁移并在本机落地：`periodic_jobs/ai_heartbeat/src/v0/opencode_client.py` 从 V1 API 重写为 V2（`/api/session`、`/api/session/{id}/prompt`、`/api/experimental/session/{id}/wait`、basic auth）；`periodic_jobs/ai_heartbeat/start_server.ps1` 将 `.env` 的 `OPENCODE_PASSWORD` 固定为 server 的 `OPENCODE_SERVER_PASSWORD`，消除 server 每次启动随机生成密码导致的 401 失配；observer/reflector 中硬编码的 `/path/to/your/workspace/` 占位符全部改为 `Path(__file__).resolve().parents[4]` 动态推导，模型经 `HEARTBEAT_MODEL` 环境变量或 `--model provider/model` 指定（默认 `azs/kimi-k3`）。
🔴 High: [规则写作/宿主泛化] `AGENTS.md`、`rules/skills/workflow_parallel_subagents.md`、`rules/skills/workflow_deep_research_survey.md` 完成 host-agnostic 重构：sub-agent 调用按宿主分接口描述（Codex 用 `collaboration.spawn_agent`/`wait_agent`，OpenCode 用 `task(subagent_type=...)` 与运行时 schema），删除绑定单一环境的 `multi_tool_use.parallel`、`background: true` 与历史模型别名清单；规则只固定委派边界（实现留主线程、review 可委派），调用细节以当前宿主运行时为准。
🟡 Medium: [项目状态/ai_heartbeat] 记忆自动积累链路首次端到端跑通：新增 `periodic_jobs/ai_heartbeat/README.md`（Windows 启动指南：venv 依赖、`.env` 配置、`schtasks` 每日 observer + 每周 reflector、常见故障表）与 `periodic_jobs/ai_heartbeat/.env.example`；本条 2026-12-12 观测即由 `periodic_jobs/ai_heartbeat/src/v0/observer.py` 经本地 OpenCode server 真实触发产生；`setup_guide.md` 同步重写为「已有工作区直接用、自动生成记忆为可选 Step 3」。
🟡 Medium: [规则演进/USER.md] `rules/USER.md` 重构为「已确认基础信息 + 有出处的近期工作区观察」两段式，移除上游模板中未证实的兴趣条目，明确阶段性项目观察不等于永久身份定性，其余项待本人确认后补充。
🟡 Medium: [规则演进/EDA·补记] 补记 12-11 观测窗口（23:55 写入）之后的遗漏：新增 `rules/skills/bestpractice_eda_offline_analysis.md`（85 行闭源 EDA 离线分析规范：`.pda` 手册检索、五类证据分层、ActiveTcl/Mock 验证、领域不变量优先与缺陷编号），并已在 `rules/skills/INDEX.md` 注册触发词。
🟢 Low: [维护/摩擦日志] `contexts/memory/FRICTION_LOG.md` 在本次观测窗口内一度被误清空，随后从 git HEAD 恢复（9 条历史条目保留），并追加 2 条当次踩坑记录（OpenCode V1→V2 路由、server 随机密码导致 401）。
🟢 Low: [配置/环境] 根 `.env.example` 的 OpenCode 段从 `OPENCODE_API_URL` 更新为 V2 三件套（`OPENCODE_BASE_URL=http://127.0.0.1:4096`、`OPENCODE_USERNAME`、`OPENCODE_PASSWORD`）。
