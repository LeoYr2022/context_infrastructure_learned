# Tessent MemoryBIST 低功耗设计：三条约束、一个缺口与落地流程

**结论：先分电源岛，再设单步预算，最后排 TestStep 批次；`max_power_per_step` 不是芯片功耗预算。**

Tessent MBIST 的低功耗能力，不能用一个 `max_power_per_step` 概括。它由三条互不替代的约束组成：电源域与 power-domain island 决定 controller 的物理归属；`max_power_per_step` 限制单个 controller 单个 step 的存储器估算功耗；TestStep 与 pattern 决定跨 controller 的并发。在多数项目里，真正决定芯片是否过 IR-drop 的，是第三条约束加上工具不建模的时钟树、功能逻辑和供电网络。

只设 `max_power_per_step` 会在两个地方漏算：同一时刻其他 controller 的功耗，以及 memory 以外的电路。推荐的顺序是，先按电源岛分 controller，再按单步预算拆 memory group，最后按电源轨预算排 TestStep 批次。降频放在最后，因为它降低峰值但不降低总能量，还可能牺牲 at-speed 覆盖。

依据是 [Siemens EDA Tessent™ MemoryBIST User’s Manual for Use With Tessent Shell](../../adhoc_jobs/userguide/tshell_mbist_user.pda)，v2023.1，Document Revision 28，894 页。下文页码均为 PDF 物理页。手册事实为 L2；本地 Python 只验算分批算例；未运行 Tessent，未做功耗、IR-drop 或 UPF 仿真。工程推断单独标注。

> 前序速查版见 [Tessent MBIST 低功耗设计：从电源岛到测试批次](./tessent_mbist_low_power_20261212.md)。本文补全机制、边界和外部证据。

## 1. 先把“低功耗”拆成三个问题

同一个词在项目里经常指三件不同的事。它们的最优动作不同，甚至会互相冲突。

| 问题 | 典型症状 | 手册能提供什么 | 手册不覆盖什么 |
|---|---|---|---|
| 测试峰值功耗与 IR-drop | 多个 controller 同时跑，局部电源轨塌陷；功能逻辑和时钟树仍在翻转 | 按 memory 估算的单步预算、TestStep 并发控制、PSRT controller group | controller 自身、时钟树、功能逻辑、封装与电源网络；瞬态峰值 |
| 低功耗结构的可测性 | 多电源域、power gating、retention、isolation、level shifter 在测试模式下行为不对 | UPF/CPF 分岛、每域 BISR chain、PMU 握手、IclPorts 静态控制 | isolation/level shifter/retention 的自动验证；断电与唤醒序列 |
| 修复与上电功耗 | 多域上电时重复加载 BISR；已修复域失效；fuse 编程电压切换 | 按域使能 BISR、只清所选链、post-repair 可分 clock group 断电 | 上电浪涌、PMU 时序裕量、跨域异步接口的功耗 |

先确认要解决哪一类。为了降低测试峰值而减少并发，会增加测试时间；为了加速上电修复而细分 power domain，会增加 BISR chain、寄存器和布线。三类目标需要分别建表，不能共用一套“低功耗”结论。

## 2. 约束一：电源域边界是硬约束

### 2.1 手册事实

MemoryBIST 把 power domain 作为 controller 分区的因素之一，和功耗、物理位置、测试时间并列（p.66）。真正限制 controller 归属的是 power-domain island：当一个 power domain 位于另一个 power domain 内部时，会形成 island；controller 只能测试同一 domain 或同一 island 内的 memory，跨 island 会拆成不同 controller（p.67）。这样做的目的是避免 BIST 信号跨电源域边界。

CCR3 把这条规则写得更完整：同一 controller group 内的 memory，physical region、clock domain、power domain、memory cluster 必须完全一致（p.91）。如果多端口 memory 由多个 clock domain 驱动，它归到最快频率的 clock domain（p.91）。

UPF/CPF 通过 `read_upf` 或 `read_cpf` 读入；`report_memory_instances` 会显示每个 memory 的 `power_domain_island`（p.67–68）。BISR 另有一套 domain 概念：默认所有可修复 memory 在同一个 power domain、只有一条 BISR chain；多 domain 需要多条 chain（p.185）。BISR 的 `bisr_power_domain_name` 可以和 MBIST 的 island 不同，后文第 5.4 节单独讲。

### 2.2 工程含义

电源域边界不是“优化项”，而是“能不能共用一个 controller”的前置条件。一个域里只有两颗小 SRAM，也仍然要为一个 controller 付面积；反过来，把一个 controller 跨域复用，工具不会允许，因为测试信号要穿过 isolation 和 level shifter，测试模式下这些单元未必打开。

controller 数量由此变成第一个功耗杠杆。controller 少，面积和静态功耗低（工程推断），但每颗 memory 更容易被排进串行 step，测试时间长；controller 多，并行度高，测试时间短，但峰值功耗、面积和布线压力都上升。这个 trade-off 和外部研究里的 memory grouping 是同一个问题：分组越粗，面积越省，但功率和测试时间的平衡越难（EWDTS 2015；NG-RES 2026）。

电源域还会影响测试时钟。每个域的主时钟必须在测试模式下可用；如果 memory clock path 上有 clock gating cell，需要 `add_dft_clock_enables` 打开（p.44）。如果测试时把域 power gate 掉，controller 和 memory 都无法工作，必须先让 PMU 或测试序列把域唤醒。

### 2.3 检查清单

| 检查项 | 目的 | 手册依据 |
|---|---|---|
| 读入 UPF/CPF，逐宏核对 `power_domain_island` | 确认工具分岛与设计意图一致，域名不能代替岛标识 | p.66–68 |
| 检查嵌套 domain 和 always-on 区域 | 嵌套会拆 controller；always-on 区域常放 BISR/fuse controller 和 PMU，MBIST controller 与 repair register 跟随 memory 域 | p.67、p.186；Semiengineering 2013 |
| 检查每个域的测试时钟与 clock gating | 时钟不可达或门控关闭，MBIST 跑不起来 | p.44 |
| 检查跨域 BISR 控制信号 | `toBisrSi_Gx`、`bisrClk_Gx`、`PwrDomGrpEn` 等跨域信号需要 isolation/level shifter | p.230–231；工程推断 |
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
b = bits per word
c = number of columns / column mux
```

`memlibCertify` 不校验这个属性（p.884）。也就是说，库里的系数写错或留成 `auto`，工具不会报错，只会按错误值分组。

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

这些数字只说明量级。真实项目要用供应商 datasheet 的平均读写功耗替换 `auto`，并确认测试频率、读写模式和 PVT 与 datasheet 的口径一致。如果一颗 macro 的估算值已经超过 `max_power_per_step`，普通分组解决不了，因为 SCR10 拆的是 memory group，不是单颗 memory 的测试过程。手工把算法分段、用 `preserve_bist_inputs` 跨 TestStep 保留状态（p.81）可以把一颗 memory 拆到多个 step，但那会改变测试流程和覆盖率验证，不能当作默认手段。更常见的选择是降频、换算法、改供电方案，或者接受超限。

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

### 4.1 手册事实

同一个 TestStep 内列出的多个 Controller 并发执行；多个 TestStep 之间串行（p.122）。仿真 testbench 默认让所有 controller 并行运行（p.116）。制造 pattern 默认按 clock group 生成独立的 Patterns 或 MemoryBist wrapper（p.241）；`max_async_clock_sources` 默认不限，可以把所有 controller 放进一个 pattern，并行运行，允许它们属于不同异步频率组（p.118）。pattern 还可以按 TestStep 或 ProcedureStep 拆文件，在中间插入 VDD bumping 或 PMU 测量（p.119）。

这几条放在一起，说明一个关键事实：**controller 内部的 step 预算是局部的；跨 controller 的并发由 pattern 的 TestStep 结构决定。** 手册没有给出一个跨 controller 的全局功耗预算属性。2023.1 可核验的机制是“先按单步预算分组，再在 pattern 里决定哪些 controller 同批”。

### 4.2 为什么单步预算不够

假设四个 controller：A 最重 step 180 mW、完整测试 10 ms；B 160 mW、9 ms；C 90 mW、6 ms；D 70 mW、5 ms。每个都低于 200 mW 的单步限制。共享电源轨总预算 360 mW，非 memory 负载固定 80 mW，memory 只剩 280 mW。

| 普通 TestStep 排法 | 各批 memory 功耗 (mW) | 含外围 (mW) | 测试时间 (ms) | 预算判断 |
|---|---:|---:|---:|---|
| ABCD 同批 | 500 | 580 | 10 | 超限 |
| AC → BD | 270 / 230 | 350 | 19 | 满足，余量 10 mW |
| A → B → C → D | 180 / 160 / 90 / 70 | 260 | 30 | 满足 |

如果只看 `max_power_per_step`，四个 controller 都合格；放到同一条电源轨上，总功耗 500 mW，加外围 580 mW，已经超过 360 mW。这就是“单步预算不是芯片预算”的具体表现。

### 4.3 批次优化：把问题写成任务调度

把每个 controller 看成一个不可抢占的任务，有峰值功耗 `p` 和持续时间 `t`。一个批次内的任务并发，批次之间串行。目标是在 memory 预算内最小化总时间。四个任务只有 75 种有序集合划分，可以穷举。

| memory 预算 | 最优批次 | 峰值 (mW) | 总时间 (ms) |
|---:|---|---:|---:|
| 280 mW | AC → BD（CB → DA、CA → DB 等等价） | 270 / 230 或 250 / 250 | 19 |
| 360 mW | AB → CD | 340 / 160 | 16 |
| 500 mW | ABCD | 500 | 10 |

280 mW 那一行是正确算法：360 mW 总预算减去 80 mW 非 memory 负载。360 mW 那一行是常见错误：把总预算当成 memory 预算，得到 16 ms 的“更优”排法，但加上 80 mW 后实际是 420 mW，超轨。500 mW 那一行是完全不限制并发，测试时间最短，峰值最高。

<details>
<summary>本地 Python 穷举：所有有序分批、预算检查和 makespan</summary>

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
    ans = None
    for part in partitions(list(P)):
        peak = [sum(P[m] for m in b) for b in part]
        if max(peak) > budget:
            continue
        span = sum(max(T[m] for m in b) for b in part)
        if ans is None or span < ans[0]:
            ans = (span, part, peak)
    return ans

for budget in (280, 360, 500):
    print(budget, best(budget))
```

```text
280 (19, [['C', 'B'], ['D', 'A']], [250, 250])
360 (16, [['B', 'A'], ['D', 'C']], [340, 160])
500 (10, [['D', 'C', 'B', 'A']], [500])
```

280 mW 有多个并列最优解；表里列 AC → BD，代码可能返回 CB → DA，二者都是 19 ms。原因是穷举顺序不同，先遇到哪个就返回哪个。

</details>

这个模型是保守的：批内用各 controller 最重 step 的功耗，批间直接相加，忽略配置、切换和时钟启动开销。它适合在项目早期判断“要不要分批”和“分几批”，不能替代门级功耗仿真。真实排批次时，还要把每条电源轨、每个电压岛和每个局部供电区域分开算；不同电源岛也可能共用上游电源。

### 4.4 PSRT 的并发控制

静态 retention 测试占完整 memory test 的很大一部分，甚至大部分（p.777）。PSRT 把 retention 测试拆成 `start_to_pause`、`pause_to_pause`、`pause_to_end` 三个子阶段，所有 controller 完成当前子阶段后才进入下一次 pause（p.778–779）。手册明确说，PSRT 也可以按 controller group 串行执行，目的就是降低 PSRT 期间的功耗，限制同时运行的 controller 数量（p.782）。组号是标签，按首次出现顺序执行（p.783–784）。

这条机制容易误读。PSRT 测的是 memory cell 的保持时间，不是 SRAM 的低功耗 retention 引脚。它不会自动把 memory 切到 retention 模式，也不验证 retention 电源开关。它降低的是 PSRT 子阶段中 controller 的并发活动；pause 本身是等待，memory 空闲，功耗主要来自漏电。

p.783 的分组写法如下（这里只保留分组相关字段）：

```text
TestStep(0) {
  MemoryBist {
    parallel_retention_time : 2ms;
    Controller(A) { parallel_retention_group : 1; }
    Controller(B) { parallel_retention_group : 1; }
    Controller(C) { parallel_retention_group : 2; }
    Controller(D) { parallel_retention_group : 2; }
  }
}
```

### 4.5 外部研究把问题推到哪里

外部研究不证明 Tessent 2023.1 的具体行为，但能说明手工排批次的局限，以及更系统的方法能拿到什么。

ITC 2024 的 *Power-Aware Test Scheduling for Memory BIST* 指出，嵌入式 memory 数量增加会提高 memory test 阶段的功耗，常用的人工 memory test scheduling 需要更系统的方法替代；目标是在给定 power budget 内，通过并发测试最小化测试时间。论文的工具链会监控 memory 实例和 MBIST instrument 的功耗，并为商业 DFT 工具优化调度（[DOI](https://doi.org/10.1109/itc51657.2024.00060)）。

NG-RES 2026 的 *Integrated Memory Grouping and Power-Aware MBIST Scheduling for MPSoCs* 把问题写成 RCPSP：每个 memory 是一个带测试功耗和测试时间的任务，约束是全局功率上限 `Pmax` 和最大并行 MBIST controller 数 `Bmax`，目标是最小化 makespan。论文用 LPT 贪心求解，并在四个 MPSoC block 上对比商业 MBIST 工具，最多减少 53% 测试时间。论文还提到，商业调度器可能在 `Pmax` 以下留额外余量以避免功率尖峰，这会增加空闲区间、拉长测试时间（[DOI](https://doi.org/10.4230/OASIcs.NG-RES.2026.3)）。

更早的 EWDTS 2015 已经把 peak power、UPF power domain 和 test time 放进 memory BIST grouping（[DOI](https://doi.org/10.1109/ewdts.2015.7493148)）；ATS 2017 把 grouping 和 scheduling 分成两阶段，在功率约束下同时优化测试时间和面积（[DOI](https://doi.org/10.1109/ats.2017.56)）。这些工作和 Tessent 的 CCR3/SCR10/TestStep 机制是同一个设计空间的不同抽象层。

### 4.6 和 Tessent 2023.1 的关系

2023.1 手册能核验的是：单步预算、controller 内分组、TestStep 并发、PSRT 分组。手册没有记录跨 controller 的全局功耗预算属性，也没有记录自动调度器。Siemens 的 datasheet 宣称 “Power-aware test and repair for multiple power domains”，产品页宣称 “Power-aware on-chip self-repair”；从业者文章（仅检索摘要）也提到 Tessent 支持 power-aware test scheduling，但这些声明的具体版本和实现方式需要实机确认。

还有一个容易踩的坑：p.118 说 `max_async_clock_sources` 默认不限，可以把所有 controller 放进一个 pattern 并行；p.241 又说默认每个 clock group 生成独立 wrapper。两处表述的适用条件要按实际 pattern 类型核对（工程推断）。排批次时不要假设“写进同一个 TestStep 就一定会同批执行”，要看生成的 PatternsSpecification 和最终 pattern 文件。跨 clock group 的 controller 能否同批，取决于 tester 的时钟能力和 `max_async_clock_sources` 设置。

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

### 5.4 BISR 按域修复

BISR 是低功耗设计里最容易出错的部分之一。默认所有可修复 memory 在同一个 power domain、一条 BISR chain（p.185）。多电源域时，每条 chain 属于一个 power domain group；上电时 BISR chain 内容未知，必须清零或加载修复信息（p.209）。`PowerDomainGroupEnable_<pdg>` 可以选择要初始化的 chain，同时保留其他域的修复信息（p.209）。多域时只清 enabled 的 chain（p.212）。

修复过程由 PMU 和 BISR controller 握手：`enable_from_pmu_connection` 决定下一次 `resetN` 上升沿是否加载该域的修复信息；`busy_to_pmu_connection` 表示正在加载；`done_to_pmu_connection` 表示加载完成；全局 `BisrGo` 确认成功（p.213）。多域协议里，`PwrDomGrpEn` 是 3-bit 输入，任意组合，必须在 `resetN` 下降沿前稳定；组按 `power_domain_priority_order` 顺序修复（p.230–231）。修复时间近似为 `Tclk × bisrChainLength`，多域时 chain length 是所选组之和（p.232）。功能修复时钟建议不超过 50 MHz；10 MHz 下 5000-bit 链约 1 ms（p.214）。

p.213 的连接写法如下（这里只保留一个域）：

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

如果 BISR 的面积或上电时间压力大，Repair Sharing 让多颗 memory 共享 BIRA/BISR 硬件。手册明确说，它能降低 memory repair 带来的面积和上电时间增量（p.283）。代价是同一 repair group 内一颗 memory 的失败会占用所有实例的同一 spare element，可能影响 yield；共享条件包括相同 repair type、相同 spare size、并行 repair 接口等（p.283–284）。启用后要重新核对 BISR chain 长度、按域使能和修复时间，因为共享改变了链的结构。

BISR 的功耗策略有两层。第一层是按域使能，只加载刚上电的域，其他域保持稳定，避免重复修复和无效翻转（p.209、p.213）。第二层是制造 pattern 的断电策略：post-repair 的每个 clock group pattern 自包含，芯片可以在 clock group 之间断电，BISR chain 从 fuse box 重新加载（p.245）；pre-repair 和 repair 期间必须持续供电，不能断（p.246）。这两层一个管上电修复，一个管测试流程，不能混用。

厂商技术文章把 BISR 分域的动机讲得更直白：电压岛或电源域会让传统的单链 BISR 失效；每个域至少需要一条 repair shift chain；PMU 告诉 fuse controller 加载哪些链，其他链保持稳定；PMU 和 fuse controller 必须放在 always-on 域，MBIST controller 和 repair register 放在各自 memory 所在的域（[Semiengineering, 2013](https://semiengineering.com/bist-for-low-power-devices/)）。这段是厂商技术博客，不是独立验证，但和手册的 per-domain chain、按域使能、PMU 握手完全对得上。

### 5.5 测试频率与电压

降低测试频率会降低动态功耗，但不会降低总能量；测试时间变长，总能量大致不变，漏电能量还会增加（工程推断）。更麻烦的是 at-speed 覆盖：有些 memory 故障只有在应用频率下才暴露，降频可能漏掉。降频应该作为最后手段，而不是首选。

手册支持在 pattern 中间插入 VDD bumping 或 PMU 测量（p.119），也支持 fuse 编程时用 `force_voltage` 切换编程电压（p.247）。这些是测试流程的电压控制，不是自动 DVFS。低功耗域如果需要不同的测试电压或时钟，要在 pattern 里显式安排 mode switch，并确认 memory 的测试模式、isolation 和 level shifter 在该电压下都成立。

## 6. 工具边界清单

| 能力 | 2023.1 手册的证据 | 缺口 | 替代做法 |
|---|---|---|---|
| 跨 controller 的全局功耗预算 | 只有 `max_power_per_step` 的单步约束（p.92） | 没有芯片级 budget 属性 | 手工排 TestStep 批次；或接外部调度器 |
| 动态 IR-drop / EM | 无 | 不建模电源网络 | 门级功耗 + IR-drop 工具，用实际 pattern |
| 功能逻辑活动 | 明确排除在估算外（p.92–93） | 不建模 | 测试时关闭功能逻辑；用 SAIF/VCD 反标 |
| UPF 电源意图检查 | 只用 UPF/CPF 分岛（p.66–67） | 不检查 isolation/level shifter/retention | UPF-aware 仿真 + 静态检查 |
| clock gating 插入 | 支持指定 clock gating cell（p.70）；clock path 有 gating 需 `add_dft_clock_enables`（p.44） | 不自动优化功能逻辑时钟树 | 综合/DFT 插入 + 门级功耗分析 |
| memory power mode / retention 引脚 | `IclPorts` 可静态控制（p.508） | 不自动生成低功耗序列 | 手写 iProc/ProcedureStep，做 UPF 仿真 |
| PSRT | 支持 controller group 降功耗（p.782） | 只测 cell retention | 另做 retention 引脚/电源模式测试 |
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

按每条电源轨设 `max_power_per_step`，不要用一个全局 500 mW。先减掉非 memory 负载，再按项目裕量要求留余量（工程推断），剩下的才是 memory 预算。逐宏填 `MilliWattsPerMegaHertz`，确认不是 `auto`。设 `max_memories_per_step` 作为辅助，不作为功耗代理。设 `max_test_time_per_controller` 和 `max_steps_per_controller` 时，检查是否和功耗拆分冲突；约束太紧，工具可能无法同时满足。

### Phase 3：排批次

生成 PatternsSpecification，检查每个 TestStep 里实际列了哪些 controller。按电源轨预算把 controller 分批，优先把最重的 controller 分散到不同批次。PSRT 用 `parallel_retention_group` 限制并发组。跨 clock group 的批次要先确认 pattern 生成和 tester 时钟能力。需要 VDD bumping 或 PMU 测量时，用 `split_patterns_file` 在中间拆文件（p.119）。

### Phase 4：验证

用 UPF-aware 仿真验证 isolation、retention、power switch、level shifter 和 PMU 握手；用门级功耗仿真或 IR-drop 工具跑实际 pattern，不要用默认“所有 controller 并行”的仿真 testbench 代替制造 pattern；检查未选中域的 X 传播；检查 BISR 在部分域未上电时是否死锁；检查 post-repair 断电再上电后修复信息是否恢复。

### Phase 5：签核

签核表至少包含：每个域的峰值/平均功耗、每条电源轨的 IR 余量、总测试时间、覆盖率、BISR 上电时间、最坏 PVT 下的功耗。把 `max_power_per_step` 的估算口径、非 memory 负载假设、memory 系数来源写进签核记录。否则下一次项目换一颗 memory，数字就不可比。

## 8. 结论

Tessent MBIST 的低功耗设计，核心不是调一个参数，而是把三条约束分开处理：电源岛决定 controller 能不能合并，`max_power_per_step` 决定 controller 内 memory 怎么分步，TestStep/pattern 决定跨 controller 的并发。工具把第一条做成硬约束，把第二条做成估算阈值，把第三条留给 pattern 结构；三条之外的 controller、时钟树、功能逻辑和 IR-drop，工具不建模。

如果只做一件事，先核对 `max_power_per_step` 的估算值和芯片电源轨预算之间的差额，再决定是否需要跨 controller 分批。如果做两件事，再加上 BISR 分域和 PMU 握手检查，因为低功耗域的修复最容易在上电时出错。降频放在最后，它降低峰值，但不降低总能量，还可能牺牲 at-speed 覆盖。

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
| p.44 | clock gating cell 与 `add_dft_clock_enables` |
| p.66–68 | UPF/CPF、power domain island、`report_memory_instances` |
| p.70 | cell selection 与 clock gating cell |
| p.81 | `preserve_bist_inputs` |
| p.91 | CCR3 |
| p.92–93 | SCR10/SCR11、功耗估算口径、关闭功能逻辑 |
| p.116–119 | 仿真/制造 pattern、controller 并行、clock group、VDD bumping |
| p.122 | TestStep 内 controller 并发 |
| p.185–189 | BISR 分域、chain order |
| p.209–214 | BISR 上电、按域使能、PMU 握手、修复时钟 |
| p.230–232 | 多域 BISR 协议、`PwrDomGrpEn`、修复时间 |
| p.241 | 每个 clock group 独立 wrapper |
| p.245–246 | post-repair 可分 clock group 断电；pre-repair 必须持续供电 |
| p.283–284 | Repair Sharing 的面积/上电时间收益与共享条件 |
| p.453 | `MilliWattsPerMegaHertz` 与 auto 公式 |
| p.508 | `IclPorts` 控制 memory power mode |
| p.777–784 | PSRT、controller group 降功耗、组序 |
| p.884 | `memlibCertify` 不校验 `MilliWattsPerMegaHertz` |

本文的本地算例只验证分批逻辑，不代表 Tessent 实机结果。需要把算例换成项目数据时，至少替换三组输入：memory 实例与电源岛/供电轨映射、各宏功耗系数与 MBIST 频率、各轨预算和允许的总测试时间。
