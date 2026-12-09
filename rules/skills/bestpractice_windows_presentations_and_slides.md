# Windows 演示文稿生成与验收规范

## 元数据

- **类型**: BestPractice
- **适用场景**: Windows 环境下生成、校验或导入 PPTX / Presentations / Google Slides 演示文稿
- **创建日期**: 2026-12-03

## 目标与边界

**做什么：**
- 在 Windows（含企业 DLP 透明加密环境）下可靠生成可打开、零排版溢出的演示文稿，并通过本地及 Google Slides 验收。

**不做什么：**
- 不尝试解密或绕过企业 DLP（Data Loss Prevention）策略。
- 不在本机使用 PowerPoint COM 导出 PNG/JPG 做视觉核验（导出图像会被透明加密）。
- 不在 Windows Python 3.14 环境中默认安装 `matplotlib`（易在依赖/构建阶段超时阻塞）。

## 验收标准

1. **本地 PPTX 生成与排版**：
   - 使用 PIL（`C:\Windows\Fonts\msyh.ttc` 与 `consola.ttf`）对 `layout_manifest.json` 执行确定性几何审计，报告 **0 溢出、0 重叠、0 越界**。
   - 通过本机 Microsoft PowerPoint COM **只读打开**（`WithWindow = false, ReadOnly = true`）确认幻灯片总页数、原生图表数量与 `TextRange.BoundHeight` 溢出数为 0。
2. **Presentations / Artifact Tool**：
   - 导入及 finalizer 子进程校验通过，且总页数与目标页数完全一致。
3. **Google Slides 导入后**：
   - 原生结构（页数、图像、演讲者备注、可编辑文字）完整，且通过连接器缩略图或分块导出 PDF + `pdftoppm` 逐页核对无误。

## 工具路由与可用资源

| 场景 | 首选方案 | 说明 |
|------|---------|------|
| 本机 DLP 环境生成 `.pptx` | **Node.js `pptxgenjs`** | 纯内存构建 OOXML `.pptx`，不读取磁盘 `.pptx` 模板，彻底规避 DLP 读取加密导致的 `PackageNotFoundError` |
| 非 DLP 环境 Python 3.14 | `python-pptx` 原生图表 | 禁止默认安装 `matplotlib` |
| 版面几何审计 | `layout_manifest.json` + PIL 字宽估算 | 测算中文（`msyh.ttc`）与等宽代码（`consola.ttf`）换行高度及表格行高 |
| 结构完整性核验 | PowerPoint COM 只读打开 | 仅检查 `Slides.Count`、`HasChart` 与 `TextRange.BoundHeight`，禁止调用 `Export()` 导图 |
| 云端导入与预览 | Google Slides 连接器 + `pdftoppm` | 分块写入 Drive 导出的原生 PDF 后再本地渲染 |

## 已知陷阱与规避矩阵

| 陷阱场景 | 失败表现 / 根因 | 确定性规避方案 |
|---------|----------------|---------------|
| **`python-pptx` 读取模板报错** | 本机企业 DLP 透明加密磁盘上的 `.pptx` 文件（头部为 `12 7d 4d 67...`，`zipfile.is_zipfile == False`），调用 `Presentation()` 读 `site-packages\pptx\templates\default.pptx` 报 `PackageNotFoundError` | 改用 Node.js `pptxgenjs` 在内存中直接生成 `.pptx` 与 `layout_manifest.json`，再交由 PIL 与 PowerPoint COM 只读核验 |
| **PowerPoint COM 导出图片不可解码** | `Export()` 虽返回成功，但输出 PNG/JPG 文件头为固定加密字节 `12 7d 4d 67...`，PIL 与 `System.Drawing` 均无法解码；且本机未装 LibreOffice | 禁止用 COM 导图做视觉核验；改为纯几何审计（`layout_manifest.json` + PIL 字宽）加 PowerPoint COM 只读 `BoundHeight` 检查 |
| **Presentations finalizer 页数多算封面** | 传入 `requestedSlideCount: N` 校验含封面文稿时，校验器额外加 1 页封面（如 7 页报期望 8 页） | 传入含封面总页数时改用 `explicitTotalSlideCount`；仅按正文页数校验时改用 `requestedContentSlideCount` |
| **Artifact Tool `hyperlink` 与子进程依赖** | `hyperlink` 不接受 `color` 或 `underline` 字段；校验子进程缺少 Node 包路径 | 文本范围的 `link` 与 `color` 分开设置；启动校验子进程前继承并设置 `RUNTIME_NODE_MODULES` 为工作区依赖工具返回的 Node 包目录 |
| **Google Slides API `fields` 400 错误** | `fields` 选择器括号错误（把 `image` 误置于 `shape` 内）触发 HTTP 400 | 改用 `pageElements` 与 `slideProperties` 字段；Drive 读取背景从 `pageProperties` 获取，读取备注从 `slideProperties.notesPage` 获取 |
| **Google Slides `batch_update_presentation` 报错** | 传入 `write_control.required_revision_id` 触发 `argument_binding` 错误 | 对刚创建并读回的演示稿使用 `presentation_url` 指定更新对象，并在更新后重新读回核验 |
| **Windows 缺少 POSIX/Perl 桥与 Base64 截断** | 技能自带 PDF 渲染辅助脚本依赖 POSIX 路径与 Perl；一次性传输 PDF Base64 易超过 64,000 字节上限 | 将 Drive 导出的原生 PDF 分块写入本地后用已安装的 `pdftoppm` 渲染，或结合连接器原生结构与逐页缩略图核验 |
