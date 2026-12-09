"""Upload a local .pptx file to Google Drive and convert it to Google Slides."""

import json
import uuid
import urllib.request
import urllib.error
from pathlib import Path


def get_access_token(token_path: Path) -> str:
    data = json.loads(token_path.read_text(encoding="utf-8"))
    tok = data.get("token")
    if isinstance(tok, dict):
        return tok["access_token"]
    if isinstance(tok, str):
        return tok
    raise ValueError("Unexpected token format in token.json")


def upload_pptx_as_slides(pptx_path: Path, title: str, access_token: str) -> dict:
    boundary = f"----WebKitFormBoundary{uuid.uuid4().hex}"
    metadata = json.dumps({
        "name": title,
        "mimeType": "application/vnd.google-apps.presentation",
    }).encode("utf-8")

    pptx_bytes = pptx_path.read_bytes()

    parts = [
        f"--{boundary}\r\n"
        f"Content-Type: application/json; charset=UTF-8\r\n\r\n".encode("utf-8"),
        metadata,
        f"\r\n--{boundary}\r\n"
        f"Content-Type: application/vnd.openxmlformats-officedocument.presentationml.presentation\r\n\r\n".encode("utf-8"),
        pptx_bytes,
        f"\r\n--{boundary}--\r\n".encode("utf-8"),
    ]
    body = b"".join(parts)

    url = "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id,name,mimeType,webViewLink"
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": f"multipart/related; boundary={boundary}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Drive API error {e.code}: {err_body}") from e


if __name__ == "__main__":
    token_file = Path(r"C:\Users\BES\.gemini\antigravity\plugin_data\gdocs\token.json")
    pptx_file = Path(r"D:\context-infrastructure\adhoc_jobs\office_next_factory_deck\office_next_factory_deck.pptx")
    token = get_access_token(token_file)
    result = upload_pptx_as_slides(
        pptx_file,
        "写字楼是下一个工厂：文章分析与小结",
        token,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
