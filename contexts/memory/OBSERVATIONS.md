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
