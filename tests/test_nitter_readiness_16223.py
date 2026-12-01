import tempfile, unittest
"""Offline checks for per-capability Nitter readiness (1.6.223)."""
import datetime
import email.utils
import json
import sys
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

import research_nitter_public as nip  # noqa: E402
import research_nitter_readiness as nr  # noqa: E402

NOW = email.utils.format_datetime(
    datetime.datetime.now(datetime.timezone.utc), usegmt=True
)


def rss(status_id, pub=NOW):
    return (
        '<?xml version="1.0"?><rss xmlns:dc="http://purl.org/dc/elements/1.1/">'
        '<channel><item><title>post</title><dc:creator>@alice</dc:creator>'
        f'<description>public</description><pubDate>{pub}</pubDate>'
        f'<guid isPermaLink="false">{status_id}</guid>'
        f'<link>https://nitter.example/alice/status/{status_id}</link>'
        '</item></channel></rss>'
    ).encode("utf-8")


CHALLENGE = b"""<!DOCTYPE html><html><head><title>Gandalf</title></head>
<body><h1>Gandalf is checking your connection</h1>
<p>Protected by Gandalf</p></body></html>"""


def fetched(raw, url, content_type="application/rss+xml"):
    return {"url": url, "status": 200, "content_type": content_type,
            "raw": raw, "error": None}


class HeaderOpener:
    def __init__(self):
        self.headers = None

    def open(self, request, timeout=None):
        self.headers = dict(request.header_items())
        class Response:
            status = 200
            headers = {"Content-Type": "application/rss+xml"}
            def read(self, limit):
                return b""
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
        return Response()


class ReadinessTests(unittest.TestCase):
    def test_challenge_html_is_bot_check_not_parse_error(self):
        got = nip.classify_error(
            fetched(CHALLENGE, "https://host/search/rss", "text/html"),
            CHALLENGE.decode("utf-8"),
        )
        self.assertEqual(got, "BOT_CHECK")

    def test_user_agent_families(self):
        self.assertEqual(nip.user_agent_for("rss", "auto"), nip.RSS_USER_AGENT)
        self.assertEqual(nip.user_agent_for("html", "auto"), nip.USER_AGENT)
        self.assertEqual(nip.user_agent_for("rss", "browser"), nip.USER_AGENT)
        opener = HeaderOpener()
        nip.fetch("https://example.test/feed", opener, 5, "auto", "rss")
        self.assertIn("Miniflux", opener.headers["User-agent"])

    def test_capability_health_is_independent(self):
        responses = {
            "https://host-a.example/Reuters/rss": fetched(rss("101"), "https://host-a.example/Reuters/rss"),
            "https://host-a.example/search/rss?f=tweets&q=OpenAI": fetched(
                CHALLENGE, "https://host-a.example/search/rss?f=tweets&q=OpenAI", "text/html"
            ),
            "https://host-b.example/Reuters/rss": fetched(rss("102"), "https://host-b.example/Reuters/rss"),
            "https://host-b.example/search/rss?f=tweets&q=OpenAI": fetched(
                rss("103"), "https://host-b.example/search/rss?f=tweets&q=OpenAI"
            ),
        }
        with mock.patch.object(nip, "fetch", side_effect=lambda url, *a, **k: responses[url]):
            result = nr.probe_all(
                ["timeline", "search"], ["host-a.example", "host-b.example"],
                {"timeline": "Reuters", "search": None},
                {"timeline": None, "search": "OpenAI"}, None,
                None, False, 5, Path(tempfile.mkdtemp()), "reader", "rss", True, 24,
            )
        health = result["healthy_by_capability"]
        self.assertEqual(health["timeline"], ["host-a.example", "host-b.example"])
        self.assertEqual(health["search"], ["host-b.example"])
        search_rows = [row for row in result["rows"] if row["capability"] == "search"]
        self.assertEqual(search_rows[0]["classification"], "BOT_CHECK")
        self.assertFalse(search_rows[0]["healthy"])
        self.assertTrue(search_rows[1]["healthy"])
        self.assertFalse(result["complete"])

    def test_stale_canary_is_not_healthy(self):
        old = email.utils.format_datetime(
            datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=3),
            usegmt=True,
        )
        with mock.patch.object(nip, "fetch", return_value=fetched(rss("201", old), "https://host/rss")):
            result = nr.probe_all(
                ["timeline"], ["host.example"],
                {"timeline": "Reuters"}, {"timeline": None}, None,
                None, False, 5, Path(tempfile.mkdtemp()), "reader", "rss", True, 24,
            )
        self.assertEqual(result["healthy_by_capability"]["timeline"], [])
        row = result["rows"][0]
        self.assertGreater(row["newest_age_hours"], 24)
        self.assertFalse(row["healthy"])


if __name__ == "__main__":
    unittest.main()
