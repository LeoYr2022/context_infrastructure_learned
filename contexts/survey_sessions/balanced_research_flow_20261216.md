# Balanced 调研流程图｜从提出问题到交付报告

**主 Agent 全程负责进度和验收。** 规划者先定义什么证据能改变建议，采集者先查最关键的一题，确认方向后再并行。独立审阅者另开上下文，自己回查原件。结构检查通过只是进入审阅的条件。

## ① 规划、采集与综合

```mermaid
%%{init: {"themeVariables": {"fontSize": "16px"}, "flowchart": {"nodeSpacing": 40, "rankSpacing": 50, "padding": 16}}}%%
flowchart TB
    A["主 Agent 确认用途<br/>版本与预算"] --> B["主 Agent 规划<br/>必答题、证据与反例"]
    B --> C["采集者先查关键题<br/>返回原文与适用条件"]
    C --> D{"规划者核对首批<br/>证据方向可用？"}
    D -->|否，调整查法| C
    D -->|是| E["分题并行采集<br/>按需提取、脚本复算"]
    E -->|冲突或强反例| D
    E -->|证据足够| F["规划者综合判断<br/>主 Agent 写入草稿"]
    D -->|缺关键依赖且无法推进| G["阶段交付<br/>列明缺口与续研点"]
```

**什么时候纠偏？** 首批回查是固定节点。之后遇到关键原件缺失、来源冲突、推翻建议的反例，或连续两轮没有新增有效证据，再由规划者决定换检索路径、做最小验证或暂停该分支。其他可推进的问题继续查。

## ② 结构检查、独立审阅与交付

```mermaid
%%{init: {"themeVariables": {"fontSize": "16px"}, "flowchart": {"nodeSpacing": 40, "rankSpacing": 50, "padding": 16}}}%%
flowchart TB
    A{"结构检查"} -->|1 或 2，修复或补证后重查| A
    A -->|0| C["R1 独立全面审阅<br/>新上下文，回查原件"]
    C --> D["主 Agent 逐条核实<br/>记录采纳或拒绝理由"]
    D -->|有实质修订且获授权| E["修订并重跑检查<br/>R2 只复核变更及影响"]
    D -->|无需实质修订| F{"主 Agent 最终验收"}
    E --> F
    A -->|无法推进| G["阶段交付"]
    F -->|有关键缺口| G
    F -->|全部满足| H["完整交付"]
```

**检查命令**：从仓库根目录运行 `python tools/check_survey.py tmp/<task_id>`。`1 INVALID` 表示格式或证据关联有误；`2 PARTIAL` 表示还有未解决的问题；`0 READY_FOR_REVIEW` 只说明登记项与正文、核查表能对应。

**审阅边界**：R1 区分确认错误、内部矛盾、缺少证据和可选增强。若用户只要求审阅，交付审阅意见即停止。完整调研中有实质修订才进入 R2；两轮后仍有影响决策的未决项，或必要审阅未完成，交付阶段结果。

**完整交付条件**：结构码为 0，必答题通过内容验收，主要反例已处理，独立审阅与处置有记录，交付文件与验收稿一致。报告首屏写明当前建议、关键依据、什么会改变建议、尚缺什么。

## 谁来做：当前默认配置

| 职责 | 角色 | 关键产物 |
|---|---|---|
| 协调与最终验收 | 主 Agent | `scratchpad.md`、`search_manifest.md`、最终报告 |
| 规划、纠偏、综合 | 主 Agent；用户指定委派时可用 `research-lead` | `questions.json`、首批判断、综合结论 |
| 分题检索与反证 | `research-collector` | 原件位置、短引、条件和缺口 |
| 批量摘取已定位字段（可选） | `research-extractor` | 逐项摘录与缺失项 |
| 写稿与证据登记 | 主 Agent；确定性计算交给脚本 | `draft.md`、`fact_check.md`、`progress.json` |
| 独立审阅 | `research-reviewer`，新上下文 | `review_r1.md`、按需 `review_r2.md` |

调研命令沿用当前会话模型，子代理默认继承父会话模型。用户指定模型时须符合服务和数据边界；不可用时报告阻塞。审阅者不得参与规划、采集或起草。

## Tessent MBIST 案例：流程走到了哪里？

先用 A 包查 `max_power_per_step` 的作用范围。首批回查发现 p.66 也将功耗列为 Controller 分配因素，因此把结论限定为手册未说明跨 Controller 自动求和。随后 B–E 并行查插入、Pattern/PSRT、BISR、低功耗控制，主线程用 Python 复算排程。

| 版本 | 记录 | 状态 |
|---|---|---|
| [归档报告](tessent_mbist_low_power_impl_20261215.md) `F673DE46…` | [原 R1](../../tmp/tessent_mbist_low_power_20261215/review_r1_kimi_20261216.md) → [原 R2](../../tmp/tessent_mbist_low_power_20261215/review_r2.md) | 原 R2 通过，核对过归档文件哈希。仅限文档审阅。 |
| [后续工作稿](../../tmp/tessent_mbist_low_power_20261215/draft.md) `8805D3CC…` | [另行指定的 Opus R1](../../tmp/tessent_mbist_low_power_20261215/review_r1.md) 后主线程改了工作稿，超出当时只审不改的要求 | Opus R2 因余额不足未完成。原 R2 结论不覆盖此稿。 |

流程依据：[工作流](../../rules/skills/workflow_reliable_research.md) · [命令与代理配置](../../opencode.jsonc) · [结构检查脚本](../../tools/check_survey.py)。案例中的 `tmp/` 链接指向本地工作记录。
