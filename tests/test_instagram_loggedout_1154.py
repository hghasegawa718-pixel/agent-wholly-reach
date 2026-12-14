import json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import research_instagram_loggedout_comments as m

class InstagramLoggedout1154(unittest.TestCase):
    def test_vendor_asset_and_license_present(self):
        asset=ROOT/'assets/instagram-loggedout-1.6.154'
        self.assertTrue((asset/'instagram_scraper.py').is_file())
        self.assertIn('MIT License',(asset/'LICENSE').read_text('utf-8'))
        meta=json.loads((asset/'SOURCE.json').read_text('utf-8'))
        self.assertEqual(meta['license'],'MIT')

    def test_post_and_proxy_validation(self):
        self.assertEqual(m.POST_RE.match('https://www.instagram.com/p/DfajF1zvsbl/').group(1),'DfajF1zvsbl')
        self.assertIsNone(m.POST_RE.match('https://example.com/p/abc'))
        self.assertTrue(m.PROXY_RE.match('http://127.0.0.1:7890'))
        self.assertIsNone(m.PROXY_RE.match('http://user:pass@127.0.0.1:7890'))

    def test_result_shape_has_no_credentials(self):
        r=m.build_result('DfajF1zvsbl',2,[{'id':'1','text':'a'},{'id':'2','text':'b'}],
                         [{'edges':2,'response_sha256':'x'}],False)
        self.assertEqual(r['unique_comments'],2)
        self.assertFalse(r['complete'])
        self.assertFalse(r['user_credentials_read'])
        self.assertFalse(r['cookies_read'])
        self.assertFalse(r['browser_profile_read'])
        self.assertFalse(r['licensed_route'])

    def test_adapter_exposes_no_cookie_flag(self):
        text=(_paths.find_script(ROOT, "scripts/research_instagram_loggedout_comments.py")).read_text('utf-8')
        self.assertNotIn('--cookie',text)
        self.assertNotIn('add_argument("--token"',text)

if __name__=='__main__':unittest.main()
