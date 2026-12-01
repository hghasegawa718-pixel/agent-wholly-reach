from pathlib import Path
import hashlib, json, unittest
ROOT=Path(__file__).resolve().parents[1]
RECEIPT=ROOT/"assets/live-receipts-1.6.232/wechat-mp-images-16232"
OBS=RECEIPT/"semantic-observation.json"
REFERENCE=ROOT/"references/wechat-mp-images-1.6.232.md"

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

class WechatMpImageTests(unittest.TestCase):
    def test_four_images_hash_bound_and_viewed(self):
        obs=json.loads(OBS.read_text(encoding="utf-8"))
        self.assertTrue(obs["viewed_by_model"])
        self.assertFalse(obs["complete"])
        self.assertEqual(len(obs["images"]),4)
        for row in obs["images"]:
            p=RECEIPT/row["file"]
            self.assertTrue(p.is_file(),row["file"])
            self.assertEqual(sha(p),row["sha256"])
            self.assertTrue(row["observation"])
        self.assertEqual(sha(RECEIPT/"media-body3/media-discovery-result.json"),obs["successful_media_discovery_sha256"])

    def test_failed_stages_retained(self):
        obs=json.loads(OBS.read_text(encoding="utf-8"))
        self.assertEqual(len(obs["boundaries"]),3)
        for row in obs["boundaries"]:
            self.assertTrue((RECEIPT/row["result"]).is_file(),row["result"])
        first=json.loads((RECEIPT/"media/media-discovery-result.json").read_text(encoding="utf-8"))
        second=json.loads((RECEIPT/"media-body/media-discovery-result.json").read_text(encoding="utf-8"))
        third=json.loads((RECEIPT/"media-body2/media-discovery-result.json").read_text(encoding="utf-8"))
        success=json.loads((RECEIPT/"media-body3/media-discovery-result.json").read_text(encoding="utf-8"))
        self.assertEqual(sum(1 for r in first["processed"] if r.get("media_acquired")),4)
        self.assertEqual(second["discovered_count"],0)
        self.assertEqual(third["discovered_count"],8)
        self.assertEqual(sum(1 for r in third["processed"] if r.get("media_acquired")),0)
        self.assertEqual(sum(1 for r in success["processed"] if r.get("media_acquired")),4)

    def test_reference_binds_fixes(self):
        text=REFERENCE.read_text(encoding="utf-8")
        self.assertIn("wx_fmt",text)
        self.assertIn("45efe3c8d917fb7c7ab6c64bb8a21b06f7eb58f85e0c7895baa2a255151756ec",text)
        self.assertIn("ad2390bb42b65d08a3ac7e3b5d08ac756abb1c5ffcf3c699bfa79095f78c4945",text)
        self.assertIn("complete=false",text)

if __name__=="__main__": unittest.main()
