from pathlib import Path
import hashlib, json, re, sys, unittest
ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "assets/live-receipts-1.6.234"
PARENT = R / "douyin-child-root-16234"
NESTED = R / "douyin-child-nested-16234"
VARIANTS = R / "douyin-sfkj-reply-16234"
REF = ROOT / "references/douyin-child-replies-sfkj-1.6.234.md"

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

class DouyinChildTests(unittest.TestCase):
    def test_parent_page_read_six_children(self):
        result = json.loads((PARENT / "douyin-child-replies-result.json").read_text(encoding="utf-8"))
        self.assertEqual(result["service_status_code"], 0)
        self.assertEqual(result["total_hint"], 6)
        self.assertEqual(result["item_count"], 6)
        self.assertTrue(result["page_complete"])
        self.assertFalse(result["complete"])
        self.assertEqual(len(result["comments"]), 6)
        texts = " ".join(c.get("text") or "" for c in result["comments"])
        self.assertIn("10000mAh", texts)
        self.assertFalse(result["cookies_read"])
        self.assertFalse(result["tokens_read"])
        self.assertEqual(result["automatic_retries"], 0)

    def test_nested_layer_boundary(self):
        result = json.loads((NESTED / "douyin-child-replies-result.json").read_text(encoding="utf-8"))
        self.assertEqual(result["service_status_code"], 0)
        self.assertEqual(result["total_hint"], 0)
        self.assertEqual(result["item_count"], 0)
        self.assertFalse(result["complete"])

    def test_v1_empty_v2_nonempty(self):
        got = json.loads((VARIANTS / "variants-fetch.json").read_text(encoding="utf-8"))
        for name in ("v1_item_id", "v1_both", "v1_root_comment_id"):
            self.assertEqual(got[name]["len"], 0)
        self.assertEqual(got["v2_item_id"]["status_code"], 0)
        self.assertEqual(got["v2_item_id"]["total"], 6)

    def test_receipts_redacted(self):
        for path in [PARENT / "douyin-child-replies-result.json",
                     VARIANTS / "variants-urls.json", VARIANTS / "signed-url.txt"]:
            text = path.read_text(encoding="utf-8")
            values = re.findall(r"(?:msToken|verifyFp|fp|a_bogus)=([^&\\s\"]+)", text)
            for value in values:
                self.assertIn("REDACTED", value, path.name)
        result = json.loads((PARENT / "douyin-child-replies-result.json").read_text(encoding="utf-8"))
        self.assertIn("REDACTED", result["signed_url_redacted"])

    def test_hashes_and_reference(self):
        self.assertEqual(sha(PARENT / "signer-response.json"), "485fae77b327d97fb2474a4142d539894a317200479eeffbd47f20298227ecc8")
        self.assertEqual(sha(PARENT / "browser-fetch.json"), "6a84c2cf923720c6285028991d840d9ef7465a8740dff3a97bcd3e28a6cdeade")
        text = REF.read_text(encoding="utf-8")
        for value in ("a5a5d93bd6e62f2f6c60c86a428804aec480efb175098c6d420c7b758205631b",
                      "485fae77b327d97fb2474a4142d539894a317200479eeffbd47f20298227ecc8",
                      "complete=false"):
            self.assertIn(value, text)


if __name__ == "__main__": unittest.main()