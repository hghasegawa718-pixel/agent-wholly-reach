from pathlib import Path
import hashlib, json, sys, unittest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research_x_xcrap as xr
RECEIPTS = ROOT / "assets/live-receipts-1.6.233"
SEARCH = RECEIPTS / "xcrap-search-16233"
ADAPTER = RECEIPTS / "xcrap-adapter-16233"
REPLIES = RECEIPTS / "xcrap-adapter-replies-16233"
UNIFAPI = RECEIPTS / "unifapi-boundary-16233"
REFERENCE = ROOT / "references/x-xcrap-1.6.233.md"

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

class XCrapTests(unittest.TestCase):
    def test_live_search_and_replies_receipts(self):
        for directory, mode, count, digest in (
            (ADAPTER, "search", 20, "eeb7b7681d6edc4854619d883c2d16e8ffd1616eb883da458a4e7b6fddcbf44b"),
            (REPLIES, "replies", 31, "58d57b762b266a22e9226820c84b0a5758a08b1ccddf816b14b4a9b30d3e3144"),
        ):
            raw = directory / "api-response.json"
            self.assertTrue(raw.is_file())
            self.assertEqual(sha(raw), digest)
            result = json.loads((directory / f"x-xcrap-{mode}-result.json").read_text(encoding="utf-8"))
            self.assertEqual(result["http_status"], 200)
            self.assertEqual(result["sha256"], digest)
            self.assertEqual(result["item_count"], count)
            self.assertFalse(result["complete"])
            self.assertFalse(result["cookies_read"])
            self.assertFalse(result["tokens_read"])
            self.assertFalse(result["browser_profile_used"])
            self.assertEqual(result["automatic_retries"], 0)

    def test_video_downloaded_and_viewed(self):
        obs = json.loads((RECEIPTS / "xcrap-media-observation-16233.json").read_text(encoding="utf-8"))
        self.assertTrue(obs["viewed_by_model"])
        self.assertFalse(obs["complete"])
        video = RECEIPTS / obs["video"]["file"]
        sheet = RECEIPTS / obs["contact_sheet"]["file"]
        self.assertEqual(sha(video), obs["video"]["sha256"])
        self.assertEqual(video.stat().st_size, obs["video"]["bytes"])
        self.assertEqual(sha(sheet), obs["contact_sheet"]["sha256"])
        self.assertEqual(len(obs["observed_content"]), 4)
        probe = json.loads((RECEIPTS / obs["ffprobe"]["file"]).read_text(encoding="utf-8"))
        kinds = {s["codec_type"] for s in probe["streams"]}
        self.assertIn("video", kinds)
        self.assertIn("audio", kinds)

    def test_paywall_boundary_recorded_without_login(self):
        data = json.loads((UNIFAPI / "boundary.json").read_text(encoding="utf-8"))
        self.assertEqual(data["http_status"], 402)
        self.assertEqual(sha(UNIFAPI / "api-response.json"), data["sha256"])
        self.assertFalse(data["authenticated"])
        self.assertFalse(data["complete"])

    def test_adapter_validation_and_projection(self):
        class A: pass
        a = A()
        a.mode = "search"; a.query = "AI"; a.feed = "top"; a.since = None
        a.until = None; a.cursor = None; a.url = None; a.sort = "top"
        a.max_tweets = 5; a.handle = None; a.count = 20; a.exclude_replies = True
        a.media_only = False
        self.assertEqual(xr.build_params(a), {"q": "AI", "feed": "top"})
        payload = {"tweets": [{"id": "1", "text": "hi", "author": {"screen_name": "x"},
                               "metrics": {"likes": 2}, "media": [{"type": "video", "url": "https://example.invalid/v"}]}]}
        items = xr.items_from(payload, "search")
        self.assertEqual(items[0]["author_handle"], "x")
        self.assertEqual(items[0]["metrics"]["likes"], 2)
        self.assertEqual(items[0]["media"][0]["type"], "video")

    def test_reference_binds_hashes(self):
        text = REFERENCE.read_text(encoding="utf-8")
        for value in ("eeb7b7681d6edc4854619d883c2d16e8ffd1616eb883da458a4e7b6fddcbf44b",
                      "58d57b762b266a22e9226820c84b0a5758a08b1ccddf816b14b4a9b30d3e3144",
                      "aa27be1483ec27391328cbcfd2d91397d629747e479e6131faef29f8fd739918",
                      "c244e2ba0dea20e8133ebbceee37a76be7a3e9bc2a47740979401e14b1934707",
                      "complete=false"):
            self.assertIn(value, text)

if __name__ == "__main__": unittest.main()