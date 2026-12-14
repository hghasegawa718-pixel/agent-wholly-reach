"""Generic article extraction: any URL -> clean text, via trafilatura.

Why this matters: every existing route is platform-specific. If the URL is a blog, a docs
page, a wiki, a forum thread or a university page, `get` had nothing to offer. This closes
that gap as a last-resort route.

Measured 2026-11-29 (trafilatura 2.4.0, no browser, proxy for overseas):
    wikipedia RAG article   276 KB html -> 18,284 chars, title correct
    github repo page        423 KB html -> 10,790 chars, title correct
    arxiv abs page           42 KB html ->  3,040 chars, title correct
    python json docs        116 KB html -> 25,022 chars, title correct
    hacker news item          6 KB html ->    341 chars (nav only; comment layout defeats it)

Deliberately NOT replacing platform routes: measured on a WeChat article, our own
wechat_mp_article produced 3,004 chars of pure body text while trafilatura's "rich" output
was 3,326 chars that included a YAML front-matter block — the body was equivalent, and its
extracted date (2024-09-26) was wrong by five months against the page's own
`var ct = 1741148529` (2025-03-05). So: use it for pages we cannot handle, not for ones we can.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent
for _p in [_ROOT] + [q for q in _ROOT.rglob("*") if q.is_dir()]:
    _s = str(_p)
    if _s not in _sys.path:
        _sys.path.insert(0, _s)
import _paths


import argparse
import datetime
import html as _html
from html.parser import HTMLParser
import ipaddress
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


class _StdlibHTMLArticleExtractor(HTMLParser):
    """Zero-dependency HTML -> clean article text & metadata fallback when trafilatura is absent."""

    _SKIP = frozenset({"script", "style", "noscript", "svg", "template", "iframe", "canvas", "nav", "header", "footer", "aside", "form"})
    _BLOCK = frozenset({"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "td", "th", "section", "article", "blockquote", "pre", "br", "hr", "dt", "dd"})

    # id/class markers that identify the real article body on sites which do not
    # use <main>/<article> (Wikipedia uses div#mw-content-text, many CMSs use
    # id="content", class="article-body", ...).
    _MAIN_IDS = frozenset({
        "mw-content-text", "content", "article-body", "articleBody", "post-content",
        "entry-content", "main-content", "story-body", "article-content",
    })
    _MAIN_CLASS_HINTS = ("mw-parser-output", "article-body", "post-content", "entry-content", "articlecontent")
    # Navigation/chrome marked by id/class rather than tag name (Wikipedia nav is
    # plain <div>s, so tag-based _SKIP alone cannot remove it).
    _SKIP_CLASS_HINTS = (
        "mw-navigation", "mw-head", "mw-footer", "navbox", "sidebar", "navbar",
        "site-navigation", "site-header", "site-footer", "breadcrumb", "menu",
        "advert", "ad-container", "social-links", "toc", "portal", "searchbox",
    )

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        # Stack of (tag, is_chrome, is_main, in_body_block) for open non-void tags.
        # A stack is required because chrome/main can be marked by id/class on a
        # plain <div>, so a single tag-based depth counter cannot close them.
        self._stack: list[tuple[str, bool, bool, bool]] = []
        self._in_title = False
        self.title_parts: list[str] = []
        self.meta: dict[str, str] = {}
        self.main_chunks: list[str] = []
        self.body_chunks: list[str] = []

    @property
    def _skip_depth(self) -> int:
        return sum(1 for _, chrome, _, _ in self._stack if chrome)

    @property
    def _in_main_depth(self) -> int:
        return sum(1 for _, _, main, _ in self._stack if main)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if t == "title":
            self._in_title = True
        elif t == "meta":
            key = (attr_map.get("name") or attr_map.get("property") or "").lower()
            content = attr_map.get("content", "").strip()
            if key and content and key not in self.meta:
                self.meta[key] = content
        node_id = attr_map.get("id", "")
        classes = attr_map.get("class", "").lower()
        # Root containers must never be treated as chrome: Vector's <html> carries
        # classes like "vector-feature-language-in-header..." that match a hint,
        # and marking it chrome suppressed the entire document (main/body = 0).
        root_tag = t in ("html", "body")
        is_chrome = (
            not root_tag
            and (
                t in self._SKIP
                or any(h in node_id.lower() for h in self._SKIP_CLASS_HINTS)
                or any(h in classes for h in self._SKIP_CLASS_HINTS)
            )
        )
        is_main = (
            not is_chrome
            and (
                t in ("main", "article")
                or attr_map.get("role", "").lower() == "main"
                or node_id in self._MAIN_IDS
                or any(h in classes for h in self._MAIN_CLASS_HINTS)
            )
        )
        in_block = t in self._BLOCK
        if t not in HTMLParser.CDATA_CONTENT_ELEMENTS and t not in {"br", "hr", "img", "input", "meta", "link", "source", "wbr", "col", "area", "base", "embed", "param", "track"}:
            self._stack.append((t, is_chrome, is_main, in_block))
        if self._skip_depth == 0 and in_block:
            sep = "\n\n" if t in ("p", "h1", "h2", "h3", "h4", "h5", "h6", "article", "section", "blockquote", "pre") else "\n"
            self.body_chunks.append(sep)
            if self._in_main_depth > 0:
                self.main_chunks.append(sep)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self._in_title = False
        # Pop the nearest matching open tag.
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i][0] == t:
                _, _, _, in_block = self._stack[i]
                del self._stack[i:]
                if self._skip_depth == 0 and in_block:
                    self.body_chunks.append("\n")
                    if self._in_main_depth > 0:
                        self.main_chunks.append("\n")
                break

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)
        if self._skip_depth == 0 and data:
            # MediaWiki/Parsoid emits long CSS rule blobs as CHARACTER DATA inside
            # the article (e.g. ".mw-parser-output .hlist dl,...{...}").  They can
            # consume the whole 2000-char preview and push real prose out of view.
            # Drop any data node that looks like a stylesheet rule block.
            stripped = data.lstrip()
            if ("{" in data and "}" in data) and (
                stripped.startswith((".mw-", "@media", ".mw-parser-output"))
                or stripped.startswith((".", "#", "@"))
                and re.search(r"\{[^}]*:[^}]*\}", data)
            ):
                data = ""
            if data:
                self.body_chunks.append(data)
                if self._in_main_depth > 0:
                    self.main_chunks.append(data)

    @staticmethod
    def _clean(chunks: list[str]) -> str:
        raw = _html.unescape("".join(chunks))
        lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in raw.splitlines()]
        out: list[str] = []
        blank = False
        for ln in lines:
            # Parsoid injects CSS rules as text nodes inside mw-parser-output,
            # often several concatenated on one line, e.g.
            # ".mw-parser-output .hatnote{...}.mw-parser-output div.hatnote{...}".
            # Strip every "<selector>{...}" run; keep any remaining prose.
            if ln and "{" in ln and "}" in ln and re.search(r"[.#@][\w-][\w .:#>\[\]=\"'+~@-]*\{[^}]*\}", ln):
                ln = re.sub(r"[.#@][\w-][\w .:#>\[\]=\"'+~@-]*\{[^}]*\}", "", ln).strip()
                if not ln:
                    continue
            if not ln:
                if out and not blank:
                    out.append("")
                    blank = True
            else:
                out.append(ln)
                blank = False
        return "\n".join(out).strip()

    def extract(self, min_chars: int = 200) -> tuple[str, dict[str, str]]:
        main_txt = self._clean(self.main_chunks)
        body_txt = self._clean(self.body_chunks)
        # Prefer the semantic main/article region whenever it has real content;
        # only fall back to the whole body when main is empty/too short.  Picking
        # the longer of the two used to let nav-heavy bodies (Wikipedia) override
        # a valid main region.
        chosen = main_txt if len(main_txt) >= min_chars else body_txt
        meta_out = {
            "title": re.sub(r"\s+", " ", "".join(self.title_parts)).strip() or self.meta.get("og:title", ""),
            "author": self.meta.get("author", "") or self.meta.get("article:author", ""),
            "sitename": self.meta.get("og:site_name", ""),
            "description": self.meta.get("description", "") or self.meta.get("og:description", ""),
        }
        return chosen, meta_out


def stdlib_extract(html_text: str, min_chars: int = 200) -> tuple[str, dict[str, str]]:
    parser = _StdlibHTMLArticleExtractor()
    parser.feed(html_text)
    parser.close()
    return parser.extract(min_chars=min_chars)

SCHEMA = "research-generic-article-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
_BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".home.arpa", ".localdomain")


def is_safe_public_url(url: str) -> bool:
    """Block loopback, private/link-local IPs, non-HTTP schemes, and internal hosts (SSRF guard)."""
    try:
        parsed = urllib.parse.urlsplit((url or "").strip())
    except ValueError:
        return False
    if parsed.scheme not in ("http", "https") or parsed.username is not None or parsed.password is not None:
        return False
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host or host == "localhost" or any(host.endswith(s) for s in _BLOCKED_SUFFIXES):
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    if all(part.isdigit() for part in host.split(".")):
        return False
    return "." in host


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def fetch(url: str, proxy: str, timeout: int) -> tuple[int | None, str]:
    # Tier 0: curl_cffi with a real Chrome TLS/JA3/HTTP2 fingerprint.  Many
    # sites block urllib/requests on transport fingerprint (403/429) while a
    # browser fingerprint passes.  Optional + fail-open: falls back to urllib
    # below when the lib is absent or the request fails.  (curl_cffi is MIT,
    # pip-installable; measured 2026-12-01 from GitHub candidate research.)
    if os.environ.get("AWR_NO_CURL_CFFI", "").lower() not in ("1", "true", "yes"):
        try:
            from curl_cffi import requests as _creq  # type: ignore[import-not-found]
            # Rotate transport fingerprints: sites that block one browser's
            # TLS/JA3 signature often pass another's.  AWR_IMPERSONATE lets an
            # operator pin/override the chain (comma-separated, first wins).
            chain = [p.strip() for p in os.environ.get("AWR_IMPERSONATE", "chrome,safari,firefox").split(",") if p.strip()]
            for prof in chain:
                kwargs: dict[str, object] = {"impersonate": prof, "timeout": timeout}
                if proxy:
                    kwargs["proxies"] = {"http": proxy, "https": proxy}
                try:
                    resp = _creq.get(url, **kwargs)
                except Exception:
                    continue
                if resp.status_code == 200 and resp.content:
                    charset = resp.encoding or "utf-8"
                    try:
                        return resp.status_code, resp.content.decode(charset, "replace")
                    except LookupError:
                        return resp.status_code, resp.content.decode("utf-8", "replace")
                if resp.status_code in (403, 429):
                    # Respect Retry-After briefly before trying the next profile.
                    try:
                        time.sleep(min(3.0, max(0.3, float(resp.headers.get("Retry-After", "0.5")))))
                    except (TypeError, ValueError):
                        pass
                    continue
                return resp.status_code, ""
        except Exception:
            pass  # curl_cffi unavailable or failed -> stdlib urllib below
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8",
        })
        with opener.open(req, timeout=timeout) as r:
            raw = r.read(5_000_000)
            charset = r.headers.get_content_charset() or "utf-8"
            try:
                return r.status, raw.decode(charset, "replace")
            except LookupError:
                return r.status, raw.decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:
        return None, type(e).__name__


def scrapling_extract(url: str, timeout: int, proxy: str = "") -> tuple[str, str]:
    """Optional 5th tier: Scrapling stealth fetch (TLS impersonation / JS).

    Needs SCRAPLING_PYTHON set to a venv python. No-op otherwise, so the default chain
    stays dependency-free.
    """
    import os
    py = os.environ.get("SCRAPLING_PYTHON", "").strip()
    if not py or not Path(py).is_file():
        return "", "scrapling not configured (SCRAPLING_PYTHON unset)"
    import sys as _sys
    script = Path(__file__).with_name("research_scrapling.py")
    if not script.is_file():
        return "", "scrapling adapter missing"
    import subprocess
    import tempfile
    with tempfile.TemporaryDirectory(prefix="awr-scrap-") as td:
        out = Path(td)
        cmd = [_sys.executable, "-X", "utf8", str(script),
               "--url", url, "--output-dir", str(out), "--mode", "js",
               "--python", py, "--timeout", str(timeout)]
        if proxy:
            cmd += ["--proxy", proxy]
        try:
            subprocess.run(cmd, capture_output=True, timeout=timeout + 60)
        except Exception as e:
            return "", f"scrapling {type(e).__name__}"
        receipt = out / "scrapling-result.json"
        if not receipt.is_file():
            return "", "scrapling no receipt"
        try:
            data = json.loads(receipt.read_text(encoding="utf-8"))
        except Exception:
            return "", "scrapling bad receipt"
        items = data.get("items") or []
        text = str(items[0].get("text") or "") if items else ""
        return text, f"scrapling {data.get('text_chars', 0)} chars"


def nodriver_extract(url: str, proxy: str, timeout: int) -> tuple[str, str]:
    """Optional 6th tier: real headless Chrome via nodriver (AGPL-3.0).

    Subprocess-isolated so the AGPL component stays outside the plugin core.
    Only runs when AWR_NODRIVER=1 is explicitly set; returns raw HTML which the
    caller passed through stdlib_extract.  Defeats JS challenges / fingerprint
    blocks that plain HTTP cannot.
    """
    if os.environ.get("AWR_NODRIVER", "").lower() not in ("1", "true", "yes"):
        return "", "nodriver disabled (AWR_NODRIVER unset)"
    script = Path(__file__).with_name("research_nodriver.py")
    if not script.is_file():
        return "", "nodriver adapter missing"
    import subprocess
    import tempfile
    with tempfile.TemporaryDirectory(prefix="awr-nodriver-") as td:
        cmd = [sys.executable, "-X", "utf8", str(script), "--url", url,
               "--output-dir", td, "--timeout", str(timeout)]
        if proxy:
            cmd += ["--proxy", proxy]
        try:
            subprocess.run(cmd, capture_output=True, timeout=timeout + 90)
        except Exception as exc:
            return "", f"nodriver {type(exc).__name__}"
        receipt = Path(td) / "nodriver-result.json"
        if not receipt.is_file():
            return "", "nodriver no receipt"
        try:
            data = json.loads(receipt.read_text(encoding="utf-8"))
        except Exception:
            return "", "nodriver bad receipt"
        if not data.get("ok"):
            return "", f"nodriver {str(data.get('error', {}).get('code', 'no_data'))[:40]}"
        html = str(data.get("text") or "")
        return html, f"nodriver {data.get('chars', 0)} chars"


def firecrawl_extract(url: str, timeout: int) -> tuple[str, str]:
    """Optional 4th tier via a self-hosted Firecrawl REST API.

    Returns (markdown, note). Only used when FIRECRAWL_URL is set in the environment;
    otherwise it is a no-op, so the default 3-tier chain is untouched.
    """
    import os
    base = os.environ.get("FIRECRAWL_URL", "").strip()
    if not base:
        return "", "firecrawl not configured (FIRECRAWL_URL unset)"
    try:
        import json
        import urllib.request
        body = json.dumps({"url": url, "formats": ["markdown"]}).encode()
        req = urllib.request.Request(
            base.rstrip("/") + "/v2/scrape", data=body,
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            doc = json.loads(r.read(1_000_000).decode("utf-8", "replace"))
        if not doc.get("success"):
            return "", str(doc.get("error") or doc.get("code") or "firecrawl failed")[:120]
        md = str((doc.get("data") or {}).get("markdown") or "")
        return md, f"firecrawl {len(md)} chars"
    except Exception as e:
        return "", f"firecrawl {type(e).__name__}: {str(e)[:60]}"


def jina_extract(url: str, proxy: str, timeout: int) -> tuple[str, str]:
    """Read a page through r.jina.ai. Returns (text, note).

    Costs one HTTP round trip and no local browser. Measured 1.7s on Wikipedia with zero
    navigation markers and full body coverage.
    """
    target = "https://r.jina.ai/" + url
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    try:
        req = urllib.request.Request(target, headers={
            "User-Agent": UA, "Accept": "text/plain", "X-Return-Format": "markdown"})
        with opener.open(req, timeout=timeout) as r:
            body = r.read(3_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return "", f"jina HTTP {e.code}"
    except Exception as e:
        return "", f"jina {type(e).__name__}"

    # Jina prefixes a small header block; the body starts after "Markdown Content:"
    marker = "Markdown Content:"
    if marker in body:
        body = body.split(marker, 1)[1]
    body = body.strip()
    # a page that only produced UI chrome is not a win
    chrome = ("Report comment", "Need auto-translation?", "URL Source:")
    if body and sum(1 for c in chrome if c in body) >= 2:
        return "", "jina returned page chrome, not content"
    return body, "ok"


def crawl4ai_extract(url: str, proxy: str, timeout: int) -> tuple[str, str]:
    """Run the page through a real browser. Returns (markdown, note).

    Only reached when plain HTTP produced too little text, because the browser costs seconds
    and a Chrome process.
    """
    try:
        import os
        os.environ.setdefault("CRAWL4AI_NO_CLOUD_NOTICE", "1")
        from crawl4ai import (AsyncWebCrawler, BrowserConfig, CrawlerRunConfig,
                              CacheMode, DefaultMarkdownGenerator)
        from crawl4ai.content_filter_strategy import PruningContentFilterLXML
    except ImportError as exc:
        return "", f"crawl4ai unavailable: {type(exc).__name__}"

    import asyncio

    async def run() -> tuple[str, str]:
        browser_kwargs: dict[str, Any] = {"headless": True, "verbose": False}
        if proxy:
            browser_kwargs["proxy"] = proxy
        browser = BrowserConfig(**browser_kwargs)
        cfg = CrawlerRunConfig(
            cache_mode=CacheMode.BYPASS,
            page_timeout=timeout * 1000,
            markdown_generator=DefaultMarkdownGenerator(
                content_filter=PruningContentFilterLXML(
                    threshold=0.48, threshold_type="fixed", min_word_threshold=0)),
        )
        async with AsyncWebCrawler(config=browser) as crawler:
            result = await crawler.arun(url=url, config=cfg)
            if not getattr(result, "success", False):
                return "", f"browser fetch failed: {str(getattr(result, 'error_message', ''))[:80]}"
            md = result.markdown
            fit = getattr(md, "fit_markdown", "") or ""
            if not fit:
                fit = getattr(md, "raw_markdown", "") or ""
            return fit, "ok"

    try:
        return asyncio.run(run())
    except Exception as exc:
        return "", f"browser error: {type(exc).__name__}: {str(exc)[:70]}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--proxy", default="")
    ap.add_argument("--timeout", type=int, default=40)
    ap.add_argument("--min-chars", type=int, default=200,
                    help="below this the page is probably JS-rendered or a shell")
    ap.add_argument("--jina-min", type=int, default=0,
                    help="minimum chars for the Jina tier to count as success "
                         "(default: 2x --min-chars, because Jina does not run JS "
                         "and can return pure chrome)")
    ap.add_argument("--no-js", action="store_true",
                    help="skip the browser fallback for pages that need JavaScript")
    ap.add_argument("--favor-recall", action="store_true",
                    help="keep more text (precision is the default)")
    args = ap.parse_args(argv)

    try:
        import trafilatura  # type: ignore[import-not-found]
    except ImportError:
        trafilatura = None
    # Shared extraction tier: research_extract owns the vendored trafilatura stack
    # (vendor/runtime/extract). Importing it keeps one implementation of the
    # precision/recall + metadata logic instead of a private copy.
    try:
        import research_extract as _extract_tier
    except Exception:  # noqa: BLE001
        _extract_tier = None

    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    if not is_safe_public_url(args.url):
        blocked = {
            "schema": SCHEMA,
            "retrieved_at": utc_now(),
            "status": "failed",
            "url": args.url,
            "http_status": None,
            "items": [],
            "rows_returned": 0,
            "stop_reason": "ACCESS_DENIED",
            "error": {"code": "UNSAFE_URL", "hint": "private, loopback, or non-HTTP URLs are blocked"},
        }
        (out / "generic-article-result.json").write_text(
            json.dumps(blocked, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "stop_reason": "ACCESS_DENIED", "error": "UNSAFE_URL"}, ensure_ascii=True))
        return 2

    started = datetime.datetime.now(datetime.timezone.utc)
    status, html = fetch(args.url, args.proxy, args.timeout)
    elapsed = (datetime.datetime.now(datetime.timezone.utc) - started).total_seconds()

    rows: list[dict[str, Any]] = []
    note = ""
    text = ""
    title = author = sitename = desc = ""
    extractor_used = "trafilatura" if trafilatura is not None else "stdlib_html"
    if status == 200 and html:
        if _extract_tier is not None:
            try:
                t_title, t_text = _extract_tier.extract(
                    html, url=args.url, fmt="text",
                    favor_precision=not args.favor_recall)
                text, title = t_text or "", t_title or ""
            except Exception:  # noqa: BLE001
                text = ""
            if len(text) < args.min_chars and trafilatura is not None:
                # fall back to the local trafilatura call when the shared tier came back thin
                text = trafilatura.extract(
                    html, include_comments=False, include_tables=True,
                    favor_precision=not args.favor_recall) or ""
                meta = trafilatura.extract_metadata(html)
                title = (meta.title if meta else "") or ""
        elif trafilatura is not None:
            text = trafilatura.extract(
                html, include_comments=False, include_tables=True,
                favor_precision=not args.favor_recall) or ""
            meta = trafilatura.extract_metadata(html)
            title = (meta.title if meta else "") or ""
            author = (meta.author if meta else "") or ""
            sitename = (meta.sitename if meta else "") or ""
            desc = (meta.description if meta else "") or ""
        if len(text) < args.min_chars:
            stext, smeta = stdlib_extract(html, min_chars=args.min_chars)
            if len(stext) > len(text):
                text = stext
                extractor_used = "stdlib_html"
            title = title or smeta.get("title", "")
            author = author or smeta.get("author", "")
            sitename = sitename or smeta.get("sitename", "")
            desc = desc or smeta.get("description", "")
    else:
        note = f"fetch failed: {status or html}"

    # Fallback across tiers 2-5 both when HTTP 200 returned a thin JS shell AND when
    # plain urllib was blocked/challenged (e.g. HTTP 403/429/503 or transport error).
    if len(text) < args.min_chars and not args.no_js and status != 404:
        thin_chars = len(text)
        prefix = f"plain HTTP {status or html}" if status != 200 else f"plain HTTP gave only {thin_chars} chars"
        # tier 2: remote reader, no local browser
        jtext, jnote = jina_extract(args.url, args.proxy, args.timeout)
        jina_min = args.jina_min or (args.min_chars * 2)
        if jtext and len(jtext) < jina_min:
            jnote = f"{len(jtext)} chars, below the {jina_min}-char bar"
        if jtext and len(jtext) >= jina_min:
            text = jtext
            extractor_used = "jina"
            note = f"{prefix}; jina reader recovered {len(jtext)}"
        else:
            # tier 3: a real browser
            md, js_note = crawl4ai_extract(args.url, args.proxy, args.timeout)
            if md and len(md) >= args.min_chars:
                text = md
                extractor_used = "crawl4ai"
                note = f"{prefix}; jina: {jnote}; browser recovered {len(md)}"
            else:
                # optional 4th tier: self-hosted Firecrawl, only if configured
                fc_text, fc_note = firecrawl_extract(args.url, args.timeout)
                if fc_text and len(fc_text) >= args.min_chars:
                    text = fc_text
                    extractor_used = "firecrawl"
                    note = f"{prefix}; jina: {jnote}; browser: {js_note}; firecrawl recovered {len(fc_text)}"
                else:
                    # optional 5th tier: Scrapling stealth (TLS/JS), only if configured
                    sc_text, sc_note = scrapling_extract(args.url, args.timeout, proxy=args.proxy)
                    if sc_text and len(sc_text) >= args.min_chars:
                        text = sc_text
                        extractor_used = "scrapling"
                        note = (f"{prefix}; jina: {jnote}; browser: {js_note}; "
                                f"firecrawl: {fc_note}; scrapling recovered {len(sc_text)}")
                    else:
                        # optional 6th tier: real browser via nodriver (AGPL,
                        # subprocess-isolated, opt-in via AWR_NODRIVER=1).
                        nd_html, nd_note = nodriver_extract(args.url, args.proxy, args.timeout)
                        if nd_html and len(nd_html) >= args.min_chars:
                            ntxt, nmeta = stdlib_extract(nd_html, min_chars=args.min_chars)
                            if len(ntxt) >= args.min_chars:
                                text = ntxt
                                extractor_used = "nodriver"
                                note = (f"{prefix}; scrapling: {sc_note}; "
                                        f"nodriver recovered {len(ntxt)} chars")
                        if extractor_used != "nodriver":
                            note = (f"{prefix} after all extractors "
                                    f"(jina: {jnote}; browser: {js_note}; "
                                    f"firecrawl: {fc_note}; scrapling: {sc_note}; "
                                    f"nodriver: {nd_note})")

    if len(text) >= args.min_chars:
        import hashlib
        rows.append({
            "id": hashlib.sha256(args.url.encode()).hexdigest()[:16],
            "kind": "article",
            "text": text,
            "title": title[:300],
            "author": author[:120],
            "site": sitename[:120],
            "description": desc[:400],
            "url": args.url,
            "chars": len(text),
        })

    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if rows else "empty",
        "url": args.url,
        "http_status": 200 if (rows and extractor_used not in ("trafilatura", "stdlib_html")) else status,
        "plain_http_status": status,
        "items": rows,
        "rows_returned": len(rows),
        "stop_reason": "OK" if rows else "EMPTY",
        "elapsed_seconds": round(elapsed, 1),
        "note": note,
        "extractor": locals().get("extractor_used", "stdlib_html"),
        "extractor_version": getattr(trafilatura, "__version__", "stdlib") if trafilatura is not None else "stdlib",
        "authentication": "none: plain HTTP GET, no cookie",
        "cookies_read": False,
        "limitations": [
            "No JavaScript execution: SPA pages return a shell, not content.",
            "Do NOT trust the extracted date — measured wrong by five months on a WeChat page.",
            "Hacker News comment pages defeat it (layout is not article-shaped).",
            "Platform-specific routes remain authoritative where they exist; this is a fallback.",
        ],
    }
    (out / "generic-article-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                "http_status", "rows_returned",
                                                "elapsed_seconds", "note")},
                     ensure_ascii=True))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
