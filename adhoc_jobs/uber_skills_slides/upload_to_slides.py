"""Upload a local PPTX file to Google Drive and convert it to Google Slides."""

import json
import os
from pathlib import Path
import requests

TOKEN_PATH = Path(r"C:\Users\BES\.gemini\antigravity\plugin_data\gdocs\token.json")
PPTX_PATH = Path(__file__).parent / "uber_agent_skills_rot_depreciation.pptx"


def get_access_token() -> str:
    data = json.loads(TOKEN_PATH.read_text(encoding="utf-8"))
    tok = data["token"]
    refresh_token = tok.get("refresh_token")
    client_id = data["client_id"]
    client_secret = data["client_secret"]

    if refresh_token:
        resp = requests.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
            timeout=20,
        )
        resp.raise_for_status()
        return resp.json()["access_token"]
    return tok["access_token"]


def upload_pptx_as_slides(pptx_path: Path, title: str) -> dict:
    access_token = get_access_token()
    metadata = {
        "name": title,
        "mimeType": "application/vnd.google-apps.presentation",
    }
    boundary = "===pptx_to_slides_boundary==="
    meta_bytes = json.dumps(metadata, ensure_ascii=False).encode("utf-8")
    pptx_bytes = pptx_path.read_bytes()

    body = (
        f"--{boundary}\r\n"
        f"Content-Type: application/json; charset=UTF-8\r\n\r\n"
    ).encode("utf-8") + meta_bytes + (
        f"\r\n--{boundary}\r\n"
        f"Content-Type: application/vnd.openxmlformats-officedocument.presentationml.presentation\r\n\r\n"
    ).encode("utf-8") + pptx_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")

    resp = requests.post(
        "https://www.googleapis.com/upload/drive/v3/files"
        "?uploadType=multipart&fields=id,name,mimeType,webViewLink",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": f"multipart/related; boundary={boundary}",
        },
        data=body,
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()


if __name__ == "__main__":
    result = upload_pptx_as_slides(
        PPTX_PATH,
        "Uber AI 技能复盘：Markdown 技能也会腐烂与折旧 (2026-11-30)",
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
