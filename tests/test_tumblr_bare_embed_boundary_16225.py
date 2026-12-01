"""Offline checks for the Tumblr bare-embed boundary adapter (1.6.225)."""
import argparse
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import research_tumblr_bare_embed_boundary as be  # noqa: E402

SHELL = b'<html><script>{"apiFetchStore":{"API_TOKEN":"SITE_ISSUED_PLACEHOLDER"},"reportingInfo":{"token":"ABC"}}</script></html>'
OEMBED = json.dumps({
    "url": "https://www.tumblr.com/staff/832577330595643392",
    "author_name": "Tumblr Staff", "author_url": "https://www.tumblr.com/staff",
    "provider_name": "Tumblr", "version": "1.0",
}).encode("utf-8")


def response(raw, status=200):
    class R:
        def __init__(self):
            self.status = status
            self.headers = {"Content-Type": "text/html; charset=utf-8"}
        def read(self, limit):
            return raw[:limit]
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
    return R()


class BareEmbedBoundaryTests(unittest.TestCase):
    def test_redaction_uses_placeholder_not_capture_syntax(self):
        clean = be.redact(SHELL)
        text = clean.decode("utf-8")
        self.assertNotIn("SITE_ISSUED_PLACEHOLDER", text)
        self.assertNotIn('"ABC"', text)
        self.assertIn('"API_TOKEN":"<REDACTED>"', text)
        self.assertIn('"token":"<REDACTED>"', text)
        self.assertNotIn("\\1<REDACTED>", text)

    def test_adapter_writes_boundary_receipt_and_redacted_shell(self):
        calls = []
        def fake_fetch(url, opener, timeout):
            calls.append(url)
            if "oembed" in url:
                return {"status": 200, "content_type": "application/json", "raw": OEMBED, "error": None}
            return {"status": 200, "content_type": "text/html; charset=utf-8", "raw": SHELL, "error": None}

        with tempfile.TemporaryDirectory() as td:
            args = argparse.Namespace(
                url="https://www.tumblr.com/post/832577330595643392",
                canonical_url="https://staff.tumblr.com/post/832577330595643392",
                output_dir=str(Path(td) / "out"), proxy=None, timeout=5,
            )
            with mock.patch.object(be, "fetch", side_effect=fake_fetch):
                code = be.run(args)
            out = Path(td) / "out"
            result = json.loads((out / "tumblr-bare-embed-boundary.json").read_text(encoding="utf-8"))
            saved = (out / "embed-v2-redacted.html").read_text(encoding="utf-8")
        self.assertEqual(code, 0)
        self.assertEqual(result["status"], "boundary")
        self.assertEqual(result["barrier"], "BARE_POST_ID_NEEDS_CANONICAL_OR_RUNTIME")
        self.assertFalse(result["static_post_data_present"])
        self.assertTrue(result["token_redacted"])
        self.assertFalse(result["token_persisted"])
        self.assertFalse(result["complete"])
        self.assertNotIn("SITE_ISSUED_PLACEHOLDER", saved)
        self.assertEqual(result["oembed"]["http_status"], 200)
        self.assertEqual(result["oembed"]["resolved_url"], "https://www.tumblr.com/staff/832577330595643392")
        self.assertEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
