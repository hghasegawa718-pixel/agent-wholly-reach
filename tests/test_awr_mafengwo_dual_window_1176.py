import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
try:
    import research_mafengwo_poi_comments as adapter
except ModuleNotFoundError:
    adapter = None

RECEIPT = ROOT / "assets/live-receipts-1.6.176/mafengwo-dual-window-1190/mafengwo-poi-comments-result.json"


class MafengwoDualWindow1176(unittest.TestCase):
    @unittest.skipIf(adapter is None, "DRL dependency scripts are not bundled in agent-wholly-reach")
    def test_default_types_are_disjoint_windows(self):
        self.assertEqual(adapter.DEFAULT_TYPES, "0,1")

    @unittest.skipIf(not RECEIPT.exists(), "DRL live receipt is not bundled in agent-wholly-reach")
    def test_live_receipt_is_bounded(self):
        data = json.loads(RECEIPT.read_text(encoding="utf-8"))
        self.assertGreaterEqual(data["unique_reviews"], 150)
        self.assertFalse(data["complete"])
        self.assertFalse(data["cookies_read"])
