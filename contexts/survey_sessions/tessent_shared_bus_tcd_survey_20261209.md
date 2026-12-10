# Tessent MemoryBIST Shared Bus 架构与 TCD 机制调研

> **文档定位与适用边界**：本文系统梳理 Siemens EDA Tessent MemoryBIST Shared Bus 的三层 TCD 架构、Shared Bus Learning 命令工作流、`DftSpecification` 控制器联动机制以及已核验的真实物理 `.memlib` 结构。涉及的 Tessent Shell 命令语法、默认扩展名、`DftSpecification/MemoryBist/Controller/MemoryCluster` 属性及三层 TCD 职责归属，均已对照官方 *Tessent™ Shell Reference Manual, v2023.4* 完成一手核验。由于尚未获取商业受限手册 *Tessent MemoryBIST User's Manual for use With Tessent Shell* 与应用笔记 MG576062 原文，也未取得真实项目中的 Cluster/Logical TCD 工程样本，**文中第三节的 Cluster 与 Logical TCD 代码段仅为概念伪代码，禁止直接拷贝作为工程模板使用**。
>
> **全文证据分级约定**：本文所有代码段与判断均按五级标签标明来源边界：**官方原文**（手册直接给出的定义或语法）、**官方语法改编**（基于官方命令语法与外围加载流程组合的工程示例）、**工程推导**（依据公开硬件实现推断）、**概念伪代码**（尚未确认合法语法的结构示意）、**实机验证**（已在对应版本工具实跑通过；本文当前所有脚本均尚未经过实机验证）。

---

## 首屏核心结论

Tessent MemoryBIST Shared Bus 下的 TCD（Tessent Core Description）并非单个从零手写的配置文件，而是一套由**三层 TCD 职责解耦、RTL 自动学习回填（Shared Bus Learning）与分阶段库校验**共同构成的描述体系。

根据 *Tessent™ Shell Reference Manual, v2023.4*（pp. 2579, 2861–2866, 4584–4586, 5073），三层 TCD 的官方职责与归属关系如下：

```text
Memory Cluster TCD  （/Core/MemoryCluster，格式 tcd_memory_cluster）
    └── LogicalMemoryToInterfaceMapping  （逻辑存储器接口映射、选通码与 PipelineDepth）
                │
                ▼
Logical Memory TCD  （/Core/Memory，格式 tcd_memory）
    ├── [Learning 前] 逻辑存储 Stub（不含 P2L 信息）
    ├── [Learning 后自动生成] MemoryGroupAddressDecoding  （物理存储器访问/选择码）
    ├── [Learning 后自动生成] PhysicalToLogicalMapping    （引用物理 TCD 及物理到逻辑接口映射）
    └── [可选] RedundancyAnalysis/SpareElement            （逻辑层共享修复描述）
                │
                ▼
Physical Memory TCD / .memlib  （/Core/Memory，格式 tcd_memory）
    └── 单颗物理 SRAM 宏模型（AddressCounter、PhysicalAddressMap、PhysicalDataMap、Port、可选 RedundancyAnalysis）
```

| TCD 层级 | 官方加载格式与默认后缀（v2023.4 p. 2579） | 文件来源与编写方式 | 内部核心职责 | 核验状态 |
|---|---|---|---|---|
| **第一层：Memory Cluster TCD** | `-format tcd_memory_cluster`<br>默认 `tcd_mem_cluster_lib` / `.gz` | IP 原厂交付物、脚本从映射表生成（如香山 `MbistIntfTcdGen.py`），或按共享总线协议维护 | 描述共享总线边界端口，通过 `LogicalMemoryToInterfaceMapping` 定义逻辑存储器连接、选通码与 `PipelineDepth` | **路径 `/Core/MemoryCluster`、加载格式与核心职责经 v2023.4 手册原文核验**；完整子块语法待 MemoryBIST 专用手册核实 |
| **第二层：Logical Memory TCD** | `-format tcd_memory`<br>默认 `tcd_mem_lib` / `.gz`（兼容 `.memlib`） | **先给不含 P2L 的 Stub，再由工具自动回填**。运行 `set_memory_cluster_library_generation_options -generate_physical_to_logical_info` 后默认输出至 `./memory_tcd_outdir/` | Learning 前提供逻辑视图；Learning 后自动写入 **`MemoryGroupAddressDecoding`** 与 **`PhysicalToLogicalMapping`** 两个 wrapper | **Learning 生成的两个 wrapper 名称、归属与输出目录经 v2023.4 手册 p. 2861 原文核验**；块内子字段写法待专用手册核实 |
| **第三层：Physical Memory TCD** | `-format tcd_memory`<br>默认 `tcd_mem_lib` / `.gz`（兼容 `.memlib`） | Foundry / Memory Compiler 直接生成，通常不手写 | 单颗物理宏的引脚方向/极性/`SafeValue`、`AddressCounter` 行列地址拆分、物理地址/数据极性映射、`OperationSet` 及可选 `RedundancyAnalysis` | **TSMC 28nm `.memlib` 实车结构、加载方式与 `RedundancyAnalysis/SpareElement` 经原文核验**；`StrobeDataOut` 属检索摘要线索 |

---

## 一、Shared Bus Learning 与分阶段校验工作流（v2023.4 原文核验）

芯片集成方常根据面积或物理布局需求，用不同规格的物理 SRAM 拼接实现同一个逻辑存储器。ASP-DAC 2025 教程 *T3-1*（https://www.aspdac.com/aspdac2025/archive/pdf/T3-1.pdf ，Slide 34）概括了这一分离原则：*"RTL defines logical memories which can be implemented with different combinations of physical memories by core integrator"*。

Siemens EDA 在 *Automate Memory Test Through A Shared Bus Interface*（https://semiengineering.com/automate-memory-test-through-a-shared-bus-interface/ ，Fig. 3）与 *Tessent™ Shell Reference Manual, v2023.4*（pp. 2861–2866）中给出了六步闭环流程：

```mermaid
flowchart LR
    A["1. 准备 Cluster TCD 与<br/>不含 P2L 的 Logical Stub"] --> B["2. 逻辑层校验<br/>set_memory_cluster_validation_options<br/>-logical_memory_to_interface_only"]
    B --> C["3. Memory Compiler 生成<br/>物理 RAM 及 .memlib/.tcd"]
    C --> D["4. 在 Cluster RTL 中<br/>例化集成真实物理 RAM"]
    D --> E["5. P2L 自动学习生成<br/>set_memory_cluster_library_generation_options<br/>-generate_physical_to_logical_info"]
    E --> F["6. 物理层全量三项校验<br/>set_memory_cluster_validation_options<br/>+ check_design_rules"]
```

实际工程中，前置的 Cluster TCD 与 Logical Stub 通常有两类来源：商业处理器 IP（如 Arm 核）往往随交付包提供接口描述并通过转换流程得到骨架；自研大型 CPU / AI 核则更适合把总线到存储器的映射收敛为结构化表格，例如《香山处理器南湖--DFT设计范例》（https://www.icviews.cn/semiCommunity/postDetail/5437 ，第 3.4.1 节）用 `MBIST_L1.csv`、`MBIST_L2.csv`、`MBIST_L3S0.csv`–`MBIST_L3S3.csv` 管理全部映射，再以脚本 `MbistIntfTcdGen.py –csv MBIST_L1.csv` 批量生成 EDA 工具输入件。

### 1. 阶段 A：物理 RAM 集成前的逻辑层校验（v2023.4 pp. 2864–2866）

在仅具备逻辑存储器模型、尚未集成物理 SRAM 且 Logical TCD 尚未含 `PhysicalToLogicalMapping` 时，可先在 `setup` 模式下启用 `-logical_memory_to_interface_only`，仅验证设计网表与 Memory Cluster TCD 中 `LogicalMemoryToInterfaceMapping` 的一致性和逻辑选通码唯一性：

```tcl
# [官方语法改编] 核心校验命令取自 Tessent Shell Reference Manual v2023.4 p. 2866；
# 外围加载语句与路径为按同一案例（u_cpu_cluster / LM_0 / PM_256x32）组合的流程示例，未经过实机验证。

set_context dft -rtl -design_id rtl_log_val
read_cell_library ../library/tessent/adk.tcelllib

# 区分加载 Cluster TCD 与 Logical Memory Stub TCD
set_design_sources -format tcd_memory_cluster -y ../library/cluster_tcd -extensions tcd_mem_cluster_lib
set_design_sources -format tcd_memory         -y ../library/logical_stub -extensions tcd_mem_lib

read_verilog -f cluster_logical_rtl.list
set_current_design u_cpu_cluster
set_dft_specification_requirements -memory_test on

# 仅校验设计中的逻辑存储器模块（LM_*）与 Cluster TCD 的 LogicalMemoryToInterfaceMapping
set_memory_cluster_validation_options {LM.*} -regexp \
    -logical_memory_to_interface_only

# check_design_rules 自动执行初始化文件并从 setup 切换至 analysis，无需再调 set_system_mode analysis
check_design_rules
```

### 2. 阶段 B：物理 RAM 集成后的 P2L 自动学习生成（v2023.4 pp. 2861–2863）

集成物理 SRAM 后，官方建议将 `current_design` 限定为仅包含单个 Memory Cluster 及其物理存储器的精简范围，同时加载 **Memory Cluster TCD**、**Physical Memory TCDs** 以及**尚不含 P2L 信息的 Logical Memory TCDs**，再开启自动学习：

```tcl
# [官方语法改编] 核心生成命令与默认行为取自 Tessent Shell Reference Manual v2023.4 pp. 2861-2863；
# 外围加载语句为按同一案例（u_cpu_cluster / LM_0 / PM_256x32）组合的流程示例，未经过实机验证。

set_context dft -rtl -design_id rtl_p2l
read_cell_library ../library/tessent/adk.tcelllib

# 加载三类库：Cluster TCD、Logical Stub TCD、Physical RAM .memlib/.tcd
set_design_sources -format tcd_memory_cluster -y ../library/cluster_tcd -extensions tcd_mem_cluster_lib
set_design_sources -format tcd_memory         -y ../library/logical_stub -extensions tcd_mem_lib
set_design_sources -format tcd_memory         -y ../library/physical_ram -extensions memlib

read_verilog -f cluster_physical_rtl.list
set_current_design u_cpu_cluster
set_dft_specification_requirements -memory_test on

# 启用 P2L 自动学习（注意：-generate_physical_to_logical_info 为独立开关，不带 on 参数）
# 该命令会在当前目录生成 <design_name>_<design_id>.memory_cluster_mbist_mode_init
set_memory_cluster_library_generation_options \
    -generate_physical_to_logical_info \
    -output_directory ./memory_tcd_outdir \
    -effort_level high

# check_design_rules 自动运行上述 init 文件，完成追踪分析并将更新后的 Logical TCD 写入 memory_tcd_outdir
check_design_rules
```

`set_memory_cluster_library_generation_options` 在 v2023.4 手册（pp. 2861–2863）中的其余官方开关包括：

- `-cluster_instances <list>`：指定要学习的集群实例；省略时工具对每种集群模块默认任选一个实例并在切换模式时报告实例名。
- `-init_file_name <file>`：指定自定义初始化文件，替代自动生成的 `<design_name>_<design_id>.memory_cluster_mbist_mode_init`。
- `-output_directory <dir>` 与 `-original_location`（互斥）：默认输出到当前目录的 `memory_tcd_outdir`；若使用 `-original_location` 写回原目录，必须同时配合 `-output_file_extension`（更换或追加后缀，如 `tcd.modified`）或 `-replace`，官方不建议直接覆盖原始 Stub 文件。
- `-effort_level {high | low}`：当未初始化寄存器引发 X 态传播阻断追踪时，`high` 会在需要时自动执行二次分析，但耗时显著增加。
- `-off`：关闭先前开启的生成选项（与其余参数互斥）。

### 3. 阶段 C：物理层全量三项库校验（v2023.4 pp. 2864–2866）

学习产出写入 `memory_tcd_outdir` 后，在后续验证流程中改加载更新后的 Logical Memory TCD，再执行不带 `-logical_memory_to_interface_only` 的物理层校验：

```tcl
# [官方语法改编] 核心校验命令格式取自 Tessent Shell Reference Manual v2023.4 p. 2866
# （手册原示例匹配 {SYNC.* RAM.*}）；此处统一改配本文案例物理宏命名（PM_256x32）并补全外围加载语句，未经过实机验证。

set_context dft -rtl -design_id rtl_phys_val
read_cell_library ../library/tessent/adk.tcelllib

set_design_sources -format tcd_memory_cluster -y ../library/cluster_tcd  -extensions tcd_mem_cluster_lib
set_design_sources -format tcd_memory         -y ./memory_tcd_outdir     -extensions tcd_mem_lib
set_design_sources -format tcd_memory         -y ../library/physical_ram -extensions memlib

read_verilog -f cluster_physical_rtl.list
set_current_design u_cpu_cluster
set_dft_specification_requirements -memory_test on

# 匹配本文案例中的物理存储器模块名（PM_256x32）；官方手册 p.2866 原示例为 {SYNC.* RAM.*}
set_memory_cluster_validation_options {PM_.*} -regexp

# 触发追踪式三项校验：无遗漏 / LogicalMemoryToInterfaceMapping 与 PhysicalToLogicalMapping 连通性 / PipelineDepth
check_design_rules
```

---

## 二、语法世代与文件格式基线：`.tcd` vs `.memlib`

阅读或排查库文件前，应分清现代 Tessent Shell `.tcd` 与传统 LogicVision `.memlib` 两代格式。根据 *Tessent™ Shell User's Manual, v2021.3*（https://www.lirmm.fr/~virazel/COURS/M2%20-%20HAE926E/Labs/tshell_user.pdf ，pp. 89, 118, 231, 521）、*Tessent™ Shell Reference Manual, v2023.4*（pp. 1575, 2579, 5073）以及 Saarland University 公开的 TSMC 28nm `.memlib` 模型（https://gitlab.cs.uni-saarland.de/os/swish-24ws/project-vortex-swish/-/raw/edf492a55f05edd4ee38a63e42257c44a65420db/hw/models/memory/cln28hpc/rf2_32x128_wm1/rf2_32x128_wm1.memlib ），两者特征如下：

| 对比维度 | 现代 Tessent Shell `.tcd`（已核验） | 传统 `.memlib`（已核验，Compiler 常输出） |
|---|---|---|
| **顶层容器** | `Core(<module_name>) { ... }`；v2023.4 p. 5073 与 p. 2068 确认存储器域使用 `/Core/Memory`、共享总线集群使用 `/Core/MemoryCluster`、扫描域使用 `/Core/Scan` | `MemoryTemplate (<cell_name>) { ... }` |
| **词法约定** | 块名加圆括号参数 `Wrapper(id) { ... }`；属性用冒号与分号结束 `key : value;`；注释支持 `//` | 同属块状配置语法，`key : value;` 与花括号嵌套，支持 `//` 与 `/* ... */` |
| **加载与转译** | `set_design_sources -format tcd_memory_cluster` / `-format tcd_memory` 或 `read_core_descriptions <files>` | `set_design_sources -format tcd_memory -extensions memlib`，读入内存后映射到 TCD 配置分区 |
| **综合后映射** | `tshell_user.pdf` p. 89 确认：`-no_rtl` 阶段读入综合网表时，工具自动更新当前设计的 ICL 与 TCD 端口/实例映射 | 仅作为源物理库加载 |

---

## 三、三层 TCD 内部内容拆解

> **重要警示（概念闭环示例说明）**：为了完整说明三层 TCD 的职责衔接，下面前两小节使用同一个虚构的闭环场景（Cluster `u_cpu_cluster` 挂接 1 个逻辑存储器 `LM_0` [256×64]，底层由两颗 256×32 物理 SRAM `PM_256x32` 水平拼接）。由于未取得 *Tessent MemoryBIST User's Manual* 原文，前两小节代码块**全部为概念伪代码，禁止直接作为工程模板使用**；代码块注释中逐项标明了哪些 wrapper 名已由 v2023.4 手册确认、哪些子字段仍属待核验项。第三小节则完全基于已下载核验的真实 TSMC 28nm `.memlib` 原件拆解。

### 1. 第一层：Memory Cluster TCD（概念伪代码）

v2023.4 手册（pp. 2068, 2864–2865, 5073）确认了 Memory Cluster TCD 位于 `/Core/MemoryCluster`，内部通过 `LogicalMemoryToInterfaceMapping` 描述逻辑存储器到共享总线接口的映射，并为每个逻辑存储器关联选通码与 `PipelineDepth`。注意：**`MemoryGroupAddressDecoding` 不属于 Cluster TCD**，而是 P2L Learning 后写入 Logical Memory TCD 的 wrapper（v2023.4 p. 2861, p. 4585）。

```tcl
// =========================================================================
// 【概念伪代码 — 禁止直接作为工程模板使用】
// - 已由 v2023.4 手册原文核验的标识：Core(...)、MemoryCluster、
//   LogicalMemoryToInterfaceMapping、PipelineDepth
// - 待 MemoryBIST 专用手册核验的内部子字段：MemoryBistInterface、Port 属性集、
//   MemoryTemplate、SelectionCode/ConfigurationData、PinMappings 语法细节
// =========================================================================

Core(u_cpu_cluster) {
    MemoryCluster {
        // 模块边界非总线控制引脚（如时钟与 MBIST 模式安全值）
        Port (clk) { Direction : Input; Function : Clock; }
        Port (func_test_mode) { Direction : Input; SafeValue : 0; }

        // 共享总线接口引脚声明（具体 wrapper 名与 Function 枚举须以 MemoryBIST 手册为准）
        MemoryBistInterface (SB_IF_0) {
            Port (mbist_addr[7:0])  { Direction : Input;  Function : Address; }
            Port (mbist_din[63:0])  { Direction : Input;  Function : DataInput; }
            Port (mbist_dout[63:0]) { Direction : Output; Function : DataOutput; }
            Port (mbist_wen)        { Direction : Input;  Function : WriteEnable; }
            Port (mbist_ren)        { Direction : Input;  Function : ReadEnable; }
            Port (mbist_sel[1:0])   { Direction : Input;  Function : ConfigurationData; }

            // 逻辑存储器到共享总线接口的映射（v2023.4 p.2864-2865 确认该 wrapper 位于 Cluster TCD）
            LogicalMemoryToInterfaceMapping (LM_0) {
                MemoryTemplate : LM_256X64; // 指向第二层 Logical Memory TCD
                // 逻辑选通码与周围流水线级数（P）：描述 RTL 中已有的前向+回向寄存器总级数，不含 RAM 操作周期
                PipelineDepth  : 2;
                // <SelectionCode / ConfigurationData 精确属性名待专用手册核验>

                // 逻辑存储器端口与共享总线边界端口的连接关系（精确语法待专用手册核验）
                PinMappings {
                    LogicalAddress[7:0]   : mbist_addr[7:0];
                    LogicalDataIn[63:0]   : mbist_din[63:0];
                    LogicalDataOut[63:0]  : mbist_dout[63:0];
                    LogicalWriteEnable    : mbist_wen;
                    LogicalReadEnable     : mbist_ren;
                    // 时钟关联说明：Logical.CLK 在概念上由 Cluster 边界的 clk 时钟域驱动；
                    // Cluster TCD 中是否需在 PinMappings 显式映射时钟，或由工具按时钟域自动关联，须以 MemoryBIST 专用手册为准
                }
            }
        }
    }
}
```

### 2. 第二层：Logical Memory TCD（Learning 前后对比，概念伪代码）

工程师在运行 Shared Bus Learning 之前，必须先准备一份**不含 P2L 信息的 Logical Memory TCD（Stub）**，声明逻辑存储器的地址空间、位宽、逻辑端口视图及默认算法/操作集。随后运行 `set_memory_cluster_library_generation_options -generate_physical_to_logical_info`，工具遍历扁平化 RTL 网表，在 Logical Memory TCD 中**自动追加 `MemoryGroupAddressDecoding` 与 `PhysicalToLogicalMapping` 两个 wrapper**（v2023.4 p. 2861），并将完整文件输出到 `memory_tcd_outdir/`。

**Before Learning（工程师/脚本提供的逻辑空壳 Stub，概念伪代码）：**

```tcl
// =========================================================================
// 【概念伪代码 — Before Learning（Logical TCD Stub）— 禁止直接作模板】
// 说明：在集成物理 RAM 前或执行 P2L Learning 前，只需定义逻辑视图的容量、位宽、
// 端口与默认算法，不包含任何物理 SRAM 映射。
// =========================================================================

Core(LM_256X64) {
    Memory {
        MemoryType    : SRAM;
        NumberOfWords : 256;
        // 逻辑端口完整定义（显式体现 8-bit 地址与 64-bit 读写数据位宽）
        Port (A[7:0])  { Direction : Input;  Function : Address; }
        Port (D[63:0]) { Direction : Input;  Function : Data; }
        Port (Q[63:0]) { Direction : Output; Function : Data; }
        Port (WE)      { Direction : Input;  Function : WriteEnable; }
        Port (RE)      { Direction : Input;  Function : ReadEnable; }
        Port (CLK)     { Direction : Input;  Function : Clock; }

        Algorithm     : SMarchCHKBcil;
        OperationSet  : SyncWR;
        // Learning 前此处无 MemoryGroupAddressDecoding 与 PhysicalToLogicalMapping
    }
}
```

**After Learning（Shared Bus Learning 自动回填并写入 `memory_tcd_outdir/` 后，概念伪代码）：**

```tcl
// =========================================================================
// 【概念伪代码 — After Learning（自动补全 P2L 后）— 禁止直接作模板】
// - 已由 v2023.4 手册 p.2861 & p.4585 原文核验：
//   Logical Memory TCD 自动生成 MemoryGroupAddressDecoding 与 PhysicalToLogicalMapping
// - 待 MemoryBIST 专用手册核验：两个 wrapper 内部的精确子属性名与赋值格式
// =========================================================================

Core(LM_256X64) {
    Memory {
        // ... 保留 Before Learning 中的逻辑容量、64-bit 端口与算法声明 ...

        // 1. 工具自动生成的物理访问选通码块（v2023.4 p.2861, p.4585 确认归属 Logical TCD）
        // 当 DftSpecification 中 memory_access_level=physical 时，控制器按此处的物理访问码分配独立 Step
        MemoryGroupAddressDecoding {
            // <物理存储器访问码/分组编码精确语法待 MemoryBIST 手册核验>
        }

        // 2. 工具自动生成的物理到逻辑映射块（以两颗 256x32 水平拼接成 256x64 为例）
        PhysicalToLogicalMapping (PM_LOW) {
            MemoryTemplate     : PM_256x32;               // 指向第三层 Physical Memory TCD
            MemoryInstanceName : u_lm0_wrap/u_sram_low;   // 物理宏相对层次实例名（检索摘要印证）
            PinMappings {
                // 低 32-bit 数据切片与完整地址/控制/时钟映射（精确引脚关键字与极性写法待专用手册核验）
                PhysicalAddress[7:0]  : LogicalAddress[7:0];
                PhysicalDataIn[31:0]  : LogicalDataIn[31:0];
                PhysicalDataOut[31:0] : LogicalDataOut[31:0];
                PhysicalWriteEnable   : LogicalWriteEnable;
                PhysicalReadEnable    : LogicalReadEnable;
                PhysicalClock         : LogicalClock;
                // 如带字节/位写掩码，还需对应切分 WriteMask 低段
            }
        }

        PhysicalToLogicalMapping (PM_HIGH) {
            MemoryTemplate     : PM_256x32;
            MemoryInstanceName : u_lm0_wrap/u_sram_high;
            PinMappings {
                // 高 32-bit 数据切片与共享地址/控制/时钟映射
                PhysicalAddress[7:0]  : LogicalAddress[7:0];
                PhysicalDataIn[31:0]  : LogicalDataIn[63:32];
                PhysicalDataOut[31:0] : LogicalDataOut[63:32];
                PhysicalWriteEnable   : LogicalWriteEnable;
                PhysicalReadEnable    : LogicalReadEnable;
                PhysicalClock         : LogicalClock;
                // 如带字节/位写掩码，还需对应切分 WriteMask 高段
            }
        }
    }
}
```

上述水平拼接案例的完整逻辑到物理信号对应关系如下（两颗物理宏均为 `256x32`，各自数据端口位宽均为 `[31:0]`；假设两者具有相同端口定义与控制信号极性，若存在反相逻辑则由 P2L Learning 结合物理库 `Polarity` 共同解析）：

| Logical 信号（`LM_256X64`） | `PM_LOW`（`PM_256x32`） | `PM_HIGH`（`PM_256x32`） | 说明 |
|---|---|---|---|
| `A[7:0]` | `A[7:0]` | `A[7:0]` | 共享全部 8-bit 地址线 |
| `D[31:0]` | `D[31:0]` | `-` | 低 32-bit 写数据连至 `PM_LOW` 的 `D[31:0]` |
| `D[63:32]` | `-` | `D[31:0]` | 高 32-bit 写数据连至 `PM_HIGH` 的 `D[31:0]` |
| `Q[31:0]` | `Q[31:0]` | `-` | `PM_LOW` 的 `Q[31:0]` 拼成低 32-bit 读出数据 |
| `Q[63:32]` | `-` | `Q[31:0]` | `PM_HIGH` 的 `Q[31:0]` 拼成高 32-bit 读出数据 |
| `WE` | `WE` | `WE` | 共享写使能（假设极性一致） |
| `RE` | `RE` | `RE` | 共享读使能（与前文逻辑 Stub 声明保持一致） |
| `CLK` | `CLK` | `CLK` | 共享测试时钟（上游由 Cluster `clk` 时钟域驱动） |
| `WMASK`（如适用） | 低半段掩码位 | 高半段掩码位 | 按每颗物理宏的数据位宽切分 |

> **注（含独立 `CE` 片选引脚的物理宏）**：`RE` 仅控制读操作，而 `CE`（Chip Enable）决定该宏是否选中并可能同时影响读写，两者语义不可直接合并。若真实物理 SRAM 带有独立 `CE` 引脚，水平拼接场景下两颗物理宏通常共享片选，垂直拼接场景下则由逻辑高位地址译码分别驱动各自 `CE`，具体端口绑定由物理库 `Port` 定义与 P2L Learning 共同提取。

三种典型的物理到逻辑组合拓扑（均在 Kodali 2022 原文及 Fig. 1 核验）：

- **水平拼接（位宽扩展，如 `LM_0 = PM_H + PM_L`）**：多颗同深度、窄位宽物理 SRAM 并联，共用逻辑地址与控制线，各自切分逻辑数据总线的高/低位段；**单个逻辑选通码即可同时覆盖多颗物理 SRAM**。
- **垂直拼接（深度扩展，如 `LM_4 = PM_U + PM_D`）**：多颗物理 SRAM 串联扩大寻址深度，利用逻辑高位地址译码分别驱动各颗物理 SRAM 的片选或使能端。
- **伪垂直堆叠（Pseudo-vertical stacking）**：单颗物理 SRAM 容量**大于**逻辑存储器地址空间时，将大物理 SRAM 切分映射至较小的逻辑 footprint（Kodali 2022 原文定义；其内部具体 TCD 字段写法仍须对照 MemoryBIST 专用手册核实）。

### 3. 第三层：Physical Memory TCD / `.memlib`（真实文件原件拆解）

第三层文件由 Foundry / Memory Compiler 直接交付，通常无需手写。直接拆解已下载核验的开源 TSMC 28nm ARM Physical IP 实车模型 `rf2_32x128_wm1.memlib`（358 行完整原件，`原文已核验`），可以看到 Physical 模型包含以下五个核心组成部分：

1. **顶层基础与算法参数**：在 `MemoryTemplate (rf2_32x128_wm1)` 下声明 `MemoryType : SRAM;`、`LogicalPorts : 1R1W;`、`NumberOfWords : 32;`、`Algorithm : SmarchChkbvcd;`、`OperationSet : SyncWRvcd;`、`BitGrouping : 1;`、`DataOutStage : None;`、`ShadowRead / ShadowWrite : On;` 等测试特性。
2. **逻辑地址到物理行/列地址拆分（`AddressCounter`）**：
   ```tcl
   // 摘自真实文件 sample_rf2_32x128_wm1.memlib 第 58-71 行（原文已核验）
   AddressCounter {
       Function (Address) {
           LogicalAddressMap {
               ColumnAddress[0] : Address[0];
               RowAddress[3:0]  : Address[4:1];
           }
       }
       Function (ColumnAddress) { CountRange [0:1]; }
       Function (RowAddress)    { CountRange [0:15]; }
   }
   ```
   算法生成器据此沿物理行、列拓扑步进寻址，保证耦合故障覆盖率不受逻辑地址重排影响。
3. **物理拓扑与位极性反转映射（`PhysicalAddressMap` & `PhysicalDataMap`）**：`sample_rf2_32x128_wm1.memlib` 第 80–143 行实测显示，`Data[0]` 到 `Data[63]` 全部声明了反相极性（`Data[0] : NOT d[0];` .. `Data[63] : NOT d[63];`），而 `Data[64]` 到 `Data[127]` 为正相 `d[64]`..`d[127]`。借助这份映射，Checkerboard 等依赖物理相邻反相图案的算法才能在真实位单元阵列中形成正确图形。
4. **物理引脚功能、极性与静态安全值（`Port (...)`）**：逐引脚声明 `Function`（实车包含 `Address`、`Data`、`ReadEnable`、`WriteEnable`、`GroupWriteEnable`、`Clock`、`BISTOn`、`ScanTest`、`None`）、`Direction`、`LogicalPort`、`Polarity`（`ActiveLow`/`ActiveHigh`）、`SafeValue`（如 `EMAA[2:0]`、`RET1N`、`COLLDISN` 在测试期钳位的安全电平），以及自带测试复接逻辑时的 `EmbeddedTestLogic { TestInput; TestOutput; }`。
5. **修复资源与自定义读写节拍**：v2023.4 手册（pp. 4585–4586，`原文已核验`）明确证实可修复存储器库内包含 **`RedundancyAnalysis/SpareElement`** 以及 **`RowSegment`** / **`ColumnSegment`** wrapper，供工具在 `repair_analysis_present : auto` 时生成 BIRA/BISR 硬件；对于非标准异步读出或特殊多周期 SRAM，检索摘要显示可在自定义 `OperationSet` 中用 `StrobeDataOut` 标定输出采样拍（该关键字原文细节待 MemoryBIST 手册核实）。

---

## 四、跨文件边界、控制器联动与高频排错

### 1. 划清 TCD 库属性与 `DftSpecification` 控制器选项（v2023.4 `官方原文`）

*Tessent™ Shell Reference Manual, v2023.4*（pp. 4584–4586）完整定义了 Shared Bus 在 `DftSpecification` 中的 `MemoryCluster` 控制器配置块。把 TCD 里的硬件描述属性与 `DftSpecification` 里的硬件生成开关放在一起对比，边界一目了然：

```tcl
// [官方原文 + 中文注释] 语法骨架与属性枚举逐项对照 Tessent Shell Reference Manual v2023.4 pp. 4584-4586；
// 行尾中文说明为作者补充注释，未在实机运行验证。
DftSpecification(module_name, id) {
    MemoryBist {
        Controller(id) {
            // 注意：Controller 内 MemoryCluster 与 Step wrapper 互斥
            MemoryCluster(cluster_id) {
                instance_name               : instance_name ;
                memory_cluster_library_name : library_name ;        // 仅无插入生成控制器时需要
                pipeline_cluster_inputs     : on | off ;            // 在控制器到集群输入路径新插 1 级打拍
                pipeline_cluster_outputs    : on | off ;            // 在集群回读到控制器输出路径新插 1 级打拍
                memory_access_level         : auto | logical | physical ;
                repair_analysis_present     : auto | off ;
                max_repair_group_size       : unlimited | {int[kilobits | megabits]} ;
                repair_group_scope          : logical_memory | physical_memory | controller ;
                repair_sharing              : on | off ;
            }
        }
    }
}
```

其中 `memory_access_level` 直接决定控制器如何消费 Logical Memory TCD 里的三个关键 wrapper（v2023.4 p. 4585 原文机制）：

- **`logical`**：忽略底层物理拼接细节，整块逻辑存储器在单次算法遍历中一并测试，诊断与修复均按逻辑地址空间与逻辑 I/O 上报，适合在逻辑存储器内共享修复资源。
- **`physical`**：控制器按物理存储器粒度工作，为每颗物理 SRAM 生成独立虚拟存储器、独立 Memory BIST Interface，并依据 **Logical Memory TCD 中 `MemoryGroupAddressDecoding` 定义的物理访问码** 分配独立 Controller Step；此时若 Logical TCD 中写有 `RedundancyAnalysis`，工具会将其忽略（改用物理层信息）。
- **`auto`**：逐颗逻辑存储器自动决策。**仅当同时满足两个条件时转为 `physical`**：(1) Logical Memory TCD 中至少存在一个 `PhysicalToLogicalMapping` wrapper；(2) Logical Memory TCD 中**不存在** `RedundancyAnalysis` wrapper。否则回退为 `logical` 视图。

| 易混淆项 | 所在位置与格式 | 物理含义 | 常见误区 |
|---|---|---|---|
| `PipelineDepth` | **Memory Cluster TCD**（`LogicalMemoryToInterfaceMapping` 内） | **描述既有硬件**：声明 Cluster RTL 内部从共享总线到该逻辑 RAM 已存在的流水线级数 $P$ | 误以为设置它就会让工具往 RTL 内部插寄存器 |
| `pipeline_cluster_inputs` / `pipeline_cluster_outputs` | **`DftSpecification/MemoryBist/Controller/MemoryCluster`**（v2023.4 p. 4584–4585；旧 `.etplan` 对应 CamelCase 历史写法） | **新插硬件开关**：设为 `on` 时，工具在控制器与共享总线接口外侧之间自动各插 1 级打拍寄存器帮助时序收敛 | 漏开导致边界组合路径过长、高频时序违例 |
| `StrobeDataOut` | `OperationSet` 读写波形定义（检索摘要线索） | 指定单次读操作中比较器采样数据的节拍 | 把外部流水线拍数 $P$ 与 RAM 自身操作拍数 $C$ 混在一起硬改底层物理模型 |

### 2. 总线位宽拆分与周期公式（香山南湖 14nm 实战核验）

《香山处理器南湖--DFT设计范例》（https://www.icviews.cn/semiCommunity/postDetail/5437 ，第 3.4.2–3.4.3 节，`原文与配图已核验`）提供了两项直接影响 Shared Bus TCD 规划的真实工程约束：

1. **严格区分流水线级数 $P$ 与总读延迟 $T$**：南湖 L3 DataRAM 工作在二分频门控时钟下，读使能与读回有效数据之间的总周期遵循：
   $$\text{Read Total Cycles } (T) = \text{Pipeline Depth Cycles } (P) + \text{Setup Cycles } (S) + \text{RAM Cycles Per Operation } (C)$$
   原配图示例给出了一条前向 2 拍流水线 + 回向 2 拍流水线（即 $P = 4$）、1 拍可选 Setup（$S = 1$）与 3 拍多周期 RAM 读操作（$C = 3$）的完整路径，总读延迟 $T = 8$。**核对 `PipelineDepth` 时必须只对照流水线级数 $P$（4 拍），核对 `OperationSet` / RAM 周期配置时则单独对照 $S + C$（4 拍），不可把总延迟 $T = 8$ 直接填进 `PipelineDepth`。**
2. **超宽存储器的硬件分片选通（`工程推导`边界说明）**：为控制面积，南湖将 `mbist_data` 宽度上限限制为 256-bit；对于 1380-bit 的超宽 `PTW_L3_RAM`，硬件通过 `mbist_selectOH` 独热选通信号分片访问不同数组段，并在 `sram_array` 中用 `mbist_selectOH`（复用为 `~dft_ram_hold`）与门钳位写使能/片选。该设计需要通过多次选通完成超宽存储器的分片访问；具体在 TCD 中建模为多个 Logical Memory，还是采用其他映射方式，由于公开资料未展示对应生成的 TCD 文件，需结合实际生成的 TCD 确认。

### 3. 三项库校验排错清单（修正版）

对照 *Tessent™ Shell Reference Manual, v2023.4*（p. 2864）与 Kodali 2022 的三项校验目标，排查失败时应分层次定位：

| 校验项（v2023.4 p. 2864 原文） | 多层排查路径与根因定位 |
|---|---|
| **1. 无存储器遗漏 MBIST 覆盖** | 水平拼接下**单个逻辑选通码即可同时选中多颗物理 SRAM**，遗漏不能简单归因于缺少选通码。排查需依次核对四层：(a) **逻辑目标译码**：对应逻辑存储器是否分配有效选通码；(b) **P2L 映射**：`PhysicalToLogicalMapping` 是否漏列拼接后的某颗物理实例；(c) **物理片选/写使能门控与 `SafeValue`**：MBIST 模式下静态控制信号或与门钳位是否意外屏蔽该物理 RAM；(d) **数据通路连通性**：读写数据切片路径是否存在高阻/常量阻断或未初始化寄存器 X 态（可尝试 `-effort_level high`）。 |
| **2. `LogicalMemoryToInterfaceMapping` 与 `PhysicalToLogicalMapping` 连通一致** | 核对 Cluster TCD 中逻辑端口到共享总线的引脚映射，以及 Logical TCD 中各物理宏的数据高位/低位切片与地址位宽是否与 RTL 实际连线吻合；综合后注意端口名 bit-blast 映射规则。 |
| **3. 逻辑存储器 `PipelineDepth` 准确** | 将总读延迟 $T = P + S + C$ 拆开分别核对：对照 RTL 追踪从 Shared Bus Interface 到逻辑 RAM 再回到接口的**纯流水线寄存器总拍数 $P$** 来修正 `PipelineDepth`；若时序偏差来自时钟分频门控或 RAM 自身多周期读出，则检查 $S$ 与 `OperationSet` 中的 $C$，不要把 $T$ 误填为 $P$。 |

### 4. Shared Bus 综合面积优化建议（v2021.3 `官方原文`）

*Tessent™ Shell User's Manual, v2021.3*（pp. 723, 761, 763）给出了一项可选的综合面积优化建议（原文：*"you can save significant area by ungrouping their content, with the exception of the MemoryBIST controller"*）：Tessent 生成的共享总线硬件封装在 `*_tessent_mbist_*_shared_bus_assembly` 模块内；综合阶段应**保留 `*_tessent_mbist_*_controller*` 层级**，并根据项目的面积、时序及综合约束，考虑对 Assembly 内部的其余逻辑（如 Virtual Memory 与 Glue Logic）执行 `ungroup` 以跨边界化简冗余多路复用器。

### 5. 本地有 License 环境下的官方联机查询与配置检查命令（v2023.4 原文核验）

根据 *Tessent™ Shell Reference Manual, v2023.4*（pp. 1372, 1575, 1821, 2067, 3202, 3205），在本地已安装 Tessent 的环境中，应使用以下经手册验证的准确命令查询语法与检查加载后的 TCD 对象：

```tcl
# 1. 查阅官方手册中的命令完整说明（v2023.4 p.1372：用 -manual，不支持 -verbose）
#    不带命令名执行 help -manual 可直接打开 Tessent 文档系统查阅 MemoryBIST User's Manual
help set_memory_cluster_library_generation_options -manual
help set_memory_cluster_validation_options -manual
help -manual

# 2. 检视内存中已加载的 Core/MemoryCluster 或 Core/Memory TCD 结构（v2023.4 p.1575, p.1821）
#    注：report_config_data 需指定 config_object，仅用于在 transcript 查看或用 > 重定向，
#    且读入单颗物理 .memlib 只能查看物理模型，无法借此凭空生成 Shared Bus Cluster 模板
report_config_data Core(<module_name>) -partition tcd -level 1
report_config_data Core(<module_name>)/MemoryCluster -partition tcd

# 3. 检查解析后的 Memory Cluster 配置与各 Step 访问粒度（v2023.4 p.2067）
report_memory_cluster_configuration \
    -tcd_memory_cluster_name <cluster_module_name> \
    -memory_access_level auto

# 4. 将内存中已加载的特定配置 wrapper 导出为文件（v2023.4 p.3202）
#    注：write_core_description（p.3205）仅用于 Scan/ATPG Pattern Retargeting，不用于导出 Shared Bus 模板
write_config_data exported_cluster.tcd -wrappers Core(<module_name>) -specify_all -replace
```

---

## 五、参考信源与核验分级总表

| 编号 | 信源名称与路径 / 直达 URL | 访问状态 | 核验等级 |
|---|---|---|---|
| 1 | **Siemens EDA *Tessent™ Shell Reference Manual, v2023.4***（本地 5,414 页完整手册：`C:\Users\BES\.codex\skills\qa_atpg\references\tshell_ref.pdf`） | 本地完整 PDF 直接读取核验（pp. 524, 1372, 1575, 1821, 1837, 2067–2068, 2578–2579, 2861–2866, 3202, 3205, 4570–4574, 4584–4586, 5073） | **原文已核验（核心权威一手依据）** |
| 2 | **Siemens EDA *Tessent™ Shell User's Manual, v2021.3***<br>https://www.lirmm.fr/~virazel/COURS/M2%20-%20HAE926E/Labs/tshell_user.pdf | 本地完整 806 页 PDF 直接读取核验（pp. 71, 89–92, 118, 148, 231, 235–236, 279, 521, 723, 761, 763） | **原文已核验** |
| 3 | **Harshitha Kodali (Siemens EDA)**, *Automate Memory Test Through A Shared Bus Interface*, SemiEngineering (2022-04-12)<br>https://semiengineering.com/automate-memory-test-through-a-shared-bus-interface/ | HTTP 200 全文 HTML + 4 张原图 | **原文已核验** |
| 4 | **Prashant Seetharaman (Siemens EDA)**, *Memory Built-In Self-Test (MBIST): Advanced Techniques for SoC Design and Verification*, ASP-DAC 2025 Tutorial<br>https://www.aspdac.com/aspdac2025/archive/pdf/T3-1.pdf | HTTP 200 完整 57 页 PDF | **原文已核验** |
| 5 | **Saarland University `project-vortex-swish` 开源 TSMC 28nm ARM Memory Model (`rf2_32x128_wm1.memlib`)**<br>https://gitlab.cs.uni-saarland.de/os/swish-24ws/project-vortex-swish/-/raw/edf492a55f05edd4ee38a63e42257c44a65420db/hw/models/memory/cln28hpc/rf2_32x128_wm1/rf2_32x128_wm1.memlib | HTTP 200 完整 358 行实车源码 | **原文已核验** |
| 6 | **半导圈 / 知乎《香山处理器南湖--DFT设计范例》（第 3.3–3.4 节）**<br>https://www.icviews.cn/semiCommunity/postDetail/5437<br>https://zhuanlan.zhihu.com/p/591264508 | HTTP 200 全文 + 关键电路图直接读图核验 | **原文已核验** |
| 7 | **网易订阅 / EETOP《从memory interface到mbist SharedBus》**<br>https://www.163.com/dy/article/K95MCDAE0531PW97.html | HTTP 200 全文（第 3 节主要译自 Kodali 2022 并补充流程概述） | **原文已核验（二次转述，关键命令均已以 v2023.4 手册覆盖校验）** |
| 8 | **OpenXiangShan 官方文档 *DFT / Shared-bus Design***<br>https://docs.xiangshan.cc/zh-cn/latest/integration/dft/ | HTTP 200 全文 | **原文已核验** |
| 9 | **Siemens Support Center AppNote MG576062** & **Tessent MemoryBIST User's Manual for use With Tessent Shell**<br>https://support.sw.siemens.com/en-US/knowledge-base/MG576062 | 商业账号登录墙；仅获公开检索摘要 | **仅检索摘要（未读原文，后续补齐真实 TCD 语法样本的首要目标）** |
| 10 | **Scribd 文档镜像 & CSDN 工程笔记**<br>https://www.scribd.com/document/355278009/Tessent-AppNote-Memory-Shared-BUS<br>https://blog.csdn.net/Tranquil_ovo/article/details/142338176 | HTTP 403 / 521 WAF / VIP 截断 | **仅检索摘要（未读原文，不作孤证）** |
