# Tessent MemoryBIST Shared Bus 数据通路深度好文调研与核验报告

## 首屏推荐结论

**#1 首选文章**：*Automate Memory Test Through A Shared Bus Interface*  
**直达链接**：https://semiengineering.com/automate-memory-test-through-a-shared-bus-interface/  
**作者与来源**：Harshitha Kodali（Siemens Digital Industries Software Tessent 产品工程师）/ Semiconductor Engineering（2022-04-12）  
**可读性**：免登录免费全文 HTML（实测 HTTP 200，正文约 19,520 字符，含 4 张高清晰度架构与流程配图，无 VIP 墙或摘要截断）  
**加权评分**：**9.15 / 10**（数据通路深度 8.5 × 40% + 可读性 10.0 × 25% + 技术权威性 9.5 × 20% + 图表清晰度 9.0 × 15%）

**推荐理由**：这篇原文是 Siemens EDA 官方工程师撰写的 Tessent MemoryBIST Shared Bus 专题白皮书公开 HTML 版，全篇聚焦 Shared Bus 架构本身，不混杂 Tessent SSN 内容。原文完整拆解了 `MBIST Controller -> Memory Interface -> Virtual Memory -> Glue Logic -> Shared Bus Interface -> Cluster (LM/PM)` 硬件结构、Shared Bus Learning（P2L 自动映射与 TCD 验证）、多端口测试、伪垂直堆叠（Pseudo-vertical stacking）以及 BIRA/BISR 共享修复链路。对于想在 15 分钟内建立官方术语体系与端到端控制/数据流心智模型的工程师，它是目前公开互联网上最完整且权威的单一入口。

> **互补双翼建议**：Kodali 2022 侧重架构与自动化流程，未展开回读多路复用器内部连线与周期级时序波形。建议配合以下两篇开源互补材料阅读：
> 1. **英文底层框图补充**：ASP-DAC 2025 教程 [T3-1.pdf](https://www.aspdac.com/aspdac2025/archive/pdf/T3-1.pdf)（Slides 17–18, 21, 29, 31, 34–35），直接引用 *TMBIST User's Manual* 原图，补齐前向与回读双向 `Multiplexing Logic`、流水线寄存器（Pipeline Flops）与比较器（Comparator）拆分位置。
> 2. **中文真实 SoC 硬件与波形实战**：半导圈《[香山处理器南湖--DFT设计范例](https://www.icviews.cn/semiCommunity/postDetail/5437)》（重点看第 3.4 节与 3.3 节 `sram_array` 部分），展示 14nm 2GHz 处理器核上的 `MbistPipe`、二分频门控时序波形、`Read Total Cycles` 计算式及 `mbist_selectOH` 超宽位拆分电路。

---

## #1 文章核心拆解：Tessent MemoryBIST Shared Bus 数据通路

下面按读写指令下发、虚拟访问转换、Logical-to-Physical 映射、读回与修复链路五个环节拆解，并严格区分**原文直接陈述**与**结合官方幻灯片/实例的结构化提炼**。

### 1. 原文直接涵盖的硬件结构与数据通路（Kodali 2022）

#### (1) 为什么需要 Shared Bus 接口（Cluster 边界与逻辑/物理分离）
* **痛点**：大型 IP（AI 加速器、车规核、CPU）内部存储阵列数量多且处于关键功能路径上；传统在每颗 RAM 周边插满 MBIST 逻辑会破坏功能时序收敛并引发严重布线拥堵。
* **解法**：IP 在内部将多个存储器挂在一条共享功能总线上，对外仅暴露单一测试访问边界（`Shared Bus Interface`）。外部通过该接口，沿着功能总线复用通道完成内部与外部存储器的测试。
* **两级抽象（原文 Fig. 1）**：通过 `Shared Bus Interface` 访问的存储单元定义为**逻辑存储器（Logical Memory，`LM_0`–`LM_4`）**，它们可位于 Cluster 内部（如 `LM_0`、`LM_2`）或外部（如 `LM_1`、`LM_3`、`LM_4`）；每个逻辑存储器的地址空间由一颗或多颗**物理存储器（Physical Memory，`PM_*`）**拼接组成（例如 `LM_2` 由 `PM_HU`、`PM_LU`、`PM_HD`、`PM_LD` 四颗物理宏拼接而成）。

#### (2) Shared Bus Assembly 内部数据与控制通路（原文 Fig. 2）
Tessent 自动在 Cluster 外侧生成一个名为 `Shared Bus Assembly` 的统一 `Wrapper module`（便于综合工具做跨边界面积优化、减少未分组逻辑），每个共享总线 Cluster 分配 1 个专用 `MBIST Controller`，内部数据与控制流经由四级模块：
1. **`MBIST Controller`**：生成标准存储测试算法激励与控制信号。除经由 Memory Interface 下发数据外，Fig. 2 中存在一条直接连向 `Glue Logic` 的控制线，用于协调共享总线接口端口的选通切换。
2. **`Memory Interface`**：对应各个逻辑存储器接口（若同一组内的相同规格存储器不并发测试，工具会自动复用同一套 `Memory Interface` 与 `Virtual Memory` 以压缩面积）。
3. **`Virtual Memory`（虚拟存储器）**：由 Tessent 自动生成，**内部仅包含走线与穿通连线（wires and feed-throughs）**，用于模拟 Cluster 内部逻辑或物理存储器的接口行为，使上游 `MBIST Controller` 与 `Memory Interface` 像访问标准直连 RAM 一样执行读写算法。
4. **`Glue Logic`（粘合逻辑）**：位于 `Virtual Memory` 与 Cluster 边界的 `Shared Bus Interface` 之间，控制 `MBIST Controller`、`Virtual Memory` 与共享总线接口端口之间的访问切换与总线驱动。

#### (3) Shared Bus Learning：P2L 映射与三项库验证（原文 Fig. 3）
Shared Bus 架构的核心难点在于逻辑存储器与底层物理 SRAM 的对应关系可能由芯片集成方在后端或配置阶段定制。Tessent 通过 6 步 Shared Bus Learning 流程解决映射一致性：
* **P2L（Physical-to-Logical）映射自动化**：从 Memory Cluster RTL 中自动推导每个逻辑存储器内部包含的物理存储器实例及排列方式，将提取结果回填并更新至逻辑存储器库文件（TCD，Tessent Core Description）。
* **库验证（Library Validation）三项检查**：
  1. 确认没有存储器遗漏在 MBIST 测试范围之外；
  2. 确认 Cluster TCD 与 Logical Memory TCD 中声明的**端口映射（Port mappings）**与实际设计一致；
  3. 确认包围逻辑存储器的**流水线级数（Pipeline stages）**与 Cluster TCD 描述一致。

#### (4) 复杂存储拓扑与修复通路（原文 Fig. 4）
* **多端口与伪垂直堆叠**：支持 Cluster 内多端口存储器测试，可检测端口间故障并控制并发读写；当物理存储器容量大于逻辑存储器空间时，支持将单颗大物理 SRAM 切分映射到较小的逻辑存储器空间（Pseudo-vertical stacking）。
* **BIRA / BISR 修复通路（原文 Fig. 4）**：支持行/字修复（Row/Word-only）、列/IO 修复（Column/IO-only）与行列联合修复。`BIRA` 模块内置在 `MBIST Controller` 中，外接 `BISR Controller`（连接 `Fuse Box` 与 `TAP`）。图 4 展示了一条串行 `BISR` 链从 `BISR Controller` 出发，依次穿过 Cluster 内外的各组 `LM_0 -> LM_1 -> LM_4 -> LM_3 -> LM_2` 物理 SRAM 旁边的 `BISR` 寄存器，最终回环至 `BISR Controller`。不同尺寸的存储器支持共享同一套 `BIRA/BISR` 硬件（Repair sharing），以在面积、上电修复时间与良率之间取得平衡。

---

### 2. 数据通路结构化示意图与跨资料补全说明

#### 图 2-1：前向写数据与选通通路（Tessent Wrapper → Cluster）

```mermaid
%%{init: {"themeVariables": {"fontSize": "18px"}, "flowchart": {"nodeSpacing": 60, "rankSpacing": 68, "padding": 20}}}%%
flowchart TB
    C1["MBIST Controller (FSM / TPG)"]
    M1["Memory Interface 0..k"]
    V1["Virtual Memory 0..k (Mem Logic)"]
    G1["Glue Logic / Forward Mux"]
    SBI1["Shared Bus Interface (SB1 / SB2)"]
    P1["Functional Logic & Pipeline*"]
    LM1["LM_0 / LM_2 (Physical Memories)"]

    C1 -->|"1. 写数据与地址"| M1
    M1 -->|"2. 虚拟存储端口"| V1
    V1 -->|"3. 汇聚前向激励"| G1
    C1 -->|"直连选通控制"| G1
    G1 -->|"4. 跨入 Cluster 共享总线"| SBI1
    SBI1 -->|"功能总线复用"| P1
    P1 -->|"寻址与写入"| LM1
```

#### 图 2-2：读出响应回传与比较通路*（Cluster → Comparator）

```mermaid
%%{init: {"themeVariables": {"fontSize": "18px"}, "flowchart": {"nodeSpacing": 60, "rankSpacing": 68, "padding": 20}}}%%
flowchart TB
    LM2["LM_0 / LM_2 (Physical Memories)"]
    P2["Functional Logic & Pipeline*"]
    SBI2["Shared Bus Interface (SB1 / SB2)"]
    V2["Virtual Memory 0..k (Mem Logic)"]
    M2["Memory Interface 0..k"]
    R2["Read-back Mux*"]
    C2["MBIST Controller (Comparator / BIRA)"]

    LM2 -.->|"5. 读出存储数据"| P2
    P2 -.->|"经功能流水线"| SBI2
    SBI2 -.->|"6. 返回 Wrapper 虚拟端口"| V2
    V2 -.->|"7. 经穿通连线回传"| M2
    M2 -.->|"8. 多通道回读汇聚"| R2
    R2 -.->|"9. 串行送回比较器"| C2
```

**图例**：图 2-1 实线为前向写激励与选通通路，图 2-2 虚线为读出响应回传与比较通路；带 `*` 项由 ASP-DAC 2025 `T3-1.pdf` Slide 35 补全。

> **来源归属标注（审慎核验边界）**：
> * **直接来自 Kodali 2022 原文**：`Shared Bus Assembly`、`MBIST Controller`（含 `BIRA`）、`Memory Interface`、`Virtual Memory`（纯走线与穿通连线）、`Glue Logic`、直连选通控制线、`Shared Bus Interface`、`Cluster` 内外 `LM/PM` 层级，以及 TCD 中对周围 `Pipeline stages` 的校验要求。
> * **由 ASP-DAC 2025 `T3-1.pdf`（Slide 35，引自 *TMBIST User's Manual*）补全（图中标注 `*`）**：Kodali 2022 的文字和 Fig. 2 未展开双向拆线细节，Slide 35 明确将 `Virtual Memory` 命名为 `Memory Emulation Logic (Mem Logic)`、将 `Glue Logic` 具象化为接口侧前向 `Multiplexing Logic`，并画出了位于 `Memory Interface 0..k` 左侧、汇聚回读数据送入 `BIST Controller` 的独立**回读多路复用器（Read-back `Multiplexing Logic`）**。
> * **Kodali 2022 与 `T3-1.pdf` 仍未覆盖的工程留白**：两篇英文官方公开资料均未给出真实 RTL 信号命名（如 `mbist_readen`、`mbist_pipe_q`、`mbist_selectOH`）、分频采样周期计算公式（`Read Total Cycles = Pipeline Depth Cycles + Setup Cycles + RAM Cycles Per Operation`）以及 TCD 文本语法示例（完整 TCD 语法在受限文档 AppNote MG576062 中）。上述信号与时序细节需由下文的《香山处理器南湖--DFT设计范例》第 3.4 节补齐。

---

## 候选文章横向评测对比表

按四大维度加权评分：**数据通路深度（40%）**、**免登录可读性（25%）**、**技术权威性（20%）**、**图表清晰度（15%）**。

| 排名 | 标题与直达 URL | 来源 / 作者 | 访问状态 | 分项得分 (通路/可读/权威/图表) | 加权总分 | 核心覆盖与适用场景 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **#1 首选** | *Automate Memory Test Through A Shared Bus Interface*<br>https://semiengineering.com/automate-memory-test-through-a-shared-bus-interface/ | SemiEngineering / Harshitha Kodali（Siemens EDA） | 免费全文 HTML（HTTP 200） | 8.5 / 10.0 / 9.5 / 9.0 | **9.15** | **全局架构与工具流首选**。系统讲清 `Shared Bus Assembly`、`Virtual Memory`、`Glue Logic`、P2L 自动映射与 TCD 验证、多端口与 BIRA/BISR。 |
| **备选 1（中文实战互补）** | 《香山处理器南湖--DFT设计范例》（聚焦 3.4 节 & 3.3 节）<br>https://www.icviews.cn/semiCommunity/postDetail/5437 | 半导圈 / 恒芯闪耀（原载知乎） | 免费全文 HTML + 52 图（HTTP 200；3.4 节含 9 张图） | 9.0 / 9.5 / 9.0 / 9.5 | 9.20（见注） | **真实 SoC 硬件与波形互补首选**。唯一公开给出分频门控电路（`MbistPipe` + `DIV Gating`）、周期级读写波形、`Read Total Cycles` 公式、256-bit 总线限制下 `mbist_selectOH` 拆分电路及 MBISR 整芯图。*注：全文 80% 篇幅讲 ATPG 与 SSN，非 Tessent Shared Bus 单主题专文，故定位为 #1 后的最佳实战互补。 |
| **备选 2（英文底层框图互补）** | *Memory Built-In Self-Test (MBIST): Advanced Techniques for SoC Design and Verification*<br>https://www.aspdac.com/aspdac2025/archive/pdf/T3-1.pdf | ASP-DAC 2025 / Prashant Seetharaman（Siemens EDA） | 开放 PDF（57 页，2.63 MB，下载较慢） | 8.8 / 8.0 / 9.8 / 8.5 | **8.76** | **内部数据通路与比较器定位补充**。Slides 34–35 来自 *TMBIST User's Manual*，给出最清晰的双向 `Memory Emulation Logic` + 前向/回读双 `Multiplexing Logic` 框图；Slides 17–18, 21, 29, 31 补充 `Multi-cycle` vs `Pipeline` 与比较器 Ungrouping 位置优化。 |
| **备选 3（中文入门对照）** | 《从memory interface到mbist SharedBus》<br>https://www.163.com/dy/article/K95MCDAE0531PW97.html | 网易订阅 / EETOP | 免费全文 HTML（HTTP 200，含 6 图） | 7.5 / 9.5 / 7.5 / 8.0 | **8.05** | **中文快速入门读物**。前两节补足 `TAP -> SIB -> BAP -> TMB` 与 `RUN/GO/DONE` 基础握手；第 3 节基本译自 Kodali 2022，补充了 `set_memory_cluster_library_generation_options` 命令、三层 TCD 职责与 `memory_tcd_outdir` 目录名。 |
| **参考 4（2025 动态）** | *New Error Correcting Code And Non-Volatile Memory Options For Memory BIST*<br>https://semiengineering.com/new-error-correcting-code-and-non-volatile-memory-options-for-memory-bist/ | SemiEngineering / Etienne Racine（Siemens EDA） | 免费全文 HTML（HTTP 200） | 4.0 / 10.0 / 9.5 / 7.0 | **7.05** | **仅作最新特性背景**。Shared Bus 仅占 1 段 + Fig. 1 示意（强调不改动功能逻辑即可挂载），主文讲 ECC 与 NVM/MRAM 自修复。 |
| **参考 5（Arm 生态视频）** | *Automating physical mapping on Arm IP with Tessent*<br>https://resources.sw.siemens.com/en-US/video-automating-physical-mapping-on-arm-ip-with-tessent/ | Siemens / Frank Frederick（Arm, ITC 2021） | 开放摘要 + 视频（无文字全文） | 5.0 / 6.0 / 9.5 / 4.0 | **6.00** | **Arm MBIF 映射背景**。静态页面仅 ~1,737 字符摘要，详述 Arm MBIST 接口与 MBIF 手工集成痛点，需在线看视频。 |
| **参考 6（官方架构动机）** | 《DFT Guide / DFT指南》（Shared-bus Design）<br>https://docs.xiangshan.cc/zh-cn/latest/integration/dft/ | OpenXiangShan 官方文档 | 免费全文 HTML（HTTP 200） | 2.0 / 10.0 / 8.5 / 1.0 | **5.15** | **仅架构动机**。正文仅 700 余字说明为何在高性能核上弃用绕线 MBIST 转用 Sharedbus，无任何数据通路细节。 |

---

## 避坑提示

检索与实测过程中排查了多类失效、截断或跑偏链接，阅读与二次调研时建议直接避开：

1. **官方白皮书导读页截断（仅 260 词摘要）**  
   SemiEngineering 上另一篇标题几乎相同的文章 `https://semiengineering.com/automation-of-shared-bus-memory-test-with-tessent-memorybist/` 实测仅包含 260 词摘要，正文需要跳转 Siemens 官网填表下载。应直接阅读本报告推荐的 `https://semiengineering.com/automate-memory-test-through-a-shared-bus-interface/`。
2. **门户与文档库付费/登录墙（包含最深 TCD 语法的原件）**  
   Siemens EDA 官方应用笔记 *Using Tessent MemoryBIST with Memory Shared Bus Interface*（AppNote MG576062，据检索摘要涵盖 `MemoryGroupAddressDecoding`、`PipelineClusterOutputs`、`StrobeDataOut` 等 TCD 配置语法）仅在 Siemens Support Center 登录后可见；公开镜像 `https://www.scribd.com/document/355278009/Tessent-AppNote-Memory-Shared-BUS` 实测返回 `HTTP 403 Forbidden`，无法免登录查看全文。若团队已有 Siemens EDA 许可证账号，建议直接在 Support Center 检索 MG576062；若仅依赖公开资料，不必在非授权镜像站耗费时间。
3. **CSDN VIP 截断与反爬挑战**  
   * 《mbist之sharebus知识小结》（`https://blog.csdn.net/weixin_44495082/article/details/142824558`）：包含 `vip-mask` 截断，未开通 VIP 仅前约 565 字可读（在“sharebus group 规划原则”中途截断），且无头抓取返回 `HTTP 521`。
   * 《【Tessent MemoryBIST】【Shared Bus MBIST】Basic Flow》（`https://blog.csdn.net/Tranquil_ovo/article/details/142338176`）：搜索引擎摘要显示其涉及 `MemoryGroupAddressDecoding` 与多颗 `32x4` 拼接 `32x8` 的地址译码，但非浏览器客户端实测返回 `HTTP 521` WAF 挑战，无法在无头环境下确认全文是否另设关注或 VIP 拦截，需在本地正常浏览器中打开核实。
4. **中文二手搬运文混杂与同源重复**  
   网易订阅转发的《[从memory interface到mbist SharedBus](https://www.163.com/dy/article/K95MCDAE0531PW97.html)》第 3 节正文与配图（Fig. 2、Fig. 3）几乎逐段译自 Kodali 2022，文末还附带一张 EETOP 直播活动宣传海报图。将其当作中文辅助词典即可，不必当成独立一手数据通路来源。
5. **谨防与 Tessent SSN（Streaming Scan Network）混淆**  
   搜索 `Tessent` + `Shared Bus` / `共享总线` 时，大量中文文章实际讲解的是用于 ATPG Scan 压缩数据传输的 **SSN（Streaming Scan Network / SSH）**，而非 **MemoryBIST Shared Bus**。例如《香山处理器南湖--DFT设计范例》第 3.6–4 节全部围绕 SSN Packet 与 `ssn_bus_clk` 展开，只有第 3.4 节（及 3.3 节 `sram_array`）属于 Sharedbus MBIST，切勿将 SSN 的 Packet 时隙复用误当作 MBIST Shared Bus 数据通路。
