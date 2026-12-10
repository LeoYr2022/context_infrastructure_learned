# Tessent MemoryBIST Shared Bus TCD 文件写法与内部结构调研

## 首屏核心结论

Tessent MemoryBIST Shared Bus 架构下的 TCD（Tessent Core Description）并非单个从零手写的配置文件，而是一套由**三层 TCD 解耦描述、RTL 自动学习回填（Shared Bus Learning）与三项结构校验**共同构成的库描述体系。工程师在常规项目中只需维护或生成顶层框架，真正繁琐的物理 SRAM 拼接与层次化实例映射交由 Tessent Shell 自动追踪 RTL 完成。

| TCD 层级 | 描述对象 | 文件来源与写法方式 | 内部核心内容 | 核验状态 |
|---|---|---|---|---|
| **第一层：Memory Cluster TCD** | 包含共享总线接口的 IP 核或 Memory Cluster 模块边界 | IP 原厂交付物（如 Arm MBIF 经 `memlibGenerate` 转换）、自定义生成器（如香山 `MbistIntfTcdGen.py`），或按总线协议手工编写骨架 | 模块全局引脚、共享总线接口（`MemoryBistInterface`）、组选地址译码（`MemoryGroupAddressDecoding`）、逻辑存储器挂接与 `PipelineDepth` | **框架与流程原文已核验**；子块关键字基于 MG576062 检索摘要印证 |
| **第二层：Logical Memory TCD** | 共享总线后方可见的逻辑地址空间（`LM_*`） | **先给空壳（Stub），再自动回填**。由 `set_memory_cluster_library_generation_options` 追踪 Cluster RTL 完成 P2L 学习后，自动输出完整文件至 `memory_tcd_outdir` | 逻辑存储容量/算法参数，以及最重要的 **`PhysicalToLogicalMapping`（P2L 映射块）**，记录 `MemoryInstanceName` 与多颗物理 SRAM 的位宽/深度拼接方式 | **P2L 机制与输出目录原文已核验**；块内属性基于检索摘要印证 |
| **第三层：Physical Memory TCD** | 底层单颗物理 SRAM / Register File 宏单元（`PM_*`） | Memory Compiler 直接生成 `.memlib` 或 `.tcd_memory`；Tessent Shell 加载 `.memlib` 时自动转译，无需手写 | 端口方向/极性/Function、行/列地址计数器（`AddressCounter`）、物理行列与数据极性映射、`OperationSet`（含读采样点）与冗余修复描述 | **`.memlib` 实车结构与加载方式原文已核验**；`StrobeDataOut` 与 `RedundancyAnalysis` 基于检索摘要印证 |

> **证据边界说明**：Siemens 官方应用笔记 *Using Tessent MemoryBIST with Memory Shared Bus Interface*（AppNote MG576062）与 *Tessent MemoryBIST User's Manual* 位于商业登录墙后，无法免登录获取完整 BNF 语法页。本文对流程命令、`.tcd` 基础语法（`Core(...)`）、`.memlib` 完整物理模型以及香山南湖工程约束均基于一手原件核验；文中给出的 Cluster 与 Logical 层代码骨架综合了已核验的 `.tcd` / `.memlib` 语法约定与多路检索摘要，落盘到项目前应结合本地 Tessent 安装目录文档或自动学习产物核对关键字拼写。

---

## 一、TCD 怎么写：三步闭环与 Shared Bus Learning 工作流

Shared Bus 把原本分散在每颗 SRAM 旁边的 MBIST 接口收拢到 Cluster 边界的共享总线端口。芯片集成方往往会根据前端配置或后端物理约束自由替换底层物理 SRAM（比如用 4 颗小容量 SRAM 拼成 1 个逻辑 Cache Bank），IP 提供方不可能预先写死每颗物理 SRAM 的拼接关系。

为解决这种软硬分离，Siemens EDA 在 *Automate Memory Test Through A Shared Bus Interface*（https://semiengineering.com/automate-memory-test-through-a-shared-bus-interface/ ）和 ASP-DAC 2025 教程 *T3-1*（https://www.aspdac.com/aspdac2025/archive/pdf/T3-1.pdf ，Slide 34）中确立了「先逻辑解耦、后物理学习」的六步工作流（原文 Fig. 3）：

```mermaid
flowchart LR
    A["1. 生成或准备 Core 文件<br/>Cluster TCD + Logical TCD Stub"] --> B["2. 逻辑级 TCD 校验<br/>确认 Cluster 与 Logical 端口一致"]
    B --> C["3. Memory Compiler 生成物理 RAM<br/>输出 .memlib / .tcd_memory"]
    C --> D["4. 将物理 SRAM 集成进 Cluster RTL<br/>完成真实物理例化"]
    D --> E["5. Shared Bus Learning（P2L 自动更新）<br/>set_memory_cluster_library_generation_options<br/>追踪扁平化网表并输出至 memory_tcd_outdir"]
    E --> F["6. 物理级三项库校验<br/>set_memory_cluster_validation_options<br/>无遗漏 / 端口映射 / 流水线级数"]
```

这一流程在实际工程中有三种起点，决定了工程师真正需要动手写多少代码。

第一条路径适合**标准商业处理器 IP（如 Arm Cortex 核）**。IP 交付物通常附带描述共享总线和逻辑存储器的接口文件（如 MBIF，MBIST Information File），工程师通过工具或转换流程生成 Cluster TCD 与 Logical TCD Stub，只做总线参数核对，不手写大段引脚映射。

第二条路径适合**自研大型 CPU / NPU / AI 加速器**。当集群内有上百颗 SRAM 时，手工维护数十个逻辑存储器的映射极易出错。开源项目《香山处理器南湖--DFT设计范例》（https://www.icviews.cn/semiCommunity/postDetail/5437 ，第 3.4.1 节）展示了一种成熟的工程做法：用表格文件（`MBIST_L1.csv`、`MBIST_L2.csv`、`MBIST_L3S0.csv`–`MBIST_L3S3.csv`）统一登记 Shared Bus 到逻辑/物理 RAM 的拓扑与选通编码，再运行自研转换脚本 `MbistIntfTcdGen.py –csv MBIST_L1.csv` 批量生成 EDA 工具所需的 TCD 文件与总线配置，把人工编写收敛到一张可读的 Excel/CSV 表。

第三条路径是在 **Tessent Shell 中运行 Shared Bus Learning 完成 P2L 自动化补全**。结合已核验的《从memory interface到mbist SharedBus》（https://www.163.com/dy/article/K95MCDAE0531PW97.html ）与 *Tessent Shell User's Manual v2021.3*（https://www.lirmm.fr/~virazel/COURS/M2%20-%20HAE926E/Labs/tshell_user.pdf ，pp. 118, 148, 231, 279），完整的 Tessent Shell 加载、学习与校验脚本骨架如下：

```tcl
# 1. 建立 RTL DFT 上下文并加载设计、标准单元库及三层 TCD / memlib
set_context dft -rtl -design_id rtl1
set_tsdb_output_directory ../tsdb_outdir
read_cell_library ../library/tessent/adk.tcelllib

# 加载 Physical / Logical / Cluster 描述：.memlib 与 .tcd_memory 均走 -format tcd_memory
set_design_sources -format tcd_memory -y ../library/memory -extension memlib
set_design_sources -format tcd_memory -y ../library/cluster_tcd -extension tcd_memory
# 也可显式直接读取指定 TCD 文件
read_core_descriptions ../library/cluster_tcd/cluster_stub.tcd

read_verilog -f rtl_file_list
set_current_design my_cluster_top

# 2. 启用 Shared Bus Learning（P2L 自动学习）
# 该命令创建集群初始化配置，指示工具在进入 analysis 时将集群置为 MemoryBIST 模式
# 并通过遍历扁平化模型向各逻辑存储器施加选通码，追踪底层物理 SRAM 实例
set_memory_cluster_library_generation_options -generate_physical_to_logical_info on

# 3. 从 setup 切换至 analysis，执行电路追踪与 P2L 提取
# 成功后，回填了 PhysicalToLogicalMapping 的完整 Logical TCD 默认输出至 ./memory_tcd_outdir/
check_design_rules
set_system_mode analysis

# 4. 使用学习后的完整 TCD 做物理级三项库校验（通常在独立或后续运行中加载新目录）
# set_memory_cluster_validation_options { ... }
```

> **命令参数提示**：`set_design_sources -format tcd_memory` 与 `read_core_descriptions` 的精确用法已在 *Tessent Shell User's Manual*（pp. 231, 235, 279）原文核验；`set_memory_cluster_library_generation_options` 与默认输出目录 `memory_tcd_outdir` 已在《从memory interface到mbist SharedBus》原文核验；`-generate_physical_to_logical_info` 与 `set_memory_cluster_validation_options` 的完整开关列表请以本地 `help set_memory_cluster_*` 输出为准。

---

## 二、语法世代与文件格式基线：`.tcd` vs `.memlib`

动手查看或修改 TCD 前，必须先分清**现代 Tessent Shell `.tcd` 格式**与**早期 LogicVision 遗产 `.memlib` 格式**的写法差异，避免把两代关键字混进同一个文件。

在 *Tessent Shell User's Manual v2021.3*（p. 521，`Core(third_party_occ)` 示例）与 Saarland University 公开仓库的 TSMC 28nm ARM Memory Compiler 输出文件 `rf2_32x128_wm1.memlib`（https://gitlab.cs.uni-saarland.de/os/swish-24ws/project-vortex-swish/-/raw/edf492a55f05edd4ee38a63e42257c44a65420db/hw/models/memory/cln28hpc/rf2_32x128_wm1/rf2_32x128_wm1.memlib ）中，可以清楚看到两者的语法规律与兼容机制：

| 对比维度 | 现代 Tessent Shell `.tcd` / `.tcd_memory`（已核验） | 传统 `.memlib`（已核验，Compiler 常输出此格式） |
|---|---|---|
| **顶层容器** | `Core(<module_name>) { ... }`，内部按工具域拆分如 `Memory { ... }`、`MemoryCluster { ... }`、`Scan { ... }` | `MemoryTemplate (<cell_name>) { ... }` 或早期 `MemoryClusterTemplate (<name>) { ... }` |
| **基础词法** | 块名加圆括号参数 `Block(id) { ... }`；属性用冒号与分号结束 `key : value;`；注释支持 `//` | 同属类 Tcl/LV 块语法，`key : value;` 与花括号层级，`//` 与 `/* ... */` 注释 |
| **工具加载** | `read_core_descriptions <file>` 或 `set_design_sources -format tcd_memory -extension tcd_memory` | `set_design_sources -format tcd_memory -extension memlib`，读入内存时自动转译为 TCD 对象模型 |
| **综合后映射** | `tshell_user.pdf` p. 89 确认：进入 `-no_rtl` 网表阶段后，工具根据综合网表自动更新 TCD 与 ICL 中的端口映射与实例路径 | 仅作为源库读入 |

---

## 三、三层 TCD 内部内容逐层拆解

### 1. 第一层：Memory Cluster TCD

Memory Cluster TCD 的职责是把一个包含众多存储器的 IP 核抽象成一个标准的“总线可测黑盒/灰盒”，告诉 Tessent MBIST 控制器两件事：集群边界上有哪些引脚属于共享总线、发送什么选通编码才能切换并选中后端的某个逻辑存储器。

基于 *Tessent Shell User's Manual* 的 `Core(...)` 容器规范（`原文已核验`）及 AppNote MG576062 多路检索摘要还原的内部关键字（`仅检索摘要（未读原文）`），Memory Cluster TCD 的典型结构与字段分工如下：

```tcl
// [证据分级] 顶层 Core(...) 与 key:value; 语法来自 tshell_user.pdf p.521 原文核验；
// MemoryCluster / MemoryBistInterface / MemoryGroupAddressDecoding / LogicalMemoryToInterfaceMapping
// 属于基于 AppNote MG576062 多路检索摘要还原的结构化骨架，实操前须与本地环境核对属性拼写。

Core(u_cpu_mem_cluster) {
    MemoryCluster {
        // 1. 模块级非总线引脚（时钟、静态测试模式安全值）
        Port (clk) {
            Direction : Input;
            Function  : Clock;
        }
        Port (func_test_mode) {
            Direction : Input;
            SafeValue : 0;      // MBIST 模式下必须钳位到安全电平，避免干扰总线通路
        }

        // 2. 共享总线接口定义：绑定构成同一条 Shared Bus 的全部物理边界端口
        MemoryBistInterface (SB_IF_0) {
            Port (mbist_addr[11:0]) {
                Direction : Input;
                Function  : Address;
            }
            Port (mbist_din[63:0]) {
                Direction : Input;
                Function  : DataInput;
            }
            Port (mbist_dout[63:0]) {
                Direction : Output;
                Function  : DataOutput;
            }
            Port (mbist_wen) {
                Direction : Input;
                Function  : WriteEnable;
            }
            Port (mbist_ren) {
                Direction : Input;
                Function  : ReadEnable;
            }
            Port (mbist_array_sel[3:0]) {
                Direction : Input;
                Function  : ConfigurationData; // 或 GroupAddress，用于片选/组选不同逻辑 RAM
            }

            // 3. 组选地址译码表：定义控制码与后端逻辑存储器的对应关系
            // Shared Bus Learning 阶段工具依次下发此处的 Code，遍历网表定位物理 RAM
            MemoryGroupAddressDecoding (GroupAddress) {
                Code (4'b0000) : { LM_L1_TAG };
                Code (4'b0001) : { LM_L1_DATA };
            }

            // 4. 逻辑存储器到共享总线接口的逐一映射
            LogicalMemoryToInterfaceMapping (LM_L1_TAG) {
                MemoryTemplate    : LM_TAG_256X64; // 指向第二层 Logical Memory TCD 名称
                ConfigurationData : 4'b0000;
                PipelineDepth     : 2;             // 声明从接口到该逻辑 RAM 的往返功能流水线总级数

                PinMappings {
                    LogicalMemoryAddress[7:0]      : mbist_addr[7:0];
                    LogicalMemoryDataInput[63:0]   : mbist_din[63:0];
                    LogicalMemoryDataOutput[63:0]  : mbist_dout[63:0];
                    LogicalMemoryWriteEnable       : mbist_wen;
                    LogicalMemoryReadEnable        : mbist_ren;
                }
            }
        }
    }
}
```

Memory Cluster TCD 内部最容易配置失误的是 **`PipelineDepth`** 与 **`MemoryGroupAddressDecoding`**。`PipelineDepth` 描述的是 IP RTL 内部为了跑高频而**已经存在**的寄存器级数（往返总拍数，不含 RAM 本身读写延时）；如果实际 RTL 中某条路径插了两级打拍寄存器而 TCD 里误写为 `0`，控制器就会在错误周期采样回读数据并报 Compare Fail，必须由步骤 6 的库校验拦截。

### 2. 第二层：Logical Memory TCD

Logical Memory TCD 是连接“总线视角”与“物理芯片视角”的桥梁。ASP-DAC 2025 *T3-1* Slide 34 直接点明了它的存在意义：*"RTL defines logical memories which can be implemented with different combinations of physical memories by core integrator"*（RTL 定义逻辑存储器，而集成方可以用不同的物理存储器组合来实现它）。

在没有运行 Shared Bus Learning 之前，Logical Memory TCD 只需要一个“空壳（Stub）”，定义该逻辑空间的位宽、深度、默认测试算法（`Algorithm`）与操作时序集（`OperationSet`）。运行 `set_memory_cluster_library_generation_options` 后，Tessent 自动把解析出的底层物理切片信息以 **`PhysicalToLogicalMapping`** 块的形式回填写入 `memory_tcd_outdir/` 下的同名文件中。

在物理存储器组合到逻辑空间时，TCD 需要覆盖三种常见拓扑（概念均在 Kodali 2022 原文与 Fig. 1 核验）：

1. **水平拼接（位宽扩展，如 `LM_0 = PM_H + PM_L`）**：两颗同深度但位宽减半的物理 SRAM 并联，在 `PinMappings` 中共享同一组地址和控制线，分别切分 `LogicalMemoryDataInput[31:0]` 与 `[63:32]`。
2. **垂直拼接（深度扩展，如 `LM_4 = PM_U + PM_D`）**：两颗物理 SRAM 串联扩大寻址深度，通过逻辑高位地址做片选译码，映射到各自 `PhysicalMemoryChipEnable` 或写使能引脚。
3. **伪垂直堆叠（Pseudo-vertical stacking）**：当物理 SRAM 的物理容量**大于**某个逻辑存储器所需的地址空间时，集成方会把多组逻辑空间塞进同一颗大物理 SRAM 中，或者把大物理 SRAM 切块映射给较小的逻辑 footprint。`PhysicalToLogicalMapping` 会保留物理实例名与高位固定偏置/切片引脚映射，让控制器在不破坏其他共享区域的前提下完成测试。

```tcl
// [证据分级] 顶层结构与属性词法基于 tshell_user.pdf / .memlib 核验；
// PhysicalToLogicalMapping / MemoryInstanceName 等子块关键字基于多路检索摘要还原，
// 在标准 Shared Bus 流程中该部分由 Shared Bus Learning 自动生成至 memory_tcd_outdir/。

Core(LM_TAG_256X64) {
    Memory {
        MemoryType          : SRAM;
        NumberOfWords       : 256;
        Algorithm           : SMarchCHKBcil;
        OperationSet        : SyncWR;

        // 下方映射块在运行 P2L Learning 后由工具自动生成/更新
        PhysicalToLogicalMapping (PM_BANK_LOW) {
            MemoryTemplate     : ts28_rf2_256x32;          // 指向第三层 Physical Memory TCD
            MemoryInstanceName : u_tag_ram/u_sram_low;     // 物理宏相对 Cluster 的层次实例路径（BISR/诊断必需）

            PinMappings {
                PhysicalMemoryAddress[7:0]    : LogicalMemoryAddress[7:0];
                PhysicalMemoryDataInput[31:0] : LogicalMemoryDataInput[31:0];
                PhysicalMemoryDataOutput[31:0]: LogicalMemoryDataOutput[31:0];
                PhysicalMemoryWriteEnable     : LogicalMemoryWriteEnable;
                PhysicalMemoryReadEnable      : LogicalMemoryReadEnable;
            }
        }

        PhysicalToLogicalMapping (PM_BANK_HIGH) {
            MemoryTemplate     : ts28_rf2_256x32;
            MemoryInstanceName : u_tag_ram/u_sram_high;

            PinMappings {
                PhysicalMemoryAddress[7:0]    : LogicalMemoryAddress[7:0];
                PhysicalMemoryDataInput[31:0] : LogicalMemoryDataInput[63:32];
                PhysicalMemoryDataOutput[31:0]: LogicalMemoryDataOutput[63:32];
                PhysicalMemoryWriteEnable     : LogicalMemoryWriteEnable;
                PhysicalMemoryReadEnable      : LogicalMemoryReadEnable;
            }
        }
    }
}
```

这里 **`MemoryInstanceName`** 不可忽略。多路检索摘要反复印证：一旦在后期开启 BIRA/BISR 自动修复或将 `memory_access_level` 设为 `physical` / `auto`，工具必须依靠 `MemoryInstanceName` 精确定位 Cluster RTL 内部哪颗物理 SRAM 旁边挂接了 BISR 寄存器链，否则会在 `process_dft_specification` 阶段触发报错或修复链断链。

### 3. 第三层：Physical Memory TCD（`.memlib` / `.tcd_memory`）

第三层文件由 Foundry / Memory Compiler 直接交付，通常不需要手写。通过直接读取公开的 TSMC 28nm ARM Physical IP 模型 `sample_rf2_32x128_wm1.memlib`（358 行完整原件，`原文已核验`），可以看到 Physical Memory 文件内部精确封装了五大核心块：

1. **基本属性与算法配置**：定义 `MemoryType : SRAM;`、`LogicalPorts : 1R1W;`、`NumberOfWords : 32;`、`Algorithm : SmarchChkbvcd;`、`OperationSet : SyncWRvcd;`、`BitGrouping : 1;`、`ShadowRead / ShadowWrite` 等测试行为属性。
2. **地址计数器与行列地址拆分（`AddressCounter`）**：
   ```tcl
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
   这段信息让算法生成器能够沿物理行/列拓扑步进寻址（例如 Fast Row / Fast Column），从而准确测出物理相邻位单元之间的耦合故障，而不受逻辑地址编码打乱的影响。
3. **物理拓扑与极性扭曲映射（`PhysicalAddressMap` & `PhysicalDataMap`）**：`sample_rf2_32x128_wm1.memlib` 第 80–143 行实测显示，Physical Memory 的 `Data[0]` 到 `Data[63]` 全部标注了 `NOT d[0]` .. `NOT d[63]`（物理存储单元极性反相），而 `Data[64..127]` 为正相 `d[64..127]`。如果不通过 Physical TCD 还原物理数据极性，Checkerboard 或 March 算法写入的物理棋盘格图案在硅片阵列内部就会错乱，故障覆盖率大幅失真。
4. **物理引脚功能与测试复接描述（`Port (...)`）**：逐引脚声明 `Function`（如 `Address`、`Data`、`ReadEnable`、`WriteEnable`、`GroupWriteEnable`、`Clock`、`BISTOn`、`ScanTest`、`None`）、`Direction`、`Polarity`（`ActiveLow` / `ActiveHigh`）、`SafeValue`（如 `EMAA`、`RET1N`、`COLLDISN` 在测试期间必须保持的静态安全值），以及自带测试多路选择器时的 `EmbeddedTestLogic { TestInput; TestOutput; }`。
5. **自定义读写波形与冗余修复（`OperationSet` / `StrobeDataOut` & `RedundancyAnalysis`）**：对于异步读出或特殊多周期 SRAM，可在自定义 `OperationSet` 的对应 `Tick` 中用 `StrobeDataOut` 指定比较器采样输出数据的准确节拍；如果物理宏支持熔丝自修复，模板内还会包含 `RedundancyAnalysis` 块声明备用行（Spare Rows）、备用列（Spare Columns）与移位 I/O 映射，供 Tessent 自动生成共享的 BIRA/BISR 硬件。

---

## 四、高频工程边界与实操排错

### 1. 划清配置归属：哪些写进 TCD，哪些写进控制器选项

初学者最容易混淆「描述既有硬件的 TCD 属性」和「指示工具新插硬件的 Controller 选项」。这两类配置虽然名字里都有 Pipeline，但生效阶段和写入文件完全不同：

| 关键字 | 所在文件 / 阶段 | 物理含义 | 常见误用 |
|---|---|---|---|
| `PipelineDepth` | **Memory Cluster TCD**（`LogicalMemoryToInterfaceMapping` 内） | **只读声明** Cluster 内部功能路径上**已经存在**的流水线寄存器级数（往返总周期） | 误以为写了 `PipelineDepth : 2` 工具就会帮你往 RTL 里插 2 级寄存器 |
| `PipelineClusterInputs` / `PipelineClusterOutputs` | **Controller 配置**（如 `.etplan` 的 `MemBistControllerOptions` 或对应 `DftSpecification` 选项，`仅检索摘要印证`） | **硬件生成开关**，设为 `Yes` 时指示工具在 Shared Bus Interface 外侧的 Mux/Glue Logic 处**新插入**打拍寄存器，以缓解控制器与 Cluster 之间的时序收敛 | 漏设导致高频下从接口回读到比较器的组合逻辑太长，违例却找不到在哪加级 |
| `StrobeDataOut` | **Physical / Logical `OperationSet`**（读写波形定义块） | 规定单次读操作中第几个 Tick 采样并锁存 `DataOutput` 做期望值比对 | 把本该通过 `PipelineDepth` 解决的外部流水线延迟，硬改到底层 `OperationSet` 中导致物理模型污染 |

### 2. 总线位宽拆分与周期公式如何反向制约 TCD 写法

结合《香山处理器南湖--DFT设计范例》（https://www.icviews.cn/semiCommunity/postDetail/5437 ，第 3.4.2–3.4.3 节，`原文已核验`）的 14nm 2GHz 处理器核实战经验，有两条硬约束直接决定了 Cluster / Logical TCD 必须怎样拆分定义：

第一，**总读延迟决定有效数据采样拍数**。南湖 L3 DataRAM 工作在二分频门控时钟下，`mbist_readen` / `mbist_writeen` 需要隔拍发送，其读回采样总周期遵循以下公式（经文章配图核验）：

$$\text{Read Total Cycles } (T) = \text{Pipeline Depth Cycles } (P) + \text{Setup Cycles } (S) + \text{RAM Cycles Per Operation } (C)$$

图中示例展示了一条前向 2 拍流水线 + 1 拍可选 Setup + 3 拍多周期 RAM 访问 + 2 拍回读流水线的完整路径。撰写 Cluster TCD 时，必须先核对每个逻辑存储器前向加回向的寄存器总级数 $P$，确保与硬件门控和 `OperationSet` 中的 $C$ 严格匹配。

第二，**共享总线宽度上限逼出逻辑切片拆分**。为控制走线与面积开销，南湖将 `mbist_data` 共享总线位宽上限锁死在 256-bit；遇到位宽高达 1380-bit 的 `PTW_L3_RAM` 时，硬件侧在总线与 `sram_array` 之间加入了 `mbist_selectOH` 独热选通信号，分多次片选读写不同数据段（并在测试间隙由 `~dft_ram_hold` 钳位写使能）。对应到 TCD 中，原本一个 1380-bit 的巨型存储阵不能直接写成单颗超宽逻辑存储器，而要拆分为多个 $\le 256\text{-bit}$ 的逻辑分片或由选通码区分的逻辑目标，在 `MemoryGroupAddressDecoding` 中分配独立编码逐段测完。

### 3. Shared Bus 综合优化规则（来自官方手册原文）

*Tessent Shell User's Manual v2021.3*（pp. 723, 761, 763）专门针对 Shared Bus 给出了一条容易漏掉的综合指引：Tessent 插入共享总线逻辑时，会把 `MBIST Controller`、`Memory Interface`、`Virtual Memory` 与 `Glue Logic` 统一包进一个名为 `*_tessent_mbist_*_shared_bus_assembly` 的 Wrapper 中；在 Design Compiler 或 Genus 综合阶段，**必须保留 `*_tessent_mbist_*_controller*` 层级完整，但建议对 Assembly 内部的其余子模块（Virtual Memory 飞线与 Glue Logic）执行 `ungroup`**，让综合工具跨边界化简冗余多路复用器以大幅缩减面积。

### 4. `set_memory_cluster_validation_options` 三项校验常见排错清单

| 校验项（源自 Kodali 2022 原文） | 常见失败根因 | 排查与修正方向 |
|---|---|---|
| **无存储器遗漏测试** | RTL 中例化的某颗物理 SRAM 未在 `MemoryGroupAddressDecoding` 分配选通码，或译码组合逻辑在 MBIST 模式下屏蔽了它的片选 | 核对 `MemoryGroupAddressDecoding` 码表与 RTL 地址译码逻辑，检查静态控制引脚 `SafeValue` 是否放行了所有测试通道 |
| **Cluster 与 Logical TCD 端口映射一致** | `PinMappings` 错把高/低位宽切片反接，或 RTL 综合/修改后端口名与 TCD 声明脱节 | 对照网表确认 `LogicalMemoryToInterfaceMapping` 与 `PhysicalToLogicalMapping` 的位宽和引脚方向 |
| **逻辑存储器外围流水线级数一致** | Cluster TCD 中 `PipelineDepth` 与实际 RTL 从 Shared Bus Interface 到物理 SRAM 的总打拍拍数不符 | 用时钟门控与读回延迟公式 $P + S + C$ 核对实际往返寄存器级数，更新 `PipelineDepth` 后重新校验 |

### 5. 在本地有 License 环境下获取官方原版语法与模板的实操命令

如果工程团队已有可用的 Tessent 软件安装环境，可以用以下三条路径直接提取与当前版本完全一致的官方标准 TCD 模板，替代人工猜字段：

```bash
# 1. 直接在安装目录检索 Shared Bus 与 TCD 语法手册及自带示例工程
find $TESSENT_HOME/doc -iname "*memory*" -o -iname "*shared*"
find $TESSENT_HOME -iname "*.tcd*" -o -iname "*cluster*" | head -n 40
```

```tcl
# 2. 在 Tessent Shell 中联机查看命令全部开关与示例
help set_memory_cluster_library_generation_options -verbose
help set_memory_cluster_validation_options -verbose

# 3. 读入现有 .memlib 后导出标准 .tcd 格式，直接照抄内部块结构
set_context dft -rtl
read_core_descriptions my_sram.memlib
report_config_data -partition tcd
```

---

## 五、参考信源与核验分级总表

| 编号 | 信源名称与直达 URL | 访问与读取状态 | 核验等级 |
|---|---|---|---|
| 1 | Siemens EDA *Tessent™ Shell User's Manual, v2021.3*<br>https://www.lirmm.fr/~virazel/COURS/M2%20-%20HAE926E/Labs/tshell_user.pdf | 本地下载完整 806 页 PDF | **原文已核验** |
| 2 | Harshitha Kodali (Siemens EDA), *Automate Memory Test Through A Shared Bus Interface*, SemiEngineering (2022-04-12)<br>https://semiengineering.com/automate-memory-test-through-a-shared-bus-interface/ | HTTP 200 全文 HTML + 4 张原图 | **原文已核验** |
| 3 | Prashant Seetharaman (Siemens EDA), *Memory Built-In Self-Test (MBIST): Advanced Techniques for SoC Design and Verification*, ASP-DAC 2025 Tutorial<br>https://www.aspdac.com/aspdac2025/archive/pdf/T3-1.pdf | HTTP 200 完整 57 页 PDF | **原文已核验** |
| 4 | Saarland University `project-vortex-swish` 开源 TSMC 28nm ARM Memory Model (`rf2_32x128_wm1.memlib`)<br>https://gitlab.cs.uni-saarland.de/os/swish-24ws/project-vortex-swish/-/raw/edf492a55f05edd4ee38a63e42257c44a65420db/hw/models/memory/cln28hpc/rf2_32x128_wm1/rf2_32x128_wm1.memlib | HTTP 200 完整 358 行源码 | **原文已核验** |
| 5 | 网易订阅 / EETOP《从memory interface到mbist SharedBus》<br>https://www.163.com/dy/article/K95MCDAE0531PW97.html | HTTP 200 全文 HTML + 6 张配图 | **原文已核验** |
| 6 | 半导圈 / 知乎《香山处理器南湖--DFT设计范例》（第 3.3–3.4 节）<br>https://www.icviews.cn/semiCommunity/postDetail/5437<br>https://zhuanlan.zhihu.com/p/591264508 | HTTP 200 全文 + 关键电路图直接读图核验 | **原文已核验** |
| 7 | OpenXiangShan 官方文档 *DFT / Shared-bus Design*<br>https://docs.xiangshan.cc/zh-cn/latest/integration/dft/ | HTTP 200 全文 | **原文已核验** |
| 8 | Siemens Support Center AppNote MG576062 (*Using Tessent MemoryBIST with Memory Shared Bus Interface*)<br>https://support.sw.siemens.com/en-US/knowledge-base/MG576062 | 商业账号登录拦截 | **仅检索摘要（未读原文）** |
| 9 | Scribd 文档镜像（*Tessent AppNote Memory Shared BUS* / *Tessent MemoryBIST User's Manual*）<br>https://www.scribd.com/document/355278009/Tessent-AppNote-Memory-Shared-BUS<br>https://www.scribd.com/document/453459763/Tessent-MemoryBIST-Users-Manual | HTTP 403 / 付费墙拦截 | **仅检索摘要（未读原文）** |
| 10 | CSDN 工程笔记（`weixin_44495082` 与 `Tranquil_ovo`）<br>https://blog.csdn.net/weixin_44495082/article/details/142824558<br>https://blog.csdn.net/Tranquil_ovo/article/details/142338176 | HTTP 521 WAF / VIP 截断 | **仅检索摘要（未读原文）** |
