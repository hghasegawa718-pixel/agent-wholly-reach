"""Offline test for the 1.6.145 Arctic Shift deep-tree default."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import research_reddit_archive as ra  # noqa: E402


def row(identifier, replies=None):
    return {"kind": "t1", "data": {"id": identifier, "body": "body " + identifier,
            "parent_id": "t3_post", "replies": replies or ""}}


class DeepTreeDefaultTests(unittest.TestCase):
    def test_default_limit_is_deep_tree(self):
        payload = json.dumps({"data": [row("a", {"data": {"children": [row("b")]}})]}).encode()
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(ra, "fetch", return_value=(200, payload, None)) as fetch:
                code = ra.main(["--url", "1khbx7l", "--output-dir", td])
            result = json.loads((Path(td) / "reddit-archive-result.json").read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertEqual(result["api_parameters"]["limit"], 25000)
        self.assertEqual(result["comments_returned"], 2)
        self.assertEqual(result["max_depth"], 1)
        self.assertFalse(result["proxy_used"])
        self.assertFalse(result["complete"])
        self.assertIn("limit=25000", fetch.call_args.args[0])

    def test_explicit_proxy_is_recorded_without_credentials(self):
        payload = json.dumps({"data": [row("a")]}).encode()
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(ra, "fetch", return_value=(200, payload, None)) as fetch:
                code = ra.main(["--url", "1khbx7l", "--output-dir", td,
                                "--limit", "10", "--proxy", "http://127.0.0.1:7890"])
            result = json.loads((Path(td) / "reddit-archive-result.json").read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertTrue(result["proxy_used"])
        self.assertEqual(fetch.call_args.args[2], "http://127.0.0.1:7890")
        self.assertNotIn("127.0.0.1", json.dumps(result["api_parameters"]))


if __name__ == "__main__":
    unittest.main()
