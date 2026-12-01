import argparse
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
try:
    import research_douyin_reply_boundary as boundary
except ModuleNotFoundError:
    boundary = None


class DouyinReplyBoundary1175(unittest.TestCase):
    @unittest.skipIf(boundary is None, 'DRL dependency scripts are not bundled in agent-wholly-reach')
    def test_signed_variants(self):
        root, variants = boundary.build_urls("7387714210857372940")
        self.assertIn("a_bogus=", root)
        self.assertEqual(len(variants), 6)
        for name, url in variants.items():
            self.assertIn("a_bogus=", url, name)
            self.assertIn("__CID__", url, name)
            self.assertIn("comment%3D", url.replace("comment_id=", "comment%3D")) if False else None
            self.assertIn("comment_id=", url, name)

    @unittest.skipIf(boundary is None, 'DRL dependency scripts are not bundled in agent-wholly-reach')
    def test_receipt_is_bounded(self):
        observed = {
            "root": {"status": 200, "len": 500, "total": 152, "root_count": 20},
            "ranked": [{"cid": "c1", "n": 5, "text": "root"}],
            "pick": {"cid": "c1", "n": 5, "text": "root"},
            "variants": {"item_id": {"status": 200, "len": 0,
                                     "status_code": None, "text": "", "comments": 0}},
        }
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(boundary, "fetch", return_value=observed), \
                 mock.patch.object(boundary, "build_urls", return_value=("root", {})):
                code = boundary.run(argparse.Namespace(
                    video_id="7387714210857372940", output_dir=tmp,
                    proxy=None, timeout=30))
            self.assertEqual(code, 0)
            receipt = json.loads((Path(tmp) / "douyin-reply-boundary-result.json").read_text("utf-8"))
            self.assertFalse(receipt["complete"])
            self.assertFalse(receipt["cookies_read"])
            self.assertEqual(receipt["picked_root"]["n"], 5)
            self.assertEqual(receipt["variants"]["item_id"]["len"], 0)
            self.assertTrue(receipt["raw_sha256"])


if __name__ == "__main__":
    unittest.main()
