from pathlib import Path
import sys, unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import research_media_full_read as rm

class ReaderWxFmtTests(unittest.TestCase):
    def test_qpic_wxfmt_is_image(self):
        self.assertTrue(rm.is_image_url("https://mmbiz.qpic.cn/mmbiz_jpg/abc/0?wx_fmt=jpeg"))
        self.assertFalse(rm.is_image_url("https://mmbiz.qpic.cn/mmbiz_jpg/abc/0?from=appmsg"))
        self.assertTrue(rm.is_image_url("https://example.com/a.jpg?x=1"))

if __name__=="__main__": unittest.main()
