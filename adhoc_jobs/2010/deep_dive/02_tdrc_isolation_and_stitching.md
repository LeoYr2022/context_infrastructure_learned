# Genus DFT 阶段 B/C/D 深度拆解：TDRC、分块隔离、Fixed Segment 与多电源域

> 依据脚本：[dft_chain_sys_top_wrap_2010.tcl](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L88-L283)（L88–283）
> 参考手册：*Genus Design for Test Guide, Product Version 22.1*（下称手册，`p.xxx` 对应印刷页码与物理页码）
> 口径约定：标注 `p.xxx` 的内容经手册原文证实；标注 `[工程推断]` 的内容基于网表工程规律与脚本上下文推演，未经 Genus 实机运行验证。

## 核心结论

阶段 B/C/D 完成从非扫描映射网表到分块扫描链缝合的全部核心动作，其控制流围绕四条主线展开：

1. **TDRC 闭环与扫描替换（阶段 B，[L88-L135](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L88-L135)）**：脚本关闭顶层测试时钟自动识别，避免 OCC 架构下的时钟域分裂；随后以 `check_dft_rules` 的 `.dft_status` 判定结果作为唯一准入门槛，仅释放通过检查的寄存器 `preserve` 属性并调用 Legacy 兼容命令 `replace_scan` 完成全芯片扫描触发器替换。
2. **分块 `dft_dont_scan` 隔离与三次覆写（阶段 C/D，[L139-L277](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L139-L277)）**：利用 `dft_dont_scan` 的层级向下继承与局部 `false` 覆盖特性，把每次 `connect_scan_chains -incremental` 的可见寄存器严格收束到单个 EDT 所属模块；每次放开当前块后立即重新加载 `dft_dontscan.<design>.tcl`（[L172](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L172)），重新钉死块内免扫例外。
3. **时钟分频/门控集中约束与风险（[L200-L216](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L200-L216)、[L259-L261](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L259-L261)）**：脚本把当前块内五类时钟控制子模块全部捆绑成单条 `define_scan_fixed_segment`，在 scanDEF 中形成 `ORDERED` 段以阻止后续 P&R 打散；但跨多时钟域或混合时钟沿捆绑存在触发 `[DFT-404]` 报错与拉长单链的风险。
4. **未启用多电源域直切与分项问题归类**：[L219-L250](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L219-L250) 注释掉的 `##x-: todo` 代码试图在单 EDT 覆盖四电源域的 `sys_top_wrap` 场景下用 `-elements + -chains` 按比例链号隔离电源域；阶段 C 问题按统一总表归类为：**确定性错误**（`DFT-001` L162 `ture`、`DFT-002` L191–192 重复断 `edt_scan_out`、`DFT-003` L155–164 裸字符串与漏 `bg_chain`）、**工具行为待验证**（`DFT-006` 方括号解析、`DFT-009` L255 `-chains` 通配符）、**设计意图待确认**（`DFT-012` `sys_top` 分支 BAP 放开）与**工程优化建议**（`DFT-017` `append` 拼接与跨时钟域评估）。

---

## 1. 阶段 B：TDRC 内部回溯、OCC 时钟控制与 `replace_scan` 因果链

### 1.1 `check_dft_rules` 内部回溯机制

`check_dft_rules` 在已加载的测试模式（`define_test_signal -function test_mode`）与移位使能（`shift_enable`）约束下，对设计中每个沿触发器的**时钟引脚**和**异步置位/复位引脚**执行反向结构回溯（back trace，手册 `p.149`）。手册 `p.162` 公开了其底层追踪原语 `dft_trace_back`，回溯过程沿组合逻辑向前传播测试模式常量，依据驱动源性质判定可控性与违例归属（手册 Table 5-1，`p.150–151`）：

| 回溯目标引脚 | 回溯终止条件与判定结果 | 手册依据 |
|---|---|---|
| 时钟引脚 | 穿透组合门控且在测试模式下恒直通到达顶层主输入端口（PI），或到达已定义的内部可控测试时钟引脚，判定可控并分配所属 test clock 与 test-clock domain；若遇不可控门控、内部寄存器分频输出、悬空或常数，则报告 `[CLOCK-05]` 等时钟违例 | `p.149–150`, `p.153`, `p.161–162` |
| 异步置位/复位引脚 | 在扫描移位模式下能由 PI 或 test mode 信号保持在非有效电平（inactive value），判定可控；若受内部时序逻辑驱动、悬空或锁定在有效电平，则报告 `[ASYNC-05]` 等异步违例 | `p.149–150`, `p.161` |
| Abstract Segment 边界 | 传播测试模式常量至抽象段实例端口，校验外部驱动常量是否满足该段在 `define_scan_abstract_segment` 中声明的测试模式前提；失败则报 `[DFT-304]`（如 `[ABS-TM-03]`）并默认阻断该段入链 | `p.151–152`, `p.164–165` |

### 1.2 为何 OCC 架构必须关闭 `dft_identify_top_level_test_clocks`

脚本在 [L123](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L123) 执行：

```tcl
set_db dft_identify_top_level_test_clocks false
```

- **手册实证（`p.74`、`p.149`、`p.153`）**：该根属性默认开启。`check_dft_rules` 从触发器时钟引脚回溯时，一旦穿过测试模式直通路径到达未定义 `define_test_clock` 的顶层主输入端口，Genus 会自动将该主输入端口创建为默认测试时钟及同名独立测试时钟域（触发 `[DFT-100]` 提示）。将 `dft_identify_top_level_test_clocks` 设为 `false` 后，Genus 关闭这项自动创建行为，仅使用用户已显式声明的测试时钟。
- **`[工程推断]` OCC 架构下的必要性**：在 Tessent OCC + EDT 架构中，多个功能时钟输入端、低速移位时钟（`slow_clock`）与快时钟（`clock`）在片上经过 OCC 多路选择与门控网络汇聚后才驱动寄存器。若保持默认自动识别，TDRC 沿着直通路径回溯到多个不同的顶层功能时钟端口，会把本应由同一条扫描移位时钟驱动、或已按片上架构约束好的寄存器拆散到多个自动生成的顶层时钟域中。后续 `connect_scan_chains` 遇到不同默认时钟域时，要么因不兼容拒绝混连，要么在域边界插入大量冗余 lockup 单元，直接破坏 OCC 移位时序与链长平衡。

### 1.3 `dft_status` 状态流转与 L128 `preserve false` + L132 `replace_scan` 因果链

[L94-L135](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L94-L135) 构成一条严密的因果链条，前一步的输出属性直接决定后一步的作用对象集合：

1. **松绑时钟路径单元（[L94-L117](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L94-L117)）**：把 18 类 `clock_*` 与 `dx_inv_chain*` 模块的 `.dont_touch` 设为 `false`，为后续 DFT 检查穿透时钟树单元及修复/接链留出修改权限（直到阶段 G [L501-L511](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L501-L511) 才恢复保护）。
2. **加载全局免扫例外并运行 TDRC（[L121-L125](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L121-L125)）**：导入 `dft_dontscan.$vars(design).tcl` 标记设计固有不可扫单元后，运行 `check_dft_rules`。依据手册 `p.152`、`p.186–189` 与 `p.270`，`check_dft_rules` 为每个时序单元赋予三种 `.dft_status` 状态之一：
   - **`Passes DFT rules`**（`p.152`、`p.186`）：未标记 `dft_dont_scan` 与 `preserve`，且时钟和异步控制均通过规则检查。
   - **`Fails DFT rules`**（`p.152`、`p.186`）：存在未修复的时钟或异步规则违例，后续不映射为扫描触发器，也不接入扫描链。
   - **`Dont scan`**（`p.152`、`p.188–189`）：本身或所属层次设置了 `dft_dont_scan true`，或自身/所属子模块设置了 `preserve`（`p.152`、`p.270`、`p.280`）。
3. **精准清除可扫寄存器的 `preserve`（[L128](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L128)）**：
   ```tcl
   set_db [get_db [get_db insts -if .is_sequential] -if {.dft_status=="Passes*"}] .preserve false
   ```
   手册 `p.76`、`p.276` 与 `p.280` 指出，凡带有 `preserve`（`true` 或 `size_ok`）属性的非扫描触发器，在综合和扫描映射阶段均不替换为扫描触发器。由于前序综合或模块约束可能遗留了实例级 `preserve` 属性（例如 `size_ok`），L128 以 `.dft_status=="Passes*"` 精确过滤，仅解禁已通过 TDRC 的寄存器，避免误解除 `Fails DFT rules` 或 `Dont scan` 寄存器的保护。
   > `[工程推断]` 需注意一个时序先后细节：按照手册 `p.152` 与 `p.280`，若某个非扫描寄存器在 [L125](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L125) 执行前自身或父模块已带 `preserve true`，L125 就会直接将它的 `.dft_status` 标为 `Dont scan` 而非 `Passes DFT rules`，L128 无法命中它。因此 L128 实际起作用的对象，主要是 L125 判定为 `Passes DFT rules` 但仍需确保未带限制性 `preserve`（或此前已放开模块级保护、仅剩低级阻断）的寄存器；而先前注释掉的 [L89-L92](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L89-L92) 曾尝试直接对标准单元库里的 `SDFRPQ*` / `DFRPQ*` 解除 `avoid` 和 `preserve`。
4. **执行扫描替换（[L132](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L132)）：`replace_scan` vs `convert_to_scan` 与 `DFT-512`**：
   - **手册实证**：Genus 22.1 手册正文与命令对照表（`p.289`、`p.985–986`、`p.991`、`p.1100`）推荐的 Stylus CUI 原生命令为 `convert_to_scan`，它把已映射网表中通过 TDRC 的非扫描触发器替换为目标库中的扫描等价单元（优先遵循 `set_scan_equivalent` 定义的一一对应关系）。`replace_scan` 在手册正文中已不再出现，仅残留在旧版错误信息说明与附录中，包括 `[DFT-404]`（`p.1104`）、`[DFT-510]`（`p.1110`）、`[DFT-512]`（`p.1112` 旧报错标题写 `Use replace_scan command...`，而同页正文示例已更新为 `convert_to_scan`）以及索引（`p.1130`）。脚本 [L132](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L132) 通过 Genus 兼容层调用旧命令 `replace_scan`（并在 [L133](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L133) 保留了 `#convert_to_scan ;#replace_scan` 注释）。
   - **与 `[DFT-512]` 的因果关联（`p.1112`）**：`connect_scan_chains` 只连接已经具备扫描端口（`SI`/`SE`）的扫描触发器。如果跳过了 L132 的替换步骤，或者有非扫描触发器因未解除 `preserve` 而未能转换，后续 `connect_scan_chains` 会报告 `[DFT-512]` 警告并将该寄存器排除在扫描链之外。
5. **写出基准快照（[L135](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L135)）**：写出 `tmp_after_replace_scan.db`。此时网表仅完成 OCC 链（阶段 A）与全芯片扫描单元替换，尚未接通任何模块级扫描链。

---

## 2. 阶段 C/D：`dft_dont_scan` 分块隔离推演与状态流转

### 2.1 `dft_dont_scan` 继承规则（手册 `p.121`、`p.187–189`）

手册确立了三条继承与覆盖规则：
- 默认值为 `inherited`（`p.188` Example 5-15），表示向上继承所属父层次属性；当顶层 `current_design` 也未设 `true` 时，所有通过 TDRC 的寄存器均可扫描。
- 设为 `true` 时，该状态向下继承至整个子树（`p.121`、`p.188` Example 5-16）。
- 当顶层或父层次保持 `true` 时，对特定子层次实例（`hinst`）显式设为 `false`，会局部打破继承链，仅使该子层次内寄存器恢复为 `Passes DFT rules`（`p.189` Example 5-17）。

### 2.2 全分支层次状态变化推演表

在循环开始前，[L139-L140](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L139-L140) 先把所有 `*_rd1_tessent_mbist_bap_inst` 设为 `.dft_dont_scan true`。随后遍历 `$edt_cfg` 每一条目（`name ... inst sm`），按下表切换各层次对象的 `dft_dont_scan` 状态：

| 执行节点 / 分支 | `current_design`（顶层胶合） | 当前目标块 `${ins}` | 其余非当前子块 | MBIST BAP（`${mbst_bap_ins}`） | 例外寄存器（`dft_dontscan` 文件） |
|---|---|---|---|---|---|
| 阶段 B 结束 / [L140](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L140) | `inherited`（等价可扫） | `inherited` | `inherited` | `true`（L140 锁死） | `true`（L121 首次加载） |
| 分支 1：`inst == u_aon_top`（[L145-L154](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L145-L154)） | `false`（放开顶层剩余胶合逻辑） | `false`（显式放开 `u_aon_top`） | `true`（L147–151 遍历 `$edt_cfg` 显式锁死） | `false`（L153 放开） | 依赖 L172 二次加载重新钉死 |
| 分支 2：`vars(design) == sys_top` 且 `inst == u_mem_wrap`（[L155-L160](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L155-L160)） | `false` | 继承顶层或延续前态（漏显式 `false`） | 试图锁 `u_dsp`/`u_m55`/`u_display_top`（L158–160 裸字符串报错） | 维持 `true`（漏放开） | 依赖 L172 二次加载重新钉死 |
| 分支 3：`vars(design) == sys_top` 且 `inst != u_mem_wrap`（[L161-L164](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L161-L164)） | 意图设 `true`（L162 拼写错 `ture`） | `false`（L163 放开当前块） | 继承顶层（若 L162 失效则未隔离） | 维持 `true`（漏放开） | 依赖 L172 二次加载重新钉死 |
| 分支 4：默认分支（[L165-L170](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L165-L170)） | `true`（屏蔽全芯片） | `false`（仅放开当前块） | 继承顶层 `true` | `false`（L168 放开） | 依赖 L172 二次加载重新钉死 |
| **关键刷新点：L172 二次加载**（[L172](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L172)） | 保持分支设置 | 保持 `false`（仅重新覆写块内例外） | 保持 `true` | 保持分支设置 | **重新设回 `true`**（覆盖上位 `false`） |
| 单块建链后锁定（[L262](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L262)） | 保持分支设置 | `true`（已建链块锁死） | 保持 `true` | 下一轮分支重新控制 | 维持 `true` |
| 阶段 D 全局恢复（[L266-L276](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L266-L276)） | `false` | `inherited`（L268 恢复） | `inherited`（L268 恢复） | `inherited`（L268 恢复） | **三次加载 L274 钉死为 `true`** |

表中需要特别注意三个工程细节：
1. **L172 二次 `source dft_dontscan` 的必要性**：如果 `dft_dontscan.$vars(design).tcl` 对 `${ins}` 内部某些特殊寄存器（或对 `current_design` 下某个子模块）设过 `.dft_dont_scan true`，L146/L152/L163/L167 刚把父级设成 `false`。若没有 L172 刷新，当这些寄存器的原有例外状态受上位 `false` 覆盖时，随后的 `check_dft_rules`（[L198](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L198)）和 `connect_scan_chains`（[L255](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L255)）就会把本应免扫的寄存器错误串入扫描链。
2. **MBIST BAP 放开对子层次的影响（`[工程推断]`）**：默认分支（L168）和 AON 分支（L153）都把所有 `${mbst_bap_ins}` 设为 `false`。按照 `p.189` 的局部覆盖规则，如果某个 BAP 实例恰好嵌套在已设为 `true` 的其它已锁死块内部，L168 会局部击穿父级的 `true`。虽然 `-incremental` 会保护已入链寄存器不发生重复移动（`p.376`），但未入链的 BAP 寄存器会在当前轮暴露出来并进入当前模块的 EDT 链。作者在此隐含假设 BAP 仅位于顶层/当前唯一放开域，或允许其顺带入当前链。
3. **阶段 D 恢复（L266–276）的必要性**：循环结束时，L262 将各子块留在了显式 `true` 状态，而 `u_aon_top` 以外的子块实例与寄存器状态也不再是初始的 `inherited`。如果不通过 L266–274 统一恢复 `inherited` 并三次加载 `dft_dontscan`，阶段 D 末尾的 `check_dft_rules`（[L276](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L276)）以及阶段 G 交接报告 `report_scan_registers -dont_scan`（[L466](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L466)）会把整颗芯片所有功能模块都误报成 dont_scan。

#### 逐轮实际执行状态演算示例（按 L68–71 四块顺序：`MCU → BT → SENS → AON`）

为直观理解循环顺序与 `mbst_bap_ins`（BAP）联动关系，下表按脚本注释 [L68–71](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L68-L71) 的四块配置（走默认分支与 `u_aon_top` 分支）列出各层次的**原脚本显式赋值简化模型**（`T` = `true`，`F` = `false`，`I` = `inherited`）：

| 迭代 | Top (`current_design`) | MCU (`u_mcu_top`) | BT (`u_bt_top`) | SENS (`u_sens_top`) | AON (`u_aon_top`) | BAP (`mbst_bap_ins`) | 本轮 `connect_scan_chains` 放开的候选范围（未计外部例外） |
|---|---|---|---|---|---|---|---|
| **初始化（L140）** | `I` | `I` | `I` | `I` | `I` | `T`（L140） | 阶段 B 结束；已加载 L121 外部 `dft_dontscan` |
| **轮 1：MCU** | `T` | **`F`** | `I`（继承 `T`） | `I`（继承 `T`） | `I`（继承 `T`） | **`F`**（L168） | 放开 `MCU` + `BAP`（排除已入链段与 L172 外部例外；结束 L262 将 MCU 锁为 `T`） |
| **轮 2：BT** | `T` | `T`（上轮锁死） | **`F`** | `I`（继承 `T`） | `I`（继承 `T`） | **`F`**（L168） | 放开 `BT` + `BAP`（已入链的 BAP 受 `-incremental` 保护不再重连；结束锁 BT 为 `T`） |
| **轮 3：SENS** | `T` | `T` | `T`（上轮锁死） | **`F`** | `I`（继承 `T`） | **`F`**（L168） | 放开 `SENS` + `BAP`（结束锁 SENS 为 `T`） |
| **轮 4：AON** | **`F`**（L146） | `T`（L149） | `T`（L149） | `T`（L149） | **`F`**（L152） | **`F`**（L153） | 放开 `AON` + 顶层未归属前三块的胶合逻辑 + `BAP` |
| **阶段 D 恢复** | `F`（L266） | `I`（L268） | `I`（L268） | `I`（L268） | `I`（L268） | `I`（L268） | 全芯片恢复继承；由 L274 三次加载外部 `dft_dontscan` 钉死固有例外 |

> **模型前提与边界**：上表假设循环进入前各子块层次属性为 `inherited`，仅反映脚本主干的显式赋值。实际某轮可进入扫描链的触发器集合还同时受四项约束共同决定：① 阶段 A/前序轮次已连接的扫描段（`-incremental` 不再改动，`p.376`）；② `L172` 每次循环重新 `source dft_dontscan.<design>.tcl` 施加的外部显式 `true` 例外；③ 实例自身的 `preserve` 属性与 TDRC `.dft_status`；④ `BAP` 在默认分支与 AON 分支每轮都被设为 `F`。

### 2.3 `dft_dont_scan` 状态流转图

```mermaid
%%{init: {"themeVariables": {"fontSize": "18px"}, "flowchart": {"useMaxWidth": false, "wrappingWidth": 220, "nodeSpacing": 26, "rankSpacing": 38, "padding": 12}}}%%
flowchart TD
    S0["阶段 B 结束 (L121)<br/>全网表 inherited, 例外单元 true"] --> S1["进入阶段 C 前 (L140)<br/>mbst_bap_ins 统一设 true"]
    S1 --> B_CHK{"判断 edt_cfg 当前条目<br/>(L145-L170)"}
    B_CHK -->|"u_aon_top"| B1["顶层 false, 其它块 true<br/>ins 与 BAP 设 false<br/>(L146-L154)"]
    B_CHK -->|"design == sys_top"| B2["sys_top 缺陷分支<br/>u_mem_wrap 裸字符串<br/>else 拼写错 ture (L155-L164)"]
    B_CHK -->|"其它默认模块"| B3["顶层 true<br/>ins 与 BAP 设 false<br/>(L166-L170)"]
    B1 --> S2["二次 source dft_dontscan<br/>重新钉死块内例外 (L172)"]
    B2 --> S2
    B3 --> S2
    S2 --> S3["TDRC 与增量建链<br/>仅当前放开范围入链 (L198, L255)"]
    S3 --> S4["当前块 ins 锁回 true (L262)"]
    S4 -->|"下一条目"| B_CHK
    S4 -->|"进入阶段 D"| S5["顶层 false, 所有 insts/hinsts<br/>恢复 inherited (L266-L268)"]
    S5 --> S6["三次 source dft_dontscan<br/>与最终 TDRC (L274-L276)"]
```

---

## 3. 重点拆解：L200–216 时钟分频/门控 `define_scan_fixed_segment` 机制

脚本 [L200-L216](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L200-L216) 在每轮分块 TDRC 之后、正式 `connect_scan_chains` 之前，抓取当前块 `${ins}` 下的五类时钟控制层次并捆绑为单个固定段：

```tcl
set sc_ins_list ""
foreach sc_ins {"u_ckdiv*" "u_div2*" "u_ckgts*" "u_cksw*" "u_ckgt*"} {
  set sc_ins_col [get_db $ins .hinsts -if .base_name==$sc_ins]
  if {[llength $sc_ins_col]} {
    set sc_ins_l [get_db $sc_ins_col .insts -if {.is_sequential && .dft_status=="Passes*" }]
    append sc_ins_list $sc_ins_l
    append sc_ins_list " "
    puts "sc_ins_l list is : $sc_ins_l"
  }
  puts "find sc_ins_l list with : $sc_ins"
}
if {[llength ${sc_ins_list}]} {
    define_scan_fixed_segment -name scan_segment_${name}_ckdiv_seg $sc_ins_list
    set_db $sc_ins_list .preserve false
}
```

### 3.1 为何时钟分频与门控触发器要单独做 Fixed Segment（`[工程推断]` + 手册机制支撑）

这五类前缀对应 SoC 时钟路径上的核心控制单元：`u_ckdiv*`（分频器）、`u_div2*`（二分频器）、`u_ckgts*`（同步/组合时钟门控组）、`u_cksw*`（时钟切换逻辑）与 `u_ckgt*`（时钟门控寄存器）。结合 [L211](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L211) 注释掉的历史代码（`# connect_scan_chains -elements $sc_ins_list -chains ${scan_inst}_chain_0 -incremental`），可以看到作者早期的意图是将这批寄存器隔离到专用链，演变为当前脚本的 `define_scan_fixed_segment`。

从物理实现与 DFT 架构视角，将它们单独成段有三个动机 `[工程推断]`：
1. **防止 P&R scan reorder 打散时钟控制簇**：分频器和时钟开关通常聚集在 CRG 区域，物理位置集中且对时钟偏斜和布线拥塞高度敏感。若按普通 `FLOATING` 触发器放任物理工具重排，P&R 引擎会根据局部线长把它们穿插分散到海量数据通路寄存器中间，导致扫描绕线拉长、时钟树与测试使能网络额外承压。
2. **保留物理连续性与可追踪性**：作为 `define_scan_fixed_segment`（`p.353`），这组寄存器在链上保持严格邻接和既定顺序，后端只能在整段尺度上整体平移，不能拆开插队；同时在链报告与硅后 ATE 诊断时，时钟控制位连续集中出现，易于排查。
3. **注意脚本当前的缺失项**：[L214](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L214) 定义了 `scan_segment_${name}_ckdiv_seg`，但没有在任何 `define_scan_chain` 中通过 `-head` / `-body` / `-tail` 显式绑定到固定链号，因此 [L255](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L255) 执行时配置引擎会按当前域平衡策略自动把它挂入 `${name}_chain_*` 中的某一条链（手册 `p.355` Note 确认未指定绑定关系的段仍由引擎选入可用顶层链）。

### 3.2 对 scanDEF `ORDERED` 段、跨时钟域兼容性及链长的影响

依据手册对 `define_scan_fixed_segment` 和 `write_scandef` 的规范，该做法存在三项直接影响与潜在约束冲突：

1. **scanDEF 中的 `+ ORDERED` 段规则（`p.403–404`、`p.418–419`）**：
   - 手册 `p.403` 与 `p.404` 明确：由 `define_scan_fixed_segment` 或 `define_scan_preserved_segment` 定义的段在 scanDEF 中对应 `+ ORDERED` 节（必须包含**两个或以上**互连组件，P&R 工具将其视为不可内部拆分的整体单元在链上重排）。若未用 `-head`/`-tail` 绑定，它与普通 `+ FLOATING` 寄存器共同处于同一链中，由注释标明连接位置（`p.418–419` Example 11-6）。
   - **关键限制（手册 `p.404` Segmentation Rule 6）**：`ORDERED` 段**不保证一定完整写入 scanDEF**。手册原文指出，这取决于段在顶层链中的位置，以及段内部是否存在时钟域转换（implied domain transition、内部 lockup element 或 terminal lockup element）。一旦段内触发器跨越了不同测试时钟或不同有效沿，scanDEF 写出引擎会在转换边界切分 scanDEF 链并插入 lockup 作为 `STOP`/`START` 锚点（`p.404` 规则 3、4），从而破坏单个 `ORDERED` 块的完整性。
2. **跨时钟域兼容性（`set_compatible_test_clocks`）与 `[DFT-404]` 冲突风险（`p.315–318`、`p.353`、`p.1104`）**：
   - 手册 `p.353` 规定 `define_scan_fixed_segment` 按元素列表顺序强制串接；手册 `p.1104` `[DFT-404]` 明确列出以下情形会直接导致段配置无效报错：
     - 段内寄存器来自**不兼容的测试时钟域**（解决方案：必须预先用 `set_compatible_test_clocks {-all | list_of_test_clocks}` 声明兼容，或通过 `define_test_clock -domain` 归入同一域，`p.315`、`p.1104`）。
     - 段内寄存器存在**不同时钟沿**（如负沿门控单元与正沿分频触发器混在同段），而未开启 `set_db [current_design] .dft_mix_clock_edges_in_scan_chains true`（`p.313`、`p.1104`）。
     - 段内存在未通过 TDRC、未映射为扫描单元或不属于当前 `-power_domain` 的触发器（`p.1104`）。
   - 脚本 [L201-L214](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L201-L214) 把同一个 `${ins}` 下所有五类时钟子模块的触发器**无区分地**塞进同一条 `scan_segment_${name}_ckdiv_seg`。在多时钟子系统中，不同 `u_ckdiv*`/`u_ckgt*` 往往隶属不同的功能与测试时钟分支，甚至混用上升沿和下降沿触发器。如果上游未设置全局兼容时钟或允许混沿，此处将直接触发 `[DFT-404]` 导致段失败；即使通过 `set_compatible_test_clocks` 强行兼容，配置引擎也不得不在段内部不同时钟/沿的交界处插入数据 lockup 单元（`p.315`、`p.377–380`）。
   - 此外，[L202](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L202) 使用 `get_db $ins .hinsts -if .base_name==$sc_ins`，在 Stylus CUI 中 `.hinsts` 通常只检索 `$ins` 的**直接子层次** `[工程推断]`；若时钟分频模块位于 `$ins` 更深层的二级或三级子模块内，L202 会漏抓（可对比用带 `-hierarchical` 或路径通配查询）。
3. **对链长均衡的影响（`p.301`、`p.308–312`、`p.364–365`）**：
   - Genus 扫描配置引擎默认按每个时钟域的有效沿将寄存器**均衡分配**到所有可用链（`p.308`、`p.310`）。
   - `define_scan_fixed_segment` 把大批时钟控制触发器打包为单个不可拆分原子块。如果某子模块的 `$sc_ins_list` 规模较大，配置引擎只能把它整段塞入某一条链中，其余链无法分摊该段长度，从而拉高最大链长并破坏测试时间（test time）均衡。若该段长度加上所配链的其他要素超过 `dft_max_length_of_scan_chains`，甚至会引发配置约束不可满足（`p.310`、`p.1105` `[DFT-407]`）。

### 3.3 `append` 字符串拼接隐患与 L215 / L260 `preserve` 切换细节

- **`append` vs `lappend` / `concat`**：
  [L200](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L200) 初始化 `sc_ins_list` 为空字符串，[L205-L206](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L205-L206) 用两次 `append` 手工拼接列表与空格：
  1. 当匹配到子层次 `$sc_ins_col`，但内部没有满足 `.is_sequential && .dft_status=="Passes*"` 的寄存器时，`$sc_ins_l` 为空，L206 依然执行 `append sc_ins_list " "`，塞入无效空白字符。虽然纯空白字符串在 Tcl 中 `[llength "   "]` 仍为 0，不会误触发 [L212](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L212)，但手工字符串拼接会破坏 Stylus CUI 对象集合的纯 Tcl 列表结构，在句柄带转义或后续做列表运算时极其脆弱。
  2. 正确做法是初始化为 `[list]`，并在 `$sc_ins_l` 非空时使用 `lappend sc_ins_list {*}$sc_ins_l` 或 `set sc_ins_list [concat $sc_ins_list $sc_ins_l]`，确保产出的始终是干净的纯扁平句柄列表（见第 5 节修复片段）。
- **L215 / L260 `preserve` 切换细节**：
  - 手册 `p.1108` `[DFT-415]` 与 `p.1109` `[DFT-500]` 明确指出，若传入 `connect_scan_chains` 的触发器或段成员带有 `preserve` 属性，扫描连接引擎无法连接其扫描数据端口或调整缓冲与 lockup，会发出 `[DFT-415]` 警告并放弃连接。
  - 虽然阶段 B 的 [L128](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L128) 曾经对通过 TDRC 的触发器设过 `.preserve false`，但时序时钟路径上的分频/门控单元在综合读库或历史流程中常带有独立保护；因此在 [L214](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L214) 创建固定段后，[L215](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L215) 再次显式执行 `set_db $sc_ins_list .preserve false`，放行 [L255](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L255) `connect_scan_chains` 改写其 `SI`/`SE` 连线与插入必要 lockup。
  - 接链并输出报告后，[L259-L261](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L259-L261) 立即将 `$sc_ins_list` 设为 `.preserve size_ok`：在允许后续 `syn_opt` 根据物理负载调整驱动尺寸（resize）的同时，禁止逻辑重组或删除这些时钟分频/门控触发器，与阶段 G [L501-L504](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L501-L504) 的收尾保护策略保持一致。

---

## 4. L219–250 `##x-: todo` 多电源域手动链号切分剖析

脚本 [L219-L250](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L219-L250) 保留了一段未启用的 `##x-: todo` 代码，用于 `sys_top_wrap` 顶层存在 4 个独立电源域的场景。

### 4.1 链数估算公式与数字拆解

对照注释原文字面值与代码中硬编码的链号区间，各电源域参数如下表所示：

| 电源域 | 注释原式与备注数字 | 实际分配链号区间 | 分配链数 | 平均单链长度（实算） | 绑定目标层次（`-elements`） | 后续附加隔离（`dft_dont_scan true`） |
|---|---|---|---|---|---|---|
| `PD_M55` | `(57876)/320 = 180`（`////303`） | `1 .. 234` | 234 | 247.33 bits | `u_sys_wrap/u_sys_m55_cp_wrap` | `*u_bt_rf_interface_pd`（L228） |
| `PD_ZSP` | `(41201)/320 = 128`（`////////294`） | `235 .. 400`（`235+165`） | 166 | 248.20 bits | `u_sys_wrap/u_sys_zsp_wrap` | `*u_wifi_pd0`（L237） |
| `PD_DIS` | `68602/320 = 215`（`//////300`） | `401 .. 677`（`401+276`） | 277 | 247.66 bits | `u_sys_wrap/u_sys_display_wrap` | `*u_wifi_pd1`（L246） |
| `PD_SYS` | `4176/300 = 14`（`//////300`） | 剩余链（接管 `678..`） | 约 14 | 298.29 bits（按 14 计） | L255 默认收尾剩余逻辑 | — |

从算术关系可以明确还原作者的链数估算与二次调整逻辑 `[工程推断]`：
1. **初始公式**：链数 $= \text{寄存器总数} / \text{目标最大链长}$（前三大域用 320，最小域 `PD_SYS` 用 300），分别估算得 `180 + 128 + 215 + 14 = 537` 条链。
2. **实际分配的二次缩放（约 247–248 bits/链）**：前三大域实际代码分配的链数（234、166、277）分别对应初始估算链数（180、128、215）的 **1.29–1.30 倍**（$234/180 = 1.300$，$166/128 = 1.297$，$277/215 = 1.288$），按实际分配链数折算的平均单链长度高度收敛于 **247–248 bits** 区间（$57876/234 = 247.33$，$41201/166 = 248.20$，$68602/277 = 247.66$；若反过来按 248 为分母重估并取整微调，分别对应 $57876/248 = 233.37 \rightarrow 234$，$41201/248 = 166.13 \rightarrow 166$，$68602/248 = 276.62 \rightarrow 277$）。作者在保留 320 初始估算注释的同时，为匹配更宽的 EDT 通道预算或预留约 30% 时钟域拆分余量，统一把三大子域的目标链长压低至约 248 bits；而注释尾部残留的 `303`、`294`、`300`、`300` 疑似早期某版物理或综合实测的最大链长记录，脚本未明示来源。
3. **L228/L237/L246 的残留痕迹**：`PD_M55` 之后锁 `*u_bt_rf_interface_pd`、`PD_ZSP` 之后锁 `*u_wifi_pd0`、`PD_DIS` 之后锁 `*u_wifi_pd1`，名称明显属于另一颗芯片（无线/BT/WiFi 子系统）的电源域实例名，说明该段代码系从旧项目移植改造且尚未联调完毕。

### 4.2 对照手册 Power-Domain Aware 章节：`connect_scan_chains -elements <hinst> -chains $chains -incr` 意图

手册 Chapter 22（`p.1005–1014`）针对多电压/多电源域设计给出了两种正统隔离范式：

- **范式一：按层次实例隔离（MSV / Library-Domain Aware，`p.1006–1008`）**
  手册 `p.1008` Step 13 给出标准命令模式：
  ```tcl
  connect_scan_chains -chains chain1_lib1 chain2_lib1 -elements {i_core1 i_core2}
  connect_scan_chains -chains chain_lib2 -elements i_core3 -incr
  connect_scan_chains -chains chain_top -incr
  ```
  `##x-: todo` 代码段（[L227](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L227)、[L236](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L236)、[L245](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L245) 加上收尾的 [L255](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L255)）完全复刻了这一模式：通过 `-elements <hinst>` 将单次 `connect_scan_chains` 的搜索范围局限在单一电源域的物理包裹层次（如 `u_sys_m55_cp_wrap`）内，并显式指定 `-chains $chains` 限定只能使用分配给该域的链号区间，同时加上 `-incremental`（缩写 `-incr`，`p.376`）确保先前电源域已连接好的链不发生拆改。前三个独立关断域接完后，L255 收尾连接剩余的 `PD_SYS`（常开/系统域）寄存器。
- **范式二：按电源域对象原生隔离（PSO / Power-Domain Aware，`p.376`、`p.1009–1014`）**
  如果综合阶段已读入 CPF/UPF 电源意图，所有实例均带有 `.power_domain` 属性（`p.705`、`p.1009`、`p.1012`），手册 `p.1012–1014` 推荐使用 `-power_domain domain_list` 代替层次猜名：
  ```tcl
  connect_scan_chains -chains chain_pd1 -power_domain pd1
  connect_scan_chains -chains chain1_pd2 chain2_pd2 -power_domain pd2 -incr
  connect_scan_chains -chains chain_ao -incr
  ```
  `[工程推断]` 本脚本全篇未调用 `read_power_intent` / `apply_power_intent`，因此 Genus 内存态不具备 `.power_domain` 语义信息；此外 `sys_top_wrap` 下各电源域恰好对应干净的子模块边界（`*_wrap`），于是作者绕过 UPF 依赖，选择用 `-elements <hinst>` 人工实现同等效果。

### 4.3 两种隔离方案的设计权衡

| 评估维度 | 手动链号切分法（L219–250 `-elements + -chains`） | 现有分块 `dont_scan` 隔离法（L141–262） |
|---|---|---|
| **适用拓扑前提** | **单个共享 EDT** 跨越多个可独立关断（PSO）的电源域，必须在同一批链号内手动划界 | **每个子系统配独立 EDT**（如 `edt_bt`/`edt_sens`/`edt_aon`），硬件压缩器自身即按电源/模块边界隔离 |
| **电源域交叉风险** | 通过 `-elements` + `-chains` 阻止不同电源域寄存器串入同一条链，避免 PSO 关断时因扫描链跨界导致隔离单元缺失或无法移位 | 若某单一模块内部再细分多个电源域，单靠 `dont_scan` 放开整块模块无法阻止块内跨电源域混串 |
| **链资源均衡度与扩展性** | 链号区间硬编码（`1..234` 等），一旦 RTL 增减寄存器数量或时钟域分裂，需人工重算链号区间，否则某域链溢出会将寄存器挤入收尾链或触发约束失败 | 无需硬编码链号区间，配置引擎在当前模块的通道集合 `${name}_chain_*` 内自动负载均衡（`p.308`） |
| **维护与迁移风险** | 极高。脚本内已出现无线模块电源域实例名（`*u_wifi_pd0`）混入显示/DSP 块的历史拼贴错误 | 较低，隔离结构完全由 `$edt_cfg` 驱动，仅顶层/特例分支需单独适配 |
| **状态副作用** | 不破坏全局 `dft_dont_scan` 树，仅限制单次连接的候选元件与目标链；但仍需注意最后收尾链（L255）不得重复连接前面已入链或未指定隔离的元素（依赖 `-incremental` 排除已入链寄存器） | 每轮大幅改写 `current_design` 与 `hinsts` 的 `dft_dont_scan`，必须在循环中二次 `source dft_dontscan`（L172）并在阶段 D 统一清洗恢复（L266–274） |

---

## 5. 阶段 B/C/D 问题诊断与对比修复片段（按四分类对齐总表）

> 本节仅在文档中提供代码诊断与修复对照，未修改原脚本；问题编号与定性严格对齐 [dft_chain_script_guide.md](file:///d:/context-infrastructure/adhoc_jobs/2010/dft_chain_script_guide.md#L148-L179) 第 5 节总表。

### 5.1 L155–164 `sys_top` 分支：`DFT-001`、`DFT-003`（确定性错误）与 `DFT-012`（设计意图待确认）

- **位置**：[L155-L164](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L155-L164)
- **分类拆解**：
  1. **`DFT-001`（确定性错误，L162）**：`set_db current_design .dft_dont_scan ture` 将 `true` 误拼为 `ture`。
  2. **`DFT-003`（确定性错误，L155–164）**：① L158–160 `set_db u_dsp .dft_dont_scan true` 等三行对裸字符串调 `set_db`（缺少 `[get_db hinsts ...]`）；② 整个 `sys_top` 分支漏设 `set bg_chain 1`，首次循环命中该分支时执行到 [L190](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L190) `for {set i ${bg_chain}}` 会因变量未定义报错；③ `u_mem_wrap` 分支未显式设置 `set_db ${ins} .dft_dont_scan false`。
  3. **`DFT-012`（设计意图待确认，L155–164）**：与 AON 分支（L153）及默认分支（L168）不同，`sys_top` 分支未执行 `set_db ${mbst_bap_ins} .dft_dont_scan false`。是否需要在 `sys_top` 下放开 BAP 取决于该顶层的 MBIST 扫描归属设计意图，下方修复代码仅在确认需放开时加入。

```tcl
# [原代码 L155-L164]
    } elseif {[string match sys_top ${vars(design)}]} {
	if {[string match u_mem_wrap ${inst}]} {
		set_db current_design .dft_dont_scan false
		set_db u_dsp .dft_dont_scan true
		set_db u_m55 .dft_dont_scan true
		set_db u_display_top .dft_dont_scan true
		}  else {
		set_db current_design .dft_dont_scan ture
		set_db ${ins} .dft_dont_scan false
			}
	}

# [修复后写法]
    } elseif {[string match sys_top ${vars(design)}]} {
        if {[string match u_mem_wrap ${inst}]} {
            set_db current_design .dft_dont_scan false
            foreach blk {u_dsp u_m55 u_display_top} {
                set blk_hinst [get_db hinsts -if .base_name==$blk]
                if {[llength $blk_hinst]} {
                    set_db $blk_hinst .dft_dont_scan true
                }
            }
            set_db ${ins} .dft_dont_scan false
        } else {
            set_db current_design .dft_dont_scan true
            set_db ${ins} .dft_dont_scan false
        }
        set_db ${mbst_bap_ins} .dft_dont_scan false
        set bg_chain 1
    }
```

### 5.2 `DFT-002`（确定性错误）与 `DFT-006`（工具行为待验证）：L191–195 重复断 `edt_scan_out` 及方括号风险

- **位置**：[L191-L195](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L191-L195)（对照 Legacy 注释 [L179-L180](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L179-L180) 与阶段 A `DFT-011` [L31](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L31)）
- **错误详情**：两行均为 `disconnect [get_db hpins $edt_ins($name)/edt_scan_out[$i]]`，复制粘贴失误导致重复断开同一输出引脚；此外裸写 `edt_scan_in[$i]` / `edt_scan_out[$i]` 在标准 ActiveTcl 8.6 中会触发命令替换报错（`DFT-006`，Genus 实机总线解析行为待验证）。另需注意 [L189](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L189) 的变量 `edt_scan_in_num_pls1` 实际等于通道总数 $N$（`DFT-019`）。

### 5.3 `DFT-009`（工具行为待验证）与 `DFT-017`（工程优化建议）：L255 `-chains` 通配符与 L200–206 `append` 拼接

- **位置**：[L200-L216](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L200-L216)、[L255](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L255)
- **问题详情**：
  1. `DFT-009`（工具行为待验证）：手册 `p.376` 说明 `connect_scan_chains -chains chain_list` 接收明确的链名列表，未承诺支持 `${name}_chain_*` 通配符，需实机核对 `rpt_dft_chain_1<name>`。
  2. `DFT-017`（工程优化建议）：L205–206 使用 `append` 拼接对象列表与字面空格，`$sc_ins_l` 为空时仍向字符串追加无效空格，改用 `lappend` 展开可生成标准纯 Tcl 列表。

以下合并给出 **5.2 + 5.3** 的完整修复对比片段：

```tcl
# [原代码 L190-L216 与 L255]
    for {set i ${bg_chain}} {$i<${edt_scan_in_num_pls1}} {incr i} {
        disconnect [get_db hpins $edt_ins($name)/edt_scan_out[$i]]
        disconnect [get_db hpins $edt_ins($name)/edt_scan_out[$i]]
        define_scan_chain -name ${name}_chain_${i} \
        -sdi [get_db hpins $edt_ins($name)/edt_scan_in[$i]] \
        -sdo [get_db hpins $edt_ins($name)/edt_scan_out[$i]]
    }
    check_dft_rules
    report_dft_violations > $vars(rpt_dir)/rpt_dft_vio_${name}.gz
    set sc_ins_list ""
    foreach sc_ins {"u_ckdiv*" "u_div2*" "u_ckgts*" "u_cksw*" "u_ckgt*"} {
      set sc_ins_col [get_db $ins .hinsts -if .base_name==$sc_ins]
      if {[llength $sc_ins_col]} {
        set sc_ins_l [get_db $sc_ins_col .insts -if {.is_sequential && .dft_status=="Passes*" }]
        append sc_ins_list $sc_ins_l
        append sc_ins_list " "
        ...
      }
    }
    if {[llength ${sc_ins_list}]} {
        define_scan_fixed_segment -name scan_segment_${name}_ckdiv_seg $sc_ins_list
        set_db $sc_ins_list .preserve false
    }
    ...
    connect_scan_chains -incremental -chains ${name}_chain_*

# [修复后写法：使用标准 Tcl format 规避 [$i] 命令替换风险，并显式构造 chain_list 与 sc_ins_list]
# 注：在标准 ActiveTcl 8.6 中裸写 edt_scan_in[$i] 会触发命令替换报错 invalid command name "3"；
#     Genus 手册示例中混用了 {in[0]} 与裸写 P_in[$i]，Genus 实机总线解析行为待验证，此处采用最稳妥的标准 Tcl 写法。
    set chain_list [list]
    for {set i ${bg_chain}} {$i<${edt_scan_in_num_pls1}} {incr i} {
        set sdi_pin [format {%s/edt_scan_in[%d]}  $edt_ins($name) $i]
        set sdo_pin [format {%s/edt_scan_out[%d]} $edt_ins($name) $i]
        disconnect [get_db hpins $sdi_pin]
        disconnect [get_db hpins $sdo_pin]
        set cname ${name}_chain_${i}
        define_scan_chain -name $cname \
            -sdi [get_db hpins $sdi_pin] \
            -sdo [get_db hpins $sdo_pin]
        lappend chain_list $cname
    }
    check_dft_rules
    report_dft_violations > $vars(rpt_dir)/rpt_dft_vio_${name}.gz
    set sc_ins_list [list]
    foreach sc_ins {"u_ckdiv*" "u_div2*" "u_ckgts*" "u_cksw*" "u_ckgt*"} {
        set sc_ins_col [get_db $ins .hinsts -if .base_name==$sc_ins]
        if {[llength $sc_ins_col]} {
            set sc_ins_l [get_db $sc_ins_col .insts -if {.is_sequential && .dft_status=="Passes*"}]
            if {[llength $sc_ins_l]} {
                lappend sc_ins_list {*}$sc_ins_l
                puts "sc_ins_l list is : $sc_ins_l"
            }
        }
        puts "find sc_ins_l list with : $sc_ins"
    }
    if {[llength $sc_ins_list]} {
        define_scan_fixed_segment -name scan_segment_${name}_ckdiv_seg $sc_ins_list
        set_db $sc_ins_list .preserve false
    }
    ...
    if {[llength $chain_list]} {
        connect_scan_chains -incremental -chains $chain_list
    }
```
