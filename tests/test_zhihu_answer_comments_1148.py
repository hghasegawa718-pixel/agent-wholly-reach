"""Offline checks for the anonymous Zhihu answer-comment route (1.6.148)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import research_zhihu_answer_comments as zh  # noqa: E402

ROOT_RAW = json.dumps({
    "common_counts": 1,
    "data": [{"id": 101, "content": "root text", "created_time": 9,
              "like_count": 3, "author": {"name": "A", "url_token": "secret-token-should-not-save"}}],
    "paging": {"is_end": True, "next": ""},
}).encode("utf-8") + b'\n{"session":"site-issued-session-value"}'
CHILD_RAW = json.dumps({
    "counts": {"total_counts": 1},
    "data": [{"id": 102, "content": "child text", "reply_root_comment_id": 101,
              "reply_comment_id": 101, "author": {"name": "B"}}],
    "paging": {"is_end": True, "next": ""},
}).encode("utf-8")


def row(raw: bytes) -> dict:
    return {"url": "https://www.zhihu.com/api/v4/", "retrieved_at": "x",
            "http_status": 200, "raw_bytes": len(raw),
            "raw_sha256": zh.sha256(raw), "error": None,
            "payload": json.loads(raw.split(b"\n")[0].decode("utf-8"))}


class ZhihuAnswerCommentTests(unittest.TestCase):
    def test_answer_id_and_proxy(self):
        self.assertEqual(zh.answer_id(zh.DEFAULT_URL), "2050463219832164626")
        self.assertEqual(zh.answer_id("12345"), "12345")
        with self.assertRaises(ValueError):
            zh.answer_id("https://example.com/answer/abc")
        self.assertEqual(zh.parse_proxy("127.0.0.1:7890"), "http://127.0.0.1:7890")
        with self.assertRaises(ValueError):
            zh.parse_proxy("http://user:pass@127.0.0.1:7890")

    def test_projection_keeps_parent(self):
        node = {"id": 7, "content": "x", "reply_comment_id": 4,
                "author": {"name": "N", "url_token": "do-not-copy"}}
        out = zh.project(node, "3")
        self.assertEqual(out["parent_id"], "4")
        self.assertNotIn("url_token", out)

    def test_collect_writes_only_projected_data(self):
        with tempfile.TemporaryDirectory() as td:
            output = Path(td) / "receipt"
            with mock.patch.object(zh, "fetch", side_effect=[row(ROOT_RAW), row(CHILD_RAW)]):
                result = zh.collect("12345", output, 5, None, 5)
            self.assertTrue(result["available"])
            self.assertFalse(result["complete"])
            self.assertTrue(result["all_paging_end"])
            self.assertEqual((result["root_hint"], result["roots_read"]), (1, 1))
            self.assertEqual((result["child_hints"], result["children_read"]), (1, 1))
            names = sorted(p.name for p in output.iterdir())
            self.assertEqual(names, ["comments.json", "requests.json", "result.json"])
            all_text = "\n".join(p.read_text("utf-8") for p in output.iterdir())
            self.assertNotIn("site-issued-session-value", all_text)
            self.assertNotIn("secret-token-should-not-save", all_text)
            rows = json.loads((output / "requests.json").read_text("utf-8"))["rows"]
            self.assertEqual(rows[0]["raw_sha256"], zh.sha256(ROOT_RAW))
            self.assertNotIn("payload", rows[0])
            comments = json.loads((output / "comments.json").read_text("utf-8"))["comments"]
            self.assertEqual([c["id"] for c in comments], ["101", "102"])
            self.assertEqual(comments[1]["parent_id"], "101")

    def test_transport_failure_is_recorded_not_fabricated(self):
        failed = {"url": "https://www.zhihu.com/api/v4/", "retrieved_at": "x",
                  "http_status": 403, "raw_bytes": 243, "raw_sha256": "abc",
                  "error": "HTTP 403", "payload": None}
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(zh, "fetch", return_value=failed):
                result = zh.collect("12345", Path(td) / "r", 5, None, 5)
            self.assertFalse(result["available"])
            self.assertFalse(result["all_paging_end"])
            self.assertEqual(result["requests"], 1)


if __name__ == "__main__":
    unittest.main()
