# Tessent MemoryBIST 低功耗实现方案：从分岛到制造批次

**先确定哪些宏在目标电源状态下能测，再限制单个 Controller 内的并测负载，最后按共享供电轨安排制造 `TestStep`。** 优先错开完整 Controller 的启动批次，保留覆盖所需的宏访问频率。若一个内部 `Step` 已超限，回到插入分组；若一颗宏独测仍超限，先查宏功耗、供电和覆盖要求，继续拆批解决不了。

依据：[Siemens EDA *Tessent™ MemoryBIST User’s Manual for Use With Tessent Shell*](../../adhoc_jobs/userguide/tshell_mbist_user.pda)，Software Version 2023.1，Document Revision 28，894 页。下文 `p.` 均为 PDF 物理页。机制分析为 L1，已逐字核对的命令、属性和示例片段限于原上下文可作 L2 参考；没有跨文件工程模板或实机验证，不标 L3/L4。

**三条决定性依据：** 电源岛和物理聚类决定 Controller 边界，必须用生成物核对成员；SCR10 的 `max_power_per_step` 只按宏读写平均系数限制控制器内部的 memory group；跨 Controller 并发由 `TestStep` 和 clock group 决定，本版手册未记录按共享轨自动合计。**什么会改变建议：** 同版参考或实机证明存在跨 Controller/轨/峰值限额，生成物成员与假设不同，或共享轨、压降、时间约束推翻候选批次。**尚缺：** 宏功耗与 PVT、UPF/PDN 与轨预算、时钟/ATE 能力、实际生成物以及功耗/IR-drop 波形；放行前都必须补齐。

## 0. 一页决策表

| 症状 | 先查什么 | 可采用的动作 | 容易走错的方向 |
|---|---|---|---|
| 某个域在测试模式下访问不到 | UPF/CPF 的岛归属、供电状态、隔离、测试时钟、PMU 唤醒 | 先修通测试通路，再谈并发 | 把 `report_memory_instances` 的 island 结果当成电源意图已经正确 |
| 单 Controller 内部某步估算超限 | 该 Step 的宏成员、`MilliWattsPerMegaHertz` 来源、频率 | 回插入阶段拆 memory group，或校准系数 | 继续拆制造 `TestStep`，它不改变单宏激活功耗 |
| 多个 Controller 同批时某条轨超限 | 同批成员、共享轨、背景负载 | 按轨把完整 Controller 分批，优先错开重负载 | 只调 `max_power_per_step`；它按 SCR10 只约束控制器内部 memory group，本手册未记录跨 Controller 合计入口 |
| 单颗宏独测仍超限 | 宏 datasheet、PVT、测试频率、操作集 | 核准系数，调整操作集或端口并发，加固局部供电；最后才降频 | 用 `preserve_bist_inputs` 硬拆，或把阈值当实际功耗上限 |
| 平均功耗合格但局部压降失败 | 实际 pattern 的并发窗口、瞬态电流、PDN | 用门级功耗与动态 IR-drop 重排，必要时改供电 | 用读写平均值替代瞬态签核 |
| 保持或修复阶段行为不对 | PSRT 算法/分组、BISR 链、PMU 握手、TP 阶段供电 | 按 PSRT/BISR 自己的时间线重排 | 把普通批次或普通 reset 规则直接套过去 |

## 1. 先把“低功耗”拆成三个问题

同一个词在项目里常指三件不同的事，最优动作不同，甚至会冲突。

| 问题 | 典型症状 | 手册能提供什么 | 手册不覆盖什么 |
|---|---|---|---|
| 测试并发功耗与 IR-drop | 多个 Controller 同时跑，局部电源轨塌陷；功能逻辑和时钟树仍在翻转 | 按 memory 读写均值估算的单步预算、TestStep 并发控制、PSRT controller group | Controller 自身、时钟树、功能逻辑、封装与 PDN；瞬态电流峰值与动态 IR-drop |
| 低功耗结构的可测性 | 多电源域、power gating、retention、isolation、level shifter 在测试模式下行为不对 | UPF/CPF 分岛、每域 BISR chain、PMU 握手、IclPorts 静态控制 | isolation/level shifter/retention 的自动验证；断电与唤醒序列 |
| 修复与上电功耗及超时 | 多域上电时重复加载 BISR；超时或断链误放行；fuse 编程电压切换 | 按域使能 BISR、只清所选链、修复时间上下界、Done/Go 与超时检测、post-repair 分 clock group 断电 | 上电浪涌、PMU 系统超时裕量、跨域异步接口的 STA 约束 |

先确认要解决哪一类。为了降低并发平均功耗而减少并发度，会增加测试时间；为了加速上电修复而细分 power domain，会增加 BISR chain、寄存器和布线。三类目标要分别建表，不能共用一套“低功耗”结论。

## 2. 插入前：从电源意图到 Controller 成员

### 2.1 五个阶段与可见产物

普通 MBIST 插入可以先按五段理解：加载设计与库、声明测试需求和时钟、设置全局/逐宏策略、DRC 后生成 `DftSpecification`、核对并处理。

| 阶段 | 手册入口 | 关键产物或风险 |
|---|---|---|
| 加载 | `read_core_descriptions`、`read_verilog`、`set_current_design`，按项目加载 `read_upf`/`read_cpf`、`read_def`（p.35–39、66–67、74、185） | 宏清单、库类型、TCD；UPF 未加载时 `power_domain_island` 可能为空，空白不能解释成单岛 |
| 声明需求与时钟 | `set_dft_specification_requirements -memory_test on`、`set_design_level`、`add_clocks ... -label`（p.40、43–44、68–69） | 时钟 label 会成为生成后 Controller 的 `clock_domain_label`；时钟不可控要先清 DRC |
| 策略 | `report_config_syntax DefaultsSpecification/DftSpecification/MemoryBist`、`read_config_data`、`set_memory_instance_options`（p.42–43、69–75） | 区分内置默认、项目覆盖和实际生效值；标记 `auto` 系数来源 |
| DRC 与生成 | `check_design_rules`、`create_dft_specification`（p.44、74、93） | DRC 是硬门；生成只建立规格，不产生 MBIST RTL（p.94） |
| 核对与落地 | `report_memory_instances`、`report_config_data`、`-replace`、`process_dft_specification -validate_only`、`process_dft_specification`（p.95–102） | 旧规格不会随输入自动更新；重生成与手改保留要分开验证 |

### 2.2 电源域、岛和修复域不是同一个概念

MemoryBIST 只测同一 power domain 或同一 power-domain island 内的 memory。一个 power domain 位于另一个 power domain 内时会形成 island，工具在每个 island 内分别分配 Controller，目的是避免 BIST 信号跨域（p.67）。UPF/CPF 决定 `power_domain_island`，手册明确说不能修改或偏离文件中的信息（p.75）。修复侧另有一套 `bisr_power_domain_name`/PDG，可以来自 UPF/CPF，也可以手工设置（p.185）；它决定 BISR 链和修复域组，不等同于 BIST 的 island。

CCR3 把 Controller 的兼容条件写得更完整：physical region、clock domain、power domain、memory cluster 必须一致（p.91）。CCR4 还允许用 `partitioning_group` 标签把 macro 分到不同 Controller（p.91–92）。这些条件加上物理聚类，意味着“同岛同钟”仍不保证同 Controller。

### 2.3 用全路径把两份报告接起来

普通 MBIST 插入后核对分组时，用完整实例路径把 `report_memory_instances` 的 `power_domain_island` 与 `DftSpecification` 中的 `Controller → Step → MemoryInterface/instance_name` 对上。手册的物理聚类示例中，同岛同钟的两颗宏在重建规格后分属不同 Controller，原规格没有随输入变化自动更新。

p.98–101 的例子值得当场复核：`mem1`、`mem2` 同属 `pd_A_1`，原在 `c1/clka`。给 `mem1` 设置 `-physical_cluster_override MyCluster` 后，`report_memory_instances` 先变，旧 `DftSpecification` 仍原样；`create_dft_specification -replace` 后 `c1` 只含 `mem1`，`c2` 含 `mem2` 到 `mem6`。此时 `c2` 的 `MemoryInterface(m1)` 指向 `mem2`。因此不能按短 ID 连接两份报告，也不能用 `-limit 2` 的岛样本外推到全部宏。

### 2.4 生成与重生成的风险

`create_dft_specification` 把当时的分组结果冻结在内存中的 `DftSpecification`。之后修改 setup 数据，旧规格不会自动更新；需要重新 DRC 并 `-replace`（p.98）。手改规格后，`process_dft_specification -validate_only` 至少会检查路径拼写和“把不兼容宏放进同一 Step”一类错误（p.101），但手册没有说明它是否重跑 SCR10 功耗求和，也没有说明 `-replace` 是否保留手改内容。这两个问题只能靠实机对照，不能写成手册保证。

Shared Bus 是另一条分支：生成物里可能只有 `Controller → MemoryCluster`，没有普通 `Step/MemoryInterface`；成员和 step 要用 `report_memory_cluster_configuration` 查（p.350–354）。cluster 的成员、访问级和逻辑/物理映射不能直接套普通接口层级。

## 3. Controller 内部：`max_power_per_step` 到底限制什么

Tessent MemoryBIST v2023.1 的 SCR10 用 `max_power_per_step` 限制可在单个控制器内部步骤并测的 memory group，估算采用 `MilliWattsPerMegaHertz` 读写平均系数乘以时钟域频率，不含控制器自身和周边功能逻辑。本版手册未说明该属性会自动汇总跨控制器的并发功耗、按供电轨限额或检查瞬态峰值。

### 3.1 估算口径

SCR10 要求 memory group 的划分不超过 `max_power_per_step` 和 `max_memories_per_step`（p.92）。功耗只按 memory 的 `MilliWattsPerMegaHertz` 乘以 clock domain 频率估算，明确不含 controller 本身和 surrounding functional logic；大时钟域下被排除的功能逻辑可能显著，手册把处置写成“可能需要关闭功能逻辑”（p.92–93）。

`MilliWattsPerMegaHertz` 是 Core/Memory 的逐宏属性，表示读写平均功耗；默认 `auto` 用 `b * (0.0004 + c * 0.00008)` 估算，其中 `b` 是每字位数，`c` 是列数或列复用选项（p.453）。`memlibCertify` 不校验该系数（p.884），所以这个数字的可信度取决于项目自己填的库数据，不取决于工具认证。

默认值要按本机版本核对：`max_power_per_step` 内置默认 500 mW，`max_memories_per_step` 默认 unlimited，p.43 的 250 mW 是公司策略示例，不是默认值（p.42–43）。`DefaultsSpecification` 作用于所有 controller 和所有 memory（p.69）；本手册没有给出逐 controller 或逐轨覆盖 `max_power_per_step` 的语法。

### 3.2 它不是什么

| 它是什么 | 它不是什么 |
|---|---|
| 单个 controller 单个内部 step 内 memory group 的估算平均功耗 | 芯片电源轨的总预算 |
| memory 读写平均功耗乘以 clock domain 频率 | 瞬态峰值、di/dt、IR-drop |
| 用于拆 memory group 的静态约束 | controller、时钟树、功能逻辑、IO 的功耗 |
| 一个可配置的分组阈值 | PVT、读写模式、地址翻转率的精确模型 |
| 按 library 系数乘频率得到的估算值 | 经过 `memlibCertify` 验证的系数 |

最强反例是 p.66：两段都把 `power consumption` 列为把 memory 分配到不同 Controller 的考虑因素。这个事实必须保留，不能断言功耗完全不影响 Controller 分配；但正式 CCR1–CCR4 没有列独立的 Controller 功耗阈值，手册也没有给出跨 Controller 求和、按轨限额或告警的配置和产物。更稳妥的写法是：可核的规则是 SCR10 的局部 group 约束；p.66 可能表示功耗会通过分组间接影响 Controller，也可能存在未展开的启发式，现有文本不足以二选一。

全书检索只能说明“本版手册未记录”，不能断言“产品不支持”。`max_power_per_step` 只在 p.42、43、92 出现；`budget` 只在 p.23 的能力概述句出现；`power-aware`、`peak`、`instantaneous`、`IR-drop`、`di/dt`、`rail` 在可检索文本中没有命中；也没有 `report_*power` 命令。检索范围是文本层，图、同版 Shell Reference 和后续版本不在其中。

### 3.3 单宏超限怎么办

如果单颗 macro 在目标频率下的估算值已经超过 `max_power_per_step`，SCR10 的拆组解决不了，因为它拆的是同一步并测的 memory group，不能降低单颗 memory 激活期间的功耗。有效动作按顺序是：核准供应商 datasheet 的读写平均系数和 PVT，排除 `auto` 高估；在覆盖率允许下调整操作集或端口并发；加固局部供电轨；最后才考虑降频。降频只降低周期平均动态功耗，动态总能量近似不变、漏电能量随测试时长增加，单次有效时钟沿内的瞬态电流尖峰也未必等比下降，还会损失 system cycle speed 下的 AC 参数故障覆盖（p.771–772）。

## 4. 跨 Controller：把并发落到制造 Pattern

### 4.1 两层“step”不要混

普通 MBIST 中，同一 `TestStep` 所列的多个 Controller 并发执行，不同 `TestStep` 顺序执行；要错开启动，应调整每步成员。`split_patterns_file` 用于在已有步骤边界切文件，不能据此认定同一步内的并发已拆开。

这里有三层结构：Controller 内部的 `Step` 是 SCR10/SCR11 的分组单位；Patterns 的 `TestStep` 可以列多个 Controller 并发（p.122）；一个 `Patterns` 或输出文件又可以包含多个顺序 `TestStep`。`split_patterns_file` 位于 `TestStep` 或 `ProcedureStep` 边界，只把现有步骤切成独立文件，为 VDD bumping 或 PMU 事件留位置（p.119、244、247）。它不会按 Controller 拆散同一个 `TestStep`。

### 4.2 普通制造与修复流程的默认组织不同

普通顶层制造 pattern 由异步 ATE 时钟源数量组织，`max_async_clock_sources` 默认 `unlimited`，手册描述的结果是把所有 memory BIST Controller 放进单一 pattern 并行，且可属于不同异步频率组（p.118–119）。这既是“默认不按功耗拆”的风险证据，也是项目必须显式重排的原因。

含修复的制造流程是另一套上下文。Pre-Repair 阶段因为许多 tester 一次只能产生一个基准周期及其整数倍，手册默认按每个 clock group 生成独立的 `Patterns` 或 `MemoryBist` wrapper 和文件（p.241）。p.245–246 的常规 Post-Repair 又让每个 clock group 的 pattern 自包含，允许组间断电。两段默认规则各自成立，但手册没有给出它们之间的映射、覆盖关系或优先级。评审时不能从“用了哪个流程”直接推断实际并发，必须看生成的 `PatternsSpecification`、`ClockPeriods` 和实际启动窗口。

### 4.3 文件数、wrapper 数和仿真进程数都不等于并发

一个文件可以包含多个顺序 `TestStep`；一个 `TestStep` 可以列多个并发 Controller；仿真 testbench 的并行启动也不代表同一芯片上的执行并发。判断实际并发要看 `Patterns/TestStep/MemoryBist/Controller` 的成员、`ClockPeriods`、controller 的 start/done、宏端口读写窗口和 ATE 供钟。若只改文件切分，前后成员集合应当仍然可比；若成员变了，才是排程改变。

## 5. 低功耗结构的可测性

### 5.1 三个容易串用的属性

`DisableDuringScan` 门控的是 scan/logic test 的功能输入，`SafeValue` 只在 `memlibc` 认证时生效；两者都不能保证 MBIST 期间宏已唤醒。`IclPorts` 可经 IJTAG TDR 在测试前设置静态模式，实际供电、唤醒等待、隔离和时钟仍需按宏规格与项目时序验证。

- `DisableDuringScan: auto` 对 `ReadEnable`、`GroupWriteEnable` 和 `InterfaceReset` 解析为 `off`；`WriteEnable`、`User0`–`User23` 默认 `on`。`memory_bypass_en=0` 时只门控 Shift，Capture 放行，让 scan pattern 可以作用到端口（p.465–468）。这条规则属于 scan/logic test，不是 MBIST 的读写行为。
- `SafeValue` 是 `Function:None` 输入的假定电平，只在 `memlibCertify` 流程生效；工具不会为它增加硬件钳位（p.470–471）。把认证用的 `SafeValue` 当成芯片测试期间的硬件驱动，会得到错误结论。
- `IclPorts` 可以在 `create_dft_specification` 时配置 TDR，经 `ProcedureStep` 的 `iProc` 在测试前给 read/write margin、power mode 等静态控制（p.508–509）。它控制的是测试前静态配置，不是测试期间的动态低功耗管理，也不能替代宏的唤醒等待。
- `User0`–`User23` 可以按极性提供 MBIST 静态值，也可以由 `OperationSet` 驱动；名称本身不保证恒值（p.468–470）。

### 5.2 手册不覆盖的跨域结构

power gating、isolation、level shifter 在 MemoryBIST 手册里没有专门章节。手册只保证 Controller 不跨 power-domain island，从而减少 BIST 信号跨域；BISR 控制信号仍可能跨域。未选中域的 X 传播、隔离方向、level shifter 的电压组合、PMU 在部分域未上电时的握手，必须用 UPF-aware 仿真验证。

工程检查顺序可以这样排：先确认每个域的电源开关在测试模式下是否强制打开；再确认未选中域的 isolation clamp 是否给出确定值；再确认跨域 BISR 控制信号的 level shifter 方向；最后确认 PMU 的 enable/busy/done 握手在部分域未上电时不会死锁。手册在 p.213 要求多域设计至少连接 `enable_from_pmu_connection`，并建议连接 `busy_to_pmu_connection` 和 `done_to_pmu_connection`；p.230–231 又说明 `PwrDomGrpEn` 和 `resetN` 的关系在 STA 中是 false path，必须用功能仿真确认。

### 5.3 关闭功能逻辑时的冲突

手册建议大时钟域测试时关闭无关功能逻辑（p.93），但关闭动作不在 MemoryBIST 手册里。常见冲突是：测试时钟和周边功能簇共用上游 gate，为了停周边把该 gate 关掉，即使下游 MBIST gate enable 已置位，Controller 和宏也收不到测试时钟。正确做法是只冻结功能请求、关闭不依赖的功能支路，保留测试源、BIST/控制/观测、IJTAG 和修复返回通路所需的时钟。若时钟拓扑没有独立可控支路，需要调整时钟选择，或接受更高的背景功耗并重算预算。

## 6. 保持测试与修复：不能照搬普通批次

启用 `parallel_retention_group` 时，PSRT 在每个子阶段内按标签首次出现的顺序逐组运行，组内并行；未分组时每个子阶段仍让所有入选 Controller 并行。三个子阶段之间共两次静态暂停。分域 BISR 要按本次使能的修复链核对加载结果，全局成功须本次 `BisrDone=1 && BisrGo=1`；断链计数超时也会完成，但返回 `Done=1/Go=0`。

### 6.1 PSRT

PSRT 只支持五种库算法：`SMarch`、`SMarchCHKB`、`SMarchCHKBci`、`SMarchCHKBcil`、`SMarchCHKBvcd`（p.777）。手册建议先跑 `HWDefault` 或 `RunTimeProg` 的常规 BIST 保覆盖，再跑专门针对 cell retention 的 PSRT；多端口 memory 只启用 1R+1W 或 1RW，避免重复暂停徒增测试时间。未使用 controller grouping 时，手册的步骤 1/3/5 都是 “Enable all controllers in parallel”，每个子阶段让全部入选 Controller 并行（p.778）；分组是可选分支，不是 PSRT 的默认行为。

PSRT 把 retention 测试拆成 `start_to_pause`、`pause_to_pause`、`pause_to_end` 三个子阶段，所有 controller 完成当前子阶段后才进入下一次 pause（p.778–779）。自动形式用 `parallel_retention_time` 生成三相和两次暂停；使用它时不应再指定 `retention_test_phase`（p.783）。手动等价形式是三个 `TestStep` 加两段 `ProcedureStep` 的 `wait_time`，在依赖上一段存储状态时用 `preserve_bist_inputs`（p.780、p.81）。

`parallel_retention_group` 是用户标签，同号归同组，组序按标签首次出现的顺序，不是按组号数值排序（p.782–784）。p.783 的例子在一个 `TestStep` 中列 A:1、B:1、C:2、D:2，每个子阶段执行 `(A∥B) → (C∥D)`，完成最后一组才暂停或结束。这是“一个 TestStep 内仍有组间顺序”的直接反例，不能按 Controller 数量、wrapper 数或文件数推断实际并发。

PSRT 测的是 memory cell 在两次访问之间的电荷保持能力，不是 SRAM 的低功耗 retention 引脚。它不会自动把 memory 切到 sleep/retention 模式，也不验证 retention 电源开关。它降低的是读写子阶段中 controller 的并发活动；pause 本身不执行相应读写子阶段，暂停期间的实际功耗构成取决于时钟、供电、背景活动和跨域电路，须按波形确认（本版手册未给出占比，Pending Evidence）。

### 6.2 BISR 分域与 PMU 判据

默认所有可修复 memory 在同一个 power domain、共用一条 BISR chain；多电源域需要多条 chain（p.185）。上电时 BISR chain 内容未知，必须清零或加载修复信息；多组设计中，只有本次使能的链被清零，其余已上电域保持原修复状态（p.209、p.212）。每组有一个 `PowerDomainGroupEnable_<pdg_label>` 输入，p.230 的 3-bit `PwrDomGrpEn` 只是三个分组的示例，实际位宽等于项目分组数。

全局成功判据是 `BisrDone=1 && BisrGo=1`；`BisrGo` 只有在 `BisrDone=1` 时才有效（p.213、p.232）。断链或计数超时同样会拉高 `BisrDone`，但 `BisrGo=0`（p.233）。因此 PMU 不能用触发前遗留的高电平授权访问，也不能只看组级 Done；必须把本次事务的全局 Done/Go 一起判。

手册内部有一处属性引用冲突：p.213 把全局 `BisrDone` 指向 `AdvancedOptions/bisr_done_connection`，组级输出是 `done_to_pmu_connection`；p.230 却把 `PDGDone_Gx` 写成 `AdvancedOptions/bisr_done_connection`。评审时应优先按 p.213 建候选核查表，再回查同版 Shell Reference、生成 RTL/网表和实际波形，不应按 p.230 直接把全局 Done 接成组 Done。

修复时间不是单一固定值。p.232–233 给出：

```text
Trepair_min = Tclk × bisrChainLength
Trepair_max = Trepair_min + readDuration × Tclk × numberFuses
```

多域时 `bisrChainLength` 取本次使能的所有组链长之和，不是最长一链。正常完成按 `Trepair_max` 加初始化和跨域传播裕量核算；若要等控制器自己报告断链，还要覆盖最大计数窗口。手册默认把最大计数设为最长计算链长的 4 倍，可用 DftSpecification 的 `max_bisr_chain_length` 修改，所有 PDG 共用同一最大计数（p.233）。故障等待还要计入前组已完成的时间和实现开销。不能把 `Trepair_min` 或 p.214 的 1 ms 示例直接当 PMU 超时。

### 6.3 制造阶段的供电与复位边界

| 阶段 | 供电、状态与初始 TAP reset | 依据 |
|---|---|---|
| TP0 / TP1.n | 标准示例先初始化、查链，再做 Pre-Repair；TP1 各组保态到 Repair 结束，Pre-Repair 使用 `exclude_initial_ireset_from_patterns: on` | p.239–242，图 5-38 |
| TP1 → TP2 | 连续主供电、保持 BIRA/BISR，文件间输入稳定；切 fuse 编程电压不等于 DUT 断电 | p.242–247 |
| 常规烧后 TP3.n | 每个 clock group 自包含，开头从已烧 fuse 重载再测，组间可断电 | p.245–246，图 5-43 |
| 烧前验证 TP3.n | 先 BIRA→BISR，省略 `power_up_emulation`，验证后才烧录；期间必须不断电且抑制初始 TAP reset | p.247–248，图 5-44 |

两个“抑制初始 TAP reset”的引用对象不同：Pre-Repair 的 p.241 属性用于连续跑多个 clock group 并保留全部 controller 状态；烧前验证变体的 p.247 属性用于依赖尚未烧录的易失 BISR 内容。常规烧后 TP3 是自包含重载，不能把烧前变体的条件套过去。

## 7. 用同一组假设实例走一遍

下面是一组合成输入，用来演示“从宏追到批次、再按轨复算”的方法，不是 Tessent 输出，也不代表任何实际设计。

| Controller | island | rail | clock | 宏数与系数 | 估算最重 step | 时长 |
|---|---|---|---:|---|---:|---:|
| A | PD_A | r1 | 500 MHz | 4 × 0.09 mW/MHz | 4×45 = 180 mW | 10 ms |
| B | PD_B | r1 | 400 MHz | 4 × 0.10 mW/MHz | 4×40 = 160 mW | 9 ms |
| C | PD_C | r2 | 500 MHz | 2 × 0.09 mW/MHz | 2×45 = 90 mW | 6 ms |
| D | PD_D | r2 | 500 MHz | 2 × 0.07 mW/MHz | 2×35 = 70 mW | 5 ms |

`max_power_per_step = 200 mW`（示例值），四个 Controller 的单步估算都不超过。轨预算与背景为 r1 300/50 mW、r2 160/40 mW，芯片总预算 600 mW。每批只计一次各轨背景；批内并发，批间串行；批时长取批内最长。

在这组假设输入和固定背景下，普通 MBIST 的 `AD → BC` 用时 19 ms，全串行为 30 ms；全并行虽只需 10 ms，却同时超过两条供电轨预算。单宏 X 估算 260 mW，独测加背景也超过所在轨的 300 mW 预算，单靠重排无解。

| 方案 | r1 含背景，限 300 | r2 含背景，限 160 | 芯片合计，限 600 | 普通测试净时间 |
|---|---:|---:|---:|---:|
| ABCD | 390 | 200 | 590 | 10 ms，双轨超限 |
| AD → BC | 230 / 210 | 110 / 130 | 340 / 340 | 10 + 9 = 19 ms |
| AC → BD | 230 / 210 | 130 / 110 | 360 / 320 | 10 + 9 = 19 ms |
| A → B → C → D | 230 / 210 / 50 / 50 | 40 / 40 / 130 / 110 | 270 / 250 / 180 / 160 | 30 ms |

表中的 19 ms 是模型净时间，不含配置、切换、唤醒和向量装载；若工具做不到按轨混批，它只是理论下界，不能当 ATE 承诺。

四个内部估算 180、160、90、70 mW 都不超过 200 mW，A/B 共 r1，C/D 共 r2，因此 A+B 不能同批，C+D 也不能同批。A、B 至少耗去 10+9 ms，两种跨轨配对都达到此下界，最差轨余量同为 30 mW。全部 75 种有序排程中 52 种满足预算，最短 19 ms 有 4 种批序，对应 `{AD, BC}` 与 `{AC, BD}` 两种配对及各自逆序；以 `AD → BC` 示意即可，不称唯一最优。

### 7.1 贯穿追踪表

项目里建议每颗宏一行，把工具原字段、人工派生和项目输入分开标注。

| 列或连接键 | 工具原字段或手册产物 | 项目提供或人工派生 |
|---|---|---|
| 宏、岛 | `report_memory_instances` 完整路径和 `power_domain_island`（p.67–68、99–100） | 核 UPF/CPF、嵌套岛、选中/排除清单 |
| rail、区域、预算、背景 | 所查示例未给 | PDN/物理映射、分窗预算与背景；人工把不同岛汇入共享轨，核宏内外时钟功耗边界 |
| 系数、时钟 | `Core/Memory/MilliWattsPerMegaHertz`、`clock_domain_label`、`ClockPeriods`（p.69、99、122、453） | 宏厂 PVT、读写口径、合法频率与 ATE 能力；人工换算 MHz 并与实际宏 pin 核对 |
| Controller、内部 Step、成员 | `Controller/Step/MemoryInterface/instance_name`（p.99–101） | 按全路径核对；内部 Step 的顺序索引可人工编号，不冒充 group ID |
| Pattern、批次、执行窗口 | `PatternsSpecification` 中 `Patterns/TestStep/MemoryBist/Controller`（p.119–122）；PSRT 另查组标签（p.783–784） | 保存插入 Controller 与实际 Pattern 实例的映射；按层级和生成物核对，不按名字猜 |
| 时长、余量、放行 | 实际向量、ATE 程序与波形待提供 | 模型用批内最长、批间相加；项目按时间线加入实测开销，分轨核功耗和动态压降 |

普通制造用 `create_patterns_specification manufacturing`，检查 `report_config_data` 中的 `usage`、`ClockPeriods` 和各步成员，处理并核输出（p.119–122）。若只改 Pattern 排程，比较前后内部成员是否仍一致；再核每个目标按计划出现、供钟允许、实际重叠和全地址轨迹。

### 7.2 覆盖边界

`reduced_address_count` 在 signoff/仿真 testbench 中可压缩 RAM 地址覆盖来加速验证，但制造 pattern 始终覆盖完整地址空间，默认 `off`，不会因为 Controller 只测 RAM 就自动打开（p.116–119、121–122）。因此缩址仿真通过不能证明制造全地址覆盖。

分段 soft algorithm 时，如果后一阶段依赖前一阶段留下的内容，要用 `preserve_bist_inputs`（p.81）；它保持 BIST 控制，不保证供电、复位或功能写不会破坏内容，也不能降低单颗宏在读写活动窗口内的动态功耗。

AC 参数故障需要在 system cycle speeds 下施加测试向量才能检出（p.771–772）。降频只能作为供电整改和批次错峰仍无法收敛时的最后手段，并且必须重新评估目标故障模型；低频通过不能证明目标频点的 at-speed 覆盖。Controller 内部节拍、`ClockPeriods` 和实际宏 pin 周期要分别核对。

## 8. 落地流程

### Phase 0：收集输入

至少需要五份数据：memory 实例与电源岛/供电轨映射；每颗 memory 的供应商功耗系数和测试频率；每条电源轨的预算与非 memory 负载；允许的总测试时间和各域上电顺序；PMU 的 enable/busy/done 时序。缺任何一份，后面的数字都只能算示意。

### Phase 1：分岛与 Controller 规划

读 UPF/CPF 和 DEF，跑 `report_memory_instances`，逐宏核对 `power_domain_island`、`test_clock_override`、`physical_cluster_override`。确认嵌套 domain、always-on 区域、跨域 BISR 控制信号。决定 Controller 粒度：按岛尽量合并，还是为了测试时间多开 Controller。把“岛”“BISR domain group”“功耗调度批次”分别建表，不要用一张表混三种边界。

### Phase 2：设预算

先按电源轨扣除非 memory 负载和项目裕量，得到各轨可供并发 memory 使用的预算。再按项目核算各 Controller 可用的单步额度（这是分析口径，不是逐 Controller 配置语法），工具侧用 `DefaultsSpecification/DftSpecification/MemoryBist` 的 `max_power_per_step` 约束分组（p.92）。手册没有按电源轨直接配置的语法；若多个 Controller 共用同一设置，逐个检查生成的 Step，并在 Phase 3 对共享轨上的并发负载求和。逐宏核对 `MilliWattsPerMegaHertz` 来源，标出仍用 `auto` 的实例。

### Phase 3：排批次

生成 `PatternsSpecification`，检查每个 `TestStep` 里实际列了哪些 Controller。按电源轨预算把 Controller 分批，优先把最重的 Controller 分散到不同批次。PSRT 用 `parallel_retention_group` 限制并发组。跨 clock group 的批次要先确认 pattern 生成和 tester 时钟能力。需要 VDD bumping 或 PMU 测量时，用 `split_patterns_file` 在中间拆文件（p.119）。

### Phase 4：验证

用 UPF-aware 仿真验证 isolation、retention、power switch、level shifter 和 PMU 握手；重点覆盖 `BisrDone=1 && BisrGo=1` 联合判据、`Done=1 && Go=0` 断链超时分支、`PwrDomGrpEn` 相对 `resetN` 下降沿建立裕量，以及串行修复接口 `bisrCEDis` 拉低后的跨域等待周期。用门级功耗仿真和动态 IR-drop 工具跑实际制造 pattern，不要用默认“所有 Controller 并行”的仿真 testbench 代替制造 pattern，也不要把 `TestStep` 平均并发估算值当作瞬态压降结果。

### Phase 5：签核

项目级签核包至少补齐四份实机交付物：

1. 实际 Controller/Step 分组报告：每颗宏的 `power_domain_island`、供应商 `MilliWattsPerMegaHertz` 来源、`max_power_per_step` 取值及非 memory 负载余量假设。
2. 制造 Pattern 并发矩阵：区分普通 MBIST 与 BISR TP0–TP3，逐个 `TestStep` 列出实际并发 Controller、时钟频点、模型估算并发功耗与总测试时间。
3. BISR–PMU 握手与超时规范：分组使能位宽、全局成功判据、正常修复时间上界、单链计数上限、PMU 看门狗时限及计时起止点，附断链、连续两次唤醒和跨域接口仿真波形。
4. 门级瞬态功耗与动态 IR-drop 签核表：最坏 PVT 及实际量产向量下的各域平均/瞬态峰值电流、每条电源轨动态压降余量及 at-speed 覆盖率。

## 9. 评审放行表

| 检查窗口 | 所需产物与通过判据（项目待验） | 失败回退 |
|---|---|---|
| 初始化/唤醒 | UPF-aware 波形表明所需供电、电压转换、隔离、复位、TDR、时钟及 ready 满足首访条件；断电域无意外 X 传播 | PMU、跨域实现、时钟与测试入口 |
| 普通读写 | 实例、算法、操作集、全地址、数据背景、实际访问周期、GO/覆盖结果满足计划 | 插入成员、Pattern、时钟或覆盖策略 |
| 保持/修复 | PSRT 三相两停及有效驻留满足规格；按实际修复分支保态、重载、识别本次成功或故障 | 组标签、PDG、握手、ATE 复位与供电 |
| 各活动窗口 | 配置、唤醒、写、读、保持、修复移位和退出分窗检查每轨平均/瞬态、电流与动态压降；整体时间符合项目上限 | 先拆并发再查内部步或单宏；必要时改供电 |
| 退出/恢复 | 结果已读回、控制权移交、功能首访和后续电源态符合项目协议 | PMU/DFT 交接和恢复序列 |

## 10. 证据、版本与未决项

### 10.1 主要依据

| 来源 | 版本/链接 | 用途 | 核验等级 |
|---|---|---|---|
| Tessent MemoryBIST User’s Manual | v2023.1, Document Revision 28, 894 页；[本地原件](../../adhoc_jobs/userguide/tshell_mbist_user.pda) | 机制、属性、页码 | 关键页逐页回查；全书文本层反向检索；图及 Shell Reference 不在同等覆盖范围 |
| Q1 采集与全书检索 | `tmp/tessent_mbist_low_power_20261215/collect_budget.md`、`tmp/tessent_mbist_low_power_20261215/s_budget_terms.txt` | SCR10 作用域与反向检索 | 采集底稿，主线程抽核 |
| Q2 采集 | `tmp/tessent_mbist_low_power_20261215/collect_insert.md` | 插入流程与生成物 | 采集底稿，主线程抽核 |
| Q3/PSRT 采集 | `tmp/tessent_mbist_low_power_20261215/collect_patterns.md` | Pattern、clock group、PSRT | 采集底稿，主线程抽核 |
| Q4 采集 | `tmp/tessent_mbist_low_power_20261215/collect_controls.md` | 低功耗控制与覆盖 | 采集底稿，主线程抽核 |
| Q5 采集 | `tmp/tessent_mbist_low_power_20261215/collect_repair.md` | BISR、PMU、TP 流程 | 采集底稿，主线程抽核 |
| Q6 复算 | `tmp/tessent_mbist_low_power_20261215/verify_schedule.py`、`tmp/tessent_mbist_low_power_20261215/verify_schedule_output.txt`、`tmp/tessent_mbist_low_power_20261215/local_q6.md` | 合成排程与不变量 | 本地可复算，非实机 |

### 10.2 未决项

- 普通制造 p.118–119 的 `max_async_clock_sources=unlimited` 与修复流程 p.241 按 clock group 拆 wrapper 的配置优先级，现有文本不足以裁决；需同版 defaults 快照、规范、输出和实际重叠波形。
- p.213 与 p.230 对组级/全局 `Done` 的属性映射不一致；p.231 末句称 `PDGDone_G0` 在 G1 完成时置位，也与同页“G1 未选且保持先前状态”的示例不合，不能作为跨组时序规则。需同版 Shell Reference、生成 RTL/网表或波形裁决。
- `set_memory_instance_options -partitioning_group`、`clock_partitioning` 的 `per_sync_clock_group`、`single_memory_dimension_per_step` 在本手册只有引用或名称，没有完整语义。
- `add_dft_clock_enables`、`add_dft_control_points`、`add_dft_clock_mux`、`iProc`、`ProcedureStep`、`force_voltage` 的完整语法在 Tessent Shell Reference Manual，本地没有。
- 2023.4/2024+ 是否新增跨 Controller 功耗调度、功耗报告或 UPF 检查，未核；不能把 2023.1 的结论外推到新版本。
- 未运行 Tessent、未做功耗/IR-drop/UPF 仿真、未做硅上验证。所有项目放行结论都需要目标设计的宏规格、电源状态表、PDN、时钟/ATE 能力和实际 pattern。

### 10.3 什么会改变建议

- 同版手册或参考明示 `max_power_per_step` 可按 TestStep/全局生效，或存在跨 Controller/轨/峰值属性。
- 实机生成物显示不同 Controller 因功耗被自动错开到不同 `TestStep`/pattern，且只改 `max_power_per_step` 就能改变 Controller 级分组。
- 项目数据显示共享轨、局部压降或测试时间约束推翻候选批次；此时重算 Q6，并回到 Controller 分组。
- 单宏独测仍超限，或唤醒、隔离、修复、状态保持无法成立；先解决宏/供电/Q4/Q5，再排程。

## 11. 结论

Tessent MemoryBIST 的低功耗实现，核心不是调一个参数，而是把三条约束和三个分析层次分开处理：电源岛决定 Controller 能不能合并，`max_power_per_step` 决定 Controller 内 memory 怎么按读写平均估算拆步，`TestStep`/pattern 决定跨 Controller 的并发平均功率规划。本版手册未记录这些估算对 Controller 自身、时钟树、功能逻辑以及瞬态电流和 PDN 动态 IR-drop 的建模或签核入口；项目仍需用门级功耗与电源完整性工具补足。不能把“本手册未记录”写成“产品不支持”，p.66 的分配因素和后续版本能力仍待核。

先核对单步平均功耗估算与各轨可用预算，再按实际制造 pattern 验证并发组合和动态压降。分域上电时，用本次请求的 `BisrDone && BisrGo` 确认全局成功，分别验证正常完成和断链返回时限，并检查适用的异步接口。若考虑降频，应同时评估平均功耗、瞬态电流和 AC 参数故障覆盖。本文结论只覆盖 v2023.1 的插入与评审方法，不构成任何具体项目的放行结论。
