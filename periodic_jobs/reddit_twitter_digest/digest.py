#!/usr/bin/env python3
"""Reddit-to-Twitter digest CLI using Arctic Shift and Typefully v2."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import datetime as dt
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import requests

JOB_DIR = Path(__file__).resolve().parent
REPO_ROOT = JOB_DIR.parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import typefully_post  # noqa: E402

DEFAULT_CONFIG_PATH = JOB_DIR / "config.json"
DEFAULT_DB_PATH = JOB_DIR / "state.db"
DEFAULT_RUNS_DIR = JOB_DIR / "runs"

ARCTIC_POSTS_URL = "https://arctic-shift.photon-reddit.com/api/posts/search"
ARCTIC_COMMENTS_URL = "https://arctic-shift.photon-reddit.com/api/comments/search"
USER_AGENT = "reddit-daily-digest/1.0"

REQUEST_TIMEOUT_SEC = 30
SUBREDDIT_DELAY_SEC = 2.0
COMMENT_DELAY_SEC = 1.5
RETRY_BACKOFFS_SEC = (3, 6, 12)
RETRYABLE_STATUS_CODES = {422, 429, 500, 502, 503, 504}
DEFAULT_MIN_BODY_WEIGHT = 20
DEFAULT_MONTHLY_LIMIT = 9
DEFAULT_MAX_DRAFT_AGE_HOURS = 48

BLOCKED_CONTENT_RE = re.compile(
    r"(?i)(?:"
    r"\bfuck\w*\b|\bshit\w*\b|\bcunt\b|\bslut\w*\b|\bwhore\w*\b|\brape\w*\b|"
    r"\bporn\w*\b|\bmasturbat\w*\b|\bblowjob\w*\b|\bpussy\b|\bdick\b|\bcock\b|\bhorny\b|"
    r"\bsuicid\w*\b|\bfound\s+dead\b|\bmurder\w*\b|\bassassinat\w*\b|\bmass\s+shooting\b"
    r")"
)
BARE_DOMAIN_RE = re.compile(
    r"(?i)(?<![/\w@])\b[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\."
    r"(?:com|org|net|io|ai|co|me|gg|tv|dev|app|xyz|edu|gov|it|ly)\b"
)
ATTRIBUTION_LINE_RE = re.compile(r"(?i)^via\s+reddit\s+r/[a-z0-9_]+$")


class NoSuitableCandidateError(Exception):
    """Raised when the LLM safety/quality gate intentionally returns SKIP."""


def configure_stdio() -> None:
    """Ensure UTF-8 output on Windows consoles without raising encoding errors."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def utc_now_iso() -> str:
    return utc_now().isoformat()


def local_now(timezone_name: str = "America/Los_Angeles") -> dt.datetime:
    try:
        tz = ZoneInfo(timezone_name)
        return dt.datetime.now(tz)
    except Exception:
        return dt.datetime.now().astimezone()


def today_str(timezone_name: str = "America/Los_Angeles") -> str:
    return local_now(timezone_name).strftime("%Y-%m-%d")


def create_run_dir(runs_dir: Path, timezone_name: str = "America/Los_Angeles") -> Path:
    """Create a unique, non-destructive run directory: runs/<YYYY-MM-DD>_<HHMMSS>."""
    stamp = local_now(timezone_name).strftime("%Y-%m-%d_%H%M%S")
    candidate = runs_dir / stamp
    suffix = 1
    while candidate.exists():
        candidate = runs_dir / f"{stamp}_{suffix}"
        suffix += 1
    candidate.mkdir(parents=True, exist_ok=True)
    return candidate


def find_latest_run_file(runs_dir: Path, filename: str) -> Path:
    """Find the most recently modified run directory containing filename."""
    if not runs_dir.exists():
        raise FileNotFoundError(f"Runs directory does not exist: {runs_dir}")
    matches = [
        p / filename
        for p in runs_dir.iterdir()
        if p.is_dir() and (p / filename).is_file()
    ]
    if not matches:
        raise FileNotFoundError(f"No '{filename}' found under {runs_dir}")
    matches.sort(key=lambda p: (p.stat().st_mtime, p.parent.name), reverse=True)
    return matches[0]


def load_config(config_path: Path = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    with config_path.open("r", encoding="utf-8") as f:
        return json.load(f)


@contextmanager
def _db_conn(db_path: Path):
    conn = sqlite3.connect(db_path)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Path = DEFAULT_DB_PATH) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with _db_conn(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS published_posts (
                post_id TEXT PRIMARY KEY,
                subreddit TEXT NOT NULL,
                title TEXT NOT NULL,
                reddit_url TEXT NOT NULL,
                tweet_text TEXT NOT NULL,
                typefully_draft_id TEXT,
                publish_mode TEXT NOT NULL,
                status TEXT NOT NULL,
                x_published_url TEXT,
                created_at_utc TEXT NOT NULL
            )
            """
        )


def get_published_ids(db_path: Path = DEFAULT_DB_PATH) -> set[str]:
    init_db(db_path)
    with _db_conn(db_path) as conn:
        rows = conn.execute("SELECT post_id FROM published_posts").fetchall()
    return {row[0] for row in rows}


def get_publication(db_path: Path, post_id: str) -> dict[str, Any] | None:
    init_db(db_path)
    with _db_conn(db_path) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM published_posts WHERE post_id = ?", (post_id,)
        ).fetchone()
    return dict(row) if row else None


def count_monthly_publishes(
    db_path: Path = DEFAULT_DB_PATH,
    year_month: str | None = None,
) -> int:
    """Count published/scheduled/publishing posts in a UTC YYYY-MM calendar month."""
    init_db(db_path)
    ym = year_month or utc_now().strftime("%Y-%m")
    with _db_conn(db_path) as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) FROM published_posts
            WHERE substr(created_at_utc, 1, 7) = ?
              AND (
                  publish_mode IN ('now', 'next-free-slot')
                  OR status IN ('published', 'scheduled', 'publishing')
              )
            """,
            (ym,),
        ).fetchone()
    return int(row[0]) if row else 0


def record_publication(db_path: Path, record: dict[str, Any]) -> None:
    init_db(db_path)
    with _db_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO published_posts (
                post_id, subreddit, title, reddit_url, tweet_text,
                typefully_draft_id, publish_mode, status, x_published_url, created_at_utc
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(post_id) DO UPDATE SET
                subreddit = excluded.subreddit,
                title = excluded.title,
                reddit_url = excluded.reddit_url,
                tweet_text = excluded.tweet_text,
                typefully_draft_id = excluded.typefully_draft_id,
                publish_mode = excluded.publish_mode,
                status = excluded.status,
                x_published_url = excluded.x_published_url,
                created_at_utc = COALESCE(published_posts.created_at_utc, excluded.created_at_utc)
            """,
            (
                record["post_id"],
                record["subreddit"],
                record["title"],
                record["reddit_url"],
                record["tweet_text"],
                record.get("typefully_draft_id"),
                record["publish_mode"],
                record["status"],
                record.get("x_published_url"),
                record.get("created_at_utc") or utc_now_iso(),
            ),
        )


def list_history(db_path: Path = DEFAULT_DB_PATH, limit: int = 20) -> list[dict[str, Any]]:
    init_db(db_path)
    with _db_conn(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM published_posts ORDER BY created_at_utc DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def request_json_with_retry(
    url: str,
    *,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = REQUEST_TIMEOUT_SEC,
    sleep_fn: Any = time.sleep,
) -> dict[str, Any]:
    req_headers = {"User-Agent": USER_AGENT}
    if headers:
        req_headers.update(headers)

    attempts = len(RETRY_BACKOFFS_SEC) + 1
    for attempt in range(attempts):
        try:
            resp = requests.get(url, params=params, headers=req_headers, timeout=timeout)
            if resp.status_code in RETRYABLE_STATUS_CODES:
                if attempt < len(RETRY_BACKOFFS_SEC):
                    sleep_fn(RETRY_BACKOFFS_SEC[attempt])
                    continue
                resp.raise_for_status()
            resp.raise_for_status()
            return resp.json()
        except requests.HTTPError:
            # Non-retryable 4xx (400, 401, 403, 404) or exhausted retryable HTTP error.
            raise
        except requests.RequestException:
            if attempt < len(RETRY_BACKOFFS_SEC):
                sleep_fn(RETRY_BACKOFFS_SEC[attempt])
                continue
            raise

    raise RuntimeError("Unreachable retry state")


def build_canonical_reddit_url(post: dict[str, Any]) -> str:
    permalink = (post.get("permalink") or "").strip()
    if permalink:
        if not permalink.startswith("/"):
            permalink = "/" + permalink
        permalink = permalink.split("?", 1)[0]
        return f"https://www.reddit.com{permalink}"
    sub = post.get("subreddit") or "all"
    post_id = post.get("id") or ""
    return f"https://www.reddit.com/r/{sub}/comments/{post_id}/"


def is_external_link(post: dict[str, Any]) -> bool:
    if post.get("is_self") is True:
        return False
    url = (post.get("url") or "").strip()
    if not url:
        return False
    return "reddit.com" not in url and "redd.it" not in url


def compute_rank_score(post: dict[str, Any]) -> float:
    score = int(post.get("score") or 0)
    num_comments = int(post.get("num_comments") or 0)
    selftext = (post.get("selftext") or "").strip()
    return float(
        score
        + 2 * num_comments
        + (15 if len(selftext) >= 200 else 0)
        + (10 if is_external_link(post) else 0)
    )


def has_blocked_content(title: str, selftext: str) -> bool:
    return bool(BLOCKED_CONTENT_RE.search(f"{title}\n{selftext}"))


def filter_and_rank_posts(
    posts: list[dict[str, Any]],
    *,
    published_ids: set[str],
    min_score: int = 1,
    subreddit_min_scores: dict[str, int] | None = None,
) -> list[dict[str, Any]]:
    sub_floors = {k.lower(): int(v) for k, v in (subreddit_min_scores or {}).items()}
    qualified: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for raw in posts:
        post_id = str(raw.get("id") or "").strip()
        if not post_id or post_id in published_ids or post_id in seen_ids:
            continue
        seen_ids.add(post_id)

        if raw.get("stickied") or raw.get("over_18"):
            continue
        author = str(raw.get("author") or "").strip()
        selftext = str(raw.get("selftext") or "").strip()
        title = str(raw.get("title") or "").strip()
        if not title or author == "[deleted]" or selftext in {"[removed]", "[deleted]"}:
            continue
        if has_blocked_content(title, selftext):
            continue

        sub_key = str(raw.get("subreddit") or "").lower()
        floor = sub_floors.get(sub_key, min_score)
        if int(raw.get("score") or 0) < floor:
            continue

        qualified.append(raw)

    ranked = sorted(
        qualified,
        key=lambda p: (compute_rank_score(p), int(p.get("score") or 0)),
        reverse=True,
    )

    first_per_sub: list[dict[str, Any]] = []
    rest: list[dict[str, Any]] = []
    seen_subs: set[str] = set()
    for p in ranked:
        sub_key = str(p.get("subreddit") or "").lower()
        if sub_key and sub_key not in seen_subs:
            seen_subs.add(sub_key)
            first_per_sub.append(p)
        else:
            rest.append(p)
    interleaved = first_per_sub + rest

    result: list[dict[str, Any]] = []
    for p in interleaved:
        result.append(
            {
                "post_id": str(p.get("id")),
                "subreddit": str(p.get("subreddit") or ""),
                "title": str(p.get("title") or "").strip(),
                "author": str(p.get("author") or ""),
                "score": int(p.get("score") or 0),
                "num_comments": int(p.get("num_comments") or 0),
                "created_utc": float(p.get("created_utc") or 0.0),
                "selftext": str(p.get("selftext") or "").strip(),
                "url": str(p.get("url") or "").strip(),
                "reddit_url": build_canonical_reddit_url(p),
                "rank_score": compute_rank_score(p),
                "top_comments": [],
            }
        )
    return result


def fetch_comments_for_post(
    post_id: str,
    *,
    limit: int = 5,
    sleep_fn: Any = time.sleep,
) -> list[dict[str, Any]]:
    for query_id in (f"t3_{post_id}", post_id):
        payload = request_json_with_retry(
            ARCTIC_COMMENTS_URL,
            params={"link_id": query_id, "limit": limit},
            sleep_fn=sleep_fn,
        )
        rows = payload.get("data") or []
        if rows:
            comments: list[dict[str, Any]] = []
            for item in rows:
                body = str(item.get("body") or "").strip()
                author = str(item.get("author") or "").strip()
                if not body or body in {"[removed]", "[deleted]"} or author == "[deleted]":
                    continue
                comments.append(
                    {
                        "author": author,
                        "score": int(item.get("score") or 0),
                        "body": body,
                    }
                )
            comments.sort(key=lambda c: c["score"], reverse=True)
            return comments[:limit]
    return []


def fetch_candidates(
    config: dict[str, Any],
    *,
    db_path: Path = DEFAULT_DB_PATH,
    runs_dir: Path = DEFAULT_RUNS_DIR,
    now_ts: int | None = None,
    sleep_fn: Any = time.sleep,
) -> dict[str, Any]:
    now = int(now_ts if now_ts is not None else time.time())
    window_start_h = int(config.get("window_hours_start", 72))
    window_end_h = int(config.get("window_hours_end", 6))
    after_ts = now - window_start_h * 3600
    before_ts = now - window_end_h * 3600
    limit_per_sub = int(config.get("limit_per_subreddit", 20))
    subreddits = list(config.get("subreddits") or [])

    all_posts: list[dict[str, Any]] = []
    sub_stats: dict[str, int] = {}

    for idx, sub in enumerate(subreddits):
        if idx > 0:
            sleep_fn(SUBREDDIT_DELAY_SEC)
        print(f"Fetching r/{sub}...", flush=True)
        try:
            payload = request_json_with_retry(
                ARCTIC_POSTS_URL,
                params={
                    "subreddit": sub,
                    "after": after_ts,
                    "before": before_ts,
                    "limit": limit_per_sub,
                },
                sleep_fn=sleep_fn,
            )
            rows = payload.get("data") or []
            if not rows:
                # Wider fallback window (96h..2h) when primary window returns nothing.
                sleep_fn(SUBREDDIT_DELAY_SEC)
                wider_after = now - max(window_start_h + 24, 96) * 3600
                wider_before = now - 2 * 3600
                fallback_payload = request_json_with_retry(
                    ARCTIC_POSTS_URL,
                    params={
                        "subreddit": sub,
                        "after": wider_after,
                        "before": wider_before,
                        "limit": limit_per_sub,
                    },
                    sleep_fn=sleep_fn,
                )
                rows = fallback_payload.get("data") or []
            sub_stats[sub] = len(rows)
            all_posts.extend(rows)
        except Exception as exc:
            print(f"Warning: r/{sub} fetch failed ({exc})", file=sys.stderr, flush=True)
            sub_stats[sub] = 0

    published_ids = get_published_ids(db_path)
    ranked = filter_and_rank_posts(
        all_posts,
        published_ids=published_ids,
        min_score=int(config.get("min_score", 1)),
        subreddit_min_scores=config.get("subreddit_min_scores"),
    )

    top_n = int(config.get("top_candidates_for_comments", 4))
    comments_limit = int(config.get("comments_per_post", 5))
    for idx, cand in enumerate(ranked[:top_n]):
        if idx > 0:
            sleep_fn(COMMENT_DELAY_SEC)
        print(f"Fetching comments for [{cand['post_id']}] r/{cand['subreddit']}...", flush=True)
        try:
            cand["top_comments"] = fetch_comments_for_post(
                cand["post_id"],
                limit=comments_limit,
                sleep_fn=sleep_fn,
            )
        except Exception:
            cand["top_comments"] = []

    tz_name = str(config.get("timezone", "America/Los_Angeles"))
    run_dir = create_run_dir(runs_dir, tz_name)

    output = {
        "fetched_at_utc": utc_now_iso(),
        "run_date": today_str(tz_name),
        "run_dir": str(run_dir),
        "subreddit_raw_counts": sub_stats,
        "candidate_count": len(ranked),
        "candidates": ranked[: max(top_n, 15)],
    }
    candidates_path = run_dir / "candidates.json"
    candidates_path.write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    output["candidates_path"] = str(candidates_path)
    return output


def _strip_json_fences(raw: str) -> str:
    text = raw.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fence_match:
        return fence_match.group(1)
    brace_match = re.search(r"\{.*\}", text, re.DOTALL)
    if brace_match:
        return brace_match.group(0)
    return text


def _build_curation_prompt(
    candidates: list[dict[str, Any]],
    max_body_weight: int,
    *,
    max_candidates: int = 4,
    language: str = "zh",
) -> str:
    compact: list[dict[str, Any]] = []
    for c in candidates[:max_candidates]:
        compact.append(
            {
                "post_id": c["post_id"],
                "subreddit": c["subreddit"],
                "title": c["title"],
                "score": c["score"],
                "num_comments": c["num_comments"],
                "selftext": (c.get("selftext") or "")[:1200],
                "external_url": c.get("url") if c.get("url") != c.get("reddit_url") else "",
                "top_comments": [
                    {"score": cm["score"], "body": cm["body"][:180]}
                    for cm in (c.get("top_comments") or [])[:3]
                ],
            }
        )

    lang_label = "中文" if language.lower().startswith("zh") else language
    candidates_json = json.dumps(compact, ensure_ascii=False, indent=2)
    return (
        f"你是多元内容社区编辑，负责从书评/阅读（books）、笑话（Jokes）、幽默脑洞（Showerthoughts）和少量科技（LocalLLaMA）帖子中，"
        f"挑选 1 个安全、有品位、值得分享到个人公开 Twitter 账号的帖子，并写一条{lang_label}推文。\n"
        "安全与选材红线（必须严格遵守）：\n"
        "1. 严禁选择包含粗口脏话、性暗示/低俗笑话、未经证实的死亡/自杀/暴力新闻、政治骂战、阴谋论或仇恨歧视的帖子。\n"
        "2. 如果所有候选都不安全、无聊或缺乏实质内容，必须放弃发布，直接输出：\n"
        '   {"post_id": "SKIP", "reason": "说明跳过原因", "tweet_body": ""}\n'
        "3. 从安全且优质的候选里挑最有趣或最有洞察的一篇，不要偏向科技帖。\n"
        "4. 按题材匹配写法：\n"
        "   - 书评/阅读：提炼核心观点或有意思的读后感 + 一句简评；\n"
        "   - 笑话/幽默/脑洞：用自然地道的中文保留包袱和笑点（必要时保留关键英文双关词），不要把笑话解释死；\n"
        "   - 科技：提炼核心事实 + 一句克制判断。\n"
        "5. 严禁出现“重磅”“震惊”“值得注意的是”“让我们看看”等 AI 套话，禁止使用“——”破折号。\n"
        "6. 所有事实、结论与原话必须严格基于原帖或评论原文，禁止臆测原帖未提及的细节。\n"
        f"7. tweet_body 不要包含任何 http/https 链接或裸域名网址（署名会自动附在末尾），且严格控制在 105 个汉字以内（对应 X 加权字符 <= {max_body_weight}）。\n"
        "8. post_id 必须严格等于下方候选中的某个 post_id（或 SKIP）。只输出严格合法的 JSON：\n"
        '{"post_id": "...", "reason": "...", "tweet_body": "..."}\n\n'
        f"候选帖子：\n{candidates_json}"
    )


def _call_agy(prompt: str, model: str | None = None, *, sleep_fn: Any = time.sleep) -> str:
    agy_bin = shutil.which("agy")
    if not agy_bin:
        raise RuntimeError("agy CLI not found in PATH")
    cmd = [agy_bin, "-p", prompt, "--print-timeout", "90s", "--disable-slash-commands"]
    if model:
        cmd.extend(["--model", model])

    last_err: Exception | None = None
    for attempt in range(2):
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=110,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip()
            last_err = RuntimeError(
                f"agy failed (exit {proc.returncode}): {proc.stderr.strip() or proc.stdout.strip()}"
            )
        except subprocess.TimeoutExpired as exc:
            last_err = RuntimeError(f"agy timed out after {exc.timeout}s")
        if attempt == 0:
            sleep_fn(5)
    assert last_err is not None
    raise last_err


def _call_openai(prompt: str, model: str = "gpt-4o-mini") -> str:
    base_url = (os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
    api_key = os.getenv("OPENAI_API_KEY") or os.getenv("LLM_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY or LLM_API_KEY is required for --backend openai")
    resp = requests.post(
        f"{base_url}/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.4,
        },
        timeout=60,
    )
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"].strip()


def _extract_body_without_footer(tweet_text: str) -> str:
    lines = [ln.strip() for ln in tweet_text.strip().splitlines()]
    while lines and (
        not lines[-1]
        or ATTRIBUTION_LINE_RE.match(lines[-1])
        or typefully_post.URL_RE.fullmatch(lines[-1])
    ):
        lines.pop()
    return "\n".join(lines).strip()


def validate_tweet_body(
    tweet_body: str,
    *,
    min_body_weighted_chars: int = DEFAULT_MIN_BODY_WEIGHT,
    disallow_urls: bool = True,
) -> tuple[bool, list[str]]:
    errors: list[str] = []
    body = tweet_body.strip()
    if not body:
        errors.append("Tweet body is empty.")
        return (False, errors)
    body_weight = typefully_post.weighted_tweet_length(body)
    if body_weight < min_body_weighted_chars:
        errors.append(
            f"Tweet body is too short ({body_weight} < {min_body_weighted_chars} weighted chars)."
        )
    if disallow_urls and (typefully_post.URL_RE.search(body) or BARE_DOMAIN_RE.search(body)):
        errors.append("Tweet body contains a URL or bare domain.")
    return (len(errors) == 0, errors)


def validate_tweet_text(
    tweet_text: str,
    *,
    max_weighted_chars: int = typefully_post.MAX_WEIGHTED_TWEET_LENGTH,
    min_body_weighted_chars: int = DEFAULT_MIN_BODY_WEIGHT,
    require_reddit_url: bool = False,
    disallow_urls: bool = False,
) -> tuple[bool, int, list[str]]:
    errors: list[str] = []
    text = tweet_text.strip()
    if not text:
        errors.append("Tweet text is empty.")
        return (False, 0, errors)

    body_only = _extract_body_without_footer(text)
    if not body_only:
        errors.append("Tweet body is empty (only attribution/URL present).")
    else:
        body_weight = typefully_post.weighted_tweet_length(body_only)
        if body_weight < min_body_weighted_chars:
            errors.append(
                f"Tweet body is too short ({body_weight} < {min_body_weighted_chars} weighted chars)."
            )

    weight = typefully_post.weighted_tweet_length(text)
    if weight > max_weighted_chars:
        errors.append(f"Tweet exceeds X weighted limit ({weight}/{max_weighted_chars}).")
    if require_reddit_url and "https://www.reddit.com/" not in text:
        errors.append("Tweet does not contain canonical https://www.reddit.com/ URL.")
    if disallow_urls:
        if typefully_post.URL_RE.search(text):
            errors.append("Tweet contains a URL, which is blocked for Typefully X publishing.")
        elif BARE_DOMAIN_RE.search(text):
            errors.append("Tweet contains a bare domain that X may auto-link.")
    return (len(errors) == 0, weight, errors)


def create_draft_from_candidates(
    candidates_path: Path,
    *,
    backend: str = "agy",
    model: str | None = None,
    tweet_file: Path | None = None,
    post_id: str | None = None,
    max_weighted_chars: int = typefully_post.MAX_WEIGHTED_TWEET_LENGTH,
    min_body_weighted_chars: int = DEFAULT_MIN_BODY_WEIGHT,
    include_url_in_tweet: bool = False,
    max_candidates: int = 4,
    language: str = "zh",
) -> dict[str, Any]:
    data = json.loads(candidates_path.read_text(encoding="utf-8"))
    candidates: list[dict[str, Any]] = data.get("candidates") or []
    if not candidates:
        raise NoSuitableCandidateError(f"No candidates found in {candidates_path}")

    by_id = {c["post_id"]: c for c in candidates}

    if backend == "file":
        if not tweet_file:
            raise ValueError("--tweet-file is required when --backend file")
        tweet_text = tweet_file.read_text(encoding="utf-8").strip()
        if post_id:
            if post_id not in by_id:
                raise ValueError(f"Unknown --post-id '{post_id}' (valid: {list(by_id.keys())})")
            chosen = by_id[post_id]
        else:
            chosen = None
            for c in candidates:
                if c["post_id"] in tweet_text or c["reddit_url"] in tweet_text:
                    chosen = c
                    break
            if not chosen:
                chosen = candidates[0]
        reason = "Loaded from local tweet file."
    else:
        reserve = (1 + typefully_post.TRANSFORMED_URL_LENGTH) if include_url_in_tweet else 28
        max_body_weight = max_weighted_chars - reserve
        prompt = _build_curation_prompt(
            candidates,
            max_body_weight=max_body_weight,
            max_candidates=max_candidates,
            language=language,
        )
        caller = _call_agy if backend == "agy" else (lambda p, m=model: _call_openai(p, m or "gpt-4o-mini"))
        raw_reply = caller(prompt, model)
        parsed = json.loads(_strip_json_fences(raw_reply))

        chosen_id = str(parsed.get("post_id") or "").strip()
        reason = str(parsed.get("reason") or "").strip()
        if chosen_id.upper() == "SKIP":
            raise NoSuitableCandidateError(reason or "LLM skipped all candidates for safety/quality.")
        if chosen_id not in by_id:
            raise ValueError(
                f"LLM returned unknown post_id '{chosen_id}' (expected one of {list(by_id.keys())[:max_candidates]})"
            )
        chosen = by_id[chosen_id]
        tweet_body = str(parsed.get("tweet_body") or "").strip()
        body_ok, body_errs = validate_tweet_body(
            tweet_body,
            min_body_weighted_chars=min_body_weighted_chars,
            disallow_urls=not include_url_in_tweet,
        )
        if not body_ok:
            raise ValueError("Invalid tweet_body from LLM: " + "; ".join(body_errs))

        if include_url_in_tweet:
            tweet_text = f"{tweet_body}\n{chosen['reddit_url']}"
        else:
            tweet_text = f"{tweet_body}\n\nvia Reddit r/{chosen['subreddit']}"

        ok, weight, _ = validate_tweet_text(
            tweet_text,
            max_weighted_chars=max_weighted_chars,
            min_body_weighted_chars=min_body_weighted_chars,
            require_reddit_url=include_url_in_tweet,
            disallow_urls=not include_url_in_tweet,
        )
        if not ok and weight > max_weighted_chars:
            tighten_prompt = (
                f"下面这条中文推文正文加权长度超标（当前 {weight}/{max_weighted_chars}）。"
                f"请删减冗余修饰，把 tweet_body 压缩到不超过 {int((max_body_weight - 10) / 2)} 个汉字，"
                "保留核心内容与观点，不要带任何 http/https 链接或网址，不要用“——”。\n"
                '只输出 JSON：{"tweet_body": "..."}\n\n'
                f"原正文：\n{tweet_body}"
            )
            tightened_raw = caller(tighten_prompt, model)
            tightened_parsed = json.loads(_strip_json_fences(tightened_raw))
            tweet_body = str(tightened_parsed.get("tweet_body") or "").strip()
            body_ok, body_errs = validate_tweet_body(
                tweet_body,
                min_body_weighted_chars=min_body_weighted_chars,
                disallow_urls=not include_url_in_tweet,
            )
            if not body_ok:
                raise ValueError("Invalid tightened tweet_body: " + "; ".join(body_errs))
            if include_url_in_tweet:
                tweet_text = f"{tweet_body}\n{chosen['reddit_url']}"
            else:
                tweet_text = f"{tweet_body}\n\nvia Reddit r/{chosen['subreddit']}"

    ok, weight, errors = validate_tweet_text(
        tweet_text,
        max_weighted_chars=max_weighted_chars,
        min_body_weighted_chars=min_body_weighted_chars,
        require_reddit_url=include_url_in_tweet,
        disallow_urls=not include_url_in_tweet,
    )
    if not ok:
        raise ValueError(" ; ".join(errors))

    run_dir = candidates_path.parent
    draft_payload = {
        "post_id": chosen["post_id"],
        "subreddit": chosen["subreddit"],
        "title": chosen["title"],
        "score": chosen["score"],
        "num_comments": chosen["num_comments"],
        "reddit_url": chosen["reddit_url"],
        "reason": reason,
        "tweet_text": tweet_text,
        "weighted_length": weight,
        "max_weighted_chars": max_weighted_chars,
        "include_url_in_tweet": include_url_in_tweet,
        "backend": backend,
        "created_at_utc": utc_now_iso(),
    }
    draft_json_path = run_dir / "draft.json"
    draft_txt_path = run_dir / "draft_tweet.txt"
    draft_json_path.write_text(json.dumps(draft_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    draft_txt_path.write_text(tweet_text + "\n", encoding="utf-8")
    draft_payload["draft_json_path"] = str(draft_json_path)
    draft_payload["draft_txt_path"] = str(draft_txt_path)
    return draft_payload


def discover_social_sets(api_key: str) -> list[dict[str, Any]]:
    resp = requests.get(
        f"{typefully_post.DEFAULT_BASE_URL}/social-sets",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json().get("results", [])


def resolve_social_set_id(api_key: str | None, explicit_id: str | None = None) -> str:
    if not api_key:
        raise ValueError(
            "TYPEFULLY_API_KEY is missing. Register free at https://typefully.com, "
            "create an API key at https://typefully.com/?settings=api, and add "
            "TYPEFULLY_API_KEY=... to d:\\context-infrastructure\\.env"
        )
    env_or_explicit = (explicit_id or os.getenv("TYPEFULLY_SOCIAL_SET_ID") or "").strip()
    if env_or_explicit:
        return env_or_explicit

    social_sets = discover_social_sets(api_key)
    if not social_sets:
        raise ValueError("No Typefully social sets found for this API key. Connect your X account in Typefully first.")
    if len(social_sets) == 1:
        return str(social_sets[0]["id"])
    listing = ", ".join(f"{s.get('id')} (@{s.get('username', '?')})" for s in social_sets)
    raise ValueError(
        f"Multiple Typefully social sets found ({listing}). "
        "Set TYPEFULLY_SOCIAL_SET_ID in .env or pass --social-set-id."
    )


def _check_draft_staleness(draft: dict[str, Any], max_age_hours: int) -> None:
    created_raw = str(draft.get("created_at_utc") or "").strip()
    if not created_raw or max_age_hours <= 0:
        return
    created_dt = dt.datetime.fromisoformat(created_raw.replace("Z", "+00:00"))
    if created_dt.tzinfo is None:
        created_dt = created_dt.replace(tzinfo=dt.timezone.utc)
    age_hours = (utc_now() - created_dt).total_seconds() / 3600.0
    if age_hours > max_age_hours:
        raise ValueError(
            f"Draft is stale ({age_hours:.1f}h old > {max_age_hours}h limit; pass --force to override)."
        )


def publish_draft(
    draft_json_path: Path,
    *,
    mode: str = "dry-run",
    db_path: Path = DEFAULT_DB_PATH,
    env_file: str | None = None,
    social_set_id: str | None = None,
    poll_seconds: int = 45,
    monthly_publish_limit: int = DEFAULT_MONTHLY_LIMIT,
    max_draft_age_hours: int = DEFAULT_MAX_DRAFT_AGE_HOURS,
    min_body_weighted_chars: int = DEFAULT_MIN_BODY_WEIGHT,
    force: bool = False,
    sleep_fn: Any = time.sleep,
) -> dict[str, Any]:
    draft = json.loads(draft_json_path.read_text(encoding="utf-8"))
    post_id = str(draft["post_id"])
    tweet_text = str(draft["tweet_text"]).strip()
    include_url = bool(draft.get("include_url_in_tweet", False))

    if not force:
        _check_draft_staleness(draft, max_draft_age_hours)

    ok, weight, errors = validate_tweet_text(
        tweet_text,
        max_weighted_chars=int(draft.get("max_weighted_chars", typefully_post.MAX_WEIGHTED_TWEET_LENGTH)),
        min_body_weighted_chars=min_body_weighted_chars,
        require_reddit_url=include_url,
        disallow_urls=not include_url,
    )
    if not ok:
        raise ValueError("Validation failed: " + "; ".join(errors))

    existing = get_publication(db_path, post_id)
    if (
        existing
        and (
            bool(existing.get("typefully_draft_id"))
            or existing.get("status") in {"published", "scheduled", "publishing", "draft"}
        )
        and not force
    ):
        raise ValueError(
            f"Post {post_id} already recorded (draft_id={existing.get('typefully_draft_id')}, "
            f"status='{existing.get('status')}') in state.db (pass --force to override)."
        )

    if mode in {"now", "next-free-slot"} and not force:
        used = count_monthly_publishes(db_path)
        if used >= monthly_publish_limit:
            raise ValueError(
                f"Monthly publish quota guard hit: {used}/{monthly_publish_limit} posts already used this month "
                "(pass --force to override)."
            )

    payload_preview = {
        "post_id": post_id,
        "subreddit": draft["subreddit"],
        "title": draft["title"],
        "reddit_url": draft["reddit_url"],
        "weighted_length": weight,
        "mode": mode,
        "posts": [{"text": tweet_text}],
        "draft_title": f"Reddit r/{draft['subreddit']} {post_id}",
    }

    if mode == "dry-run":
        return {"dry_run": True, "payload": payload_preview}

    typefully_post.load_dotenv(env_file)
    api_key = os.getenv("TYPEFULLY_API_KEY")
    resolved_social_set_id = resolve_social_set_id(api_key, social_set_id)
    os.environ["TYPEFULLY_SOCIAL_SET_ID"] = resolved_social_set_id

    client = typefully_post.TypefullyPostClient(social_set_id=resolved_social_set_id)
    publish_at = None if mode == "draft" else mode
    created = client.create_draft(
        [{"text": tweet_text}],
        publish_at=publish_at,
        draft_title=payload_preview["draft_title"],
    )

    draft_id = str(created.get("id", ""))
    final_data = created

    if mode == "now" and draft_id:
        deadline = time.monotonic() + poll_seconds
        while time.monotonic() < deadline:
            status_val = str(final_data.get("status") or "").lower()
            cur_x_url = final_data.get("x_published_url") or (
                (final_data.get("platforms") or {}).get("x") or {}
            ).get("published_url")
            if status_val in {"published", "error"} or cur_x_url:
                break
            sleep_fn(3)
            final_data = client.get_draft(draft_id)

    final_status = str(final_data.get("status") or ("draft" if mode == "draft" else "unknown")).lower()
    x_url = final_data.get("x_published_url") or (
        (final_data.get("platforms") or {}).get("x") or {}
    ).get("published_url")

    record = {
        "post_id": post_id,
        "subreddit": draft["subreddit"],
        "title": draft["title"],
        "reddit_url": draft["reddit_url"],
        "tweet_text": tweet_text,
        "typefully_draft_id": draft_id,
        "publish_mode": mode,
        "status": final_status,
        "x_published_url": x_url,
        "created_at_utc": utc_now_iso(),
    }
    record_publication(db_path, record)

    result_path = draft_json_path.parent / "result.json"
    result_payload = {
        "record": record,
        "typefully_response": final_data,
    }
    result_path.write_text(json.dumps(result_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    result_payload["result_path"] = str(result_path)
    return result_payload


def _is_publish_outcome_ok(mode: str, status: str) -> bool:
    s = status.lower()
    if mode == "dry-run":
        return True
    if mode == "now":
        return s == "published"
    if mode == "next-free-slot":
        return s in {"scheduled", "published"}
    if mode == "draft":
        return s == "draft"
    return False


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Reddit-to-Twitter digest CLI")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH, help="Path to config.json")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH, help="Path to SQLite state.db")
    parser.add_argument("--runs-dir", type=Path, default=DEFAULT_RUNS_DIR, help="Path to runs directory")
    parser.add_argument("--env-file", help="Explicit .env file path")

    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("fetch", help="Fetch and rank Reddit candidates via Arctic Shift")

    p_draft = sub.add_parser("draft", help="Pick 1 candidate and write a Chinese tweet draft")
    p_draft.add_argument("--candidates", type=Path, help="Path to candidates.json")
    p_draft.add_argument("--backend", choices=["agy", "openai", "file"], default="agy")
    p_draft.add_argument("--model", help="Optional model override for agy or openai")
    p_draft.add_argument("--tweet-file", type=Path, help="Tweet text file for --backend file")
    p_draft.add_argument("--post-id", help="Target post_id when using --backend file")

    p_val = sub.add_parser("validate", help="Validate tweet weighted length and URL policy")
    p_val.add_argument("--draft-json", type=Path, help="Path to draft.json")
    p_val.add_argument("--text-file", type=Path, help="Or path to plain tweet text file")
    p_val.add_argument("--allow-no-url", action="store_true")

    p_chk = sub.add_parser("check-typefully", help="Verify Typefully API key and discover social sets")
    p_chk.add_argument("--social-set-id", help="Optional explicit social set ID")

    p_pub = sub.add_parser("publish", help="Publish or dry-run a draft via Typefully")
    p_pub.add_argument("--draft-json", type=Path, help="Path to draft.json")
    p_pub.add_argument(
        "--mode",
        choices=["dry-run", "draft", "now", "next-free-slot"],
        default="dry-run",
    )
    p_pub.add_argument("--social-set-id", help="Optional explicit social set ID")
    p_pub.add_argument("--poll-seconds", type=int, default=45)
    p_pub.add_argument("--force", action="store_true")

    p_run = sub.add_parser("run", help="Run fetch -> draft -> publish pipeline")
    p_run.add_argument("--backend", choices=["agy", "openai"], default="agy")
    p_run.add_argument("--model", help="Optional model override")
    p_run.add_argument(
        "--mode",
        choices=["dry-run", "draft", "now", "next-free-slot"],
        default="dry-run",
    )
    p_run.add_argument("--social-set-id", help="Optional explicit social set ID")
    p_run.add_argument("--poll-seconds", type=int, default=45)

    p_hist = sub.add_parser("history", help="List recorded publications from state.db")
    p_hist.add_argument("--limit", type=int, default=20)

    return parser


def main(argv: list[str] | None = None) -> int:
    configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.cmd:
        parser.print_help()
        return 0

    config = load_config(args.config)
    min_body_weight = int(config.get("min_body_weighted_chars", DEFAULT_MIN_BODY_WEIGHT))
    monthly_limit = int(config.get("monthly_publish_limit", DEFAULT_MONTHLY_LIMIT))
    max_draft_age = int(config.get("max_draft_age_hours", DEFAULT_MAX_DRAFT_AGE_HOURS))

    try:
        if args.cmd == "fetch":
            res = fetch_candidates(config, db_path=args.db, runs_dir=args.runs_dir)
            print(
                f"Fetched {res['candidate_count']} candidates -> {res['candidates_path']}\n"
                f"Subreddit raw counts: {json.dumps(res['subreddit_raw_counts'], ensure_ascii=False)}"
            )
            for i, c in enumerate(res["candidates"][:5], start=1):
                print(
                    f"  {i}. [{c['post_id']}] r/{c['subreddit']} | score={c['score']} "
                    f"comments={c['num_comments']} top_cm={len(c['top_comments'])} | {c['title'][:70]}"
                )
            return 0

        if args.cmd == "draft":
            cands_path = args.candidates or find_latest_run_file(args.runs_dir, "candidates.json")
            res = create_draft_from_candidates(
                cands_path,
                backend=args.backend,
                model=args.model,
                tweet_file=args.tweet_file,
                post_id=args.post_id,
                max_weighted_chars=int(config.get("max_weighted_chars", 280)),
                min_body_weighted_chars=min_body_weight,
                include_url_in_tweet=bool(config.get("include_url_in_tweet", False)),
                max_candidates=int(config.get("top_candidates_for_comments", 4)),
                language=str(config.get("language", "zh")),
            )
            print(
                f"Draft saved -> {res['draft_json_path']}\n"
                f"Picked: [{res['post_id']}] r/{res['subreddit']} ({res['weighted_length']}/280)\n"
                f"Tweet:\n{res['tweet_text']}"
            )
            return 0

        if args.cmd == "validate":
            include_url = bool(config.get("include_url_in_tweet", False))
            if args.text_file:
                text = args.text_file.read_text(encoding="utf-8")
            else:
                d_path = args.draft_json or find_latest_run_file(args.runs_dir, "draft.json")
                draft_obj = json.loads(d_path.read_text(encoding="utf-8"))
                text = draft_obj["tweet_text"]
                if "include_url_in_tweet" in draft_obj:
                    include_url = bool(draft_obj["include_url_in_tweet"])
            ok, weight, errors = validate_tweet_text(
                text,
                max_weighted_chars=int(config.get("max_weighted_chars", 280)),
                min_body_weighted_chars=min_body_weight,
                require_reddit_url=include_url and not args.allow_no_url,
                disallow_urls=not include_url,
            )
            if ok:
                print(f"VALID ({weight}/280 weighted chars)")
                return 0
            print(f"INVALID ({weight}/280): " + "; ".join(errors), file=sys.stderr)
            return 1

        if args.cmd == "check-typefully":
            typefully_post.load_dotenv(args.env_file)
            api_key = os.getenv("TYPEFULLY_API_KEY")
            if not api_key:
                print(
                    "Error: TYPEFULLY_API_KEY is not set.\n"
                    "1. Sign in at https://typefully.com (Free plan allows 10 posts/month via API)\n"
                    "2. Create an API key at https://typefully.com/?settings=api\n"
                    "3. Save TYPEFULLY_API_KEY=<your_key> in d:\\context-infrastructure\\.env",
                    file=sys.stderr,
                )
                return 1
            sets = discover_social_sets(api_key)
            print(f"Typefully API OK. Found {len(sets)} social set(s):")
            for s in sets:
                print(f"  - id={s.get('id')} username=@{s.get('username', '?')} name={s.get('name', '')}")
            return 0

        if args.cmd == "publish":
            d_path = args.draft_json or find_latest_run_file(args.runs_dir, "draft.json")
            res = publish_draft(
                d_path,
                mode=args.mode,
                db_path=args.db,
                env_file=args.env_file,
                social_set_id=args.social_set_id,
                poll_seconds=args.poll_seconds,
                monthly_publish_limit=monthly_limit,
                max_draft_age_hours=max_draft_age,
                min_body_weighted_chars=min_body_weight,
                force=args.force,
            )
            if res.get("dry_run"):
                print("DRY-RUN OK. Payload preview:")
                print(json.dumps(res["payload"], ensure_ascii=False, indent=2))
                return 0
            rec = res["record"]
            print(
                f"Typefully draft #{rec['typefully_draft_id']} | mode={rec['publish_mode']} "
                f"| status={rec['status']} | x_url={rec.get('x_published_url') or '(pending)'}"
            )
            if not _is_publish_outcome_ok(args.mode, rec["status"]):
                print(
                    f"Error: Publish did not reach expected state for mode='{args.mode}' "
                    f"(actual status='{rec['status']}').",
                    file=sys.stderr,
                )
                return 1
            return 0

        if args.cmd == "run":
            print(f"[{utc_now_iso()}] START run --mode {args.mode}", flush=True)
            fetched = fetch_candidates(config, db_path=args.db, runs_dir=args.runs_dir)
            drafted = create_draft_from_candidates(
                Path(fetched["candidates_path"]),
                backend=args.backend,
                model=args.model,
                max_weighted_chars=int(config.get("max_weighted_chars", 280)),
                min_body_weighted_chars=min_body_weight,
                include_url_in_tweet=bool(config.get("include_url_in_tweet", False)),
                max_candidates=int(config.get("top_candidates_for_comments", 4)),
                language=str(config.get("language", "zh")),
            )
            pub = publish_draft(
                Path(drafted["draft_json_path"]),
                mode=args.mode,
                db_path=args.db,
                env_file=args.env_file,
                social_set_id=args.social_set_id,
                poll_seconds=args.poll_seconds,
                monthly_publish_limit=monthly_limit,
                max_draft_age_hours=max_draft_age,
                min_body_weighted_chars=min_body_weight,
            )
            print(json.dumps(pub, ensure_ascii=False, indent=2))
            if not pub.get("dry_run"):
                status = str(pub["record"]["status"])
                if not _is_publish_outcome_ok(args.mode, status):
                    print(
                        f"[{utc_now_iso()}] FAILED: unexpected publish status '{status}' for mode '{args.mode}'",
                        file=sys.stderr,
                        flush=True,
                    )
                    return 1
            print(f"[{utc_now_iso()}] DONE run --mode {args.mode}", flush=True)
            return 0

        if args.cmd == "history":
            rows = list_history(args.db, limit=args.limit)
            if not rows:
                print("No published records yet.")
                return 0
            for r in rows:
                print(
                    f"{r['created_at_utc']} | [{r['post_id']}] r/{r['subreddit']} | "
                    f"mode={r['publish_mode']} status={r['status']} | "
                    f"x_url={r.get('x_published_url') or '-'} | {r['title'][:50]}"
                )
            return 0
    except NoSuitableCandidateError as exc:
        print(f"[{utc_now_iso()}] SKIPPED: {exc}", flush=True)
        return 0
    except requests.HTTPError as exc:
        detail = exc.response.text if exc.response is not None else str(exc)
        print(f"HTTP Error: {exc}\nResponse: {detail}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
