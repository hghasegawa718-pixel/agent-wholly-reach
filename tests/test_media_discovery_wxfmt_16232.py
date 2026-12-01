from pathlib import Path
import sys, tempfile, unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import research_media_discovery_enforce as md

class WxFmtTests(unittest.TestCase):
    def test_qpic_wxfmt_is_direct_media(self):
        u="https://mmbiz.qpic.cn/mmbiz_jpg/abc/640?wx_fmt=jpeg"
        safe,kind=md.clean_url(u)
        self.assertEqual(kind,"direct_media")
        self.assertEqual(safe,u)
    def test_other_query_is_not_media(self):
        safe,kind=md.clean_url("https://mmbiz.qpic.cn/mmbiz_jpg/640?from=appmsg")
        self.assertIsNone(safe)
        self.assertEqual(kind,"not_media")

if __name__=="__main__": unittest.main()
