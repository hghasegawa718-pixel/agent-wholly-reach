from pathlib import Path
import hashlib, json, re, sys, unittest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research_tiktok_signed_comments as signed
R = ROOT / "assets/live-receipts-1.6.235/tiktok-signed-comments-16235"
REF = ROOT / "references/tiktok-signed-comments-1.6.235.md"
VENDOR = ROOT / "assets/vendor/omkar-tiktok-scraper-1.0"

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

class TikTokSignedTests(unittest.TestCase):
    def test_live_result_shape(self):
        result = json.loads((R / "result.json").read_text(encoding="utf-8"))
        self.assertEqual(result["video_id"], "7304809083817774382")
        self.assertEqual(result["root_hint"], 2947)
        self.assertEqual(result["comment_pages"], 9)
        self.assertGreaterEqual(result["comments_read"], 400)
        self.assertGreaterEqual(result["replies_read"], 70)
        self.assertIsNone(result["comments_error"])
        self.assertEqual(result["reply_errors"], 0)
        self.assertFalse(result["complete"])
        self.assertFalse(result["cookie_file_read"])
        self.assertFalse(result["token_read"])
        self.assertFalse(result["browser_profile_read"])
        self.assertFalse(result["proxy_rotation"])
        self.assertFalse(result["identity_rotation"])

    def test_direct_boundary(self):
        boundary = json.loads((R / "direct-boundary.json").read_text(encoding="utf-8"))
        self.assertFalse(boundary["proxy_used"])
        self.assertIn("TikTokUpstreamError", boundary["error"])

    def test_receipts_have_no_signed_values(self):
        text = (R / "pages.ndjson").read_text(encoding="utf-8")
        for token in ("X-Dynosaur", "X-Gnarly", "msToken=", "Cookie:", "verifyFp=", "a_bogus="):
            self.assertNotIn(token, text)

    def test_vendored_signer_integrity(self):
        self.assertTrue((VENDOR / "LICENSE").is_file())
        self.assertTrue((VENDOR / "NOTICE.md").is_file())
        self.assertTrue((VENDOR / "tiktok/signer.py").is_file())
        self.assertTrue((VENDOR / "tiktok/fetch.py").is_file())
        aggregate = hashlib.sha256(b"".join(sorted(p.read_bytes() for p in VENDOR.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc")))
        self.assertEqual(aggregate.hexdigest(), "abe57119b186a6faa4593a611de98aa62ae0fbef5b4cc51c7102519444be9e9a")
        self.assertNotIn("test_", " ".join(p.name for p in VENDOR.rglob("*") if p.is_file()))

    def test_hashes_and_reference(self):
        self.assertEqual(sha(R / "result.json"), "fcd861fccf6cfb47c267670c663f2952ce9f87ecef3c151cc548fa409c111541")
        self.assertEqual(sha(R / "pages.ndjson"), "ef895df967a1434d0815b2c230fae2c7fe2ed062ba856fe487d43e0a2914c035")
        self.assertEqual(sha(R / "direct-boundary.json"), "627616092f49c7170a5061a0012b2dc1607924f6f42da5074b77f53b459a66ee")
        text = REF.read_text(encoding="utf-8")
        for value in ("127209e86ae663e2427baf171b8f92933fa12d02", "2947", "14 条真实回复节点", "complete=false"):
            self.assertIn(value, text)

    def test_projection_and_ref_helpers(self):
        row = signed.project({"id": 123, "text": "hi", "user": {"id": 9, "avatar": "secret"}})
        self.assertEqual(row["id"], "123")
        self.assertEqual(row["author"]["id"], "9")
        self.assertNotIn("avatar", row["author"])
        ref = signed.video_ref("https://www.tiktok.com/@u/video/7304809083817774382", signed)
        self.assertEqual(ref, {"id": "7304809083817774382"})

if __name__ == "__main__": unittest.main()

