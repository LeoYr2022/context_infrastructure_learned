# Tessent MemoryBIST Shared Bus TCD 编写指南与机制详解

> **文档定位与证据分级**：本文基于两本 Siemens EDA 官方手册的一手原文编写：***Tessent™ MemoryBIST User's Manual For Use With Tessent Shell, v2023.1***（894 页，Chapter 6、Appendix A、Appendix B）与 ***Tessent™ Shell Reference Manual, v2023.4***（5,414 页），并结合开源 TSMC 28nm `.memlib` 与香山南湖 DFT 实战案例做工程对照。所有 TCD 顶层与内部语法、合法属性枚举、`PinMappings` 规则、Shared Bus Learning / Validation 命令以及 `DftSpecification` / `PatternsSpecification` 配置均已对照官方手册逐字核验。
>
> **全文五级证据标签**：**官方原文**（手册直接给出的定义、语法或示例）、**官方语法改编**（基于官方合法语法组合的完整工程示例）、**工程推导**（依据公开硬件设计推断）、**概念伪代码**（本文已全部替换为官方语法，不再依赖未核验伪代码）、**实机验证**（已在商业 Tessent 软件实跑通过；本机无 License，当前示例尚未经过实机运行验证）。

---

## 首屏核心结论

Tessent MemoryBIST Shared Bus 下的 TCD（Tessent Core Description）由**三层 TCD 文件**协同构成。官方手册（*Tessent MemoryBIST User's Manual v2023.1*，pp. 320–326, 516–533；*Tessent Shell Reference Manual v2023.4*，pp. 2579, 2861–2866）明确了三层文件的精确职责与归属，其中最关键的两条规则常在二手资料里弄反：

1. **`MemoryGroupAddressDecoding` 有两种官方用法（v2023.1 p. 525）**：在 **Memory Cluster TCD** 中选通后端逻辑存储器（`GroupAddress` 或 `Address[x:y]`）；在 **Logical Memory TCD** 中选通垂直拼接或伪垂直堆叠的物理存储器（`Address[x:y]`，仅垂直/伪垂直堆叠时需要）。
2. **`PinMappings` 只写数据、地址、组写使能与多端口绑定，不写 Clock / WE / RE（v2023.1 pp. 326, 528–529）**：时钟与读写使能默认广播并按相同 `Port/Function` 自动隐式映射；且数据端口的合法 `Function` 是 **`Data`**（配合 `Direction: Input | Output | InOut`），不存在 `DataInput`/`DataOutput` 端口功能名。

```text
Memory Cluster TCD  （/Core/MemoryCluster，格式 tcd_memory_cluster / tcd_memory）
    ├── Port(...)                          （集群全局信号：Clock / ScanTest / BistOn / InterfaceReset / None）
    └── MemoryBistInterface(id)            （可重复，对应每条共享总线接口）
            ├── Port(...)                  （接口引脚：Data / Address / MemoryGroupAddress / ConfigurationData / TestPortSelect 等）
            ├── MemoryGroupAddressDecoding （Usage 1：GroupAddress 或 Address[x:y] 选通 Logical Memory）
            └── LogicalMemoryToInterfaceMapping(lm_id)
                    ├── MemoryTemplate / MemoryInstanceName / ConfigurationData / PipelineDepth
                    └── PinMappings        （LogicalMemory* <-> Interface*；多端口时可重复）
                │
                ▼
Logical Memory TCD  （/Core/Memory，格式 tcd_memory）
    ├── [Learning 前 Stub] Algorithm / OperationSet / Port(...) / AddressCounter
    ├── [Learning 后自动生成] MemoryGroupAddressDecoding(Address[a:b])  （Usage 2：垂直/伪垂直堆叠选通 Physical Memory）
    ├── [Learning 后自动生成] PhysicalToLogicalMapping(pm_id)           （可重复，引用物理库与 PinMappings）
    └── [可选] RedundancyAnalysis/SpareElement
                │
                ▼
Physical Memory TCD / .memlib  （/Core/Memory，格式 tcd_memory）
    └── Memory Compiler 生成的标准单宏模型（AddressCounter / PhysicalAddressMap / PhysicalDataMap / Port / 可选 RedundancyAnalysis）
```

| TCD 层级 | 官方加载方式与后缀 | 文件来源与写法方式 | 核心职责（`官方原文`） |
|---|---|---|---|
| **1. Memory Cluster TCD** | `set_design_sources -format tcd_memory_cluster`（默认 `tcd_mem_cluster_lib`，v2023.4 p. 2579）或 `-format tcd_memory` / `read_core_descriptions`（v2023.1 pp. 339, 351） | 自研核常手工或脚本生成（如香山 `MbistIntfTcdGen.py`）；商业 IP 若提供 MBIF 可用安装目录自带的 **`memlibGenerate`** 自动转换（v2023.1 p. 320） | 描述共享总线引脚、组选译码（Usage 1）、逻辑存储器挂接、引脚映射与 `PipelineDepth` |
| **2. Logical Memory TCD** | `set_design_sources -format tcd_memory`（默认 `tcd_mem_lib`，兼容 `.lvlib`/`.lib`/`.memlib`）或 `read_core_descriptions` | **先写不含 P2L 的 Stub，再运行 Shared Bus Learning 自动补全**；更新后的文件默认输出至 `./memory_tcd_outdir/` | 声明逻辑存储器的地址/数据视图与算法；P2L 后追加 `MemoryGroupAddressDecoding`（Usage 2）与 `PhysicalToLogicalMapping` |
| **3. Physical Memory TCD** | `set_design_sources -format tcd_memory` 或 `read_core_descriptions` | Memory Compiler 自动生成，与非 Shared Bus 流程完全相同，无需修改（v2023.1 p. 335） | 描述单颗物理 SRAM 宏的端口、行列计数、物理地址/数据极性映射与修复资源 |

---

## 一、三层 TCD 官方完整语法与闭环编写示例

下面先给出 *Tessent™ MemoryBIST User's Manual, v2023.1*（Chapter 6 与 Appendix A）确认的完整官方语法规范，再用官方 Figure 6-7（pp. 325–327）同款的 **2×2 堆叠闭环案例**（Cluster `CLUSTER` 经接口 `I1` 挂接 `32x8` 逻辑存储器 `LM_0`，底层由 4 颗 `SYNC_1RW_16x4` 物理 SRAM 拼成：低地址 16 字由 `MSB_lower` + `LSB_lower` 水平拼接，高地址 16 字由 `MSB_upper` + `LSB_upper` 水平拼接，由 `A[4]` 做垂直选通）逐层展示可直接对照编写的合法语法。

### 1. 第一层：Memory Cluster TCD（`官方原文` pp. 321, 516–526, 528–535）

#### 1.1 合法 `Port/Function` 枚举

- **`MemoryCluster/Port`（集群全局端口，pp. 517–518）**：
  - `None`（默认，MBIST 期间不接管，用 `SafeValue : X | 1 | 0` 控制仿真静态值）
  - `Clock`（存储器时钟）
  - `ScanTest`（扫描测试旁路/禁三态控制）
  - `BistOn`（连接控制器 `BIST_ON`，切换数据/地址/控制到测试模式，不含时钟）
  - `InterfaceReset`（复位集群内所有共享总线接口）
- **`MemoryBistInterface/Port`（单条接口端口，pp. 520–522）**：
  - `MemoryGroupAddress`（选通逻辑存储器的组地址端口，位宽必须与 `Code(binaryValue)` 一致）
  - `Address`（单端口或多端口配合 `LogicalPort` 时的共享地址；官方明确推荐优先用 `Address` + `LogicalPort`，而非 `WriteAddress`/`ReadAddress`）
  - `WriteAddress` / `ReadAddress`（仅在不声明 `PinMappings/LogicalMemoryLogicalPort` 时用于 1R1W）
  - `Data`（数据端口，通过 `Direction : Input | Output | InOut` 区分输入/输出/双向）
  - `WriteEnable` / `ReadEnable` / `GroupWriteEnable` / `Clock` / `InterfaceReset` / `ConfigurationData` / `TestPortSelect` / `None`
  - **注意**：`port_name` 不支持转义标识符（escaped identifier，p. 517, p. 520）。

#### 1.2 完整语法骨架与闭环案例（`官方语法改编`，逐项对齐 v2023.1 Fig. 6-5 & pp. 516–534）

```tcl
// [官方语法改编] 顶层与全部子属性均逐字对齐 Tessent MemoryBIST User's Manual v2023.1
// Figure 6-5 (p.321) 及 Appendix A (pp.516-532)；未在实机工具上运行验证。

Core(CLUSTER) {
  MemoryCluster {
    // 1. 集群全局端口（对内部所有 MemoryBistInterface 生效）
    Port(clk) {
      Direction : Input;
      Function  : Clock;
    }
    Port(mbist_req) {
      Direction : Input;
      Function  : BistOn;
    }
    Port(nrst) {
      Direction : Input;
      Function  : InterfaceReset;
      SafeValue : 1;
    }

    // 2. 共享总线接口定义（同一 Cluster 下可重复声明多个 MemoryBistInterface）
    MemoryBistInterface(I1) {
      Port(I1_SEL[1:0]) {
        Direction : Input;
        Function  : MemoryGroupAddress;  // 2-bit 组选信号，对应下方 Code(2'bxx)
      }
      Port(I1_A[4:0]) {
        Direction : Input;
        Function  : Address;
      }
      Port(I1_DI[7:0]) {
        Direction : Input;
        Function  : Data;                // 官方 Function 为 Data，由 Direction 区分读写方向
      }
      Port(I1_DO[7:0]) {
        Direction : Output;
        Function  : Data;
      }
      Port(I1_WE) {
        Direction : Input;
        Polarity  : ActiveHigh;
        Function  : WriteEnable;
      }
      Port(I1_RE) {
        Direction : Input;
        Polarity  : ActiveHigh;
        Function  : ReadEnable;
      }

      // 3. Usage 1：组选地址译码（选通逻辑存储器）
      // 也支持按高位地址选通：MemoryGroupAddressDecoding(Address[x:y])，
      // 但 Address[x:y] 不可与下方 PinMappings 中映射给逻辑地址的位重叠（p.526）
      MemoryGroupAddressDecoding(GroupAddress) {
        Code(2'b00) : LM_0;
      }

      // 4. 逻辑存储器到共享总线接口的映射
      LogicalMemoryToInterfaceMapping(LM_0) {
        MemoryTemplate     : LM_32x8;     // 指向第二层 Logical Memory TCD 名称
        MemoryInstanceName : LM_0_inst;   // 相对 Cluster 的逻辑实例路径（BIRA/BISR 必需）
        ConfigurationData  : 1'b0;        // 可选（默认 0），驱动 Function:ConfigurationData 端口
        PipelineDepth      : 2;           // 默认 0；含集群内全部输入+输出流水线级数，覆盖逻辑/物理库中的同名值（p.524）

        // PinMappings 只写数据/地址/组写使能及多端口绑定；Clock/WE/RE 按 Function 自动隐式映射
        PinMappings {
          LogicalMemoryDataInput[7:0]  : InterfaceDataInput[7:0];
          LogicalMemoryDataOutput[7:0] : InterfaceDataOutput[7:0];
          LogicalMemoryAddress[4:0]    : InterfaceAddress[4:0];
        }
      }
    }
  }
}
```

#### 1.3 Cluster `PinMappings` 的多端口与特殊规则（`官方原文` pp. 528–535）

当逻辑存储器为多端口（如 `2R2W`、`2R1W`）时，`PinMappings` 在 `LogicalMemoryToInterfaceMapping` 中可重复多次，每个逻辑端口对应一个 `PinMappings` 块：

- 必须为所有 `LogicalPort`-specific 端口（`Address`、`Data`、`ReadEnable`、`WriteEnable`、`GroupWriteEnable`）添加 `LogicalPort : A;`（支持多标签如 `LogicalPort : A,E;`），并禁用 `ReadAddress`/`WriteAddress`；
- 在每个 `PinMappings` 中通过 `LogicalMemoryLogicalPort(W1) : InterfaceLogicalPort(A);` 建立端口组绑定；若共享总线接口侧对多端口做了复用以节省布线，在 `MemoryBistInterface/Port` 中声明 `Function : TestPortSelect;` 端口（可与 `MemoryGroupAddress` 共用同一物理总线，但必须连续位于 LSB 或 MSB 侧，p. 521），并在对应 `PinMappings` 中写入 `TestPortSelect : 1'b0;` / `1'b1;`（单方向唯一端口可填 `x`）；
- 若同一 Cluster 混装多端口与单端口存储器，且第三方单端口物理库未写 `LogicalPort`，可用短横线占位：`LogicalMemoryLogicalPort(-) : InterfaceLogicalPort(A);` 与 `PhysicalMemoryLogicalPort(-) : LogicalMemoryLogicalPort(RW1);`（p. 530）。

---

### 2. 第二层：Logical Memory TCD（Learning 前后官方对比，`官方原文` pp. 323–327, 525–533）

Logical Memory TCD 是标准 `Core/Memory` 语法的超集，额外增加 `MemoryGroupAddressDecoding`（Usage 2）和 `PhysicalToLogicalMapping` 两个 wrapper。

#### 2.1 Before Learning（不含 P2L 的逻辑 Stub）

执行 Shared Bus Learning 之前，工程师只需准备该逻辑存储器的外部视角定义（算法、操作集、逻辑端口、地址分段计数器）：

```tcl
// [官方语法改编] 基于 Tessent MemoryBIST User's Manual v2023.1 Figure 6-6 & Figure 6-7 (pp.323-325)
// Learning 前不含 MemoryGroupAddressDecoding 与 PhysicalToLogicalMapping；未在实机运行验证。

Core(LM_32x8) {
  Memory {
    MemoryType    : SRAM;
    LogicalPorts  : 1RW;            // 单端口 SRAM；多端口（如 1R1W）才改用 SyncWR / SyncWRvcd（pp.452, 616）
    Algorithm     : SMarchCHKBcil;
    OperationSet  : Sync;           // 单端口同步存储器用 Sync；SyncWR 仅用于多端口同步存储器（p.616）
    NumberOfWords : 32;

    Port(CLK) {
      Function  : Clock;
      Direction : Input;
    }
    Port(A[4:0]) {
      Function  : Address;
      Direction : Input;
    }
    Port(D[7:0]) {
      Function  : Data;
      Direction : Input;
    }
    Port(Q[7:0]) {
      Function  : Data;
      Direction : Output;
    }
    Port(WE) {
      Function  : WriteEnable;
      Direction : Input;
    }
    Port(RE) {
      Function  : ReadEnable;
      Direction : Input;
    }

    AddressCounter {
      Function(Address) {
        LogicalAddressMap {
          ColumnAddress[0:0] : Address[0:0];
          RowAddress[3:0]    : Address[4:1];
        }
      }
      Function(ColumnAddress) { CountRange [0:1];  }
      Function(RowAddress)    { CountRange [0:15]; }
    }
  }
}
```

#### 2.2 After Learning（自动补全 P2L 并写入 `memory_tcd_outdir/` 后）

运行 Shared Bus Learning 后，Tessent 自动把下面两个块追加写入 Logical Memory TCD（`MemoryGroupAddressDecoding` + 4 个 `PhysicalToLogicalMapping`，引自官方 v2023.1 pp. 326–327, 364 原文案例）：

```tcl
// [官方原文 + 中文注释] 映射块逐字引自 Tessent MemoryBIST User's Manual v2023.1 pp.326-327, 364
// （原例已补充缺失分号）；Clock / WE / RE 按相同 Port Function 隐式广播映射，不写入 PinMappings。

Core(LM_32x8) {
  Memory {
    // ... 保留 Before Learning 中的 MemoryType / Algorithm / OperationSet / Port / AddressCounter ...

    // Usage 2：仅在垂直拼接或伪垂直堆叠时需要（纯水平拼接无需此块，p.338）
    // A[4]=0 同时选中低位水平拼接对（MSB_lower, LSB_lower）；A[4]=1 选中高位对
    MemoryGroupAddressDecoding(Address[4]) {
      Code(1'b0) : MSB_lower, LSB_lower;
      Code(1'b1) : MSB_upper, LSB_upper;
    }

    // 每颗物理 SRAM 对应一个 PhysicalToLogicalMapping 块
    // 合法 PinMappings 仅包含 PhysicalMemory{DataInput|DataOutput|Address|WriteAddress|ReadAddress|GroupWriteEnable|LogicalPort}
    PhysicalToLogicalMapping(MSB_lower) {
      MemoryTemplate     : SYNC_1RW_16x4;
      MemoryInstanceName : MSB_lower_inst; // 相对 LM_0_inst 的路径（BIRA/BISR 必需，p.364）
      PinMappings {
        PhysicalMemoryDataInput[3:0]  : LogicalMemoryDataInput[7:4];
        PhysicalMemoryDataOutput[3:0] : LogicalMemoryDataOutput[7:4];
        PhysicalMemoryAddress[3:0]    : LogicalMemoryAddress[3:0];
      }
    }

    PhysicalToLogicalMapping(LSB_lower) {
      MemoryTemplate     : SYNC_1RW_16x4;
      MemoryInstanceName : LSB_lower_inst;
      PinMappings {
        PhysicalMemoryDataInput[3:0]  : LogicalMemoryDataInput[3:0];
        PhysicalMemoryDataOutput[3:0] : LogicalMemoryDataOutput[3:0];
        PhysicalMemoryAddress[3:0]    : LogicalMemoryAddress[3:0];
      }
    }

    PhysicalToLogicalMapping(MSB_upper) {
      MemoryTemplate     : SYNC_1RW_16x4;
      MemoryInstanceName : MSB_upper_inst;
      PinMappings {
        PhysicalMemoryDataInput[3:0]  : LogicalMemoryDataInput[7:4];
        PhysicalMemoryDataOutput[3:0] : LogicalMemoryDataOutput[7:4];
        PhysicalMemoryAddress[3:0]    : LogicalMemoryAddress[3:0];
      }
    }

    PhysicalToLogicalMapping(LSB_upper) {
      MemoryTemplate     : SYNC_1RW_16x4;
      MemoryInstanceName : LSB_upper_inst;
      PinMappings {
        PhysicalMemoryDataInput[3:0]  : LogicalMemoryDataInput[3:0];
        PhysicalMemoryDataOutput[3:0] : LogicalMemoryDataOutput[3:0];
        PhysicalMemoryAddress[3:0]    : LogicalMemoryAddress[3:0];
      }
    }
  }
}
```

对照该 2×2 堆叠案例，逻辑到物理的完整连接（含隐式广播信号）一览如下：

| Logical 信号（`LM_32x8`） | `LSB_lower`（`16x4`） | `MSB_lower`（`16x4`） | `LSB_upper`（`16x4`） | `MSB_upper`（`16x4`） | TCD 表达方式 |
|---|---|---|---|---|---|
| `A[4]` | 译码 `1'b0` 选中 | 译码 `1'b0` 选中 | 译码 `1'b1` 选中 | 译码 `1'b1` 选中 | `MemoryGroupAddressDecoding(Address[4])` |
| `A[3:0]` | `A[3:0]` | `A[3:0]` | `A[3:0]` | `A[3:0]` | `PinMappings` 显式映射 |
| `D[3:0]` / `Q[3:0]` | `D[3:0]` / `Q[3:0]` | `-` | `D[3:0]` / `Q[3:0]` | `-` | `PinMappings` 显式映射 |
| `D[7:4]` / `Q[7:4]` | `-` | `D[3:0]` / `Q[3:0]` | `-` | `D[3:0]` / `Q[3:0]` | `PinMappings` 显式映射 |
| `CLK` / `WE` / `RE` | 广播 | 广播 | 广播 | 广播 | **按同 `Function` 隐式映射，不写进 `PinMappings`** |

> **P2L 输出注意事项（`官方原文` v2023.1 p. 341）**：若原始 Logical TCD 文件中混写了自定义 `Algorithm` 或 `OperationSet` 等其他配置数据，执行 P2L 生成后这些非模板数据**不会保留在输出文件中**。Siemens EDA 官方明确建议将自定义算法与操作集放在独立文件中。

#### 2.3 伪垂直堆叠（Pseudo-Vertical Stacking）写法与 4 条硬约束（`官方原文` pp. 327–334）

伪垂直堆叠指用容量为 $W \times D$ 的物理存储器，实现逻辑维度为 $(n \cdot W) \times (D / n)$ 的逻辑存储器（$n$ 通常为 2 的幂）。例如用 1 颗 `32x16` 物理 SRAM（`PM_32x16`）实现 1 颗 `64x8` 逻辑存储器（`LM_64x8`）：用逻辑高位地址 `A[5]` 选择数据通路低半段 `[7:0]` 或高半段 `[15:8]`，并通过多个 `PhysicalToLogicalMapping` **指向同一个 `MemoryInstanceName`** 来描述（pp. 329–330 原文示例）：

```tcl
// [官方原文] 摘自 Tessent MemoryBIST User's Manual v2023.1 pp.329-330
MemoryGroupAddressDecoding(Address[5]) {
  Code(1'b0) : MEM_LSB;
  Code(1'b1) : MEM_MSB;
}
PhysicalToLogicalMapping(MEM_LSB) {
  MemoryTemplate     : SYNC_1RW_32x16_RC_BISR;
  MemoryInstanceName : PM_32x16;   // 与下方 MEM_MSB 指向同一物理实例
  PinMappings {
    PhysicalMemoryDataInput[7:0]  : LogicalMemoryDataInput[7:0];
    PhysicalMemoryDataOutput[7:0] : LogicalMemoryDataOutput[7:0];
    PhysicalMemoryAddress[4:0]    : LogicalMemoryAddress[4:0];
  }
}
PhysicalToLogicalMapping(MEM_MSB) {
  MemoryTemplate     : SYNC_1RW_32x16_RC_BISR;
  MemoryInstanceName : PM_32x16;
  PinMappings {
    PhysicalMemoryDataInput[15:8]  : LogicalMemoryDataInput[7:0];
    PhysicalMemoryDataOutput[15:8] : LogicalMemoryDataOutput[7:0];
    PhysicalMemoryAddress[4:0]     : LogicalMemoryAddress[4:0];
  }
}
```

官方对伪垂直堆叠规定了 4 条硬性限制（pp. 333–334）：

1. **物理数据映射必须对称**：若物理库含 `PhysicalDataMap`，各分区内部数据位映射必须对称，否则工具无法忽略非对称映射而强制降级为 `logical` 访问粒度。
2. **未使用物理位必须位于各分区的 MSB**：例如用 `32x16` 实现 `64x7` 时，合法写法是 `[6:0]` 与 `[14:8]`（空出 bit 7 与 bit 15）；若写成 `[7:1]` 空出 LSB，则不支持 `physical` 访问粒度。
3. **配置查看时机**：`report_memory_cluster_configuration` 必须在 **`check_design_rules` 之后**执行，否则对伪垂直堆叠逻辑存储器会误报为 `logical` 级别。
4. **列修复写法限制**：伪垂直堆叠模式下，`RedundancyAnalysis/ColumnSegment/ShiftedIORange` 必须使用总线形式，不支持逗号分隔的标量端口列表。

---

### 3. 第三层：Physical Memory TCD / `.memlib` 与 `OperationSet`（`官方原文` + 实车源码核验）

Physical Memory TCD 与普通非 Shared Bus 流程完全相同（v2023.1 p. 335），通常由 Memory Compiler 直接生成。对比 *Tessent MemoryBIST User's Manual v2023.1* Appendix A（`Core/Memory`，pp. 447–452）与 Saarland University 公开的 TSMC 28nm ARM Physical IP 实车模型 `rf2_32x128_wm1.memlib`（358 行完整原件，`官方原文` / 实车源码核验）：

- **现代 `.tcd` 与旧 `.memlib` 的兼容规则（v2023.1 pp. 448, 516）**：Tessent Shell 原生兼容 LogicVision `MemoryTemplate` / `MemoryClusterTemplate` 格式并在读入时自动转译为 `Core(module_name) { Memory { ... } }` / `Core(core_name) { MemoryCluster { ... } }`；唯一硬要求是 `.memlib` 中 `MemoryTemplate(name)` 必须与内部 `CellName` 一致。
- **五大核心组成**：
  1. **顶层属性**：`MemoryType : sram | rom | dram`、`LogicalPorts : nRnWnRW`、`NumberOfWords`、`NumberOfBits`、`Algorithm`（默认 `SMarchCHKBci`）、`OperationSet`、`BitGrouping`、`DataOutStage : none | StrobingFlop`、`ShadowRead / ShadowWrite`、`ConcurrentRead / ConcurrentWrite`、`PipelineDepth`（p. 447）。
  2. **`AddressCounter`（逻辑地址到物理行/列/Bank 拆分）**：
     ```tcl
     // [实车原件摘录] sample_rf2_32x128_wm1.memlib 第 58-71 行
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
  3. **`PhysicalAddressMap` & `PhysicalDataMap`**：实车 `rf2_32x128_wm1.memlib` 第 80–143 行中 `Data[0..63]` 全部声明了反相极性 `NOT d[0..63]`，确保物理棋盘格图案准确。
  4. **`Port (...)`**：逐引脚声明 `Function`、`Direction`、`LogicalPort`、`Polarity`、`SafeValue` 及 `EmbeddedTestLogic { TestInput; TestOutput; }`。
  5. **`RedundancyAnalysis` 与 `OperationSet`**：可修复物理宏内置 `RedundancyAnalysis`（含 `RowSegment` / `ColumnSegment` / `SpareElement`）；自定义读写波形在独立的 `MemoryOperationsSpecification` 中编写，采用 snake_case 属性 **`strobe_data_out`**（并非旧资料中的 CamelCase `StrobeDataOut`）：
     ```tcl
     // [官方原文] 摘自 Tessent MemoryBIST User's Manual v2023.1 pp.615, 617, 623
     MemoryOperationsSpecification {
       OperationSet(my_custom_opset) {
         SignalPipelineStages {
           read_enable     : 0;
           write_enable    : 0;
           strobe_data_out : 0;   // 延迟比较使能拍数（若含 validData 端口则必须为 0，p.617）
         }
         Operation(Read) {
           Cycle {
             select          : on;
             read_enable     : on;
             strobe_data_out : on; // 仅在当前时钟周期有效，采样并比对输出数据（p.624）
           }
         }
       }
     }
     ```
     官方内置操作集模板位于 `<install_dir>/lib/technology/icbist/lvision/example`（v2023.1 p. 615）。

### 4. 多逻辑存储器完整对照示例（3 个 Logical Memory 共用一条共享总线，`官方语法改编`）

实际 Cluster 通常同时挂载多颗不同深度与拼接方式的逻辑存储器。下面以 1 条共享总线挂载 **3 个逻辑存储器（共 7 颗物理 SRAM）** 为例，直观展示位宽复用、差异化 `PipelineDepth`、何时需要 `MemoryGroupAddressDecoding`（Usage 2）以及最终的 Step 展开：

- **`LM_0`（16×8，1 对 1）**：1 颗 `SYNC_1RW_16x8`，`PipelineDepth = 2`
- **`LM_1`（16×8，纯水平拼接）**：2 颗 `SYNC_1RW_16x4` 拼位宽，`PipelineDepth = 2`
- **`LM_2`（32×8，2×2 水平+垂直拼接）**：4 颗 `SYNC_1RW_16x4`，`A[4]` 选高/低半区，`PipelineDepth = 4`

#### 4.1 Cluster TCD（`CLUSTER_3LM`：1 份文件覆盖 3 个逻辑存储器）

共享总线边界端口按最大成员位宽声明（地址按 `LM_2` 取 5-bit `I1_A[4:0]`，数据取 8-bit `I1_DI/DO[7:0]`，组选覆盖 3 个目标取 2-bit `I1_SEL[1:0]`）；较小的 `LM_0` 与 `LM_1` 只映射所需的低 4 位地址：

```tcl
// [官方语法改编] 对齐 Tessent MemoryBIST User's Manual v2023.1 pp.321-327, 516-533；未经过实机验证。
Core(CLUSTER_3LM) {
  MemoryCluster {
    Port(clk)       { Direction : Input; Function : Clock; }
    Port(mbist_req) { Direction : Input; Function : BistOn; }
    Port(nrst)      { Direction : Input; Function : InterfaceReset; SafeValue : 1; }

    MemoryBistInterface(I1) {
      Port(I1_SEL[1:0]) { Direction : Input;  Function : MemoryGroupAddress; }
      Port(I1_A[4:0])   { Direction : Input;  Function : Address; }
      Port(I1_DI[7:0])  { Direction : Input;  Function : Data; }
      Port(I1_DO[7:0])  { Direction : Output; Function : Data; }
      Port(I1_WE)       { Direction : Input;  Function : WriteEnable; Polarity : ActiveHigh; }
      Port(I1_RE)       { Direction : Input;  Function : ReadEnable;  Polarity : ActiveHigh; }

      // Usage 1：为 3 个逻辑存储器分配各自的组选通码
      MemoryGroupAddressDecoding(GroupAddress) {
        Code(2'b00) : LM_0;
        Code(2'b01) : LM_1;
        Code(2'b10) : LM_2;
      }

      // LM_0：16 字，只需映射共享地址低 4 位 I1_A[3:0]
      LogicalMemoryToInterfaceMapping(LM_0) {
        MemoryTemplate     : LM_16x8_SINGLE;
        MemoryInstanceName : LM_0_inst;
        PipelineDepth      : 2;
        PinMappings {
          LogicalMemoryDataInput[7:0]  : InterfaceDataInput[7:0];
          LogicalMemoryDataOutput[7:0] : InterfaceDataOutput[7:0];
          LogicalMemoryAddress[3:0]    : InterfaceAddress[3:0];
        }
      }

      // LM_1：16 字，同样映射低 4 位地址
      LogicalMemoryToInterfaceMapping(LM_1) {
        MemoryTemplate     : LM_16x8_HORIZ;
        MemoryInstanceName : LM_1_inst;
        PipelineDepth      : 2;
        PinMappings {
          LogicalMemoryDataInput[7:0]  : InterfaceDataInput[7:0];
          LogicalMemoryDataOutput[7:0] : InterfaceDataOutput[7:0];
          LogicalMemoryAddress[3:0]    : InterfaceAddress[3:0];
        }
      }

      // LM_2：32 字且流水线更深，映射全部 5 位地址，PipelineDepth 独立设为 4
      LogicalMemoryToInterfaceMapping(LM_2) {
        MemoryTemplate     : LM_32x8_2X2;
        MemoryInstanceName : LM_2_inst;
        PipelineDepth      : 4;
        PinMappings {
          LogicalMemoryDataInput[7:0]  : InterfaceDataInput[7:0];
          LogicalMemoryDataOutput[7:0] : InterfaceDataOutput[7:0];
          LogicalMemoryAddress[4:0]    : InterfaceAddress[4:0];
        }
      }
    }
  }
}
```

#### 4.2 三份 Logical Memory TCD 的结构差异（P2L Learning 后）

只有含垂直堆叠的 `LM_2` 需要 `MemoryGroupAddressDecoding`（Usage 2）；`LM_0`（1 对 1）与 `LM_1`（纯水平拼接）均不需要该块（v2023.1 p. 338）：

```tcl
// ① LM_0（1 对 1：1 颗 16x8，无 MemoryGroupAddressDecoding）
Core(LM_16x8_SINGLE) {
  Memory {
    MemoryType : SRAM; LogicalPorts : 1RW; NumberOfWords : 16;
    Algorithm  : SMarchCHKBcil; OperationSet : Sync;
    // Port(CLK, A[3:0], D[7:0], Q[7:0], WE, RE) 与 AddressCounter 略
    PhysicalToLogicalMapping(MEM_0) {
      MemoryTemplate     : SYNC_1RW_16x8;
      MemoryInstanceName : u_sram_0;
      PinMappings {
        PhysicalMemoryDataInput[7:0]  : LogicalMemoryDataInput[7:0];
        PhysicalMemoryDataOutput[7:0] : LogicalMemoryDataOutput[7:0];
        PhysicalMemoryAddress[3:0]    : LogicalMemoryAddress[3:0];
      }
    }
  }
}

// ② LM_1（纯水平拼接：2 颗 16x4 拼位宽，无 MemoryGroupAddressDecoding）
Core(LM_16x8_HORIZ) {
  Memory {
    MemoryType : SRAM; LogicalPorts : 1RW; NumberOfWords : 16;
    Algorithm  : SMarchCHKBcil; OperationSet : Sync;
    // Port(CLK, A[3:0], D[7:0], Q[7:0], WE, RE) 与 AddressCounter 略
    PhysicalToLogicalMapping(PM_LOW) {
      MemoryTemplate     : SYNC_1RW_16x4;
      MemoryInstanceName : u_sram_low;
      PinMappings {
        PhysicalMemoryDataInput[3:0]  : LogicalMemoryDataInput[3:0];
        PhysicalMemoryDataOutput[3:0] : LogicalMemoryDataOutput[3:0];
        PhysicalMemoryAddress[3:0]    : LogicalMemoryAddress[3:0];
      }
    }
    PhysicalToLogicalMapping(PM_HIGH) {
      MemoryTemplate     : SYNC_1RW_16x4;
      MemoryInstanceName : u_sram_high;
      PinMappings {
        PhysicalMemoryDataInput[3:0]  : LogicalMemoryDataInput[7:4];
        PhysicalMemoryDataOutput[3:0] : LogicalMemoryDataOutput[7:4];
        PhysicalMemoryAddress[3:0]    : LogicalMemoryAddress[3:0];
      }
    }
  }
}

// ③ LM_2（2x2 水平+垂直拼接：4 颗 16x4，需要 MemoryGroupAddressDecoding(Address[4])）
Core(LM_32x8_2X2) {
  Memory {
    MemoryType : SRAM; LogicalPorts : 1RW; NumberOfWords : 32;
    Algorithm  : SMarchCHKBcil; OperationSet : Sync;
    // Port(CLK, A[4:0], D[7:0], Q[7:0], WE, RE) 与 AddressCounter 略
    MemoryGroupAddressDecoding(Address[4]) {
      Code(1'b0) : MSB_lower, LSB_lower;
      Code(1'b1) : MSB_upper, LSB_upper;
    }
    // 后接 MSB_lower / LSB_lower / MSB_upper / LSB_upper 四个 PhysicalToLogicalMapping（同前文第 2.2 节）
  }
}
```

#### 4.3 `report_memory_cluster_configuration` 展开对照（3 个 Logical Memory / 7 颗物理 RAM）

在 `memory_access_level : physical`（或默认 `auto` 且逻辑层无 `RedundancyAnalysis`）下，3 个逻辑存储器背后的 7 颗物理 SRAM 会展开为 **4 个 Controller Steps**（对照 v2023.1 p. 353 官方表格格式）：

| Controller Step | Access Level | Logical Access Code (`I1_SEL`) | Physical Access Code (`A[4]`) | Logical Memory | 同一步并发测试的 Physical Memory |
|---|---|---|---|---|---|
| **0** | `physical` | `2'b00` | `-` | `LM_0` | `MEM_0`（1 颗 `16x8`） |
| **1** | `physical` | `2'b01` | `-` | `LM_1` | `PM_LOW`、`PM_HIGH`（2 颗 `16x4` 并发） |
| **2** | `physical` | `2'b10` | `1'b0` | `LM_2` | `MSB_lower`、`LSB_lower`（2 颗 `16x4` 并发） |
| **3** | `physical` | `2'b10` | `1'b1` | `LM_2` | `MSB_upper`、`LSB_upper`（2 颗 `16x4` 并发） |

若将 `memory_access_level` 改为 `logical`，则只展开为 **3 个 Steps**（`Step 0: LM_0`、`Step 1: LM_1`、`Step 2: LM_2`）。

**Logical Memory TCD 复用前提与面积优化边界**：

- **相同逻辑容量不代表可以共用 `MemoryTemplate`**：以上例的 `LM_0` 与 `LM_1` 为例，两者逻辑容量同为 `16×8`，但 `LM_0` 底层是 1 颗 `16×8`（1 个 `PhysicalToLogicalMapping`），`LM_1` 底层是 2 颗 `16×4` 水平拼接（2 个 `PhysicalToLogicalMapping`），Learning 后**不能**共用同一份 Logical Memory TCD。`%LM_ID%` 与 Tcl `string map` 只能解决层次化实例路径差异，无法抹平物理拼接结构差异。只有当多个逻辑存储器的**逻辑容量与端口、算法与 `OperationSet`、底层物理宏规格、堆叠拓扑以及 `MemoryGroupAddressDecoding`/`PinMappings` 映射结构全部兼容**（仅物理实例路径不同）时，才适合复用同一份 `MemoryTemplate`。
- **接口逻辑的有条件复用**：对于不并发测试、且底层物理宏规格与时序/流水线条件兼容的访问步骤，工具可按策略复用 Memory Interface 与 Virtual Memory 逻辑以缩减面积；涉及不同 `PipelineDepth` 或特殊配置时的实际复用程度，应以综合结果与工具报告为准。

---

## 二、Shared Bus Learning、校验与插入全流程脚本（`官方原文` + `官方语法改编`）

```mermaid
%%{init: {"themeVariables": {"fontSize": "16px"}, "flowchart": {"nodeSpacing": 40, "rankSpacing": 50, "padding": 16}}}%%
flowchart TB
    A["1. 准备逻辑基线<br/>Cluster TCD + Logical Stub"]
    B["2. 逻辑层校验（可选）<br/>校验接口映射与唯一选通码"]
    C["3. 物理 RAM 集成<br/>Compiler 生成并在 RTL 例化"]
    D["4. P2L 自动学习<br/>回填至 memory_tcd_outdir"]
    E["5. 物理层三项校验<br/>无遗漏 / 映射 / PipelineDepth"]
    F["6. 标准 DFT 插入与验证<br/>DftSpec + PatternsSpec"]

    A --> B --> C --> D --> E --> F
```

### 1. 阶段 A：逻辑层提前校验（可选，物理 RAM 集成前，`官方语法改编`，对齐 v2023.1 pp. 345–346 & v2023.4 pp. 2864–2866）

在物理 RAM 尚未集成、RTL 仅例化行为级/通用逻辑 RAM 模块（`LM_*`）且仅持有**原始不含 P2L 的 Logical Stub TCD** 时，先执行逻辑层校验，验证 Cluster TCD 中的 `LogicalMemoryToInterfaceMapping` 与选通码唯一性：

```tcl
# [官方语法改编] 校验命令对齐 v2023.4 p.2866；本阶段加载原始 Logical Stub，未经过实机验证。

set_context dft -rtl
read_cell_library ../tech_cells.lib

set_design_sources -format tcd_memory_cluster -y ../MEM/cluster      -extensions tcd_mem_cluster_lib
set_design_sources -format tcd_memory         -y ../MEM/logical_stub -extensions tcd_mem_lib
set_design_sources -format verilog            -y ../RTL_logical      -extensions {v vb}
read_verilog ../RTL_logical/CLUSTER.vb

set_current_design CLUSTER
add_clocks clk -period 12ns
set_design_level sub_block
set_dft_specification_requirements -memory_test on

# 仅校验设计中的通用逻辑 RAM 模块（LM_*）与 Cluster TCD 的 LogicalMemoryToInterfaceMapping
set_memory_cluster_validation_options {LM.*} -regexp \
    -logical_memory_to_interface_only
check_design_rules
```

### 2. 阶段 B：P2L 自动学习生成（物理 RAM 集成后，`官方语法改编`，对齐 v2023.1 pp. 339–341 & v2023.4 pp. 2861–2863）

在 Cluster RTL 中集成真实物理 SRAM 后，加载 Cluster TCD、**原始不含 P2L 的 Logical Stub TCD** 与 Physical TCD，触发自动学习并将回填后的完整 Logical TCD 输出至 `./memory_tcd_outdir`：

```tcl
# [官方语法改编] 核心结构与选项直接对齐 v2023.1 pp.339-341 与 v2023.4 pp.2861-2863；
# 模块命名对齐本文 2x2 闭环案例（CLUSTER / LM_32x8 / SYNC_1RW_16x4）；未经过实机验证。

set_context dft -rtl
read_cell_library ../tech_cells.lib

# 加载 Cluster TCD、原始不含 P2L 的 Logical Stub 与 Physical TCD
# 注：v2023.4 支持区分 -format tcd_memory_cluster（默认 tcd_mem_cluster_lib）与 -format tcd_memory；
# v2023.1 亦支持统一 -format tcd_memory 或显式 read_core_descriptions（p.339, p.351）
set_design_sources -format tcd_memory_cluster -y ../MEM/cluster      -extensions tcd_mem_cluster_lib
set_design_sources -format tcd_memory         -y ../MEM/logical_stub -extensions tcd_mem_lib
set_design_sources -format tcd_memory         -y ../MEM/physical     -extensions {tcd_mem_lib memlib}

set_design_sources -format verilog -y ../RTL -extensions {v vb}
read_verilog ../RTL/CLUSTER.vb

# 官方强烈建议在隔离的单 Cluster 设计上执行 Learning（v2023.1 p.350）
set_current_design CLUSTER
add_clocks clk -period 12ns
set_design_level sub_block
set_dft_specification_requirements -memory_test on

# 启用 P2L 自动学习（-generate_physical_to_logical_info 为独立开关，不带 on 参数）
# 自动在当前目录生成 <design_name>_<insertion_id>.memory_cluster_mbist_mode_init
set_memory_cluster_library_generation_options \
    -generate_physical_to_logical_info \
    -output_directory ./memory_tcd_outdir \
    -effort_level high

# check_design_rules 自动执行 init 文件、完成扁平化追踪并将更新后的 Logical TCD 写入 memory_tcd_outdir
check_design_rules
```

`set_memory_cluster_library_generation_options` 其余官方选项（v2023.4 pp. 2861–2863）：`-cluster_instances <list>`、`-init_file_name <file>`、`-original_location`（与 `-output_directory` 互斥，必须配 `-output_file_extension` 或 `-replace`）、`-effort_level {high | low}`（解决未初始化寄存器 X 态传播）、`-off`。

### 3. 阶段 C：物理层全量三项库校验（P2L Learning 后，`官方语法改编`，对齐 v2023.1 pp. 342–345 & v2023.4 pp. 2864–2866）

改加载阶段 B 产出的 **`./memory_tcd_outdir` 下已含 P2L 信息的 Logical TCD**，对照物理 RTL 执行无遗漏、端口映射连通性与 `PipelineDepth` 三项追踪校验：

```tcl
# [官方语法改编] 核心校验命令对齐 v2023.1 p.343-344 与 v2023.4 p.2866；未经过实机验证。

set_context dft -rtl
read_cell_library ../tech_cells.lib
set_design_sources -format tcd_memory_cluster -y ../MEM/cluster      -extensions tcd_mem_cluster_lib
# 关键区别：阶段 C 改读 Learning 后输出的 ./memory_tcd_outdir（而非阶段 A/B 的 ../MEM/logical_stub）
set_design_sources -format tcd_memory         -y ./memory_tcd_outdir -extensions tcd_mem_lib
set_design_sources -format tcd_memory         -y ../MEM/physical     -extensions {tcd_mem_lib memlib}
# 与 Learning 阶段保持一致，保留 Verilog 搜索路径，确保分散在多个文件的子模块可正确展开（v2023.1 p.343）
set_design_sources -format verilog -y ../RTL -extensions {v vb}
read_verilog ../RTL/CLUSTER.vb

set_current_design CLUSTER
add_clocks clk -period 12ns
set_design_level sub_block
set_dft_specification_requirements -memory_test on

# 匹配设计中的物理存储器模块名（本案例为 SYNC_1RW_16x4）
set_memory_cluster_validation_options {SYNC_1RW_.*} -regexp
check_design_rules
```

### 4. 阶段 D & E：DFT 插入、模式生成与仿真脚本（`官方语法改编`，对齐 v2023.1 pp. 350–359 & v2021.3 p. 235）

完成校验后，将完整的三层 TCD 加载进父模块或顶层芯片（如 `CORE`，内部例化 `CLUSTER`），依次执行 **阶段 D（DFT 插入与 ICL 提取）** 与 **阶段 E（测试向量生成与仿真）**：

```tcl
# [官方语法改编] 命令序列逐项对齐 Tessent MemoryBIST User's Manual v2023.1 pp.351-359
# 与 Tessent Shell User's Manual v2021.3 p.235；路径与文件名需按实际项目替换，未经过实机运行验证。

set_context dft -rtl -design_id rtl
read_cell_library ../tech_cells.lib

# --- 阶段 D：加载完整三层 TCD 并执行 DFT 插入 ---
read_core_descriptions {../MEM/cluster/CLUSTER.tcd_mem_cluster_lib \
                        ./memory_tcd_outdir/LM_32x8.tcd_mem_lib \
                        ../MEM/physical/SYNC_1RW_16x4.tcd_mem_lib}

set_design_sources -format verilog -y ../MEM/physical -extensions {v vb}
set_design_sources -format verilog -y ../RTL          -extensions {v vb}
read_verilog {../RTL/CORE.vb ../RTL/CLUSTER.vb}
set_current_design CORE

add_clocks clk -period 12ns
set_design_level chip
set_dft_specification_requirements -memory_test on
check_design_rules

# 生成 DftSpecification 并核对 Shared Bus 展开后的 Controller Step 配置
create_dft_specification -replace
report_memory_cluster_configuration

# 生成并插入 Shared Bus Assembly（控制器、虚拟存储器、粘合逻辑与 IJTAG）及提取 ICL
process_dft_specification
extract_icl

# --- 阶段 E：生成 PatternsSpecification 并运行仿真 ---
create_patterns_specification
process_patterns_specification

# 指定标准单元与物理 RAM 行为仿真模型路径后再运行仿真（命令语法对齐 tshell_user.pdf pp.235-236）
set_simulation_library_sources -v {../lib/verilog/adk.v} \
    -y ../MEM/physical -extension v
run_testbench_simulations
check_testbench_simulations
```

### 5. Cluster 初始化文件机制与 Learning 硬性限制（`官方原文` v2023.1 pp. 346–350）

运行 Learning 或 Validation 命令时，工具会自动生成 `<design_name>_<insertion_id>.memory_cluster_mbist_mode_init`，默认对 `InterfaceReset`、`BistOn`、`ConfigurationData` 施加通用初始化序列（拉低复位 + 拉高请求保持 20 拍，再释放复位保持 50 拍，使用 `add_simulation_forces` 与 `simulate_clock_pulses`，p. 347）。手工修改该初始化文件有两条硬规则：

1. **必须用内省命令替代硬编码路径**：由于验证阶段会执行快速综合导致名字变化，必须用 `get_ports` / `get_pins` / `get_modules -use_module_matching_options` 获取对象（p. 348）。
2. **非顶层/非 Cluster 边界信号需提前保活**：若向初始化文件加入了内部引脚，必须在 `check_design_rules` 前执行 `set_attribute_value <pin_port_name> -name preserve_in_flat -value "yes"`，否则扁平模型找不到该引脚（p. 348）。

**Shared Bus Learning 已知官方限制（v2023.1 p. 350）**：
- **暂不支持包含多端口存储器的 Memory Cluster**；
- 多实例同名 Cluster 若内部存储实例名依赖 Cluster 实例名，需手工在 TCD 中做 `MemoryInstanceName` 的 `%variable%` 参数化；
- 逻辑层校验要求每个选通码仅激活唯一一颗逻辑存储器（通用 RAM）。

---

## 三、`DftSpecification`、`PatternsSpecification` 与高阶工程专题

### 1. `DftSpecification` 与 `memory_access_level` 联动（`官方原文` v2023.4 pp. 4584–4586 & v2023.1 pp. 351–359）

```tcl
// [官方原文 + 中文注释] 语法与属性逐字对齐 Tessent Shell Reference Manual v2023.4 pp.4584-4586；
// 中文注释为作者补充，未经过实机运行验证。
DftSpecification(module_name, id) {
  MemoryBist {
    Controller(id) {
      // Controller 内 MemoryCluster 与 Step wrapper 互斥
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

- **`logical`**：控制器按逻辑视图工作，底层物理组合无关，整颗逻辑存储器单步测完；注意：若设为 `logical` 且底层物理 TCD 含 `RedundancyAnalysis` 而逻辑 TCD 未定义，工具会直接报错（v2023.1 p. 351）。
- **`physical`**：控制器按物理存储器粒度工作，为每颗物理 SRAM 生成虚拟存储器与 Memory BIST 接口（若同规格物理存储器不并发测试，工具仍可复用接口逻辑省面积），并忽略 Logical TCD 里的 `RedundancyAnalysis`。**注意：每颗物理存储器并不必然独占一个 Controller Step**。Step 数量由访问码分组决定：在 `MemoryGroupAddressDecoding` 中共享同一物理访问码的水平拼接物理 RAM 会归入**同一个 Step 并发测试**（v2023.1 pp. 326, 352–353）。以本文 2×2 拼接案例（4 颗 `SYNC_1RW_16x4`）为例：

  | Controller Step | 逻辑高位 `A[4]`（物理访问码） | 同一步并发测试的物理 SRAM |
  |---|---|---|
  | Step 0 | `1'b0` | `MSB_lower`、`LSB_lower` |
  | Step 1 | `1'b1` | `MSB_upper`、`LSB_upper` |

  也就是说，**Virtual Memory 数量**、**Memory BIST Interface 数量**与 **Controller Step 数量**三者并不必然相等：本例 4 颗物理 SRAM 对应 4 个虚拟存储视图，但在物理访问码分组下只需 2 个 Controller Step。
- **`auto`（Tessent Shell 默认值；旧 LogicVision 默认等效于 `logical`）**：当且仅当 Logical TCD 至少有 1 个 `PhysicalToLogicalMapping` 且**没有** `RedundancyAnalysis` 时转为 `physical`，否则回退为 `logical`。

在 `create_dft_specification` 之后执行 `report_memory_cluster_configuration` 可直接查看展开后的所有 Step、访问级别、逻辑/物理访问码与实例 ID；在 `PatternsSpecification` 中，工具会自动为含 `InterfaceReset`/`BistOn` 的集群生成 `initialize_memory_cluster` iProc（位于 `tsdb_outdir/instruments/..._shared_bus_glue_logic.pdl`）并通过 `iCall` 调用，并支持用 `freeze_step` 单测指定 Step 以及用 `MemoryClusterOptions/configuration_data(I1)` 覆盖默认配置码（v2023.1 pp. 353–359）。

### 2. BIRA/BISR 路径拼接与 `MemoryInstanceName` 参数化（`官方原文` v2023.1 pp. 360–370）

Shared Bus 开启修复时，BIRA 位于 Cluster 外的控制器内，每颗可修复物理 SRAM 会生成**两套 BISR 寄存器**（一套紧贴外部虚拟存储器捕获 BIRA 熔丝数据，一套位于 Cluster 内部物理 SRAM 旁驱动修复端，通过 BISR 链轮转同步，p. 360）。此时工具必须精确定位物理实例路径：

- **默认相对路径拼接**：完整路径 = `Cluster 实例路径` + `LogicalMemoryToInterfaceMapping/MemoryInstanceName` + `PhysicalToLogicalMapping/MemoryInstanceName`（pp. 363–364）。
- **Cluster 外部逻辑存储器**：可用 `../LM_3_inst` 向上回溯，或使用 Table 6-1 内置变量（一旦使用 `%...%` 变量，就不再自动拼接 Cluster 路径，需写全路径）：`%TOP%`、`%CLUSTER_PARENT%`、`%CLUSTER_LEAF%`、`%CLUSTER_PARENT#%`、`%CLUSTER_PARENT#_LEAF%`、`%CLUSTER_INSTANCE%`、`%LM_ID%`（pp. 365–366）。
- **免 uniquify 的 Tcl `string map` 技巧（pp. 366–370）**：当多个逻辑存储器（如 `LM_0`/`LM_1`）或 `generate` 循环复用同一 `LM_TEMPLATE` 但物理层次不同，可在 TCD 中直接写：
  ```tcl
  // [官方原文] 摘自 Tessent MemoryBIST User's Manual v2023.1 p.370
  MemoryInstanceName : "[string map {LM_0 p0 LM_1 p1} {hier0_inst/hier0_%LM_ID%_inst/mem0_inst}]";
  ```

### 3. 单 Cluster 多共享总线接口并行测试改造（`官方原文` v2023.1 pp. 371–373）

单个 `MemoryCluster` 下若声明多个 `MemoryBistInterface`，Tessent 只分配 1 个 MBIST Controller 并**串行**测试各接口。若需并行测试接口 1 与接口 2，官方标准做法是在接口 2 外新建一个纯穿通（feed-through）模块 `clusterB`，将原 Cluster TCD 拆为 `clusterA`（仅保留 `sb1`）和 `clusterB`（仅保留 `sb2`），使工具为两个模块各配 1 个独立控制器；若涉及修复，在 `clusterB` 中用 `MemoryInstanceName : %CLUSTER_PARENT%/cluster_a_inst/LM_3_inst;` 跨回原集群定位物理宏。

---

## 四、高频工程边界、实战对照与排错

### 1. 划清 `PipelineDepth`、`pipeline_cluster_*` 与 `strobe_data_out`

| 关键字 | 所在文件 / 位置 | 物理含义（`官方原文`） | 常见误区 |
|---|---|---|---|
| `PipelineDepth` | Cluster TCD `LogicalMemoryToInterfaceMapping`（默认 `0`；**覆盖**逻辑/物理库同名值，v2023.1 p. 524） | **描述既有硬件**：声明集群内部围绕该逻辑存储器的全部输入+输出流水线寄存器总级数 $P$（不含同步 RAM 自身 1 拍延迟） | 误以为设了它工具会往 RTL 插寄存器，或把总读延迟 $T$ 直接填成 $P$ |
| `pipeline_cluster_inputs` / `pipeline_cluster_outputs` | `DftSpecification/MemoryBist/Controller/MemoryCluster`（v2023.4 pp. 4584–4585） | **新插硬件开关**：设为 `on` 时在控制器与共享总线接口之间新插 1 级打拍寄存器辅助时序收敛 | 漏开导致边界组合路径过长、高频时序违例 |
| `strobe_data_out` | `MemoryOperationsSpecification/OperationSet`（`Cycle` 或 `SignalPipelineStages`，v2023.1 pp. 617, 624） | 规定单次读操作中比较器采样输出数据的时钟周期或延迟拍数 | 把外部集群流水线 $P$ 混改到底层 `OperationSet` |

### 2. 香山南湖 14nm 实战对照（`原文已核验` + `工程推导`边界）

《香山处理器南湖--DFT设计范例》（https://www.icviews.cn/semiCommunity/postDetail/5437 ，第 3.4 节）提供了两项真实高频核参考：

1. **严格区分流水线级数 $P$ 与总读延迟 $T$**：南湖 L3 DataRAM 工作在二分频门控下，总读延迟满足：
   $$\text{Read Total Cycles } (T) = \text{Pipeline Depth Cycles } (P) + \text{Setup Cycles } (S) + \text{RAM Cycles Per Operation } (C)$$
   原配图示例中前向 2 拍 + 回向 2 拍（$P = 4$）、1 拍可选 Setup（$S = 1$）、3 拍多周期 RAM 读出（$C = 3$），合计 $T = 8$。核对 Cluster TCD 的 `PipelineDepth` 时只对照 $P$（4 拍），核对 `OperationSet` / RAM 周期则单独对照 $S + C$（4 拍）。
2. **超宽存储器的硬件分片选通（`工程推导`边界说明）**：南湖将 `mbist_data` 宽度上限控制在 256-bit，面对 1380-bit `PTW_L3_RAM` 时，硬件通过 `mbist_selectOH`（复用为 `~dft_ram_hold`）独热选通信号分片访问不同数组段。该设计需通过多次选通完成超宽存储器的分片访问；具体在 TCD 中建模为多个 Logical Memory 还是其他映射方式，需结合实际生成的 TCD 确认。

### 3. 三项库校验排错清单与综合优化建议

| 校验项（v2023.1 p. 342 & v2023.4 p. 2864 `官方原文`） | 分层排查与修正路径 |
|---|---|
| **1. 无存储器遗漏 MBIST 覆盖** | 水平拼接下单个逻辑选通码可同时选中多颗物理 SRAM，排查应分四层：(a) Cluster `MemoryGroupAddressDecoding` 是否覆盖全部逻辑目标；(b) Logical `PhysicalToLogicalMapping` 是否漏列某颗物理实例；(c) 物理片选/写使能门控、初始化序列（`BistOn`/`InterfaceReset`）或 `SafeValue` 是否阻断通路；(d) 存在未初始化寄存器 X 态时检查 MBIST ack（Tessent Visualizer 追踪）或改用 `-effort_level high`。 |
| **2. `LogicalMemoryToInterfaceMapping` 与 `PhysicalToLogicalMapping` 连通一致** | 官方校验覆盖 6 条路径：`DataInput`、`DataOutput`、`Address`、`ReadAddress`、`WriteAddress`、`GroupWriteEnable`（v2023.1 p. 342）。逐一核对位宽切片索引与高低位对应，避免把 `Address[x:y]` 译码位重复写进 `PinMappings`。 |
| **3. 逻辑存储器 `PipelineDepth` 准确** | 仅追踪 Cluster 内部前向+回向纯流水线级数 $P$ 填入 `PipelineDepth`，与 RAM 自身读写周期 $S + C$ 分开核对。 |

**Shared Bus 综合面积优化建议（v2021.3 *Tessent Shell User's Manual* pp. 723, 761, 763 `官方原文`）**：Tessent 将共享总线硬件封装在 `*_tessent_mbist_*_shared_bus_assembly` 中（原文：*"you can save significant area by ungrouping their content, with the exception of the MemoryBIST controller"*）；综合阶段应**保留 `*_tessent_mbist_*_controller*` 层级**，并结合面积、时序与综合约束考虑对 Assembly 内其余子模块执行 `ungroup`。

### 4. 本地 Tessent Shell 联机语法与配置检查命令（`官方原文` v2023.1 pp. 445, 516 & v2023.4 pp. 1372, 1575, 2067, 3202）

```tcl
# [官方原文] 在本地有 License 的 Tessent Shell 中直接查询当前版本完整语法与已加载对象

# 1. 直接打印当前版本支持的完整 TCD 语法树（无需翻书猜关键字，v2023.1 pp.445, 516）
report_config_syntax Core/MemoryCluster
report_config_syntax Core/Memory

# 2. 查阅命令官方手册页（v2023.4 p.1372：用 -manual，不支持 -verbose）
help set_memory_cluster_library_generation_options -manual
help set_memory_cluster_validation_options -manual

# 3. 检视内存中已加载的 Cluster / Logical / Physical TCD 内容（v2023.4 p.1575, v2023.1 p.516）
report_config_data Core(<module_name>) -partition tcd -level 1
report_config_data Core(<module_name>)/MemoryCluster -partition tcd
report_config_data Core(<module_name>)/Memory -partition tcd

# 4. 查看解析后的 Shared Bus 各 Step 展开表（伪垂直堆叠须在 check_design_rules 后运行，v2023.1 p.334）
report_memory_cluster_configuration -tcd_memory_cluster_name <cluster_module_name> -memory_access_level auto

# 5. 将内存中已加载的指定配置 wrapper 导出为文件（v2023.4 p.3202）
write_config_data exported_cluster.tcd -wrappers Core(<module_name>) -specify_all -replace
```

---

## 五、参考信源与核验分级总表

| 编号 | 信源名称与路径 / 直达 URL | 核验范围 | 核验等级 |
|---|---|---|---|
| 1 | **Siemens EDA *Tessent™ MemoryBIST User's Manual For Use With Tessent Shell, v2023.1***（本地：`d:\context_infrastructure_learned\adhoc_jobs\userguide\tshell_mbist_user.pda`，894 页） | Chapter 6 (pp. 319–374)、Appendix A (pp. 445–452, 516–536)、Appendix B (pp. 615–624) | **官方原文（核心权威一手依据）** |
| 2 | **Siemens EDA *Tessent™ Shell Reference Manual, v2023.4***（本地：`C:\Users\BES\.codex\skills\qa_atpg\references\tshell_ref.pdf`，5,414 页） | pp. 524, 1372, 1575, 1821, 2067–2068, 2578–2579, 2861–2866, 3202, 3205, 4570–4574, 4584–4586, 5073 | **官方原文（核心权威一手依据）** |
| 3 | **Siemens EDA *Tessent™ Shell User's Manual, v2021.3***<br>https://www.lirmm.fr/~virazel/COURS/M2%20-%20HAE926E/Labs/tshell_user.pdf | pp. 89–92, 118, 148, 231, 521, 723, 761, 763 | **官方原文** |
| 4 | **Harshitha Kodali (Siemens EDA)**, *Automate Memory Test Through A Shared Bus Interface*, SemiEngineering (2022-04-12)<br>https://semiengineering.com/automate-memory-test-through-a-shared-bus-interface/ | 全文 + Figs 1–4 | **原文已核验** |
| 5 | **Prashant Seetharaman (Siemens EDA)**, *Memory Built-In Self-Test (MBIST): Advanced Techniques for SoC Design and Verification*, ASP-DAC 2025 Tutorial<br>https://www.aspdac.com/aspdac2025/archive/pdf/T3-1.pdf | 完整 57 页 PDF（Slides 21, 34–35） | **原文已核验** |
| 6 | **Saarland University `project-vortex-swish` 开源 TSMC 28nm ARM `.memlib`** (`rf2_32x128_wm1.memlib`)<br>https://gitlab.cs.uni-saarland.de/os/swish-24ws/project-vortex-swish/-/raw/edf492a55f05edd4ee38a63e42257c44a65420db/hw/models/memory/cln28hpc/rf2_32x128_wm1/rf2_32x128_wm1.memlib | 完整 358 行实车源码 | **原文已核验** |
| 7 | **半导圈 / 知乎《香山处理器南湖--DFT设计范例》（第 3.3–3.4 节）**<br>https://www.icviews.cn/semiCommunity/postDetail/5437<br>https://zhuanlan.zhihu.com/p/591264508 | 全文 + 关键电路图直接读图核验 | **原文已核验** |
| 8 | **OpenXiangShan 官方文档 *DFT / Shared-bus Design***<br>https://docs.xiangshan.cc/zh-cn/latest/integration/dft/ | 全文 | **原文已核验** |
