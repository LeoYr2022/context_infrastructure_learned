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
