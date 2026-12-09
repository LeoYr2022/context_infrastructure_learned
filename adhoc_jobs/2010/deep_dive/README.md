# Genus DFT 分块接链脚本深度专题总索引

> [!CAUTION]
> 本目录关联企业 SoC 芯片层次与 Cadence 保密文档，严禁将相关脚本或手册内容提交至公网仓库。

本专题基于 [dft_chain_sys_top_wrap_2010.tcl](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl)（511 行）与 [dft_chain_script_guide.md](file:///d:/context-infrastructure/adhoc_jobs/2010/dft_chain_script_guide.md)，对照 *Genus Design for Test Guide, Product Version 22.1 (Aug 2023)*（下文 `p.xxx` 为物理页码），将 7 个执行阶段拆解为三篇专题文档。所有静态分析结论均在各专题中区分手册原文事实与工程推断，并标注未在 Genus 实机环境执行验证。

---

## 1. 学习阅读路线图

全脚本围绕先隔离时钟控制链（通道 0）、再按 `dont_scan` 分块缝合数据链（通道 `1..N-1`）、最后清理网表与交付后端的顺序推进：

```mermaid
%%{init: {"themeVariables": {"fontSize": "18px"}, "flowchart": {"useMaxWidth": false, "wrappingWidth": 260, "nodeSpacing": 28, "rankSpacing": 36, "padding": 14}}}%%
flowchart TD
    BASE["基线入门: dft_chain_script_guide.md<br/>(全流程概览与输入依赖)"] --> D1["专题 01: 阶段 A (L10-85)<br/>OCC 抽象段与双 Lockup 机理"]
    D1 --> D2["专题 02: 阶段 B/C/D (L88-283)<br/>TDRC、dont_scan 隔离与 Fixed Segment"]
    D2 --> D3["专题 03: 阶段 E/F/G (L285-511)<br/>网表清理、TCK 测试点、SDC 与后端交接"]
    D3 --> PATCH["实战排障: 按 3 篇对比修复片段<br/>在脚本副本上逐项收敛 P1/P2 缺陷"]
```

- **初学与全局对齐**：先读 [dft_chain_script_guide.md](file:///d:/context-infrastructure/adhoc_jobs/2010/dft_chain_script_guide.md)，确认上游必须注入的变量（`edt_cfg`、`vars(...)`、`CELL_*`）以及 7 阶段总体边界。
- **按执行时序精读**：依次阅读 [01_occ_and_lockup.md](file:///d:/context-infrastructure/adhoc_jobs/2010/deep_dive/01_occ_and_lockup.md) → [02_tdrc_isolation_and_stitching.md](file:///d:/context-infrastructure/adhoc_jobs/2010/deep_dive/02_tdrc_isolation_and_stitching.md) → [03_cleanup_testpoint_sdc_handoff.md](file:///d:/context-infrastructure/adhoc_jobs/2010/deep_dive/03_cleanup_testpoint_sdc_handoff.md)。
- **脚本修改与排障定位**：若需基于原脚本拉出修复副本，直接对照下表与各专题内的对比修复代码片段（原归档脚本保持只读）。

---

## 2. 三篇深度专题链接与核心知识点速览

| 专题文档 | 覆盖脚本范围 | 核心知识点与关键发现 |
|---|---|---|
| [01_occ_and_lockup.md](file:///d:/context-infrastructure/adhoc_jobs/2010/deep_dive/01_occ_and_lockup.md) | 阶段 A [L10–85](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L10-L85)<br>联动 [L326–335](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L326-L335) | **1. 三类 OCC 与通道 0 隔离**：解析 Child OCC（`clock`，length 6）、Parent OCC（`slow_clock`，length 6）与 Mini-OCC（`ltest_clk`，length 7）的架构分工，以及凭借 `-incremental`（`p.376`）冻结 EDT 通道 `0` 的机理。<br>**2. `-skew_safe` 与双 Lockup 时序**：核对 Table 9-1/9-2（`p.322, 336–340`）与 RTZ/RTO 波形，讲透为何段尾已有终端 `lu` 后，在 Row 1（`fall->rise`）与 Row 4（`rise->fall`）仍需补插 `NegEdge`/`PosEdge` `lff` 形成 back-to-back 双 lockup，并说明 `dft_lockup_element_type`（`p.337`）与 `dft_exclude_tdrc_fail_seg`（`p.142, 152`）。<br>**3. 阶段 A 四处缺陷修复**：修正 `L12–16` `u_aon_top` 全芯片抓取 OCC、`L31` 漏断 `edt_scan_in[0]`、`L49–60` 循环内盲删 `miniocc_sd*_buf` 与 `L76` 列表级 `string match` 越界。 |
| [02_tdrc_isolation_and_stitching.md](file:///d:/context-infrastructure/adhoc_jobs/2010/deep_dive/02_tdrc_isolation_and_stitching.md) | 阶段 B/C/D [L88–283](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L88-L283)<br>联动 [L501–511](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L501-L511) | **1. TDRC 回溯与扫描替换因果链**：拆解 `check_dft_rules` 反向追踪（`p.149–162`）、OCC 必须关 `dft_identify_top_level_test_clocks false`（`p.74, 149`）的原因，以及 `.dft_status` → `L128 .preserve false` → `L132 replace_scan`（vs `convert_to_scan`，`p.289, 985, 1112`）依赖关系。<br>**2. `dft_dont_scan` 分块隔离推演**：完整推演 `u_aon_top`、`sys_top + u_mem_wrap`、`sys_top` 非 `u_mem_wrap`、默认分支与 `L172`/`L274` 多次 `source dft_dontscan` 的状态流转（配 Mermaid 状态图）。<br>**3. Fixed Segment 与多电源域切分**：剖析 `L200–216` 时钟分频/门控 `define_scan_fixed_segment` 对 scanDEF `+ ORDERED`（`p.403–404`）、跨时钟域（`set_compatible_test_clocks` / `[DFT-404]`，`p.315, 1104`）和链长均衡的影响，`append` 拼接风险与 `L215/L260 preserve` 切换；对照 Chapter 22（`p.1005–1014`）拆解 `L219–250` 四电源域链数估算（约 `247–248 bits/链`）及设计权衡。<br>**4. 阶段 B/C/D 修复**：覆盖 `L155–164` `sys_top` 三重错误（`ture`、裸字符串、漏 `bg_chain`）、`L191–192` 漏断 `edt_scan_in[$i]` 与 `L255` `-chains` 通配符展开风险。 |
| [03_cleanup_testpoint_sdc_handoff.md](file:///d:/context-infrastructure/adhoc_jobs/2010/deep_dive/03_cleanup_testpoint_sdc_handoff.md) | 阶段 E/F/G [L285–511](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L285-L511)<br>对照 [L18](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L18), [L115–117](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L115-L117) | **1. 网表清理与 POCC 绑 1 隐患**：解析 `remove_assigns` + `delete_unloaded_undriven`、两轮 `u_tessent_persistent_cell_*` 删除重叠与误删时序锚点风险，以及未入链父 OCC `scan_in` 绑常数 `1` 掩盖漏连的隐患（`p.174`）。<br>**2. 三级 `add_user_test_point` 门级拓扑**：画出完整门级 Mermaid 图与 8 行真值表，推导 $S_{\text{new}} = S_{\text{orig}} \lor \neg(\text{bist\_mode} \lor \text{scan\_mode})$ 的低功耗门控意图，修复 `L348`/`L356` 漏取 `.name` 与多实例重名冲突（`p.228–229`）。<br>**3. BIST SDC 生成器与命名清洗**：逐行剖析 `L389–444` Legacy UI 段内 `CPR @ bist` 生成时钟与两类 `set_clock_groups -asynchronous`，给出多时钟最小周期、空值保护、单引号与 `-source` 包装的 4 处修复，并分析 `change_name` 在 SDC 之后改名的失配风险。<br>**4. 交接资产与保护恢复落空**：详解 `keep_boundary.tcl`（`L456 suspend` 死锁风险）、`mem_ck.tcl` 与 `report_scan_registers`（`p.183–185`），论证 `L116`（`get_db modules $module`）与 `L502/L510`（`get_db modules -if .name==$module`）因 `.name` 带设计前缀导致 18 类时钟模块保护恢复落空的风险（标注未实测）。 |

---

## 3. 跨文档术语、命令与脚本位置对照表

### 3.1 关键命令与属性对照（Legacy / 脚本写法 vs Stylus CUI 原生）

| 命令 / 属性 | 脚本写法与行号 | Stylus CUI 原生写法 | 手册页码 | 核心作用与跨专题关联 |
|---|---|---|---|---|
| 抽象段定义 | `define_dft abstract_segment`（`L24, L27, L45`） | `define_scan_abstract_segment` | `p.141–143, 357–358` | 把 OCC / Mini-OCC 建模为自带内部链的黑盒段；专题 01 详述其参数与 `-skew_safe` 规则 |
| 顶层测试时钟自动识别 | `set_db dft_identify_top_level_test_clocks false`（`L123`） | 同左（根属性） | `p.74, 149` | 阻止回溯 PI 自动分裂测试时钟域，避免破坏 OCC 移位时钟结构（专题 02） |
| TDRC 与违例报告 | `check_dft_rule`（`L63`）、`check_dft_rules`（`L125, 198, 276`）、`report_dft_vio`（`L277`） | `check_dft_rules`、`report_dft_violations` | `p.74, 149–186` | 写入 `.dft_status`（`Passes DFT rules` / `Fails DFT rules` / `Dont scan`），决定能否替代与入链（专题 02） |
| 非扫描转扫描单元 | `replace_scan`（`L132`） | `convert_to_scan` | `p.289, 985–986, 1112` | Legacy 兼容命令；未替换则 `connect_scan_chains` 报 `[DFT-512]`（专题 02） |
| 层次免扫控制 | `.dft_dont_scan true/false/inherited`（`L21, 35, 140–170, 262–268`） | 同左 | `p.121, 187–189` | `true` 向下继承，局部 `false` 打破继承；阶段 C 实现分块隔离，阶段 D 统一复原（专题 02） |
| 固定顺序扫描段 | `define_scan_fixed_segment`（`L214`） | 同左 | `p.80, 353, 403–404` | 捆绑时钟分频/门控触发器生成 scanDEF `+ ORDERED` 段；跨时钟域或混沿易触 `[DFT-404]`（专题 02） |
| 扫描链连接 | `connect_scan_chains -incremental`（`L81, 255`） | 同左（正式选项 `-elements`） | `p.376, 1006–1014` | `-incremental` 保护已建 `occ_chain` 不受阶段 C 破坏（专题 01、02） |
| 用户控制测试点 | `add_user_test_point`（`L341, 350, 358`） | 同左（返回新实例句柄） | `p.228–229` | 在 `tck_mux/${CELL_S}` 构成功能态低功耗钳位逻辑，专题 03 给出拓扑与句柄修复 |
| UI 模式与保护开关 | `set_db common_ui false`（`L389`）、`ui_respects_preserve`（`L49, 291, 325, 369, 439`） | `set_db common_ui`、`ui_respects_preserve` | `p.46, 962` | 切换 Legacy UI 执行 `find`/`get_attr`/`change_name` 与网表删除；`eval_legacy` 在本手册无收录（专题 01、03） |
| 未驱动与状态检查 | `check_design -und`（`L437`）、`report_scan_registers -dont_scan / -fail_tdrc`（`L466–467`） | `check_design -undriven`、`report_scan_registers` | `p.74, 174, 183–185` | 排查 X 源悬空线网与归档未上链寄存器清单（专题 03） |
| 边界与模块保护 | `.boundary_opto`（`L450`）、`.preserve`（`L128, 215, 260, 364, 502`）、`.dont_touch`（`L116, 510`） | 同左（注意 `modules` 查询前缀差异） | `p.270, 280, 833–834, 1039–1042` | 专题 03 揭示 `L502/L510` `.name==$module` 匹配落空风险与阶段 B 非对称恢复问题 |

### 3.2 脚本问题与风险统一编号速查（`DFT-001`–`DFT-019`）

完整编号定义与验证状态见 [dft_chain_script_guide.md](file:///d:/context-infrastructure/adhoc_jobs/2010/dft_chain_script_guide.md#L148-L181) 与 [verification_log.md](file:///d:/context-infrastructure/adhoc_jobs/2010/deep_dive/verification_log.md)（可执行测试脚本：[verify_tcl_fixes.tcl](file:///d:/context-infrastructure/adhoc_jobs/2010/deep_dive/verify_tcl_fixes.tcl)）：

1. **确定性错误**：`DFT-001`（[L162](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L162) `ture`）；`DFT-002`（[L191–192](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L191-L192) 重复断 `edt_scan_out[$i]`）；`DFT-003`（[L155–164](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L155-L164) 裸字符串 `set_db u_dsp` 与漏设 `bg_chain 1`）；`DFT-004`（[L394–434](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L394-L434) `bist_brc.sdc` 缺空值保护、`0` 组非法语法、单引号与未安全引用的 `-source`）；`DFT-005`（[L12–16](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L12-L16) `u_aon_top` 抓全芯片 OCC 与 [L76](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L76) 列表 `string match` 越界）。
2. **工具行为待验证**：`DFT-006`（[L31–32](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L31-L32)、[L191–195](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L191-L195) 裸写 `[0]`/`[$i]` 的标准 Tcl 方括号命令替换风险）；`DFT-007`（[L348/L356](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L348-L356) CUI 句柄直接拼引脚与多实例固定 `-name` 重名）；`DFT-008`（[L502/L510](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L502-L510) `.name==$module` 匹配是否为空）；`DFT-009`（[L255](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L255) `-chains` 通配符展开）；`DFT-010`（[L53/58/310/320](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L310) `eval_legacy` 传 CUI 对象列表）。
3. **设计意图待确认**：`DFT-011`（[L31](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L31) 是否需同时断 `edt_scan_in[0]`）；`DFT-012`（[L155–164](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L155-L164) `sys_top` 分支是否应放开 `mbst_bap_ins`）；`DFT-013`（[L326–335](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L326-L335) 悬空父 OCC 绑 `1`）；`DFT-014`（末尾时钟模块 `size_ok` vs `dont_touch` 后端约定）；`DFT-015`（abstract segment TDRC 失败默认阻断建链）。
4. **工程优化建议**：`DFT-016`（断点续跑边界）；`DFT-017`（[L200–216](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L200-L216) `append` 改 `lappend`/`concat` 与跨时钟域评估）；`DFT-018`（[L49–60](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L49-L60) 移出循环与 [L304–322](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L304-L322) 合并去重）；`DFT-019`（批处理 `suspend`、`OUTPUT_dir`/`output_dir`、`bist_brc.sdc` 与 `change_name` 顺序对齐、命令缩写补全）。
