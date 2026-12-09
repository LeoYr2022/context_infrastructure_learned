# Genus DFT 阶段 A：OCC 抽象段与 Lockup/Skew 机制深度拆解

> [!NOTE]
> 本文拆解 [dft_chain_sys_top_wrap_2010.tcl](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl) 阶段 A（`L10–85`）与相关清理逻辑（`L326–335`），手册证据全部核自 *Genus Design for Test Guide (v22.1, Aug 2023)*（物理页码等于印刷页码 `p.xxx`）。凡手册原文未明确记载、结合芯片工程与 Tessent 约定推导的内容，均显式标注为工程推断。

## 核心结论速览

> [!TIP]
> **阶段 A 执行路径**：脚本在 `replace_scan` 之前把三类 Tessent 时钟控制单元注册为自带内部移位链的抽象段，统一接入每个 EDT 控制器的 `0` 号通道（`occ_chain_$name`），并在后续阶段 C 通过增量连接冻结通道 `0`，从而隔离 OCC 配置位与普通功能寄存器。

> [!WARNING]
> **阶段 A 问题分类速览（对齐总表 `DFT-001`–`DFT-019`）**：**确定性错误**——`DFT-005`（`L12–13` `u_aon_top` 抓全芯片 OCC、`L76` 列表级 `string match` 越界）；**工具行为待验证**——`DFT-006`（`L31–32` 裸写 `[0]` 方括号命令替换风险）；**设计意图待确认**——`DFT-011`（`L31` 是否需同时断 `edt_scan_in[0]`）、`DFT-015`（abstract segment TDRC 失败默认阻断建链）；**工程优化建议**——`DFT-018`（`L49–60` 移出循环）。

---

## 1. 三类 OCC 架构角色、移位时钟差异与 EDT 通道 0 独占机制

阶段 A 将芯片内三类 Tessent 预插时钟控制模块建模为 DFT 抽象段（`L17–48`），随后接入各 EDT 实例的 `0` 号通道（`L30–32, L73–82`）。

### 1.1 三类 OCC 实参对比与架构定位

| 类型 | 匹配模式（脚本行号） | 移位时钟 (`-clock_port`) | 扫描端口 (`-sdi` / `-sdo`) | 移位使能 (`-shift_enable_port`) | 段长 (`-length`) | 保护声明 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Child OCC** | `*tessent_occ*_inst` 且匹配 `*child*` (`L13–24`) | `clock` (`L24`) | `scan_in` / `scan_out` (`L24`) | `scan_en` (`high`) (`L24`) | `6` (`L24`) | `-skew_flop -skew_safe` (`L24`) |
| **Parent OCC** | `*tessent_occ*_inst` 且不含 `child` (`L25–28`) | `slow_clock` (`L27`) | `scan_in` / `scan_out` (`L27`) | `scan_en` (`high`) (`L27`) | `6` (`L27`) | `-skew_flop -skew_safe` (`L27`) |
| **Mini-OCC** | `*_tessent_sib_sti_inst` (`L39–48`) | `ltest_clk` (`L46`) | `ltest_si` / `ltest_so` (`L45`) | `ltest_scan_en` (`high`) (`L46`) | `7` (`L46`) | `-skew_flop -skew_safe` (`L47`) |

*   **移位时钟差异的电路动因（工程推断）**：
    *   **Child OCC 使用 `clock`**：Child OCC 贴近子系统本地时钟域末端，处于门控与时钟分频下游，扫描移位时由本地功能时钟路径提供的移位时钟直接驱动。
    *   **Parent OCC 使用 `slow_clock`**：Parent OCC 位于时钟树上游分叉或 PLL 选通侧，在多时钟域协同或子时钟尚受门控屏蔽时，通过稳定的低速慢时钟完成 6 位模式控制字移位。此外，阶段 E（`L326–335`）专门遍历 `*pocc*inst`，当未连入扫描链的 Parent OCC 的 `scan_in` 悬空时直接绑常数 `1`，确保未使用通道的 OCC 移位寄存器处于确定态。
    *   **Mini-OCC 使用 `ltest_clk` / `ltest_scan_en`**：实例命名含 `sib_sti`（Tessent IJTAG Segment Insertion Bit / Serial Test Interface 命名特征），端口统一带 `ltest_`（logic test）前缀，序列长度多 1 位（`7` 位），用于特定接口或轻量化子域的时钟控制，在逻辑测试模式下切换至专用的测试时钟与测试使能。

### 1.2 为何 EDT 通道 0 专供 OCC 链

脚本在 `L31–32` 将各 EDT 实例的 `edt_scan_in[0]` 与 `edt_scan_out[0]` 定义为 `occ_chain_$name`；到了阶段 C，`L154` 和 `L169` 将常规扫描链的起始通道下标 `bg_chain` 设为 `1`，在 `L190–196` 仅遍历通道 `1` 至 `edt_scan_in_num_pls1 - 1` 定义普通寄存器链。

这一通道分配同时依赖 Genus 增量机制与后端 ATPG/EDT 流程约束：

1.  **手册证实的隔离机制**：阶段 A 在 `L81` 调用 `connect_scan_chains -incremental -chains occ_chain_$name -element $occ_seg` 完成通道 `0` 连线。手册 `p.376` 明确说明 `-incremental` 会保留所有已经连接好的扫描链，不再对其进行拆解或重排。阶段 C（`L255`）同样带 `-incremental` 参数执行，因此通道 `0` 上的 OCC 链在随后全芯片分块接链与 `dont_scan` 切换过程中始终保持完整、不可侵犯。
2.  **防止控制位与普通数据位混编（工程推断）**：OCC 抽象段内的 6 位或 7 位触发器用于锁存捕获阶段的高速时钟脉冲序列（如双脉冲或单脉冲掩码），并非普通可观测状态位。把 OCC 独立固化在 EDT 通道 `0` 上，可避免扫描链长度均衡算法把 OCC 移位链拆散或插进普通触发器，也防止其跨入不相容电源域或 `dont_scan` 隔离边界。
3.  **匹配 Tessent EDT 通道约定（工程推断）**：Tessent 生成的 EDT 压缩/解压逻辑及下游 ATPG 工具链在生成时钟控制序列时，按约定将固定通道（通道 `0`）映射到 OCC 链，实现每个移位周期对 OCC 控制字的独立、确定性加载。

### 1.3 阶段 A 连接拓扑与示例串联示意图

```mermaid
%%{init: {"themeVariables": {"fontSize": "18px"}, "flowchart": {"useMaxWidth": false, "wrappingWidth": 260, "nodeSpacing": 32, "rankSpacing": 38, "padding": 14}}}%%
flowchart TD
    subgraph CH0["通道 0 (阶段 A 冻结: occ_chain_name)"]
        EDT_IN0["edt_scan_in[0]"] --> COCC["Child OCC<br/>clock / scan_en / len=6<br/>-skew_flop -skew_safe"]
        COCC -->|"示例: Table 9-2 Row 1/4 跨沿时补 lff"| LFF1["Extra Lockup Flop (lff)<br/>NegEdge 或 PosEdge Flop"]
        LFF1 --> POCC["Parent OCC<br/>slow_clock / scan_en / len=6<br/>-skew_flop -skew_safe"]
        POCC -->|"示例: Row 2/3 同沿无需额外 lff"| MOCC["Mini-OCC (sib_sti)<br/>ltest_clk / ltest_scan_en / len=7<br/>-skew_flop -skew_safe"]
        MOCC --> EDT_OUT0["edt_scan_out[0]"]
    end
    subgraph CHN["通道 1..N-1 (阶段 C 分块接入)"]
        EDT_IN1["edt_scan_in[1..N-1]"] --> REG["Normal Scan FFs<br/>bg_chain = 1"]
        REG --> EDT_OUT1["edt_scan_out[1..N-1]"]
    end
```

---

## 2. `define_dft abstract_segment` 参数全解与 Lockup/Skew 机制

### 2.1 Legacy 与 CUI 命令参数对照（核对手册 p.141–143, p.357–358）

脚本 `L24, L27, L45–47` 使用 Legacy 语法 `define_dft abstract_segment`，Genus Stylus CUI 对应原生命令为 `define_scan_abstract_segment`（`p.141, p.357`）。

| 脚本参数 | CUI 原生对应选项 (`p.141`) | 手册证实语义与脚本传入剖析 |
| :--- | :--- | :--- |
| `-module $occ_module` | `{-module module \| -instance inst\|hinst \| -lib_cell lib_cell}` | 按模块模板绑定抽象段定义（`p.141`）。注：`L17–29` 在每个 OCC 实例循环中都按 `$occ_module` 重复定义，同一模块多实例存在同名覆盖风险。 |
| `-name ab_seg_${name}_$occ_module` | `[-name segment_name]` | 在 `design.dft.scan_segments`（`p.357`）中创建抽象段对象，供 `L34`、`L77/79` 检索和 `L81` 接入。 |
| `-sdi` / `-sdo` | `-sdi pin [-inversion] -sdo pin [-tail_inversion]` | 指定抽象段扫描数据入口和出口引脚（`p.141, p.358`）。脚本未传 `-inversion` / `-tail_inversion`，默认无边界反相。 |
| `-clock_port` | `-clock_port pin [-rise\|-fall] [-off_state {high\|low}]` | 指定移入扫描触发器（shift-in flop）的测试时钟端口（`p.141, p.357`）。脚本未传 `-tail_clock_port`，表明移出与移入共用该时钟；未显式写 `-rise/-fall`，由默认沿触发。 |
| `-length 6` / `7` | `-length integer` | 声明抽象段内部顺序深度（`p.142, p.358`）。`check_dft_rules` 与链长统计会将该长度计入对应测试时钟域的总触发器计数（`p.361`）。 |
| `-shift_enable_port` + `-active high` | `-shift_enable_port pin -active {high\|low}` | 告知工具在 `connect_scan_chains` 时将顶层 `shift_enable` 信号连至此端口（`p.141, p.358`）。若外部网表已驱动该引脚，手册要求改用 `-connected_shift_enable` 以防改写现有连线（`p.141, p.358`）。 |
| `-skew_safe` | `[-skew_safe]` | 声明该抽象段末端已自带终端 lockup 元件，输出引脚具备防偏斜保护（`p.336, p.357`）；若需声明段首自带捕获保护，手册另提供 `-head_skew_safe`（`p.357, p.422`），本脚本未使用。 |
| `-skew_flop` | `[-skew_flop]` | **事实边界**：`p.141` 仅在语法块列出 `[-skew_safe] [-skew_latch] [-skew_flop]`，手册全文未展开 `-skew_flop` 的行为细节。工程推断其用于补充声明段尾自带终端保护单元为边沿触发器（而非锁存器），实际是否多插保护单元须以 `rpt_dft_chain_occ`（`L85`）为准。 |

定义抽象段后，脚本紧接着在 `L34–35` 查找 `ab_seg_${name}*` 并显式将其 `.dft_dont_scan` 设为 `false`，防止上层配置或默认属性阻断该段接入。

### 2.2 RTZ / RTO 波形与 Table 9-1 vs Table 9-2（p.322–340）

手册在 `p.336–337` 与 `p.341` 明确定义了两种测试时钟波形，并以此统一约束 Lockup 判定表：

*   **RTZ (Return-To-Zero)**：脉冲空闲态为 `0`，第一个有效沿（leading edge）为上升沿（`rise`），第二个沿（trailing edge）为下降沿（`fall`）。
*   **RTO / RT1 (Return-To-One)**：脉冲空闲态为 `1`，第一个有效沿（leading edge）为下降沿（`fall`），第二个沿（trailing edge）为上升沿（`rise`）。手册 `p.336–337` 指出：Tables 9-1 和 9-2 以 RTZ 为基准撰写；若实际采用 RTO 时钟，需将表中的 `rise`/`PosEdge` 替换为 Leading edge triggered，将 `fall`/`NegEdge` 替换为 Trailing edge triggered。

> [!IMPORTANT]
> 手册 `p.337` 规定：插入的所有 lockup 元件，其控制时钟永远与发射位（launching scan bit）同源。

**Table 9-1：非 `skew_safe` 扫描位/段直连的 Lockup 插入规则（`p.322`）**

| 行号 | 发射位 (`Launching`) | 捕获位 (`Capturing`) | 是否需要 Lockup | 允许 Latch 类型 | 允许 Flop 类型 | 底层物理原因（核对 `p.323–335`） |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `fall` | `rise` | 否 | — | — | 下降沿发送后经低电平半周期才遇下一上升沿，自然满足保持时间。 |
| 2 | `fall` | `fall` | 仅跨不同时钟时 | High Latch（反相时钟 `~clk1`，`p.325–326` Fig. 9-8） | PosEdge Flop | `clk2 > clk1` 时同沿存在保持时间竞争（Fig. 9-7）。 |
| 3 | `rise` | `rise` | 仅跨不同时钟时 | Low Latch（低使能 `GN`，`p.330` Fig. 9-13） | NegEdge Flop | `clk2 > clk1` 时同沿存在保持时间竞争（Fig. 9-12）。 |
| 4 | `rise` | `fall` | **是（恒需）** | **不允许** | PosEdge Flop（`p.334` Fig. 9-17） | RTZ 同脉冲内先升后降，直连会让两级触发器在首周期锁入同一数据 `D1`，丧失独立可控性（`p.333` Fig. 9-16）。 |

**Table 9-2：`-skew_safe` 抽象段与下游直连规则及 back-to-back 双 Lockup（`p.336–340`）**

当发射端是带 `-skew_safe` 的抽象段时，段尾已含终端 lockup（手册插图记为 `lu`）。手册 `p.336` 与 Figures 9-19~9-22（`p.338–340`）揭示了为何有终端 lockup 后仍会出现背靠背双 lockup：

| 行号 | 段尾触发沿 | 下游捕获沿 | 是否需额外 Lockup | 附加元件与流向 | 时序机理（直接核对 Figures 9-19~9-22，`p.338–340`） |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | `fall` | `rise` | **是（禁 Latch）** | 额外插 **NegEdge Flop**（`lff`），形成 `lu -> lff` 双 lockup | 见 Fig. 9-19 (`p.338`)：`ff-2` 在下降沿切换后，末端 `lu`（High Latch）在低电平期间保持旧值，至时钟上升沿（高电平）才透明传递新数据，与上升沿 `ff-3` 捕获沿重合而引发竞争；工具在 `lu` 后补插 `NegEdge Flop (lff)` 在下一周期下降沿采样并延后一拍送入 `ff-3`。图底明示 `Scan chain elongated by one extra cycle`。 |
| **2** | `fall` | `fall` | 否 | 仅保留内部 `lu` | 见 Fig. 9-20 (`p.339`)：`ff-2` 下降沿变化后，`lu`（High Latch）在低电平期间锁存保持旧值、进入高电平后透明送出新数据，从而让下游 `ff-3` 在下一周期下降沿安全捕获。 |
| **3** | `rise` | `rise` | 否 | 仅保留内部 `lu` | 见 Fig. 9-21 (`p.339`)：`ff-2` 上升沿输出变化后，`lu` 在高电平期间保持旧值，直到下降沿才透明送出，跨越低电平半周期给下一上升沿 `ff-3` 安全捕获。 |
| **4** | `rise` | `fall` | **是（禁 Latch）** | 额外插 **PosEdge Flop**（`lff`），形成 `lu -> lff` 双 lockup | 见 Fig. 9-22 (`p.340`)：`ff-2` 上升沿切换后，`lu` 维持旧值直至时钟下降沿才透明输出；但下游 `ff-3` 恰好在同一时钟下降沿捕获，打开沿与采样沿重合。工具在 `lu` 后补插 `PosEdge Flop (lff)` 隔开一拍。 |

> [!NOTE]
> 手册 `p.336` 提示：建链期插入的 lockup 基于理想时钟。当 P&R 阶段完成 CTS 后，后端工具应根据真实时钟树时序评估这些 back-to-back 双 lockup 是否仍有必要，必要时可删减或合并为单个单元。

### 2.3 `dft_lockup_element_type` 的 4 种模式（`p.337`）

在设计属性 `set_db [current_design] .dft_lockup_element_type` 下，工具支持 4 个选项（脚本未显式更改，沿用默认值 `preferred_level_sensitive`）：

1.  **`preferred_level_sensitive`（默认）**：在 Table 9-1 Row 2/3 插入电平锁存器（latch），在需要触发器的场景（Table 9-1 Row 4 及 Table 9-2 Row 1/4）插入边沿触发器（flop）。
2.  **`preferred_edge_sensitive`**：手册 `p.337` 原文声明其行为与 `preferred_level_sensitive` 完全一致。
3.  **`edge_sensitive`**：所有需要 lockup 的场景均强制插入 lockup flop。手册 `p.337` 指出其副作用：针对 Table 9-1 Row 3 插入 NegEdge Flop 虽能消除保持时间竞争，但发射扫描位不再构成观测链（observe chain）的一部分，可能造成 ATPG 故障覆盖率下降。
4.  **`level_sensitive`**：强制只允许插入 lockup latch。仅建议在不允许混合时钟沿时使用；若设计存在 `-skew_safe` 抽象段或出现 Table 9-1 Row 4，无法使用锁存器满足偏斜要求时，工具报错 **`DFT-533`** 中止建链（`p.337`）。

### 2.4 `dft_exclude_tdrc_fail_seg` 行为（`p.142, p.152`）

*   **默认 `false`（脚本未设置，即处于该默认态）**：所有抽象段都必须在 `check_dft_rules`（`L63`）中通过时钟可控性与边界测试模式常量传播检查（`p.142, p.151`）。只要存在任何抽象段 TDRC 失败，工具**阻断相关扫描链构建**（不会自动剔除违例段而继续建成）。
*   **设为 `true` 时**：即使 `violations` 目录中记录了抽象段违例，也允许工具在建链阶段自动忽略违例抽象段，对其余合法寄存器/段继续完成建链（`p.142, p.152`）。
*   **审计提示**：因本脚本未设置 `dft_exclude_tdrc_fail_seg true`，若 `L63` 检测到 OCC 或 Mini-OCC 抽象段存在时钟不可控或测试模式约束不匹配，`L81` 将直接建链失败。调试阶段应紧盯 `L85` 生成的 `rpt_dft_chain_occ` 确认全部 OCC 段实际接入。

---

## 3. 阶段 A 代码逐行剖析与对比修复方案

以下四处缺陷均位于 [dft_chain_sys_top_wrap_2010.tcl](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl) 阶段 A（`L10–82`），按风险与代码行序逐一拆解。

### 3.1 `L12–16`：`u_aon_top` 分支越界抓取全芯片 OCC

<details>
<summary>缺陷原理与原代码对照（L12–16）</summary>

```tcl
# 原代码 L12-16
12:    if { [string match u_aon_top ${inst_n}]} {
13:    set occlist(${name}) [get_db hinsts *tessent_occ*_inst]
14: } else {
15:    set occlist(${name}) [get_db hinsts *$inst_n*tessent_occ*_inst]
16: }
```

*   **越界机理**：当 `edt_cfg` 迭代到 `u_aon_top`（如 `edt_aon`）时，`L13` 缺少层次前缀过滤，直接匹配全芯片所有 `*tessent_occ*_inst`。结果 `occlist(edt_aon)` 吞入 `u_block_top/u_bt_top`、`u_block_top/u_sens_top`、`u_block_top/u_mcu_top` 等其余子模块的 OCC 实例。
*   **连锁破坏**：因为阶段 A 第一个 `foreach` 循环（`L10–36`）对所有模块集中定义抽象段，第二个循环（`L74–82`）才统一 `connect_scan_chains`，把 `edt_aon` 移到 `edt_cfg` 末尾也无法规避问题：
    1. `L19–20` 重复断开其他块 OCC 的 `scan_in/scan_out`。
    2. `L24/L27` 以 `ab_seg_edt_aon_$occ_module` 为名再次定义其他模块的 OCC 抽象段。
    3. 到 `L81` 连接 `occ_chain_edt_aon` 时，`occ_seg` 会把属于其他块的 OCC 实例拉过来争抢接入，引发多链重复绑定或端口冲突报错。

</details>

**对比修复代码（仅作文档方案，不修改原脚本）：**

```tcl
# 修复方案：u_aon_top 显式排除其余非 aon 模块前缀，保留自身及顶层直属 OCC
if { [string match u_aon_top ${inst_n}] } {
    set all_occ [get_db hinsts *tessent_occ*_inst]
    set other_insts {}
    foreach {n_i lcmin_i lcmax_i c_i i_i o_i inst_i sm_i} $edt_cfg {
        if { ![string match u_aon_top ${inst_i}] && ![string match . ${inst_i}] } {
            lappend other_insts ${inst_i}
        }
    }
    set occlist(${name}) {}
    foreach occ_h $all_occ {
        set hname [get_db $occ_h .name]
        set belong_other 0
        foreach oi $other_insts {
            if { [string match "*${oi}/*" $hname] } {
                set belong_other 1
                break
            }
        }
        if { !$belong_other } {
            lappend occlist(${name}) $occ_h
        }
    }
} else {
    set occlist(${name}) [get_db hinsts *${inst_n}/*tessent_occ*_inst]
}
```

> 说明：在 `else` 分支加 `/` 边界（`*${inst_n}/*tessent_occ*_inst`）还能防止块名互为前缀子串时的误匹配。

---

### 3.2 `L31`：`edt_scan_in[0]` 未断开（`DFT-011` 设计意图待确认）与方括号风险（`DFT-006` 工具行为待验证）

<details>
<summary>缺陷原理与原代码对照（L30–32，对照 L179–180、L191–192）</summary>

```tcl
# 原代码 L30-32
30:    set edt_ins($name) [get_db [get_db hinsts *$inst_n*tessent_edt_${name}_inst] .name]
31:    disconnect [get_db hpins $edt_ins($name)/edt_scan_out[0]]
32:    define_scan_chain -name occ_chain_$name -sdi $edt_ins($name)/edt_scan_in[0] -sdo $edt_ins($name)/edt_scan_out[0]
```

*   **`DFT-011`（设计意图待确认）**：参照脚本内部旧版注释 `L179–180`（分别断开 `edt_scan_in[$i]` 和 `edt_scan_out[$i]`），`L31` 仅断开了 `edt_scan_out[0]` 而未断开 `edt_scan_in[0]`。是否必须双端断开取决于接入 Genus 前上游网表 `edt_scan_in[0]` 是否存在既有连接，不可一概判定为必现错误。
*   **`DFT-006`（工具行为待验证，标准 Tcl 8.6 已复现）**：`L31–32` 裸写了 `$edt_ins($name)/edt_scan_out[0]` 与 `$edt_ins($name)/edt_scan_in[0]`。在标准 ActiveTcl 8.6 中，`[0]` 会触发命令替换并报 `invalid command name "0"`。Genus 22.1 手册示例混用了 `{in[0]}`（`p.355`）与裸写 `P_in[$i]`，Genus 是否内置总线索引拦截仍待实机确认；采用 `format` 构造引脚名在标准 Tcl 中已实测通过（见 [verify_tcl_fixes.tcl](file:///d:/context-infrastructure/adhoc_jobs/2010/deep_dive/verify_tcl_fixes.tcl) Suite 3）。

</details>

**对比修复代码：**

```tcl
# 修复方案：使用标准 Tcl format 规避 [0] 命令替换，按需成对断开 edt_scan_in[0] 与 edt_scan_out[0]
set edt_hinst [get_db hinsts *${inst_n}*tessent_edt_${name}_inst]
if { [llength $edt_hinst] == 1 } {
    set edt_ins($name) [get_db $edt_hinst .name]
    set sdi_pin [format {%s/edt_scan_in[%d]}  $edt_ins($name) 0]
    set sdo_pin [format {%s/edt_scan_out[%d]} $edt_ins($name) 0]
    disconnect [get_db hpins $sdi_pin]
    disconnect [get_db hpins $sdo_pin]
    define_scan_chain -name occ_chain_$name \
        -sdi [get_db hpins $sdi_pin] \
        -sdo [get_db hpins $sdo_pin]
} else {
    error "Expected 1 EDT instance for $name, found [llength $edt_hinst]"
}
```

---

### 3.3 `L49–60`：循环内全局盲删 `miniocc_sd*_buf`

<details>
<summary>缺陷原理与原代码对照（L41, L49–61）</summary>

```tcl
# 原代码 L49-60（位于 L41 foreach mini_occ_inst 循环内部）
49:     set_db ui_respects_preserve false
50:     set mini_sd_buf [get_db insts *u_tessent_persistent_cell_miniocc_sd*_buf] ;#TODO
51:     if {[llength $mini_sd_buf]>0} {
52:         set_db $mini_sd_buf .preserve false
53:         eval_legacy "edit_netlist delete   $mini_sd_buf"
54:     }
55:     set mini_sd_buf_a7 [get_db insts *u_tessent_persistent_cell_a7_miniocc_sd*_buf]  ;#TODO
56:     if {[llength $mini_sd_buf_a7]>0} {
57:         set_db $mini_sd_buf_a7 .preserve false
58:         eval_legacy "edit_netlist delete   $mini_sd_buf_a7"
59:     }
60:     set_db ui_respects_preserve true
```

*   **三重隐患**：
    1. **作用域与循环位置错位**：`get_db insts` 搜索范围为全芯片顶层而非当前 `$mini_occ_inst` 内部，放置在 `foreach` 循环内会导致首轮迭代即删除全芯片所有匹配单元，后续迭代空转重复。
    2. **直接删单元而非检查悬空/移除缓冲**：`edit_netlist delete` 直接物理移除实例而不自动桥接输入输出；如果该缓冲器仍在功能或扫描信号线上（存在有效扇出），删除后会直接造成网络断路（对比阶段 E `L306–311` 先检查 `fanout -structural` 为空才敢删除）。
    3. **CUI 对象传参 Legacy 命令风险**：`$mini_sd_buf` 是 `get_db` 返回的 CUI 对象列表（带 `inst:` 前缀，多元素时带空格），直接拼入 `eval_legacy "edit_netlist delete $mini_sd_buf"` 在多实例或特定命名下易触发路径解析失败或需逐个传 `.name`。

</details>

**对比修复代码：**

```tcl
# 修复方案：移出循环、统一模式列表、逐一核验无扇出再删（或用 CUI delete_inst）
set_db ui_respects_preserve false
foreach buf_pat {*u_tessent_persistent_cell_miniocc_sd*_buf *u_tessent_persistent_cell_a7_miniocc_sd*_buf} {
    foreach buf_inst [get_db insts $buf_pat] {
        set out_pin [get_db $buf_inst .pins -if {.direction==out}]
        if { [llength $out_pin] && ![llength [fanout -structural [get_db $out_pin .name]]] } {
            set_db $buf_inst .preserve false
            eval_legacy "edit_netlist delete [get_db $buf_inst .name]"
        }
    }
}
set_db ui_respects_preserve true
```

> 注：若该缓冲器在扫描移位路径上必须去除但不可断路，应先用 `remove_buffer` 类安全方式替换，或在确认 `ltest_si/ltest_so` 断开后确实悬空再删。

---

### 3.4 `L76`：`string match` 通配符越界与 Mini-OCC 全集污染

<details>
<summary>缺陷原理与原代码对照（L73–82）</summary>

```tcl
# 原代码 L73-82
73: set mini_occ_ins_n [get_db [get_db hinsts *_tessent_sib_sti_inst] .name]
74: foreach {name lcmin lcmax c_cnt i_cnt o_cnt inst sm} $edt_cfg {
75:   if { [string match . ${inst}]} {set inst_n *} else {set inst_n ${inst}}
76:   if {[string match *${inst_n}* $mini_occ_ins_n]||[string match u_aon_top ${inst_n}]} {
77:     set occ_seg [concat [get_db scan_segments -if .base_name==*ab_seg_${name}*] [get_db scan_segments -if .base_name==*ab_seg_mini_occ_*]]
78:   } else {
79:     set occ_seg [get_db scan_segments -if .base_name==*ab_seg_${name}*]
80:   }
81:   connect_scan_chains -incremental -chains occ_chain_$name -element $occ_seg
82: }
```

*   **四处隐患**：
    1. **`inst=.` 退化为全匹配**：若 `inst` 为 `.`，`L75` 将 `inst_n` 设为 `*`，`L76` 的 `*${inst_n}*` 展开为 `***`，对非空乃至空列表恒为真，强行命中。
    2. **对整个列表字符串匹配**：`$mini_occ_ins_n` 是空白分隔的 Tcl 列表，`string match *${inst_n}*` 将整个列表当作单个长字符串匹配，一旦子模块名互为前缀子串（例如 `u_bt` 与 `u_bt_top`）就会误判。
    3. **全量接入 `ab_seg_mini_occ_*`**：一旦 `L76` 为真，`L77` 把全芯片所有 `ab_seg_mini_occ_*` 统统并入当前 `occ_chain_$name`。如果多个子系统各自含 Mini-OCC，先循环到的 EDT 会吞掉全部 Mini-OCC，后循环到的 EDT 则会因目标段已归属前一条链而触发冲突或缺失。
    4. **缩写选项**：`L81` 使用了 `-element`，手册 `p.376` 正式选项名为 `-elements`。

</details>

**对比修复代码（字面路径匹配与 24 种全排列已通过 ActiveTcl 8.6.13 实测，对象基数/两阶段门禁已通过 Mock 测试，见 [verify_tcl_fixes.tcl](file:///d:/context-infrastructure/adhoc_jobs/2010/deep_dive/verify_tcl_fixes.tcl) Suite 1–2；Genus 实机未测）：**

```tcl
# 辅助函数：规范化路径 + 字面层次段列表比较（彻底避免 string match 把 [0] 解释为 glob 字符类）
proc normalize_hier_path {p} {
    set p [string trim [string trim $p] "/"]
    regsub -all {/{2,}} $p "/" p
    return $p
}
proc path_is_under_literal {m_path inst_norm} {
    set m_segs [split [normalize_hier_path $m_path] "/"]
    set i_segs [split [normalize_hier_path $inst_norm] "/"]
    set m_len [llength $m_segs]; set i_len [llength $i_segs]
    if {$i_len == 0 || $i_len > $m_len} { return 0 }
    for {set s 0} {$s <= ($m_len - $i_len)} {incr s} {
        if {[lrange $m_segs $s [expr {$s + $i_len - 1}]] eq $i_segs} { return 1 }
    }
    return 0
}

# ---- 第一处：L40-48 显式清空历史数组（array set {} 不清空已有 key）并构建映射 ----
array unset mini_occ_seg_map
array unset mini_occ_owner
array unset mini_occ_assign_cnt

set mini_occ_list [get_db hinsts *_tessent_sib_sti_inst]
set mini_occ_cnt 0
foreach mini_occ_inst $mini_occ_list {
    set m_norm [normalize_hier_path [get_db $mini_occ_inst .name]]
    edit_netlist disconnect [get_db hpins [get_db [get_db $mini_occ_inst .hports */ltest_si ] .name]]
    edit_netlist disconnect [get_db hpins [get_db [get_db $mini_occ_inst .hports */ltest_so ] .name]]
    set mini_occ_module [get_db $mini_occ_inst .module.base_name]
    set seg_name "ab_seg_mini_occ_${mini_occ_cnt}"
    define_dft abstract_segment -module $mini_occ_module -sdi ltest_si -sdo ltest_so \
        -clock_port ltest_clk -length 7 -shift_enable_port ltest_scan_en -active high \
        -name $seg_name -skew_flop -skew_safe
    set mini_occ_seg_map($m_norm) $seg_name
    set mini_occ_assign_cnt($m_norm) 0
    incr mini_occ_cnt
}

# ---- 第二处：L74-82 两阶段执行——先完成全部 EDT 归属与对象基数/唯一性校验，通过后再统一 connect ----
set has_dot 0; set edt_count 0
set specific_entries [list]; set aon_entries [list]; set dot_entries [list]
foreach {name lcmin lcmax c_cnt i_cnt o_cnt inst sm} $edt_cfg {
    incr edt_count
    set inst_norm [normalize_hier_path $inst]
    if {$inst_norm eq "."} {
        set has_dot 1; lappend dot_entries [list $name $inst_norm]
    } elseif {$inst_norm eq "u_aon_top"} {
        lappend aon_entries [list $name $inst_norm]
        lappend specific_entries [list $name $inst_norm 1 [string length $inst_norm]]
    } else {
        lappend specific_entries [list $name $inst_norm [llength [split $inst_norm "/"]] [string length $inst_norm]]
    }
}
if {$has_dot && $edt_count > 1} {
    error "Ambiguous edt_cfg: wildcard '.' cannot coexist with other EDT entries"
}
if {[llength $aon_entries] > 1} {
    error "Ambiguous edt_cfg: multiple u_aon_top entries found"
}
set specific_entries [lsort -command {apply {{a b} {
    set d1 [lindex $a 2]; set d2 [lindex $b 2]
    if {$d1 != $d2} { return [expr {$d2 - $d1}] }
    return [expr {[lindex $b 3] - [lindex $a 3]}]
}}} $specific_entries]

# 第一轮：按字面层次段列表与最深前缀归属（同深度冲突计入 duplicated）
foreach m_norm [lsort [array names mini_occ_seg_map]] {
    set matched_depth -1; set matched_owners [list]
    foreach entry $specific_entries {
        lassign $entry ename ein edepth _
        if {[path_is_under_literal $m_norm $ein]} {
            if {$matched_depth == -1} {
                set matched_depth $edepth; lappend matched_owners $ename
            } elseif {$edepth == $matched_depth} {
                lappend matched_owners $ename
            }
        }
    }
    foreach owner $matched_owners {
        lappend mini_occ_owner($owner) $mini_occ_seg_map($m_norm)
        incr mini_occ_assign_cnt($m_norm)
    }
}

# 第二轮：唯一兜底项（单 EDT "." 或 u_aon_top）承接剩余未分配项
set fallback_name ""
if {[llength $dot_entries] == 1} {
    set fallback_name [lindex [lindex $dot_entries 0] 0]
} elseif {[llength $aon_entries] == 1} {
    set fallback_name [lindex [lindex $aon_entries 0] 0]
}
if {$fallback_name ne ""} {
    foreach m_norm [lsort [array names mini_occ_seg_map]] {
        if {$mini_occ_assign_cnt($m_norm) == 0} {
            lappend mini_occ_owner($fallback_name) $mini_occ_seg_map($m_norm)
            incr mini_occ_assign_cnt($m_norm)
        }
    }
}

# 归属守恒校验
set unassigned_cnt 0; set duplicated_cnt 0
foreach {m_norm c} [array get mini_occ_assign_cnt] {
    if {$c == 0} { incr unassigned_cnt }
    if {$c > 1}  { incr duplicated_cnt }
}
if {$unassigned_cnt > 0 || $duplicated_cnt > 0} {
    error "Mini-OCC ownership check failed: unassigned=$unassigned_cnt, duplicated=$duplicated_cnt"
}

# Phase 1：全量解析实际 scan_segment 对象，执行基数（==1）、全局唯一性与完整性校验（此时不执行 connect）
array unset final_occ_objs
array unset seen_obj
set resolved_mini_cnt 0
foreach {name lcmin lcmax c_cnt i_cnt o_cnt inst sm} $edt_cfg {
    set blk_objs [get_db scan_segments -if .base_name==*ab_seg_${name}*]
    set edt_objs [list]
    foreach obj $blk_objs {
        if {[info exists seen_obj($obj)]} {
            error "Duplicate scan_segment object across EDTs: $obj (prev=$seen_obj($obj), curr=$name)"
        }
        set seen_obj($obj) $name
        lappend edt_objs $obj
    }
    if {[info exists mini_occ_owner($name)]} {
        foreach seg_n $mini_occ_owner($name) {
            set seg_objs [get_db scan_segments -if .base_name==$seg_n]
            set card [llength $seg_objs]
            if {$card != 1} {
                error "Cardinality check failed: scan_segment '$seg_n' returned $card objects, expected 1"
            }
            set obj [lindex $seg_objs 0]
            if {[info exists seen_obj($obj)]} {
                error "Duplicate resolved Mini-OCC object: $obj (prev=$seen_obj($obj), curr=$name)"
            }
            set seen_obj($obj) $name
            lappend edt_objs $obj
            incr resolved_mini_cnt
        }
    }
    set final_occ_objs($name) $edt_objs
}
if {$resolved_mini_cnt != [array size mini_occ_seg_map]} {
    error "Completeness check failed: resolved_mini=$resolved_mini_cnt, expected=[array size mini_occ_seg_map]"
}

# Phase 2：全部 EDT 校验通过后，再统一开始 connect_scan_chains
foreach {name lcmin lcmax c_cnt i_cnt o_cnt inst sm} $edt_cfg {
    if {[llength $final_occ_objs($name)]} {
        connect_scan_chains -incremental -chains occ_chain_$name -elements $final_occ_objs($name)
    }
}
```
