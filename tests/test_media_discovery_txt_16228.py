from pathlib import Path
import sys, tempfile, unittest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research_media_discovery_enforce as md

class TextReceiptDiscoveryTests(unittest.TestCase):
    def test_txt_receipt_discovers_direct_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "zhihu.txt").write_text(
                "answer image https://picx.zhimg.com/50/v2-abc_720w.jpg?source=test "
                "and https://pic1.zhimg.com/50/v2-def_720w.png\n", encoding="utf-8")
            rows, scan = md.discover(d, 5)
            self.assertEqual(scan["files_scanned"], 1)
            self.assertEqual(scan["files_skipped"], 0)
            self.assertEqual(len(rows), 2)
            self.assertTrue(all(row["kind"] == "direct_media" for row in rows))
            self.assertTrue(all(row["source_receipt"] == "zhihu.txt" for row in rows))
            self.assertIn("v2-abc_720w.jpg", rows[0]["url"])

if __name__ == "__main__":
    unittest.main()
