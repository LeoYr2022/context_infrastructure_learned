# Reddit Twitter Digest (via Typefully API v2)

每 3 天一次（约每月 10 条，匹配 Typefully 免费版额度）从 Reddit 精选（书评、笑话、幽默与少量科技）拉取高互动帖子与高赞评论，经内容安全过滤后用中文提炼一条推文，通过免费 Typefully v2 API 保存草稿或发布到 Twitter/X，并在本地 SQLite（`state.db`）记录已发布帖子防止重复与超额。

## 目录结构

- `config.json`：抓取板块、时间窗口（72h..6h）、分版块最低赞数、每月额度保护上限（9 条）、定时周期（每 3 天 08:30）配置
- `digest.py`：主 CLI（`fetch` / `draft` / `validate` / `check-typefully` / `publish` / `run` / `history`）
- `run_scheduled.cmd`：计划任务入口脚本（含 2 MB 日志轮转、环境自检与退出码透传）
- `register_task.ps1`：Windows 任务计划程序注册/注销脚本（自动读取 `config.json` 频率，默认 `-Mode draft`，超时限制 15 分钟）
- `tests/test_digest.py`：离线单元测试
- `.gitignore`：忽略 `state.db`、`runs/`、`logs/`，防止账号私密信息误提交
- `runs/<YYYY-MM-DD>_<HHMMSS>/`：每次运行独立的候选集、推文草稿与发布回执（不覆盖历史产物）
- `state.db`：SQLite 去重、月度额度统计与发布记录

> 注：X/Typefully 策略会拦截带 URL 的自动发布请求（HTTP 403），因此 `config.json` 默认设置 `"include_url_in_tweet": false`，推文末尾以纯文本 `via Reddit r/<subreddit>` 署名并拦截裸域名，完整的 `reddit_url` 保存在本地 `state.db` 与 `runs/` 中。

## 安全与可靠性护栏

- **内容安全过滤**：程序侧过滤粗口/性暗示/未证实死亡暴力词与低分帖；LLM 策展侧允许在无合适候选时返回 `SKIP` 跳过本次发布。
- **严格校验**：拒绝 LLM 编造的 `post_id`、拒绝空正文或仅剩署名的推文、拒绝超过 48 小时的陈旧草稿。
- **月度额度保护**：`now`/`next-free-slot` 发布前统计 `state.db` 本月已发条数，达到 `monthly_publish_limit`（默认 9 条）自动拦截。
- **失败可见**：Typefully 返回 `error` 或超时未确认发布时 CLI 返回非 0 退出码。

## 一次性配置（Typefully 免费版）

1. 打开 https://typefully.com 注册或登录账号（Free 计划每月含 10 条 API 发帖额度），并绑定你的 Twitter/X 账号。
2. 前往 https://typefully.com/?settings=api 创建 API Key。
3. 在仓库根目录 `d:\context-infrastructure\.env` 写入：
   ```dotenv
   TYPEFULLY_API_KEY=你的_api_key
   ```
   （如果账号下只有一个 Social Set，脚本会自动识别 `TYPEFULLY_SOCIAL_SET_ID`。）
4. 校验连通性：
   ```powershell
   python d:\context-infrastructure\periodic_jobs\reddit_twitter_digest\digest.py check-typefully
   ```

## 常用命令

```powershell
# 1. 抓取候选帖子与评论（写入独立时间戳目录）
python d:\context-infrastructure\periodic_jobs\reddit_twitter_digest\digest.py fetch

# 2. 生成中文推文草稿（默认调用本机 agy CLI）
python d:\context-infrastructure\periodic_jobs\reddit_twitter_digest\digest.py draft

# 3. 校验 X 加权字数、正文长度与无链接/裸域名规则
python d:\context-infrastructure\periodic_jobs\reddit_twitter_digest\digest.py validate

# 4. 本地预演（不发网络请求）
python d:\context-infrastructure\periodic_jobs\reddit_twitter_digest\digest.py publish --mode dry-run

# 5. 推送到 Typefully（draft 存草稿箱 / now 立即发推）
python d:\context-infrastructure\periodic_jobs\reddit_twitter_digest\digest.py publish --mode draft

# 6. 查看历史记录
python d:\context-infrastructure\periodic_jobs\reddit_twitter_digest\digest.py history
```

## 定时任务管理（默认草稿模式）

```powershell
# 默认按 config.json（每 3 天 08:30）注册为草稿箱模式（推荐先跑稳几轮）
powershell -ExecutionPolicy Bypass -File d:\context-infrastructure\periodic_jobs\reddit_twitter_digest\register_task.ps1 -Mode draft

# 跑稳后如需切回无人值守直发 Twitter
powershell -ExecutionPolicy Bypass -File d:\context-infrastructure\periodic_jobs\reddit_twitter_digest\register_task.ps1 -Mode now
```
