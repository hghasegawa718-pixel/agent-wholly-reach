from pathlib import Path
import hashlib, json, unittest
ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "assets/live-receipts-1.6.229/local-life-images-16229"
OBS = RECEIPT / "semantic-observation.json"
REFERENCE = ROOT / "references/local-life-images-1.6.229.md"

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

class LocalLifeImageTests(unittest.TestCase):
    def test_twelve_images_are_hash_bound_and_viewed(self):
        obs = json.loads(OBS.read_text(encoding="utf-8"))
        self.assertTrue(obs["viewed_by_model"])
        self.assertFalse(obs["complete"])
        self.assertEqual(obs["image_count"], 12)
        self.assertEqual(len(obs["images"]), 12)
        for row in obs["images"]:
            image = RECEIPT / row["file"]
            self.assertTrue(image.is_file(), row["file"])
            self.assertEqual(sha(image), row["sha256"])
            self.assertTrue(row["observation"])
        for platform, meta in obs["media_discovery_results"].items():
            path = RECEIPT / meta["file"]
            self.assertEqual(sha(path), meta["sha256"])

    def test_douban_boundary_and_success_kept_separately(self):
        first = json.loads((RECEIPT / "douban/media/media-discovery-result.json").read_text(encoding="utf-8"))
        second = json.loads((RECEIPT / "douban/media2/media-discovery-result.json").read_text(encoding="utf-8"))
        self.assertEqual(sum(1 for r in first["processed"] if r.get("media_acquired")), 0)
        self.assertEqual(sum(1 for r in second["processed"] if r.get("media_acquired")), 4)
        for platform, folder in (("ctrip", "media"), ("mafengwo", "media")):
            d = json.loads((RECEIPT / platform / folder / "media-discovery-result.json").read_text(encoding="utf-8"))
            self.assertEqual(sum(1 for r in d["processed"] if r.get("media_acquired")), 4)

    def test_reference_declares_fix_and_limits(self):
        text = REFERENCE.read_text(encoding="utf-8")
        self.assertIn("HTTP 418", text)
        self.assertIn("https://www.douban.com/", text)
        self.assertIn("ad2390bb42b65d08a3ac7e3b5d08ac756abb1c5ffcf3c699bfa79095f78c4945", text)
        self.assertIn("complete=false", text)

if __name__ == "__main__":
    unittest.main()
