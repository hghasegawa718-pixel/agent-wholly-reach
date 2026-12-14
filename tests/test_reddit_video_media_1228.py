import hashlib
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research_reddit_video_media as rv  # noqa: E402

RECEIPT = ROOT / "assets/live-receipts-1.6.227/reddit-video-adapter-1228b"
REFERENCE = ROOT / "references/reddit-video-media-1.6.227.md"
SCRIPT_SHA256 = "902ee22910b790ab1ebb9c711f805a9712fb9d3fc08e3e7880ffac4f50f8fa83"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class RedditVideoMediaTests(unittest.TestCase):
    def test_input_parsing(self):
        self.assertEqual(
            rv.parse_input("https://www.reddit.com/user/nasa/comments/1wvzqhx/title/"),
            ("post_id", "1wvzqhx"),
        )
        self.assertEqual(
            rv.parse_input("https://v.redd.it/cu7hyeuf93th1"),
            ("media_id", "cu7hyeuf93th1"),
        )
        self.assertEqual(rv.parse_input("https://redd.it/1wvzqhx"), ("post_id", "1wvzqhx"))
        self.assertEqual(rv.parse_input("1wvzqhx"), ("post_id", "1wvzqhx"))
        with self.assertRaises(rv.RedditVideoError):
            rv.parse_input("https://example.com/comments/1wvzqhx/")
        with self.assertRaises(rv.RedditVideoError):
            rv.parse_input("https://user:key@reddit.com/comments/1wvzqhx/")

    def test_signed_values_are_redacted_before_save(self):
        raw = {
            "fallback_url": "https://v.redd.it/abc/CMAF_1080.mp4?source=fallback",
            "dash_url": "https://v.redd.it/abc/DASHPlaylist.mpd?a=SECRET123&v=1&f=sd",
            "hls_url": "https://v.redd.it/abc/HLSPlaylist.m3u8?a=SECRET456&v=1",
        }
        rendered = json.dumps(rv.sanitize_text(raw), ensure_ascii=False)
        self.assertNotIn("SECRET123", rendered)
        self.assertNotIn("SECRET456", rendered)
        self.assertIn("a=REDACTED", rendered)
        self.assertIn("CMAF_1080.mp4", rendered)

    def test_audio_representation_selection(self):
        manifest = b"""<MPD><Period><AdaptationSet mimeType="video/mp4">
          <Representation id="v" bandwidth="900000" width="1920" height="1080">
            <BaseURL>CMAF_1080.mp4</BaseURL></Representation></AdaptationSet>
          <AdaptationSet mimeType="audio/mp4">
          <Representation id="a64" bandwidth="66980" codecs="mp4a.40.2">
            <BaseURL>CMAF_AUDIO_64.mp4</BaseURL></Representation>
          <Representation id="a128" bandwidth="130836" codecs="mp4a.40.2">
            <BaseURL>CMAF_AUDIO_128.mp4</BaseURL></Representation>
          </AdaptationSet></Period></MPD>"""
        rows = rv.audio_representations(manifest)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["representation_id"], "a128")
        self.assertEqual(rows[0]["base_url"], "CMAF_AUDIO_128.mp4")

    def test_live_receipt_is_hash_bound_and_anonymous(self):
        result_path = RECEIPT / "reddit-video-media-result.json"
        observation_path = RECEIPT / "semantic-observation.json"
        self.assertTrue(result_path.is_file())
        self.assertTrue(observation_path.is_file())
        result = json.loads(result_path.read_text(encoding="utf-8"))
        observation = json.loads(observation_path.read_text(encoding="utf-8"))
        self.assertEqual(result["schema"], "research-reddit-video-media-v1")
        self.assertEqual(result["post"]["id"], "1wvzqhx")
        self.assertFalse(result["complete"])
        for key in ("cookies_read", "tokens_read", "browser_profile_read",
                    "challenge_solved", "identity_rotated"):
            self.assertFalse(result[key])
        self.assertEqual(sha(RECEIPT / result["video"]["source"]["file"]),
                         result["video"]["source"]["sha256"])
        self.assertEqual(sha(RECEIPT / result["audio"]["source"]["file"]),
                         result["audio"]["source"]["sha256"])
        self.assertEqual(sha(RECEIPT / result["video"]["reader"]["file"]),
                         result["video"]["reader"]["sha256"])
        self.assertEqual(sha(RECEIPT / result["audio"]["reader"]["file"]),
                         result["audio"]["reader"]["sha256"])
        self.assertEqual(result["video"]["contact_sheet"]["sha256"],
                         observation["contact_sheet_sha256"])
        self.assertTrue(observation["viewed_contact_sheet_by_model"])
        self.assertEqual(observation["receipt_sha256"], sha(result_path))
        self.assertEqual(result["audio"]["audio"]["transcript_sha256"],
                         observation["transcript_sha256"])
        self.assertEqual(sha(_paths.find_script(ROOT, "scripts/research_reddit_video_media.py")), SCRIPT_SHA256)

    def test_reference_declares_route_and_limit(self):
        text = REFERENCE.read_text(encoding="utf-8")
        self.assertIn("/api/posts/ids", text)
        self.assertIn("v.redd.it", text)
        self.assertIn("CMAF_AUDIO_128.mp4", text)
        self.assertIn("complete=false", text)
        self.assertIn(SCRIPT_SHA256, text)
        for path in RECEIPT.rglob("*.json"):
            body = path.read_text(encoding="utf-8", errors="replace")
            self.assertNotIn("SECRET123", body)
            self.assertNotIn("SECRET456", body)


if __name__ == "__main__":
    unittest.main()

