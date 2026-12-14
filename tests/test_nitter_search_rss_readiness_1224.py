"""Offline check for search-RSS auto readiness and feed-reader UA (1.6.224)."""
import argparse
import email.utils
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

import research_nitter_public as nip  # noqa: E402
import research_nitter_search_rss_1180 as rs  # noqa: E402

NOW = email.utils.format_datetime(
    __import__("datetime").datetime.now(__import__("datetime").timezone.utc), usegmt=True
)
RSS = (
    '<?xml version="1.0"?><rss xmlns:dc="http://purl.org/dc/elements/1.1/"><channel>'
    '<item><title>post</title><dc:creator>@alice</dc:creator><description>public</description>'
    f'<pubDate>{NOW}</pubDate><guid isPermaLink="false">101</guid>'
    '<link>https://nitter.example/alice/status/101</link></item></channel></rss>'
).encode("utf-8")


class SearchRssReadinessTests(unittest.TestCase):
    def test_source_declares_capability_readiness(self):
        source = (_paths.find_script(Path(__file__).resolve().parents[1] / "scripts",
                          "research_nitter_search_rss_1180.py")).read_text(encoding="utf-8")
        self.assertIn("research_nitter_readiness", source)
        self.assertIn('"--ua-family"', source)
        self.assertIn('"user_agent_family"', source)

    def test_auto_selects_search_capable_host_and_uses_reader_ua(self):
        seen = {}

        def fake_fetch(url, opener, timeout, ua_family="auto", response_format="html"):
            seen["ua_family"] = ua_family
            seen["response_format"] = response_format
            return {
                "url": url, "status": 200,
                "content_type": "application/rss+xml",
                "raw": RSS, "error": None,
            }

        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "search"
            args = argparse.Namespace(
                instance="auto", queries="OpenAI", output_dir=str(out),
                proxy=None, timeout=5, pause_seconds="0", insecure_tls=False,
                ua_family="auto",
            )
            with mock.patch.object(rs, "nip") as fake_nip:
                fake_nip.INSTANCE = nip.INSTANCE
                fake_nip.parse_proxy.return_value = None
                fake_nip.make_opener.return_value = object()
                fake_nip.fetch.side_effect = fake_fetch
                fake_nip.parse_rss.side_effect = nip.parse_rss
                fake_nip.classify_error.side_effect = nip.classify_error
                fake_nip.sha256.side_effect = nip.sha256
                with mock.patch("research_nitter_readiness.pick_instance", return_value=(
                    "healthy.example", "reader", {"kind": "capability-readiness"}
                )) as pick:
                    code = rs.run(args)
            result = json.loads((out / "nitter-search-rss-result.json").read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertEqual(result["instance"], "healthy.example")
        self.assertTrue(result["instance_selected_automatically"])
        self.assertEqual(result["user_agent_family"], "reader")
        self.assertEqual(seen, {"ua_family": "reader", "response_format": "rss"})
        self.assertEqual(pick.call_args.args[0], "search")
        self.assertFalse(result["complete"])


if __name__ == "__main__":
    unittest.main()

