"""Offline test for the WeChat Channels anonymous comment boundary probe."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import research_wechat_channels_comment_gate as gate  # noqa: E402


class WeChatCommentGateTests(unittest.TestCase):
    def test_probe_records_handoff_without_a_comment_api(self):
        page = b'<script src="https://res.wx.qq.com/t/feed.js"></script>'
        js = b'if(R==="operate-comment"){window.WeixinJSBridge.invoke("closeWindow")};'
        with tempfile.TemporaryDirectory() as td:
            responses = [
                {"http_status": 200, "raw": page,
                 "final_url": "https://channels.weixin.qq.com/finder-preview/pages/sph?id=AFWYoXF5Bw",
                 "error": None},
                {"http_status": 200, "raw": js, "final_url": "https://res.wx.qq.com/t/feed.js",
                 "error": None},
            ]
            with mock.patch.object(gate, "fetch_bytes", side_effect=lambda *a, **k: responses.pop(0)):
                code = gate.main(["--target", "AFWYoXF5Bw", "--output-dir", td])
            result = json.loads((Path(td) / "wechat-channels-comment-gate-result.json").read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertTrue(result["wechat_comment_handoff_found"])
        self.assertFalse(result["comment_api_found"])
        self.assertFalse(result["complete"])
        self.assertFalse(result["cookies_read"])
        self.assertEqual(result["page_sha256"], hashlib.sha256(page).hexdigest())
        self.assertEqual(len(result["scripts"]), 1)

    def test_invalid_target_is_refused(self):
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(gate, "fetch_bytes") as fetch:
                code = gate.main(["--target", "https://example.com/sph/abc", "--output-dir", td])
        self.assertEqual(code, 2)
        fetch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
