# Memory BIST 低功耗设计：预算落在哪一级，并发就由谁管

**结论：memory BIST 的低功耗不是"把测试调慢"，而是先回答三个问题——预算按哪一级相加、候选批次在指定电源状态下有没有通路、超限时还能动什么。Tessent v2023.1 的 `max_power_per_step` 只约束单个控制器内 memory group 的估算值，不做跨控制器合计；跨控制器并发由 TestStep 成员和 PSRT 手工分组决定，没有按功耗自动求和的机制。Synopsys 与 Cadence 的公开资料没到配置级，按"支持低功耗"推断出自动分批会出错。**

本文面向准备做 MBIST 插入评审的 DFT 工程师。目标是在评审时能判断：哪些宏可以同时测、由哪一级限制并发、单宏仍超限时改什么、放行前还缺哪份证据。

证据按两级标注。**已核**：回查同版手册页、可访问全文或原文，定位与摘录都在记录里；**线索**：只有摘要、专利、二手镜像或厂商概述，能说明方向但不能支撑配置级结论。Tessent 手册事实逐页核验；本地 Python 算例可复算；未运行 Tessent，未做功耗、IR-drop 或 UPF 仿真，未经硅上验证。

## 0. 一页决策表

| 症状 | 先查什么 | 可采用的动作 | 容易走错的方向 |
|---|---|---|---|
| 多个控制器同时跑，某条轨压降超限 | 这条轨上还挂了哪些宏和非存储器负载；测试程序里控制器的实际启动顺序 | 在顶层按轨分批启动、错开 TestStep、关闭测试期间的功能逻辑 | 只调 `max_power_per_step`。它管不到控制器之间的合计 |
| 单颗宏独占就超限 | 该宏 datasheet 的读写电流、测试频率、操作序列 | 核准功耗系数、调整操作集或端口并发（需故障仿真确认）、加固局部供电；最后才降频 | 继续拆批。拆批不改变单宏激活期间的功耗 |
| 测试时间超标 | 各 controller 的时长分布、批次切换开销 | 按供电轨混批而不是限制并发数；合并短宏 | 追求"最大并发数"，它既可能不安全也可能过保守 |
| 低功耗域在测试模式下行为不对 | 域映射、隔离/电平转换、时钟可达性、PMU 唤醒序列 | 先修通测试通路，再谈并发 | 把 `report_memory_instances` 的 island 结果当电源意图已正确 |
| 上电修复超时或重复加载 | BISR chain 分组、`PwrDomGrpEn`、PMU 握手 | 按域使能、只清所选链、按上界算超时 | 用理论下界当 PMU 超时 |

## 1. 预算有五种，别混着花

同一个"功耗预算"在项目里指至少五件不同的事，约束对象、时间窗和验证手段都不同。混用会让评审结论看起来成立、实测不成立。

| 预算类型 | 约束什么 | 典型来源 | 谁能保证 | 不能推出 |
|---|---|---|---|---|
| 峰值电流 / 瞬态压降 | 单个时钟沿附近的电流尖峰与局部 IR-drop | 宏电流模型、PDN 分析、封装模型 | 动态 IR-drop 仿真与硅上测量 | 平均功耗合格不等于压降合格 |
| 测试阶段平均功耗 | 按读写平均系数估算的测试活动功率与热 | 宏 datasheet 的读写平均系数（mW/MHz）× 频率 | 工具分组阈值 + 顶层排程 | 手册未声明求平均的时间窗；估算不含控制器与功能逻辑 |
| 单次能量 | 一次测试事件的总能量（热、电池） | 平均功率 × 时长 | 时间线积分 | 降频通常不降动态总能量；漏电能量随耗时增加 |
| 测试时间 | 总测试时长与单控制器时长 | 算法长度、频率、批次数 | 排程与 pattern 生成 | 并发越低时间越长 |
| 电源状态合法性 | 某状态下哪些域可访问 | UPF/CPF、电源状态表 | 电源意图 + 仿真 | 功耗合格不代表通路成立 |

Tessent 的 `max_power_per_step` 落在"测试阶段平均功耗"这一行，而且只算存储器。手册把它写成 SCR10 的分组规则：memory group 被拆到 `max_power_per_step` 与 `max_memories_per_step` 不被超过为止（[手册 p.92](../../adhoc_jobs/userguide/tshell_mbist_user.pda)）。功耗计算"只依据 memory 的 `MilliWattsPerMegaHertz` 乘以时钟域频率，不包含控制器自身和周围功能逻辑"（p.92–93）。同一页还提醒，大时钟域里被排除的功能逻辑功耗可能显著，测试时需要关闭。

要注意手册没有声明这个估算对应多长的时间窗、活动因子或供电轨分析窗口。能说的是"按读写平均系数估算的 controller-step 存储器功耗"，不能直接当某条轨的最坏窗口预算用。

`MilliWattsPerMegaHertz` 是读写平均功耗（p.453），默认 `auto` 用 `b * (0.0004 + c * 0.00008)` 估算，其中 `b` 是每字位数、`c` 是列数或列复用选项。`memlibCertify` 不校验该系数（p.884）。所以这个数字的可信度取决于项目自己填的库数据，不取决于工具认证。

这一节的结论只有一句：把 `max_power_per_step` 当芯片功耗预算，会同时漏掉控制器之间的并发和 memory 以外的电路。

## 2. 谁决定哪些宏同时跑

### 2.1 Tessent：单步预算只管控制器内部

证据链是完整的，四段拼起来才能看出边界：

1. `max_power_per_step` 出现在 SCR（step compatibility）规则段，作用对象写的是 memory group（p.92）。
2. 同一 TestStep 内列出多个 Controller wrapper 时，它们并发执行（p.122）；TestStep 之间串行。
3. `max_async_clock_sources` 默认 `unlimited`，手册明说这会把所有 controller 放进单个 pattern 并行，且可以属于不同异步频率组（p.118–119）。
4. 全书没有第二个以功耗预算为语义的属性：`power-aware` 0 命中，`budget` 仅 p.23 一句概述，`peak`、`instantaneous`、`IR-drop`、`di/dt` 全部 0 命中。

因此 `max_power_per_step` 只约束单个控制器内 memory group 的估算功耗，不约束多个控制器在同一时刻的合计负载。控制器内按功耗拆组是工具的；控制器之间没有按功耗求和的自动机制。

但"没有自动机制"不等于"没有跨控制器旋钮"。PSRT 的 `parallel_retention_group` 就是一个：控制器被分成 controller group，同组并行、组间顺序使能，手册给出的目的正是降低 PSRT 期间同时运行的控制器数量带来的功耗（p.782）。组号只是标签，执行顺序按首次出现排序（p.784）。它有三个限定：只在 retention 测试阶段；组划分由用户手工指定；手册未说明按组内合计功耗做校验。普通 MBIST 阶段手册未见等价的功耗加权属性，跨控制器并发仍靠 TestStep 成员和 `max_async_clock_sources` 决定（p.118–119、p.122）。

这一条直接决定低功耗策略落在哪里：单个控制器内的并发由工具管；多个控制器共轨时，普通测试的并发由 pattern 里 TestStep 的划分决定（工具生成，必要时在测试程序里改），retention 阶段可以用 `parallel_retention_group` 手工分组。两种情况都不能把 `max_power_per_step` 当合计预算用。

手册内部还有三处表述张力，评审时值得当场核实，不要替工具假设：

- `step` 一词在 p.92 指 controller step，在 p.122 指 Patterns TestStep，二者并发语义不同。SCR10 约束的是前者，不是后者。
- p.118–119 说默认把全部 controller 放进同一 pattern，p.241 又说 manufacturing pattern 默认按 clock group 生成独立 wrapper 与文件。p.241 位于 BISR repair 流程，但手册没有说明通用默认属性在 repair 流程被覆盖，所以"作用域不同"只是最可能的解释，不是已证结论。以实际生成物为准：生成一次 pattern，数 wrapper 和文件数。
- p.92 的 SCR10 用 `max_power_per_step` 拆 memory group，PSRT 用 `parallel_retention_group` 拆 controller group，两者都叫 group 但对象和阶段不同，评审记录里要分开写。

### 2.2 Synopsys 与 Cadence：公开证据没到配置级

两家都能查到"低功耗"叙事，但按本报告的标准（用户给定每宏权重 + 每步硬上限 → 自动产出批次），都缺配置级证据。

| 维度 | Siemens Tessent 2023.1 | Synopsys TestMAX SMS | Cadence Modus PMBIST |
|---|---|---|---|
| 每宏功耗输入 | `MilliWattsPerMegaHertz`，逐宏，可 `auto` | 可见索引片段未见每宏功耗字段；2015 厂商论文以"给定峰值功耗"为分组输入 | 专利按 memory cell instance 估算峰值功耗；产品手册级输入缺证 |
| 每步功耗上限 | `max_power_per_step`，默认 500 mW | 可见片段仅有 `-max_mem_num_per_proc`、`-max_mem_num_per_wrapper` 等数量上限 | 专利/短文提到"不超过功耗限值"，无配置项、单位、作用域 |
| 自动分批 | memory group 级，按估算功耗拆组 | 2019 厂商论文称分组可基于"limit on power consumption"，Server 决定并/串行；无阈值语法 | 2015 专利按加权目标优化 schedule；2017 专利按电源域静态串行 |
| 调度粒度 | 控制器内 memory group；跨控制器由 TestStep 与 PSRT 分组决定 | processor / wrapper / ring，ring 可按电源域划分 | memory 级（专利）、电源域级（专利）、实现后 GUI Scheduler |
| 输出可观测 | 生成 DftSpecification、pattern、报告 | `preview_dft.rpt`、grouping CSV（镜像线索） | 专利称生成 grouping table；产品报告格式缺证 |
| 证据层级 | 同版手册，已核 | 一手论文 + 二手手册镜像，配置级缺证 | 一手专利 + 会议短文，产品配置级缺证 |

这张表的用法不是排名，而是防止两类错误：把 Tessent 的属性当成行业通用能力，或者把某家的专利当成已交付功能。公开可检索的一手资料中没有配置级证据表明 Synopsys 或 Cadence 支持按用户给定的每宏功耗权重与每步硬上限自动生成批次。注意这是检索范围的结论：两家的完整手册都要账号，未读到的章节不能算"不存在"。

还有一条必须写进全景的线索：Siemens 作者在 ITC 2024 发表的 power-aware test scheduling 论文，摘要明确说在给定 power budget 内优化 memory test scheduling，并称多种算法用于某商用 DFT 工具（[ITC 2024, pp.384–390](https://doi.org/10.1109/ITC51657.2024.00060)）。它不能反推 v2023.1 已有该能力，也不能给出配置语法，但说明"商用工具不做跨控制器功耗调度"这个判断在更高版本上可能不成立。NG-RES 2026 也描述某商用方案在功耗预算下调整并行 test plan，同样未点名产品。评审时若项目用的是 2023.1 之后的版本，这条线索要先去 release notes 核实。

要闭合这个缺口，只能拿同版手册或让 FAE 演示一个具体场景：同一电源域内放四到六颗不同功耗的宏，给一个每步上限，看是否需要手工分组、有没有每宏权重字段、上限是硬约束还是提示、导出哪些报告、实际启动序列是否跨控制器重叠。Synopsys 的完整手册在 SolvNetPlus 登录后，Cadence 的 PMBIST 专用手册同样需要账号，公开镜像只够做线索。

## 3. 排一次给评审看

用一组合成数据把四种策略放在同一时间轴上。宏分布两条轨：r1 上 A 180 mW/10 ms、B 160/9、C 90/6，r2 上 D 70/5、E 45/7、F 40/4；r1 预算 300 mW、背景 50 mW，r2 预算 160 mW、背景 40 mW，芯片总预算 560 mW。批内并行、批间串行，批时长取最长宏。脚本与全部输出见附录。

| 策略 | 方案 | 总时长 | 判定 |
|---|---|---|---|
| 只看芯片总预算 | `{A,B,E}` → `{C,D,F}` | 16 ms | **非法**：`{A,B,E}` 在 r1 上 390 > 300 |
| 统一并发上限（任意同规模组合都合法） | 逐个串行 | 41 ms | 合法但过保守：因为 `{A,B}` 同轨冲突，上限只能取 1 |
| 按供电轨混批 | `{A,D}` → `{B,C,E,F}` | 19 ms | 合法，r1 峰值 300、r2 峰值 125 |
| 全局并发上限 + 非法对排除（每批仍完整检查分轨与总预算） | `{A,D,E}` → `{B,C,F}` | 19 ms | 合法，与分轨排程同解 |

三个可以直接拿去评审的判断：

只满足芯片总预算不足以保证每条供电轨不超限：算例中 `{A,B,E}` 合计 475 mW、低于 560 mW 总预算，但在 r1 轨上达到 390 mW，超过 300 mW 的轨预算。

第一，"统一并发数"这个抽象本身有代价。存在一对同轨冲突，就会把上限压到 1，退化成全串行。真正需要表达的是每条轨的上限，而不是一个数字。

第二，收益不是固定的。按供电轨混批把同一组合成输入的总时长从 41 ms 降到 19 ms，而同质同轨用例没有收益。所以报告不能承诺"按轨排程能省多少"，只能给方法。

第三，单宏超限时排程无解。把 X 设成 300 mW 放在 300 mW 预算、50 mW 背景的轨上，任何分批都放不下，只能回到宏本身，见下一节。

两点边界。第四种策略之所以仍要每批完整检查，是因为只排除非法二元组不能推出更大的批次合法：三个宏两两相容、三个放一起仍可能超轨。算例也不建模瞬态电流、切换开销、唤醒和修复事件，不证明任意设计都有同比例收益。它证明的只是"只按总量加法会把非法方案算成最优"和"并发数抽象会浪费可行并发"这两件事。

## 4. 单宏仍超限时，能动的比想象中少

排程手段用尽后，剩下的是宏本身和供电。这一节的结论先说：已核材料没有闭合任一候选措施的项目目标故障集与目标超限指标；摘要级措施只能当线索，不能进配置结论。已核材料里报平均功耗的居多，且多为 SPICE 或读写功耗模型计算，不是硅上测量；只有摘要的条目，能确认的只是它们未给出峰值或压降数据。因此任何"这样做能降 X%"的说法都要带上"降的是哪个指标、用什么方法测的、覆盖有没有单独验证"。

| 手段 | 主要改变 | 文献证据 | 代价与覆盖风险 |
|---|---|---|---|
| 降测试频率 | 周期平均功耗下降；单周期峰值在 scan 证据下基本不变；固定电压、相同操作数时动态总能量近似不变 | scan 上有原文（Badereddine 2005）；测试时间定理（Venkataramani 2014） | memory 侧只有 at-speed 必要性的证据（Borri 2005；Kinseher 2016），未见单宏频扫实测，覆盖损失没有量化数据 |
| 地址序改逐字线 + 只预充当前/下一列 | 平均功耗降 47.3–50.5% | Dilillo 2006，512×512、0.13 µm、SPICE，全文 | 需改列预充电控制（每列约 10 个晶体管）；峰值、压降、能量未测；覆盖只有作者论证，无故障注入 |
| row-bank 预充电（DWL） | 平均功耗降 48.9%，预充电降到 1/b | Lu 2007，256×256，SPICE，正文可访问 | 面积开销称可忽略；作者主张地址序未变故覆盖不降，无独立故障注入 |
| 字内偶/奇分簇 + 扩展 March C- | 峰值降约 42.5% | Awad 学位论文（非同行评审），90 nm 读写功耗模型 | 只改写版会丢部分纵向耦合；保覆盖的扩展版平均功耗回到基线，操作数 10→19，时间约 +90%；覆盖是作者对 March C-/耦合故障的论证，不是实测 |
| 减少 RES 次数到 2 | 功耗降 18.18% | Takher 2018，仅摘要 | 针对 dRDF 敏化；无覆盖率对照 |
| MBIST 地址发生器换低翻转 LFSR | 地址发生器自身动态功耗大降 | Krishna 2014，仅摘要 | 不触及阵列读写、位线预充电；对单宏电流无证据 |
| 测试期间关闭逻辑触发器翻转 | 芯片级动态功耗与压降下降 | Bhaskaran 2017，16 nm 硅片，VTS | 不关 SRAM 阵列；未拆分阵列与逻辑各占多少电流 |
| PDN 强化 / 去耦电容 | 瞬态压降改善（M3D scan 上 50.5%） | Koneru 2019；Wong 2007 | 面积、漏电代价；不是测试激励手段；单宏 MBIST 场景缺实测 |

按代价从低到高排，实际可执行的顺序是：

第一，核准功耗系数。`auto` 公式只是量级估算，`memlibCertify` 不校验系数（p.884）。用供应商 datasheet 的读写平均功耗替换，并核对测试频率与 PVT 口径。这一步不损覆盖，常被跳过。

第二，测试期间关掉不必要翻转。关闭功能逻辑时钟、逻辑触发器翻转属于这一类，收益在芯片级，不动 SRAM 阵列。手册在 p.93 也提示大时钟域的功能逻辑功耗可能显著。

第三，调整操作集或端口并发。多端口宏少开一个端口、读写错拍这一类做法，工程上常用来压低瞬时电流，但这是工程推断而非已核证据：本报告没有找到单宏 MBIST 上的对照实测，所引 Awad DFT 2011 的 60% 峰值降幅来自多宏聚类与读写错拍，不能直接平移。真要做，先确认目标故障集是否包含端口交互故障——少开端口可能正好抽掉激励，这一点需要故障仿真验证。

第四，宏内改造：预充电门控、row-bank、字内分簇。这是改存储器或外围电路，不是改配置。Dilillo 的平均功耗降幅接近一半，但只有 SPICE，且没有峰值与压降数据；Awad 的单宏峰值降幅要靠扩到 19 个操作才保住作者论证的覆盖，平均功耗与时间都还回去。做这一类改造要把版图、面积、测试时间一起算。

第五，供电侧加固。去耦电容和 PDN 强化改变的是供电响应，不改变存储器读写活动本身；对平均功耗与热没有直接作用。这一条是工程推断：所引证据分别来自 M3D scan 与一般 floorplan，未在单宏 MBIST 上验证，去耦电容本身还有面积与漏电代价。

降频放在最后，且只对不依赖 at-speed 的故障集成立。理由不是"降频没用"，而是它降的指标和通常要解决的指标不是同一个。在固定电压、相同操作数的前提下，平均功耗随频率下降、动态总能量近似不变；峰值电流是否下降没有 memory 实测，scan 上的原文说峰值与频率无关；而动态与边缘电阻缺陷的检出依赖 at-speed。所以降频前先确认目标故障集不含这类缺陷，否则可能用漏检换功耗，具体损失要做故障仿真才能评估。

## 5. 放行前查什么

评审要能回答"凭什么说这个配置可以放行"。分四层查，每层都有独立的失败模式。

| 层 | 查什么 | 通过条件 | 失败后改哪里 |
|---|---|---|---|
| 配置 | UPF/CPF 已读入；每宏 `power_domain_island` 与设计意图一致；`MilliWattsPerMegaHertz` 来源可追 | 逐宏映射表签字；系数非 `auto` 或有书面理由 | 回电源域或库数据，不在排程层修 |
| 生成物 | DftSpecification 的 memory group、TestStep 数量与成员；wrapper 与 pattern 文件数 | 与预期批次一致；跨 clock group 的拆分方式与测试程序假设一致 | 回工具分组参数；p.118–119 与 p.241 的差异以生成物为准 |
| 执行 | 实际启动序列与并发区间；TestStep 边界；唤醒与修复事件 | 无计划外重叠；每轨最坏窗口在预算内 | 回顶层排程或测试程序 |
| 硅前分析 | 动态 IR-drop；宏电流模型；覆盖与总时长 | 最差工况压降与覆盖率达标 | 回第 4 节的手段清单 |

这四层里，前两层现在就能做，成本是几小时；第三层要有可执行的 pattern 与仿真环境；第四层要有 PDN 模型和宏电流数据。多数项目在这份清单上卡住的地方不是工具，而是没有人对"这条轨上还挂了什么"负责。

还有两个问题本报告回答不了，需要项目数据：

- **候选批次在指定电源状态下是否真的有通路。** 手册层面能确认规则：控制器只测试同一 power domain 或同一 island 内的 memory（p.67），同一 controller compatibility group 内的 physical region、clock domain、power domain、memory cluster 必须一致（p.91，注意这里的 controller group 是分区结果，不是 PSRT 的 controller group），BISR 默认所有可修复 memory 在同一域、单链（p.185）。但具体批次在你的电源状态表下能不能跑，要有域映射、隔离/电平转换、时钟复位时序和电源感知仿真才能判。
- **候选排程是否满足你项目的放行标准。** 阈值、必测宏清单、允许的总测试时间、压降容限都由项目定义，本报告只提供检查位置。

## 附录

### A. 证据索引

| 内容 | 位置 |
|---|---|
| Tessent 手册原件 | [`../../adhoc_jobs/userguide/tshell_mbist_user.pda`](../../adhoc_jobs/userguide/tshell_mbist_user.pda)（v2023.1，Doc Rev 28，894 页，PDF 物理页） |
| 手册 Q3 证据表（39 条） | [`../../tmp/memory_bist_low_power_20261215/manual_q3.md`](../../tmp/memory_bist_low_power_20261215/manual_q3.md) |
| 跨厂商证据（Synopsys / Cadence） | [`../../tmp/memory_bist_low_power_20261215/vendor_q4.md`](../../tmp/memory_bist_low_power_20261215/vendor_q4.md) |
| 单宏降功耗文献（22 篇） | [`../../tmp/memory_bist_low_power_20261215/literature_q6.md`](../../tmp/memory_bist_low_power_20261215/literature_q6.md) |
| 排程对照脚本 | [`../../tmp/memory_bist_low_power_20261215/schedule_q5.py`](../../tmp/memory_bist_low_power_20261215/schedule_q5.py) |
| 排程对照结果 | [`../../tmp/memory_bist_low_power_20261215/local_q5.md`](../../tmp/memory_bist_low_power_20261215/local_q5.md) |
| 前序 Tessent 机制长报告 | [`./tessent_mbist_low_power_architecture_survey_20261212.md`](./tessent_mbist_low_power_architecture_survey_20261212.md) |

### B. 手册页码速查

| 主题 | 页 |
|---|---|
| `max_power_per_step` 默认值 / 示例值 | 42 / 43 |
| CCR3 分组条件、island 拆分 | 91、67 |
| SCR10 功耗分组与估算范围 | 92 |
| 排除 controller 与功能逻辑 | 92–93 |
| `MilliWattsPerMegaHertz` 定义与 `auto` 公式 | 453 |
| `memlibCertify` 不校验系数 | 884 |
| 同一 TestStep 内多控制器并发 | 122 |
| `max_async_clock_sources` 默认 unlimited | 118–119 |
| 按 clock group 生成 wrapper | 241 |
| BISR 单域单链 / 多域多链 | 185–186 |
| PSRT controller group | 782–784 |

### C. 复算方法

```powershell
python tmp/memory_bist_low_power_20261215/schedule_q5.py
```

脚本对每个用例穷举有序分批（批内并行、批间串行），比较四种策略：只看总预算、安全统一并发上限、分轨混批、全局并发上限加非法对排除（每批仍完整检查分轨与总预算）。输出含批方案、总时长与逐轨峰值。修改 `CASES` 即可替换宏功耗、时长与轨预算。

### D. 尚缺的材料

- 2023.1 之后的版本行为：ITC 2024 的 power-aware scheduling 论文（DOI 10.1109/ITC51657.2024.00060）说明商用工具已在做预算内调度，但未给版本与配置语法。本报告只对 2023.1 负责；换版本先查 release notes。
- `force_voltage`、`add_dft_control_points`、`iProc` 等命令的逐字语法，需 Tessent Shell Reference Manual。
- Synopsys SolvNetPlus 与 Cadence Online Support 的同版手册正文，用于把 Q4 的"缺证"变成确定结论。
- 目标设计的电源状态表、宏到轨映射、PDN 模型、宏电流波形，用于把第 5 节从清单变成放行结论。

### E. 外部来源

- Dilillo et al., "Minimizing Test Power in SRAM through Reduction of Pre-charge Activity", DATE 2006. https://www.cecs.uci.edu/~papers/date07/PAPERS/2006/DATE06/PDFFILES/10C_1.PDF
- Lu et al., "Low-Power Built-In Self-Test Techniques for Embedded SRAMs", VLSI Design 2007. https://doi.org/10.1155/2007/67019
- Awad, "Reducing Test Power for Embedded Memories", 硕士学位论文, Birzeit University 2011（非同行评审）. https://library.birzeit.edu/librarya/bzu-ths/download.php?cn=TK7895.E42A93%202011&ftype=c&fname=thesis_109.pdf
- Schanstra & van de Goor, ITC 1999. https://doi.org/10.1109/TEST.1999.805831
- Kinseher et al., DATE 2016. https://past.date-conference.com/proceedings-archive/2016/pdf/0840.pdf
- Zordan et al., DATE 2013. https://past.date-conference.com/proceedings-archive/2013/PDFFILES/04.6_2.PDF
- Badereddine et al., PATMOS 2005. https://doi.org/10.1007/11556930_55
- Venkataramani et al., JETTA 2014. https://doi.org/10.1007/s10836-014-5447-7
- Bhaskaran et al., VTS 2017. https://doi.org/10.1109/VTS.2017.7928936
- Koneru et al., VTS 2019. https://doi.org/10.1109/VTS.2019.8758650
- Synopsys, CSIT 2019 论文（STAR Memory System 流程描述）. https://csit.am/2019/proceedings/DT/DT3.pdf
- Synopsys, STAR Memory System Datasheet, 2023-02-27. https://www.synopsys.com/content/dam/synopsys/implementation&signoff/datasheets/star-bist-ds.pdf
- Cadence, 专利 US8990749B2（按权重优化 MBIST 调度）. https://patents.google.com/patent/US8990749B2/en
- Cadence, 专利 US9640280B1（按电源域串行测试）. https://patents.google.com/patent/US9640280B1/en
- Cadence, 专利 US12393246B1（测试峰值功耗估计）. https://patents.google.com/patent/US12393246B1/en
- Cadence, ITC 2026 短文, pp. 636–637. https://doi.org/10.1109/ITC64303.2026.00107
