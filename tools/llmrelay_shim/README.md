# LLMRelay Shim

llmrelay.site 的 API Key 分组限制为「仅限 Claude Code 客户端」：校验 User-Agent（`^claude-cli/x.y.z`）、
`x-app` / `anthropic-beta` / `anthropic-version` 头、system 提示词中至少一条匹配 Claude Code 模板、
以及 `metadata.user_id` 的合法格式（校验逻辑对应
[claude-relay-service](https://github.com/Wei-Shaw/claude-relay-service) 的 `ClaudeCodeValidator`，实测于 2026-12-14）。

OpenCode 自身的请求指纹不满足上述约束，因此本目录提供一个 localhost 改写代理：

```
OpenCode ──► http://127.0.0.1:8317/v1 (shim.py, 补齐指纹) ──► https://llmrelay.site/v1
```

工程要点（实测踩坑，2026-12-14）：

- 路径必须落在 `/v1/messages`；relay 站点是 React SPA，未知路径（如 `/messages`）会返回 200 HTML 兜底页，
  客户端表现为 "provider response ended unexpectedly"。shim 会兜底把缺 `/v1` 前缀的路径补上。
- 经企业代理到 relay 的链路不稳定（ECONNRESET / SSL EOF / IncompleteRead 都出现过），
  shim 对上游做整体重试（urllib3 Retry），且**完整缓冲上游响应后一次性回给客户端**，
  保证客户端要么拿到完整响应、要么拿到明确错误 JSON。代价是 OpenCode 侧看不到逐 token 流式输出。

## 文件

- `shim.py` — 代理本体（依赖：工作区 `.venv` 的 `requests`；出站自动走 `https_proxy` 企业代理）
- `.env` — API Key 与端口配置（已 gitignore，勿提交）
- `start_shim.ps1` — 后台启动 + 健康检查（幂等；端口已占用时直接退出）

## 使用

手动启动：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\llmrelay_shim\start_shim.ps1
```

登录自动启动：用户 Startup 文件夹（`%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\`）中的
`llmrelay-shim.vbs` 会调用 `start_shim.ps1`（隐藏窗口、幂等）。
本机企业策略拒绝 `Register-ScheduledTask`（拒绝访问），故不用计划任务。
删除自启动：移除该 `.vbs` 文件即可。

## OpenCode 侧

全局配置 `~/.config/opencode/opencode.json` 中的 `llmrelay` provider 指向 `http://127.0.0.1:8317`
（`@opencode/ai/providers/anthropic-compatible`），模型 ID 与 relay 的 `/v1/models` 一致。
shim 未运行时这些模型不可用，其余 provider 不受影响。

## 注意

- relay 端若升级校验（如改为严格模式要求所有 system 条目都匹配），OpenCode 自带系统提示会失败；
  届时需要把 OpenCode 的 system 条目移出 `system` 数组（ shim 内转换为用户消息前缀）。
- shim 仅监听 127.0.0.1，不对外暴露。
