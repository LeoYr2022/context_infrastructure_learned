# 深度调研工作流

## 元数据

- **类型**: Workflow
- **适用场景**: 需要对某个主题进行深度、全面、可验证的第三方调研
- **输出位置**: `contexts/survey_sessions/`
- **创建日期**: 2026-02-19
- **最后更新**: 2026-12-11

## 核心原则

1. **激励感知验证**: 信息价值取决于来源的激励结构。厂商叙事有用但不能自证。每个主要 claim 都必须追溯到与发布方激励无关的独立证据。
2. **交叉验证**: 多个 sub-agent 覆盖有重叠的主题，用分歧和矛盾暴露盲区。
3. **可追溯性**: 所有引用保留 URL，关键引用保留原文摘录，不依赖总结。
4. **逐步聚焦**: 先扫描全貌，提取 claim，再分维度深入验证。
5. **单一主交付 + 可复用工件**: 最终报告一份，关键中间工件存入 session 目录。
6. **共享 research spine，分叉 reader mode**: 搜索、验证、工件留存共享；成稿前按读者决定 internal / external mode。

## 信息源层级

每次调研中，来源可信度不是对等的。按激励结构分层：

| 层级 | 类型 | 信号特征 | 使用方式 |
|------|------|----------|----------|
| Tier 1 | 厂商官方文档、blog、case study | 告诉你产品想被怎么看 | 提取 claim，不做验证依据 |
| Tier 2 | Press coverage、sponsored review、第三方评测 | 能理解市场定位，但激励仍偏正面 | 辅助理解市场叙事，不作为独立证据 |
| Tier 3 | 独立开发者 blog、HN/Reddit 讨论、Stack Overflow | 信号更强，但采样有偏 | 作为验证信号，注意社区偏差 |
| Tier 4 | GitHub issues、migration stories、production post-mortems、commit history | 行为证据而非态度表达；做迁移的成本远高于发一条好评 | 最高可信度，用于验证 claim 和标注边界 |

证据可信度递增排列：态度表达（"我觉得不错"）< 使用场景描述 < 对比决策记录 < Migration stories < Production post-mortems < 代码/commit 级证据。优先收集后半部分。

### 闭源工具与专有语法分支（与开放调研相反的真源规则）

当调研目标是**商业闭源软件或专有 DSL / 配置文件的具体写法**（如 Siemens Tessent、Cadence Genus、Synopsys 等 EDA 工具语法）时，信息源权重与开放互联网调研相反：

1. **唯一真源前置确认（Phase 1 必做）**：对应版本的**官方专用手册（User's / Reference Manual）与真实可运行工程样本**是唯一语法依据；二手博客与搜索摘要只能辅助定位关键词，多源转述相互印证不能证明专有语法合法。若公开渠道无法取得该核心手册，**必须在 Phase 1 立即向用户询问是否持有本地 PDF/PDA/安装目录文档**，不要先派多路 sub-agent 在公开网页上盲搜拼凑。
2. **严格隔离四个推断层次**：知道**硬件架构连接**（如时钟与使能必须连通）或**通用数据模型**，不等于知道**工具配置语言的合法语法表达**（例如工具可能按属性隐式广播而禁止显式写进映射块），更不等于通过**实机解析运行**。禁止跨层推导专有关键字、层级与参数开关。
3. **按证据上限锁定交付成熟度（首屏显式声明 L1–L4）**：
   - **L1（架构与机制调研）**：仅有官方白皮书、公开论文或通用手册，尚未取得目标模块的专用语法手册；**此时禁止编写看似可直接运行的专有配置代码**（如确需示意，只能用框图/表格表达数据模型）。
   - **L2（官方语法指南）**：已取得对应版本专用手册并逐字核验核心语法与命令。
   - **L3（静态闭环工程参考）**：在 L2 基础上，多层示例跨文件闭环一致，且通过领域不变量静态检查。
   - **L4（实机验证模板）**：已在目标版本真实工具中完成解析、执行与仿真验证。

## 两种 reader mode

按**读者上下文是否已知且厚重**来区分，不要按渠道理解。

**Mode A：Internal（共享上下文驱动的决策备忘录）** 适用于读者是自己或共享长期上下文的协作者。写作契约：不复述共同常识；重点展开会改变结论的未知点、最可能被反对的点、与既有观点冲突的点；优先交付结论、依据、未决问题和建议动作。

**Mode B：External（零预设上下文的可发布论证）** 适用于读者不是已知对象。写作契约：必须显式回答 why this matters；必须把最有用的判断放在前几段；关键定义、比较框架和限定条件写在页面上，不留在读者脑内补全。

External mode 选定后，还需要回答一个更根本的问题：**这件事对目标读者的 relevance 是现在的、将来的、还是现在大概率不相关？** 很多调研对象的真实答案是第三种——短期和大多数读者没有直接关系，但长期可能重要。如果是这种情况，文章的 thesis 必须正面承认这一点，而不是通过堆叠炫目案例来暗示短期价值比实际更大。承认"现在不相关"不等于"不值得写"；值得写的原因可能恰恰是帮读者区分短期噪音和长期信号。

先问三个问题再选 mode：(1) 这个读者是否已知且共享厚重上下文？(2) 主要价值是帮对方更快判断还是让对方理解并相信？(3) 拿掉私有背景后报告能否独立成立？偏共享上下文和快速判断用 internal；偏自足、传播和说服用 external。

## 工作流程

### Phase 1: 初步扫描 + Claim 提取

**目标**: 了解全貌，区分厂商叙事、市场叙事和独立证据，提取待验证 claim。

**操作**:

1. 用 Tavily 进行 2-3 次搜索，覆盖：
   - 调研对象的基本描述（Tier 1 官方信息）
   - 市场评价和媒体报道（Tier 2 市场叙事）
   - 批评、争议、已知问题（Tier 3-4 信号）
2. 总结 3-5 个需要深入调研的维度。
3. **Claim 提取**：从 Tier 1-2 源中列出产品/对象的关键主张（性能、适用场景、成本、优势等），对每个 claim 标注验证通道：这个 claim 在哪种 Tier 3-4 源中能被证实或证伪？将验证任务编入 Phase 2 的 sub-agent prompt。

**输出**: 写入 `tmp/<session_slug>/scratchpad.md`，包含 claim extraction 表格：

```markdown
## Claim Extraction

| Claim | 来源 (Tier) | 验证通道 | 验证状态 |
|-------|-------------|----------|----------|
| "zero-config，开箱即用" | Tier 1 官方文档 | GitHub issues 搜 setup pain；Reddit 搜迁移故事 | 待验证 |
| "成本低于竞品" | Tier 1 官方 blog | Production post-mortem；独立 benchmark | 待验证 |
```

### Phase 1.5: Prior Work 定位（学术论文调研时必做）

**触发条件**：调研对象是一篇学术论文，或调研主题的核心依据是一篇/一组论文。如果调研对象是产品、公司或纯行业话题，跳过此步。

**为什么需要这一步**：论文的 Related Work 和 Contribution 声明是自利的——作者会把自己放在最有利的位置上。不读 prior work 就无法判断一篇论文到底是在发明一个新问题，还是在用一个好测量证实一个大家已经感觉到的问题。这个区分直接决定文章定位：是写成领域综述、单篇深挖、还是混合。

**操作**：

1. 读论文的 Related Work / Background 章节，提取：
   - 被引用的每一项 prior work
   - 作者如何定位自己相对于 prior work 的优势
   - 作者声称的具体增量贡献

2. 构建被引工作映射表：

```markdown
| Prior Work | 年份/出处 | 做了什么 | 没做什么 | 本文声称的优势 |
|---|---|---|---|---|
| ... | ... | ... | ... | ... |
```

3. 对每个被引集群，外部验证 prior work 实际建立了什么（用 Tavily 搜索原始论文/博客/社区讨论，不依赖本文自己的表述）。特别关注：
   - prior work 的实际 scope 是否比本文描述的更宽或更窄
   - prior work 是否已经有独立验证或社区复现
   - 本文声称的"first to do X"是否属实

4. 基于此回答两个问题：

**增量判断**：这篇论文的真正新增是什么？
- 把"领域已知的事实"和"本文新增加的事实"分开列出
- 评估增量大小：概念层面（medium/large）、实证层面（medium/large）、实践层面（meaningful/marginal）

**定位判断**：应该写成什么？
- **A. 领域综述**：如果 prior work 已经很丰富，本文只是其中一环，且目标读者需要全貌
- **B. 单篇深挖**：如果本文的增量足够大且独立，prior work 只需 1-2 段背景
- **C. 混合（推荐默认）**：30-40% 领域背景 + 60-70% 本文聚焦。先解释为什么本文攻击的层面和 prior work 关注的层面不同，再用本文的测量/数据作为主线

**产出**：写入 scratchpad 的 `## Prior Work Positioning` 部分。如果启动了 sub-agent 做此步，结果也存入 `tmp/<session_slug>/prior_work_survey.md`。

**常见错误**：
- 把论文的 Related Work 当作事实接受，不外部验证 prior work 的实际 scope
- 因为论文引用了很多 prior work 就认为"这个领域很成熟"——引用多也可能说明领域碎片化
- 把"本文首次测量了 X"等同于"X 之前不存在"——测量和发现是不同的贡献类型

### Phase 2: 分割与并行调研

**目标**: 多角度深入，同时验证 Phase 1 提取的 claim。

**分割原则**:

维度划分 3-5 个，每个维度同时承担两种功能：覆盖一个主题，并验证特定 claim。维度之间必须有 ≥50% 的 overlap，让不同 agent 有机会发现相同信息的不同解读或互相矛盾的结论。

**按证据功能设计维度**，而不只是按主题：

- 官方叙事（Tier 1-2）：产品自我定义、官方案例、定价逻辑
- 独立使用体验（Tier 3）：开发者实际使用记录、社区讨论、对比决策
- 失败与边界（Tier 3-4）：已知问题、GitHub issues、限制条件、批评声音
- 迁移行为（Tier 4）：用户从竞品迁入/迁出的记录，以及原因

**启动 Sub-agent**:

同时启动 3-5 个 sub-agent，每个负责一个维度。使用 `multi_tool_use.parallel` 包多个 `functions.task` 调用，具体调用方式见 `workflow_parallel_subagents.md`。默认用 `general`；低成本初筛可用 `cheap_glm`；高隐私材料用 `private_ds4`；需要 zero-data-retention 云模型时按任务强度选择 `ollama_kimi` 或 `ollama_deepseek_pro`；复杂判断或最终 QA 用 `reasoning_gpt`。

```json
{
  "description": "调研 XX 维度",
  "subagent_type": "general",
  "prompt": "[具体调研维度的 prompt]",
  "task_id": "",
  "command": ""
}
```

每个 sub-agent 的 prompt 中明确：
1. 具体要调研什么主题
2. 从 Phase 1 claim extraction 中提取的本维度相关 claim（要求在 Tier 3-4 源中寻找支持或反驳证据）
3. 优先返回行为证据（migration、production issue、commit history），而非态度表达（好评/差评）
4. 必须返回 URL 和原文摘录（不是总结）
5. 可以覆盖的其他相关维度（形成 overlap）

主线程把关键结论、来源索引和判断过程整理进 session 目录的 artifact 文件；不必逐字保存原始输出，但不能让关键信息只留在 stdout。

**Tavily 参数偏好**:
- `max_results=6`（覆盖不足可提至 10）
- `search_depth="advanced"`
- `include_answer=false`（直接看结果与原文摘录，不依赖聚合摘要）
- 按需启用 `include_images` / `include_image_descriptions`

### Phase 3: 整合与交叉验证

**目标**: 发现矛盾，对比 claim 在不同层级来源中的表现，形成可信结论。

**操作**:

1. 对比各 sub-agent 结果，重点关注：
   - 多个 agent 都发现的信息 → 可信度高
   - 只有单一来源的信息 → 标注来源，提醒验证
   - 互相矛盾的信息 → 特别标注，分析原因
2. 对 Phase 1 的每个 claim，核查验证状态：
   - 在 Tier 3-4 源中有独立证据 → 标注为已验证，记录来源
   - 仅在 Tier 1-2 源中出现 → 标注为"仅 vendor source，未独立验证"，不当作事实写进报告
   - Tier 3-4 源出现与 Tier 1-2 矛盾的证据 → 以 Tier 3-4 为准，记录矛盾点
3. 如发现重大矛盾，可再启动 sub-agent 针对性验证。

### Phase 3.3: 溯源与事实核查

**目标**：在观点 brainstorm 之前逐源回查支撑核心 thesis 的关键证据，排除 sub-agent 误读、幻觉和选择性引用。除纯事实汇总外，默认执行。

1. 提取 5-10 个关键参考源：直接支撑或反驳论点的来源、看似矛盾的来源、含关键数据的来源和可信度存疑的来源。
2. 用 Tavily extract 重新读取原始内容，核查转述、限定条件、URL 和数字精度。不能用 sub-agent 的总结验证另一份 sub-agent 总结。
3. 写入 `tmp/<session_slug>/fact_check.md`。每项记录来源、当前转述、核验等级（`原文已核验`、`仅检索摘要`、`未验证`）、核查结论（`一致`、`部分偏差`、`hallucination`）和原始摘录。
4. 把误读标入 scratchpad。brainstorm 只使用修正后的事实；核心来源被证伪时先补调研。

**九条证据验收硬规则（防止确认偏误、盲从审稿与证据注水）**：
- **定量结论必附原始口径**：所有数字、百分比与时间窗必须附原始来源 URL、统计口径（样本量、时间范围、研究对象、置信区间是否跨零）及对应原文位置；严禁把不同研究的口径混并成一个数字。
- **搜索摘要不等于核验通过**：搜索引擎或聚合工具返回的摘要仅用于发现信源，不能直接标为「已验证」。只有直接读取原件（网页正文、API 或 PDF）后才可标 `原文已核验`；因 403/SSL/付费墙未能读到原件的，必须显式标 `仅检索摘要（未读原文）`。
- **三层分离表达**：报告中明确区分「被调研对象观点」「外部核验事实」「研究者推断」；`n=1` 单用户/单配置故障只能说明该配置会出问题，不能直接外推为整条技术路线必然失败。
- **缺证据保留「未验证」且账实相符**：缺少一手证据的断言必须保留 `未验证` 状态，禁止为补全叙事凑数字；`search_manifest.md` 中的检索次数、来源数与去重计数必须与实际执行记录一致。
- **第三方 Review 必须独立复核**：收到人工或独立 Agent 的审稿质疑时，必须对被质疑的数据独立回查一手原件后再决定 `Accepted`、`Rejected（附一手出处）` 或 `Pending Evidence`（缺核心手册时挂起，禁止盲从无一手依据的确定性修改，也禁止用通用手册的局部条目做全称否定推断）。
- **领域不变量检查优先于文字卫生检查**：涉及代码、配置语法或工程模型的报告，成稿自检必须先校验领域技术约束（如端口/切片位宽守恒、单多端口与操作集模式兼容、多阶段脚本读写目录衔接、实例数与映射块数一致），通过后再跑文风与格式检查。
- **长期归档与 `tmp/` 边界**：`tmp/<session_slug>/` 被 `.gitignore` 忽略，适合存放网页缓存与受版权保护的手册提取片段（切勿直接提交进 Git）；为保证长期可追溯，受 Git 跟踪的主报告必须在文内自带完整的「信源版本 + 精确页码/URL + 核验等级 + 当前 L1–L4 成熟度」总表。
- **纠正原作者前必须逐字核对原文及指标定义**：指出被调研文章存在「转述偏差」之前，必须通读完整原始段落并核清指标定义（如区分「筛选保留总数」与「原样可用数」），避免因截断阅读导致误纠。
- **工作论文与年度报告必须核查版本与修订日期**：引用 NBER、arXiv 或行业年度报告时，必须检查是否存在更新的 Revision Date 或年度新版；注明原作者写作时的历史版本并补充最新修订口径。
- **多文件一致性检查**：修订研究结论后，必须同步核对主报告、`scratchpad.md`、`fact_check.md` 与 `search_manifest.md`，避免旧结论留在中间工件中污染后续检索；保留历史版本时显式标为已失效。
- **同领域跨文档语法继承与回归检查**：同一技术领域新立项或拆分子专题报告时，必须继承既有报告中已经过官方原件核验的语法示例（包括专有关键字、端口声明与必需 wrapper）；若因聚焦范围不同而重写或精简，必须在发布前对关键属性、端口定义、位宽与层次关系执行差异检查，把关键语法约束写入领域不变量校验脚本，并在正文显式说明省略条件或差异依据。
- **研究方法与结论强度匹配**：显式区分调查自报、观察性研究、随机对照实验（RCT）、单案例与作者推论，避免把高管主观估计或相关性表述为已证实的因果关系。

### Phase 3.5: Brainstorm 与补调研决策

**目标**：事实核查完成后，通过独立视角暴露 thesis、反方和信息缺口。external-facing 文章、观点型调研和需要形成 thesis 的任务默认执行；纯事实汇总可以跳过。

1. 主线程整理 `tmp/<session_slug>/brainstorm_brief.md`：初始 thesis、已验证事实、不确定 claim、反例、目标读者和写作约束。
2. 并行调用不同能力路线的 agent，并分配明确角色，例如证据怀疑者、目标读者、产品决策者。每个 agent 回答：当前 thesis 的最强版本、最脆弱前提、需要补查的 3-5 个问题、哪些证据会改变结论。
3. 整合为 `tmp/<session_slug>/brainstorm_synthesis.md`，列出 thesis 候选、必须补查的问题和验证通道。
4. 启动一轮范围窄于 Phase 2 的补调研，只验证最脆弱前提和反例。新增来源追加到 `source_index.md`。

Brainstorm 不是标题润色，也不是多 agent 泛泛复述。它必须转化为补调研或明确的判断收敛。

### Phase 4: 写作

调研的 Phase 1-3 完成后，进入写作阶段。根据目标产出类型选择路径：

**External-facing 分析文章** → 进入 [外部写作工作流](https://github.com/grapeot/writing-skill/blob/master/skills/workflow_external_writing.md)，先完成其中的 thesis-and-outline 方案选择与 article warrant 检查。Main Agent 随后建立 source contract、writing brief、audience contract、voice contract 和 prose-neutral content map；再按 [Antigravity CLI 文件式调用](./antigravity_cli.md) 双生成异质 prose 候选、单审查选优。验收走看不到 contract 的分离冷读（style blind read + cognitive walkthrough + 校准 voice comparison），必要时只允许一次 fresh AGY 返工，最后由一道机器阻断"完成"的终端陌生读者冷读一票放行，再做有记录的 surgical 修复。

**Internal memo**（面向用户本人或共享上下文的协作者）→ 加载 [内部写作工作流](https://github.com/grapeot/writing-skill/blob/master/skills/workflow_internal_writing.md)。先呈现最影响决策的结论和依据，并保留未确认点与下一步动作。动笔前读取 `../COMMUNICATION.md`。

**共享格式要求**（两种 mode 通用）:
- 中文 Markdown
- 所有外部引用必须使用以 `https://` 开头的绝对 URL，避免更换发布环境后失效
- 关键引用保留原文摘录，不只是总结
- 如果最终交付是 external article，重要来源直接进入正文的 inline Markdown links，不只堆在文末

**Survey report 与博客文章的区别**：本 workflow 的产出是 survey report，存放在 `contexts/survey_sessions/`。不要默认添加博客 frontmatter、订阅组件或渠道专用 metadata。用户明确要求博客时，再按目标项目的博客格式处理。

**交付终点**：写完 `contexts/survey_sessions/` 下的最终 MD 文件即为调研交付终点。不要自动发布到 blog、Twitter、Circle 或其他渠道；发布需要用户对当次动作作出显式指令。

**存储位置**: `contexts/survey_sessions/<topic>_survey_YYYYMMDD.md`

**推荐 artifact 目录** `tmp/<session_slug>/`，至少包含：
- `scratchpad.md`（含 claim extraction 表格）
- `search_manifest.md`（含产出文件索引表、subagent 定位方式、数据覆盖评估）
- `fact_check.md`（Phase 3.3 的逐源事实核查）
- `brainstorm_brief.md`、`brainstorm_synthesis.md`（观点型或 external-facing 任务）
- `search_notes.md`（按需）
- `source_index.md`（按需）

## Search Manifest 必须包含产出文件索引

```markdown
## 产出文件索引

| 文件 | 路径 | 说明 |
|------|------|------|
| Scratchpad | `tmp/<session_slug>/scratchpad.md` | 主线程研究笔记 |
| Search Manifest | `tmp/<session_slug>/search_manifest.md` | 本文件 |
| 最终报告 | `contexts/survey_sessions/<topic>_survey_YYYYMMDD.md` | 最终报告 |

## Subagent 原始产出

| Agent | Session ID | URLs | 状态 |
|-------|-----------|------|------|
| Agent 1 | `ses_xxx` | 50+ | completed |
```

## URL 留存规范

必须保留 URL 的情况：直接引用、数据来源（数字/统计/评分）、评价来源、官方信息。

如果最终交付是 external-facing 文章，默认要求：**重要来源直接进入正文的 inline Markdown links。** 不要把链接只堆在文末参考资料或只留在 scratchpad / manifest。正文中的判断、事实、引语，读者应能就地跳转验证。

```markdown
**来源描述**（URL）
> 原文摘录

或

某平台上有人评价（URL）：
> "原文"
> （👍 X 👎 Y）
```

避免：无 URL 的引用（"有人评价说..."）、只总结不引用原文。

如果后续要把调研写成外部文章，动笔前再做一次检查：最终成稿里是否真的保留了这些 URL，而不是只在 research artifact 里存在。

## 常见调研维度参考

| 调研对象 | 可能的维度 |
|---------|-----------|
| 产品/服务 | 功能评价、价格对比、用户案例、负面反馈、竞品分析 |
| 课程/培训 | 课程内容、讲师背景、学员评价、价格价值、替代方案 |
| 公司/组织 | 业务模式、市场地位、口碑评价、争议事件、财务状况 |
| 技术/工具 | 技术原理、使用体验、适用场景、局限性、替代方案 |
| 观点/框架 | 共识程度、权威背书、反对声音、实际落地、时间线准确性 |

## 常见陷阱

| 陷阱 | 对策 |
|-----|------|
| 只搜到正面信息 | 专门搜索"criticism", "negative review", "scam", "overpriced" |
| 信息来源单一 | 强制要求 sub-agent 找多个独立来源 |
| 过度总结丢失细节 | 要求保留原文摘录，不只是总结 |
| 维度划分太干净没有 overlap | 设计维度时故意让边缘模糊 |
| Sub-agent 返回信息太浅 | prompt 中强调"深度"、"具体"、"原文" |
| 中间文件堆积 | 集中到 `tmp/<session_slug>/`，只保留关键索引和判断 |
| 用错 subagent 类型 | `subagent_type` 必须是当前已注册 agent 名；外部调研默认 `general`，代码库探索用 `explore`，隐私敏感用 `private_ds4` 或 Ollama Cloud 路线 |
| 调研结果变成 vendor marketing 汇总 | Phase 1 提取 claim，Phase 2 按证据功能分配维度，Phase 3 核查验证状态 |
| 把搜索摘要当成原文核验通过 | 搜索摘要只用于找信源，必须直接读原件才能标 `原文已核验`，否则显式标 `仅检索摘要` |
| 混并不同研究口径或用 `n=1` 案例过度外推 | 逐源核对样本量、时间窗与置信区间，明确区分原文观点、外部事实与研究者推断 |
| 缺闭源专用手册时靠硬件直觉+搜索摘要拼凑配置语法 | Phase 1 立即向用户索取本地专用手册；未取得前锁定在 L1 架构层，不交付推测性代码 |
| 自检只查关键词存在性与文风，漏掉位宽/模式等硬伤 | 先编写并执行领域不变量检查（位宽相等、模式互斥、目录衔接），再跑文风卫生检查 |
| 同领域新报告重写示例时丢失已核验的专有语法或必需段 | 复用已有官方核验样例并做跨文档 diff 检查，用关键字断言脚本阻断语法回归 |
| Circle 等前端渲染社区直抓返回空内容或本机 Shell 套接字直连受限 | 改用「内置搜索社区快照定位标题 → 公开全文索引补齐清单 → 逐篇回查社区原帖/作者原站核对正文」的降级路径；未读到完整原件的条目显式标 `仅检索摘要` |

写作阶段的 reader takeaway、article warrant、source contract 与成稿验收要求见 [writing-skill](https://github.com/grapeot/writing-skill/blob/master/skills/workflow_external_writing.md)。
