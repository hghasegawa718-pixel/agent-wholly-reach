from pathlib import Path
import hashlib, json, unittest
ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "assets/live-receipts-1.6.230/commerce-images-16230"
OBS = RECEIPT / "semantic-observation.json"
REFERENCE = ROOT / "references/commerce-media-1.6.230.md"

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

class CommerceMediaTests(unittest.TestCase):
    def test_visual_images_hash_bound_and_viewed(self):
        obs = json.loads(OBS.read_text(encoding="utf-8"))
        self.assertTrue(obs["viewed_by_model"])
        self.assertFalse(obs["complete"])
        self.assertEqual(obs["visual_image_count"], 14)
        self.assertEqual(len(obs["visual_images"]), 14)
        for row in obs["visual_images"]:
            image = RECEIPT / row["file"]
            self.assertTrue(image.is_file(), row["file"])
            self.assertEqual(sha(image), row["sha256"])
            self.assertTrue(row["observation"])
        for meta in obs["media_discovery_results"].values():
            self.assertEqual(sha(RECEIPT / meta["file"]), meta["sha256"])

    def test_jd_videos_have_audio_and_asr_receipts(self):
        obs = json.loads(OBS.read_text(encoding="utf-8"))
        self.assertEqual(len(obs["videos"]), 3)
        for row in obs["videos"]:
            self.assertTrue(row["media_sha256"])
            self.assertTrue(row["duration"])
            audio = row["audio"]
            self.assertTrue(audio)
            transcript = RECEIPT / audio["transcript_file"]
            self.assertTrue(transcript.is_file())
            self.assertEqual(sha(transcript), audio["transcript_sha256"])

    def test_reference_keeps_boundaries(self):
        text = REFERENCE.read_text(encoding="utf-8")
        self.assertIn("2026 必吃榜", text)
        self.assertIn("酿造的人", text)
        self.assertIn("同一广告", text)
        self.assertIn("complete=false", text)

if __name__ == "__main__":
    unittest.main()
