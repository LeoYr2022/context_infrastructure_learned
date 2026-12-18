# ai_heartbeat 启动指南（Windows）

当前 Windows 计划任务使用 `src/v0/scheduled.py`：每日 observer 将观察写入
`contexts/memory/OBSERVATIONS.md`，每周 reflector 从观测里提炼规则候选
写入 `contexts/memory/RULE_CANDIDATES.md`（只有人工勾选后才 `--apply` 合入 `rules/`）。

定时任务只通过本机 OpenCode V2 的 `/api/experimental/generate/text` 生成文本，模型没有文件或命令工具。Python 只扫描 `SOURCES` 列出的目录，排除 `contexts/life_record/`、日常流水、隐藏目录和链接。每日选取近 24 小时最多 60 个变动文件，发送 Markdown 开头摘要、其他支持类型的路径，合计最多 24000 字符。每周只发送过滤后的观察和已有候选。不要把私人资料复制到这些输入中。

启动顺序是：
**server 常驻 → observer/reflector 手动或定时触发**。

## 1. 一次性准备

```powershell
# 工作区根目录，创建依赖环境
python -m venv .venv
.venv\Scripts\python -m pip install requests python-dotenv

# 复制并填写连接配置（.env 已被 gitignore）
Copy-Item periodic_jobs\ai_heartbeat\.env.example periodic_jobs\ai_heartbeat\.env
```

`periodic_jobs/ai_heartbeat/.env` 需要这几项：

```
OPENCODE_BASE_URL=http://127.0.0.1:4096
OPENCODE_USERNAME=opencode
OPENCODE_PASSWORD=<与 server 的 OPENCODE_SERVER_PASSWORD 一致>
HEARTBEAT_MODEL=openai/gpt-6.3-astra
```

## 2. 启动 OpenCode server

```powershell
pwsh -File periodic_jobs\ai_heartbeat\start_server.ps1
```

`start_server.ps1` 会把 `.env` 里的 `OPENCODE_PASSWORD` 设为
`OPENCODE_SERVER_PASSWORD` 再启动 `opencode serve`。原因是：不设置这个变量时，
server 每次启动都会随机生成密码，客户端会对不上；设置了它，密码就固定了。
这个窗口需要常驻（或注册成开机任务）。

## 3. 手动跑一次（验证链路）

```powershell
# 每日观测
.venv\Scripts\python periodic_jobs\ai_heartbeat\src\v0\scheduled.py observer

# 每周反思：只写候选，不动 rules/
.venv\Scripts\python periodic_jobs\ai_heartbeat\src\v0\scheduled.py reflector

# 人工勾选 RULE_CANDIDATES.md 里的「- [x] 批准」后再合入
.venv\Scripts\python periodic_jobs\ai_heartbeat\src\v0\reflector.py --apply
```

observer 自带幂等检查：当天 `Date: YYYY-MM-DD` 已存在就跳过。

## 4. Windows 定时任务

当前用户登录时 `ai_heartbeat_server` 启动，执行时间上限设为无限。每日 08:00 和周日 09:00 分别运行上述两个 `scheduled.py` 命令，工作目录为仓库根目录，程序使用绝对路径。错过可补跑，失败后间隔 10 分钟重试两次。原 `observer.py`、`reflector.py` 使用自主 Agent，不能替代定时入口。

```powershell
Get-ScheduledTask ai_heartbeat* | Get-ScheduledTaskInfo |
  Select-Object TaskName,LastRunTime,LastTaskResult,NextRunTime
```

定时任务本身不会拉起 server。要么把 `start_server.ps1` 也注册成开机/登录任务，
要么让 server 以服务方式常驻，否则到点执行会报连接失败。

## 5. 常见故障

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| `Connection refused` / `Request failed` | server 没在跑 | 先运行 `start_server.ps1` |
| `401 Unauthorized` | `.env` 的 `OPENCODE_PASSWORD` 与 server 启动时的密码不一致 | 用 `start_server.ps1` 启动，它保证两边一致 |
| `ModelNotFound` / 空回复 | model 前缀写错 | `--model provider/model`，本机可用 `azs/kimi-k3`、`azs/kimi-k3.1-pro` |
| agent 一直等审批 | 权限规则要求确认 | 默认策略允许读写；如自定义了 `permissions`，需要给 `edit`/`shell` 放行 |
