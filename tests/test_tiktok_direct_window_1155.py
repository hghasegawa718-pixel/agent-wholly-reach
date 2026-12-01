import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import research_tiktok_direct_window as m

class TiktokDirectWindow1155(unittest.TestCase):
    def test_proxy_and_id_validation(self):
        self.assertTrue(m.PROXY_RE.match('http://127.0.0.1:7890'))
        self.assertIsNone(m.PROXY_RE.match('http://user:pass@127.0.0.1:7890'))
        self.assertTrue('1988' in m.LIST or m.LIST.endswith('/api/comment/list/'))

    def test_result_shape(self):
        r=m.build_result('7304809083817774382',
            [{'id':'1','text':'a'},{'id':'2','text':'b'}],
            [{'page':1,'rows':2,'raw_sha256':'x'}],2750,'empty_batch',True)
        self.assertEqual(r['unique_comments'],2)
        self.assertEqual(r['total_hint'],2750)
        self.assertEqual(r['stop'],'empty_batch')
        self.assertFalse(r['complete'])
        self.assertFalse(r['user_credentials_read'])
        self.assertFalse(r['cookies_read'])

    def test_no_cookie_flag(self):
        text=(Path(__file__).resolve().parents[1]/'scripts/research_tiktok_direct_window.py').read_text('utf-8')
        self.assertNotIn('--cookie',text)
        self.assertNotIn('--token',text)

if __name__=='__main__':unittest.main()
