import json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'scripts'))
try:
    import research_dianping_review_boundary as target
except ModuleNotFoundError:
    target=None
R=ROOT/'assets/live-receipts-1.6.177/dianping-review-boundary/dianping-review-boundary-result.json'
class DianpingBoundary1177(unittest.TestCase):
    @unittest.skipIf(target is None or not R.exists(),'DRL dependency scripts or live receipt are not bundled in agent-wholly-reach')
    def test_result_stays_bounded(self):
        data=json.loads(R.read_text(encoding='utf-8'))
        self.assertEqual(len(data['rows']),5)
        self.assertEqual(data['rows'][-1]['http_status'],403)
        self.assertFalse(data['complete']);self.assertFalse(data['cookies_read'])
        self.assertTrue(all(row['sha256'] for row in data['rows']))
if __name__=='__main__':unittest.main()
