# `dft_chain_sys_top_wrap_2010.tcl` 解读（v2，已按独立审查修订）

- 脚本：[dft_chain_sys_top_wrap_2010.tcl](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl)（511 行）
- 文档：[genus_dftuser.pda](file:///d:/context-infrastructure/adhoc_jobs/2010/doc/genus_dftuser.pda) = *Genus Design for Test Guide, Product Version 22.1 (Aug 2023)*。PDF 物理页码与页脚页码一致，下文 `p.xxx` 即此页码。
- 审查记录：`tmp/review_2010/review_report.md`

> [!CAUTION]
> 本目录含企业芯片信息和 Cadence 保密手册，已在根 `.gitignore` 中屏蔽（`adhoc_jobs/2010/`、`*.pda`）。不要移出该目录或提交到公网仓库。

## 一句话意图

在 **Genus** 中，对已插入 **Tessent EDT/OCC/MBIST** 的 SoC 顶层（`sys_top` / `sys_top_wrap`），按子模块和电源域逐块把扫描链接到各自 EDT 的通道上：
- EDT 通道 0 留给 OCC（时钟控制器）链
- 通道 1..N-1 接普通寄存器链

之后清理 Tessent 冗余单元，生成 BIST 时钟 SDC，并输出 keep_boundary、mem_ck 和各类报告。

---

## 1. 输入依赖（脚本不定义，必须由上游提供）

| 变量 / 条件 | 用途 |
|---|---|
| `edt_cfg` | 核心配置表，每条 8 个字段：`name lcmin lcmax c_cnt i_cnt o_cnt inst sm` |
| `vars(design)`、`vars(design,prefix)` | 顶层名，决定分支和 dontscan 文件名 |
| `vars(scan_mode)`、`vars(bist_mode)` | test point 接的测试信号 |
| `vars(dft_or)`、`vars(dft_inv)` | test point 用的 OR / INV 库单元 |
| `vars(rpt_dir)`、`vars(INPUT_dir)`、`vars(OUTPUT_dir)`、`vars(output_dir)` | 目录键。`OUTPUT_dir` 与 `output_dir` 是两个不同的 key，都要定义 |
| `script_home` | 用于 source `DFT/SYN/input/dft_dontscan.<design>.tcl` |
| `CELL_O/I/S/ON/OR1/OR2/CG` | 库单元 pin 名 |
| 目录 `db/` | `write_db` 需要它已存在 |
| Genus 内存态 | 上游已定义 shift_enable、test_mode 等 DFT 信号（否则 `check_dft_rules` 无法工作），并已读入功能 SDC 时钟（阶段 F 要查 `clocks` 和 `period`） |

> [!NOTE]
> `edt_cfg` 的 8 个字段里，脚本只用到 `name` 和 `inst`，其余为 `foreach` 位置对齐，推测供 Tessent 生成脚本使用。`inst` 为 `.` 时转成 `*`。

---

## 2. 整体结构（7 个阶段）

```mermaid
%%{init: {"themeVariables": {"fontSize": "18px"}, "flowchart": {"useMaxWidth": false, "wrappingWidth": 260, "nodeSpacing": 28, "rankSpacing": 36, "padding": 12}}}%%
flowchart TD
    A0["上游：edt_cfg / vars / CELL_* 已定义<br/>netlist 已含 Tessent EDT、OCC、MBIST"] --> A
    subgraph A["阶段 A  OCC 链（L10-85）"]
      A1["每个 EDT：找 OCC 实例<br/>断开 scan_in/out"] --> A2["define_dft abstract_segment（Legacy 语法）<br/>child OCC 用 clock，parent OCC 用 slow_clock，长度 6"]
      A2 --> A3["define_scan_chain occ_chain_name<br/>EDT 通道 0"]
      A4["mini-OCC（sib_sti）<br/>abstract_segment 长度 7，删除 sd_buf"] --> A5
      A3 --> A5["check_dft_rule<br/>connect_scan_chains -incremental<br/>OCC 段接入 occ_chain"]
    end
    A --> B
    subgraph B["阶段 B  全局准备（L88-135）"]
      B1["clock_* 模块 dont_touch false"] --> B2["source dft_dontscan.design.tcl<br/>关闭顶层测试时钟自动识别"]
      B2 --> B3["check_dft_rules<br/>通过 DRC 的寄存器 preserve false"]
      B3 --> B4["replace_scan<br/>write_db tmp_after_replace_scan.db"]
    end
    B --> C
    subgraph C["阶段 C  逐块接链（L141-263），每个 edt_cfg 条目一次"]
      C1["dont_scan 隔离：<br/>顶层 true，只放开当前块<br/>并重新 source dft_dontscan（L172）"] --> C2["define_scan_chain name_chain_i<br/>i = bg_chain .. 通道数-1"]
      C2 --> C3["check_dft_rules + 违例报告"]
      C3 --> C4["分频/门控寄存器<br/>define_scan_fixed_segment"]
      C4 --> C5["connect_scan_chains -incremental<br/>report_scan_chains"]
      C5 --> C6["当前块 dont_scan true"]
      C6 -->|下一条| C1
    end
    C --> D["阶段 D  恢复（L265-281）<br/>write_db connect_pd_chain.db<br/>dont_scan 恢复 inherited，最终 DRC，输出 memlist.txt"]
    D --> E
    subgraph E["阶段 E  网表清理（L285-387）"]
      E1["remove_assigns / 删除无负载无驱动线网"] --> E2["删除无扇出的 tessent_persistent_cell"]
      E2 --> E3["pocc 的 scan_in 悬空则接常数 1"]
      E3 --> E4["TCK clock mux 选择端三次 add_user_test_point"]
      E4 --> E5["删除无负载的 ICG 和 bist_brc buf"]
    end
    E --> F["阶段 F  Legacy UI（L389-444）<br/>生成 bist_brc.sdc<br/>check_design、change_name"]
    F --> G["阶段 G  收尾（L448-511）<br/>keep_boundary.tcl、area/qor/dont_scan 报告、mem_ck.tcl<br/>clock 单元恢复 preserve / dont_touch"]
```

### 产物

| 产物 | 位置 | 行号 | 说明 |
|---|---|---|---|
| `rpt_dft_chain_occ` | 当前目录 | L85 | OCC 链报告 |
| `tmp_after_replace_scan.db` | 当前目录 | L135 | 在阶段 C 循环之前写出，不含任何块的链 |
| `rpt_dft_chain_1<name>` | 当前目录 | L258 | 每块链报告 |
| `rpt_dft_vio_<name>.gz` | `$vars(rpt_dir)/` | L199 | 每块 DRC 违例 |
| `db/connect_pd_chain.db` | `db/` | L265 | 所有块接完后的数据库 |
| `rpt_dft_vio_f.gz` | `$vars(rpt_dir)/` | L277 | 最终 DRC |
| `memlist.txt` | `$vars(INPUT_dir)/` | L279 | memory 列表（写进了 INPUT 目录） |
| `undr.chk_d` | 当前目录 | L437 | `check_design -und` 输出 |
| `bist_brc.sdc` | `$vars(OUTPUT_dir)/` | L394 | BIST 时钟约束 |
| `keep_boundary.tcl` | `$vars(output_dir)/` | L448 | boundary_opto 为 false 或 strict_no 的层次 |
| `report_area_after_chain.gz`、`report_qor_after_chain.gz` | `$vars(output_dir)/` | L464-465 | 面积和 QoR |
| `rpt_dft_dont_scan_after_chain` | `$vars(output_dir)/` | L466-467 | 未上链寄存器，含 dont_scan 和 fail_tdrc 两段 |
| `mem_ck.tcl` | `$vars(output_dir)/` | L471 | memory 时钟 pin 列表 |

---

## 3. 核心技巧：用 dont_scan 实现分块接链（阶段 C）

1. **隔离**：`current_design .dft_dont_scan true`，再把当前块 `${ins}` 设为 false（MBIST BAP 也设 false）。dont_scan 向下继承（p.187-189），所以只有当前块里的寄存器可扫描。
2. **重新钉死例外**：L172 在放开当前块后，再次 `source dft_dontscan.<design>.tcl`，把块内不该上链的寄存器重新设回 `dont_scan true`。
3. **定义链**：从 EDT 通道 `bg_chain`（=1，通道 0 属于 OCC）开始，为每个 `edt_scan_in[i]/edt_scan_out[i]` 定义一条 `define_scan_chain`。
4. **增量连接**：`connect_scan_chains -incremental -chains ${name}_chain_*`。p.376：`-incremental` 不改动已连好的链，不能与 `-dft_cfg_mode` 同用。
5. **锁住**：当前块设回 `dont_scan true`，处理下一个块。

全部处理完后（阶段 D）统一恢复 `inherited` 并做最终 DRC。

特殊分支：
- `inst == u_aon_top`：顶层设 false，其他块设 true，剩余寄存器归 aon。
- `vars(design) == sys_top` 且 inst 为 `u_mem_wrap`：排除 `u_dsp / u_m55 / u_display_top`。
- L219-249 注释掉的 `##x-: todo` 是 `sys_top_wrap` 四个电源域按链编号手动分配的方案，未启用。

---

## 4. 关键命令与参数（对照文档）

| 脚本写法 | 手册 | 说明 |
|---|---|---|
| `define_dft abstract_segment ...` | `define_scan_abstract_segment`，p.141-143 | `define_dft` 是 Legacy UI 兼容写法，CUI 原生命令是 `define_scan_abstract_segment`。OCC 被当作自带内部链的黑盒段，长度 6（OCC）或 7（mini-OCC）。必须在 DRC 之前定义，并通过 DRC 才能接入 |
| `-skew_safe` | p.141、p.336-337 Table 9-2 | 声明段尾已有 lockup。工具按 Table 9-2 决定段尾与下一扫描位之间是否还要补 lockup（行 1、4 需要额外 lockup） |
| `-skew_flop` | p.141（仅语法处出现） | 与 `-skew_safe` 配合，推测指段尾保护单元为触发器而非锁存器，手册未展开，需以实际报告确认 |
| `-clock_port clock` / `slow_clock` | 同上 | 用实例名是否含 `*child*` 区分 child OCC（`clock`）和 parent OCC（`slow_clock`） |
| `define_scan_chain -name -sdi -sdo` | p.353 | sdi/sdo 指向 EDT 的 hpin |
| `connect_scan_chains -incremental -chains -elements` | p.376 | 见第 3 节 |
| `define_scan_fixed_segment` | p.80、p.353、p.404 | 固定顺序段，生成 scanDEF 的 ORDERED 段 |
| `check_dft_rules` / `report_dft_violations` | p.74、p.152、p.179 | 通过的寄存器 `dft_status` 为 `Passes DFT rules`（p.186） |
| `dft_identify_top_level_test_clocks false` | p.149 | 关闭从时钟 pin 回溯 PI 自动识别测试时钟 |
| `dft_exclude_tdrc_fail_seg` | p.142、p.152 | 默认 false：abstract segment 有 DRC 违例会阻断建链。设 true 才排除违例段继续建链。本脚本未设置 |
| `replace_scan` | 正文无此命令 | 手册正文（p.289、p.985）使用 CUI 命令 `convert_to_scan`。`replace_scan` 只出现在 DFT-512 报错说明（p.1104、1110、1112）和 p.1130 旧索引，是 Legacy 兼容命令。没转换的寄存器接链时报 DFT-512 |
| `dft_dont_scan` | p.187-189 | 默认 inherited，true 向下继承 |
| 三次 `add_user_test_point` | p.228-229 | 见下方电路推导 |
| `ui_respects_preserve`、`common_ui`、`eval_legacy` | p.962（仅前者）、p.46（`common_ui`）、手册无 `eval_legacy` | Genus 通用开关，不属于 DFT 命令 |

### TCK mux 选择端三次 test point（L338-362）的实际电路

1. 第一级：在 `tck_mux/${CELL_S}` 插入 OR 门 `u_dft_bist_ck_lp_or`，`OR1` 接原选择信号 S_orig，`OR2` 接 `bist_mode`，输出驱动 mux 的 S 端。
2. 第二级：位置是这个 OR 门的 `OR2` 引脚，不是 S 主干。在 `OR2` 前串入反相器，`OR2` 变成 ¬bist_mode。
3. 第三级：在反相器输入前串入 OR 门，接 `scan_mode`，反相器输入变成 bist_mode ∨ scan_mode。

结果：

$$S_{new} = S_{orig} \lor \neg(\text{bist\_mode} \lor \text{scan\_mode})$$

功能模式（两个模式信号都为 0）S 恒为 1，推测为低功耗锁定（实例名含 `_lp_`）；任一测试模式有效时，S 回到 S_orig。

---

## 5. 踩坑与风险清单（统一编号 `DFT-001`–`DFT-019`，按性质四分类）

> 各深度专题与总索引均引用下方统一编号及定性；完整测试与实机状态见 [verification_log.md](file:///d:/context-infrastructure/adhoc_jobs/2010/deep_dive/verification_log.md)。

> [!CAUTION]
> **一、确定性错误（静态语法或代码逻辑可 100% 证实）**
> - **`DFT-001`（L162）**：`ture` 拼写错误，应为 `true`。
> - **`DFT-002`（L191–192）**：连续两行重复断开 `edt_scan_out[$i]`（对照 L177–180 旧版注释，原意为成对断开 `in`/`out`）。
> - **`DFT-003`（L155–164）**：`sys_top` 分支漏设 `set bg_chain 1`（首次进入该分支会在 L190 报变量未定义），且 **L158–160** 对裸字符串调用 `set_db u_dsp ...`（缺少 `[get_db hinsts u_dsp]`）。
> - **`DFT-004`（L394–434）**：`bist_brc.sdc` 生成缺陷——无传播时钟时缺空值保护；`bist_brc_num == 0` 时写出无 `-group` 的非法 `set_clock_groups`；L424/L431 单引号名字在 SDC 中保留为字面字符；L416 `-source` 输出裸路径未包 `get_ports/get_pins` 且未做总线方括号安全引用。
> - **`DFT-005`（L12–13、L76）**：`u_aon_top` 抓全芯片 OCC（`*tessent_occ*_inst` 无层次过滤，放最后仍会与其他块重叠定义段并在 L81 争抢连接）；L76 对列表字符串整体做 `string match *${inst_n}*`，`inst` 为 `.` 时恒命中并全量并入 `ab_seg_mini_occ_*`。

> [!WARNING]
> **二、工具行为待验证（需在目标版本 Genus 实机核实）**
> - **`DFT-006`（L31–32、L191–195）**：裸写 `$edt_ins($name)/edt_scan_out[0]` 与 `edt_scan_in[$i]` 在标准 ActiveTcl 8.6 中已实测报 `invalid command name "0"` / `"3"`；Genus 22.1 手册示例混用 `{in[0]}` 与 `P_in[$i]`，需实机确认 Genus 是否内置总线下标拦截，建议用 `format {%s/edt_scan_in[%d]}` 规避。
> - **`DFT-007`（L348、L356）**：直接用 `$tckmx_ins/$CELL_OR2` 拼引脚名，未像 L339 那样取 `.name`（带 `inst:` 前缀句柄是否被 Genus 接受需实机验证）；多 `tck_mux` 实例下固定 `-name` 也存在重名风险。
> - **`DFT-008`（L502、L510）**：用 `get_db modules -if .name==$module` 恢复时钟模块保护（对比阶段 B L116 `get_db modules $module` 与 L18 `.module.base_name`），若 `.name` 带 `<design>/` 前缀则匹配为空，恢复保护落空，需实机确认。
> - **`DFT-009`（L255）**：`-chains ${name}_chain_*` 依赖通配符展开，不支持时可能静默连 0 条链，需核对 `rpt_dft_chain_1<name>`。
> - **`DFT-010`（L53、58、310、320）**：将 CUI 对象列表直接拼入 `eval_legacy "edit_netlist delete ..."`，多实例或特殊命名下的兼容性需实机验证。

> [!IMPORTANT]
> **三、设计意图待确认（取决于上游网表、芯片架构或后端约定）**
> - **`DFT-011`（L31）**：通道 0 是否必须断开 `edt_scan_in[0]`，取决于接入 Genus 前上游网表该引脚是否存在既有连接。
> - **`DFT-012`（L155–164）**：`sys_top` 分支未放开 `mbst_bap_ins`（而默认分支与 AON 分支均放开），需确认 `sys_top` 架构下 BAP 是否故意不在此处上链。
> - **`DFT-013`（L326–335）**：悬空父 OCC 的 `scan_in` 静默接常数 `1`，需核对日志中的 `CONSTANT 1 for ...` 是有意闲置的 POCC，还是漏连/TDRC 失败的 OCC。
> - **`DFT-014`（L480–511）**：末尾仅对 `clock_delay*`、`dx_inv_chain*` 恢复 `dont_touch true`，其余 `clock_*` 仅设 `preserve size_ok`，需与后端 P&R 约定对齐。
> - **`DFT-015`（阶段 A/C）**：abstract segment DRC 失败默认（`dft_exclude_tdrc_fail_seg false`，p.142/152）会阻断建链而非静默排除，须检查 `rpt_dft_chain_occ` 确认 OCC 段已接入。

> [!NOTE]
> **四、工程优化与鲁棒性建议**
> - **`DFT-016`（L1–8、L64–72、L135）**：断点续跑边界——`tmp_after_replace_scan.db` 在阶段 C 循环前写出，循环内无快照；重启 Genus 读此 db 并删掉已跑条目会导致已跑块漏接链（头部注释仅适用于未退出进程的内存态续跑，且两段注释示例不一致）。
> - **`DFT-017`（L200–216）**：`append` 拼接列表在 `$sc_ins_l` 为空时仍追加空格，宜改为 `lappend`/`concat`；将五类时钟分频/门控触发器捆成单条固定顺序段，跨不兼容测试时钟域时易引发接链异常。
> - **`DFT-018`（L49–60、L304–322）**：L49–60 在 `mini_occ_list` 循环内反复全芯片删 `miniocc_sd*_buf` 宜移出循环；L314–322 完全覆盖 L304–312 且无差别删无扇出 `u_tessent_persistent_cell_*` 存在误删时序锚点风险。
> - **`DFT-019`（多处）**：批处理与命名健壮性——`vars(OUTPUT_dir)` 与 `vars(output_dir)` 大小写分裂；L456 多实例 `suspend` 会挂起批处理；L389–444 `common_ui false` 中途报错会污染会话；`bist_brc.sdc` 写出早于 L440–442 `change_name` 需防引脚改名失配；缩写命令（`check_dft_rule`、`report_dft_vio`、`-element`、`-und`）宜补全全称；L189 `edt_scan_in_num_pls1` 实际等于通道总数 N 而非 N+1。
