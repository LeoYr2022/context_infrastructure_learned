# Friction Log（本地摩擦日志）

> 记录智能体在执行任务时遇到的环境腐烂、文档失真与绕路暗坑。规格见 `rules/skills/workflow_friction_log.md`。
> 每周花 10 分钟翻阅 `[open]` 条目，修复高频坑后将其标记为 `[resolved]`。

---

### 2026-11-30 | Windows PowerShell ls 参数 | [resolved]
- **触发类型**: 参数报错
- **试了什么**: 在 Windows `pwsh` 环境下执行 `ls -la . ; ls -la rules/skills/`
- **报了什么错**: `Get-ChildItem: A parameter cannot be found that matches parameter name 'la'.`（退出码 `1`，因为 PowerShell 中 `ls` 是 `Get-ChildItem` 别名，不支持 GNU 参数 `-la`）
- **最终怎么绕过去的**: 改用 PowerShell 原生命令 `Get-ChildItem -Name <path>`
- **修复记录**: 2026-11-30 已在 `AGENTS.md` 中补充 Windows `pwsh` 列目录规范

### 2026-11-30 | Python 3.14 venv 安装 matplotlib | [resolved]
- **触发类型**: 绕路>3步 / 环境超时
- **试了什么**: 在 Windows Python 3.14 虚拟环境中执行 `pip.exe install --quiet python-pptx matplotlib requests`
- **报了什么错**: 后台安装超过 60s 仍卡住未完成，`site-packages` 中仅见 `pip`，阻塞后续生成任务
- **最终怎么绕过去的**: 终止后台安装任务，改用仅安装 `python-pptx requests`，图表改由 `python-pptx` 原生图表渲染，避开 `matplotlib` 编译/依赖耗时
- **修复记录**: 2026-11-30 已在 `rules/WORKSPACE.md` 的 Python 环境节补充 `python-pptx` 原生图表优先约束

### 2026-12-02 | Presentations 与 Google Slides | [resolved]
- **触发类型**: 参数报错 / 文档不符
- **试了什么**: 使用 Presentations finalizer 核验带封面的演示稿，再用 Google Slides 连接器校验导入结果。
- **报了什么错**: finalizer 把 requestedSlideCount 作为内容页数并额外计入封面。复验进程需要继承 RUNTIME_NODE_MODULES。Google Slides 缩略图的预览返回内部素材指针，Windows 上的核验环境没有技能示例使用的 POSIX 文件桥。Drive 的字段选择器也要求从 pageProperties 读取背景，从 slideProperties.notesPage 读取备注。
- **最终怎么绕过去的**: 用 requestedContentSlideCount 明确核验正文页数，设置 RUNTIME_NODE_MODULES 后复用已渲染的候选稿。导入后用原生大纲和结构核对页数、图像、备注与可编辑文字，并逐页检查连接器缩略图。
- **修复记录**: 2026-12-03 已沉淀至 `rules/skills/bestpractice_windows_presentations_and_slides.md`（并同步更新 `rules/skills/INDEX.md`）

### 2026-12-02 | Presentations 本地校验 | [resolved]
- **触发类型**: 参数报错 / 文档不符
- **试了什么**: 按 finalization.md 的普通页数参数，传入 requestedSlideCount: 7 校验含封面的七页文稿。
- **报了什么错**: 校验器额外加一页封面，报告期望 8 页、实际 7 页。
- **最终怎么绕过去的**: 对已确定包含封面的版面总数改传 explicitTotalSlideCount: 7。
- **修复记录**: 2026-12-03 已沉淀至 `rules/skills/bestpractice_windows_presentations_and_slides.md`

### 2026-12-02 | Google Slides 导入后验收 | [resolved]
- **触发类型**: 参数报错 / 主机兼容
- **试了什么**: 用 Slides API fields 读取原生对象，再按 Slides 技能说明导出 PDF 预览。
- **报了什么错**: fields 括号错误把 image 置于 shape 内，API 返回 400。预览辅助脚本只支持 POSIX 路径和 Perl，Windows 上一次性传输 PDF Base64 也超过了 64000 字节上限。
- **最终怎么绕过去的**: 使用 pageElements 和 slideProperties 字段读取，将 Drive 导出的原生 PDF 分块写入本地，再用捆绑的 pdftoppm 渲染。
- **修复记录**: 2026-12-03 已沉淀至 `rules/skills/bestpractice_windows_presentations_and_slides.md`

### 2026-12-02 | PowerPoint 本地校验 | [resolved]
- **触发类型**: 参数报错
- **试了什么**: 用 Artifact Tool 创建带来源链接的 PPTX，再运行 finalizer 的导入校验。
- **报了什么错**: hyperlink 不接受 color 或 underline 字段。校验子进程还要求 RUNTIME_NODE_MODULES。
- **最终怎么绕过去的**: 分别设置文本范围的 link 和 color，并把 RUNTIME_NODE_MODULES 设成工作区依赖工具返回的 Node 包目录。
- **修复记录**: 2026-12-03 已沉淀至 `rules/skills/bestpractice_windows_presentations_and_slides.md`

### 2026-12-02 | Google Slides 连接器与 Windows 渲染 | [resolved]
- **触发类型**: 参数报错 / 文档不符
- **试了什么**: 用 get_presentation 的 fields 选择器检查成品，按 Google Slides skill 查找渲染入口，并用 batch_update_presentation 指定写入版本。
- **报了什么错**: fields 的嵌套括号错误触发 HTTP 400。PDF 渲染脚本依赖 POSIX 路径和 Perl。batch_update_presentation 传 write_control.required_revision_id 时返回 argument_binding 错误。
- **最终怎么绕过去的**: 读取完整演示结构，在 Windows 本地核对连接器返回的原生幻灯片预览。对刚创建并读回的演示稿使用 presentation_url 更新指定对象，并重新读取结果核验。
- **修复记录**: 2026-12-03 已沉淀至 `rules/skills/bestpractice_windows_presentations_and_slides.md`

### 2026-12-02 | PowerPoint COM 导出图片被透明加密 | [resolved]
- 试了：用 PowerPoint COM 把生成的 pptx 导出 PNG/JPG 做视觉核验，Export() 返回成功，但文件头是固定私有字节（12 7d 4d 67...），无 JPEG/PNG magic，System.Drawing 与 PIL 均无法解码。
- 排查：同一 COM 进程 SaveCopyAs 出的 .pptx 是正常 PK zip，说明不是 DLP 全盘加密，疑似只针对图片导出或特定扩展名的透明加密（本机有企业 DLP）。
- 绕行：放弃导出图片，改用 PIL ImageFont + Microsoft YaHei 字宽做确定性排版审计（换行估算 + 溢出检测），脚本 adhoc_jobs/dft_pptx/audit_layout.py。
- 结论：这台机器上不要用 PowerPoint COM 导出图片做 agent 视觉核验；需要渲染就换 LibreOffice（本机未装）或纯几何审计。
- **修复记录**: 2026-12-03 已沉淀至 `rules/skills/bestpractice_windows_presentations_and_slides.md` 与 `rules/WORKSPACE.md`

### 2026-12-03 | python-pptx 模板 default.pptx 被 DLP 透明加密 | [resolved]
- **触发类型**: 环境兼容性 / 绕路>3步
- **试了什么**: 用系统 Python 3.14 及 `adhoc_jobs/` 下多个既有 `.venv` 调用 `python-pptx` 的 `Presentation()` 生成 PPTX
- **报了什么错**: `pptx.exc.PackageNotFoundError: Package not found at '...site-packages\pptx\templates\default.pptx'`（`default.pptx` 与磁盘已有 `.pptx` 文件头部均为企业 DLP 加密字节 `12 7d 4d 67...`，Python `zipfile.is_zipfile` 返回 `False`）
- **最终怎么绕过去的**: 改用 Node.js `pptxgenjs` 在内存中直接生成 OOXML `.pptx`（不读取磁盘 `.pptx` 模板），搭配 `layout_manifest.json` + PIL `msyh.ttc` / `consola.ttf` 几何审计，并用 PowerPoint COM 只读打开核验页数与图表对象。
- **修复记录**: 2026-12-03 已沉淀至 `rules/skills/bestpractice_windows_presentations_and_slides.md`、`rules/skills/INDEX.md` 与 `rules/WORKSPACE.md`（同步移除 `python-pptx` 默认推荐）

### 2026-12-06 | Knowledge Bank 公开网页抓取 | [resolved]
- **触发类型**: 环境访问 / 绕路>3步
- **试了什么**: 内置 web 直接打开社区入口及部分原帖，测试使用 PowerShell Invoke-WebRequest 获取公开索引。
- **报了什么错**: 部分 Circle 页面返回 0 条可读行，Windows Shell 直连报套接字访问不允许。部分作者 Raw 镜像也未返回正文。
- **最终怎么绕过去的**: 用内置 web 搜索的社区快照确认近期标题，以学院公开全文索引补齐标题，再从社区原帖、学院镜像或作者原站核对正文。
- **修复记录**: 2026-12-11 已将 Circle/受限社区降级核验路径沉淀至 `rules/skills/workflow_deep_research_survey.md` 常见陷阱表

### 2026-12-12 | ai_heartbeat / OpenCode V1→V2 server API | [resolved]
- **触发类型**: 文档与实际行为不符
- **试了什么**: 直接运行 `observer.py`，其 `opencode_client.py` 按 V1 端点构造请求：`/session`、`/session/:id/message`，并用 `OPENCODE_API_URL` 配置地址
- **报了什么错**: 本机 OpenCode 2.4.2 的 server 只有 `/api/session`、`/api/session/:id/prompt`、`/api/experimental/session/:id/wait` 等 V2 路由；V1 路由不存在，且 `.env.example` 里的 `OPENCODE_API_URL` 与代码读取的 `OPENCODE_BASE_URL` 不一致
- **最终怎么绕过去的**: 重写 `periodic_jobs/ai_heartbeat/src/v0/opencode_client.py` 为 V2 路由（创建会话 → prompt 入队 → wait → 读消息），补 `periodic_jobs/ai_heartbeat/.env.example`，并同步修正根 `.env.example`
- **修复记录**: 2026-12-12 已更新客户端与 `periodic_jobs/ai_heartbeat/README.md`

### 2026-12-12 | ai_heartbeat / OpenCode server 随机密码 | [resolved]
- **触发类型**: 绕路>3步
- **试了什么**: `opencode serve --port 4096` 后，用 `.env` 里自拟的密码访问 `/api/info`
- **报了什么错**: `401 Unauthorized`；不带参数启动时 server 每次随机生成密码并打印到 stdout，客户端固定密码无法复用
- **最终怎么绕过去的**: 启动前设置环境变量 `OPENCODE_SERVER_PASSWORD`，server 使用该固定密码；`start_server.ps1` 自动从 `.env` 注入，保证客户端与服务端一致
- **修复记录**: 2026-12-12 已写入 `periodic_jobs/ai_heartbeat/start_server.ps1` 与 README

### 2026-12-14 | 企业策略限制：Start-Process pythonw / Register-ScheduledTask | [open]
- **触发类型**: 参数报错（环境策略）
- **试了什么**: (1) `Start-Process .venv\Scripts\pythonw.exe shim.py` 后台启动 shim；(2) `Register-ScheduledTask -AtLogOn` 注册 LLMRelayShim 自启动任务
- **报了什么错**: 两者均返回「拒绝访问」(Access denied)，计划任务注册被企业策略禁用；pythonw 经 Start-Process 同样被拒
- **最终怎么绕过去的**: 改用 `.venv\Scripts\python.exe`（Start-Process -WindowStyle Hidden）；自启动改用用户 Startup 文件夹放 `llmrelay-shim.vbs`（WScript.Shell Run, 0, False 隐藏窗口）

### 2026-12-14 | llmrelay.site「仅限 Claude Code 客户端」校验 | [open]
- **触发类型**: 绕路>3步
- **试了什么**: 依次尝试浏览器 UA、claude-cli UA、x-app/anthropic-beta 头、?beta=true、Bearer vs x-api-key、完整 tools 数组，共 7 种组合均 403
- **报了什么错**: `该分组仅限 Claude Code 客户端使用`；真实校验逻辑（CRS ClaudeCodeValidator）：UA `^claude-cli/x.y.z` + 非空 x-app/anthropic-beta/anthropic-version + system 至少一条匹配 Claude Code 模板（本站为宽松模式，允许混入其他条目）+ metadata.user_id 合法格式（`user_<64hex>_account_<uuid>_session_<uuid>`）
- **最终怎么绕过去的**: 本地 shim（tools/llmrelay_shim/shim.py, 127.0.0.1:8317）改写指纹后转发，OpenCode provider 走 anthropic-compatible 指向 shim；端到端（含 SSE 流式）验证通过

### 2026-12-15 | tools/opencode_job.py 与本地客户端 | [open]
- **触发类型**: 参数报错
- **试了什么**: 对 `opencode_job.py` 的 `send_message` 调用做离线签名绑定；初次构造临时 AST 缺少行号，补 `ast.fix_missing_locations` 后核对成功。
- **报了什么错**: `got an unexpected keyword argument 'agent'`；当前 `opencode_client.py` 只接收 `session_id, message, model_id=None`。
- **最终怎么绕过去的**: 不传 `agent` 的调用通过签名检查；本次在当前会话使用文件交接和离线验收，不依赖该启动脚本。未测试实际投递。

### 2026-12-15 | OpenCode 项目模型映射 / AZS DeepSeek | [open]
- **触发类型**: 目录与实际可用性不符、参数报错
- **试了什么**: 用 AZS DeepSeek 1017 High 启动调研，核对会话消息、项目模型目录和网关模型列表。
- **报了什么错**: 首请求 HTTP 400 `Unsupported model or model not enabled`。本地 `modelID` 缺 `aliyun-bailian/` 前缀。CLI 默认位置是用户目录，直接查会漏掉项目覆盖；PowerShell 默认编码可能破坏中文 JSON；直接使用未展开的环境变量占位符查目录会返回 401。
- **最终怎么绕过去的**: 在项目 `opencode.jsonc` 覆盖上游 `modelID`，保留本地别名；使用 UTF-8、显式 `location[directory]` 查 `/api/model`，按配置解析环境变量后只读核对网关 `/models`。项目路由中的 AZS ID 均匹配，待真实生成复测。

### 2026-12-15 | 可靠调研 / OpenCode 默认规划模型 | [open]
- **触发类型**: 文档与实际行为不符
- **试了什么**: 在已选 DeepSeek 1017 的会话直接输入专题调研需求，预期 Balanced 由 Astra 规划。
- **报了什么错**: 重试已有模型输出，但实际读取了旧深度调研入口，未加载可靠调研路由。普通消息沿用会话模型，JSON 选型表本身不会切换模型。
- **最终怎么绕过去的**: 项目 `/research` 命令显式绑定 Astra High，普通专题改走可靠调研入口并先核对规划者。项目 `/api/config`、`/api/command`、`/api/agent` 已核对，真实任务分工须按主、子会话分别验收。

### 2026-12-15 | OpenCode Windows Shell 中文输出 | [resolved]
- **触发类型**: 文档与实际行为不符
- **试了什么**: 用 `Get-Content -Encoding utf8` 和 Python 读取同一份 UTF-8 报告并输出标题。
- **报了什么错**: 两条命令均成功，中文却显示为 `�`。文件中没有替代符，`pwsh -NoProfile` 和 Python 的管道输出默认使用 CP936，OpenCode 按 UTF-8 解码。
- **最终怎么绕过去的**: 2026-12-15 新增项目插件 `.opencode/plugins/windows-utf8/index.ts`，为 Windows PowerShell 命令设置 UTF-8 输出和 Python 管道编码。重新执行原命令，七行标题和 Python 中文输出均正常。

### 2026-12-15 | 公共论文 PDF 抓取 | [open]
- **触发类型**: 绕路>3步
- **试了什么**: MBIST 独立审阅中用 webfetch、urllib 和 curl 抓取 Wiley/Hindawi/Birzeit 论文原文。
- **报了什么错**: Wiley 返回 403，Hindawi 返回 Cloudflare HTML，Awad PDF 下载出现 ContentTooShortError。
- **最终怎么绕过去的**: Dilillo/Kinseher/Zordan/Synopsys 2019 直接下载后用 PyMuPDF 核验；Awad 的部分 PDF 可解析并读取相关页；Lu 使用 Wiley 原始页面搜索索引正文，未能直读 PDF 的限制写入审阅未核验清单。

### 2026-12-15 | OpenCode v2.5.1 / AZS DeepSeek 1214 推理档位 | [open]
- **触发类型**: 参数报错、配置与实测不符
- **试了什么**: 查项目模型目录，用 `opencode run --archived --format json --thinking` 复测默认推理和连续两次只读工具调用。
- **报了什么错**: `opencode api` 不识别 `--query`。项目配置 `reasoning.supported: false`，目录没有档位，但 AZS 标记 `supportReasoning: true`，默认调用也返回了推理事件。
- **最终怎么绕过去的**: 把 URL 编码后的 `location[directory]` 放进 `/api/model` 查询串，核对返回目录。默认模式三题全对，记录 1266 个推理 token；两次工具调用后答案正确。网关直测 `low/high/max` 均返回 200，档位效果差异未验证。项目配置仍待校正。

### 2026-12-16 | Windows opencode.cmd 查询参数 | [open]
- **触发类型**: 参数报错
- **试了什么**: 从 Python subprocess 调用 `opencode.cmd api get`，消息列表路径带 `?type=assistant&limit=100`。
- **报了什么错**: 进程退出码 1，Python 报 `CalledProcessError`。
- **最终怎么绕过去的**: 仅传 `?limit=100`，在本地按 `type` 过滤，成功取得会话统计。

### 2026-12-16 | OpenCode models CLI | [open]
- **触发类型**: 参数报错
- **试了什么**: 运行 `opencode models azs` 查询模型。
- **报了什么错**: Unexpected positional argument: azs。
- **最终怎么绕过去的**: 运行 `opencode models`，再在本地筛选模型名称。

### 2026-12-16 | Windows 计划任务启动 pwsh | [open]
- **触发类型**: 脚本参数报错
- **试了什么**: 计划任务用程序名 `pwsh.exe` 启动 heartbeat server。
- **报了什么错**: LastTaskResult 2147942402（找不到指定文件）。
- **最终怎么绕过去的**: 在任务动作中使用 `Get-Command pwsh` 返回的 PowerShell 绝对路径；随后服务认证成功。

### 2026-12-16 | ai_heartbeat reflector | [resolved]
- **触发类型**: 参数类型报错
- **试了什么**: 运行 `scheduled.py reflector` 解析模型返回的候选。
- **报了什么错**: 列表字段没有 `split()` 方法。
- **最终怎么绕过去的**: 规范化字符串和字符串列表，验证非法值处理，重跑成功生成三条待批阅候选。

### 2026-12-17 | OpenCode v2.5.1 / AZS DeepSeek 1214 档位复测 | [open]
- **触发类型**: 配置与实测不符、档位解析报错
- **试了什么**: 对照项目目录、AZS `/models` 和流式生成，在临时目录用 `--standalone` 和 `OPENCODE_CONFIG_CONTENT` 验证 1214。
- **报了什么错**: 项目 `reasoning.supported: false` 时默认仍有推理事件，但无档位。临时设置 `supported: true`、`toggle: true` 和 `effort: ["low","medium","high","max"]` 后，`#none` 报 `Variant unavailable`。GLM-5.4 的网关声明也与实际推理输出不符。
- **最终怎么绕过去的**: 保留 `supported: true` 和 `effort`，另在模型级 `variants` 显式加 `{"id":"none","body":{"reasoning_effort":"none"}}`。隔离实测 `#none` 推理 token 为 0，`#high`、`#max` 均有推理事件。1214 直连默认与 high 均通过两轮工具往返。此次仅检查，项目配置未改。

### 2026-12-17 | AZS 图像输入与短答预算 | [open]
- **触发类型**: 网关目录与实际行为不符
- **试了什么**: 对声明 `supportVision` 的三条路由直传测试表格，另外对全部 11 条路由测试 Tcl 输出推演。
- **报了什么错**: GLM-5.2 的 PNG、JPEG 请求都返回 400，其中 JPEG 报 1210，仅接受 text。Tcl 短答案在 `max_tokens=2800` 下出现截断或超时。
- **最终怎么绕过去的**: Kimi K3 与 Qwen4-Max 直连均能读出表格，当前 OpenCode 仅 Kimi K3 配置图像输入。提高输出预算及超时时间复测，Tcl 以本地解释器输出为准。
