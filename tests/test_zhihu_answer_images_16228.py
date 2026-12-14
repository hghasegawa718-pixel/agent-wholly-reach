from pathlib import Path
import hashlib, json, unittest

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "assets/live-receipts-1.6.228/zhihu-answer-images-16228"
RESULT = RECEIPT / "media/media-discovery-result.json"
OBS = RECEIPT / "semantic-observation.json"
REFERENCE = ROOT / "references/zhihu-answer-images-1.6.228.md"
SCRIPT = _paths.find_script(ROOT, "scripts/research_media_discovery_enforce.py")
SCRIPT_SHA256 = "31748b3c32d78f7569e787abfef87168d7f45edcaf3d50484243dca54356330c"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ZhihuAnswerImageTests(unittest.TestCase):
    def test_script_fix_hash(self):
        self.assertEqual(sha(SCRIPT), SCRIPT_SHA256)

    def test_live_receipt_hash_chain(self):
        self.assertTrue(RESULT.is_file())
        self.assertTrue(OBS.is_file())
        data = json.loads(RESULT.read_text(encoding="utf-8"))
        obs = json.loads(OBS.read_text(encoding="utf-8"))
        self.assertEqual(data["schema"], "research-media-discovery-enforce-v1")
        self.assertEqual(data["scan"]["files_scanned"], 1)
        self.assertEqual(data["discovered_count"], 6)
        self.assertEqual(data["processed_count"], 6)
        self.assertFalse(data["complete"])
        for key in ("cookies_read", "tokens_read", "browser_profile_read", "challenge_solved", "identity_rotated"):
            self.assertFalse(data[key])
        acquired = [row for row in data["processed"] if row.get("media_acquired")]
        self.assertEqual(len(acquired), 5)
        self.assertEqual(len(obs["images"]), 5)
        self.assertTrue(obs["viewed_by_model"])
        self.assertEqual(obs["media_discovery_result_sha256"], sha(RESULT))
        for row in obs["images"]:
            media_result = RECEIPT / "media" / row["output_dir"] / "media-full-read-result.json"
            self.assertTrue(media_result.is_file(), row["output_dir"])
            self.assertTrue(row["observation"])
            self.assertIn("https://pic", row["url"])
            image = RECEIPT / "media" / row["output_dir"] / row["file"]
            self.assertEqual(sha(image), row["sha256"])

    def test_reference_and_redaction(self):
        text = REFERENCE.read_text(encoding="utf-8")
        self.assertIn("too many values to unpack", text)
        self.assertIn(SCRIPT_SHA256, text)
        self.assertIn("complete=false", text)
        for path in RECEIPT.rglob("*.json"):
            body = path.read_text(encoding="utf-8", errors="replace")
            self.assertNotIn("cookie=", body.lower())
            self.assertNotIn("authorization", body.lower())


if __name__ == "__main__":
    unittest.main()
