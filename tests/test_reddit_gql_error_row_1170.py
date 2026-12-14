"""A GQL page error must not crash the long cursor walk (1.6.160)."""
import importlib.util
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("research_reddit_gql_error", _paths.find_script(SCRIPTS, "research_reddit_gql.py"))
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)


class ErrorClient:
    auth_refreshes = 0

    def __init__(self):
        self.calls = []

    def comments_page(self, identifier, count=200, depth=10, after=None, sort="CONFIDENCE"):
        self.calls.append(after)
        if after is None:
            rows = [{
                "depth": 0, "parentId": None,
                "node": {"__typename": "Comment", "id": "root",
                         "authorInfo": {"name": "author"}, "content": {"markdown": "body"}},
                "more": {"cursor": "sentinel-1"},
            }]
            return {"commentForest": {"trees": rows}}, "digest-initial"
        raise mod.RedditGqlError("public_page_error")


class ErrorRowTests(unittest.TestCase):
    def test_error_row_keeps_cursor_kind_and_summary_completes(self):
        client = ErrorClient()
        result = mod.crawl_comments(client, "abc123", pages=4, max_nodes=100)
        self.assertEqual(client.calls, [None, "sentinel-1"])
        self.assertEqual(result["unique_comments"], 1)
        self.assertEqual([row.get("cursor_kind") for row in result["page_rows"]],
                         ["initial", "sentinel"])
        self.assertIn("error", result["page_rows"][-1])
        self.assertIsNone(result["page_rows"][-1]["raw_sha256"])
        self.assertEqual(result["sentinel_pages"], 1)
        self.assertEqual(result["branch_pages"], 0)
        self.assertFalse(result["complete"])


if __name__ == "__main__":
    unittest.main()
