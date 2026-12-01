"""Offline checks for anonymous Nitter instance discovery (1.6.146)."""
import argparse
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

import research_nitter_instances as ni  # noqa: E402
import research_nitter_public as nip  # noqa: E402
import research_nitter_readiness as nr  # noqa: E402

RSS = '''<?xml version="1.0"?>
<rss xmlns:dc="http://purl.org/dc/elements/1.1/"><channel>
<item><title>post one</title><dc:creator>@alice</dc:creator>
<description>public text</description><guid isPermaLink="false">101</guid>
<link>https://nitter.example/alice/status/101#m</link></item>
</channel></rss>'''.encode("utf-8")


def fetched(raw, status=200):
    return {"url": "https://nitter.example/alice/rss", "status": status,
            "content_type": "application/rss+xml", "raw": raw, "error": None}


class NitterInstanceTests(unittest.TestCase):
    def test_candidate_parsing(self):
        self.assertEqual(ni.parse_instances(None), list(ni.CANDIDATES))
        self.assertEqual(ni.parse_instances("a.example,b.example"), ["a.example", "b.example"])
        with self.assertRaises(ValueError):
            ni.parse_instances("https://a.example")
        with self.assertRaises(ValueError):
            ni.parse_instances("a.example,a.example")

    def test_probe_records_failure_and_chooses_working_instance(self):
        responses = [fetched(b"forbidden", status=403), fetched(RSS)]
        with tempfile.TemporaryDirectory() as td:
            output = Path(td) / "discovery"
            opener = nip.make_opener(None, False)
            with mock.patch.object(nip, "fetch", side_effect=responses):
                result = ni.probe_instances(["a.example", "b.example"], "alice", opener, 5, output)
            self.assertEqual(result["selected_instance"], "b.example")
            self.assertEqual([r["usable"] for r in result["instances"]], [False, True])
            self.assertEqual(result["instances"][0]["classification"], "ACCESS_DENIED")
            self.assertFalse(result["complete"])
            self.assertEqual((output / "instance-02.json").stat().st_size > 0, True)
            text = (output / "result.json").read_text("utf-8").lower()
            self.assertNotIn('"cookie":', text)
            self.assertNotIn('"authorization":', text)

    def test_auto_mode_selects_instance_and_keeps_bounded_result(self):
        discovery = {
            "schema": ni.SCHEMA, "selected_instance": "b.example",
            "usable_instances": ["b.example"], "complete": False,
        }
        with tempfile.TemporaryDirectory() as td:
            args = argparse.Namespace(
                mode="timeline", output_dir=str(Path(td) / "run"),
                instance="auto", format="rss", handle="alice", query=None,
                filter="tweets", post_id=None, status_url=None, pages=1,
                page_delay=0, timeout=5, proxy=None, insecure_tls=False, ua_family="auto",
            )
            with mock.patch.object(nr, "pick_instance", return_value=("b.example", "reader", discovery)), \
                 mock.patch.object(nip, "fetch", return_value=fetched(RSS)):
                code = nip.run(args)
            result = json.loads((Path(td) / "run/result.json").read_text("utf-8"))
        self.assertEqual(code, 0)
        self.assertEqual(result["instance"], "b.example")
        self.assertTrue(result["instance_selected_automatically"])
        self.assertEqual(result["instance_discovery_receipt"], "instance-discovery/result.json")
        self.assertFalse(result["complete"])

    def test_auto_requires_handle_or_query(self):
        with tempfile.TemporaryDirectory() as td:
            args = argparse.Namespace(
                mode="search", output_dir=str(Path(td) / "run"),
                instance="auto", format="rss", handle=None, query=None,
                filter="tweets", post_id=None, status_url=None, pages=1,
                page_delay=0, timeout=5, proxy=None, insecure_tls=False, ua_family="auto",
            )
            with self.assertRaises(ValueError):
                nip.run(args)

    def test_query_route_is_used_for_search_discovery(self):
        with tempfile.TemporaryDirectory() as td:
            output = Path(td) / "discovery"
            with mock.patch.object(nip, "fetch", return_value=fetched(RSS)) as fetch:
                result = ni.probe_instances(
                    ["a.example"], None, nip.make_opener(None, False), 5, output,
                    query="OpenAI agent",
                )
            self.assertEqual(
                fetch.call_args.args[0],
                "https://a.example/search/rss?f=tweets&q=OpenAI%20agent",
            )
            self.assertEqual(result["selector"]["query"], "OpenAI agent")
            self.assertEqual(result["selected_instance"], "a.example")
            self.assertFalse(result["complete"])

    def test_auto_search_uses_query_without_handle(self):
        with tempfile.TemporaryDirectory() as td:
            args = argparse.Namespace(
                mode="search", output_dir=str(Path(td) / "run"),
                instance="auto", format="rss", handle=None, query="OpenAI",
                filter="tweets", post_id=None, status_url=None, pages=1,
                page_delay=0, timeout=5, proxy=None, insecure_tls=False, ua_family="auto",
            )
            with mock.patch.object(nr, "pick_instance", return_value=("b.example", "reader", {})) as pick, \
                 mock.patch.object(nip, "fetch", return_value=fetched(RSS)):
                code = nip.run(args)
            self.assertEqual(pick.call_args.args[0], "search")
            self.assertEqual(pick.call_args.args[5], Path(td) / "run/instance-discovery")
            result = json.loads((Path(td) / "run/result.json").read_text("utf-8"))
            self.assertEqual(code, 0)
            self.assertEqual(result["instance"], "b.example")
            self.assertFalse(result["complete"])


if __name__ == "__main__":
    unittest.main()
