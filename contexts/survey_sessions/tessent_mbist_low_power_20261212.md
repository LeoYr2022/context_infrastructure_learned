# Tessent MBIST 低功耗设计：从电源岛到测试批次

**先按电源岛划分 Controller，再限制每个 Controller 内的并测功耗，最后按供电预算安排跨 Controller 的 TestStep。** 只设 `max_power_per_step` 会漏掉两个来源：其他同时运行的 Controller，以及存储器以外的电路。

依据：[Siemens EDA Tessent™ MemoryBIST User’s Manual for Use With Tessent Shell](../../adhoc_jobs/userguide/tshell_mbist_user.pda)，2023.1，Document Revision 28。下文为 PDF 物理页。手册结论 L1；算例仅用本地 Python 验算。未运行 Tessent、功耗仿真或动态 IR-drop 分析。

> 机制层面的完整拆解（含 Repair Sharing、外部学术证据与复核记录）见 [Tessent MemoryBIST 低功耗设计：三条约束、一个缺口与落地流程](./tessent_mbist_low_power_architecture_survey_20261212.md)。本文只讲怎么排批次。

## 1. 插入前：确定哪些宏可以一起测

| 决策 | 手册事实 | 工程检查 |
|---|---|---|
| 谁能共用 Controller | UPF/CPF 描述电源域。不同 power-domain island 分配不同控制器，即使域名相同（p.66–68）。 | 用 `report_memory_instances` 逐宏对照 `power_domain_island`、实例路径和预期供电状态。域名不能代替岛标识。 |
| 哪些宏能放进同一 Step | 先满足算法、操作集等兼容条件，再按 SCR10 限制并测数量与估算功耗；SCR11 还限制每个 Controller 的测试时间与步数（p.91–93）。 | 对照生成的 `DftSpecification` 检查实际成员；若单宏已超预算，拆组无法解决。 |
| 估算是否可信 | 每个宏按 `Core/Memory` 中的 `MilliWattsPerMegaHertz × 时钟域频率(MHz)` 估算，不含控制器和外围功能逻辑（p.92–93）。`memlibCertify` 不校验该系数（p.884）。 | 对照 SRAM 厂商功耗表、测试频率、读写模式和 PVT。系数缺失或为 `auto` 时先核实实际取值，不按零计算。 |

**配置入口**（p.42–43）：用 `report_config_syntax DefaultsSpecification/DftSpecification/MemoryBist` 核对本机版本。该版手册的 `max_power_per_step` 默认值为 500 mW，p.43 的 250 是示例。`max_memories_per_step` 默认不限。数量限制可以辅助控制并发，但同样数量的宏功耗可能相差很大。

## 2. 生成 Pattern：把各控制器的功耗放回同一条时间轴

**手册事实**：默认仿真流程并行运行目标控制器（p.116）。普通 MBIST 中，同一个 `TestStep` 内列出的 Controller 并行执行，多个 `TestStep` 依次执行（p.122）。因此，内部 Step 编号相同不代表多个控制器在同一时刻进入该步。

**工程算例**：假设 A/B/C/D 各自最重的内部 Step 为 180/160/90/70 mW，各自完整测试需 10/9/6/5 ms。四者都满足 200 mW 的单步限制。共享供电预算为 360 mW，假设每批非存储器负载固定为 80 mW，宏的可用预算就只有 280 mW。

| 普通 TestStep 排法，箭头表示串行 | 各批宏功耗估算 (mW) | 最重一批含外围 (mW) | 测试时间 (ms) | 预算判断 |
|---|---:|---:|---:|---|
| ABCD | 500 | 580 | 10 | 超限 |
| **AD → BC** | 250 / 250 | 330 | 19 | 推荐，余量 30 mW |
| AC → BD | 270 / 230 | 350 | 19 | 满足，余量 10 mW |
| A → B → C → D | 180 / 160 / 90 / 70 | 260 | 30 | 满足 |

**建议先验证 AD → BC**。它与 AC → BD 同为 19 ms，但两批并发均为 250 mW（含外围 330 mW，余量 30 mW），优于 AC → BD 的 350 mW（余量 10 mW）。优化目标分三级：先满足预算，再最小化测试时间，最后最大化最差批次余量；AD → BC 比完全串行少 11 ms。算法和测试频率保持一致，只调整完整 Controller 的启动批次。这里用各 Controller 最重 Step 之和保守估算宏负载，批内取最长时间、批间求和，忽略配置与切换开销。330 mW 不是实测瞬态峰值；如果余量不足，需重新分批。对每条共享电源轨及局部供电区域分别复核，不同电源岛也可能共用上游电源。

<details>
<summary>本地 Python 核算：每个控制器恰好出现一次、单步上限、批次预算与时间</summary>

```python
from collections import Counter
p = dict(A=180, B=160, C=90, D=70)
t = dict(A=10, B=9, C=6, D=5)
for groups in [['ABCD'], ['AC', 'BD'], ['AD', 'BC'], list(p)]:
    assert Counter(''.join(groups)) == Counter(p.keys()) and max(p.values()) <= 200
    w = [sum(p[c] for c in g) for g in groups]
    print(groups, w, max(w)+80, sum(max(t[c] for c in g) for g in groups), max(w)+80 <= 360)
```

```text
['ABCD'] [500] 580 10 False
['AC', 'BD'] [270, 230] 350 19 True
['AD', 'BC'] [250, 250] 330 19 True
['A', 'B', 'C', 'D'] [180, 160, 90, 70] 260 30 True
```
</details>

## 3. 两个不能直接套普通分批的场景

**保持测试**：PSRT 仅支持 `SMarch`、`SMarchCHKB`、`SMarchCHKBci`、`SMarchCHKBcil`、`SMarchCHKBvcd` 五种库算法，手册建议先跑 `HWDefault` 或 `RunTimeProg` 常规 BIST 保覆盖（p.777）；用 `parallel_retention_time` 自动生成三子阶段时不应再指定 `retention_test_phase`（p.783）。分组控制使用 `parallel_retention_group`：每个子阶段都按同一组序执行，组内并行，所有组完成当前阶段才进入下一阶段。组号是标签，按首次出现顺序执行（p.778、782–784）。例如：

```text
start_to_pause：AD → BC → 等待
pause_to_pause：AD → BC → 等待
pause_to_end  ：AD → BC
```

这种静态数据保持测试不等于验证 SRAM 的低功耗 retention 引脚。另一个边界是拆分同一软算法：如果后一阶段依赖前一阶段留下的内容，须按 p.81 使用 `preserve_bist_inputs`（该分段只在时间上切分阶段，不能降低单颗 SRAM 读写活动期间的功耗）。

**断电后修复**：若启用 BISR，按电源域组检查修复链和 PMU 握手。p.230 以 3 组为例展示 `PwrDomGrpEn`、`PDGDone_Gx` 和 `bisrCEDis_Gx`（实际使能位宽等于分组数，p.209、213）。全局成功必须同时满足 `BisrDone=1` 且 `BisrGo=1`（链超时也会拉高 `Done` 并置 `Go=0`，p.213、233）；PMU 超时须区分正常完成与故障返回：正常修复按 p.232 的上界 $T_{\text{repair\_max}}$ 加初始化裕量核算，不能直接套用理论下界 $T_{\text{repair\_min}}$；若看门狗需等到硬件自报断链，还要覆盖链完整性检查的最大计数窗口（默认最长计算链长的 4 倍计数，p.233），不能把正常上界加少量裕量当阈值。判读以 `BisrDone=1` 为结果有效、`BisrGo` 判成败。`PwrDomGrpEn` 相对 `resetN` 下降沿建立要求（p.231）及串行修复接口在 `bisrCEDis` 拉低后的跨时钟域等待（p.230）在 STA 中均为 false path，必须用功能仿真确认。修复域组、MBIST 电源岛和功耗调度批次应分别建表。

## 4. 项目验收建议（待实机验证）

1. **供电与可测性**：按宏规格和 PMU 时序检查 sleep、shutdown、retention、隔离、时钟可用及唤醒等待。逐项验证测试期间可读写、关断域不向活动域传播 X、退出后恢复功能控制。不能由分岛结果推断引脚绑值或隔离已正确实现。
2. **覆盖与时间**：核对每个计划测试的实例、算法、地址范围和频率。比较改组前后的实际启动、完成、GO 结果和总时长。`reduced_address_count` 用于缩短仿真（p.116、122），不能用缩减地址的结果证明全地址覆盖。
3. **功耗与压降**：从生成的测试波形确认并发窗口，结合宏模型、时钟树和功能逻辑活动做分轨功耗及动态 IR-drop 分析。对超限窗口优先拆并发组；若需降频，先确认目标故障是否要求 at-speed（手册 p.771–772 明确 AC 参数故障依赖系统周期速度检出）。

落到具体芯片需要三份输入：宏实例与电源岛/供电轨映射、各宏功耗系数与 MBIST 频率、各轨预算和允许的总测试时间。已有插入结果时，再用 Controller/Step 清单与测试时长替换算例数据。
