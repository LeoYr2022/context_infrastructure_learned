# Tessent MemoryBIST 低功耗设计：三条约束、一个缺口与落地流程

**结论：先分电源岛，再设单步预算，最后排 TestStep 批次；`max_power_per_step` 不是芯片功耗预算。**

Tessent MBIST 的低功耗能力，不能用一个 `max_power_per_step` 概括。它由三条互不替代的约束组成：电源域与 power-domain island 决定 controller 的物理归属；`max_power_per_step` 限制单个 controller 单个 step 的存储器估算功耗；TestStep 与 pattern 决定跨 controller 的并发。在多数项目里，真正决定芯片是否过 IR-drop 的，是第三条约束加上工具不建模的时钟树、功能逻辑和供电网络。

只设 `max_power_per_step` 会在两个地方漏算：同一时刻其他 controller 的功耗，以及 memory 以外的电路。推荐的顺序是，先按电源岛分 controller，再按单步预算拆 memory group，最后按电源轨预算排 TestStep 批次。降频放在最后：在固定电压、总访问次数与翻转率下，降频只降低周期平均动态功耗，动态总能量近似不变、漏电能量随测试时长增加，单次有效时钟沿内的瞬态电流尖峰也未必等比下降，还会损失系统周期速度下的 AC 参数故障覆盖（p.771–772）。

依据是 [Siemens EDA Tessent™ MemoryBIST User’s Manual for Use With Tessent Shell](../../adhoc_jobs/userguide/tshell_mbist_user.pda)，v2023.1，Document Revision 28，894 页。下文页码均为 PDF 物理页。手册事实为 L2；本地 Python 只验算分批算例；未运行 Tessent，未做功耗、IR-drop 或 UPF 仿真。工程推断单独标注。

> 前序速查版见 [Tessent MBIST 低功耗设计：从电源岛到测试批次](./tessent_mbist_low_power_20261212.md)。本文补全机制、边界和外部证据。

## 1. 先把“低功耗”拆成三个问题

同一个词在项目里经常指三件不同的事。它们的最优动作不同，甚至会互相冲突。

| 问题 | 典型症状 | 手册能提供什么 | 手册不覆盖什么 |
|---|---|---|---|
| 测试并发功耗与 IR-drop | 多个 controller 同时跑，局部电源轨塌陷；功能逻辑和时钟树仍在翻转 | 按 memory 读写均值估算的单步预算、TestStep 并发控制、PSRT controller group | controller 自身、时钟树、功能逻辑、封装与 PDN；瞬态电流峰值与动态 IR-drop |
| 低功耗结构的可测性 | 多电源域、power gating、retention、isolation、level shifter 在测试模式下行为不对 | UPF/CPF 分岛、每域 BISR chain、PMU 握手、IclPorts 静态控制 | isolation/level shifter/retention 的自动验证；断电与唤醒序列 |
| 修复与上电功耗及超时 | 多域上电时重复加载 BISR；超时或断链误放行；fuse 编程电压切换 | 按域使能 BISR、只清所选链、修复时间上下界公式、Done/Go 与超时检测、post-repair 分 clock group 断电 | 上电浪涌、PMU 系统超时裕量、跨域异步接口的 STA 约束（默认 false path） |

先确认要解决哪一类。为了降低并发平均功耗而减少并发度，会增加测试时间；为了加速上电修复而细分 power domain，会增加 BISR chain、寄存器和布线。三类目标需要分别建表，不能共用一套“低功耗”结论。

## 2. 约束一：电源域边界是硬约束

### 2.1 手册事实

MemoryBIST 把 power domain 作为 controller 分区的因素之一，和功耗、物理位置、测试时间并列（p.66）。真正限制 controller 归属的是 power-domain island：当一个 power domain 位于另一个 power domain 内部时，会形成 island；controller 只能测试同一 domain 或同一 island 内的 memory，跨 island 会拆成不同 controller（p.67）。这样做的目的是避免 BIST 信号跨电源域边界。

CCR3 把这条规则写得更完整：同一 controller group 内的 memory，physical region、clock domain、power domain、memory cluster 必须完全一致（p.91）。如果多端口 memory 由多个 clock domain 驱动，它归到最快频率的 clock domain（p.91）。

UPF/CPF 通过 `read_upf` 或 `read_cpf` 读入；`report_memory_instances` 会显示每个 memory 的 `power_domain_island`（p.67–68）。BISR 另有一套 domain 概念：默认所有可修复 memory 在同一个 power domain、只有一条 BISR chain；多 domain 需要多条 chain（p.185）。BISR 的 `bisr_power_domain_name` 可以和 MBIST 的 island 不同，后文第 5.4 节单独讲。

### 2.2 工程含义

电源域边界不是“优化项”，而是“能不能共用一个 controller”的前置条件。一个域里只有两颗小 SRAM，也仍然要为一个 controller 付面积；反过来，把一个 controller 跨域复用，工具不会允许，因为测试信号要穿过 isolation 和 level shifter，测试模式下这些单元未必打开。

controller 数量由此构成第一个规划杠杆。一般趋势是：合并为较少 controller 通常有利于压缩控制器逻辑面积和静态漏电（工程推断），但宏更容易排进串行 step、拉长单控制器运行时间；拆分为较多 controller 提高了潜在并行度，但并发功耗与控制开销往往随之上升。这并非单调确定关系：实际面积、静态/动态功耗与测试时间还共同取决于物理聚类跨度（跨距过大可能拉长总线并引入流水线或本地比较器开销，此为工程推断；物理聚类与比较器/流水线相关参数见 p.75、p.80–81）、比较器与 BIRA 共享结构，以及供电预算是否允许这些 controller 在同一 `TestStep` 并发运行。这个权衡和外部研究里的 memory grouping 同构：分组越粗，局部控制逻辑通常越省，但功率与测试时间的联合调配越受限（EWDTS 2015；NG-RES 2026）。

电源域还会影响测试时钟。每个域的主时钟必须在测试模式下可控可达；若 memory clock path 上存在 clock gating cell 或多路选择器，需检查测试时钟可控性与 DRC 追踪结果，根据实际门控/选通结构决定是否使用 `add_dft_clock_enables`、`add_dft_control_points` 或 `add_dft_clock_mux`（p.44），并非只要存在门控单元就无条件追加命令。如果测试时该域处于 power gating 关断态，controller 和 memory 都无法工作，必须先由 PMU 或测试序列把域唤醒。

### 2.3 检查清单

| 检查项 | 目的 | 手册依据 |
|---|---|---|
| 读入 UPF/CPF，逐宏核对 `power_domain_island` | 确认工具分岛与设计意图一致，域名不能代替岛标识 | p.66–68 |
| 检查嵌套 domain 和 always-on 区域 | 嵌套会拆 controller；always-on 区域常放 BISR/fuse controller 和 PMU，MBIST controller 与 repair register 跟随 memory 域 | p.67、p.186；Semiengineering 2013 |
| 检查每个域的测试时钟与 clock gating | 时钟不可达或门控关闭，MBIST 跑不起来 | p.44 |
| 检查跨域 BISR 控制信号 | `toBisrSi_Gx`、`bisrClk_Gx`、按组配置的 `PowerDomainGroupEnable_<pdg>`（示例总线 `PwrDomGrpEn`）等跨域信号需要 isolation/level shifter | p.209、p.230–231；工程推断 |
| 检查测试模式下 isolation 的 clamp 值 | 未选中域的 X 不能传播到活动域 | 手册不覆盖；需 UPF 仿真 |

### 2.4 工具缺口

UPF/CPF 在这里只用于分区和 BISR 归属。手册没有说 MemoryBIST 会检查 isolation cell、level shifter、retention register 或 power switch 的测试模式行为。`report_memory_instances` 给出的是 `power_domain_island`，不是电源意图的完整性证明。低功耗结构的验证要另做 UPF-aware 仿真和静态检查。

## 3. 约束二：`max_power_per_step` 到底限制了什么

### 3.1 手册事实

SCR10 要求 memory group 的划分不超过 `max_power_per_step` 和 `max_memories_per_step`。这两个参数在 `DefaultsSpecification/DftSpecification/MemoryBist` 里设置。功耗只按 memory 的 `MilliWattsPerMegaHertz` 乘以 clock domain 频率估算，不含 controller 本身，也不含周围功能逻辑（p.92）。手册明确提醒，大 clock domain 的功能逻辑功耗可能显著，测试时可能需要关闭功能逻辑（p.93）。

`max_power_per_step` 默认 500 mW；`max_test_time_per_controller` 默认 500 ms；`max_memories_per_step` 默认不限（p.42）。p.43 的示例把 `max_power_per_step` 设为 250 mW，这是示例值，不是默认值。

`MilliWattsPerMegaHertz` 是 memory 读功耗和写功耗的平均值，通常来自 memory 供应商 datasheet。默认 `auto` 用下面的公式估算（p.453）：

```text
mW/MHz = b * (0.0004 + c * 0.00008)
b = bits per word (NumberOfBits)
c = number of columns or column mux option (列数或列复用选项，非除法；由 ColumnAddress 的 CountRange 推导)
```

`memlibCertify` 不验证功耗系数的准确性（p.884），因此不能依靠库认证结果保证功耗模型可信。`auto` 只是合法的粗估算，不是验证结果；项目应单独核对供应商数据及工具实际采用的系数。

### 3.2 这个数字代表什么

| 它是什么 | 它不是什么 |
|---|---|
| 单个 controller 单个 step 内 memory group 的估算平均功耗 | 芯片电源轨的总预算 |
| memory 读/写平均功耗乘以 clock domain 频率 | 瞬态峰值、di/dt、IR-drop |
| 用于拆 memory group 的静态约束 | controller、时钟树、功能逻辑、IO 的功耗 |
| 一个可配置的分组阈值 | PVT、读写模式、地址翻转率的精确模型 |
| 按 library 系数乘频率得到的估算值 | 经过 `memlibCertify` 验证的系数 |

这张表是全文最重要的边界。`max_power_per_step` 是“memory 估算功耗的分组阈值”，不是“芯片功耗预算”。把它当成后者，会把 controller 和功能逻辑的功耗全部漏掉。

controller 自身的功耗也不在这张表里。手册只提供 cell selection 指定 clock gating cell（p.70），没有 controller 级功耗模型；controller 数量多时，这部分要靠综合和门级功耗分析补。

### 3.3 算例：auto 估算的量级

按 p.453 的公式，32-bit word、4 column 的 memory，在 800 MHz 下：

```text
32 * (0.0004 + 4 * 0.00008) = 0.02304 mW/MHz
0.02304 * 800 = 18.43 mW
```

64-bit word、8 column 的 memory，在 800 MHz 下：

```text
64 * (0.0004 + 8 * 0.00008) = 0.06656 mW/MHz
0.06656 * 800 = 53.25 mW
```

这些数字只说明量级。真实项目要用供应商 datasheet 的平均读写功耗替换 `auto`，并确认测试频率、读写模式和 PVT 与 datasheet 的口径一致。如果单颗 macro 在目标频率下的估算值已经超过 `max_power_per_step`，SCR10 拆组解决不了，因为它拆的是同一步并测的 memory group，不能降低单颗 memory 激活期间的功耗。需要注意，手册 p.81 的 `preserve_bist_inputs` 用于在 `soft_instruction_count` 受限时把软算法分段放入多个顺序 TestStep 并保留存储器状态（PSRT 手工拆子阶段亦用该属性，p.780）；算法分段只在时间轴上切分执行阶段，**不能降低单颗 SRAM 在读写活动窗口内的动态功耗或瞬态电流**。单宏超限时的有效手段是核准供应商实测系数（排除 `auto` 高估）、在覆盖率允许下调整操作集或端口并发方式、加固局部供电轨，最后才考虑降频。提高单步阈值只会放宽分组限制，不会降低实际功耗。仅在供电能力和并发余量已验证时考虑调整阈值。

### 3.4 常见错误

| 错误 | 后果 | 纠正 |
|---|---|---|
| 把 500 mW 当成芯片总预算 | 多个 controller 同时跑时超轨 | 按每条电源轨单独设预算，并给非 memory 负载留余量 |
| 让 `MilliWattsPerMegaHertz` 留在 `auto` | 估算值与供应商数据偏差大 | 逐宏填 datasheet 平均值，记录来源 |
| 忽略 controller 与功能逻辑 | 低估 controller 和功能逻辑的占比（工程推断） | 测试时关闭功能逻辑；用门级功耗仿真补足 |
| 用 `max_memories_per_step` 代替功耗 | 同样数量的 memory 功耗可能差一个数量级 | 以功耗为准，数量只作辅助 |
| 忽略多端口 memory 的最快时钟 | 估算频率偏高或偏低 | 核对 CCR3 的 clock domain 归属 |
| 忽略 PVT 与读写模式 | 典型值过不了 worst case | 用 worst-case datasheet 或实测数据 |

### 3.5 命令与检查

```tcl
report_config_syntax DefaultsSpecification/DftSpecification/MemoryBist
report_memory_instances
report_config_data -partition tcd
```

第一组命令确认本机版本的默认值和合法属性；第二组确认每个 memory 的 `power_domain_island`、`test_clock_override` 和实例路径；第三组确认 memory library 里的 `MilliWattsPerMegaHertz` 不是 `auto`。如果公司有 `DefaultsSpecification` 策略文件，先读策略文件，再读项目覆盖值，避免把示例值当成默认值。

p.43 给出的配置写法如下（这里只保留功耗相关字段，数值是示例，不是默认值）：

```text
DefaultsSpecification(Company) {
  DftSpecification {
    MemoryBist {
      max_power_per_step : 250;
      max_memories_per_step : 10;
      max_test_time_per_controller : 1000ms;
    }
  }
}
```

## 4. 约束三：跨 controller 的并发才是芯片级开关

### 4.1 手册事实与 Pattern 并发矩阵

同一个 `TestStep` 内列出的多个 `Controller` 并发执行；多个 `TestStep` 之间串行（p.122）。不同测试目标的默认并发规则并不相同，不能把普通 MBIST 与含 BISR 修复的量产流程混为一谈：

| Pattern 类型 | 手册出处 | 默认并发与组织方式 | 并发/拆分控制入口 | 断电与状态边界 |
|---|---|---|---|---|
| **仿真 Testbench** | Ch.4, p.116 | 默认让当前设计的目标 controller 全部并行运行；RAM 可用 `reduced_address_count` 仅跑地址角点 | 手工拆 `TestStep` | 功能/签核仿真，不代表 ATE 时钟源限制 |
| **普通制造 Pattern（无 BISR 约束）** | Ch.4, p.118–120 | 按允许同时活动的异步 ATE 时钟源分组；`max_async_clock_sources` 默认 `unlimited`，可将跨异步频率组的全部 controller 放入单个 pattern 并行（全地址空间） | 调整 `max_async_clock_sources`，或手工把 controller 分到多个顺序 `TestStep` | `split_patterns_file` 仅在顺序 `TestStep` / `ProcedureStep` 之间切分独立文件（插入 VDD bumping 或 PMU 测量），**不会拆散同一 `TestStep` 内的并发 controller** |
| **含修复（BISR）制造流程** | Ch.5, p.239–247 | 组织为 `TP0`（初始化）、`TP1`（Pre-Repair）、`TP2`（Repair）、`TP3`（Post-Repair）四组；因许多 ATE 一次只能产生一个基准周期及其整数倍，默认按每个 clock group 生成独立 `Patterns` 或 `MemoryBist` wrapper（独立文件，p.241） | 在各 clock group 内部拆 `TestStep`；高压烧录步用 `force_voltage` 或 `split_patterns_file` 切文件 | `TP1` 与 `TP2` 期间必须连续供电并设 `exclude_initial_ireset_from_patterns: on` 保留 BIRA/BISR 状态；常规 `TP3` 各 clock group 自包含重载，允许组间断电（烧录前验证变体除外） |
| **并行静态保持（PSRT）** | App.E, p.777–784 | 仅支持 `SMarch` 等 5 种库算法；三子阶段同步等待两次保持暂停；多端口仅开 1R+1W 或 1RW | `parallel_retention_group` 让组内并行、组间按首次出现顺序串行跑子阶段 | 建议先跑 `HWDefault`/`RunTimeProg` 保覆盖；用 `parallel_retention_time` 时禁配 `retention_test_phase` |

这几条放在一起，说明一个关键事实：**controller 内部的 step 预算是局部的；跨 controller 的并发由 pattern 的 `TestStep` 结构与时钟分组共同决定。** 手册没有给出跨 controller 的全局功耗预算属性。2023.1 可核验的机制是“先按单步预算拆组，再在 pattern 里决定哪些 controller 同批”。

### 4.2 三个功耗分析层次与为什么单步预算不够

进入跨 controller 排程前，必须先把三个不同物理量分开：

| 分析层次 | 分析对象与功耗口径 | 工程用途 | 不能替代什么 |
|---|---|---|---|
| **1. Tessent 内部分组（SCR10）** | 单 controller 单 step 内 memory 读写平均估算功耗之和 | 决定同一步并测哪些宏（`max_power_per_step`） | 不含 controller/外围逻辑，不管其他 controller |
| **2. Pattern 批次调度（TestStep）** | 同批活动 controller 的估算并发平均功耗 + 非 memory 背景估算 | 早期测试时间与电源轨平均功率规划 | 基于读写平均值，**不反映瞬态电流尖峰** |
| **3. 电源完整性签核（PDN / IR-drop）** | 门级带时间信息的瞬态电流 $i(t)$、$di/dt$、供电网络阻抗与局部压降 | 动态 IR-drop、EM 与供电裕量签核 | 必须用实际 pattern 活动波形驱动，不能用平均估算替代 |

即便两个 controller 的平均估算功耗之和满足电源轨预算，只要它们在同一时钟窗口内同时发起高翻转写操作或 sense-amp 齐开，瞬态电流仍可能击穿局部压降红线。因此下文的批次模型用于规划**模型估算并发功耗**，不能直接当作 IR-drop 签核依据。

假设四个 controller：A 最重 step 的 memory 估算功耗为 180 mW、完整测试 10 ms；B 为 160 mW、9 ms；C 为 90 mW、6 ms；D 为 70 mW、5 ms。每个都低于 200 mW 的单步限制。共享电源轨的平均功率总预算为 360 mW，非 memory 负载固定估算为 80 mW，留给 memory 的估算并发预算只剩 280 mW。

| 普通 TestStep 排法 | 各批 memory 估算并发功耗 (mW) | 含外围估算并发功耗 (mW) | 测试时间 (ms) | 模型预算判断 |
|---|---:|---:|---:|---|
| ABCD 同批 | 500 | 580 | 10 | 超出模型预算 |
| AC → BD | 270 / 230 | 350 | 19 | 满足模型预算，余量 10 mW |
| AD → BC | 250 / 250 | 330 | 19 | 满足模型预算，余量 30 mW（§4.3 三级目标最优） |
| A → B → C → D | 180 / 160 / 90 / 70 | 260 | 30 | 满足模型预算 |

如果只看 `max_power_per_step`，四个 controller 都合格；放到同一条电源轨上并发，memory 估算并发功耗达 500 mW，加外围 580 mW，已经超过 360 mW。这就是“单步预算不是芯片预算”的具体表现。

### 4.3 批次优化：把问题写成任务调度

把每个 controller 看成一个不可抢占的任务，带有最重 step 的估算功耗 `p` 和持续时间 `t`。一个批次内的任务并发，批次之间串行。优化目标分三级：先满足 memory 估算并发预算，再最小化总测试时间，最后在时间相同的情况下最大化最差批次的功耗余量。四个任务共有 75 种有序集合划分，可以完整穷举。

| memory 估算预算 | 排法 | 各批模型估算并发功耗 (mW) | 含外围估算并发功耗 (mW) | 模型余量 (mW) | 总时间 (ms) | 判定 |
|---:|---|---:|---:|---:|---:|---|
| 280 mW | **AD → BC**（推荐） | 250 / 250 | 330 | 30 | 19 | 三级目标最优 |
| 280 mW | AC → BD（可行备选） | 270 / 230 | 350 | 10 | 19 | 时间相同，余量较小 |
| 360 mW | AB → CD（错误示范） | 340 / 160 | 420 | −60 | 16 | 超轨 |
| 500 mW | ABCD（不限并发） | 500 | 580 | −220 | 10 | 超轨 |

优化目标分三级：先满足各电源轨和局部供电区域的模型预算，再最小化总测试时间，最后在时间相同的情况下最大化最差批次的功耗余量。280 mW 那一行是正确扣减：360 mW 总预算减去 80 mW 非 memory 负载。在 19 ms 的并列排法中，AD → BC 的两批并发都是 250 mW（含外围 330 mW，余量 30 mW），优于 AC → BD 的 270/230 mW（含外围 350 mW，余量 10 mW）。规划期应优先验证 AD → BC，最终仍以实际物理位置与动态压降签核为准。360 mW 那一行是常见错误：把总预算当成 memory 预算，得到 16 ms 的“更优”排法，但加上 80 mW 后模型并发功耗达 420 mW，已经超轨。500 mW 那一行完全不限制并发，测试时间最短，估算并发功耗也最高。

<details>
<summary>本地 Python 穷举：75 种有序分批、估算并发预算检查和 makespan</summary>

```python
P = {"A": 180, "B": 160, "C": 90, "D": 70}
T = {"A": 10, "B": 9, "C": 6, "D": 5}

def partitions(items):
    if not items:
        yield []
        return
    first, rest = items[0], items[1:]
    for part in partitions(rest):
        for i in range(len(part) + 1):
            yield part[:i] + [[first]] + part[i:]
        for i in range(len(part)):
            new = [b[:] for b in part]
            new[i] = new[i] + [first]
            yield new

def best(budget):
    """三级目标：满足预算 → 最短测试时间 → 最大化最差批次功耗余量。"""
    best_score, ans = None, None
    for part in partitions(list(P)):
        est_mw = [sum(P[m] for m in b) for b in part]
        if max(est_mw) > budget:
            continue
        span = sum(max(T[m] for m in b) for b in part)
        score = (span, max(est_mw))
        if best_score is None or score < best_score:
            best_score, ans = score, (span, part, est_mw)
    return ans

for budget in (280, 360, 500):
    print(budget, best(budget))
```

```text
280 (19, [['C', 'B'], ['D', 'A']], [250, 250])
360 (16, [['B', 'A'], ['D', 'C']], [340, 160])
500 (10, [['D', 'C', 'B', 'A']], [500])
```

280 mW 的三级目标最优有两个并列解：CB → DA 与 DA → CB（同一组分 {B,C} 与 {D,A} 的两种批间顺序，对结果无影响），总时长均为 19 ms，最差批次并发 250 mW。代码按递归生成顺序返回先遇到的 CB → DA，即 AD → BC。

</details>

这个调度模型在时间轴重叠上偏保守（批内取各 controller 最重 step 估算值相加，批间按最慢任务串行累加，忽略配置、切换和时钟启动开销），但在物理口径上基于读写平均系数。它适合在规划期决定“要不要分批、按哪条供电支路错开重负载”，最终仍须交给带时间窗口的门级功耗与动态 IR-drop 分析签核。真实排批次时，还要把每条局部供电支路、电压岛和上游共享电源轨分别纳入约束。

### 4.4 PSRT 的并发控制与适用前提

静态 retention 测试占完整 memory test 的很大一部分，甚至大部分（p.777）。PSRT 把 retention 测试拆成 `start_to_pause`、`pause_to_pause`、`pause_to_end` 三个子阶段，所有 controller 完成当前子阶段后才进入下一次 pause（p.778–779）。手册明确说，PSRT 也可以按 controller group 串行执行，目的就是降低 PSRT 期间的功耗，限制同时运行的 controller 数量（p.782）。组号是标签，按首次出现顺序执行（p.783–784）。

落地 PSRT 时必须同时核对手册列出的三项硬性前提，不能误认为任意算法都能直接套用：
1. **支持算法白名单（p.777）**：仅限 5 种内置库算法：`SMarch`、`SMarchCHKB`、`SMarchCHKBci`、`SMarchCHKBcil`、`SMarchCHKBvcd`。
2. **前置覆盖率与多端口裁剪（p.777）**：手册建议在运行 PSRT 之前，先以 `HWDefault` 或 `RunTimeProg` 模式执行常规 BIST 以确保最高故障覆盖率，再跑专门针对单元保持时间的 PSRT 子阶段；对多端口存储器，PSRT 仅启用一个读口加一个写口（1R+1W）或单个读写口（1RW），避免全端口重复暂停徒增测试时间。
3. **自动生成与手工分阶段属性互斥（p.780、p.783）**：使用 `parallel_retention_time` 自动生成全部三个子阶段和两次保持暂停时，**不应再指定 `retention_test_phase`**（p.783）；只有在不使用 `parallel_retention_time`、改由多个 `TestStep` 加 `ProcedureStep` 手工编排各阶段并配合 `preserve_bist_inputs: on` 时，才显式设置 `retention_test_phase`（p.780）。

此外还要区分测试物理对象：PSRT 测的是 memory cell 在两次访问之间的电荷保持能力，不是 SRAM 的低功耗 retention 引脚。它不会自动把 memory 切到低功耗休眠/保持模式，也不验证 retention 电源开关。它降低的是读写子阶段中 controller 的并发活动；pause 本身是静态等待，功耗主要来自漏电。

p.783 的分组写法如下（仅保留分组相关字段；注意未指定 `retention_test_phase`）：

```text
TestStep(0) {
  MemoryBist {
    parallel_retention_time : 2ms;
    Controller(A) { parallel_retention_group : 1; }
    Controller(D) { parallel_retention_group : 1; }
    Controller(B) { parallel_retention_group : 2; }
    Controller(C) { parallel_retention_group : 2; }
  }
}
```

手册 p.783 原文示例分组为 `{A,B}` 与 `{C,D}`。这里沿用 §4.2 的四个 controller 功耗参数做了调整：若照抄原示例，第一组 A+B 的估算并发为 340 mW（含外围 420 mW），超出 280 mW 的 memory 预算；换成 `AD` / `BC` 后两组均为 250 mW（含外围 330 mW），与 §4.3 的推荐批次一致。另外，PSRT 三个子阶段写入与读出的是全 0、全 1 或棋盘格背景（p.778），翻转模式与普通 March 读写不同，子阶段的活动功耗不能用普通 step 的平均估算值直接代替，须按子阶段单独评估（工程推断）。

最后核算总测试时间时，§4.3 的 19 ms 只是普通 BIST 分批模型的耗时；若追加 PSRT，应按下面的口径另计：

$$T_{\text{total}} = T_{\text{normal}} + T_{\text{PSRT-active}} + 2 \times T_{\text{pause}} + T_{\text{configuration}} + T_{\text{switch}}$$

例如 `parallel_retention_time: 2ms`，仅两次静态暂停就额外增加 4 ms。Pre-Repair、Repair、Post-Repair 各组时间应分别列项再汇总成 ATE 总测试时间，不能把普通 BIST 的分批耗时当成端到端耗时。

### 4.5 外部研究把问题推到哪里

外部研究不证明 Tessent 2023.1 的具体行为，但能说明手工排批次的局限，以及更系统的方法能拿到什么。

ITC 2024 的 *Power-Aware Test Scheduling for Memory BIST* 指出，嵌入式 memory 数量增加会提高 memory test 阶段的功耗，常用的人工 memory test scheduling 需要更系统的方法替代；目标是在给定 power budget 内，通过并发测试最小化测试时间。论文的工具链会监控 memory 实例和 MBIST instrument 的功耗，并为商业 DFT 工具优化调度（[DOI](https://doi.org/10.1109/itc51657.2024.00060)）。

NG-RES 2026 的 *Integrated Memory Grouping and Power-Aware MBIST Scheduling for MPSoCs* 把问题写成 RCPSP：每个 memory 是一个带测试功耗和测试时间的任务，约束是全局功率上限 `Pmax` 和最大并行 MBIST controller 数 `Bmax`，目标是最小化 makespan。论文用 LPT 贪心求解，并在四个 MPSoC block 上对比商业 MBIST 工具，最多减少 53% 测试时间。论文还提到，商业调度器可能在 `Pmax` 以下留额外余量以避免功率尖峰，这会增加空闲区间、拉长测试时间（[DOI](https://doi.org/10.4230/OASIcs.NG-RES.2026.3)）。

更早的 EWDTS 2015 已经把 peak power、UPF power domain 和 test time 放进 memory BIST grouping（[DOI](https://doi.org/10.1109/ewdts.2015.7493148)）；ATS 2017 把 grouping 和 scheduling 分成两阶段，在功率约束下同时优化测试时间和面积（[DOI](https://doi.org/10.1109/ats.2017.56)）。这些工作和 Tessent 的 CCR3/SCR10/TestStep 机制是同一个设计空间的不同抽象层。

### 4.6 和 Tessent 2023.1 的关系

2023.1 手册能核验的是：单步预算、controller 内分组、TestStep 并发、PSRT 分组。手册没有记录跨 controller 的全局功耗预算属性，也没有记录自动调度器。Siemens 的 datasheet 宣称 “Power-aware test and repair for multiple power domains”，产品页宣称 “Power-aware on-chip self-repair”；从业者文章（仅检索摘要）也提到 Tessent 支持 power-aware test scheduling，但这些声明的具体版本和实现方式需要实机确认。

排批次时还要注意两套量产规则的适用语境：Ch.4（p.118–119）针对普通 TS-MBIST 制造 pattern，由 `max_async_clock_sources`（默认 `unlimited`）决定能否将跨异步频率组的 controller 合进单个 pattern 并行；Ch.5（p.239–245）针对含 BISR 修复的 `TP0`–`TP3` 制造流程，受限于仅能同时提供一个基准时钟周期及其整数倍的机台假设，默认按 clock group 生成独立 `Patterns`/`MemoryBist` wrapper。因此不要假设“写进同一个 `TestStep` 就必然同批执行”或“用了 `split_patterns_file` 就能自动降并发”，必须直接检查生成的 `PatternsSpecification` 与最终 pattern 文件，并核对机台异步时钟源能力。

如果项目用 2023.4 或更新版本，先查 release notes 是否新增跨 controller 的 power-aware scheduling 或 UPF 检查；不要用本文的 2023.1 结论替代版本核对。

## 5. 低功耗结构在测试中的处理

### 5.1 关闭功能逻辑

手册在 p.93 明确提醒，memory 估算不含周围功能逻辑，大 clock domain 的功能逻辑功耗可能显著，测试时可能需要关闭。关闭的方式不在 MemoryBIST 手册里，通常在 Tessent Shell 的 DFT 控制点、时钟使能和 clock mux 命令里：`add_dft_control_points`、`add_dft_clock_enables`、`add_dft_clock_mux`（p.44 引用）。具体语法要查对应版本的 Shell Reference，不能凭硬件直觉写。

关闭功能逻辑时要注意三件事：未选中域的 X 不能传到活动域；跨域输出由 isolation clamp 住；memory 的输入必须仍由 MBIST controller 控制。只关时钟不隔离，组合逻辑的浮空输入仍可能翻转；只隔离不关时钟，时钟树仍在耗电。

### 5.2 存储器电源模式与 retention 引脚

如果 memory 有 power mode、read/write margin 或 retention 之类的非功能引脚，可以用 `IclPorts` 把它们映射到 IJTAG 网络的 TDR，再在 pattern 的 ProcedureStep 里用 iProc 静态设置。手册的原话是，这常用于在测试前给 memory 提供静态控制，例如 read/write margin 和 power mode（p.508）。

这条机制容易过度解读。它控制的是测试前的静态配置，不是测试期间的动态低功耗管理。把 memory 切到 sleep 或 retention 模式后，MBIST 通常不能正常读写；它的价值是确保 memory 处在正确的测试模式，而不是省测试功耗。PSRT 也不会自动切换 retention 引脚，二者不是一回事。

### 5.3 Power gating、isolation、level shifter

这三类结构在 MemoryBIST 手册里没有专门章节。手册只保证 controller 不跨 power-domain island，从而减少 BIST 信号跨域；BISR 控制信号往往要跨域，`toBisrSi_Gx`、`bisrClk_Gx`、`PwrDomGrpEn`、`PDGDone_Gx`、`bisrCEDis_Gx` 都可能跨域（p.230–231）。这些信号在未上电域和已上电域之间的 isolation、level shifter、异步传播，必须用 UPF-aware 仿真验证。

一个实用的检查顺序是：先确认每个域的电源开关在测试模式下是否强制打开；再确认未选中域的 isolation clamp 是否给出确定值；再确认跨域 BISR 控制信号的 level shifter 方向；最后确认 PMU 的 enable/busy/done 握手在部分域未上电时不会死锁。手册在 p.213 要求多域设计至少连接 `enable_from_pmu_connection`，并建议连接 `busy_to_pmu_connection` 和 `done_to_pmu_connection`；p.230–231 又说明 SDC/STA 把 `PwrDomGrpEn` 和 `resetN` 的关系当作 false path，必须功能仿真验证。这两条是跨域检查的核心依据。

### 5.4 BISR 按域修复、握手判据与最坏修复时间

BISR 是低功耗设计里最容易埋下功能隐患的部分。默认所有可修复 memory 在同一个 power domain、共用一条 BISR chain（p.185）。多电源域时，每条 chain 属于一个 power domain group（PDG）；上电时 BISR chain 内容未知，必须清零或加载修复信息（p.209）。多组设计中，若有 $N$ 个 power domain group，BISR controller 生成 $N$ 个 `PowerDomainGroupEnable_<pdg_label>` 输入端口（p.209），在 `DftSpecification` 中逐组通过 `PowerDomainName(<pdg>)/enable_from_pmu_connection` 连接（p.213）；手册 p.230 图 5-33 中的 3-bit 总线 `PwrDomGrpEn[2:0]` 只是三个分组（`G0`/`G1`/`G2`）的示例，实际位宽等于项目的分组数。每次触发时可使能任意分组组合。在 Functional Power-Up 模式下，`resetN` 拉低时只清零所选链，随后在上升沿触发加载，其余已上电域保持原修复状态不变（p.209、p.212、p.231）。

下例仅展示一个 PDG 的使能连接。多组设计需为每组重复配置（p.213）。系统还需提供 `repair_clock_connection`、`repair_trigger_connection` 与 3-bit `repair_mode_connection` 三项基本输入（p.212）。

```text
DftSpecification {
  MemoryBisr {
    Controller {
      PowerDomainOptions {
        PowerDomainName(pdgA) {
          enable_from_pmu_connection : pin_or_net_name;
        }
      }
    }
  }
}
```

#### （1）PMU 握手成功判据与链超时（Time Out）风险

BISR controller 提供组级状态输出 `busy_to_pmu_connection`（对应 `bisrCEDis_Gx`，高电平表示该组正在修复）和 `done_to_pmu_connection`（对应 `PDGDone_Gx`，高电平表示该组加载完成；注：手册 p.230 正文括号内标为 `AdvancedOptions/bisr_done_connection`，与 p.213 不一致。本文按 p.213 区分组级与全局属性，项目中应核对生成端口），以及全局输出 `BisrDone`（`AdvancedOptions/bisr_done_connection`）和 `BisrGo`（`AdvancedOptions/bisr_pass_connection`）。

全局成功判据为 `BisrDone=1 && BisrGo=1`（p.213、p.232–233）。下表按功能上电修复模式给出 PMU 处理建议。表中 X 表示判定时忽略该值。工程上还要确认完成信号属于本次请求，避免沿用上次的成功状态。

| `BisrDone` | `BisrGo` | 硬件状态含义 | PMU 必须执行的动作 |
|---:|---:|---|---|
| `0` | `X` | 修复加载或链长校验尚未结束，**`BisrGo` 当前无效**（p.213） | 保持等待，禁止放行目标域存储器访问 |
| `1` | `0` | 操作已结束，但**修复失败或 BISR chain 超时断链**（p.233） | 判定自修复故障，上报错误并阻断正常功能放行 |
| `1` | `1` | 链完整性校验与熔丝修复数据加载全部成功（p.213、p.232） | 等待串行接口传播裕量后开放目标域功能访问 |

尤其要注意 **BISR chain 超时也会拉高 `Done`**（p.233）：每次某电源域上电时，controller 异步复位该链并在修复数据前插入前导 `1`（leading `1`）以测量链长并验证连通性。无论前导 `1` 正常到达链尾，还是计数器撞上最大计数上限（默认设为最长计算链长的 `4` 倍以兼容后期 ECO，可通过 `DftSpecification` 的 `max_bisr_chain_length` 修改，所有分组共用同一上限），`BisrDone` 都会拉高；区别仅在于超时断链时 `BisrGo` 为 `0`。

此外，PMU 接口存在两条默认 **SDC/STA false path**，必须写进接口规范并用功能仿真逐一签核：
1. **分组使能与触发时序（p.229、p.231）**。在 `resetN` 下降沿前稳定 `PwrDomGrpEn`，两者组合控制异步复位。手册建议用同源时钟的相反边沿驱动。低脉宽须满足同步器异步复位要求，具体取决于目标单元库。单组示例从检测到确定高电平起计，3 个时钟周期后完成输出初始化。多组设计还应按 `power_domain_priority_order` 验证所选组的实际修复顺序。
2. **串行修复接口释放延迟（p.230）**：对于带串行修复接口的 SRAM，`bisrCEDis` 拉低后未必立即可用；若存储器与 BISR controller 不在同一时钟域，系统逻辑必须多等若干时钟周期确保信号传到远端宏，STA 默认将其设为 false path。

#### （2）修复时间上下界与 PMU 超时设计

手册 p.232–233 给出的修复时长并不是单一固定值，而是有明确上下界：

$$T_{\text{repair\_min}} = T_{\text{clk}} \times L_{\text{chain}}$$

$$T_{\text{repair\_max}} = T_{\text{repair\_min}} + D_{\text{read}} \times T_{\text{clk}} \times N_{\text{fuse}}$$

多域场景下，$L_{\text{chain}}$（`bisrChainLength`）取当前由使能总线选中的所有分组链长之和；$N_{\text{fuse}}$（`numberFuses`）为 fuse box 中分配给 memory repair 的熔丝总数；$D_{\text{read}}$（`readDuration`）为 fuse box 接口向 BISR controller 返回单比特熔丝值所需的时钟周期数（`fuse_box_location: internal` 时标称为 `2`；`external` 且 `align_access_en_with_address` 为 `on`/`auto` 时标称为 `3`；若采用一次读一行 32 bit 熔丝且慢访问耗时 10 周期的行缓冲接口，1024 个熔丝的有效平均 $D_{\text{read}}$ 约为 `2.25`，p.232–233）。即使芯片零缺陷不需要替换冗余，由于电路初始化与必要熔丝头读取开销，实际耗时也永远高于理论下界 $T_{\text{repair\_min}}$。

以 `10 MHz` 修复时钟（$T_{\text{clk}} = 100\text{ ns}$）、链长 $L_{\text{chain}} = 5000\text{ bit}$、分配 $N_{\text{fuse}} = 1024$、内部标称 $D_{\text{read}} = 2$ 为例：

| 核算项 | 计算式 | 时长 | 设计用途判断 |
|---|---|---:|---|
| 理论移位下界 $T_{\text{repair\_min}}$ | $100\text{ ns} \times 5000$ | `500.0 μs` | 仅反映纯移位下限，**不可用于 PMU 超时配置** |
| 熔丝读取附加项上界 | $2 \times 100\text{ ns} \times 1024$ | `204.8 μs` | 随熔丝容量与慢访问周期线性增长 |
| 公式计算上界 $T_{\text{repair\_max}}$ | $500.0 + 204.8\text{ }\mu\text{s}$ | `704.8 μs` | 尚未计入 `resetN` 同步初始化与跨域传播等待 |
| 单链完整性检查计数窗口（默认 `4×`） | $4 \times 5000 \times 100\text{ ns}$ | `2000.0 μs` | 假设最长计算链为 5000 bit，每个修复时钟计一次。此值仅表示 20000 次计数的时长（p.233） |

手册 p.214 的 10 MHz、5000-bit 链约 1 ms 是选钟示例。手册建议功能修复时钟不超过 50 MHz，制造模式默认使用 10 MHz TCK。工程上应分开核算正常完成和故障返回两条路径。正常路径按最慢修复时钟、最坏所选组组合和实际熔丝接口计算。若 PMU 必须等到硬件报告断链，还要覆盖故障组之前已执行的修复、故障组计数窗口及状态返回延迟。以请求发出至 PMU 采到本次完成状态为统一计时区间，核对初始化和跨域同步开销，避免漏算或重复计入。上述 704.8 μs 和 2 ms 均不能直接作为 PMU 看门狗阈值。

如果 BISR 的面积或上电时间压力大，Repair Sharing 让多颗 memory 共享 BIRA/BISR 硬件，可降低面积和上电时间增量（p.283），代价是同组内单宏失效会占用所有实例的同一 spare element 而可能影响良率（共享条件见 p.283–284）；启用后须重新核算链长与 $T_{\text{repair\_max}}$。此外，BISR 的运行期按域使能（p.209、p.213）与量产阶段断电边界（post-repair 各 clock group pattern 自包含重载、允许组间断电，p.245；pre-repair 与 repair 必须连续供电，p.246）分别约束系统上电和 ATE 测试，不能混用。

厂商技术文章把 BISR 分域的动机讲得更直白：电压岛或电源域会让传统的单链 BISR 失效；每个域至少需要一条 repair shift chain；PMU 告诉 fuse controller 加载哪些链，其他链保持稳定；PMU 和 fuse controller 必须放在 always-on 域，MBIST controller 和 repair register 放在各自 memory 所在的域（[Semiengineering, 2013](https://semiengineering.com/bist-for-low-power-devices/)）。这段是厂商技术博客，不是独立验证，但和手册的 per-domain chain、按域使能、PMU 握手完全吻合。

### 5.5 测试频率与电压

讨论降频省电时必须限定物理前提：**仅在供电电压、总访问次数（算法周期数）和每周期翻转率保持不变时**，降低测试频率才会按比例降低**周期平均动态功耗**，而**动态总能量近似不变**，静态漏电总能量则会随测试时长拉长而增加（工程推断）。同时，单个有效时钟沿内的瞬态电流尖峰取决于同时翻转的位线、灵敏放大器与局部去耦电容响应，并不会单纯随频率降低而等比例消失（除非原高频下存在跨周期压降累积或 PDN 谐振）。

更关键的代价是故障覆盖率：手册 p.771–772 明确指出，输出升降沿过慢、输入建立/保持时间过大、输出延迟过大及存储周期时间过大等 **AC 参数故障（AC parametric faults）必须以系统周期速度（system cycle speeds）施加测试向量才能检出**。因此降频只能作为供电整改与批次错峰仍无法收敛时的最后手段，且须单独评估故障覆盖损失。

手册支持在 pattern 中间用 `split_patterns_file` 拆文件以插入 VDD bumping 或 PMU 测量（p.119），也支持 fuse 编程时用 `force_voltage` 切换编程电压并自动拆包（p.247）。这些是测试流程的离散电压控制，不是自动 DVFS。低功耗域如果需要不同的测试电压或时钟，要在 pattern 里显式安排 mode switch，并确认 memory 的测试模式、isolation 和 level shifter 在该电压下都成立。

### 5.6 MBIST 低功耗信号跨模式控制矩阵

把前面分散在 TCD、DFT 插入、BISR 与 UPF 里的控制要求汇总到同一张模式表，并将 **PSRT（常电单元保持测试）** 与 **Retention（SRAM 低功耗休眠保数态）** 并列对照，便于在 RTL 与 DFT 联调时逐项核对驱动与门控责任。

> **证据边界说明**：下表中标有 `p.xxx` 的单元格为 *Tessent MemoryBIST User's Manual*（v2023.1）核验事实；**“Retention（低功耗保数态）”整列及跨电源域 UPF/IJTAG 隔离项均超出该手册覆盖范围，属于 SRAM 宏规格书、UPF 电源意图或工程检查项，须以具体宏 datasheet 与 UPF-aware 仿真为准。**

| 信号/结构类别 | Functional | MBIST（常规自测试） | Scan / Logic Test | PSRT（单元保持测试） | Retention（低功耗保数态） | Power-off 与重唤醒 |
|---|---|---|---|---|---|---|
| **SRAM 读写控制端**（`Select` / `WE` / `RE` / `GroupWE`） | 系统功能逻辑驱动 | Memory Interface Mux 切至 BIST controller（p.82、p.469） | `DisableDuringScan` 用 `LV_TM` 门控；`memory_bypass_en=0` 时仅 Shift 门控、Capture 放行；**`auto` 对 `RE`/`GroupWE` 默认为 `off`，须按需显式设 `on`**（p.465） | 子阶段由 controller 驱动（多端口仅开 1R+1W 或 1RW，p.777）；Pause 期维持非激活 | 全程维持非激活，禁止读写访问（依宏规格书） | 随本域掉电；跨活动域输入由 UPF isolation 钳位（手册外 UPF 约束） |
| **SRAM 低功耗/裕度引脚**（`LS` / `DSLP` / `SD` / `Margin`） | PMU 或功能逻辑控制 | 测试前退出休眠并满足唤醒等待：用 `IclPorts` TDR + `ProcedureStep` 静态预设（p.508）或 `User0..23` 钳位（p.469）；**勿把 `None` 的 `SafeValue` 当芯片硬件钳位**（p.470–471） | 保持安全静态电平；若声明为 `User0..23`，`DisableDuringScan: auto` 默认解析为 `on`（p.465） | **不自动切换**休眠/保数引脚，保持正常工作模式 | 断言对应保数引脚（如 `LS`/`DSLP`）；唤醒后须等恢复周期满再读回比较 | 断言 `SD` 或断电；重上电后不保数，须重新初始化后再测读写 |
| **测试时钟与同域功能逻辑** | 功能时钟树与 ICG 按需门控 | 确保时钟可控可达（按门控/选通结构决定是否配 `add_dft_clock_enables` 等，p.44）；大时钟域建议关停无关功能逻辑（p.93） | 扫描时钟与扫描使能接管 | 子阶段正常供钟，Pause 等待期停止访问（p.778–780） | 宏时钟按规格停钟或封锁；周边逻辑可停钟降漏电 | 本域停钟；重上电且时钟锁定后再触发 BISR 或 MBIST |
| **BISR 修复与 PMU 握手**（`PowerDomainGroupEnable_<pdg>` / `resetN` / `BisrDone` / `BisrGo`） | 常电期 `resetN=1` 维持链数据（p.212），`bisrCEDis_Gx=0` | `TP1`/`TP2` 连续供电并设 `exclude_initial_ireset_from_patterns: on`（p.241、p.246）；`TP3` 按组 `power_up_emulation` 重载（p.245） | 常规逻辑扫描避免误触发修复清零；BISR 链专项测试见 p.250 | 保持既有 BISR 寄存器内容不变 | 若 BISR 触发器随保数域供电则维持不变；若外围掉电致 BISR 丢失，唤醒读回前须先重载该组修复链（工程推断） | 使能信号在 `resetN` 下降沿前稳定，仅清零并重载目标唤醒组；等 `BisrDone=1 && BisrGo=1` 及串行 `bisrCEDis` 传播完成后开放访存（p.209–213、p.230–233） |
| **电源开关、隔离与 IJTAG 骨干**（Switch / Iso / LS / SIB） | 按 UPF 电源状态表切换 | 被测域电源开启、隔离释放；关断域输出须确定性 clamp，全局 IJTAG 通路上的网关 SIB 须常电或安全旁路（手册外 UPF/1687 约束） | 同左，防止关断域 `X` 态污染扫描捕获 | 保持被测域额定供电连续 | 阵列维持保数电压；若外围关断则隔离生效，恢复额定电压并释放隔离后再读回（手册外 UPF 约束） | 掉电域隔离生效；Always-On 域维持 PMU 与 Fuse/BISR 主控供电（Semiengineering 2013） |

## 6. 工具边界清单

| 能力 | 2023.1 手册的证据 | 缺口 | 替代做法 |
|---|---|---|---|
| 跨 controller 的全局功耗预算 | 只有 `max_power_per_step` 的单步约束（p.92） | 没有芯片级 budget 属性 | 手工排 TestStep 批次；或接外部调度器 |
| 动态 IR-drop / EM | 无 | 不建模电源网络 | 门级功耗 + IR-drop 工具，用实际 pattern |
| 功能逻辑活动 | 明确排除在估算外（p.92–93） | 不建模 | 测试时关闭功能逻辑；用 SAIF/VCD 反标 |
| UPF 电源意图检查 | 只用 UPF/CPF 分岛（p.66–67） | 不检查 isolation/level shifter/retention | UPF-aware 仿真 + 静态检查 |
| clock gating 处理与插入 | 支持指定 clock gating cell（p.70）；clock path 含门控或选通时按可控性决定是否使用 `add_dft_clock_enables` 等命令（p.44） | 不自动优化功能逻辑时钟树 | 检查测试时钟可控性；综合/DFT 插入 + 门级功耗分析 |
| memory power mode / retention 引脚 | `IclPorts` 可静态控制（p.508） | 不自动生成低功耗序列 | 手写 iProc/ProcedureStep，做 UPF 仿真 |
| PSRT | 仅限 `SMarch` 等 5 种库算法（p.777）；支持 controller group 降功耗（p.782） | 只测 cell retention；不自动切低功耗引脚 | 先跑常规 BIST 保覆盖；另做 retention 引脚/电源模式测试 |
| BISR 分域 | 每域 chain、按域使能、PMU 握手（p.185–213） | 不验证上电浪涌/跨域时序 | 功能仿真 + PMU 时序检查 |
| memory library 功耗系数 | `MilliWattsPerMegaHertz`（p.453） | `memlibCertify` 不校验（p.884） | 用供应商 datasheet 逐宏核对 |
| controller 自身低功耗 | 可指定 clock gating cell（p.70） | 不提供 controller 级功耗优化或分析 | 综合优化、共享 controller、共享 comparator |

## 7. 落地流程

```mermaid
%%{init: {"themeVariables": {"fontSize": "16px"}, "flowchart": {"nodeSpacing": 40, "rankSpacing": 50, "padding": 16}}}%%
flowchart TB
    A[读 UPF/CPF/DEF] --> B[按电源岛分 controller]
    B --> C[按单步预算拆 group]
    C --> D[按电源轨排 TestStep]
    D --> E[生成并核验 pattern]
    E --> F[功耗/IR/UPF 仿真]
```

### Phase 0：收集输入

至少需要五份数据：memory 实例与电源岛/供电轨映射；每颗 memory 的供应商功耗系数和测试频率；每条电源轨的预算与非 memory 负载；允许的总测试时间和各域上电顺序；PMU 的 enable/busy/done 时序。缺任何一份，后面的数字都只能算示意。

### Phase 1：分岛与 controller 规划

读 UPF/CPF 和 DEF，跑 `report_memory_instances`，逐宏核对 `power_domain_island`、`test_clock_override`、`physical_cluster_override`。确认嵌套 domain、always-on 区域、跨域 BISR 控制信号。决定 controller 粒度：是按岛尽量合并，还是为了测试时间多开 controller。把“岛”“BISR domain group”“功耗调度批次”分别建表，不要用一张表混三种边界。

### Phase 2：设预算

先按电源轨扣除非 memory 负载和项目裕量，得到各轨可供并发 memory 使用的预算。再为 controller 分配单步额度，用 `DefaultsSpecification/DftSpecification/MemoryBist` 的 `max_power_per_step` 约束分组（p.92）。手册此处未给出按电源轨直接配置的语法。若多个 controller 共用同一设置，逐个检查生成的 step，并在 Phase 3 对共享轨上的并发负载求和。逐宏核对 `MilliWattsPerMegaHertz` 来源，标出仍用 `auto` 的实例。用 `max_memories_per_step` 辅助限数，同时检查 `max_test_time_per_controller` 与 `max_steps_per_controller` 是否满足要求。

### Phase 3：排批次

生成 PatternsSpecification，检查每个 TestStep 里实际列了哪些 controller。按电源轨预算把 controller 分批，优先把最重的 controller 分散到不同批次。PSRT 用 `parallel_retention_group` 限制并发组。跨 clock group 的批次要先确认 pattern 生成和 tester 时钟能力。需要 VDD bumping 或 PMU 测量时，用 `split_patterns_file` 在中间拆文件（p.119）。

### Phase 4：验证

用 UPF-aware 仿真验证 isolation、retention、power switch、level shifter 和 PMU 握手（重点覆盖 `BisrDone=1 && BisrGo=1` 联合判据、`Done=1 && Go=0` 断链超时分支、`PwrDomGrpEn` 相对 `resetN` 下降沿建立裕量，以及串行修复接口 `bisrCEDis` 拉低后的跨域等待周期）；用门级功耗仿真和动态 IR-drop 工具跑实际制造 pattern，不要用默认“所有 controller 并行”的仿真 testbench 代替制造 pattern，也不要把 `TestStep` 平均并发估算值当作瞬态压降结果；检查未选中域的 X 传播；检查 BISR 在部分域未上电时是否死锁；检查 post-repair 断电再上电后修复信息是否恢复。

### Phase 5：签核（升级为项目设计规范需补齐的实机交付物）

本报告定位为 L2 机制调研与规划方法论；若要将其升级为具体芯片的**项目级 DFT 低功耗设计规范**，签核包必须补齐四份实机交付物：
1. **实际 Controller/Step 分组报告**：包含每颗宏的 `power_domain_island`、供应商 datasheet `MilliWattsPerMegaHertz` 来龙去脉、`max_power_per_step` 取值及非 memory 负载余量假设；
2. **制造 Pattern 并发矩阵**：区分普通 MBIST 与 BISR `TP0`–`TP3` 流程，逐个 `TestStep` 列出实际并发 controller、时钟频点、模型估算并发功耗与总测试时间；
3. **BISR–PMU 握手与超时规范**。记录分组使能位宽、全局成功判据、正常修复时间上界、单链计数上限、PMU 看门狗时限及其计时起止点。附上末组断链、连续两次唤醒和适用的异步接口仿真波形。
4. **门级瞬态功耗与动态 IR-drop 签核表**：最坏 PVT 及实际量产向量下的各域平均/瞬态峰值电流、每条电源轨动态压降余量及 at-speed 覆盖率。

### 7.6 端到端功耗分析推演案例（假设数据推演，非实机日志）

下面用一组**假设的**模块级参数（衔接 §4.2–4.3 的四控制器预算模型，所有功耗与时长均为推演假设，非 Tessent 实机输出），展示从拿到 SRAM datasheet 到完成动态 IR-drop 闭环的五步数据传递过程：

| 流程环节 | 输入数据与动作 | 关键产物 / 假设数值（工程推演，非实机输出） | 拦截的风险与流转判定 |
|---|---|---|---|
| **1. SRAM Datasheet 提取** | 盘点共享供电轨 `VDD_MEM`（假设总平均功率预算 `360 mW`）下的 4 个存储簇（对应后续 `A`/`B`/`C`/`D` 域/簇），测试主频 `500 MHz`；提取相同 PVT 下读写平均功耗折算 `mW/MHz`，并记录 `SLP`/`RE` 引脚要求 | 摒弃偏差较大的 `auto` 公式，假设按实测 datasheet 换算后各簇单宏功耗落在 `35`–`45 mW` 区间（如簇 `A` 含 4 颗 `0.09 mW/MHz` 宽宏，`500 MHz` 下单宏 `45 mW`、4 颗合计 `180 mW`）；假设 `SLP` 高有效、唤醒需等待 `16` 个时钟周期 | 防止 `memlibCertify` 放过失真的 `auto` 值（p.884），避免分组阈值建立在错误基线上 |
| **2. TCD 建库加固** | 在各宏 `Core/Memory` 写入实测 `MilliWattsPerMegaHertz`；为独立 `RE` 显式设 `DisableDuringScan: on`；为 `SLP` 配置 `Function: None` + `IclPorts` 共享 TDR（`default_load_value: 1'b0`） | 产出经核验的 `.tcd_memory` 库文件；消除“只配 `SafeValue: 1'b0` 导致芯片网表无硬件驱动”及 Scan Shift 期间误读耗电隐患 | 确保后续 Scan 与 MBIST 启动前 SRAM 稳定处于已唤醒工作态（p.465、p.470–471、p.508） |
| **3. UPF 分岛与 Controller/Step 分组** | 导入 `read_upf` + `read_def`；假设扣除该轨时钟树、控制器与未关停外围背景估算 `80 mW`，留给并发 SRAM `280 mW`；设单控制器 `max_power_per_step: 200` 后执行 `create_dft_specification` | 假设按 `power_domain_island` 与物理簇分出 `A`、`B`、`C`、`D` 四个 controller，对应各簇最重单步估算分别为 `180`（如 4×45 mW）、`160`、`90`、`70 mW`（假设完整测试耗时 `10/9/6/5 ms`），单控制器均满足 `<= 200 mW` | 若某单步仍偏重，检查是否关停无关功能时钟分支（p.93）；若单宏本身 `> 200 mW`，不靠 `preserve_bist_inputs` 硬拆，转入供电或频点评审 |
| **4. Pattern 批次与 PSRT 编排** | 生成制造 `PatternsSpecification`；发现默认并发 `ABCD` 使 memory 估算并发达 `500 mW`（含外围 `580 mW > 360 mW`）；按 §4.3 三级目标穷举重排为两个顺序 `TestStep`：`AD → BC`；PSRT 使用 `SMarchCHKB` 先跑常规 `HWDefault` BIST，再配 `parallel_retention_group` 按 `{A,D}`、`{B,C}` 分组（不配 `retention_test_phase`） | 批次 1（`AD`）与批次 2（`BC`）含外围估算并发均为 `330 mW`，均落在 `360 mW` 平均预算内且模型余量最大（`30 mW`）；普通 BIST 分批耗时由全串行 `30 ms` 压至 `19 ms`（PSRT 两段暂停及配置/切换开销另计，见 §4.4 时间口径），保持 `500 MHz` 目标测试频率，at-speed 覆盖待故障仿真及实际 Pattern 验证 | 完成模型级平均功率与测试时间收敛，并输出 `AD → BC` 实际量产向量供后端签核 |
| **5. 门级仿真与动态 IR-drop 闭环** | 跑门级 UPF 仿真核对 `SLP` 唤醒波形及 BISR `BisrDone=1 && BisrGo=1` 握手；截取 `AD` 同批同时进入高翻转写周期的 VCD 时间窗，送入 PDN 动态 IR-drop 工具 | **分支判定**：① 各宏电源引脚最差动态压降在时序裕量内 → 签核放行；② 虽然 `330 mW` 平均达标且余量最大，但 `A` 与 `D` 相邻物理宏同拍写触发局部瞬态压降超限 → 拆为 3 批复验，或换用同为 `19 ms`、余量较小的 `AC → BD`（含外围 `350 mW`）复验 | 用真实瞬态 $i(t)$ 与空间分布补齐平均估算模型的最后一块缺口，闭环签核 |

## 8. 结论

Tessent MBIST 的低功耗设计，核心不是调一个参数，而是把三条约束和三个分析层次分开处理：电源岛决定 controller 能不能合并，`max_power_per_step` 决定 controller 内 memory 怎么按读写平均估算拆步，`TestStep`/pattern 决定跨 controller 的并发平均功率规划；三条之外的 controller、时钟树、功能逻辑以及决定真实压降生死的瞬态电流和 PDN 动态 IR-drop，工具不建模，必须留给门级功耗与电源完整性工具签核。

先核对单步平均功耗估算与各轨可用预算，再按实际制造 pattern 验证并发组合和动态压降。分域上电时，用本次请求的 `BisrDone && BisrGo` 确认全局成功，分别验证正常完成和断链返回时限，并检查适用的异步接口。若考虑降频，应同时评估平均功耗、瞬态电流和 AC 参数故障覆盖（见 §5.5）。

## 9. 来源与核验

| 来源 | 版本/链接 | 用途 | 核验等级 |
|---|---|---|---|
| Tessent MemoryBIST User’s Manual | v2023.1, Document Revision 28, 894 页；`../../adhoc_jobs/userguide/tshell_mbist_user.pda` | 机制、属性、页码 | L2，逐页核验 |
| Siemens MemoryBIST datasheet | [链接](https://static.sw.cdn.siemens.com/siemens-disw-assets/public/81225/en-US/Siemens-SW-Embedded-memory-self-test-repair-and-debug-Tessent-MemoryBIST-FS-81225-C1) | “Power-aware test and repair for multiple power domains” | 厂商声明，原文已读 |
| Siemens MemoryBIST 产品页 | [链接](https://www.siemens.com/en-us/products/ic/tessent/test/memorybist/) | “Power-aware on-chip self-repair” | 厂商声明，原文已读 |
| Semiengineering, BIST For Low-Power Devices | [链接](https://semiengineering.com/bist-for-low-power-devices/) | 每域 BISR chain、PMU、always-on 域 | 厂商技术博客，原文已读；与手册机制一致 |
| ITC 2024, Power-Aware Test Scheduling for Memory BIST | [DOI](https://doi.org/10.1109/itc51657.2024.00060) | power budget 内最小化 test time；工具链监控 memory/MBIST 功耗 | 同行评审，摘要已核验 |
| NG-RES 2026, Integrated Memory Grouping and Power-Aware MBIST Scheduling | [DOI](https://doi.org/10.4230/OASIcs.NG-RES.2026.3) | RCPSP + LPT；Pmax/Bmax；对比商业工具最多 53% 测试时间 reduction | 同行评审，PDF 全文已核验 |
| EWDTS 2015, A power based memory BIST grouping methodology | [DOI](https://doi.org/10.1109/ewdts.2015.7493148) | peak power + UPF domain + test time 的分组 | 同行评审，摘要已核验 |
| ATS 2017, 3D IC Memory BIST Controller Allocation | [DOI](https://doi.org/10.1109/ats.2017.56) | grouping + scheduling under power constraints | 同行评审，摘要已核验 |
| LinkedIn, Maximizing MBIST Flexibility with Tessent MemoryBIST | [链接](https://www.linkedin.com/pulse/maximizing-mbist-flexibility-tessent-memorybist-alfonso-marco-5lsff) | 低功耗域 clock enable、DVFS 检查项 | 仅检索摘要，未读原文 |

### 手册页码索引

| 页码 | 内容 |
|---|---|
| p.42–43 | `max_power_per_step`、`max_memories_per_step`、`max_test_time_per_controller` 默认值与示例 |
| p.44 | clock gating cell / mux 与测试时钟可控性（`add_dft_clock_enables` 等按结构选用） |
| p.66–68 | UPF/CPF、power domain island、`report_memory_instances` |
| p.70 | cell selection 与 clock gating cell |
| p.75, p.80–81 | 物理聚类比例、流水线/比较器位置对面积与布线的影响、`preserve_bist_inputs` |
| p.91 | CCR3 |
| p.92–93 | SCR10/SCR11、功耗估算口径、关闭功能逻辑 |
| p.116–119 | 仿真/制造 pattern、controller 并行、clock group、VDD bumping |
| p.122 | TestStep 内 controller 并发 |
| p.185–189 | BISR 分域、chain order |
| p.209–214 | BISR 上电、按域使能端口 `PowerDomainGroupEnable_<pdg>`、最小系统输入、PMU 握手与 `BisrGo` 有效条件、修复时钟 |
| p.229–233 | `resetN` 同步初始化、多域 BISR 协议（3 组示例 `PwrDomGrpEn`）、两条 STA false path、修复时间上下界 $T_{\text{repair\_min}}/T_{\text{repair\_max}}$、链超时 `Done=1, Go=0` |
| p.239–247 | BISR 制造流程 `TP0`–`TP3`、按 clock group 生成独立 wrapper、post-repair 组间断电、pre-repair/repair 持续供电、`force_voltage`/`split_patterns_file` |
| p.283–284 | Repair Sharing 的面积/上电时间收益与共享条件 |
| p.453 | `MilliWattsPerMegaHertz` 与 auto 公式 |
| p.465, p.469–471 | `DisableDuringScan`（含 `auto` 端口解析差异）、`User0..23`、`SafeValue` 仅 `memlibc` 有效 |
| p.508 | `IclPorts` 控制 memory power mode |
| p.771–772 | AC 参数故障定义及系统周期速度（at-speed）检测要求 |
| p.777–784 | PSRT 支持的 5 种算法、前置常规 BIST 建议、`parallel_retention_time` 与 `retention_test_phase` 互斥、controller group 降功耗 |
| p.884 | `memlibCertify` 不校验 `MilliWattsPerMegaHertz` |

## 10. 评审复核记录（2026-12-14）

2026-12-14 收到独立评审（评分 8/10，有条件通过）。四条 P1 与三条 P2 已逐条独立复核后再处置。评审引用的行号与章节号基于评审时点版本，与本版略有偏移，按内容处置。

| 评审项 | 处置 | 依据与修改 |
|---|---|---|
| P1-01 调度算例未选余量更大方案 | Accepted | 独立重算 75 种有序分批：19 ms 并列解中 AD → BC（250/250 mW，含外围 330 mW）余量 30 mW，优于 AC → BD（270/230 mW，余量 10 mW）。§4.3 改为三级目标（可行 → 最短 → 余量最大），优化代码改为 `score = (span, max(est_mw))`，§7.6 与速查版同步改为优先验证 AD → BC。 |
| P1-02 PSRT 示例与功耗预算冲突 | Accepted | §4.4 示例原样照搬手册 p.783（`{A,B}`/`{C,D}`），与本报告算例冲突（A+B=340 mW > 280 mW）。已改为 `{A,D}`/`{B,C}`（各 250 mW），并补注 PSRT 子阶段活动功耗与普通 step 平均估算不可直接互用。 |
| P1-03 端到端案例测试时间口径 | Accepted | §7.6 原写“总时长压至 19 ms”未区分普通 BIST 与 PSRT。已改为普通 BIST 分批耗时 19 ms，并在 §4.4 补时间口径公式 $T_{\text{total}} = T_{\text{normal}} + T_{\text{PSRT-active}} + 2T_{\text{pause}} + T_{\text{config}} + T_{\text{switch}}$。 |
| P1-04 速查版 PMU 超时误用 | Accepted | 速查版原按正常修复上界 $T_{\text{repair\_max}}$（约 704.8 μs）加裕量核算看门狗，会早于断链检测窗口（默认最长链长 4× 计数，本例 2 ms，p.233）。速查版已改为区分正常完成与故障返回两条路径，看门狗按故障返回窗口核算，并以 `BisrDone`/`BisrGo` 分别判有效与成败。主报告 §5.4(b) 表格原本即给出两条路径，文字同步对齐。 |
| P2-01 优化前移到 Controller 分组阶段 | Accepted as follow-up | 列入下方“后续工作”；不改动本报告流程章节结论。 |
| P2-02 缺少分阶段功耗分析 | Accepted as follow-up | 列入下方“后续工作”。 |
| P2-03 个别表述超出手册证据 | Accepted | §3.1 已改为“`memlibCertify` 不验证功耗系数准确性……不能依靠库认证结果保证功耗模型可信”；§7.6 的“保持 500 MHz at-speed 覆盖不变”已改为“保持目标测试频率，at-speed 覆盖待故障仿真及实际 Pattern 验证”。 |

### 后续工作

| 优先级 | 交付物 | 验收要求 |
|---|---|---|
| P0 | 最小可运行 MBIST Demo | 多 SRAM、多 Controller、共享电源轨 |
| P0 | 分组对比实验 | 比较不同 `max_power_per_step` 的实际分组结果 |
| P0 | Pattern 并发实验 | 波形证明 Controller 并行与串行关系 |
| P1 | Python 调度优化器 | 支持多电源轨、功耗余量与时间约束（§4.3 的三级目标为起点） |
| P1 | Controller 分组反馈闭环 | 按“分组 → 调度 → 功耗/面积/时间评估 → 超限回退分组”跑集中式/分布式/混合式对比 |
| P1 | UPF 仿真 | 验证隔离、唤醒及部分域关断 |
| P1 | BISR 故障注入 | 验证断链、超时与错误放行路径 |
| P2 | 分阶段功耗分析 | 按 IJTAG 配置、初始化、写、读、Retention Pause、BISR Shift、Power-up 分阶段统计 |
| P2 | 动态功耗分析 | VCD/FSDB 驱动的功耗与 IR-drop 对比 |

本文的本地算例只验证分批逻辑，不代表 Tessent 实机结果。需要把算例换成项目数据时，至少替换三组输入：memory 实例与电源岛/供电轨映射、各宏功耗系数与 MBIST 频率、各轨预算和允许的总测试时间。
