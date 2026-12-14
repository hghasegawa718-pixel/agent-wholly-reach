from pathlib import Path
import hashlib, json, sys, unittest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research_tiktok_signed_comments as adapter
R = ROOT / "assets/live-receipts-1.6.237/tiktok-signed-comments-sweep-16237"
PRIOR = ROOT / "assets/live-receipts-1.6.155/tiktok-direct-window/tiktok-direct-window-result.json"
REF = ROOT / "references/tiktok-cursor-sweep-1.6.237.md"

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

class TikTokCursorSweepTests(unittest.TestCase):
    def test_sweep_result(self):
        result = json.loads((R / "result.json").read_text(encoding="utf-8"))
        self.assertEqual(result["video_id"], "7304809083817774382")
        self.assertEqual(result["comment_scan"]["mode"], "fixed_cursor_sweep")
        self.assertEqual(result["comment_scan"]["stride"], 50)
        self.assertEqual(result["comment_scan"]["last_nonempty_cursor"], 2700)
        self.assertEqual(result["comment_scan"]["empty_streak_at_stop"], 5)
        self.assertEqual(result["comment_pages"], 60)
        self.assertGreaterEqual(result["comments_read"], 2400)
        self.assertGreaterEqual(result["reply_roots_targeted"], 100)
        self.assertGreaterEqual(result["replies_read"], 180)
        self.assertIsNone(result["comments_error"])
        self.assertEqual(result["reply_errors"], 0)
        self.assertFalse(result["complete"])

    def test_new_roots_over_prior(self):
        result = json.loads((R / "result.json").read_text(encoding="utf-8"))
        prior = json.loads(PRIOR.read_text(encoding="utf-8"))
        new_ids = {row["id"] for row in result["comments"]}
        old_ids = {row["id"] for row in prior["comments"]}
        self.assertEqual(len(new_ids), result["comments_read"])
        self.assertGreaterEqual(len(new_ids - old_ids), 80)
        self.assertGreaterEqual(len(old_ids - new_ids), 20)

    def test_hashes_and_reference(self):
        self.assertEqual(sha(R / "result.json"), "ab81e662e67819d6f2c2cddab2d435befdc9a6321ece2f742754d42a3d144de9")
        self.assertEqual(sha(R / "pages.ndjson"), "96391fd10e531326296983a03cd92690a3da575074c84174fb1387971abe29bf")
        self.assertEqual(sha(PRIOR), "bbd9ef904f90536b4c202351c299f215cf88761a0abaaba54d21c075bd57434d")
        text = REF.read_text(encoding="utf-8")
        for value in ("fixed_cursor_sweep", "2483", "88 条", "complete=false"):
            self.assertIn(value, text)

    def test_receipts_redacted(self):
        text = (R / "pages.ndjson").read_text(encoding="utf-8")
        for token in ("msToken=", "X-Dynosaur", "X-Gnarly", "a_bogus=", "Cookie:"):
            self.assertNotIn(token, text)
        result = json.loads((R / "result.json").read_text(encoding="utf-8"))
        self.assertFalse(result["token_read"])
        self.assertFalse(result["cookie_file_read"])
        self.assertFalse(result["proxy_rotation"])

    def test_legacy_mode_still_in_source(self):
        source = (_paths.find_script(ROOT, "scripts/research_tiktok_signed_comments.py")).read_text(encoding="utf-8")
        self.assertIn('"--no-sweep"', source)
        self.assertIn("legacy_has_more", source)
        self.assertIn("fixed_cursor_sweep", source)

if __name__ == "__main__": unittest.main()
