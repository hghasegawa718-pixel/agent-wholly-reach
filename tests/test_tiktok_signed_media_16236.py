import pytest
from pathlib import Path
import hashlib, json, re, sys, unittest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research_tiktok_signed_media as media
R = ROOT / "assets/live-receipts-1.6.236/tiktok-signed-media-16236-v2"
REF = ROOT / "references/tiktok-signed-media-1.6.236.md"

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

class TikTokSignedMediaTests(unittest.TestCase):
    def test_live_result(self):
        result = json.loads((R / "result.json").read_text(encoding="utf-8"))
        self.assertEqual(result["video_id"], "7304809083817774382")
        self.assertEqual(result["selected_quality"]["quality"], "540p")
        self.assertEqual(result["media_file"]["bytes"], 3880722)
        self.assertEqual(result["captions"]["status"], "ok")
        self.assertEqual(result["captions"]["segment_count"], 37)
        self.assertEqual(result["media_full_read"]["frames"], 6)
        self.assertTrue(result["media_full_read"]["audio"])
        self.assertTrue(result["semantic_review_required"])
        self.assertFalse(result["complete"])
        for key in ("cookie_file_read","token_read","browser_profile_read","captcha_solved",
                    "identity_rotation","proxy_rotation"):
            self.assertFalse(result[key])

    def test_media_and_hashes(self):
        self.assertEqual(sha(R / "result.json"), "b62754b0e06b2dd041a4a6c4c2a6c1d848b0f968907f3f55f28f716189008b96")
        self.assertEqual(sha(R / "downloaded/signed-video.mp4"), "3a42053d0da15be6ca11d745af5368a2c87c723baa9242cd8a36d04e35e5835a")
        self.assertEqual(sha(R / "signed-metadata.json"), "929ac609a702a46a23f63e4c4c8bea06d92fd674b22956c8bee8d3d5704ec0f1")
        self.assertEqual(sha(R / "signed-captions.json"), "968b887e76fb9c3e0415013a2e58b9c7642de202c6b4722f8b7e1d522b56b8cd")
        self.assertEqual(sha(R / "media-read/media-full-read-result.json"), "19f3adcb15385dfe8f339b61016872dc66c27de9cef2ab7a44a0420f5fed5990")
        self.assertEqual(sha(R / "semantic-review.json"), "b4deb2d3fbe9ed8fa308c0f3571a9f9e2da0f5612b4d337817ca326c58c8784c")

    def test_no_signed_urls_or_session_values(self):
        for rel in ("result.json", "manifest.json", "signed-metadata.json",
                    "signed-captions.json", "semantic-review.json"):
            text = (R / rel).read_text(encoding="utf-8")
            for token in ("play_link", "X-Dynosaur", "X-Gnarly", "msToken=", "Cookie:", "a_bogus="):
                self.assertNotIn(token, text, rel)

    @pytest.mark.skip(reason='requires historical visual-review assets not shipped in the checkout')
    def test_visual_review_files_exist(self):
        read = json.loads((R / "media-read/media-full-read-result.json").read_text(encoding="utf-8"))
        visual = read.get("visual_review") or {}
        self.assertTrue(visual.get("required"))
        self.assertGreaterEqual(len(visual.get("images") or []), 7)
        for row in visual["images"]:
            self.assertTrue(Path(row["absolute_path"]).is_file(), row["file"])
        semantic = json.loads((R / "semantic-review.json").read_text(encoding="utf-8"))
        self.assertEqual(semantic["contact_sheet_sha256"], "7c695cc72115ac51dec60d22720f8499a4bfcea92eeb5434208413bc787782db")
        self.assertEqual(len(semantic["images_viewed"]), 7)

    def test_reference_contains_bounds(self):
        text = REF.read_text(encoding="utf-8")
        for value in ("3a42053d0da15be6ca11d745af5368a2c87c723baa9242cd8a36d04e35e5835a",
                      "37 段", "complete=false", "本地文件描述符"):
            self.assertIn(value, text)

    def test_metadata_projection(self):
        projected = media.project_metadata({
            "id": "123", "description": "d",
            "author": {"id": "9", "profile_picture": "https://cdn.invalid/signed?msToken=abc"},
            "video": {"width": 576, "height": 1024,
                      "qualities": [{"quality": "540p", "play_link": "https://signed.invalid"}]},
            "music": {"id": "m", "title": "t"},
        })
        self.assertEqual(projected["video"]["qualities"][0]["quality"], "540p")
        self.assertNotIn("play_link", json.dumps(projected))
        self.assertNotIn("abc", json.dumps(projected))

    def test_choose_quality(self):
        doc = {"video": {"qualities": [
            {"quality": "1080p", "size_bytes": 90000000, "play_link": "a"},
            {"quality": "540p", "size_bytes": 3880722, "play_link": "b"},
        ]}}
        self.assertEqual(media.choose_quality(doc, 80 * 1024 * 1024)["quality"], "540p")

if __name__ == "__main__": unittest.main()
