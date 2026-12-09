# Superlinear Academy Knowledge Bank 最值得读的 10 篇

2026-12-06 · 面向 Leo 的阅读与调研备忘录

**先读第 1、2、3 篇。** 第 1 篇让你先定义怎么验收，第 2 篇把个人经验变成 Agent 可以调用的上下文，第 3 篇把执行与验收连成能持续运行的循环。这三件事可以分别改变你的调研、写作和 Agent 工程流程，也能分别做实验验证。

这批文章最值得追问的问题是：**Agent 交付卡住时，缺的是可用信息、有效反馈，还是人力审阅？** 三种瓶颈需要不同的改动。研究里甚至出现了 PR 数量上升、合并反而更慢的组合。这也解释了为什么我优先选有验收机制、失败样本和工程取舍的文章。 [Chen 与 Stratton 工作论文，第 5.2 节](https://fion.ac/jellyfish.pdf#page=37)

## 十篇与入选理由

| 排名 | 文章 | 为什么值得读 |
| --- | --- | --- |
| 1 | 从过程确定性到结果确定性：AI 时代的另一种安全感 | 用长文翻译把验收讲得具体。术语统一、输出能解析、残留中文检查，原本藏在人脑里的要求可以写成规则，Agent 能据此观察错误并迭代。最适合作为设计任何 Agent 任务的起点。格式通过对译文忠实度的覆盖有限，仍需单独验收。 [学院原文](https://www.superlinear.academy/c/ai-resources/result-certainty) |
| 2 | 为什么AI只会说正确的废话，以及怎么把它逼出舒适区 | 有可读的系统实现。它把决策与纠正记录提炼成稳定的判断原则，再按任务载入 Skill。你可以借用这条链路，让第二大脑记住取舍依据，并在需要时找到具体实例。开头两组还用了不同模型，结果属于启发性案例，无法量出上下文的净贡献。 [学院原文](https://www.superlinear.academy/c/ai-resources/context-infrastructure) · [参考实现](https://github.com/grapeot/context-infrastructure) |
| 3 | Loop Engineering 详解：从管理执行到设计自收敛的循环 | 把“让 AI 一直干”拆成可设计的部件：待做任务、执行器、评估器、状态、停止条件。最值得借用的是拿分数发现变化，再回放轨迹定位原因。评估失败时要能停下来，尤其是循环开始优化容易得分的指标。 [学院原文](https://www.superlinear.academy/c/ai-resources/loop-engineering) |
| 4 | Agent的下一个突破，在文件系统 | 用用户持有数据、多端共享、可读多模态、逐项授权四个条件审视个人 Agent。适合用来判断笔记、素材与任务状态能否随你迁移。文件持久化已经有工作实例，跨设备和跨厂商的数据层成为下一次产业突破是作者的预测。 [学院原文](https://www.superlinear.academy/c/ai-resources/agent-file-system) |
| 5 | 不要一上来就让 AI 判断一百万条数据｜AI与人协作的任务光谱 | 用一个容易想象的异常筛查问题讲清三方分工。程序跑确定条件，模型解读难以写成规则的语义，人处理高影响或模糊样本。适合映射到你的数据清洗、日志分析和知识整理。上线时要抽查早期筛掉的样本，才能知道有没有漏掉关键异常。 [学院原文](https://www.superlinear.academy/c/ai-resources/spectrum) |
| 6 | AI产品的六个层次 | 先问 AI 在产品运行时承担什么职责，再区分包装层、RAG、工具调用、固定流程、自主循环和完整产品。适合当作课程里的架构地图，帮助读者解释为何有些问题只需要检索和一次判断，另一些需要状态、权限和人工交接。六层是作者的设计框架，选择依据仍是任务和运营成本。 [学院原文](https://www.superlinear.academy/c/ai-resources/ai-product) |
| 7 | 从上下文失忆到文档驱动开发：突破Agentic AI的项目规模陷阱 | 让需求、设计取舍和工作状态变成跨会话可读的项目交付物。它解释了代码为何只留下部分工程背景，以及接手的人或模型会在哪些地方重猜。值得带走具体的交接机制。文章里的五千行是当时的实践观察。 [学院全文索引版](https://knowledge.superlinear.academy/articles/agentic-ai-e0a3e6) |
| 8 | 怎么让AI不偷懒：为Codex构建系统性的Wide Research能力 | 从 53 篇作业实际覆盖不足切入，用独立子任务、共享交付格式与固定测试集检查调研是否做完。比跑更多 Agent 更值得学的是抽查覆盖、溯源和合并冲突。CLI 与订阅成本判断依赖作者当时的环境。 [学院原文](https://www.superlinear.academy/c/ai-resources/wide-research) · [作者实现](https://github.com/grapeot/codex_wide_research/) |
| 9 | 上一篇文章写崩了，但AI没错 | 少见的写作失败复盘。草稿复现了作者的语气和已有立场，却省掉了他形成判断的过程及证据。用它回看写作 Skill，单独验收论据、反例与推理链，尤其是读起来最像自己的稿子。 [学院原文](https://www.superlinear.academy/c/ai-resources/ai-185744) |
| 10 | 从全能医院到智慧分诊：用医院作比喻理解 DeepSeek 的模型进化 | 这篇把 MoE 的稀疏路由、跨设备通信、负载均衡和 MLA 的 KV 缓存压缩放进同一篇解释。它尤其适合做课程里的模型架构入口。读论文时要把类比翻回技术现实：路由发生在 token 层面，专家不对应人类定义的科室。 [学院原帖](https://www.superlinear.academy/c/ai-resources/deepseek) · [作者可读全文](https://grapeot.me/deepseek-hospital.html) |

## 深度调研

### 1. 结果确定性首先取决于能不能观测正确结果

翻译文件能解析，只能证明交付满足结构要求。译文是否忠实仍要看抽样或双语评审。Anthropic 的 Agent eval 设计把运行轨迹和环境终态分开，实例是比对数据库里是否真的有预订记录，并建议重复试验来衡量可靠性。可执行验证有独立实证支持。NeurIPS 的 SWT-Bench 中，针对 issue 生成的验证测试让 SWE-Agent 补丁筛选的精度翻倍。这针对特定补丁和过滤条件，无法衡量所有测试开发方法。 [Anthropic 的 Agent eval](https://www.anthropic.com/research/demystifying-evals-for-ai-agents) · [SWT-Bench](https://proceedings.neurips.cc/paper_files/paper/2024/hash/94f093b41fc2666376fb1f667fe282f3-Abstract-Conference.html)

METR 2026 年 11 月观察到，前沿模型在它的部分代码与优化题做得很强，在缺少清晰、及时反馈、需要自建质量指标的题上仍有人类专家优势。这里的任务族和部分人类基线有限，不能把反馈成本视为唯一原因。我的判断是，能直接检查的结果交给程序验收，有主观判断的部分再用品质样例、独立评分或人工抽检。两类结果各自设停止条件。 [METR 2026 年 11 月评测，第 3.A 和 3.B 节](https://metr.org/blog/2026-11-20-q4-2026-capability-update/)

### 2. 上下文要有信息增量，状态要能恢复

两组仓库级规则实验给出了不同信号。Gloaguen 等测试四个编码 Agent 及两套任务，人工或自动生成的上下文文件相对无文件基线都没有带来统计显著的成功率提升，摘要报告平均推理成本增加逾 20%。Lulla 等在 10 个仓库、124 个 PR 上观察到中位耗时少 28.64%、输出 token 少 16.58%，任务完成行为相近。前者的推理成本与后者的墙钟、输出 token 各有口径，仓库、规则内容和任务也不同。实践上优先保留项目独有、重猜代价高的信息，比如固定测试入口和非标准约定。 [Gloaguen 等，第 6 节](https://arxiv.org/html/2602.11988#S6) · [Lulla 等](https://arxiv.org/abs/2601.20404)

长上下文研究发现，在被测的多文档问答与检索任务里，关键证据放在长输入中部时较难被利用。工程侧，Anthropic 让新会话从进度文件和 Git 记录接手，Manus 将完整材料留在沙盒以供按需回读。2019 年的 local-first 原型已经探索用户所有权和跨设备协作。因此，第 4 篇最有增量的是把旧问题放到跨 Agent 的权限、状态与数据可移植性里。 [Lost in the Middle](https://aclanthology.org/2024.tacl-1.9/) · [Anthropic 长任务工程](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents) · [Manus 工程记录](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus) · [Ink & Switch local-first 原型](https://www.inkandswitch.com/essay/local-first/)

个性化还有一个值得测的副作用。一项 2026 年预印本在 14 个模型的受控探针中发现，紧贴问题的匹配用户画像会增加不恰当的附和。在第 2、9 篇的写作场景里，我会让个性化上下文帮助提出问题、选择例子和明确取舍，再让未见立场画像的一轮独立核查事实和最强反例。这个做法是由研究启发的设计判断，需要在自己的工作集上做对照。 [个性化与迎合研究](https://arxiv.org/abs/2611.21650)

### 3. AI 的收益沿工作链分布，审阅时间要计入

Dell’Acqua 等对 758 位顾问的预注册实验里，18 项界内任务的完成数量、速度及质量提高。唯一界外管理题的正确率下降 19 个百分点。METR 2025 年初对熟悉成熟仓库的资深开发者做随机试验，使用当时工具的任务平均耗时增加 19%。2026 年后续点估计转为节省时间，但区间跨零，参与者和任务自我选择使精确幅度难以判断。两项研究共同支持按任务测量委派结果。 [HBS 正式论文](https://www.hbs.edu/ris/Publication%20Files/dell-acqua-et-al-2026-navigating-the-jagged-technological-frontier_5c589c8c-fbb5-458f-b285-c944746cd717.pdf) · [METR 原始试验](https://arxiv.org/abs/2507.09089) · [METR 2026 更新](https://metr.org/blog/2026-02-24-uplift-update/)

Chen 和 Stratton 的 2026 年工作论文用企业工作日志估计，采用编码 Agent 后新开 PR 增加 35.7%，从提交审阅到合并的时间增加 56.1%，Jira 已解决事项的估计增幅为 13.7%，处于显著性边界。设计是非随机的分期采用事件研究，样本偏向既有中大型企业，论文尚未同行评议。对自己的流程而言，它给了一个具体计量口径：看通过验收的交付数，并把等待、人工审阅和返工算进总耗时。 [工作论文，第 5.2 和第 7 节](https://fion.ac/jellyfish.pdf#page=37)

### 4. 多代理并行扩大覆盖，综合判断仍需单独查证

Anthropic 的内部 Research eval 中，Opus 4 主代理与 Sonnet 4 子代理的组合比单 Opus 4 相对高 90.2%。多代理约用普通聊天 15 倍 token，单 Agent 约 4 倍，前后架构也用了不同的模型组合与计算量。Cemri 等从跨框架轨迹里观察到协调、验证和终止问题。结合第 8 篇，我会把清点候选和寻找反例交给可独立拆开的检索步骤，对影响排序的判断逐条打开原文，保留相互矛盾的证据。 [Anthropic 内部评测](https://www.anthropic.com/research/multi-agent-research-system) · [Cemri 等](https://arxiv.org/abs/2503.13657)

### 5. 模型效率要区分算力、显存和通信

DeepSeek-V3 技术报告列出总参数 671B、每 token 激活 37B，并延续 V2 的 MLA 与 DeepSeekMoE。稀疏路由减少每 token 参与运算的参数，MLA 压缩的是注意力 KV 缓存。V3 另外改了负载均衡和训练目标。用第 10 篇授课时，可以让学生分别解释为什么 37B 激活参数无法单独决定部署所需的显存、时延或吞吐。 [DeepSeek-V2 技术论文](https://arxiv.org/abs/2405.04434) · [DeepSeek-V3 技术报告](https://arxiv.org/abs/2412.19437)

## 一个能直接复用的小实验

拿 12–20 条历史任务，覆盖常规交付和曾失败的边界。固定模型、工具、预算和评分标准，只改变两项：是否给与当前任务有关的过往样例和状态，以及是否反馈验收结果并允许一次修正。盲评最终交付，记录最终通过率、硬错误、人工审阅和端到端耗时。这样的四组对照可以帮你定位哪类任务值得投资上下文，哪类任务更需要反馈，可用来发现故障模式。

## 筛选范围

筛查学院公开全文索引中 219 条学院文章标题，再用原社区页与作者公开索引补看近期条目。排序优先考虑对 AI Builder 的迁移价值、机制能否说清、是否有验证材料或失败边界，以及与榜上其他文章的增量。索引含中英复本、课程公告等，219 是索引条目数。十篇的内容判断来自可读的社区页面、学院全文索引版或作者原站。部分新帖公开正文未能核验，所以这是一份基于可核验内容的优先阅读清单。Context Infrastructure 上下集在作者课程地图中列作免费注册后可看的公开课，适合与第 2、4、7 篇对读。 [Knowledge Bank 社区页](https://www.superlinear.academy/c/ai-resources/) · [学院全文索引](https://knowledge.superlinear.academy/articles) · [作者公开帖子索引](https://raw.githubusercontent.com/sunyuzheng/lizheng-open-context/main/index/community-posts.md) · [公开课程地图](https://raw.githubusercontent.com/sunyuzheng/lizheng-open-context/main/context/superlinear-courses-map.md)
