"""Offline checks for the anonymous Facebook video route and 1.6.226 receipts."""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research_video_ytdlp as video  # noqa: E402


class FacebookVideoRouteTests(unittest.TestCase):
    def test_facebook_host_registered(self):
        self.assertIn("facebook", video.ALLOWED_HOSTS)

    def test_video_slug_and_watch_url(self):
        self.assertEqual(
            video.canonical_video_url(
                "https://www.facebook.com/FriendsOfNASA/videos/space-123/1342213458040914/"
            ),
            "https://www.facebook.com/FriendsOfNASA/videos/space-123/1342213458040914/",
        )
        self.assertEqual(
            video.canonical_video_url("https://www.facebook.com/watch/?v=123456789012345"),
            "https://www.facebook.com/watch/?v=123456789012345",
        )
        self.assertEqual(
            video.canonical_video_url("https://www.facebook.com/reel/123456789012345/"),
            "https://www.facebook.com/reel/123456789012345/",
        )
        self.assertEqual(
            video.canonical_video_url("https://fb.watch/abc123/"),
            "https://fb.watch/abc123/",
        )

    def test_malformed_facebook_url_rejected(self):
        with self.assertRaises(video.VideoFallbackError):
            video.canonical_video_url("https://www.facebook.com/profile.php?id=1")

    def test_receipts_and_references_have_hashes(self):
        receipts = ROOT / "assets/live-receipts-1.6.226"
        manifest = json.loads((receipts / "receipt-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["version"], "1.6.226")
        self.assertTrue(manifest["files"])
        for relative, expected in manifest["files"].items():
            actual = hashlib.sha256((receipts / relative).read_bytes()).hexdigest()
            self.assertEqual(actual, expected, relative)
        for name in ("facebook-video-media-1.6.226.md",
                     "instagram-loggedout-reply-expansion-1.6.226.md"):
            text = (ROOT / "references" / name).read_text(encoding="utf-8")
            self.assertIn("complete=false", text)
            self.assertIn("Cookie", text)


if __name__ == "__main__":
    unittest.main()
