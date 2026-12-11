# Tessent Shared Bus TCD 与 RTL 设计映射机制全解析

> **文档成熟度等级：L3（官方手册机制核验 + 静态闭环 RTL/TCD 参考）**
> 本报告基于 Siemens 官方手册 *Tessent MemoryBIST User's Manual* (v2023.1, 894 页)、*Tessent Shell Reference Manual* (v2023.4, 5,414 页) 及 *Tessent Shell User's Manual* (v2021.3, 806 页) 核验撰写；所有 RTL 与三层 TCD 示例均通过静态语法对齐与位宽/路径一致性自检。因当前环境无商业 Tessent License，未执行 L4 级工具实机运行验证。
>
> 配套 TCD 语法与脚本指南见：[Tessent MemoryBIST Shared Bus 架构与 TCD 机制调研](./tessent_shared_bus_tcd_survey_20261209.md)。

---

## 核心结论（BLUF）

Tessent 并不会通过“手写全路径网表”把三层 TCD 硬编码到 RTL 上，而是依靠 **四重定位锚点** 分阶段完成 `Cluster TCD → Logical Memory TCD → Physical Memory TCD` 到 RTL 层次结构的动态与静态绑定：

| 层次与对象 | 主要绑定机制 | 绑定载体 / 关键属性 | RTL 侧要求 |
| :--- | :--- | :--- | :--- |
| **1. Cluster ↔ RTL 模块** | 模块名匹配 | `set_module_matching_options`、`tcd_memory_cluster_name` | RTL 中须存在与 `Core(<cluster_name>)` 匹配的共享总线簇模块 |
| **2. Cluster/Logical ↔ Physical RTL 端口** | 端口名映射 + Function 广播 | `Port(name) { Function: ... }`、`PinMappings` | Cluster 顶层端口与物理 SRAM 端口名须与 TCD `Port(...)` 一致；RTL 内部包含功能复用与地址译码逻辑 |
| **3. Cluster → Logical → Physical RTL 实例** | 相对路径分段拼接 + 动态信号追踪 | `MemoryInstanceName`（支持 `../` 与 `%...%`）、`MemoryGroupAddressDecoding`、`setup` 追踪 | Logical Memory **无需**在 RTL 中作为独立 Verilog 模块存在；`MemoryInstanceName` 串联后须指向真实物理 SRAM 实例 |
| **4. 物理硬件属性与综合后网表** | 物理宏匹配 + Gate/RTL 映射属性 | `tcd_memory_name`、`tessent_design_*`、`add_rtl_to_gates_mapping` | 综合后若模块名或总线端口展开变形，须配置 `-prefix_pattern_list` 或 Gate-to-RTL 映射 |

```mermaid
%%{init: {"themeVariables": {"fontSize": "16px"}, "flowchart": {"nodeSpacing": 40, "rankSpacing": 50, "padding": 16}}}%%
flowchart TB
    A["1. 模块锚定\nset_module_matching_options"] --> B["2. 边界端口绑定\nPort + PinMappings"]
    B --> C["3. 层次路径拼接\nCluster + Logical MemoryInstanceName"]
    C --> D["4. 动态追踪与校验\nP2L Learning + Validation"]
    D --> E["5. 物理插入与修复\nBISR 实例定位 + -no_rtl 网表映射"]
```

---

## 一、端到端静态闭环示例：RTL 与三层 TCD 映射全景

为直观展示每一条 TCD 属性如何落到 Verilog 代码上，下文构造一个 32×8 逻辑存储器（由 4 颗 16×4 单端口物理 SRAM 经 2×2 水平+垂直拼接构成）的完整映射样例。

### 1.1 芯片 RTL 层次与共享总线结构

在 RTL 设计中，共享总线簇 `CLUSTER` 实例化于顶层 `CORE` 内部（实例名 `u_cluster`）；`CLUSTER` 内部包含一个仅用于组织层次的封装 `u_lm0_wrap`（注意：Tessent 不强制要求该中间模块存在，物理 SRAM 也可直接平铺于 `CLUSTER` 内部），其下实例化 4 颗物理宏 `SYNC_1RW_16x4`。

```verilog
// ====================================================================
// 文件: rtl/shared_bus_design.v （概念结构完整示例，非实机仿真输出）
// ====================================================================
module CORE (
  input  wire       clk,
  input  wire       rst_n,
  input  wire       test_mode,
  input  wire       bist_start,
  input  wire [4:0] func_addr,
  input  wire [7:0] func_din,
  output wire [7:0] func_dout,
  input  wire       func_we,
  input  wire       func_re
);
  // Shared Bus BIST 控制器与复用外设在 DFT 插入阶段生成于 CLUSTER 外部
  wire [4:0] bist_addr_w = 5'b0;
  wire [7:0] bist_din_w  = 8'b0;
  wire       bist_we_w   = 1'b0;
  wire       bist_re_w   = 1'b0;

  CLUSTER u_cluster (
    .bist_clk  (clk),
    .bist_rst  (~rst_n),
    .scan_test (test_mode),
    .bist_en   (bist_start),
    .bist_addr (bist_addr_w),
    .bist_din  (bist_din_w),
    .bist_dout (),
    .bist_we   (bist_we_w),
    .bist_re   (bist_re_w),
    .func_addr (func_addr),
    .func_din  (func_din),
    .func_dout (func_dout),
    .func_we   (func_we),
    .func_re   (func_re)
  );
endmodule

module CLUSTER (
  input  wire       bist_clk,
  input  wire       bist_rst,
  input  wire       scan_test,
  input  wire       bist_en,
  input  wire [4:0] bist_addr,
  input  wire [7:0] bist_din,
  output wire [7:0] bist_dout,
  input  wire       bist_we,
  input  wire       bist_re,
  input  wire [4:0] func_addr,
  input  wire [7:0] func_din,
  output wire [7:0] func_dout,
  input  wire       func_we,
  input  wire       func_re
);
  // 共享总线内部 Functional / BIST 复用逻辑（Scan 旁路逻辑须置于 Cluster 内部）
  wire [4:0] mux_addr = bist_en ? bist_addr : func_addr;
  wire [7:0] mux_din  = bist_en ? bist_din  : func_din;
  wire       mux_we   = bist_en ? bist_we   : func_we;
  wire       mux_re   = bist_en ? bist_re   : func_re;
  wire [7:0] ram_dout;

  assign bist_dout = scan_test ? mux_din : ram_dout;
  assign func_dout = ram_dout;

  // 注意: lm0_wrapper 并非 Tessent 强制要求的模块，仅为展示层级拼接
  lm0_wrapper u_lm0_wrap (
    .clk  (bist_clk),
    .addr (mux_addr),
    .din  (mux_din),
    .dout (ram_dout),
    .we   (mux_we),
    .re   (mux_re)
  );
endmodule

module lm0_wrapper (
  input  wire       clk,
  input  wire [4:0] addr,
  input  wire [7:0] din,
  output wire [7:0] dout,
  input  wire       we,
  input  wire       re
);
  // 垂直译码: addr[4]==0 选通 lower 组，addr[4]==1 选通 upper 组
  wire sel_lower = ~addr[4];
  wire sel_upper =  addr[4];

  wire [3:0] q_lsb_lo, q_msb_lo, q_lsb_hi, q_msb_hi;
  reg        addr4_q;
  always @(posedge clk) addr4_q <= addr[4];
  assign dout = addr4_q ? {q_msb_hi, q_lsb_hi} : {q_msb_lo, q_lsb_lo};

  // 水平拼接: 低 4-bit [3:0] 由 u_lsb_* 承担，高 4-bit [7:4] 由 u_msb_* 承担
  SYNC_1RW_16x4 u_lsb_lo (.CLK(clk), .A(addr[3:0]), .D(din[3:0]), .Q(q_lsb_lo), .WE(we & sel_lower), .RE(re & sel_lower));
  SYNC_1RW_16x4 u_msb_lo (.CLK(clk), .A(addr[3:0]), .D(din[7:4]), .Q(q_msb_lo), .WE(we & sel_lower), .RE(re & sel_lower));
  SYNC_1RW_16x4 u_lsb_hi (.CLK(clk), .A(addr[3:0]), .D(din[3:0]), .Q(q_lsb_hi), .WE(we & sel_upper), .RE(re & sel_upper));
  SYNC_1RW_16x4 u_msb_hi (.CLK(clk), .A(addr[3:0]), .D(din[7:4]), .Q(q_msb_hi), .WE(we & sel_upper), .RE(re & sel_upper));
endmodule

module SYNC_1RW_16x4 (
  input  wire       CLK,
  input  wire [3:0] A,
  input  wire [3:0] D,
  output reg  [3:0] Q,
  input  wire       WE,
  input  wire       RE
);
  reg [3:0] mem [0:15];
  always @(posedge CLK) begin
    if (WE) mem[A] <= D;
    if (RE) Q <= mem[A];
  end
endmodule
```

### 1.2 与上述 RTL 严格对齐的三层 TCD 描述

以下三份 TCD 文件与上文 Verilog 代码形成完整闭环。其中 Physical TCD 与 Cluster TCD 需由工程师或库生成流程提供；Logical TCD 中的 `PhysicalToLogicalMapping` 由 `Shared Bus Learning` 自动回填，也可手工编写后经 `Physical Validation` 验证。

```tcl
// ====================================================================
// 第 3 层：Physical Memory TCD (SYNC_1RW_16x4.tcd)
// 依据: MemoryBIST User's Manual v2023.1, Appendix A (Core Memory)
// ====================================================================
Core(SYNC_1RW_16x4) {
  Memory {
    MemoryType    : SRAM;
    LogicalPorts  : 1RW;
    Algorithm     : SMarchCHKBcil;
    OperationSet  : Sync;
    NumberOfWords : 16;
    Port(CLK)     { Function: Clock;       Direction: Input;  }
    Port(A[3:0])  { Function: Address;     Direction: Input;  }
    Port(D[3:0])  { Function: Data;        Direction: Input;  }
    Port(Q[3:0])  { Function: Data;        Direction: Output; }
    Port(WE)      { Function: WriteEnable; Direction: Input;  }
    Port(RE)      { Function: ReadEnable;  Direction: Input;  }
    AddressCounter {
      Function(Address) {
        LogicalAddressMap {
          ColumnAddress[0:0] : Address[0:0];
          RowAddress[2:0]    : Address[3:1];
        }
      }
      Function(ColumnAddress) { CountRange [0:1]; }
      Function(RowAddress)    { CountRange [0:7]; }
    }
  }
}
```

```tcl
// ====================================================================
// 第 2 层：Logical Memory TCD (LM_32x8.tcd，含 Learning 后生成的 P2L 映射)
// 依据: MemoryBIST User's Manual v2023.1, Figure 6-6/6-7, pp. 323–327, 525–534
// ====================================================================
Core(LM_32x8) {
  Memory {
    MemoryType    : SRAM;
    LogicalPorts  : 1RW;
    Algorithm     : SMarchCHKBcil;
    OperationSet  : Sync;
    NumberOfWords : 32;
    Port(CLK)     { Function: Clock;       Direction: Input;  }
    Port(A[4:0])  { Function: Address;     Direction: Input;  }
    Port(D[7:0])  { Function: Data;        Direction: Input;  }
    Port(Q[7:0])  { Function: Data;        Direction: Output; }
    Port(WE)      { Function: WriteEnable; Direction: Input;  }
    Port(RE)      { Function: ReadEnable;  Direction: Input;  }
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
    MemoryGroupAddressDecoding(Address[4]) {
      Code(1'b0) : LSB_lower, MSB_lower;
      Code(1'b1) : LSB_upper, MSB_upper;
    }
    PhysicalToLogicalMapping(LSB_lower) {
      MemoryTemplate     : SYNC_1RW_16x4;
      MemoryInstanceName : u_lsb_lo;
      PinMappings {
        PhysicalMemoryDataInput[3:0]  : LogicalMemoryDataInput[3:0];
        PhysicalMemoryDataOutput[3:0] : LogicalMemoryDataOutput[3:0];
        PhysicalMemoryAddress[3:0]    : LogicalMemoryAddress[3:0];
      }
    }
    PhysicalToLogicalMapping(MSB_lower) {
      MemoryTemplate     : SYNC_1RW_16x4;
      MemoryInstanceName : u_msb_lo;
      PinMappings {
        PhysicalMemoryDataInput[3:0]  : LogicalMemoryDataInput[7:4];
        PhysicalMemoryDataOutput[3:0] : LogicalMemoryDataOutput[7:4];
        PhysicalMemoryAddress[3:0]    : LogicalMemoryAddress[3:0];
      }
    }
    PhysicalToLogicalMapping(LSB_upper) {
      MemoryTemplate     : SYNC_1RW_16x4;
      MemoryInstanceName : u_lsb_hi;
      PinMappings {
        PhysicalMemoryDataInput[3:0]  : LogicalMemoryDataInput[3:0];
        PhysicalMemoryDataOutput[3:0] : LogicalMemoryDataOutput[3:0];
        PhysicalMemoryAddress[3:0]    : LogicalMemoryAddress[3:0];
      }
    }
    PhysicalToLogicalMapping(MSB_upper) {
      MemoryTemplate     : SYNC_1RW_16x4;
      MemoryInstanceName : u_msb_hi;
      PinMappings {
        PhysicalMemoryDataInput[3:0]  : LogicalMemoryDataInput[7:4];
        PhysicalMemoryDataOutput[3:0] : LogicalMemoryDataOutput[7:4];
        PhysicalMemoryAddress[3:0]    : LogicalMemoryAddress[3:0];
      }
    }
  }
}
```

```tcl
// ====================================================================
// 第 1 层：Memory Cluster TCD (CLUSTER.tcd)
// 依据: MemoryBIST User's Manual v2023.1, Figure 6-5, pp. 321–327, 516–534
// ====================================================================
Core(CLUSTER) {
  MemoryCluster {
    Port(bist_clk)  { Direction: Input; Function: Clock; }
    Port(bist_en)   { Direction: Input; Function: BistOn; }
    Port(bist_rst)  { Direction: Input; Function: InterfaceReset; }
    Port(scan_test) { Direction: Input; Function: ScanTest; }
    MemoryBistInterface(if0) {
      Port(bist_addr[4:0]) { Direction: Input;  Function: Address; }
      Port(bist_din[7:0])  { Direction: Input;  Function: Data; }
      Port(bist_dout[7:0]) { Direction: Output; Function: Data; }
      Port(bist_we)        { Direction: Input;  Polarity: ActiveHigh; Function: WriteEnable; }
      Port(bist_re)        { Direction: Input;  Polarity: ActiveHigh; Function: ReadEnable; }
      LogicalMemoryToInterfaceMapping(LM_0) {
        MemoryTemplate     : LM_32x8;
        MemoryInstanceName : u_lm0_wrap;
        PipelineDepth      : 0;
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

> **Logical Memory 与 RTL 的边界说明**：Logical Memory 无需在 RTL 中对应独立的 Verilog 模块，但 Logical Memory TCD 仍须声明逻辑 `Port(...)` 以提供逻辑数据/地址/控制信号的位宽与 `Function` 锚点（v2023.1, Figure 6-6, pp. 323–325）。本例显式声明 `AddressCounter`，将 `A[0]` 映射为列地址、`A[4:1]` 映射为行地址（未显式声明时工具提供默认地址计数器机制，见 v2023.1, p. 457）。

### 1.3 静态映射关系对照表

下表总结了上述示例中 TCD 标识符与 RTL 对象的精确对应路径（工具内部实例路径从顶层模块 `CORE` 内部根实例起算）：

| TCD 声明位置 | TCD 内容 | 对应的 RTL 对象 / 工具实例路径 |
| :--- | :--- | :--- |
| Cluster TCD 顶层 | `Core(CLUSTER)` | `module CLUSTER`（顶层 `CORE` 内实例路径 `u_cluster`） |
| Cluster `Port` / `Interface Port` | `bist_clk`、`bist_addr[4:0]` 等 | `CLUSTER` 模块同名 Verilog 端口，并经 `Function` 转换为 `Interface*` 关键字 |
| Cluster `LogicalMemoryToInterfaceMapping` | `MemoryTemplate : LM_32x8;` | 引用 Logical TCD 的 `Core(LM_32x8)`（**无**对应 Verilog 模块） |
| Cluster `MemoryInstanceName` + Logical `MemoryInstanceName` | `u_lm0_wrap` + `u_lsb_lo` | 自动拼接为工具实例路径 `u_cluster/u_lm0_wrap/u_lsb_lo` |
| Logical `PhysicalToLogicalMapping` | `MemoryTemplate : SYNC_1RW_16x4;` | 引用 Physical TCD 的 `Core(SYNC_1RW_16x4)` 与 RTL 中的 `module SYNC_1RW_16x4` |

---

## 二、四大绑定机制深度拆解

### 2.1 机制一：模块匹配与工具属性注入（Module Matching）

Tessent 在读取设计与库文件后，并不直接根据 TCD 文件名匹配 RTL，而是依赖 `Core(<name>)` 中的模块名与设计中的 Verilog `module` 建立联系。

- **触发时机**：根据 *Tessent Shell Reference Manual* (v2023.4, pp. 2875–2876)，命令 `set_module_matching_options` 配置的匹配规则会在执行 `set_current_design`、处于展开状态下的 `set_context` 或 `extract_icl` 时自动生效。
- **注入属性**：匹配成功后，工具会在设计模块与实例上打上两类核心内部属性，供后续所有 Shared Bus Learning、校验与 DFT 插入流程索引：
  - `tcd_memory_cluster_name`：标识 RTL 模块对应哪一个 `Core(<cluster_name>)` 的 `MemoryCluster`。
  - `tcd_memory_name`：标识底层叶子模块对应哪一个 Physical Memory TCD（`Core(<phys_name>)`）。
- **变体与后缀处理**：
  - 综合工具生成的模块唯一化后缀（Uniquification Suffix，如 `_0`、`__1`）会自动识别，无需手工罗列。
  - 若综合网表为模块名添加了前缀，需显式配置 `-prefix_pattern_list`；若存在定制重命名，需传入 `-module_name_map_list`。
  - 需要按类型限定匹配范围时，可使用 `-format {all | icl | tcd_bscan | tcd_scan | tcd_fusebox | tcd_memory | tcd_memory_cluster}` 过滤（v2023.4, p. 2876）。

```mermaid
%%{init: {"themeVariables": {"fontSize": "16px"}, "flowchart": {"nodeSpacing": 40, "rankSpacing": 50, "padding": 16}}}%%
flowchart TB
    A["Core(CLUSTER)\n与 Core(SYNC_1RW_16x4)"] --> B["set_module_matching_options\n自动去重后缀或匹配前缀"]
    B --> C["set_current_design\n展开 Verilog 层次"]
    C --> D["RTL 模块绑定属性\ntcd_memory_cluster_name"]
    C --> E["物理宏绑定属性\ntcd_memory_name"]
```

### 2.2 机制二：边界端口对齐、关键字接力与 Function 隐式广播

TCD 只在两端声明真实或抽象端口名（Cluster TCD 声明接口物理端口，Logical TCD 声明逻辑存储器端口，Physical TCD 声明 SRAM 物理端口），再通过 `Function` 与关键字在 `PinMappings` 中接力传递，**`PinMappings` 中不直接写入原始 RTL 端口名**（v2023.1, pp. 321, 528, 531, 534）。

1. **三层端到端端口绑定链路（7 步接力）**：
   以本文 8-bit 写数据输入为例，真实信号经过以下完整链条穿透三层 TCD：
   `RTL CLUSTER.bist_din[7:0]` → 同名绑定 `MemoryBistInterface/Port(bist_din[7:0])` → 由 `Function: Data` 与 `Direction: Input` 解析为接口抽象关键字 `InterfaceDataInput[7:0]` → 经 Cluster `PinMappings` 映射给 `LogicalMemoryDataInput[7:0]`（锚定至 Logical TCD 中 `Function: Data` + `Direction: Input` 的逻辑端口 `D[7:0]`） → 经 Logical TCD `PhysicalToLogicalMapping` 切片映射给 `PhysicalMemoryDataInput[3:0]` → 锚定 Physical TCD `Port(D[3:0])` → 同名绑定到 `RTL SYNC_1RW_16x4.D[3:0]`。
2. **RTL 端口命名规则与全局端口去重**：
   - `MemoryCluster/Port(port_name)` 仅允许使用 `Function` 取值：`None`、`Clock`、`ScanTest`、`BistOn`、`InterfaceReset`（v2023.1, p. 517）。
   - `MemoryBistInterface/Port(port_name)` 允许使用 `Function` 取值：`None`、`MemoryGroupAddress`、`WriteAddress`、`Address`、`ReadAddress`、`InterfaceReset`、`ConfigurationData`、`TestPortSelect`、`Data`、`Clock`、`WriteEnable`、`ReadEnable`、`GroupWriteEnable`（v2023.1, pp. 520–521）。
   - 注意：**Cluster 与 Interface 端口均不支持 Verilog 转义标识符（Escaped identifiers）**，且若某个接口端口已在 `MemoryCluster` 层以 `Clock`、`InterfaceReset` 等全局功能声明，则无需在 `MemoryBistInterface` 中重复声明（v2023.1, pp. 517, 520）。
3. **`PinMappings` 只写数据与地址切片，控制信号按 Function 隐式广播**：
   - 根据 *Tessent MemoryBIST User's Manual* (v2023.1, pp. 326, 528–534)，两层 `PinMappings` 均只处理位宽可能拆分或重排的信号（数据、地址、组写使能）及多端口绑定，但可用属性分属不同层级：
     - **Cluster 层（`LogicalMemoryToInterfaceMapping/PinMappings`，p. 528）**：右侧使用 `InterfaceDataInput` / `InterfaceDataOutput` / `InterfaceAddress` / `InterfaceWriteAddress` / `InterfaceReadAddress` / `InterfaceGroupWriteEnable`；多端口场景额外支持 `LogicalMemoryLogicalPort : InterfaceLogicalPort` 与 **`TestPortSelect`**（用于驱动多端口复用选择端）。
     - **Logical 层（`PhysicalToLogicalMapping/PinMappings`，p. 529）**：仅包含 `PhysicalMemory*` 到 `LogicalMemory*` 的映射（含多端口 `PhysicalMemoryLogicalPort : LogicalMemoryLogicalPort`；混合不同端口类型物理宏时用 `-` 占位），**不包含 `TestPortSelect`**。
   - **Clock、WriteEnable、ReadEnable 不写入 `PinMappings`**。工具假定同一 Cluster 或 Logical Memory 内的控制与时钟信号存在硬件广播拓扑，自动按照两边 `Port` 的 `Function` 属性完成隐式关联（例如 Cluster 侧 `Function: WriteEnable` 连接到物理 SRAM 侧 `Function: WriteEnable`）。
   - 若多颗物理 SRAM 的写使能端命名不同（如一颗叫 `WE`，另一颗叫 `WEN_N`），只要各自在 Physical TCD 中均将 `Function` 标为 `WriteEnable`，工具即可通过 `Function` 自动配对，但需要配合 `Polarities` 或极性属性确保逻辑正确。

### 2.3 机制三：层次路径拼接与多共享总线参数化定位

由于 Logical Memory 在 RTL 中不是一个独立模块，从 Cluster TCD 到物理 SRAM 实例的路径采取**两段式拼接规则**（v2023.1, pp. 329–330, 360–373）：

1. **标准相对拼接规则**：
   - 物理实例完整工具路径 = `<Cluster RTL 实例路径>` + `<Cluster TCD MemoryInstanceName>` + `<Logical TCD MemoryInstanceName>`（工具实例路径自芯片顶层内部根实例起算，不含顶层模块名 `CORE`）。
   - 如本文第 1 节示例：`u_cluster` + Cluster TCD 的 `u_lm0_wrap` + Logical TCD 的 `u_lsb_lo` = `u_cluster/u_lm0_wrap/u_lsb_lo`。
   - 若物理 SRAM 直接平铺在 `CLUSTER` 模块顶层（没有 `u_lm0_wrap` 层），可将 Cluster TCD 侧的 `MemoryInstanceName` 省略或置空，直接由 Logical TCD 指定物理实例名。
   - 当存在跨层级或兄弟子模块引用时，路径字符串支持 `../` 上溯（v2023.1, p. 526）。
2. **共享 Logical TCD 模板与 BIRA/BISR 路径变量**：
   - 若多个逻辑存储器共享同一份 Logical Memory TCD 模板，或用于多组并行的 Shared Bus 接口（例如将 256-bit 簇拆为 `clusterA` 与 `clusterB` 并行测试），可在 `MemoryInstanceName` 中使用路径变量替代硬编码层次（v2023.1, pp. 360–373）：
     - `%TOP%`：从设计根层次（芯片顶层内部根实例）开始指定完整实例路径，用于跳过默认的 Cluster 路径前置拼接，**不会**展开为顶层模块名；例如 `%TOP%/u_cluster/u_lm0_wrap/u_lsb_lo` 展开为 `u_cluster/u_lm0_wrap/u_lsb_lo`（v2023.1, p. 365 Table 6-1）。
     - `%CLUSTER_PARENT%` / `%CLUSTER_LEAF%` / `%CLUSTER_INSTANCE%`：簇的父级路径、叶子实例名或完整路径
     - `%CLUSTER_PARENT#%` / `%CLUSTER_PARENT#_LEAF%`：向上溯源第 `#` 级父层次
     - `%LM_ID%`：对应 `LogicalMemoryToInterfaceMapping(lm_id)` 中的逻辑实例 ID（支持搭配 Tcl `[string map {...} {...}]` 动态替换字符）
   - **关键约束**：一旦在 Logical TCD 的 `MemoryInstanceName` 中使用了任意 `%...%` 变量，Tessent 将**关闭自动前置拼接 Cluster 路径的默认行为**，改由变量展开后的路径直接定位实例（v2023.1, pp. 365, 532–533）。
   - **BIRA/BISR 物理修复定位**：对于可修复的物理 SRAM，MemoryBIST 插入阶段会在每个可修复物理存储器旁放置两级 BISR 寄存器：外部寄存器位于共享总线模拟逻辑（Memory Emulation Logic）旁，内部寄存器则必须沿拼接后的完整实例路径精确放置在物理 SRAM 附近（v2023.1, p. 360）。

### 2.4 机制四：动态逻辑追踪与静态校验闭环

TCD 与 RTL 是否真正一致，最终通过 **Shared Bus Learning（动态逻辑追踪）** 与 **Memory Cluster Validation（静态+动态校验）** 确认（v2023.1, pp. 340–349；v2023.4, pp. 2861–2866）：

1. **展平设计与初始化协议执行**：
   - 运行 `set_memory_cluster_library_generation_options -generate_physical_to_logical_info` 后，`check_design_rules` 会自动把设计推入 `analysis` 并生成设计展平模型（Flat Model）。
   - 工具默认生成并读取 `<design_name>_<insertion_id>.memory_cluster_mbist_mode_init`，通过 `add_simulation_forces` 与 `simulate_clock_pulses`（默认 20 / 50 个时钟周期序列）激活 BIST 模式，随后确认响应就绪状态（v2023.1, pp. 346–347）。
   - 由于校验流程会执行 quick-synthesis 导致综合后名称改变，手工编辑初始化文件时需使用 `get_ports` / `get_pins` / `get_modules -use_module_matching_options` 查找对象；至于 `preserve_in_flat`，仅针对无法自动保留的非顶层/非边界内部信号（v2023.1, p. 348）：

| 初始化文件引用的信号类型 | 展平保留行为 | 处理方式（v2023.1, p. 348） |
| :--- | :--- | :--- |
| 顶层 Primary Input | 默认自动保留 | 通常无需额外设置 `preserve_in_flat` |
| Cluster 模块边界引脚 | 默认自动保留 | 通常无需额外设置 `preserve_in_flat` |
| 初始化新增的内部节点（非 Primary Input 且非 Cluster 自身端口） | 不会自动保留，展平报错不存在 | 在生成默认初始化文件后（`set_memory_cluster_library_generation_options` 或 `set_memory_cluster_validation_options` 之后）且 `check_design_rules` 之前执行 `set_attribute_value <pin_port_name> -name preserve_in_flat -value "yes"` |

2. **组选码追踪与输出人工核验要求**：
   - 官方手册证实的核心追踪机制如下（v2023.1, pp. 340–341）：在展平设计模型上，工具加载初始化序列进入 MemoryBIST 模式后，依次对每个逻辑存储器施加对应选通码并沿展平网表向下追踪，识别物理存储器实例及其堆叠配置（Stacking Configuration），随后将提取出的 `PhysicalToLogicalMapping` 回填至 Logical Memory TCD，并默认输出到当前工作目录下的 `memory_tcd_outdir/`（文件名与原始 Logical Memory TCD 相同）。
   - 说明：官方用户手册未公开底层仿真激励逐 bit 对比的具体内部算法实现，仅描述上述“选通码施加—展平网表追踪—物理实例与堆叠识别”流程（超出此范围的逐 bit 反推实现仅属工程推导）。
   - **P2L 输出人工检查提示（v2023.1, p. 341）**：生成完成后必须人工审阅输出文件内的 `PhysicalToLogicalMapping` 是否完整；若受 Shared Bus Learning 限制条件影响，输出中可能缺少 `MemoryInstanceName` 属性，须对照 *Shared Bus Learning Assumptions and Limitations* 排查并手工补齐；此外，原始 Logical Memory TCD 中若混写了自定义 `Algorithm` 或 `OperationSet` 等非模板配置，P2L 输出文件不会保留这些数据。
3. **工具能力边界提示**：
   - v2023.1 版本的 Shared Bus Learning 暂**不支持多端口共享总线簇**（Multi-port memory clusters），此类结构需直接采用人工编写加校验方式完成验证（v2023.1, p. 350）。

---

## 三、综合后网表（`-no_rtl`）映射机制

在部分后端或门级插入流程中，物理综合工具（如 Design Compiler 或 Genus）会对设计执行模块名变更、总线拆散（Bit-blasting，例如 `bist_addr[4:0]` 展开为 `bist_addr_4_` .. `bist_addr_0_`）或层次扁平化。此时 TCD 中保留的依然是 RTL 级命名，无法直接按字面匹配门级网表。

根据 *Tessent Shell User's Manual* (v2021.3, pp. 89–92)，Tessent 通过以下机制桥接 RTL 级描述与综合后网表：

1. **双源属性记录与映射表生成**：
   - 工具支持读取预先提取的 RTL 视图与综合后网表，通过 `set_current_design`、`update_icl_attributes_from_design` 与 `write_design` 更新内部三项核心映射属性：
     - `tessent_design_instance`：记录综合后门级实例名
     - `tessent_design_gate_ports`：记录展开或改名后的门级端口名
     - `tessent_design_rtl_ports`：记录原始 RTL 端口名
2. **综合命名规则自动适配**：
   - 工具内置了对 Synopsys DC（遵循 `change_names -rules verilog` 规则）以及 Cadence Genus 默认改名规律的识别逻辑，能够自动把散开的单 bit 门级端口重组回 TCD 中的向量端口（如 `bist_din[7:0]`）。
   - 若工程使用了非标准命名脚本，可通过 `add_rtl_to_gates_mapping` 手工补充 RTL 与门级模块/端口映射，并用 `report_rtl_to_gates_mapping` 核对最终绑定结果（v2021.3, pp. 90–92）。

---

## 四、常见映射失效排查矩阵

| 故障现象 | 最可能的绑定断裂层 | 关键排查动作 | 手册依据 |
| :--- | :--- | :--- | :--- |
| **Cluster 或物理 SRAM 无法识别** | 机制一：模块匹配失效 | 运行 `get_modules -use_module_matching_options` 检查模块是否挂载 `tcd_memory_cluster_name` / `tcd_memory_name`；综合网表需核对 `-prefix_pattern_list` | v2023.4 pp. 2875–2876 |
| **Learning 无法进入 BIST 模式或追踪中断** | 机制四：初始化与展平丢失 | 检查 `<design>_<id>.memory_cluster_mbist_mode_init` 中 `BistOn`/`InterfaceReset` 激励序列；对非 Primary Input 且非 Cluster 自身端口的内部新增节点设置 `preserve_in_flat = "yes"` | v2023.1 pp. 347–348 |
| **某个物理分片漏出 P2L 或数据全 X** | 机制二/三：选通译码或控制极性冲突 | 核对 `MemoryGroupAddressDecoding` 位切片与 RTL 译码条件是否一致；检查 `WriteEnable`/`ReadEnable` 的 `Function` 归属与极性；确认 `ScanTest` 旁路逻辑置于 Cluster 内 | v2023.1 pp. 314–318, 326 |
| **P2L 校验报路径不存在或 BISR 无法定位** | 机制三：`MemoryInstanceName` 拼接错误 | 验证 `Cluster` 与 `Logical` 两级 `MemoryInstanceName` 拼接后是否存在双写层级；检查使用 `%...%` 后是否忘记补全前置层次 | v2023.1 pp. 360–373, 532 |
| **门级 `-no_rtl` 流程报端口宽度/名称不匹配** | 第三节：综合后向量展开未对齐 | 执行 `report_rtl_to_gates_mapping` 核查向量端口映射；必要时通过 `add_rtl_to_gates_mapping` 显式补全 | v2021.3 pp. 89–92 |

---

## 五、参考资料与证据溯源

| 资料名称 | 版本与范围 | 本报告采信的页码与内容 |
| :--- | :--- | :--- |
| *Tessent MemoryBIST User's Manual for use with Tessent Shell* | v2023.1 (894 pp.) | pp. 314–318（Cluster 内外部硬件边界）、pp. 319–374（第 6 章 Shared Bus 架构、2×2 拼接、P2L Learning、BIRA/BISR 路径参数化与多总线并行）、pp. 445–457（Core Memory TCD 与默认地址计数器说明）、pp. 516–536（MemoryCluster 与 Logical TCD BNF 语法）、pp. 615–624（OperationSet） |
| *Tessent Shell Reference Manual* | v2023.4 (5,414 pp.) | pp. 2861–2866（`set_memory_cluster_library_generation_options` 与 `set_memory_cluster_validation_options`）、pp. 2875–2876（`set_module_matching_options` 与 `tcd_memory_*` 属性） |
| *Tessent Shell User's Manual* | v2021.3 (806 pp.) | pp. 89–92（`-no_rtl` 门级映射、`tessent_design_*` 属性与 `add_rtl_to_gates_mapping`） |
