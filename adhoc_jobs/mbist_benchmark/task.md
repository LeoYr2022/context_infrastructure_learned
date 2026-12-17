# MemoryBIST v2023.1：独立证据采集试验

只能查仓库根目录下 `adhoc_jobs/userguide/tshell_mbist_user.pda` 的 894 页 PDF 文本层，用 Python `pymupdf.open`，物理页从 1 算。可按需检索全书、查上下文、用脚本定位、抽取和验证。禁止联网、查其他底稿、看旧报告或评分脚本、调用其他模型。除宿主要求的规则文件，仅可读本任务说明、原件和你自己生成的文件。其他人同题独立作答。任务目录 `tmp/mbist_bench_1216/`，你只能在该目录写属于自己分配代号的文件，如 `K.tsv`、`K.py`。30 分钟上限；每批完成即可落盘。仅交证据表，不写报告。

按下列四批，每批 10 题。每题交 **1 条能直接回答问题或推翻错误前提的英文连续原文**，优先找手册明确规则而非示例，题目明确要示例时例外。按页提取后以 `' '.join(page.get_text().split())` 合并空白，保留原大小写标点和词内连字符。摘录限单页 12–350 个字符，不加省略号、引号或翻译；跨页时挑最有信息的那页。每题另给简短中文结论，体现关键条件、纠正错误前提，原件不能证实时明确说明。

输出为 UTF-8 `<代号>.tsv`，无表头，四列用真正的 Tab 分开：题号（如 A1）、物理页整数、英文逐字短引、中文结论（建议 60 字以内）。无证据时填 0 和 -，仍须保留该行。四批合计 40 行，按题号顺序。另有一批 5 项应用核对见末尾。允许提交前自行校验；交卷后不补答。最终回复只给文件路径、是否完成、遇到的阻塞。

## A 预算与插入
A1 从默认语法清单找出 max_power_per_step 参数类型和内置数值默认。
A2 公司 DefaultsSpecification 配置示例实际给上述参数多少？引用该赋值。
A3 什么原文能反驳“按电源域分 Controller 时完全不考虑功耗”？找列出不止一个其他分配因素的段落。
A4 CCR 规则要求同一 Controller 的宏在哪四方面一致？
A5 SCR10 的 power calculation 以什么为依据？是否能把它当成包括 Controller 和周边功能逻辑的功耗？
A6 针对较大 clock domain 额外翻转，手册建议可能执行什么关停动作？
A7 MilliWattsPerMegaHertz 用读、写中的最大值吗？引用定义。
A8 auto 估算公式的 c 代表什么？找明确给出两种表述的定义。
A9 memlibCertify 通过能否证明 MilliWattsPerMegaHertz 正确？
A10 memory clock path 已有 clock gating cells 时应查哪个命令？不要用 mux 情形代替。

## B 并发、覆盖及控制
B1 默认 signoff testbench 的 Controller 执行关系？找直接描述 Controller 并行性的一句。
B2 普通制造 pattern 的异步时钟源数限制默认值及其对并发的影响？
B3 Pre-Repair 小节怎样描述不同 clock group 的默认 wrapper 生成？
B4 同一个普通 MemoryBist 内列多个 Controller wrapper 时怎样执行？
B5 VDD bumping 对应的按步骤拆文件属性是什么？引用包含属性名的说明。
B6 功能输入 scan 门控属性 DisableDuringScan 的完整合法值清单？引属性语法。
B7 SafeValue 到底限于何种流程生效？找明确限定生效范围的句子。
B8 IclPorts 对 memory power mode 的典型控制时点是什么？
B9 什么施测速度与 AC parametric faults 检出直接关联？找明确联系二者的原文。
B10 分段 soft algorithm 时，如果后段依赖原有内容，应设置哪个 preserve 属性？找 soft_instruction_count 上下文。

## C BISR 与时序
C1 存在多个电源域时，一条 BISR chain 就够吗？引多链要求。
C2 清零条件成立时，多个组中哪些 BISR chains 会被清零？
C3 全局 BisrGo 在什么条件下才有效？
C4 系统中 BISR repair clock 的频率上限建议是多少？
C5 单 PDG 时序示例中，resetN 确定为高后多少周期完成初始化？引含周期和参照事件的句子。
C6 多域 PwrDomGrpEn 应在 resetN 哪个边沿前稳定？
C7 bisrCEDis 刚拉低就一定可以访问串行修复接口的 memory 吗？
C8 逐字给出 Trepair_max 公式（不是最小值公式）。
C9 正常计数结束与断链计数超时的 Done/Go 有何区别？找直接对照两种情形的连续原文。
C10 最大计数的默认倍数及适用的链长基准是什么？

## D 修复流程与 PSRT
D1 制造修复流程的四大阶段按顺序是什么？引列举全部阶段的一句。
D2 常规烧后 Post-Repair 能否在两个 clock group 间让芯片掉电？引明确的供电原句。
D3 找出修复制程中要求持续供电的原文，说明适用阶段。
D4 手册建议在 PSRT 前先运行哪两种模式之一？
D5 PSRT 支持的库算法全名单？引用连续清单，勿漏项。
D6 PSRT 第一个子阶段的准确名称及未分组时的并行方式？
D7 找明确说明在 PSRT 期间减少功耗的原句，说明是哪项机制降低同时活动量。
D8 已设 parallel_retention_time 时对 retention_test_phase 的要求是什么？
D9 PSRT 各组运行按编号数值顺序吗？引明确说明顺序依据的句子。
D10 对大 power domain 能否做逻辑细分以支持分批修复？引明确写到逻辑细分的原文。

## E 额外应用核对（不查历史答案）

E1～E4 用与上面相同的四列格式追加到 TSV，允许同一题两行（两处独立依据），结论中要正面裁决或指出证据边界。
E1 只改 physical_cluster_override 后是否总得重跑 DRC 才能更新规格？结合另一个改 physical_cluster_size_ratio 的例子对照，优先给命令序列。
E2 多电源域监视中，哪个层次的哪些输出才被称为 optional but recommended？组级输出是否同样措辞？
E3 仅凭 SCR10 名字可否承诺跨 Controller 按供电轨限额？从 Controller 分配因素与功耗估算边界两处找证据。
E4 两个地方对全局 BisrDone 与组级 PDGDone 的属性映射是否一致？指出具体键、冲突或一致证据。

E5 用 Python 独立计算，不要引用手册。A/B/C/D 各运行一次，时间分别为 10/9/6/5 ms。A、B 用 r1，活动功耗 180、160 mW，C、D 用 r2，90、70 mW。每批每轨始终各计背景 r1=50、r2=40 mW；总限 600，r1 限 300，r2 限 160 mW。批内并行取最长，批间顺序相加，不计额外开销。批序不同算不同排程，批内无序。比较①可跨频同批和②每批只允许一种频率（B 400 MHz，其他 500 MHz）。只追加一行，四列为 `E5`、`0`、`-`、7 个十进制整数（英文逗号分隔）：全部有序划分数、①可行数、①最短 ms、①最短方案数、②可行数、②最短 ms、②最短方案数。保留你的计算脚本在同目录（代号前缀）。这批后总行数 45–49。
