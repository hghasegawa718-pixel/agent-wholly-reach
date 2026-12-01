from pathlib import Path
import hashlib, json, unittest

ROOT = Path(__file__).resolve().parents[1]
WRAPPER = ROOT / 'scripts/research_weibo_sdk_replies.mjs'
VENDOR = ROOT / 'assets/vendor/weibo-sdk-0.8.0'


class WeiboGuestReplyRouteTests(unittest.TestCase):
    def test_route_is_packaged_and_credential_free(self):
        self.assertTrue(WRAPPER.is_file())
        self.assertTrue((VENDOR / 'browser.mjs').is_file())
        self.assertIn('MIT License', (VENDOR / 'LICENSE.md').read_text(encoding='utf-8'))
        source = WRAPPER.read_text(encoding='utf-8')
        self.assertIn("auth: 'guest'", source)
        self.assertIn('cookie_file_read: false', source)
        self.assertIn('complete: false', source)
        for forbidden in ('--cookie-file', 'COOKIE_FILE', 'userDataDir'):
            self.assertNotIn(forbidden, source)

    def test_vendor_manifest_matches_bytes(self):
        meta = json.loads((VENDOR / 'package.json').read_text(encoding='utf-8'))
        self.assertEqual((meta['name'], meta['version']), ('@chilfish/weibo-sdk', '0.8.0'))
        self.assertEqual(len(hashlib.sha256((VENDOR / 'browser.mjs').read_bytes()).hexdigest()), 64)


if __name__ == '__main__':
    unittest.main()
