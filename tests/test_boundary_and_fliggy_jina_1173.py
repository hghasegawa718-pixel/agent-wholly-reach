import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import research_anonymous_boundary as boundary
import research_fliggy_jina_detail as fliggy


class BoundaryAndFliggyJina1173(unittest.TestCase):
    def test_new_boundary_targets(self):
        for name in ("zhihu_comment_api_v4", "jd_pc_comment_api_v2",
                     "dianping_mobile_review", "fliggy_item_page",
                     "mafengwo_poi_page6"):
            spec = boundary.TARGETS[name]
            self.assertTrue(spec["url"].startswith("https://"))
            self.assertTrue(spec["expect"])
            self.assertTrue(spec["referer"].startswith("https://"))

    def test_secret_redaction(self):
        text = "verify?requestCode=abc123&token=xyz"
        redacted = boundary.sanitize(text)
        self.assertNotIn("abc123", redacted)
        self.assertNotIn("xyz", redacted)

    def test_item_id(self):
        self.assertEqual(fliggy.item_id("https://traveldetail.fliggy.com/item.htm?id=19913996656"),
                         "19913996656")
        self.assertEqual(fliggy.item_id("19913996656"), "19913996656")

    def test_projection_has_no_reviews(self):
        md = ("Title: Example trip - 飞猪\nURL Source: https://example.invalid\n"
              "Markdown Content:\n## 行程信息\n集合详情：酒店上门接\n\n## 费用包含\n【餐食】：1早1正\n")
        projected = fliggy.project(md)
        self.assertEqual(projected["title"], "Example trip - 飞猪")
        self.assertEqual(len(projected["sections"]), 2)
        self.assertEqual(projected["reviews"], [])
        self.assertEqual(projected["review_projection"], "reader_output_has_no_comment_nodes")

    def test_receipt_is_bounded(self):
        fetched = {
            "status": "ok", "http_status": 200, "final_url": "https://example.invalid",
            "raw": b"Title: Example\n", "text": "Title: Example\n", "bytes": 15,
            "error": None, "reader": "https://r.jina.ai/",
            "reader_attempts": [{"reader": "https://r.jina.ai/", "status": "ok"}],
            "endpoint_failover_attempts": 0, "truncated": False,
        }
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(fliggy, "fetch_reader", return_value=fetched):
                code = fliggy.main(["--item", "19913996656", "--output-dir", tmp])
            self.assertEqual(code, 0)
            receipt = json.loads((Path(tmp) / "fliggy-jina-detail-result.json").read_text(encoding="utf-8"))
            self.assertFalse(receipt["complete"])
            self.assertFalse(receipt["cookies_read"])
            self.assertEqual(receipt["raw_bytes"], 15)
            self.assertEqual(receipt["projected"]["reviews"], [])
            self.assertEqual((Path(tmp) / "reader.md").read_bytes(), b"Title: Example\n")


if __name__ == "__main__":
    unittest.main()
