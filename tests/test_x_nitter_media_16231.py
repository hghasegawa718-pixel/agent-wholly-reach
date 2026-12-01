from pathlib import Path
import hashlib, json, unittest
ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "assets/live-receipts-1.6.231/x-nitter-media-16231"
OBS = RECEIPT / "semantic-observation.json"
REFERENCE = ROOT / "references/x-nitter-media-1.6.231.md"

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

class XNitterMediaTests(unittest.TestCase):
    def test_twenty_images_and_two_videos_hash_bound(self):
        obs = json.loads(OBS.read_text(encoding="utf-8"))
        self.assertTrue(obs["viewed_by_model"])
        self.assertFalse(obs["complete"])
        self.assertEqual(obs["visual_image_count"], 20)
        self.assertEqual(len(obs["visual_images"]), 20)
        for row in obs["visual_images"]:
            image = RECEIPT / row["file"]
            self.assertTrue(image.is_file(), row["file"])
            self.assertEqual(sha(image), row["sha256"])
            self.assertTrue(row["observation"])
        self.assertEqual(len(obs["videos"]), 2)
        for row in obs["videos"]:
            self.assertTrue(row["media_sha256"])
            self.assertTrue(row["duration"])
            self.assertFalse(row["audio"])
        for meta in obs["media_discovery_results"].values():
            self.assertEqual(sha(RECEIPT / meta["file"]), meta["sha256"])

    def test_reference_declares_duplicate_and_silent_video(self):
        text = REFERENCE.read_text(encoding="utf-8")
        self.assertIn("video.twimg.com", text)
        self.assertIn("画面基本相同", text)
        self.assertIn("均无音轨", text)
        self.assertIn("complete=false", text)

if __name__ == "__main__":
    unittest.main()
