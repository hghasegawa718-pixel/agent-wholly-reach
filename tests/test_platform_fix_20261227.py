import argparse, json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import research_amap_search_browser as ams
import research_amap_review_gate as amr
import research_douban_group_topic as dgt

class PlatformFix20261227(unittest.TestCase):
    def test_amap_search_direct_plan_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            args = argparse.Namespace(query="火锅", city="成都", output_dir=td, proxy=None, timeout=30)
            direct = {"url": "https://www.amap.com/service/poiInfoPlan?keywords=x&city=510100", "status": 200,
                      "body": json.dumps({"data": {"poi_list": [{"id": "B001C0899I", "name": "test"}]}}),
                      "pois": [{"id": "B001C0899I", "name": "test"}], "error": None}
            with patch.object(ams, "capture", return_value={"network": [], "url": "https://www.amap.com/ssr/search"}), patch.object(ams, "direct_plan", return_value=direct):
                self.assertEqual(ams.run(args), 0)
            r = json.loads((Path(td) / "amap-search-result.json").read_text(encoding="utf-8"))
            self.assertEqual(r["classification"], "public_poi_response")
            self.assertEqual(r["items"][0]["id"], "B001C0899I")
            self.assertEqual(r["direct_fallback"], "direct_http_poiInfoPlan")

    def test_amap_review_app_protocol_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            args = argparse.Namespace(poi_id="B001C0899I", output_dir=td, proxy=None, timeout=30)
            fb = {"detail": {"id": "B001C0899I", "name": "test", "rating": 4.8, "review_count": 499},
                  "comments": [{"id": "1", "text": "hello"}]}
            with patch.object(amr, "capture", return_value={"network": [], "url": "https://www.amap.com/ssr/search"}), patch.object(amr, "app_protocol_reviews", return_value=fb):
                self.assertEqual(amr.run(args), 0)
            r = json.loads((Path(td) / "amap-review-gate-result.json").read_text(encoding="utf-8"))
            self.assertEqual(r["classification"], "public_review_response")
            self.assertEqual(r["comments_returned"], 1)
            self.assertEqual(r["detail"]["rating"], 4.8)

    def test_douban_rexxar_topic_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            detail = json.dumps({"title": "测试主题", "content": "<p>正文</p>"}).encode("utf-8")
            comments = json.dumps({"comments": [{"id": 9, "text": "回复", "author": {"name": "u"}, "create_time": "now"}]}).encode("utf-8")
            def fake(url, proxy, timeout):
                return {"http_status": 200, "raw": detail if "/comments" not in url else comments, "error": None}
            with patch.object(dgt, "_rexxar_get", side_effect=fake):
                topic, receipts = dgt.rexxar_fallback("123", Path(td), 1, None, 5)
            self.assertEqual(topic["access"], "ok")
            self.assertEqual(topic["title"], "测试主题")
            self.assertEqual(topic["replies"][0]["author"], "u")
            self.assertEqual(receipts[0]["kind"], "rexxar_topic")

if __name__ == "__main__":
    unittest.main()
