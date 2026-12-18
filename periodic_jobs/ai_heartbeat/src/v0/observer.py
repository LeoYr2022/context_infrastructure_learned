#!/usr/bin/env python3
"""
L1 Observer Agent (Trigger Script)
Instructs OpenCode-Builder to autonomously scan, filter, and write to memory.
"""
import os
import sys
from datetime import datetime
from pathlib import Path

from opencode_client import DEFAULT_MODEL, OpenCodeClient

# Windows 控制台默认 GBK，观测结果里的 emoji 会让 print 直接抛 UnicodeEncodeError。
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")

ROOT_DIR = Path(__file__).resolve().parents[4]
KNOWLEDGE_BASE = str(ROOT_DIR / "periodic_jobs" / "ai_heartbeat" / "docs" / "KNOWLEDGE_BASE.md")
OBSERVATIONS_PATH = str(ROOT_DIR / "contexts" / "memory" / "OBSERVATIONS.md")

PROMPT_TEMPLATE = """
【目标】：执行观测记忆提取并直接持久化到磁盘。
【基准日期】：{target_date}
【工作区根目录】：{root_dir}

【幂等性约束】：在执行任何写入前，**必须先**读取 OBSERVATIONS.md，检查是否已存在 `Date: {target_date}` 的条目。若存在，则**不要进行任何文件修改**，直接回复「Entry for {target_date} already exists, skipping」即可。

【SOP 路径】：
{kb_path}

【任务内容】：
1. **获取 Context**：请阅读上述 SOP 以及其中引用的 L3 约束文件。
2. **幂等性检查**：读取 OBSERVATIONS.md，若已有 `Date: {target_date}` 则跳过后续步骤。
3. **扫描与过滤**：先查 rules/WORKSPACE.md，仅在相关目录内检查变动，禁止全盘扫描工作区根目录。绝不访问 contexts/life_record/ 及其子目录和文件。
4. **写入记忆**：将针对 {target_date} 的 🔴 🟡 🟢 观测结果直接写入或追加到 `{observations_path}`。**鼓励使用命令行 append**（如 `echo "..." >> OBSERVATIONS.md` 或 `tee -a`），避免对大文件做全文编辑。
5. **范围约束**：**仅执行 L1 Observer 任务**。不要执行 SOP 中提到的 L2 Reflector 任务（即不要修改 `rules/` 下的任何文件，不要进行规则晋升或垃圾回收）。不要访问 contexts/life_record/ 或读取 `.env`、密钥或任何凭证文件。
6. **格式规范**：
   - 日期 Header 必须严格使用 `Date: YYYY-MM-DD` 格式（Date 首字母大写，冒号后空格，日期为 ISO 格式）。
   - 在结果文件中提到任何文件或目录时，**必须使用相对于根目录的完整路径**（例如：`rules/skills/workflow_deep_research_survey.md`），不要只写文件名。
7. **汇报**：完成后，在此回复一个简短的 Walkthrough。
"""

def main():
    import argparse
    parser = argparse.ArgumentParser(description='L1 Observer Agent')
    parser.add_argument('date', nargs='?', default=datetime.now().strftime("%Y-%m-%d"),
                        help='Target date (YYYY-MM-DD)')
    parser.add_argument('--model', default=os.getenv('HEARTBEAT_MODEL', DEFAULT_MODEL),
                        help='Model ID to use, e.g. azs/kimi-k3 (default: HEARTBEAT_MODEL or azs/kimi-k3)')
    parser.add_argument('--no-delete', action='store_true',
                        help='Keep session after completion (default: delete)')
    args = parser.parse_args()

    target_date = args.date
    model_id = args.model
    delete_after = not args.no_delete

    # Idempotency: skip if entry for target_date already exists
    if os.path.exists(OBSERVATIONS_PATH):
        with open(OBSERVATIONS_PATH, "r", encoding="utf-8") as f:
            content = f.read()
        if f"Date: {target_date}" in content:
            print(f"Idempotent skip: entry for {target_date} already exists in OBSERVATIONS.md")
            return

    print(f"Triggering Fully Agentic Observer for date: {target_date} using model: {model_id}...")
    client = OpenCodeClient(model=model_id)

    session_id = client.create_session(f"Heartbeat L1 - Persistence Mode - {target_date}")
    if not session_id:
        return

    prompt = PROMPT_TEMPLATE.format(
        kb_path=KNOWLEDGE_BASE,
        target_date=target_date,
        root_dir=str(ROOT_DIR),
        observations_path=OBSERVATIONS_PATH,
    )
    if not client.send_message(session_id, prompt, model_id=model_id):
        print("Failed to queue the observer prompt; see the error above.")
        return
    print("Waiting for session to complete (sync mode)...")
    client.wait_for_session_complete(session_id)
    reply = client.get_last_assistant_text(session_id)
    if reply:
        print("Observer reply:")
        print(reply)
    else:
        print("No assistant reply found; check the session transcript.")
    # Ephemeral: delete session by default (--no-delete to keep)
    if delete_after:
        if client.delete_session(session_id):
            print(f"Task complete (session {session_id} deleted).")
        else:
            print(f"Task complete (Session: {session_id}).")
    else:
        print(f"Task complete (Session: {session_id}).")

if __name__ == "__main__":
    main()
