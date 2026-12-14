from pathlib import Path
import hashlib, sys, unittest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research_media_full_read as rm
SCRIPT = _paths.find_script(ROOT, "scripts/research_media_full_read.py")
SCRIPT_SHA256 = "07beccc3f6b1752e0a41545b942e59791533974da21d3a1c79c298e5d0c1ac4f"

class PublicRefererTests(unittest.TestCase):
    def test_script_hash(self):
        self.assertEqual(hashlib.sha256(SCRIPT.read_bytes()).hexdigest(), SCRIPT_SHA256)

    def test_known_cdn_origin(self):
        self.assertEqual(
            rm.http_headers("https://img9.doubanio.com/view/group_topic/small/public/p754088605.jpg")["Referer"],
            "https://www.douban.com/")
        self.assertEqual(
            rm.http_headers("https://picx.zhimg.com/50/v2-abc_720w.jpg")["Referer"],
            "https://www.zhihu.com/")
        self.assertEqual(
            rm.http_headers("https://dimg04.c-ctrip.com/images/a.jpg")["Referer"],
            "https://www.ctrip.com/")

    def test_default_origin(self):
        headers = rm.http_headers("https://public.example.com/a.jpg")
        self.assertEqual(headers["Referer"], "https://public.example.com/")
        self.assertEqual(headers["User-Agent"], "Mozilla/5.0")
        self.assertFalse(any(k.lower() in {"cookie", "authorization", "token"} for k in headers))

if __name__ == "__main__":
    unittest.main()
