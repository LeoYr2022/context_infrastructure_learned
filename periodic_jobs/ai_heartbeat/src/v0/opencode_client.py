"""Minimal OpenCode V2 server client used by the heartbeat scripts.

The scripts were originally written against the V1 server API
(`/session`, `/session/:id/message` with basic auth). OpenCode V2 moved the
API under `/api` and split "send a message" from "wait until the agent stops",
so this client speaks the V2 surface:

- POST   /api/session                              create session
- POST   /api/session/{id}/prompt                  queue a user message
- POST   /api/experimental/session/{id}/wait       block until the agent stops
- GET    /api/session/{id}/message                 read the transcript
- DELETE /api/session/{id}                         delete the session

Auth: the server prints a password at startup, or uses a stable one when
`OPENCODE_SERVER_PASSWORD` is set in its environment. The client sends basic
auth (`OPENCODE_USERNAME:OPENCODE_PASSWORD`) when a password is configured.
"""

import base64
import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

module_dir = Path(__file__).resolve().parent
# periodic_jobs/ai_heartbeat/.env (preferred) then the repo-root .env.
heartbeat_env_path = module_dir.parent.parent / ".env"
root_env_path = module_dir.parents[3] / ".env"
for env_path in (heartbeat_env_path, root_env_path):
    if env_path.exists():
        load_dotenv(env_path, override=False)

DEFAULT_BASE_URL = "http://127.0.0.1:4096"
DEFAULT_MODEL = "azs/kimi-k3"
# Agent runs can take 10-60+ minutes.
MESSAGE_TIMEOUT = int(os.getenv("OPENCODE_MESSAGE_TIMEOUT", "3600"))
WAIT_TIMEOUT = int(os.getenv("OPENCODE_WAIT_TIMEOUT", "7200"))


def parse_model(model):
    """'provider/model' -> (providerID, modelID); 'model' -> (OPENCODE_PROVIDER, model)."""
    if not model:
        return None
    if "/" in model:
        provider_id, model_id = model.split("/", 1)
        return {"providerID": provider_id, "id": model_id}
    provider_id = os.getenv("OPENCODE_PROVIDER")
    if not provider_id:
        raise ValueError(
            f"Model '{model}' has no provider prefix; set OPENCODE_PROVIDER or use 'provider/model'."
        )
    return {"providerID": provider_id, "id": model}


class OpenCodeClient:
    def __init__(self, model=None):
        self.base_url = os.getenv("OPENCODE_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
        self.username = os.getenv("OPENCODE_USERNAME", "opencode")
        self.password = os.getenv("OPENCODE_PASSWORD")
        self.model = parse_model(model or os.getenv("HEARTBEAT_MODEL") or DEFAULT_MODEL)
        if not self.password:
            raise ValueError(
                "OPENCODE_PASSWORD not found. Set it in periodic_jobs/ai_heartbeat/.env "
                "(must match the server's OPENCODE_SERVER_PASSWORD)."
            )

    def _headers(self):
        credentials = f"{self.username}:{self.password}"
        encoded = base64.b64encode(credentials.encode()).decode()
        return {
            "Authorization": f"Basic {encoded}",
            "Content-Type": "application/json",
        }

    def _request(self, method, path, timeout, json=None):
        url = f"{self.base_url}{path}"
        try:
            response = requests.request(method, url, headers=self._headers(), json=json, timeout=timeout)
        except requests.exceptions.RequestException as e:
            print(f"Request failed ({method} {path}): {e}")
            return None
        if response.status_code == 401:
            print(
                "401 Unauthorized: check OPENCODE_PASSWORD matches the server's "
                "OPENCODE_SERVER_PASSWORD (see periodic_jobs/ai_heartbeat/.env)."
            )
            return None
        if response.status_code >= 400:
            print(f"Server returned {response.status_code} for {method} {path}: {response.text[:400]}")
            return None
        if not response.text.strip():
            return {}
        try:
            return response.json()
        except ValueError:
            print(f"Response JSON parse failed for {method} {path}: {response.text[:200]!r}")
            return None

    def create_session(self, title):
        payload = {"title": title}
        if self.model:
            payload["model"] = self.model
        data = self._request("POST", "/api/session", timeout=30, json=payload)
        if not data:
            return None
        return (data.get("data") or {}).get("id")

    def send_message(self, session_id, message, model_id=None):
        """Queue a user message. The model is chosen when the session is created."""
        if model_id:
            wanted = parse_model(model_id)
            if wanted and wanted != self.model:
                switched = self._request(
                    "POST", f"/api/session/{session_id}/model", timeout=30, json=wanted
                )
                if switched is not None:
                    self.model = wanted
        return self._request(
            "POST",
            f"/api/session/{session_id}/prompt",
            timeout=MESSAGE_TIMEOUT,
            json={"text": message},
        )

    def get_session_messages(self, session_id):
        data = self._request("GET", f"/api/session/{session_id}/message", timeout=30)
        if not data:
            return []
        return data.get("data") or []

    def get_last_assistant_text(self, session_id):
        """Concatenate the text parts of the newest assistant message."""
        for message in self.get_session_messages(session_id):
            if message.get("type") != "assistant":
                continue
            parts = [
                part.get("text", "")
                for part in message.get("content") or []
                if part.get("type") == "text"
            ]
            return "\n".join(p for p in parts if p).strip()
        return ""

    def get_session_info(self, session_id):
        data = self._request("GET", f"/api/session/{session_id}", timeout=30)
        if not data:
            return None
        return data.get("data")

    def wait_for_session_complete(self, session_id, poll_interval=15, max_wait=None):
        """Block until the agent stops. Falls back to polling if the wait route is unavailable."""
        max_wait = max_wait or WAIT_TIMEOUT
        url = f"{self.base_url}/api/experimental/session/{session_id}/wait"
        try:
            response = requests.post(url, headers=self._headers(), timeout=max_wait)
            if response.status_code in (204, 200):
                return True
            if response.status_code != 404:
                print(f"wait endpoint returned {response.status_code}; falling back to polling")
        except requests.exceptions.RequestException as e:
            print(f"wait endpoint failed ({e}); falling back to polling")

        started = time.time()
        while (time.time() - started) < max_wait:
            info = self.get_session_info(session_id)
            if not info:
                time.sleep(poll_interval)
                continue
            if info.get("outcome"):
                return True
            busy = (info.get("time") or {}).get("busy")
            if not busy:
                return True
            elapsed = int(time.time() - started)
            print(f"  ... session still running ({elapsed}s elapsed)")
            time.sleep(poll_interval)
        print(f"wait_for_session_complete: max_wait {max_wait}s exceeded")
        return False

    def delete_session(self, session_id):
        result = self._request("DELETE", f"/api/session/{session_id}", timeout=30)
        return result is not None
