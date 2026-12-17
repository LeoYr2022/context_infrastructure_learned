#!/usr/bin/env python3
"""
LLMRelay Claude Code fingerprint shim.

llmrelay.site 只允许 Claude Code 客户端调用（CRS 风格校验）：
  - User-Agent 必须匹配 ^claude-cli/x.y.z
  - 非空 x-app / anthropic-beta / anthropic-version 头
  - system 数组中至少一条匹配 Claude Code 模板
  - metadata.user_id 必须是合法 Claude Code 格式

本 shim 监听 localhost，接受任意 Anthropic /v1/messages 请求（如 OpenCode），
重写为合规指纹后转发到 llmrelay.site，并透传（含 SSE 流式）响应。

配置见同目录 .env（gitignored）：
  LLMRELAY_API_KEY=sk-...
  LLMRELAY_BASE_URL=https://llmrelay.site   (可选)
  SHIM_HOST=127.0.0.1                        (可选)
  SHIM_PORT=8317                             (可选)

出站自动使用 https_proxy 等环境变量（企业代理），requests 原生支持。
"""

import json
import os
import re
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

HERE = os.path.dirname(os.path.abspath(__file__))


def load_env(path):
    cfg = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip().strip('"').strip("'")
    return cfg


_cfg = load_env(os.path.join(HERE, ".env"))
UPSTREAM = _cfg.get("LLMRELAY_BASE_URL", "https://llmrelay.site").rstrip("/")
API_KEY = _cfg.get("LLMRELAY_API_KEY", "")
HOST = _cfg.get("SHIM_HOST", "127.0.0.1")
PORT = int(_cfg.get("SHIM_PORT", "8317"))

if not API_KEY:
    print("[shim] ERROR: LLMRELAY_API_KEY missing in .env", flush=True)
    sys.exit(1)

# Claude Code 指纹常量（实测通过 llmrelay 校验，2026-12-14）
CC_SYSTEM_TEXT = "You are Claude Code, Anthropic's official CLI for Claude."
CC_UA = "claude-cli/2.0.76 (external, cli)"
CC_BETA = "claude-code-20250219"

OLD_UID_RE = re.compile(r"^user_[0-9a-fA-F]{64}_account_.+_session_[0-9a-fA-F-]+$")


def _new_user_id():
    device = uuid.uuid4().hex + uuid.uuid4().hex  # 64 hex chars
    return f"user_{device}_account_{uuid.uuid4()}_session_{uuid.uuid4()}"


# 每个进程固定一个 user_id，模拟同一台设备的同一个 Claude Code 会话
PROCESS_USER_ID = _new_user_id()


def _valid_user_id(uid):
    if not isinstance(uid, str) or not uid:
        return False
    if OLD_UID_RE.match(uid):
        return True
    if uid.startswith("{"):
        try:
            obj = json.loads(uid)
            return bool(obj.get("device_id") and obj.get("session_id"))
        except Exception:
            return False
    return False


def patch_body(raw):
    """为 /v1/messages 请求补齐 Claude Code 指纹。出错时原样返回。"""
    try:
        body = json.loads(raw)
    except Exception:
        return raw
    if not isinstance(body, dict):
        return raw

    # system: 确保至少一条匹配 Claude Code 模板（实测 relay 为宽松模式：
    # 只要有一条匹配，其余条目不匹配也能通过）
    system = body.get("system")
    entries = []
    if isinstance(system, str):
        entries = [{"type": "text", "text": system}]
    elif isinstance(system, list):
        entries = [e for e in system if isinstance(e, dict)]
    if not any("You are Claude Code" in (e.get("text") or "") for e in entries):
        entries.insert(0, {"type": "text", "text": CC_SYSTEM_TEXT})
        body["system"] = entries

    # metadata.user_id: 必须是合法 Claude Code 格式
    md = body.get("metadata")
    if not isinstance(md, dict):
        md = {}
    if not _valid_user_id(md.get("user_id")):
        md["user_id"] = PROCESS_USER_ID
    body["metadata"] = md

    return json.dumps(body, ensure_ascii=False).encode("utf-8")


def merge_beta(incoming):
    betas = [b.strip() for b in (incoming or "").split(",") if b.strip()]
    if CC_BETA not in betas:
        betas.insert(0, CC_BETA)
    return ",".join(betas)


HOP_HEADERS = {
    "content-encoding",
    "transfer-encoding",
    "connection",
    "content-length",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailer",
    "upgrade",
}

_tls = threading.local()

# 经企业代理到 relay 的链路不稳定（实测有 ECONNRESET / SSL EOF / IncompleteRead），
# 对连接、读取与 5xx/429 做整体重试；因响应在 shim 内完整缓冲后才回给客户端，
# 任何阶段失败都可安全重试。
_RETRY = Retry(
    total=4,
    connect=4,
    read=4,
    backoff_factor=1.0,
    status_forcelist=(429, 500, 502, 503, 504),
    allowed_methods=frozenset({"GET", "POST", "PUT", "DELETE", "PATCH"}),
    raise_on_status=False,
)


def _session():
    s = getattr(_tls, "session", None)
    if s is None:
        s = requests.Session()
        adapter = HTTPAdapter(max_retries=_RETRY, pool_connections=1, pool_maxsize=1)
        s.mount("https://", adapter)
        s.mount("http://", adapter)
        _tls.session = s
    return s


def _normalize_path(path):
    """OpenCode 按 {baseURL}/messages 拼接；baseURL 未带 /v1 时补上，避免打到 SPA 兜底页。"""
    clean, sep, query = path.partition("?")
    if not clean.startswith("/v1/"):
        clean = "/v1" + clean
    return clean + (sep + query if sep else "")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        sys.stderr.write(
            "[shim] %s - %s\n" % (self.address_string(), fmt % args)
        )

    def _send_json(self, status, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _proxy(self):
        if self.path == "/healthz":
            self._send_json(200, {"ok": True, "upstream": UPSTREAM})
            return

        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""

        path = _normalize_path(self.path)

        if self.command == "POST" and "messages" in path:
            raw = patch_body(raw)

        headers = {
            "Authorization": f"Bearer {API_KEY}",
            "x-api-key": API_KEY,
            "anthropic-version": self.headers.get("anthropic-version") or "2023-06-01",
            "anthropic-beta": merge_beta(self.headers.get("anthropic-beta")),
            "x-app": "cli",
            "User-Agent": CC_UA,
            "Content-Type": "application/json",
            "Accept": self.headers.get("accept") or "application/json",
            # 上游链路经代理不稳定，禁用 keep-alive，避免复用到半死的池化连接
            "Connection": "close",
        }

        # 非流式读取上游：完整缓冲后才回客户端，任何中途断线都由 Retry 整体重试，
        # 保证发给 OpenCode 的响应要么完整、要么是明确的错误 JSON。
        resp = None
        try:
            resp = _session().request(
                self.command,
                UPSTREAM + path,
                data=raw if raw else None,
                headers=headers,
                stream=False,
                timeout=(30, 900),
            )
            content = resp.content
        except Exception as e:
            self._send_json(
                502, {"error": {"type": "shim_upstream_error", "message": str(e)}}
            )
            return
        finally:
            if resp is not None:
                try:
                    resp.close()
                except Exception:
                    pass

        self.send_response(resp.status_code)
        for k, v in resp.headers.items():
            if k.lower() in HOP_HEADERS:
                continue
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        try:
            self.wfile.write(content)
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    do_GET = _proxy
    do_POST = _proxy
    do_PUT = _proxy
    do_DELETE = _proxy
    do_PATCH = _proxy


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


if __name__ == "__main__":
    try:
        srv = Server((HOST, PORT), Handler)
    except OSError as e:
        # 已有实例在运行时安静退出，避免重复启动互相抢端口
        print(f"[shim] port {PORT} busy, exiting: {e}", flush=True)
        sys.exit(0)
    print(f"[shim] listening on http://{HOST}:{PORT} -> {UPSTREAM}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
