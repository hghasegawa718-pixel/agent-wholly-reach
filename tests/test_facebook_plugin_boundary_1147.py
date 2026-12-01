"""Offline checks for the anonymous Facebook comment-plugin boundary (1.6.147)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import research_facebook_comment_plugin_boundary as fb  # noqa: E402

SHELL = b'''<html class="no_svg no_js"><body class="plugin">
<script>envFlush({"ajaxpipe_token":"AXzfVxlWXBV6YLMDsaQQ","no_cookies":1});</script>
<script nonce="q9XmsZza">ServerJSQueue.add({"require":[["XCommentsPluginController"]]});</script>
<script>var lsd="LSD0p4kZ1Q"; var jazoest=21987;</script>
</body></html>'''


class FacebookPluginBoundaryTests(unittest.TestCase):
    def test_proxy_must_be_credential_free(self):
        self.assertEqual(fb.parse_proxy("127.0.0.1:7890"), "http://127.0.0.1:7890")
        with self.assertRaises(ValueError):
            fb.parse_proxy("http://user:pass@127.0.0.1:7890")
        with self.assertRaises(ValueError):
            fb.parse_proxy("socks5://127.0.0.1:7890")

    def test_shell_classification(self):
        result = fb.classify_plugin(SHELL)
        self.assertTrue(result["degraded_shell"])
        self.assertEqual(result["markers"]["comment_body_markers"], 0)

    def test_sanitize_removes_token_like_values(self):
        clean, count = fb.sanitize(SHELL)
        text = clean.decode("utf-8")
        self.assertGreaterEqual(count, 3)
        for secret in ("AXzfVxlWXBV6YLMDsaQQ", "q9XmsZza", "LSD0p4kZ1Q"):
            self.assertNotIn(secret, text)
        self.assertIn("[REDACTED]", text)

    def test_probe_writes_only_sanitized_receipts(self):
        graph = {"url": "https://graph.facebook.com/comments/?ids=x", "final_url": None,
                 "http_status": 400, "content_type": "", "raw": b"", "error": "HTTPError: 400"}
        plugin = {"url": "https://www.facebook.com/plugins/comments.php?href=x",
                  "final_url": "https://www.facebook.com/plugins/feedback.php?href=x",
                  "http_status": 200, "content_type": "text/html", "raw": SHELL, "error": None}
        with tempfile.TemporaryDirectory() as td:
            output = Path(td) / "receipt"
            with mock.patch.object(fb, "fetch", side_effect=[graph, plugin]):
                result = fb.probe(fb.DEFAULT_POST, output, 5, None)
            receipt = json.loads((output / "result.json").read_text("utf-8"))
            self.assertEqual(receipt["boundary"], fb.BOUNDARY)
            self.assertFalse(receipt["available"])
            self.assertFalse(receipt["complete"])
            self.assertEqual(receipt["comments"], [])
            self.assertEqual(receipt["attempts"], 2)
            names = sorted(p.name for p in output.iterdir())
            self.assertEqual(names, [
                "graph-comments.json", "graph-comments.sanitized.empty",
                "plugin-comments.json", "plugin-comments.sanitized.html", "result.json",
            ])
            saved = (output / "plugin-comments.sanitized.html").read_bytes()
            self.assertNotEqual(saved, SHELL)
            self.assertNotIn(b"AXzfVxlWXBV6YLMDsaQQ", saved)
            self.assertEqual(receipt["rows"][1]["original_raw_sha256"], fb.sha256(SHELL))
            self.assertEqual(receipt["rows"][1]["sanitized_sha256"], fb.sha256(saved))
            self.assertGreater(receipt["rows"][1]["redaction_count"], 0)
            self.assertNotIn('"cookie"', (output / "result.json").read_text("utf-8").lower())

    def test_rejects_non_facebook_url(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):
                fb.probe("https://example.com/post/1", Path(td) / "x", 5, None)


if __name__ == "__main__":
    unittest.main()
