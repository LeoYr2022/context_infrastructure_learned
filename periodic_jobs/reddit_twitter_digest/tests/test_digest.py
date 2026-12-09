import datetime as dt
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import requests

JOB_DIR = Path(__file__).resolve().parent.parent
if str(JOB_DIR) not in sys.path:
    sys.path.insert(0, str(JOB_DIR))

import digest  # noqa: E402


class TestDigestPipeline(unittest.TestCase):
    def test_filter_safety_and_per_subreddit_min_scores(self) -> None:
        raw_posts = [
            {
                "id": "dup1",
                "subreddit": "LocalLLaMA",
                "title": "Already published",
                "author": "alice",
                "score": 999,
                "num_comments": 100,
                "selftext": "long body " * 40,
                "permalink": "/r/LocalLLaMA/comments/dup1/test/",
            },
            {
                "id": "profane1",
                "subreddit": "Jokes",
                "title": "2 lawyers walk into a bar",
                "author": "bob",
                "score": 100,
                "num_comments": 20,
                "selftext": "One says I want to fuck her.",
                "permalink": "/r/Jokes/comments/profane1/test/",
            },
            {
                "id": "death1",
                "subreddit": "LocalLLaMA",
                "title": "Developer found dead in apartment",
                "author": "news",
                "score": 40,
                "num_comments": 10,
                "selftext": "unverified rumor",
                "permalink": "/r/LocalLLaMA/comments/death1/test/",
            },
            {
                "id": "lowjoke",
                "subreddit": "Jokes",
                "title": "Clean joke with low score",
                "author": "joker",
                "score": 4,
                "num_comments": 0,
                "selftext": "Clean punchline",
                "permalink": "/r/Jokes/comments/lowjoke/test/",
            },
            {
                "id": "goodjoke",
                "subreddit": "Jokes",
                "title": "Clean popular joke",
                "author": "joker2",
                "score": 30,
                "num_comments": 3,
                "selftext": "Clean punchline",
                "permalink": "/r/Jokes/comments/goodjoke/test/",
            },
            {
                "id": "goodbook",
                "subreddit": "books",
                "title": "Finished reading Dune",
                "author": "reader",
                "score": 2,
                "num_comments": 4,
                "selftext": "Great review of worldbuilding " * 15,
                "permalink": "/r/books/comments/goodbook/test/",
            },
        ]

        ranked = digest.filter_and_rank_posts(
            raw_posts,
            published_ids={"dup1"},
            min_score=1,
            subreddit_min_scores={"Jokes": 15, "LocalLLaMA": 5, "books": 1},
        )
        self.assertEqual([r["post_id"] for r in ranked], ["goodjoke", "goodbook"])

    def test_diversity_interleaving_top_per_subreddit_first(self) -> None:
        raw_posts = [
            {
                "id": "t1",
                "subreddit": "LocalLLaMA",
                "title": "Tech 1",
                "author": "a",
                "score": 100,
                "num_comments": 50,
                "selftext": "body " * 60,
                "permalink": "/r/LocalLLaMA/comments/t1/tech1/",
            },
            {
                "id": "t2",
                "subreddit": "LocalLLaMA",
                "title": "Tech 2",
                "author": "b",
                "score": 90,
                "num_comments": 40,
                "selftext": "body " * 60,
                "permalink": "/r/LocalLLaMA/comments/t2/tech2/",
            },
            {
                "id": "j1",
                "subreddit": "Jokes",
                "title": "Joke 1",
                "author": "c",
                "score": 30,
                "num_comments": 5,
                "selftext": "punchline",
                "permalink": "/r/Jokes/comments/j1/joke1/",
            },
            {
                "id": "b1",
                "subreddit": "books",
                "title": "Book review 1",
                "author": "d",
                "score": 10,
                "num_comments": 2,
                "selftext": "review",
                "permalink": "/r/books/comments/b1/book1/",
            },
        ]
        ranked = digest.filter_and_rank_posts(raw_posts, published_ids=set(), min_score=1)
        self.assertEqual([r["post_id"] for r in ranked], ["t1", "j1", "b1", "t2"])

    def test_retry_on_422_and_not_on_404(self) -> None:
        resp_422 = mock.MagicMock()
        resp_422.status_code = 422

        resp_200 = mock.MagicMock()
        resp_200.status_code = 200
        resp_200.json.return_value = {"data": [{"id": "ok1"}]}

        sleep_calls: list[float] = []
        with mock.patch.object(
            digest.requests,
            "get",
            side_effect=[requests.Timeout("timeout"), resp_422, resp_200],
        ):
            data = digest.request_json_with_retry(
                digest.ARCTIC_POSTS_URL,
                params={"subreddit": "LocalLLaMA"},
                sleep_fn=sleep_calls.append,
            )
        self.assertEqual(data["data"][0]["id"], "ok1")
        self.assertEqual(sleep_calls, [3, 6])

        resp_404 = mock.MagicMock()
        resp_404.status_code = 404
        resp_404.raise_for_status.side_effect = requests.HTTPError("404 Not Found", response=resp_404)
        sleep_calls_404: list[float] = []
        with mock.patch.object(digest.requests, "get", return_value=resp_404) as m_get:
            with self.assertRaises(requests.HTTPError):
                digest.request_json_with_retry(
                    digest.ARCTIC_POSTS_URL,
                    sleep_fn=sleep_calls_404.append,
                )
        self.assertEqual(m_get.call_count, 1)
        self.assertEqual(sleep_calls_404, [])

    def test_weighted_tweet_and_bare_domain_validation(self) -> None:
        url = "https://www.reddit.com/r/LocalLLaMA/comments/1abcde/some_slug/"
        short_tweet = f"本地跑通 70B 量化模型的内存优化方案，实测吞吐提升明显。\n{url}"
        ok, weight, errors = digest.validate_tweet_text(short_tweet, require_reddit_url=True)
        self.assertTrue(ok, errors)
        self.assertLessEqual(weight, 280)

        plain_tweet = "昨晚喝醉了坐公交回家，结果发现醉酒也不能开公交。\n\nvia Reddit r/Jokes"
        ok_plain, weight_plain, err_plain = digest.validate_tweet_text(
            plain_tweet, require_reddit_url=False, disallow_urls=True
        )
        self.assertTrue(ok_plain, err_plain)
        self.assertLessEqual(weight_plain, 280)

        # Model version numbers like Qwen3.5 should NOT trigger bare-domain check
        version_tweet = "Qwen3.5 在本地运行表现稳健，内存占用控制得不错。\n\nvia Reddit r/LocalLLaMA"
        ok_ver, _, err_ver = digest.validate_tweet_text(
            version_tweet, require_reddit_url=False, disallow_urls=True
        )
        self.assertTrue(ok_ver, err_ver)

        # Bare domains MUST be rejected
        bare_dom = "推荐去 reddit.com 看看这篇讨论，观点挺有意思。\n\nvia Reddit r/books"
        ok_dom, _, err_dom = digest.validate_tweet_text(
            bare_dom, require_reddit_url=False, disallow_urls=True
        )
        self.assertFalse(ok_dom)
        self.assertTrue(any("bare domain" in e.lower() for e in err_dom))

        # Attribution-only (empty body) MUST be rejected
        bare_footer = "\n\nvia Reddit r/Jokes"
        ok_empty, _, err_empty = digest.validate_tweet_text(
            bare_footer, require_reddit_url=False, disallow_urls=True
        )
        self.assertFalse(ok_empty)
        self.assertTrue(err_empty)

    def test_create_draft_strict_post_id_skip_and_empty_body(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cands_path = Path(tmp) / "candidates.json"
            cands_path.write_text(
                json.dumps(
                    {
                        "candidates": [
                            {
                                "post_id": "p1",
                                "subreddit": "books",
                                "title": "Book thought",
                                "score": 25,
                                "num_comments": 5,
                                "selftext": "Nice thoughts on reading.",
                                "reddit_url": "https://www.reddit.com/r/books/comments/p1/book/",
                                "top_comments": [],
                            }
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            # 1. Unknown post_id must raise instead of falling back to candidates[0]
            with mock.patch.object(
                digest,
                "_call_agy",
                return_value=json.dumps(
                    {"post_id": "hallucinated_id", "reason": "r", "tweet_body": "这是一段足够长的正文内容。"}
                ),
            ):
                with self.assertRaises(ValueError):
                    digest.create_draft_from_candidates(cands_path, backend="agy")

            # 2. SKIP must raise NoSuitableCandidateError
            with mock.patch.object(
                digest,
                "_call_agy",
                return_value=json.dumps({"post_id": "SKIP", "reason": "unsafe", "tweet_body": ""}),
            ):
                with self.assertRaises(digest.NoSuitableCandidateError):
                    digest.create_draft_from_candidates(cands_path, backend="agy")

            # 3. Empty tweet_body must raise ValueError
            with mock.patch.object(
                digest,
                "_call_agy",
                return_value=json.dumps({"post_id": "p1", "reason": "ok", "tweet_body": "   "}),
            ):
                with self.assertRaises(ValueError):
                    digest.create_draft_from_candidates(cands_path, backend="agy")

            # 4. Non-JSON reply must raise
            with mock.patch.object(digest, "_call_agy", return_value="not json at all"):
                with self.assertRaises(ValueError):
                    digest.create_draft_from_candidates(cands_path, backend="agy")

            # 5. Valid reply succeeds
            with mock.patch.object(
                digest,
                "_call_agy",
                return_value=json.dumps(
                    {
                        "post_id": "p1",
                        "reason": "good",
                        "tweet_body": "有人问为什么读者讨厌折书角，最高赞说那是把阅读过程变成了对纸张的折磨。",
                    },
                    ensure_ascii=False,
                ),
            ):
                res = digest.create_draft_from_candidates(cands_path, backend="agy")
            self.assertEqual(res["post_id"], "p1")
            self.assertTrue(res["tweet_text"].endswith("via Reddit r/books"))

    def test_publish_guards_quota_dedup_staleness_and_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            db_path = tmp_dir / "state.db"
            draft_path = tmp_dir / "draft.json"
            url = "https://www.reddit.com/r/books/comments/b99/test/"

            # Stale draft (>48h) blocked
            stale_ts = (digest.utc_now() - dt.timedelta(hours=72)).isoformat()
            draft_path.write_text(
                json.dumps(
                    {
                        "post_id": "b99",
                        "subreddit": "books",
                        "title": "Old draft",
                        "reddit_url": url,
                        "include_url_in_tweet": False,
                        "tweet_text": "一本关于阅读习惯的讨论，核心观点非常耐人寻味。\n\nvia Reddit r/books",
                        "created_at_utc": stale_ts,
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                digest.publish_draft(draft_path, mode="dry-run", db_path=db_path)

            # URL in draft mode blocked when include_url_in_tweet is False
            fresh_ts = digest.utc_now_iso()
            draft_path.write_text(
                json.dumps(
                    {
                        "post_id": "b99",
                        "subreddit": "books",
                        "title": "URL draft",
                        "reddit_url": url,
                        "include_url_in_tweet": False,
                        "tweet_text": f"带链接的草稿内容测试。\n{url}",
                        "created_at_utc": fresh_ts,
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                digest.publish_draft(draft_path, mode="draft", db_path=db_path)

            # Valid fresh draft
            draft_path.write_text(
                json.dumps(
                    {
                        "post_id": "b99",
                        "subreddit": "books",
                        "title": "Fresh book post",
                        "reddit_url": url,
                        "include_url_in_tweet": False,
                        "tweet_text": "关于纸质书与电子书记忆留存的讨论，空间感确实影响回忆。\n\nvia Reddit r/books",
                        "created_at_utc": fresh_ts,
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            # Dedup blocks even when prior status was 'publishing' with a draft_id
            digest.record_publication(
                db_path,
                {
                    "post_id": "b99",
                    "subreddit": "books",
                    "title": "Fresh book post",
                    "reddit_url": url,
                    "tweet_text": "t",
                    "typefully_draft_id": "555",
                    "publish_mode": "now",
                    "status": "publishing",
                    "created_at_utc": fresh_ts,
                },
            )
            with self.assertRaises(ValueError):
                digest.publish_draft(draft_path, mode="dry-run", db_path=db_path)

            # Monthly quota guard blocks when limit reached
            quota_db = tmp_dir / "quota.db"
            for i in range(9):
                digest.record_publication(
                    quota_db,
                    {
                        "post_id": f"m{i}",
                        "subreddit": "books",
                        "title": f"Post {i}",
                        "reddit_url": url,
                        "tweet_text": "t",
                        "typefully_draft_id": str(100 + i),
                        "publish_mode": "now",
                        "status": "published",
                        "created_at_utc": fresh_ts,
                    },
                )
            with self.assertRaises(ValueError):
                digest.publish_draft(
                    draft_path, mode="now", db_path=quota_db, monthly_publish_limit=9
                )

            # Non-zero exit code from main() when Typefully returns error status
            err_db = tmp_dir / "err.db"
            fake_client = mock.MagicMock()
            fake_client.create_draft.return_value = {"id": 888, "status": "error"}
            with mock.patch.dict(os.environ, {"TYPEFULLY_API_KEY": "tf_key"}, clear=False), mock.patch.object(
                digest, "discover_social_sets", return_value=[{"id": 12345, "username": "leo"}]
            ), mock.patch.object(
                digest.typefully_post, "load_dotenv", return_value=None
            ), mock.patch.object(
                digest.typefully_post, "TypefullyPostClient", return_value=fake_client
            ):
                rc = digest.main(
                    [
                        "--db",
                        str(err_db),
                        "publish",
                        "--draft-json",
                        str(draft_path),
                        "--mode",
                        "now",
                        "--poll-seconds",
                        "1",
                    ]
                )
            self.assertEqual(rc, 1)

    def test_record_publication_preserves_created_at_utc(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "state.db"
            original_ts = "2026-12-01T08:30:00+00:00"
            digest.record_publication(
                db_path,
                {
                    "post_id": "p1",
                    "subreddit": "books",
                    "title": "T",
                    "reddit_url": "https://www.reddit.com/r/books/comments/p1/t/",
                    "tweet_text": "body",
                    "typefully_draft_id": "10",
                    "publish_mode": "now",
                    "status": "publishing",
                    "created_at_utc": original_ts,
                },
            )
            digest.record_publication(
                db_path,
                {
                    "post_id": "p1",
                    "subreddit": "books",
                    "title": "T",
                    "reddit_url": "https://www.reddit.com/r/books/comments/p1/t/",
                    "tweet_text": "body",
                    "typefully_draft_id": "10",
                    "publish_mode": "now",
                    "status": "published",
                    "x_published_url": "https://x.com/u/status/1",
                    "created_at_utc": "2026-12-09T09:00:00+00:00",
                },
            )
            saved = digest.get_publication(db_path, "p1")
            self.assertEqual(saved["created_at_utc"], original_ts)
            self.assertEqual(saved["status"], "published")

    def test_non_destructive_run_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            runs_dir = Path(tmp) / "runs"
            d1 = digest.create_run_dir(runs_dir)
            d2 = digest.create_run_dir(runs_dir)
            self.assertNotEqual(d1, d2)
            (d1 / "candidates.json").write_text("{}", encoding="utf-8")
            (d2 / "candidates.json").write_text("{}", encoding="utf-8")
            latest = digest.find_latest_run_file(runs_dir, "candidates.json")
            self.assertEqual(latest.parent, d2)

    def test_resolve_social_set_id_auto_discovery(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                digest.resolve_social_set_id(None)

            with mock.patch.object(
                digest,
                "discover_social_sets",
                return_value=[{"id": 778899, "username": "leotest"}],
            ):
                self.assertEqual(digest.resolve_social_set_id("k_test"), "778899")

            with mock.patch.object(
                digest,
                "discover_social_sets",
                return_value=[
                    {"id": 1, "username": "acc1"},
                    {"id": 2, "username": "acc2"},
                ],
            ):
                with self.assertRaises(ValueError):
                    digest.resolve_social_set_id("k_test")

    def test_config_schema(self) -> None:
        cfg = digest.load_config(JOB_DIR / "config.json")
        self.assertEqual(cfg.get("schedule_interval_days"), 3)
        self.assertEqual(cfg.get("window_hours_start"), 72)
        self.assertEqual(cfg.get("window_hours_end"), 6)
        self.assertEqual(cfg.get("monthly_publish_limit"), 9)
        self.assertIs(cfg.get("include_url_in_tweet"), False)
        self.assertEqual(cfg.get("subreddit_min_scores", {}).get("Jokes"), 15)
        self.assertEqual(
            cfg.get("subreddits"),
            ["books", "Jokes", "Showerthoughts", "LocalLLaMA"],
        )


if __name__ == "__main__":
    unittest.main()
