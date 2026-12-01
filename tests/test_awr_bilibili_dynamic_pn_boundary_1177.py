import json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'scripts'))
try:
    import research_bilibili_dynamic_pn_boundary as target
except ModuleNotFoundError:
    target=None
R=ROOT/'assets/live-receipts-1.6.177/bilibili-dynamic-pn-boundary/bilibili-dynamic-pn-boundary-result.json'
class BiliPNBoundary1177(unittest.TestCase):
    @unittest.skipIf(target is None or not R.exists(),'DRL dependency scripts or live receipt are not bundled in agent-wholly-reach')
    def test_result_stays_bounded(self):
        data=json.loads(R.read_text(encoding='utf-8'))
        self.assertEqual(data['unique_ids'],20)
        self.assertGreater(data['request_count'],data['unique_ids'])
        self.assertFalse(data['complete']);self.assertFalse(data['cookies_read'])
        self.assertTrue(all(row['sha256'] for row in data['rows']))
if __name__=='__main__':unittest.main()
