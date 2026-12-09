# 阶段 E/F/G 深度拆解：网表清理、TCK 测试点、BIST SDC 与后端交接

- **分析对象**：[dft_chain_sys_top_wrap_2010.tcl](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L285-L511)（重点关注 `L285–L511`，对照 `L18`、`L49–L60`、`L115–L117`）
- **基线参照**：[dft_chain_script_guide.md](file:///d:/context-infrastructure/adhoc_jobs/2010/dft_chain_script_guide.md) 与 *Genus Design for Test Guide, Product Version 22.1 (Aug 2023)*（下文以 `p.xxx` 标示物理页码）
- **事实边界声明**：文中所有标注 `手册 p.xxx` 的机制均核对自 *Genus Design for Test Guide* 原文；涉及 Genus 通用综合命令（如 `remove_assigns`、`delete_unloaded_undriven`、`change_name`）、STA/SDC 语义（`CPR`、`set_clock_groups`）及 Stylus CUI 行为差异的结论均属**工程推断**，且**未在 Genus 实机环境中执行验证**。

## 核心结论速览

| 阶段与行号 | 核心问题 / 发现 | 统一编号与性质分类 | 关键影响 |
|---|---|---|---|
| 阶段 E [L285–L336](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L285-L336) | `u_tessent_persistent_cell_*` 两轮删除重叠；未连入链父 OCC `scan_in` 静默接常数 `1` | `DFT-018`（工程优化建议）、`DFT-013`（设计意图待确认） | 可能误删时序锚点单元，或掩盖父 OCC 漏连与 TDRC 失败 |
| 阶段 E [L338–L367](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L338-L367) | 三级 test point 拓扑为 $S_{\text{new}} = S_{\text{orig}} \lor \neg(\text{bist\_mode} \lor \text{scan\_mode})$；`L348`/`L356` 未取 `.name` 且 `-name` 固定 | 拓扑由手册 `p.228–229` 证实；`DFT-007`（工具行为待验证） | `inst:` 句柄拼接是否受 Genus 接受待实机确认；多 `tck_mux` 实例存在命名冲突风险 |
| 阶段 F [L389–L444](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L389-L444) | `bist_brc.sdc` 生成器存在 4 处缺陷，且在导出 SDC 之后执行 `change_name` 清洗 `[ ]` | `DFT-004`（确定性错误）、`DFT-019`（工程优化建议） | 缺时钟/多源/0 分支输出非法或歧义 SDC；`change_name` 可能破坏引脚名映射 |
| 阶段 G [L448–L511](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl#L448-L511) | `L456` 多实例触发 `suspend`；`L502`/`L510` 用 `-if .name==$module` 恢复模块保护 | `DFT-019`（工程优化建议）、`DFT-008`（工具行为待验证）、`DFT-014`（设计意图待确认） | 批处理挂起；`.name` 带 `<design>/` 前缀可能导致 18 类时钟模块恢复保护落空（待实机验证） |

---

## 一、阶段 E 网表清理深度拆解（L285–L336）

阶段 D 完成全部扫描链拼接与最终 TDRC 复检后，阶段 E 清理阶段 A/C 断开的残留线网、冗余持久单元以及未入链父 OCC 引脚，并补充低功耗测试点与无负载时钟单元清理（延伸至 `L387`）。

### 1.1 C24 规则背景与 `remove_assigns` + `delete_unloaded_undriven`（L285–L288）

```tcl
285: ### ############# fix C24 issue
287: set_db remove_assigns true
288: delete_unloaded_undriven -disconnect $vars(design)
```

- **事实核对**：`remove_assigns` 与 `delete_unloaded_undriven` 在 *Genus Design for Test Guide* 中均无正文收录（全文检索 0 命中），属于 Genus 通用综合网表清理能力；`C24` 亦仅见于注释，未在脚本或手册中给出条文定义。
- **工程推断**：
  - `C24` 对应项目后端交接或形式验证检查规则，常见要求是禁止综合输出网表中出现 Verilog `assign` 语句以及无驱动/无负载的悬空线网与孤立单元。
  - `set_db remove_assigns true`（`L287`）允许工具在网表修改与写出阶段消除 `assign` 穿透连接（通过合并线网或插入缓冲器），避免后端 P&R、STA 或 LEC 工具因层次端口直连产生命名与等价性对齐问题。
  - `delete_unloaded_undriven -disconnect $vars(design)`（`L288`）清除顶层 `$vars(design)` 下没有驱动源或没有扇出负载的悬空单元和线网，`-disconnect` 先切断悬空关系再删除孤立对象。阶段 A（`L19–L20`、`L31`、`L42–L43`）与阶段 C（`L191–L192`）反复断开 `scan_in`/`scan_out`/`ltest_si`/`edt_scan_out` 后，网表内会遗留未接线的多余逻辑与空线网，执行该命令可预先完成清理，并与阶段 F（`L437`）的 `check_design -und` 衔接。

### 1.2 两轮 `u_tessent_persistent_cell_*` 删除的冗余与误删风险（L291–L323）

脚本在 `L291` 关闭 `preserve` 约束拦截（`ui_respects_preserve` 见手册 `p.962`，用于在对受保护对象执行网表编辑前临时解除保护），随后连续执行两轮删除，并在 `L323` 恢复开关：

| 轮次与行号 | 目标匹配条件 | 判定与删除方式 | 与其它位置的对比 |
|---|---|---|---|
| 注释旧版 `L293–L303` | `u_tessent_persistent_cell_edt_sdo_*` | 查 `fanin -structural` 是否接 `constants/0`，若是则断开负载改直连常数 `0` 并删单元 | 仅针对输入绑定常数的冗余 `edt_sdo` 单元，约束精准 |
| 第一轮 `L304–L312` | `.base_name==u_tessent_persistent_cell_edt_sdo_*` | 查 `${CELL_O}` 的 `fanout -structural` 是否为空，空则 `.preserve false` 后删除 | 只以输出无结构扇出为判据 |
| 第二轮 `L314–L322` | `.base_name==u_tessent_persistent_cell_*` | 同样查 `${CELL_O}` 的 `fanout -structural` 是否为空，空则 `.preserve false` 后删除 | 前缀完全包含第一轮目标 |
| 阶段 A `L50–L59` | `*u_tessent_persistent_cell_miniocc_sd*_buf` 与 `*_a7_miniocc_sd*_buf` | 在 `mini_occ_list` 循环内全芯片查找并无条件删除 | 未检查扇出且放在 `foreach` 内，首轮删完后其余迭代空转 |

- **两轮删除冗余**：前缀 `u_tessent_persistent_cell_*`（`L314`）在字符串匹配上完全覆盖 `u_tessent_persistent_cell_edt_sdo_*`（`L304`）。第一轮删除的任意无扇出 `edt_sdo` 单元，即便去掉 `L304–L312`，也会在 `L314–L322` 命中同一判据 `![llength $fo_el]`。
- **误删时序锚点风险（工程推断）**：Tessent 插入 `persistent_cell` 的主要目的之一是利用 `preserve` / `dont_touch` 防止综合工具吞并或合并关键测试节点，使后续阶段（如 SDC 时序例外、MCP、`false_path`、BIST 时钟锚点或后端 ECO）能够稳定引用该实例或引脚。第二轮将通配范围扩大到全部 `u_tessent_persistent_cell_*`，并仅以当前综合状态 `${CELL_O}` 无结构扇出作为删除条件，带来两重风险：
  1. 若某些保留单元仅充当后续约束锚点、备用观测缓冲器或尚未接入顶层外部引脚的接口占位，删除后下游 SDC 的 `get_pins` / `get_cells` 查询将失效。
  2. `L310` 与 `L320` 将 CUI 实例句柄 `${pscell_edt_sdo_el}`（`inst:<design>/...`）直接传入 `eval_legacy "edit_netlist delete ..."`（同见 `L53`、`L58`、`L376`、`L385`），未先取 `.name`（`eval_legacy` 在本 DFT 手册无记录，该混用写法需实机确认兼容性）。
- **收敛建议（仅作文档记录）**：保留精准作用域（如仅清理 `u_tessent_persistent_cell_edt_sdo_*`），删除泛化的第二轮 `u_tessent_persistent_cell_*` 循环；同时将 `L50–L59` 移出 `mini_occ_list` 循环，避免无谓的重复全局搜索。

### 1.3 未连入链父 OCC `scan_in` 绑常数 `1` 的电路含义与隐患（L325–L336）

```tcl
326: set pocc_ins [get_db hinsts -if .base_name==*pocc*inst]
327: foreach pocc_ins_el $pocc_ins {
328:     set fan_i [fanin [get_db ${pocc_ins_el} .name]/scan_in]
329:     if { [llength $fan_i] } {
330:         puts "SKIP : [get_db $pocc_ins_el .name] ... "
331:     } else {
332:         puts "CONSTANT 1 for $pocc_ins_el"
333:         connect -constant 1 [get_db ${pocc_ins_el} .name]/scan_in
334:     }
335: }
```

- **事实与来源**：
  - 手册 `p.174` 证实：未驱动的内部引脚或层次引脚（undriven internal pins / hierarchical pins）会产生未知态 X（X-source），X 态传播至片上压缩签名寄存器或扫描逻辑会降低测试覆盖率或污染特征值。
  - 阶段 A `L19` 在构建 OCC 抽象段前统一断开了全部 `*tessent_occ*_inst` 的 `*/scan_in`；`L22–L28` 对名字不含 `*child*` 的父 OCC 定义了 `-clock_port slow_clock -length 6` 的抽象段，供 `L81` `connect_scan_chains -incremental` 串入 `occ_chain_$name`。
- **电路含义（工程推断）**：若某个父 OCC 实例最终未能接回扫描链，它的 `scan_in` 在 `L19` 断开后就保持悬空。`L333` 将悬空 `scan_in` 绑定到逻辑常数 `1`，目的是消除未驱动输入脚与潜在 X 态，防止 `L437` `check_design -und` 报出悬空引脚违例（具体绑 `1` 而非 `0` 推断与该父 OCC 内部移位寄存器默认安全态或门控极性有关）。
- **潜在工程隐患**：
  1. **掩盖父 OCC 漏连或 TDRC 失败**：手册 `p.74`、`p.142` 与 `p.152` 明确指出，`dft_exclude_tdrc_fail_seg` 默认为 `false`，未通过 `check_dft_rules` 的 abstract segment 会阻断建链，且不会加入顶层扫描链。若某父 OCC 因 TDRC 失败、或 `edt_cfg` 未覆盖、或阶段 A 层次匹配遗漏而未能连上 `occ_chain`，`L333` 只输出一条非告警日志 `CONSTANT 1 for ...` 并静默接死为 `1`，可能使工程师在下游误以为所有 OCC 均已正常上链。
  2. **命中口径与阶段 A 不一致**：阶段 A 使用 `*tessent_occ*_inst` 加 `![string match *child* ...]` 识别父 OCC（`L13`、`L15`、`L22`），此处改用 `.base_name==*pocc*inst`（`L326`）。若某父 OCC 实例名不包含 `pocc`，`L326` 会漏检并留下悬空端口；反之若存在无关但含 `pocc` 字样且待接入的模块，也可能误绑常数。

*(补充说明：阶段 E 末尾 `L369–L387` 进一步清理 `${CELL_CG}` 无扇出的时序 ICG 单元 `*u_gate_cell*` 以及 `${CELL_O}` 无扇出的 `*u_bist_brc_*` 缓冲器 `u_buf*cell`，直接缩小阶段 F 扫描 `u_bist_brc*_clock_buf` 的无效集合。)*

---

## 二、三次 `add_user_test_point` 深度剖析（L338–L367）

### 2.1 门级连接机理与完整拓扑图

对照手册 `p.228–229` 关于 `add_user_test_point` 的语义定义：`-location` 指定待插入位置的引脚或层次引脚，工具会断开该位置的原有连接，将原驱动端接入 `-cfi`（控制点功能输入），将 `-cfo`（控制点功能输出）接至原负载端，并按 `-connect "{cell_pin source_pin}"` 连接其余控制引脚。同时手册 `p.228` Note 与 `p.229` Tip 证实该命令返回新建测试点实例的对象路径。

逐级追踪 `L338–L362` 插入位置（注意第二、三级插在第一级新增门的旁路输入端，而非主干通路）：

1. **第一级（`L338–L345`）**：在 `tessent_persistent_cell_tck_mux_clock_mux` 的选择输入脚 `${CELL_S}` 插入 OR 门 `u_dft_bist_ck_lp_or`；原选择信号 $S_{\text{orig}}$ 接 `${CELL_OR1}`，`${CELL_OR2}` 暂接 `$vars(bist_mode)`，输出 `${CELL_O}` 驱动 `tck_mux/${CELL_S}`。
2. **第二级（`L347–L353`）**：定位在第一级 OR 门的 **`${CELL_OR2}` 输入脚**（原由 `$vars(bist_mode)` 驱动），插入反相器 `u_dft_bist_ck_lp_inv`；`${CELL_I}` 接 `$vars(bist_mode)`，反相输出 `${CELL_ON}` 驱动 `u_dft_bist_ck_lp_or/${CELL_OR2}`。
3. **第三级（`L355–L362`）**：定位在第二级反相器的 **`${CELL_I}` 输入脚**（原由 `$vars(bist_mode)` 驱动），插入 OR 门 `u_dft_bist_ck_lp_inv_dft_mode`；`${CELL_OR1}` 接 `$vars(bist_mode)`，`${CELL_OR2}` 接 `$vars(scan_mode)`，输出 `${CELL_O}` 驱动 `u_dft_bist_ck_lp_inv/${CELL_I}`。
4. **保护锁定（`L364–L366`）**：为三组新增实例统一设置 `.preserve size_ok`（手册 `p.280` 证实 `preserve` 取 `size_ok` 时允许尺寸调整，但禁止综合优化合并或移除该逻辑结构）。

```mermaid
%%{init: {"themeVariables": {"fontSize": "18px"}, "flowchart": {"useMaxWidth": false, "wrappingWidth": 250, "nodeSpacing": 32, "rankSpacing": 38, "padding": 14}}}%%
flowchart TD
    BIST["vars(bist_mode)"] -->|"CELL_OR1"| OR2["第三级 OR 门<br/>u_dft_bist_ck_lp_inv_dft_mode"]
    SCAN["vars(scan_mode)"] -->|"CELL_OR2"| OR2
    OR2 -->|"CELL_O -> CELL_I"| INV["第二级 INV<br/>u_dft_bist_ck_lp_inv"]
    S_ORIG["原选择信号 S_orig"] -->|"CELL_OR1"| OR1["第一级 OR 门<br/>u_dft_bist_ck_lp_or"]
    INV -->|"CELL_ON -> CELL_OR2"| OR1
    OR1 -->|"CELL_O -> CELL_S (S_new)"| MUX["TCK 时钟多路器<br/>tessent_persistent_cell_tck_mux_clock_mux"]
```

### 2.2 布尔推导、8 行真值表与低功耗意图

由上述门级结构可直接写出各级节点表达式：
- 第三级输出：$Y_{\text{or2}} = \text{bist\_mode} \lor \text{scan\_mode}$
- 第二级反相器输出：$Y_{\text{inv}} = \neg(\text{bist\_mode} \lor \text{scan\_mode})$
- 第一级输出（即最终送到 `tck_mux/${CELL_S}` 的信号 $S_{\text{new}}$）：

$$S_{\text{new}} = S_{\text{orig}} \lor \neg(\text{bist\_mode} \lor \text{scan\_mode})$$

全部 8 种输入组合真值表如下：

| `orig_S` | `bist_mode` | `scan_mode` | `bist_mode \| scan_mode` | `~(bist_mode \| scan_mode)` | `S_new` | 工作模式与控制权归属 |
|:---:|:---:|:---:|:---:|:---:|:---:|---|
| 0 | 0 | 0 | 0 | 1 | **1** | 功能模式：旁路强制拉高至 1 |
| 0 | 0 | 1 | 1 | 0 | **0** | 扫描模式：旁路归零，$S_{\text{new}} = S_{\text{orig}}$ |
| 0 | 1 | 0 | 1 | 0 | **0** | BIST 模式：旁路归零，$S_{\text{new}} = S_{\text{orig}}$ |
| 0 | 1 | 1 | 1 | 0 | **0** | BIST+扫描：旁路归零，$S_{\text{new}} = S_{\text{orig}}$ |
| 1 | 0 | 0 | 0 | 1 | **1** | 功能模式：保持为 1 |
| 1 | 0 | 1 | 1 | 0 | **1** | 扫描模式：$S_{\text{new}} = S_{\text{orig}}$ |
| 1 | 1 | 0 | 1 | 0 | **1** | BIST 模式：$S_{\text{new}} = S_{\text{orig}}$ |
| 1 | 1 | 1 | 1 | 0 | **1** | BIST+扫描：$S_{\text{new}} = S_{\text{orig}}$ |

**低功耗门控意图（工程推断）**：实例名中的 `_lp_` 代表 low power。芯片处于正常功能模式（`bist_mode = 0` 且 `scan_mode = 0`）时，无论原选择器上游状态 $S_{\text{orig}}$ 为何值，电路均将 `tck_mux` 选择端钳位为常数 `1`，从而在功能态屏蔽测试时钟 `TCK` 向后级 BIST/时钟复用网络传播，避免测试时钟翻转带来额外动态功耗（`S=1` 具体切往功能时钟端或静态屏蔽端取决于该 `tck_mux` 模块内部端口映射）。当进入 BIST 或 Scan 测试模式（任一测试信号为 `1`）时，反相器输出恒为 `0`，第一级 OR 门退化为透明通路，控制权完整交还 $S_{\text{orig}}$。

### 2.3 `DFT-007`（工具行为待验证）：L348/L356 CUI 句柄拼引脚与多实例固定 `-name` 风险

对照手册 `p.228–229` 与 `L339` 写法，这段代码存在两处需在 Genus 实机核实的行为风险（对齐总表 `DFT-007`：工具行为待验证）：

1. **`L348` 与 `L356` 未取 `.name`**：`get_db insts ...` 返回的是 Stylus CUI 对象列表，元素带有对象类型前缀（如手册 `p.47`、`p.174`、`p.223` 所示 `inst:<design>/<path>`、`pin:<design>/...`）。`L339` 通过 `[get_db $tckmx_ins .name]/${CELL_S}` 剥离了 `inst:` 前缀；`L348`（`$tckmx_ins/$CELL_OR2`）与 `L356`（`$tckmx_ins/$CELL_I`）则直接拼接对象句柄（形如 `inst:sys_top/.../u_dft_bist_ck_lp_or/OR2`）。目标版本 Genus 的 `add_user_test_point -location` 是否接受带 `inst:` 前缀的拼接路径尚待实机验证，但统一改用 `.name` 更为规范稳妥。
2. **多实例场景下的固定命名与前缀过匹配风险**：三次调用均固定传递 `-name u_dft_bist_ck_lp_or`、`u_dft_bist_ck_lp_inv` 与 `u_dft_bist_ck_lp_inv_dft_mode`。当设计仅含单个 `tck_mux` 时不会重名；但若同层次存在多个 `tessent_persistent_cell_tck_mux_clock_mux`，第二轮循环存在实例重名风险；同时 `L355` 搜索 `.base_name==u_dft_bist_ck_lp_inv*` 还会连带匹配 `u_dft_bist_ck_lp_inv_dft_mode`，在脚本重跑时可能重复插门。

**建议修复写法（仅写入本文档，不修改原脚本）**：利用手册 `p.228–229` 证实的 `add_user_test_point` 返回值在单次循环内接力定位，并用递增序号区分多实例：

```tcl
set tp_idx 0
set tp_insts [list]
foreach tckmx_ins [get_db insts -if .base_name==tessent_persistent_cell_tck_mux_clock_mux] {
    set s_pin [get_db $tckmx_ins .name]/${CELL_S}
    set tp_or [add_user_test_point -cell $vars(dft_or) -location $s_pin \
        -cfi ${CELL_OR1} -cfo ${CELL_O} \
        -connect "$CELL_OR2 $vars(bist_mode)" \
        -name u_dft_bist_ck_lp_or_${tp_idx}]

    set or2_pin [get_db $tp_or .name]/${CELL_OR2}
    set tp_inv [add_user_test_point -cell $vars(dft_inv) -location $or2_pin \
        -cfi ${CELL_I} -cfo ${CELL_ON} \
        -name u_dft_bist_ck_lp_inv_${tp_idx}]

    set inv_in_pin [get_db $tp_inv .name]/${CELL_I}
    set tp_mode [add_user_test_point -cell $vars(dft_or) -location $inv_in_pin \
        -cfi ${CELL_OR1} -cfo ${CELL_O} \
        -connect "$CELL_OR2 $vars(scan_mode)" \
        -name u_dft_bist_ck_lp_inv_dft_mode_${tp_idx}]

    lappend tp_insts $tp_or $tp_inv $tp_mode
    incr tp_idx
}
if {[llength $tp_insts]} {
    set_db $tp_insts .preserve size_ok
}
```

---

## 三、Legacy UI 段与 BIST SDC 生成逐行拆解（L389–L444）

### 3.1 Legacy UI 切换边界与会话风险（L389–L390, L444）

手册 `p.46` 证实：`set_db common_ui false`（`L389`）将交互模式从默认 Stylus common UI 切换至 Legacy UI（支持 RTL Compiler 风格的 `set_attr`、`get_attr`、`find`、`vname` 与 `change_name`），`L444` 再以 `set_attr common_ui true` 切回。整个 `L389–L444` 区间未包在 `catch` 或异常恢复结构中，一旦中间报错退出（如写文件失败或对象属性为空），进程将停留在 Legacy UI，导致后续 `L450` `get_db modules ...` 无法识别或报错。

### 3.2 `CPR @ bist` 生成时钟与两类 `set_clock_groups` 机制（L392–L434）

以下对时序引擎行为的解释（`CPR` 与 `-combinational`）基于标准 STA/SDC 时序分析原理做出**工程推断**（`CPR`、`create_generated_clock -combinational` 与 `set_clock_groups -asynchronous` 在 *Genus Design for Test Guide* 中无专门条目，仅 `p.896–898` 展示过 OPCG `create_generated_clock` 与 `set_clock_groups -logically_exclusive` 用例）。

- **为何在 `u_bist_brc*_clock_buf` 上创建 `-divide_by 1 -combinational` 生成时钟（`L395, L416–L418`）**：
  - `L395` 定位到每个 BIST 时钟缓冲输出引脚 `u_bist_brc*_clock_buf/u_buf8_cell/pins_out/${CELL_O}`，仅在 `[llength [fanout $pin_el]]` 非空时处理（`L398`）。
  - `L416–L418` 写出 `create_generated_clock -name clk_bist_brc_${vars(design,prefix)}_$bist_brc_num -source ... -divide_by 1 -combinational -master_clock $cksrc -add [get_pins ...]`。
  - **工程推断**：`CPR @ bist`（`L393`）指在 BIST 路径上进行时钟路径悲观度消除（Clock Path Pessimism Removal，CPR / CRPR）并剥离 BIST 与功能时钟域。由于多个 BIST BRC 分支复用上游功能时钟树，在 BRC 输出缓冲器上建立以原功能主时钟为 `-master_clock` 的 1 分频组合生成时钟，一方面保留从主时钟源到缓冲器之间公共时钟树的物理同源关系（以便 STA 正确扣除共路径 OCV 悲观度），另一方面为每条 BIST 分支分配独立时钟名，支持后续按异步时钟组隔离。`L392` 注释 `create_clock and read_in syn if prod. test freq >= function freq !!!` 也说明当前做法直接继承功能时钟频率，若量产测试频率高于或等于功能频率，需要另行 `create_clock` 并重新综合。
- **两类 `set_clock_groups -asynchronous` 的作用（`L424`, `L427–L431`）**：
  - **第一类（`L424`）**：`-group [get_clocks clk_bist_brc_${vars(design,prefix)}_*]`，单组形式意在把所有生成的 BIST 时钟整体作为一组，与芯片中其余功能时钟/测试时钟隔离，屏蔽 BIST 控制器域与普通功能寄存器域之间的跨时钟检查。
  - **第二类（`L427–L431`）**：循环为每个序号 `0 .. $bist_brc_num-1` 单独输出一行 `-group [get_clocks clk_bist_brc_${vars(design,prefix)}_${i}]`，使不同 BIST BRC 分支时钟彼此两两异步（`async_to_each_other`），避免互不相关的 BIST 区域之间出现虚假跨时钟域时序违例。

### 3.3 多时钟最小周期选取与 4 处 SDC 缺陷修复（L401–L434）

- **多时钟最小周期选取（`L401–L414`）**：`L401` 通过 `get_attr clocks $pin_el` 收集穿过该缓冲引脚的全部时钟；当 `[llength $ck_on_pin] > 1` 时，`L402–L413` 遍历比较 `get_attr period $ck_el`，保留周期最小（即工作频率最高）的时钟 `min_p_ck` 作为 `-master_clock` 与 `-source` 来源。这能按最严苛的时钟频率约束该 BIST 分支；但若有多条源路径完全不同的功能时钟穿过同一 `brc` 缓冲器，仅取单条最小周期时钟而不为其余分支补 `-add` 生成时钟，会使次高速分支缺少对应的生成时钟定义（工程推断）。
- **4 处确定性 SDC 生成缺陷与精确修复方案**：

| 编号与行号 | 缺陷现象 | 触发后果 | 精确修复方案（仅写入本文档） |
|---|---|---|---|
| 缺陷 1：`L401`、`L414`、`L416` | 未检查 `ck_on_pin` 及时钟 `sources` 是否为空 | 若某缓冲器虽有扇出但未传播任何功能时钟（如常量阻断），`L414` `get_attr base_name` 对空输入报错，或写出空 `-master_clock` | `L401` 后加 `if {![llength $ck_on_pin]} { continue }`；查询 `sources` 后校验非空再写出 |
| 缺陷 2：`L424`、`L427–L431` | 未判断 `$bist_brc_num` 是否为 `0` 或 `1` | `$bist_brc_num == 0` 时循环 0 次，直接写出没有 `-group` 参数的非法 `set_clock_groups`；`$bist_brc_num == 1` 时仅 1 个 `-group` 无法表达组间互斥 | 加守卫 `if {$bist_brc_num > 0}` 包裹第一类、`if {$bist_brc_num > 1}` 包裹第二类 |
| 缺陷 3：`L424`、`L431` | `-name 'clk_bist_...'` 在双引号内带单引号，且两组命名分别用 `${vars(design)}` 与 `${vars(design,prefix)}` 不一致 | 单引号保留为字面字符写入 SDC 引发语法或命名异常 | 去掉单引号，统一使用 `${vars(design,prefix)}` 构造组名 |
| 缺陷 4：`L416` | `-source [vname [get_property [get_clocks $cksrc] sources]]` 输出裸路径字符串（对比 `L418` 用 `[get_pins ...]`） | SDC 中 `-source` 缺少 `[get_ports ...]` / `[get_pins ...]` 包装；若多源时钟返回多个对象更会触发多参数语法错 | 按 `sources` 返回对象类型分类，分别包装为 `[get_ports ...]` 或 `[get_pins ...]`（若为多源取对应主源或封装为列表） |

完整修复生成器参考（Legacy UI 环境下；多 pin 守恒、`NO_CLOCK`/`NO_SOURCE`/`MULTI_SOURCE` 分类及总线方括号安全引用已通过 Mock + ActiveTcl 8.6.13 实测，见 [verify_tcl_fixes.tcl](file:///d:/context-infrastructure/adhoc_jobs/2010/deep_dive/verify_tcl_fixes.tcl) Suite 3；Genus/STA 实机未测；建议置于 `L440–442 change_name` 之后执行）：

```tcl
set bist_brc_fh [open $vars(OUTPUT_dir)/bist_brc.sdc w]
set pins_bist_brc [find / -pin u_bist_brc*_clock_buf/u_buf8_cell/pins_out/${CELL_O}]

# 计数器与跳过记录均在 foreach 外部初始化
set bist_brc_num 0
set eligible_pins 0
set skipped_bist_pins [list]

foreach pin_el $pins_bist_brc {
    if {![llength [fanout $pin_el]]} {
        continue
    }
    incr eligible_pins
    set pin_name [vname $pin_el]
    set ck_on_pin [get_attr clocks $pin_el]
    if {![llength $ck_on_pin]} {
        puts "WARN: no propagated clock on $pin_name; skip (NO_CLOCK)"
        lappend skipped_bist_pins [list $pin_name "" NO_CLOCK]
        continue
    }
    if {[llength $ck_on_pin] > 1} {
        set min_p_ck [lindex $ck_on_pin 0]
        set min_p    [get_attr period $min_p_ck]
        foreach ck_el $ck_on_pin {
            set now_p [get_attr period $ck_el]
            if {$now_p < $min_p} {
                set min_p_ck $ck_el
                set min_p    $now_p
            }
        }
        set ck_on_pin $min_p_ck
    }
    set cksrc [get_attr base_name $ck_on_pin]
    set src_objs [get_property [get_clocks $cksrc] sources]
    set n_src [llength $src_objs]
    if {$n_src == 0} {
        puts "ERROR: clock $cksrc has 0 sources for $pin_name; skip (NO_SOURCE)"
        lappend skipped_bist_pins [list $pin_name $cksrc NO_SOURCE]
        continue
    } elseif {$n_src > 1} {
        # 多源时禁止无依据取 lindex 0，停止写出该条约束并登记待人工按拓扑规则确认
        puts "ERROR: clock $cksrc has $n_src sources ($src_objs) for $pin_name; skip (MULTI_SOURCE)"
        lappend skipped_bist_pins [list $pin_name $cksrc MULTI_SOURCE $src_objs]
        continue
    }

    set src_s [lindex $src_objs 0]
    set src_name [vname $src_s]
    # 使用 [list ...] 进行 Tcl 安全引用，防止 clk[2] 等总线下标触发命令替换（输出 {clk[2]}）
    if {[string match "*/ports_*" $src_s]} {
        set src_cmd [format {[get_ports %s]} [list $src_name]]
    } else {
        set src_cmd [format {[get_pins %s]} [list $src_name]]
    }
    set target_cmd [format {[get_pins %s]} [list $pin_name]]
    set gen_clk [format {clk_bist_brc_%s_%d} $vars(design,prefix) $bist_brc_num]
    puts $bist_brc_fh [format {create_generated_clock -name %s -source %s -divide_by 1 -combinational -master_clock %s -add %s} \
        [list $gen_clk] $src_cmd [list $cksrc] $target_cmd]
    puts $bist_brc_fh ""
    incr bist_brc_num
}

# 数量守恒检查：eligible == generated + skipped
if {$eligible_pins != ($bist_brc_num + [llength $skipped_bist_pins])} {
    close $bist_brc_fh
    error "SDC count conservation failed: eligible=$eligible_pins, generated=$bist_brc_num, skipped=[llength $skipped_bist_pins]"
}

if {$bist_brc_num > 0} {
    puts $bist_brc_fh [format {set_clock_groups -asynchronous -group [get_clocks %s] -name %s} \
        [list "clk_bist_brc_${vars(design,prefix)}_*"] [list "clk_bist_${vars(design,prefix)}_async_to_others"]]
    puts $bist_brc_fh ""
}
if {$bist_brc_num > 1} {
    set grp_parts [list]
    for {set i 0} {$i < $bist_brc_num} {incr i} {
        lappend grp_parts [format {-group [get_clocks %s]} [list "clk_bist_brc_${vars(design,prefix)}_${i}"]]
    }
    puts $bist_brc_fh [format {set_clock_groups -asynchronous %s -name %s} \
        [join $grp_parts " "] [list "clk_bist_${vars(design,prefix)}_async_to_each_other"]]
}
close $bist_brc_fh
```

**生成 SDC 后的对象匹配验收方法（建议在 `change_name` 完成后、STA 签核前执行）**：
1. 检查 `skipped_bist_pins` 列表为空（零 `NO_CLOCK`、`NO_SOURCE`、`MULTI_SOURCE` 跳过项）；
2. 在最终网表（已过 `L440–442 change_name`）上执行 `read_sdc $vars(OUTPUT_dir)/bist_brc.sdc`，确认零 `Error` / `Warning: No pins matched` / `No ports matched`；
3. 执行 `report_clocks clk_bist_brc_*` 核对生成时钟总数等于 `$bist_brc_num`，且每条时钟的 `Master Clock`、`Source` 与 `Target Pin` 均非空。

### 3.4 `check_design -und` 与 `change_name` 命名清洗意图（L437–L443）

- **`check_design -und > undr.chk_d`（`L437`）**：`-und` 为 `-undriven` 的命令缩写。手册 `p.74` 与 `p.174` 明确指出：`check_dft_rules` 不会检查数据端或端口上的未驱动与多驱动问题，必须依赖 `check_design -undriven` 排查未驱动的组合/时序/层次引脚与浮空端口，防止 X 源留存至签核网表。在完成所有断链、删单元与 test point 插入后执行该检查，构成阶段 E/F 之间的净空验收。
- **`change_name` 三步清洗（`L439–L443`）**：虽未收录于 DFT 手册，按后端签核流程（工程推断）解读：
  - `L440` `change_name -verilog -system_verilog` 消除非标准 Verilog/SV 字符（如转义空格或非法前缀），确保网表兼容后端 P&R、STA、LEC 与仿真器；
  - `L441–L442` 将线网与实例名中的 `[`、`]` 替换为 `_`，防止综合过程中生成的向量或总线衍生实例名在后端 Tcl 脚本（SDC、UPF、DEF 交互指令）中触发 `[...]` 命令置换歧义；
  - `L439`、`L443` 前后临时关闭并恢复 `ui_respects_preserve`（`p.962`），确保带有 `preserve` 标记的对象（如刚锁定的 test point 与 fixed segment）也能同步改名；
  - **执行顺序耦合风险（工程推断）**：`bist_brc.sdc` 在 `L394–L434` 已经写出到磁盘，随后 `L440–L442` 才对实例和线网执行 `change_name`。若任意 BIST 时钟缓冲路径或时钟源引脚名中含 `[ ]` 或 Verilog 需转义的字符，改名后 `bist_brc.sdc` 内记录的旧引脚名将与最终输出网表失配。

---

## 四、阶段 G 后端交接资产与时钟保护恢复（L448–L511）

### 4.1 后端交接资产清单与脚本风险

阶段 G 共生成 5 份交接报告或脚本，注意路径键名分裂：`L394` 使用 `$vars(OUTPUT_dir)`（全大写 `OUTPUT`），阶段 G（`L448`、`L464–L467`、`L471`）全部使用 `$vars(output_dir)`（全小写 `output`），上游配置必须同时初始化这两个键。

| 产物文件 | 行号 | 生成方式与数据来源 | 后端/签核用途与缺陷风险 |
|---|---|---|---|
| `keep_boundary.tcl` | `L448–L461` | 筛选 `.boundary_opto==false \|\| .boundary_opto==strict_no` 的 `modules`，取 `.hinst.name` | 告知后端 P&R 工具在物理优化阶段继续维持这些子模块的边界隔离（手册 `p.833–834`、`p.1039–1040`、`p.1042` 证实 `boundary_opto false` 用于阻止综合工具对 SmartScan/JTAG 等 DFT 模块做跨边界优化；`strict_no` 在 DFT 手册无记录，推断为更严格的边界保护属性）。**风险**：`L454–L456` 要求 `[llength $hins] == 1`，若同一受保护 `module` 在设计中存在多个实例（或零实例），脚本打印 `Error` 并调用 `suspend` 挂起，批处理综合直接卡死；应遍历 `.hinsts` 逐行写出。 |
| `report_area_after_chain.gz`、`report_qor_after_chain.gz` | `L464–L465` | `report_area` / `report_qor` 重定向压缩输出 | 归档最终扫描链连接与清理完成后的面积与时序 QoR 基准（通用综合命令，DFT 手册未收录）。 |
| `rpt_dft_dont_scan_after_chain` | `L466–L467` | 先 `>` 写 `report_scan_registers -dont_scan`，再 `>>` 追加 `-fail_tdrc` | 手册 `p.183–185` 证实：`-dont_scan` 列出所有标有 preserved 或 dont-scan 的寄存器，`-fail_tdrc` 列出未通过 TDRC 检查的寄存器（含违例类型与 ID）及失败的 abstract segment。将两类未上链寄存器汇总归档，便于后端与 DFT 核对最终覆盖率边界。 |
| `mem_ck.tcl` | `L471–L478` | 筛选 `.is_sequential && .is_memory` 的实例（与 `L280` `memlist.txt` 口径一致），提取 `.is_clock && .direction==in` 的引脚 `.name` | 向后端提供全部 Memory 的时钟输入引脚列表，供 CTS 时钟树综合设置 sink/stop pin 或供 BIST/STA 时序脚本批量引用（工程推断）。 |

### 4.2 `L116` 与 `L502`/`L510` 匹配语义差异导致保护恢复落空分析

脚本在阶段 B 开头解除 18 类时钟模块保护，而在阶段 G 末尾试图恢复，但两端采用了截然不同的 `get_db` 写法：

- **阶段 B 解锁（`L115–L117`）**：

```tcl
115: foreach module $clock_cell_module {
116:     set_db [get_db modules $module] .dont_touch false
117: }
```

- **阶段 G 恢复（`L501–L511`）**：

```tcl
501: foreach module $clock_cell_module {
502:     set_db [get_db modules -if .name==$module] .preserve size_ok
503: }
504: set_db [get_db insts -if .base_name==u_buf_cell] .preserve size_ok
505: set clock_cell_module {
506:     clock_delay*
507:     dx_inv_chain*
508: }
509: foreach module $clock_cell_module {
510:     set_db [get_db modules -if .name==$module] .dont_touch true
511: }
```

**核心差异推演（基于手册与脚本交叉核对，明确标注：未在 Genus 实测）**：

1. **Stylus CUI 对象 `.name` 与 `.base_name` 的分层差异**：
   - 手册 `p.47`、`p.144–145` 与 `p.501–502` 展示 Stylus CUI 的统一命名模型：`base_name` 是剥除父级前缀后的局部短名（如 `se`、`DFT_test_clock_DomainDiv2`），而 `name` 包含所属 `design` 或父层次前缀（如 `test/OPCG_CLK/DFT_test_clock_DomainDiv2`）。
   - 本脚本在阶段 A `L18` 获取 OCC 模块名时同样使用 `[get_db $occ_ins .module.base_name]` 而非 `.name`；同时手册 `p.270`、`p.280`、`p.1040`、`p.1042` 示范操作模块属性时，均采用位置参数写法 `[get_db modules <module_name>]`，与本脚本阶段 B `L116` 一致。
2. **`get_db modules $module` vs `get_db modules -if .name==$module` 的匹配结果分歧**：
   - `L116` 使用位置参数 `get_db modules $module`，按 Stylus CUI 查询规则（推断）会匹配模块的短名（`.base_name`），因此 `$clock_cell_module` 中的 `clock_gate*`、`clock_delay*`、`dx_inv_chain*` 等无前缀模式可以命中目标模块并将其 `.dont_touch` 设为 `false`。
   - `L502` 与 `L510` 改用条件表达式 `-if .name==$module`，强行按 `.name` 全名比对。在包含顶层 design 前缀的命名空间中（如 `<design>/clock_gate_xxx`，`module` 对象实际 `.name` 前缀形式需在实机以 `get_db [get_db modules] .name` 确认），所有模式串均未带 `*/` 前缀，导致 `[get_db modules -if .name==$module]` 返回空列表。
3. **连锁后果与非对称保护问题**：
   - 若匹配返回为空，阶段 G 对 18 类时钟模块设置的 `.preserve size_ok`（`L502`）以及对 `clock_delay*`/`dx_inv_chain*` 设置的 `.dont_touch true`（`L510`）将**全部落空**（仅 `L504` 按 `.base_name==u_buf_cell` 查询实例的设置能够生效）。在阶段 B 已打开 `.dont_touch false` 的前提下，这些时钟门控、时钟切换与手搭延迟链模块在后续增量优化或后端读入时失去保护，可能遭遇逻辑吞并、拆解或时序结构破坏。
   - 即便修正了匹配逻辑，恢复力度与阶段 B 解锁前也不对称：阶段 B 将 18 类模块的 `.dont_touch` 全部设为 `false`（`L116`），阶段 G 却仅对 `clock_delay*` 与 `dx_inv_chain*` 恢复 `.dont_touch true`，其余 16 类模块（如 `clock_gate*`、`clock_switch*`、`clock_mux*`）仅恢复 `.preserve size_ok`（`L502`），需与后端确认该级别是否满足 CTS 与架构锁定要求。

**修复写法（仅写入本文档，不修改原脚本）**：保持与 `L116` 一致的位置匹配，或显式针对 `.base_name` 过滤：

```tcl
foreach module $clock_cell_module {
    set mod_objs [get_db modules -if .base_name==$module]
    if {[llength $mod_objs]} {
        set_db $mod_objs .preserve size_ok
    }
}
```
