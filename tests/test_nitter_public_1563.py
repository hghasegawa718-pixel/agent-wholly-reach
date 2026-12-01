"""Offline checks for the anonymous Nitter public X adapter (1.5.63)."""

import argparse
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

import research_nitter_public as nip  # noqa: E402


def tweet_block(status_id, author, text, stats=True):
    stat_html = (
        '<div class="tweet-stats">'
        '<span class="tweet-stat"><div class="icon-container"><span class="icon-comment" title=""></span> 7</div></span>'
        '<span class="tweet-stat"><div class="icon-container"><span class="icon-heart" title=""></span> 12</div></span>'
        '</div>' if stats else ''
    )
    return (
        f'<div class="timeline-item " data-username="{author}">'
        f'<a class="tweet-link" href="/{author}/status/{status_id}#m"></a>'
        '<div class="tweet-body">'
        '<div class="tweet-header"><span class="tweet-date"><a href="#" title="Nov 18, 2026  6:54 AM UTC">3h</a></span></div>'
        f'<div class="tweet-content media-body" dir="auto">{text}</div>'
        f'{stat_html}</div></div>'
    )


HTML_PAGE_1 = (
    '<html><body><div class="timeline">'
    + tweet_block("111", "alice", "first &amp; public")
    + tweet_block("222", "bob", "second post")
    + '</div><div class="show-more"><a href="?f=tweets&amp;q=test&amp;cursor=abc123">Load more</a></div></body></html>'
)
HTML_PAGE_2 = (
    '<html><body><div class="timeline">'
    + tweet_block("222", "bob", "second post")
    + tweet_block("333", "carol", "third post")
    + '</div></body></html>'
)
STATUS_HTML = (
    '<html><body><div class="main-tweet">'
    + tweet_block("999", "dana", "main status").replace('class="timeline-item "', 'class="tweet"')
    + '</div><div class="timeline">'
    + tweet_block("1000", "erin", "a public reply")
    + '</div></body></html>'
)
RSS_XML = '''<?xml version="1.0"?>
<rss xmlns:dc="http://purl.org/dc/elements/1.1/"><channel>
<item><title>RT by @NASA: hello</title><dc:creator>@Space_Station</dc:creator>
<description>&lt;p&gt;hello &amp; welcome&lt;/p&gt;</description>
<pubDate>Wed, 18 Nov 2026 06:54:56 GMT</pubDate><guid isPermaLink="false">555</guid>
<link>https://nitter.example/Space_Station/status/555#m</link></item>
</channel></rss>'''


def fetched(raw, status=200, content_type="text/html;charset=utf-8"):
    return {
        "url": "https://nitter.example/test", "status": status,
        "content_type": content_type, "raw": raw, "error": None,
    }


class NitterPublicTests(unittest.TestCase):
    def test_html_items_and_cursor(self):
        items = nip.parse_html(HTML_PAGE_1)
        self.assertEqual([i["id"] for i in items], ["111", "222"])
        self.assertEqual(items[0]["text"], "first & public")
        self.assertEqual(items[0]["metrics"]["replies"], 7)
        self.assertEqual(
            nip.extract_cursor(HTML_PAGE_1), "?f=tweets&q=test&cursor=abc123"
        )

    def test_status_page_keeps_main_tweet_first(self):
        items = nip.parse_html(STATUS_HTML, include_main=True)
        self.assertEqual(items[0]["id"], "999")
        self.assertTrue(items[0]["is_main_tweet"])
        self.assertEqual(items[1]["id"], "1000")

    def test_rss_items(self):
        items = nip.parse_rss(RSS_XML.encode("utf-8"))
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["id"], "555")
        self.assertEqual(items[0]["author"], "Space_Station")
        self.assertEqual(items[0]["text"], "hello & welcome")

    def test_bot_check_is_classified_after_html_unescape(self):
        page = "<html><title>Making sure you&#39;re not a bot!</title></html>"
        self.assertEqual(
            nip.classify_error(fetched(page.encode("utf-8")), page), "BOT_CHECK"
        )

    def test_rate_limit_is_classified(self):
        page = "too many requests"
        self.assertEqual(
            nip.classify_error(fetched(b"", status=429), page), "RATE_LIMITED"
        )

    def test_initial_routes_include_rss_suffix(self):
        args = argparse.Namespace(
            mode="timeline", format="rss", instance="nitter.example",
            handle="NASA", query=None, filter="tweets",
            post_id=None, status_url=None,
        )
        self.assertEqual(nip.initial_url(args)[0], "https://nitter.example/NASA/rss")
        args.mode = "search"
        args.query = "OpenAI"
        self.assertEqual(
            nip.initial_url(args)[0],
            "https://nitter.example/search/rss?f=tweets&q=OpenAI",
        )

    def test_proxy_validation_rejects_credentials(self):
        self.assertIsNone(nip.parse_proxy(None))
        self.assertEqual(nip.parse_proxy("http://127.0.0.1:7890"), "http://127.0.0.1:7890")
        with self.assertRaises(ValueError):
            nip.parse_proxy("http://user:pass@127.0.0.1:7890")

    def test_bounded_paging_deduplicates_and_writes_receipts(self):
        responses = [
            fetched(HTML_PAGE_1.encode("utf-8")),
            fetched(HTML_PAGE_2.encode("utf-8")),
        ]
        with tempfile.TemporaryDirectory() as td:
            output = Path(td) / "nitter"
            args = argparse.Namespace(
                mode="search", output_dir=str(output),
                instance="nitter.example", format="html",
                handle=None, query="test", filter="tweets",
                post_id=None, status_url=None, pages=2,
                page_delay=0, timeout=5, proxy=None, insecure_tls=False,
                ua_family="auto",
            )
            with mock.patch.object(nip, "fetch", side_effect=responses):
                code = nip.run(args)
            result = __import__("json").loads(
                (output / "result.json").read_text(encoding="utf-8")
            )
            self.assertEqual(code, 0)
            self.assertEqual(result["pages_read"], 2)
            self.assertEqual(result["unique_status_ids"], 3)
            self.assertEqual(result["stop_reason"], "END_OF_PUBLIC_WINDOW")
            self.assertFalse(result["complete"])
            self.assertFalse(result["proxy_tls_verification_disabled"])
            self.assertTrue((output / "page-001.html").is_file())
            self.assertTrue((output / "page-002.json").is_file())
            result_text = (output / "result.json").read_text("utf-8").lower()
            self.assertNotIn('"cookie":', result_text)
            self.assertNotIn('"authorization":', result_text)


    def test_default_page_budget_is_20(self):
        captured = {}
        original = nip.run
        nip.run = lambda args: (captured.update(vars(args)) or 0)
        try:
            code = nip.main(["--mode", "search", "--query", "OpenAI",
                             "--output-dir", "C:/tmp/unused-nitter-1572"])
            self.assertEqual(code, 0)
            self.assertEqual(captured["pages"], 20)
        finally:
            nip.run = original


if __name__ == "__main__":
    unittest.main()

