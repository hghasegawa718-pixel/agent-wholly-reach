"""Multi-backend web search scheduler with failure-mode classification.

The research loop must never hinge on one hosted endpoint.  When the host `web_search`
starts answering `HTTP 402: Insufficient Balance` on round 2, discovery dies.  This
module owns an 18-provider pool, classifies WHY a provider died, and falls through to
the next one instead of betting on a single API.

Pure stdlib: urllib / http.client / html.parser / json / gzip / re / concurrent.futures.

CLI
---
    python scripts/research_search_backends.py "深度研究 验证墙"
    python scripts/research_search_backends.py "query" --backend bing_cn --format md
    python scripts/research_search_backends.py "query" --only ddg_lite,searxng --skip brave
    python scripts/research_search_backends.py "query" --parallel-probe --limit 20 --save out.json
    python scripts/research_search_backends.py probe            # availability matrix
    python scripts/research_search_backends.py probe --format table

Library
-------
    import research_search_backends as rsb
    rsb.search("query", limit=10)                     # -> envelope dict
    rsb.search("q", backend="mojeek")                  # force one provider
    rsb.probe(["ddg_lite", "searxng"])                 # -> availability matrix
    rsb.fetch("bing_cn", "q", 10, 12.0)                # single provider, raises ProviderFailure
    rsb.PROVIDER_BASE_OVERRIDE["bing_cn"] = "http://127.0.0.1:19401"   # test injection point

Failure reasons (machine readable, see `classify_response`)
-----------------------------------------------------------
    HTTP_402_BALANCE  status 402, or body has Insufficient Balance / insufficient_quota / 余额不足
    CAPTCHA           status 202, or a challenge page: antip= / 人机验证 / 选所有含 / 鸭子 /
                      verify you are human / cf-challenge / Just a moment / showcaptcha /
                      百度安全验证 / geetest / captcha (weak, only when nothing parsed)
    RATE_LIMIT        429, or too many requests / rate limit / 请求过于频繁
    AUTH              401 / 403 after challenge checks
    IRRELEVANT        parsed results exist but ZERO query token appears in them
                      (this is the "Bing rewrote my Chinese query" detector)
    SSRF_BLOCKED      body has benchmarking range / Fake-IP / is in a benchmarking range
    EMPTY             no body, 204, or nothing parseable and no markup to blame
    PARSE_FAIL        markup present (html/li/div/a) but the parser found 0 items
    NETWORK           transport failure, or 5xx
    TIMEOUT           socket timeout

Anti-detection baseline (the parts that keep working):
  UA pool rotation, Accept-Language zh-CN, per-provider Referer homepage, gzip with
  manual inflate, 2 connection retries (0.6s / 1.5s exponential + jitter), one
  independent CookieJar + homepage warm-up GET per provider, optional --proxy.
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
import concurrent.futures
import gzip
import hashlib
import html.parser
import http.client
import http.cookiejar
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

__version__ = "3.2.0"
SCHEMA = "drl-search-backends-v1"
ACTIVEC_SCHEMA = "drl-search-probe-v1"

# --------------------------------------------------------------------------------------
# Failure reasons (closed enum -- everything the scheduler emits is one of these)
# --------------------------------------------------------------------------------------
HTTP_402_BALANCE = "HTTP_402_BALANCE"
CAPTCHA = "CAPTCHA"
RATE_LIMIT = "RATE_LIMIT"
AUTH = "AUTH"
IRRELEVANT = "IRRELEVANT"
EMPTY = "EMPTY"
PARSE_FAIL = "PARSE_FAIL"
NETWORK = "NETWORK"
TIMEOUT = "TIMEOUT"
SSRF_BLOCKED = "SSRF_BLOCKED"

REASONS: tuple[str, ...] = (
    HTTP_402_BALANCE, CAPTCHA, RATE_LIMIT, AUTH, IRRELEVANT,
    EMPTY, PARSE_FAIL, NETWORK, TIMEOUT, SSRF_BLOCKED,
)
# Failures that mean "this endpoint is a wall, not a layout problem".
HARD_REASONS: frozenset[str] = frozenset(
    {HTTP_402_BALANCE, CAPTCHA, RATE_LIMIT, AUTH, SSRF_BLOCKED}
)
# Reasons worth retrying at the same provider with a different transport (GET -> POST).
SOFT_REASONS: frozenset[str] = frozenset({EMPTY, PARSE_FAIL, IRRELEVANT})

# --------------------------------------------------------------------------------------
# Injection points (tests / operators)
# --------------------------------------------------------------------------------------
# name -> base URL, e.g. {"bing_cn": "http://127.0.0.1:19401"}.  Providers build
# `<base><path>?<params>`, so overriding the base is enough to point a provider at a
# local ThreadingHTTPServer.  "searxng" here replaces the whole instance list with one
# base; "wiki_api" drives both the zh and the en MediaWiki endpoint (see _wiki_bases).
PROVIDER_BASE_OVERRIDE: dict[str, str] = {}

WARMUP_ENABLED = True
# Kept for API compatibility only: no code path filters on relevance any more.
RELEVANCE_ENABLED = False
CACHE_TTL = 3600.0
SEARXNG_RUNTIME_INSTANCES: list[str] = []


def set_warmup(enabled: bool) -> None:
    """Toggle the per-provider homepage cookie warm-up (tests disable it)."""
    global WARMUP_ENABLED
    WARMUP_ENABLED = bool(enabled)


def set_relevance_check(enabled: bool) -> None:
    """Toggle the IRRELEVANT gate (query-fidelity check) globally."""
    global RELEVANCE_ENABLED
    RELEVANCE_ENABLED = bool(enabled)


def set_searx_instances(instances: Iterable[str]) -> None:
    """Replace the SearXNG candidate instance list for this process."""
    global SEARXNG_RUNTIME_INSTANCES
    SEARXNG_RUNTIME_INSTANCES = [i.strip().rstrip("/") for i in instances if str(i).strip()]


# --------------------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------------------
USER_AGENTS: tuple[str, ...] = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/141.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/140.0.0.0 Safari/537.36 Edg/140.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Version/18.3 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/139.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:141.0) Gecko/20100101 Firefox/141.0",
)

ACCEPT_LANGUAGE = "zh-CN,zh;q=0.9,en;q=0.8"
ACCEPT_HTML = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
ACCEPT_FEED = "application/rss+xml,application/atom+xml,application/xml;q=0.9,text/xml;q=0.8,*/*;q=0.5"
ACCEPT_JSON = "application/json,text/plain;q=0.9,*/*;q=0.5"

# SearXNG rotates; these are only candidates, most instances run from a handful of ASNs.
SEARXNG_INSTANCES: tuple[str, ...] = (
    "https://searx.be",
    "https://search.inetol.net",
    "https://priv.au",
    "https://opnxng.com",
    "https://baresearch.org",
    "https://searx.tiekoetter.com",
    "https://search.rhscz.eu",
    "https://searxng.site",
)
# Wall-clock cap for a full instance rotation (measured: 8 dead instances x 10s = 93s
# before the budget existed). Override with DRL_SEARX_BUDGET.
SEARX_ROTATION_BUDGET: float = float(os.environ.get("DRL_SEARX_BUDGET") or 20.0)

# Body markers ---------------------------------------------------------------------
# STRONG markers are provider-specific strings that never occur in a natural result
# page.  Everything else is WEAK: it is only consulted when the parser produced zero
# results, so a search for the word "captcha" cannot classify its own result page as a
# wall (measured false positive on so.com: a 200 page mentioning 请稍后再试).
BALANCE_MARKERS: tuple[str, ...] = (
    "insufficient balance",
    "insufficient_quota",
    "余额不足",
    "account balance is insufficient",
)
CAPTCHA_STRONG: tuple[str, ...] = (
    "antip=",
    "sourceverifycode",          # sogou /web -> /captcha/?antip=web_sh2
    "选所有含",
    "verify you are human",
    "verifying your browser",     # searx.be edge interstitial (200, not 403)
    "checking your browser",
    "cf-challenge",
    "just a moment",
    "cf_chl_",
    "showcaptcha",
    "百度安全验证",
    "geetest",
    "人机验证",
)
CAPTCHA_WEAK: tuple[str, ...] = (
    "captcha",
    "鸭子",
    "验证码",
    "访问时间",
    "not a robot",
    "unusual traffic",
    "请完成验证",
    "请输入验证码",
    "拖动滑块",
    "安全验证",
)
RATE_MARKERS: tuple[str, ...] = (
    "too many requests",
    "rate limit",
    "rate-limit",
    "请求过于频繁",
    "访问过于频繁",
)
SSRF_MARKERS: tuple[str, ...] = (
    "benchmarking range",
    "fake-ip",
    "is in a benchmarking range",
)

# Substring checks that do NOT match "<link" / "<li>..."-adjacent false positives.
_MARKUP_HINTS: tuple[str, ...] = (
    "<html", "<body", "<div", "<ul", "<ol", "<li ", "<li>", "<table", "<article", "<header",
)

RETRY_DELAYS: tuple[float, ...] = (0.6, 1.5)
DEFAULT_TIMEOUT = 12.0
DEFAULT_LIMIT = 10

# --------------------------------------------------------------------------------------
# Tiny text helpers (no third-party html lib, no `html.unescape`)
# --------------------------------------------------------------------------------------
_TAG_RE = re.compile(r"<[^>]*>")
_WS_RE = re.compile(r"[\s\u00a0]+")
_ENT_RE = re.compile(r"&(#x?[0-9a-fA-F]{1,8}|[a-zA-Z][a-zA-Z0-9]{1,10});")
_NAMED_ENT: dict[str, str] = {
    "amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'", "nbsp": " ",
    "hellip": "…", "middot": "·", "mdash": "—", "ndash": "–", "ldquo": "“",
    "rdquo": "”", "lsquo": "‘", "rsquo": "’", "ensp": " ", "emsp": " ",
    "copy": "©", "reg": "®", "trade": "™", "euro": "€", "times": "×",
    "laquo": "«", "raquo": "»", "bull": "•", "prime": "′",
}
_SCRIPTISH = {"script", "style", "noscript", "template", "svg"}
_VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}


def _unescape(text: str) -> str:
    if "&" not in text:
        return text

    def repl(m: "re.Match[str]") -> str:
        key = m.group(1)
        try:
            if key[:2].lower() == "#x":
                return chr(int(key[2:], 16))
            if key[0] == "#":
                return chr(int(key[1:]))
        except (ValueError, OverflowError):
            return m.group(0)
        return _NAMED_ENT.get(key.lower(), m.group(0))

    return _ENT_RE.sub(repl, text)


def _clean(text: str, *, strip_tags: bool = True, limit: int = 0) -> str:
    """Unescape entities, optionally drop tags, collapse whitespace."""
    if not text:
        return ""
    out = _unescape(text) if "&" in text else text
    if strip_tags and "<" in out:
        out = _TAG_RE.sub(" ", out)
    out = _WS_RE.sub(" ", out).strip()
    if limit and len(out) > limit:
        out = out[:limit].rstrip()
    return out


def _now_ms() -> int:
    return int(time.time() * 1000)


def _detail(res: "HttpResult") -> str:
    if res.error:
        return res.error
    return f"http {res.status}" if res.status else "http ?"


def _ms_since(started: float) -> int:
    return int((time.monotonic() - started) * 1000)


# --------------------------------------------------------------------------------------
# Query tokenisation + relevance gate
# --------------------------------------------------------------------------------------
_CJK_CLASS = r"\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\u3040-\u30ff\uac00-\ud7af"
_TOKEN_RE = re.compile(rf"[A-Za-z0-9][A-Za-z0-9_+#.\-]*|[{_CJK_CLASS}]+")
_CJK_RE = re.compile(rf"^[{_CJK_CLASS}]+$")
#: Bare numbers and years ("2026", "11") -- present on nearly every page, so they carry no
#: topical signal and must not satisfy the relevance gate.
_NUMERIC_TOKEN_RE = re.compile(r"^\d{1,4}$")
_EN_STOP = frozenset(
    {
        "the", "and", "for", "with", "from", "that", "this", "what", "how", "why",
        "are", "was", "were", "you", "our", "its", "not", "but", "all", "any",
        "can", "does", "did", "into", "about", "than", "then", "there", "here",
    }
)
_CJK_STOP = frozenset({"的", "了", "是", "在", "和", "与", "有", "个", "我", "你", "他", "它"})


def query_tokens(query: str) -> list[str]:
    """Deprecated: kept only so legacy imports resolve.

    Tokenising a query is a *judgement* about how to match, and the calling agent is better
    placed to do it. Nothing in this module filters on the result any more.
    """
    return []


# --------------------------------------------------------------------------------------
# Relevance judgement was removed on purpose
# --------------------------------------------------------------------------------------
# The tool no longer decides whether results are on-topic. It reports what it fetched and
# the calling agent judges. These shims exist so that older call sites importing the old
# names still resolve; they never suppress a result.
def relevance_hits(query: str, items: Sequence[dict]) -> int:  # noqa: ARG001
    return -1


def relevance_needed(tokens: Sequence[str]) -> int:  # noqa: ARG001
    return 0


def item_hits(tokens: Sequence[str], item: dict) -> int:  # noqa: ARG001
    return -1


def is_relevant(query: str, items: Sequence[dict]) -> bool:  # noqa: ARG001
    return True


# --------------------------------------------------------------------------------------
# Transport
# --------------------------------------------------------------------------------------
@dataclass
class HttpResult:
    ok: bool
    status: int
    url: str
    text: str
    raw_bytes: int
    headers: dict[str, str]
    error: str | None
    ms: int


def _charset(ctype: str | None) -> str:
    if not ctype:
        return ""
    m = re.search(r"charset\s*=\s*[\"']?([\w\-:.]+)", ctype, re.I)
    return m.group(1) if m else ""


def _decode(raw: bytes, ctype: str | None) -> str:
    if not raw:
        return ""
    candidates = [c for c in (_charset(ctype), "utf-8", "gb18030", "big5") if c]
    for enc in candidates:
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", errors="replace")


def _decompress(raw: bytes, encoding: str | None, ctype: str | None) -> str:
    if not raw:
        return ""
    enc = (encoding or "").lower()
    if "gzip" in enc or raw[:2] == b"\x1f\x8b":
        try:
            raw = gzip.decompress(raw)
        except (OSError, EOFError):
            pass
    return _decode(raw, ctype)


class HttpClient:
    """One cookie jar, UA pool rotation, gzip, retries, per-provider warm-up."""

    def __init__(
        self,
        *,
        timeout: float = DEFAULT_TIMEOUT,
        proxy: str | None = None,
        retries: int = 2,
        warmup: bool | None = None,
        insecure: bool = False,
    ) -> None:
        self.timeout = float(timeout)
        self.proxy = proxy or None
        self.retries = max(0, int(retries))
        self.jar = http.cookiejar.CookieJar()
        self._warmed: set[str] = set()
        self.warmup = WARMUP_ENABLED if warmup is None else bool(warmup)
        handlers: list[Any] = [urllib.request.HTTPCookieProcessor(self.jar)]
        if self.proxy:
            handlers.append(
                urllib.request.ProxyHandler({"http": self.proxy, "https": self.proxy})
            )
        if insecure:
            import ssl  # only needed for the explicit opt-out path

            handlers.append(urllib.request.HTTPSHandler(context=ssl._create_unverified_context()))
        self._opener = urllib.request.build_opener(*handlers)

    # -- headers -----------------------------------------------------------------
    def _headers(
        self, referer: str | None, accept: str, extra: dict[str, str] | None
    ) -> dict[str, str]:
        head = {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": accept,
            "Accept-Language": ACCEPT_LANGUAGE,
            "Accept-Encoding": "gzip",
            "Connection": "close",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
        }
        if referer:
            head["Referer"] = referer
        if extra:
            head.update(extra)
        return head

    # -- backoff -----------------------------------------------------------------
    @staticmethod
    def _backoff(attempt: int) -> None:
        base = RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)]
        time.sleep(base * (1.0 + random.random() * 0.4))

    # -- requests ----------------------------------------------------------------
    def request(
        self,
        url: str,
        *,
        method: str = "GET",
        data: bytes | None = None,
        referer: str | None = None,
        accept: str = ACCEPT_HTML,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
        retries: int | None = None,
    ) -> HttpResult:
        to = self.timeout if timeout is None else float(timeout)
        tries = self.retries if retries is None else max(0, int(retries))
        last: HttpResult | None = None
        for attempt in range(tries + 1):
            started = time.monotonic()
            req = urllib.request.Request(url, data=data, method=method)
            for key, val in self._headers(referer, accept, headers).items():
                req.add_header(key, val)
            try:
                with self._opener.open(req, timeout=to) as resp:
                    raw = resp.read() or b""
                    hdrs = {str(k).lower(): str(v) for k, v in resp.headers.items()}
                    return HttpResult(
                        ok=True,
                        status=int(getattr(resp, "status", 0) or 0),
                        url=resp.geturl() or url,
                        text=_decompress(raw, hdrs.get("content-encoding"), hdrs.get("content-type")),
                        raw_bytes=len(raw),
                        headers=hdrs,
                        error=None,
                        ms=_ms_since(started),
                    )
            except urllib.error.HTTPError as exc:
                raw = b""
                try:
                    raw = exc.read() or b""
                except Exception:  # noqa: BLE001 - body already consumed / socket gone
                    raw = b""
                hdrs = {str(k).lower(): str(v) for k, v in (exc.headers or {}).items()}
                res = HttpResult(
                    ok=False,
                    status=int(exc.code or 0),
                    url=getattr(exc, "url", url) or url,
                    text=_decompress(raw, hdrs.get("content-encoding"), hdrs.get("content-type")),
                    raw_bytes=len(raw),
                    headers=hdrs,
                    error=None,
                    ms=_ms_since(started),
                )
                if 500 <= res.status < 600 and attempt < tries:
                    last = res
                    self._backoff(attempt)
                    continue
                return res
            except (urllib.error.URLError, http.client.HTTPException, TimeoutError,
                    ConnectionError, OSError) as exc:
                reason = getattr(exc, "reason", exc)
                last = HttpResult(
                    ok=False,
                    status=0,
                    url=url,
                    text="",
                    raw_bytes=0,
                    headers={},
                    error=f"{type(exc).__name__}: {reason}",
                    ms=_ms_since(started),
                )
                if attempt < tries:
                    self._backoff(attempt)
                    continue
                return last
            except Exception as exc:  # noqa: BLE001 - scheduler must not die on one provider
                return HttpResult(
                    ok=False, status=0, url=url, text="", raw_bytes=0, headers={},
                    error=f"{type(exc).__name__}: {exc}", ms=_ms_since(started),
                )
        return last or HttpResult(False, 0, url, "", 0, {}, "request failed", 0)

    def get(self, url: str, **kwargs: Any) -> HttpResult:
        kwargs.setdefault("method", "GET")
        return self.request(url, **kwargs)

    # -- warm-up -----------------------------------------------------------------
    def warm(self, base: str, *, referer: str | None = None) -> None:
        """One cheap homepage GET so the CookieJar holds the provider's first-party sets."""
        if not self.warmup or not base:
            return
        root = base.rstrip("/")
        if root in self._warmed:
            return
        self._warmed.add(root)
        try:
            self.get(
                root + "/",
                referer=referer or root + "/",
                timeout=min(self.timeout, 6.0),
                retries=0,
            )
        except Exception:  # noqa: BLE001 - warm-up is best effort
            pass


def _default_client(timeout: float = DEFAULT_TIMEOUT) -> HttpClient:
    return HttpClient(timeout=timeout)


# --------------------------------------------------------------------------------------
# Failure classification
# --------------------------------------------------------------------------------------
class ProviderFailure(Exception):
    """Raised by a provider fetch: machine-readable reason + human detail."""

    def __init__(self, reason: str, detail: str = "", *, status: int = 0, url: str = "") -> None:
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason if reason in REASONS else NETWORK
        self.detail = detail
        self.status = status
        self.url = url

    def as_attempt(self, provider: str, ms: int) -> dict:
        out = {"provider": provider, "status": "fail", "reason": self.reason, "ms": int(ms)}
        if self.detail:
            out["detail"] = self.detail[:200]
        return out


def classify_response(
    query: str,
    res: HttpResult,
    items: Sequence[dict],
    *,
    require_relevance: bool | None = None,
) -> str | None:
    """Return a failure reason, or None when the payload is usable.

    Order matters: a 403 Cloudflare challenge is CAPTCHA, not AUTH; a 200 page carrying
    "Insufficient Balance" is a 402 in disguise.  Relevance is judged last so a rewritten
    result set is reported as IRRELEVANT rather than as an empty page.
    """
    rel = RELEVANCE_ENABLED if require_relevance is None else bool(require_relevance)
    body = res.text or ""
    low = body.lower()
    has_items = bool(items)

    if res.error:
        err = res.error.lower()
        return TIMEOUT if ("timeout" in err or "timed out" in err) else NETWORK

    status = int(res.status or 0)

    # 1. status lines are authoritative
    if status == 402:
        return HTTP_402_BALANCE
    if status == 429:
        return RATE_LIMIT
    if status == 202:
        return CAPTCHA

    # 2. provider-specific wall markers.  These strings never occur in a natural result
    #    page, so they outrank "we parsed something": a captcha interstitial with three
    #    nav links must not be reported as results (measured on sogou / yandex).
    if any(m in low for m in CAPTCHA_STRONG):
        return CAPTCHA

    # 3. generic body walls: only consulted when the page yielded nothing, otherwise a
    #    search for "insufficient balance" would classify its own result page as a 402
    #    (measured: so.com 200 + 7 results + 请稍后再试 in the footer).
    if not has_items:
        if any(m in low for m in BALANCE_MARKERS):
            return HTTP_402_BALANCE
        if any(m in low for m in SSRF_MARKERS):
            return SSRF_BLOCKED
        if any(m in low for m in RATE_MARKERS):
            return RATE_LIMIT
        if any(m in low for m in CAPTCHA_WEAK):
            return CAPTCHA

    # 4. auth / upstream / payload shape
    if status in (401, 403):
        return AUTH
    if status >= 500:
        return NETWORK
    if status == 204 or not body.strip():
        return EMPTY
    if not has_items:
        return PARSE_FAIL if any(h in low for h in _MARKUP_HINTS) else EMPTY

    # Query fidelity used to be judged here by token overlap, which dropped on-topic papers
    # that worded things differently. The calling agent now decides whether a result set
    # answers the question; this layer reports only transport facts.
    return None


# --------------------------------------------------------------------------------------
# HTML result parser (html.parser only; regex just for tag stripping)
# --------------------------------------------------------------------------------------
def _hint_hit(haystack: str, hints: Sequence[str]) -> bool:
    if not hints or not haystack:
        return False
    hay = haystack.lower()
    tokens = set(re.split(r"[\s\-]+", hay))
    for hint in hints:
        h = hint.lower()
        if len(h) <= 3:
            if h in tokens:
                return True
        elif h in hay:
            return True
    return False


class SearchHtmlParser(html.parser.HTMLParser):
    """Collects anchors + text runs with their ancestor class context.

    Providers differ wildly in markup, so this does not try to understand structure.
    It records (a) every anchor with href/text/class/ancestor-context, (b) every text
    run with its ancestor-context, then pairs them: hinted anchors are titles, hinted
    runs are snippets attached to the nearest preceding title.  When no hints match,
    a plausibility fallback (http link, non-trivial text) is used so the parser still
    works on markup nobody designed for it.
    """

    def __init__(
        self,
        *,
        title_hints: Sequence[str] = (),
        snippet_hints: Sequence[str] = (),
        min_title_len: int = 8,
    ) -> None:
        super().__init__(convert_charrefs=True)
        self.title_hints = tuple(title_hints)
        self.snippet_hints = tuple(snippet_hints)
        self.min_title_len = int(min_title_len)
        self._stack: list[tuple[str, str]] = []
        self._anchors_open: list[dict] = []
        self._skip = 0
        self._n = 0
        self.anchors: list[dict] = []
        self.runs: list[tuple[int, str, str]] = []

    # -- context -----------------------------------------------------------------
    def _ctx(self) -> str:
        return " ".join(c for _, c in self._stack[-4:] if c).lower()

    # -- events ------------------------------------------------------------------
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._n += 1
        low = tag.lower()
        attr = {str(k).lower(): (v or "") for k, v in attrs}
        cls = (attr.get("class", "") + " " + attr.get("id", "")).strip().lower()
        if low in _SCRIPTISH:
            self._skip += 1
        if low == "a":
            self._anchors_open.append(
                {
                    "href": attr.get("href", ""),
                    "cls": cls,
                    "ctx": self._ctx(),
                    "idx": self._n,
                    "text": [],
                }
            )
        if low not in _VOID_TAGS:
            self._stack.append((low, cls))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._n += 1
        low = tag.lower()
        attr = {str(k).lower(): (v or "") for k, v in attrs}
        cls = (attr.get("class", "") + " " + attr.get("id", "")).strip().lower()
        if low == "a" and attr.get("href"):
            text = [(attr.get("title") or "").strip()]
            self.anchors.append(
                {
                    "href": attr["href"],
                    "cls": cls,
                    "ctx": self._ctx(),
                    "idx": self._n,
                    "text": _clean(" ".join(t for t in text if t)),
                }
            )

    def handle_endtag(self, tag: str) -> None:
        low = tag.lower()
        if low in _SCRIPTISH and self._skip:
            self._skip -= 1
        if low == "a" and self._anchors_open:
            anc = self._anchors_open.pop()
            text = _clean(" ".join(anc["text"]))
            if text:
                anc["text"] = text
                self.anchors.append(anc)
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i][0] == low:
                del self._stack[i:]
                break

    def handle_data(self, data: str) -> None:
        if self._skip or not data:
            return
        self._n += 1
        if not data.strip():
            return
        ctx = self._ctx()
        if self._anchors_open:
            self._anchors_open[-1]["text"].append(data)
            ctx = "__a__ " + ctx
        self.runs.append((self._n, ctx, data.strip()))

    def unknown_decl(self, data: str) -> None:
        if data[:6].upper() == "CDATA[":
            self.handle_data(data[6:].rstrip("]"))

    # -- pairing -----------------------------------------------------------------
    def results(self) -> list[dict]:
        candidates: list[dict] = []
        for anc in self.anchors:
            href = (anc.get("href") or "").strip()
            text = anc.get("text") or ""
            if not href or href.startswith(("javascript:", "#", "mailto:", "tel:")):
                continue
            low = href.lower()
            if low.startswith("data:"):
                continue
            if len(text) < self.min_title_len:
                continue
            if not re.search(r"[0-9A-Za-z\u3400-\u9fff]", text):
                continue
            anc["_hay"] = f"{anc.get('cls', '')} {anc.get('ctx', '')}"
            candidates.append(anc)
        if not candidates:
            return []

        hinted = [a for a in candidates if _hint_hit(a["_hay"], self.title_hints)]
        chosen = hinted or candidates

        items: list[dict] = []
        seen_idx: set[int] = set()
        for anc in chosen:
            if anc["idx"] in seen_idx:
                continue
            seen_idx.add(anc["idx"])
            items.append(
                {
                    "title": anc["text"][:300],
                    "url": anc["href"],
                    "snippet": "",
                    "_idx": anc["idx"],
                }
            )
        if not items:
            return []

        # hinted snippets -> nearest preceding title still without a snippet
        assigned = 0
        for idx, ctx, text in self.runs:
            if ctx.startswith("__a__") or len(text) < 12:
                continue
            if not _hint_hit(ctx, self.snippet_hints):
                continue
            target = None
            for item in items:
                if item["_idx"] < idx and not item["snippet"]:
                    target = item
            if target is not None:
                target["snippet"] = text[:500]
                assigned += 1
        if assigned:
            return items

        # fallback: the longest non-title run directly after each title, before the next
        title_texts = {item["title"] for item in items}
        bounds = [item["_idx"] for item in items] + [1 << 60]
        for pos, item in enumerate(items):
            lo, hi = item["_idx"], bounds[pos + 1]
            best = ""
            for idx, ctx, text in self.runs:
                if not (lo < idx < hi) or ctx.startswith("__a__"):
                    continue
                if len(text) < 12 or text in title_texts or len(text) > 2000:
                    continue
                if len(text) > len(best):
                    best = text
            if best:
                item["snippet"] = best[:500]
        return items


def _unwrap_url(url: str) -> str:
    """Decode DuckDuckGo/redirect wrappers into the real target."""
    if not url:
        return url
    if "uddg=" in url:
        try:
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        except ValueError:
            return url
        target = qs.get("uddg")
        if target:
            return target[0]
    if "u=" in url and "/redirect" in url and "google." in url:
        try:
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        except ValueError:
            return url
        target = qs.get("u")
        if target and target[0].startswith("http"):
            return target[0]
    return url


_DOMAIN_ONLY_RE = re.compile(r"^(?:[\w-]+\.)+[a-z]{2,}(?:\.[a-z]{2,})?$", re.I)
_CJK_ANY_RE = re.compile(rf"[{_CJK_CLASS}]")


def _looks_like_url_title(text: str) -> bool:
    """Reject "baidu.com https://baike.baidu.com › item › 人工智能" style cite anchors.

    Search engines nest a citation anchor inside the same result container as the real
    headline; without this filter the citation wins and every title becomes a breadcrumb.
    """
    if "://" in text:
        return True
    if "›" in text and not _CJK_ANY_RE.search(text):
        return True
    if "›" in text and len(text) < 90:
        tail = text.rsplit("›", 1)[-1].strip()
        if not tail:  # trailing breadcrumb, nothing after it
            return True
    return bool(_DOMAIN_ONLY_RE.match(text.strip()))


def _parse_html_results(
    text: str,
    base: str,
    hints: "HtmlHints",
    *,
    drop: Sequence[str] = (),
    min_title_len: int = 8,
) -> list[dict]:
    parser = SearchHtmlParser(
        title_hints=hints.title, snippet_hints=hints.snippet, min_title_len=min_title_len
    )
    try:
        parser.feed(text or "")
        parser.close()
    except Exception:  # noqa: BLE001 - malformed markup must not kill the pool
        pass
    raw = parser.results()
    drops = tuple(d.lower() for d in drop)
    out: list[dict] = []
    seen: set[str] = set()
    for entry in raw:
        url = urllib.parse.urljoin(base + "/", _unwrap_url(entry["url"]))
        low = url.lower()
        if not low.startswith("http"):
            continue
        if any(d in low for d in drops):
            continue
        key = low.rstrip("/")
        if key in seen:
            continue
        title = _clean(entry["title"], limit=300)
        if not title or _looks_like_url_title(title):
            continue
        # Mark the URL seen only once a *usable* title was found: bing puts a citation
        # anchor ("site.com › path") before the headline for the same href, and claiming
        # the URL early made the real headline disappear.
        seen.add(key)
        out.append(
            {
                "title": title,
                "url": url,
                "snippet": _clean(entry.get("snippet", ""), limit=500),
                "provider": "",
                "rank": 0,
            }
        )
    return out


# --------------------------------------------------------------------------------------
# Feed parser (RSS 2.0 + Atom, via html.parser -- no xml.etree in the allowed set)
# --------------------------------------------------------------------------------------
class FeedParser(html.parser.HTMLParser):
    """Tolerant RSS/Atom reader. Handles CDATA and namespaced tags (media:title, atom:link)."""

    ITEM_TAGS = {"item", "entry"}
    FIELD_TAGS = {"title", "description", "summary", "pubdate", "updated", "content", "id", "guid"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.items: list[dict] = []
        self._cur: dict | None = None
        self._field: str | None = None
        self._buf: list[str] = []

    @staticmethod
    def _local(tag: str) -> str:
        return tag.rsplit(":", 1)[-1].lower()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        local = self._local(tag)
        attr = {str(k).lower(): (v or "") for k, v in attrs}
        if local in self.ITEM_TAGS:
            self._cur = {"title": "", "link": "", "snippet": "", "date": ""}
            self._field, self._buf = None, []
            return
        if self._cur is None:
            return
        if local == "link":
            href = (attr.get("href") or "").strip()
            if href:
                if not self._cur["link"]:
                    self._cur["link"] = href
            else:
                self._field, self._buf = "link", []
            return
        if local in self.FIELD_TAGS:
            self._field, self._buf = local, []

    def handle_endtag(self, tag: str) -> None:
        local = self._local(tag)
        if local in self.ITEM_TAGS and self._cur is not None:
            item = self._cur
            body = _clean(item.get("description") or item.get("summary") or "", limit=500)
            if not item["link"]:
                item["link"] = item.get("id") or item.get("guid") or ""
            if item["title"] or item["link"]:
                self.items.append(
                    {
                        "title": _clean(item.get("title", ""), limit=300),
                        "url": (item["link"] or "").strip(),
                        "snippet": body,
                        "date": item.get("date", ""),
                    }
                )
            self._cur, self._field, self._buf = None, None, []
            return
        if self._cur is None or self._field is None:
            return
        value = _clean(" ".join(self._buf), limit=800)
        key = self._field
        if key in ("description", "summary", "content"):
            key = "description"
        if value:
            if key == "link":
                if not self._cur["link"]:
                    self._cur["link"] = value
            elif key in ("pubdate", "updated"):
                if not self._cur["date"]:
                    self._cur["date"] = value
            elif key == "id" or key == "guid":
                if not self._cur.get("id"):
                    self._cur["id"] = value
            elif key == "title":
                if not self._cur["title"]:
                    self._cur["title"] = value
            else:
                self._cur[key] = (self._cur.get(key) or "") + " " + value
        self._field, self._buf = None, []

    def handle_data(self, data: str) -> None:
        if self._field is not None and data and data.strip():
            self._buf.append(data)

    def unknown_decl(self, data: str) -> None:
        if data[:6].upper() == "CDATA[" and self._field is not None:
            self._buf.append(data[6:].rstrip("]"))


def _parse_feed(text: str, base: str) -> list[dict]:
    parser = FeedParser()
    try:
        parser.feed(text or "")
        parser.close()
    except Exception:  # noqa: BLE001
        pass
    out: list[dict] = []
    seen: set[str] = set()
    for entry in parser.items:
        url = urllib.parse.urljoin(base + "/", (entry.get("url") or "").strip())
        low = url.lower()
        if not low.startswith("http") or low in seen:
            continue
        seen.add(low)
        title = entry.get("title") or ""
        snippet = entry.get("snippet") or ""
        if not snippet and " - " in title:
            head, _, tail = title.rpartition(" - ")
            if head and len(tail) < 40:  # Google News "headline - Outlet"
                title, snippet = head, tail
        if not title:
            continue
        out.append(
            {"title": title, "url": url, "snippet": snippet, "provider": "", "rank": 0}
        )
    return out


# --------------------------------------------------------------------------------------
# Per-provider hint sets
# --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class HtmlHints:
    title: tuple[str, ...] = ()
    snippet: tuple[str, ...] = ()
    drop: tuple[str, ...] = ()


DDG_HINTS = HtmlHints(
    title=("result__a", "result-link", "result__title", "result__url"),
    snippet=("result__snippet", "result-snippet", "result__body"),
    drop=("duckduckgo.com/y.js", "duckduckgo.com/settings", "duckduckgo.com/params",
          "spreadprivacy.com", "duckduckgo.com/about"),
)
BING_HINTS = HtmlHints(
    # b_attribution holds the "site.com › path" cite anchor, not a title.  Keeping it in
    # produced URL breadcrumbs as result titles on the live cn.bing.com page.
    title=("b_algo", "b_title"),
    snippet=("b_caption", "b_lineclamp", "b_snippet", "b_algoSlug"),
    drop=("go.microsoft.com", "support.microsoft.com/search", "bing.com/search?q=",
          "microsofttranslator.com"),
)
MOJEEK_HINTS = HtmlHints(
    title=("results-standard", "title", "ob"),
    snippet=("s", "snippet", "desc", "stats"),
)
MARGINALIA_HINTS = HtmlHints(
    title=("card", "search-result", "title", "result"),
    snippet=("description", "snippet", "text", "abstract"),
)
SEARX_HINTS = HtmlHints(
    title=("result", "url_wrapper", "title", "result_header"),
    snippet=("content", "snippet", "result-content", "attributes"),
)
BAIDU_HINTS = HtmlHints(
    title=("c-container", "t", "result", "result-title"),
    snippet=("content-right", "c-abstract", "c-span-last", "c-color-text", "c-row"),
)
SOGOU_HINTS = HtmlHints(
    title=("vr-title", "vrwrap", "results", "pt"),
    snippet=("text-layout", "str_info", "fz-mid", "space-txt", "str-text-info"),
)
SO360_HINTS = HtmlHints(
    title=("res-title", "res-list"),
    snippet=("res-desc", "res-rich", "res-comm-con", "res-linkinfo"),
)
YANDEX_HINTS = HtmlHints(
    title=("serp-item", "OrganicTitle", "organic__title", "Link_theme"),
    snippet=("TextContainer", "OrganicText", "OrganicTextContentSpan", "text-container"),
)
BRAVE_HINTS = HtmlHints(
    title=("snippet-title", "snippet", "title"),
    snippet=("snippet-description", "snippet-content", "snippet-content-description"),
)

# --------------------------------------------------------------------------------------
# Shared provider plumbing
# --------------------------------------------------------------------------------------
def _base(name: str, default: str) -> str:
    override = PROVIDER_BASE_OVERRIDE.get(name)
    return (override or default).rstrip("/")


def _finalize(items: Sequence[dict], provider: str, limit: int) -> list[dict]:
    out: list[dict] = []
    seen_title: set[str] = set()
    for item in items:
        title = (item.get("title") or "").strip()
        if not title:
            continue
        key = title.lower()
        if key in seen_title:
            continue
        seen_title.add(key)
        out.append(
            {
                "title": title,
                "url": (item.get("url") or "").strip(),
                "snippet": (item.get("snippet") or "").strip(),
                "provider": provider,
                "rank": len(out) + 1,
            }
        )
        if len(out) >= max(1, int(limit)):
            break
    return out


def _guard(
    query: str,
    res: HttpResult,
    items: Sequence[dict],
    provider: str,
    limit: int,
    *,
    require_relevance: bool | None = None,
) -> list[dict]:
    reason = classify_response(query, res, items, require_relevance=require_relevance)
    if reason:
        raise ProviderFailure(reason, _detail(res), status=res.status, url=res.url)
    return _finalize(items, provider, limit)


def _run_html(
    client: HttpClient,
    query: str,
    provider: str,
    base: str,
    url: str,
    *,
    hints: HtmlHints,
    limit: int,
    drop: Sequence[str] = (),
    post_body: dict[str, str] | None = None,
    min_title_len: int = 8,
    require_relevance: bool | None = None,
) -> list[dict]:
    client.warm(base)
    res = client.get(url, referer=base + "/")
    items = _parse_html_results(res.text, base, hints, drop=drop, min_title_len=min_title_len)
    reason = classify_response(query, res, items, require_relevance=require_relevance)
    if reason in SOFT_REASONS and post_body is not None:
        # DDG's lite/html endpoints flip between GET and POST depending on the edge node.
        res = client.request(
            url.split("?")[0],
            method="POST",
            data=urllib.parse.urlencode(post_body).encode("utf-8"),
            referer=base + "/",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        items = _parse_html_results(res.text, base, hints, drop=drop, min_title_len=min_title_len)
        reason = classify_response(query, res, items, require_relevance=require_relevance)
    if reason:
        raise ProviderFailure(reason, _detail(res), status=res.status, url=res.url)
    return _finalize(items, provider, limit)


def _run_feed(
    client: HttpClient,
    query: str,
    provider: str,
    base: str,
    url: str,
    *,
    limit: int,
    require_relevance: bool | None = None,
) -> list[dict]:
    client.warm(base)
    res = client.get(url, referer=base + "/", accept=ACCEPT_FEED)
    items = _parse_feed(res.text, base)
    return _guard(query, res, items, provider, limit, require_relevance=require_relevance)


# --------------------------------------------------------------------------------------
# Providers
# --------------------------------------------------------------------------------------
def fetch_ddg_lite(
    query: str, limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
) -> list[dict]:
    """DuckDuckGo lite. GET first, POST retry -- the 202 duck challenge hits both."""
    base = _base("ddg_lite", "https://lite.duckduckgo.com")
    url = f"{base}/lite/?" + urllib.parse.urlencode({"q": query})
    return _run_html(
        client or _default_client(timeout), query, "ddg_lite", base, url,
        hints=DDG_HINTS, limit=limit, post_body={"q": query},
    )


def fetch_ddg_html(
    query: str, limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
) -> list[dict]:
    base = _base("ddg_html", "https://html.duckduckgo.com")
    url = f"{base}/html/?" + urllib.parse.urlencode({"q": query})
    return _run_html(
        client or _default_client(timeout), query, "ddg_html", base, url,
        hints=DDG_HINTS, limit=limit, post_body={"q": query},
    )


def fetch_bing_cn(
    query: str, limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
) -> list[dict]:
    """cn.bing.com. Known to answer a *different* question for CJK queries -> relevance gate."""
    base = _base("bing_cn", "https://cn.bing.com")
    url = f"{base}/search?" + urllib.parse.urlencode(
        {"q": query, "setlang": "zh-Hans", "cc": "CN"}
    )
    return _run_html(
        client or _default_client(timeout), query, "bing_cn", base, url,
        hints=BING_HINTS, limit=limit, drop=BING_HINTS.drop,
    )


def fetch_bing_news_rss(
    query: str, limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
) -> list[dict]:
    base = _base("bing_news_rss", "https://www.bing.com")
    url = f"{base}/news/search?" + urllib.parse.urlencode({"q": query, "format": "RSS"})
    return _run_feed(client or _default_client(timeout), query, "bing_news_rss", base, url, limit=limit)


def fetch_google_news_rss(
    query: str, limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
) -> list[dict]:
    base = _base("google_news_rss", "https://news.google.com")
    url = f"{base}/rss/search?" + urllib.parse.urlencode(
        {"q": query, "hl": "zh-CN", "gl": "CN", "ceid": "CN:zh-Hans"}
    )
    return _run_feed(client or _default_client(timeout), query, "google_news_rss", base, url, limit=limit)


def fetch_mojeek(
    query: str, limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
) -> list[dict]:
    base = _base("mojeek", "https://www.mojeek.com")
    url = f"{base}/search?" + urllib.parse.urlencode({"q": query})
    return _run_html(
        client or _default_client(timeout), query, "mojeek", base, url,
        hints=MOJEEK_HINTS, limit=limit, drop=("mojeek.com/search", "mojeek.com/about"),
    )


def fetch_marginalia(
    query: str, limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
) -> list[dict]:
    """Marginalia -- small-web index, no JS, no captcha, but narrow coverage."""
    base = _base("marginalia", "https://search.marginalia.nu")
    url = f"{base}/search?" + urllib.parse.urlencode({"query": query})
    return _run_html(
        client or _default_client(timeout), query, "marginalia", base, url,
        hints=MARGINALIA_HINTS, limit=limit,
        drop=("marginalia.nu/search", "marginalia.nu/explore", "marginalia.nu/site"),
    )


def searx_instances(override: Iterable[str] | None = None) -> list[str]:
    """Instance list: explicit override > test injection > runtime flag > constant."""
    if override:
        return [str(i).strip().rstrip("/") for i in override if str(i).strip()]
    injected = PROVIDER_BASE_OVERRIDE.get("searxng")
    if injected:
        return [injected.rstrip("/")]
    if SEARXNG_RUNTIME_INSTANCES:
        return list(SEARXNG_RUNTIME_INSTANCES)
    return list(SEARXNG_INSTANCES)


def _parse_searx_json(text: str) -> list[dict]:
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return []
    if not isinstance(data, dict):
        return []
    results = data.get("results")
    if not isinstance(results, list):
        return []
    out: list[dict] = []
    for entry in results:
        if not isinstance(entry, dict):
            continue
        url = str(entry.get("url") or "").strip()
        title = _clean(str(entry.get("title") or ""), limit=300)
        if not url or not title:
            continue
        out.append(
            {
                "title": title,
                "url": url,
                "snippet": _clean(str(entry.get("content") or entry.get("snippet") or ""), limit=500),
                "provider": "",
                "rank": 0,
            }
        )
    return out


def _searx_one(client: HttpClient, query: str, limit: int, base: str) -> list[dict]:
    client.warm(base)
    jurl = f"{base}/search?" + urllib.parse.urlencode({"q": query, "format": "json"})
    res = client.get(jurl, referer=base + "/", accept=ACCEPT_JSON)
    items = _parse_searx_json(res.text)
    reason = classify_response(query, res, items)
    if reason is None:
        return _finalize(items, "searxng", limit)
    if reason not in SOFT_REASONS:
        # 402 / captcha / auth: this instance is a wall, do not bother with HTML.
        raise ProviderFailure(reason, _detail(res), status=res.status, url=res.url)
    hurl = f"{base}/search?" + urllib.parse.urlencode({"q": query})
    res2 = client.get(hurl, referer=base + "/")
    items2 = _parse_html_results(res2.text, base, SEARX_HINTS)
    reason2 = classify_response(query, res2, items2)
    if reason2:
        raise ProviderFailure(reason2, _detail(res2), status=res2.status, url=res2.url)
    return _finalize(items2, "searxng", limit)


def fetch_searxng(
    query: str, limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
    instances: Iterable[str] | None = None,
) -> list[dict]:
    """Rotate SearXNG instances: JSON API first, HTML fallback, per-instance failover."""
    cli = client or _default_client(timeout)
    pool = searx_instances(instances)
    deadline = time.monotonic() + max(
        SEARX_ROTATION_BUDGET, min(30.0, float(timeout) * 2.0)
    )
    failures: list[ProviderFailure] = []
    for inst in pool:
        if failures and time.monotonic() > deadline:
            break  # a walled instance is dropped, but the provider is not stuck here
        try:
            return _searx_one(cli, query, limit, inst.rstrip("/"))
        except ProviderFailure as exc:
            failures.append(exc)
        except Exception as exc:  # noqa: BLE001 - one bad instance must not stop rotation
            failures.append(ProviderFailure(NETWORK, f"{type(exc).__name__}: {exc}"))
    if not failures:
        raise ProviderFailure(EMPTY, "no searxng instance configured")
    for hard in (HTTP_402_BALANCE, CAPTCHA, RATE_LIMIT, AUTH, SSRF_BLOCKED):
        for fail in failures:
            if fail.reason == hard:
                raise ProviderFailure(hard, fail.detail, status=fail.status, url=fail.url)
    last = failures[-1]
    raise ProviderFailure(last.reason, last.detail, status=last.status, url=last.url)


def fetch_baidu(
    query: str, limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
) -> list[dict]:
    """Baidu web. Result links are /link?url= stubs -- keep them, they still resolve.

    ``drop`` matters: /s? renders a "相关搜索 / 百度热搜" sidebar whose anchors are
    ``/s?wd=<other query>``. Without dropping them, a page with zero real results parsed
    as eight "results" that were actually the sidebar for unrelated trending topics.
    """
    base = _base("baidu", "https://www.baidu.com")
    url = f"{base}/s?" + urllib.parse.urlencode({"wd": query, "ie": "utf-8"})
    return _run_html(
        client or _default_client(timeout), query, "baidu", base, url,
        hints=BAIDU_HINTS, limit=limit, min_title_len=6,
        drop=("baidu.com/s?wd=", "baidu.com/s?rtt", "baidu.com/s?tn=", "baidu.com/s?rsv",
              "baidu.com/from=", "cache.baiducontent.com"),
    )


def fetch_baidu_news(
    query: str, limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
) -> list[dict]:
    base = _base("baidu_news", "https://www.baidu.com")
    url = f"{base}/s?" + urllib.parse.urlencode({"wd": query, "tn": "news"})
    return _run_html(
        client or _default_client(timeout), query, "baidu_news", base, url,
        hints=BAIDU_HINTS, limit=limit, min_title_len=6,
        drop=("baidu.com/s?wd=", "baidu.com/s?rtt", "baidu.com/s?tn=", "baidu.com/s?rsv",
              "baidu.com/from=", "cache.baiducontent.com"),
    )


def fetch_sogou(
    query: str, limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
) -> list[dict]:
    """/web?query=. Its wall is /captcha/?antip=web_sh2 -> hard CAPTCHA marker."""
    base = _base("sogou", "https://www.sogou.com")
    url = f"{base}/web?" + urllib.parse.urlencode({"query": query})
    return _run_html(
        client or _default_client(timeout), query, "sogou", base, url,
        hints=SOGOU_HINTS, limit=limit, min_title_len=6,
        drop=("sogou.com/web?query=", "sogou.com/help"),
    )


def fetch_so360(
    query: str, limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
) -> list[dict]:
    base = _base("so360", "https://www.so.com")
    url = f"{base}/s?" + urllib.parse.urlencode({"q": query})
    return _run_html(
        client or _default_client(timeout), query, "so360", base, url,
        hints=SO360_HINTS, limit=limit, min_title_len=6,
    )


def fetch_yandex(
    query: str, limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
) -> list[dict]:
    """yandex.com redirects to showcaptcha fast from CN/cloud IPs -> CAPTCHA, move on."""
    base = _base("yandex", "https://yandex.com")
    url = f"{base}/search/?" + urllib.parse.urlencode({"text": query})
    return _run_html(
        client or _default_client(timeout), query, "yandex", base, url,
        hints=YANDEX_HINTS, limit=limit, min_title_len=10,
        drop=("yandex.com/search", "yandex.ru/legal", "yandex.com/legal"),
    )


def fetch_brave(
    query: str, limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
) -> list[dict]:
    base = _base("brave", "https://search.brave.com")
    url = f"{base}/search?" + urllib.parse.urlencode({"q": query})
    return _run_html(
        client or _default_client(timeout), query, "brave", base, url,
        hints=BRAVE_HINTS, limit=limit, min_title_len=10,
        drop=("brave.com/search", "search.brave.com/help"),
    )


def _wiki_bases() -> tuple[str, str]:
    injected = PROVIDER_BASE_OVERRIDE.get("wiki_api")
    zh = (PROVIDER_BASE_OVERRIDE.get("wiki_api_zh") or injected or "https://zh.wikipedia.org").rstrip("/")
    en = (PROVIDER_BASE_OVERRIDE.get("wiki_api_en") or injected or "https://en.wikipedia.org").rstrip("/")
    return zh, en


def _parse_wiki_opensearch(text: str) -> list[dict]:
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return []
    if not isinstance(data, list) or len(data) < 4:
        return []
    titles, descs, urls = data[1], data[2], data[3]
    if not isinstance(titles, list) or not isinstance(urls, list):
        return []
    out: list[dict] = []
    for i, title in enumerate(titles):
        if not isinstance(title, str) or not title.strip():
            continue
        url = urls[i] if i < len(urls) and isinstance(urls[i], str) else ""
        desc = descs[i] if i < len(descs) and isinstance(descs[i], str) else ""
        out.append(
            {
                "title": title.strip(),
                "url": url.strip(),
                "snippet": _clean(desc, limit=500),
                "provider": "",
                "rank": 0,
            }
        )
    return out


def _parse_wiki_search(text: str, base: str) -> list[dict]:
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return []
    if not isinstance(data, dict):
        return []
    rows = (data.get("query") or {}).get("search")
    if not isinstance(rows, list):
        return []
    out: list[dict] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        title = str(row.get("title") or "").strip()
        if not title:
            continue
        out.append(
            {
                "title": title,
                "url": f"{base}/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
                "snippet": _clean(str(row.get("snippet") or ""), limit=500),
                "provider": "",
                "rank": 0,
            }
        )
    return out


WIKI_API_HEADERS: dict[str, str] = {
    # MediaWiki's 429 says "We suspect this request is automated" -- a descriptive
    # Api-User-Agent plus origin=* is what the WMF policy actually asks for.
    "Api-User-Agent": f"deep-research-loop/{__version__} (research; +https://codex.local) "
                      "python-urllib",
}


def _wiki_one(client: HttpClient, query: str, limit: int, base: str) -> list[dict]:
    client.warm(base)
    common = {"format": "json", "origin": "*"}
    params = {
        "action": "opensearch",
        "search": query,
        "limit": str(max(1, min(int(limit), 20))),
        "namespace": "0",
        **common,
    }
    api = f"{base}/w/api.php?" + urllib.parse.urlencode(params)
    res = client.get(api, referer=base + "/", accept=ACCEPT_JSON, headers=WIKI_API_HEADERS)
    items = _parse_wiki_opensearch(res.text)
    reason = classify_response(query, res, items)
    if reason is None:
        return _finalize(items, "wiki_api", limit)
    if reason not in SOFT_REASONS and reason != RATE_LIMIT:
        raise ProviderFailure(reason, _detail(res), status=res.status, url=res.url)
    params = {
        "action": "query",
        "list": "search",
        "srsearch": query,
        "srlimit": str(max(1, min(int(limit), 20))),
        "srprop": "snippet",
        **common,
    }
    api2 = f"{base}/w/api.php?" + urllib.parse.urlencode(params)
    res2 = client.get(api2, referer=base + "/", accept=ACCEPT_JSON, headers=WIKI_API_HEADERS)
    items2 = _parse_wiki_search(res2.text, base)
    reason2 = classify_response(query, res2, items2)
    if reason2 is None:
        return _finalize(items2, "wiki_api", limit)
    if reason2 == RATE_LIMIT:
        # REST v1 is a different rate-limit bucket (and a different service).
        rest = _wiki_rest_search(client, query, base, limit)
        if rest:
            return _finalize(rest, "wiki_api", limit)
    raise ProviderFailure(reason2, _detail(res2), status=res2.status, url=res2.url)


def _wiki_rest_search(client: HttpClient, query: str, base: str, limit: int) -> list[dict]:
    """Last resort: the REST v1 search endpoint, no action= API involved."""
    url = f"{base}/api/rest_v1/page/search/" + urllib.parse.quote(query.replace(" ", "_"))
    try:
        res = client.get(url, referer=base + "/", accept=ACCEPT_JSON, headers=WIKI_API_HEADERS)
    except Exception:  # noqa: BLE001
        return []
    try:
        data = json.loads(res.text)
    except (ValueError, TypeError):
        return []
    if not isinstance(data, dict):
        return []
    out: list[dict] = []
    for row in data.get("pages") or []:
        if not isinstance(row, dict):
            continue
        title = str(row.get("title") or "").strip()
        if not title:
            continue
        uri = str(row.get("key") or title.replace(" ", "_"))
        out.append(
            {
                "title": title,
                "url": f"{base}/wiki/" + urllib.parse.quote(uri),
                "snippet": _clean(str(row.get("description") or row.get("excerpt") or ""), limit=500),
                "provider": "",
                "rank": 0,
            }
        )
        if len(out) >= max(1, limit):
            break
    return out


def fetch_wiki_api(
    query: str, limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
) -> list[dict]:
    """MediaWiki opensearch (zh -> en), with list=search fallback. No key needed."""
    cli = client or _default_client(timeout)
    failures: list[ProviderFailure] = []
    for base in _wiki_bases():
        try:
            return _wiki_one(cli, query, limit, base)
        except ProviderFailure as exc:
            failures.append(exc)
    last = failures[-1] if failures else ProviderFailure(EMPTY, "no wiki base")
    for hard in (HTTP_402_BALANCE, CAPTCHA, RATE_LIMIT, AUTH, SSRF_BLOCKED):
        if any(f.reason == hard for f in failures):
            raise ProviderFailure(hard, last.detail, status=last.status, url=last.url)
    raise ProviderFailure(last.reason, last.detail, status=last.status, url=last.url)


def _hn_api_base() -> str:
    return _base("hn_algolia", "https://hn.algolia.com")


def fetch_hn_algolia(
    query: str, limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
) -> list[dict]:
    cli = client or _default_client(timeout)
    base = _hn_api_base()
    url = f"{base}/api/v1/search?" + urllib.parse.urlencode(
        {"query": query, "hitsPerPage": str(max(1, min(int(limit), 50)))}
    )
    cli.warm(base)
    res = cli.get(url, referer=base + "/", accept=ACCEPT_JSON)
    items: list[dict] = []
    try:
        data = json.loads(res.text)
    except (ValueError, TypeError):
        data = None
    if isinstance(data, dict):
        for hit in data.get("hits") or []:
            if not isinstance(hit, dict):
                continue
            title = str(hit.get("title") or hit.get("story_title") or "").strip()
            link = str(hit.get("url") or hit.get("story_url") or "").strip()
            if not link and hit.get("objectID"):
                link = f"https://news.ycombinator.com/item?id={hit['objectID']}"
            if not title or not link:
                continue
            snippet = _clean(str(hit.get("story_text") or hit.get("comment_text") or ""), limit=500)
            items.append({"title": title, "url": link, "snippet": snippet, "provider": "", "rank": 0})
    return _guard(query, res, items, "hn_algolia", limit)


def fetch_github_api(
    query: str, limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
) -> list[dict]:
    """Unauthenticated repo search (10 req/min). GITHUB_TOKEN is optional, never required."""
    cli = client or _default_client(timeout)
    base = _base("github_api", "https://api.github.com")
    url = f"{base}/search/repositories?" + urllib.parse.urlencode(
        {"q": query, "per_page": str(max(1, min(int(limit), 50)))}
    )
    headers = {"Accept": "application/vnd.github+json"}
    token = (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    res = cli.get(url, referer="https://github.com/", accept=ACCEPT_JSON, headers=headers)
    items: list[dict] = []
    try:
        data = json.loads(res.text)
    except (ValueError, TypeError):
        data = None
    if isinstance(data, dict):
        for repo in data.get("items") or []:
            if not isinstance(repo, dict):
                continue
            name = str(repo.get("full_name") or repo.get("name") or "").strip()
            link = str(repo.get("html_url") or "").strip()
            if not name or not link:
                continue
            snippet = _clean(str(repo.get("description") or ""), limit=400)
            meta = " ".join(
                part for part in (
                    str(repo.get("language") or ""),
                    f"★{repo.get('stargazers_count')}" if repo.get("stargazers_count") else "",
                ) if part
            )
            items.append(
                {
                    "title": name,
                    "url": link,
                    "snippet": f"{snippet} ({meta})" if meta else snippet,
                    "provider": "",
                    "rank": 0,
                }
            )
    return _guard(query, res, items, "github_api", limit)


def fetch_arxiv_api(
    query: str, limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
) -> list[dict]:
    """arXiv Atom API (plain http, as documented). English corpus."""
    cli = client or _default_client(timeout)
    base = _base("arxiv_api", "http://export.arxiv.org")
    params = {
        "search_query": f"all:{query}",
        "start": "0",
        "max_results": str(max(1, min(int(limit), 50))),
        "sortBy": "relevance",
    }
    url = f"{base}/api/query?" + urllib.parse.urlencode(params)
    cli.warm(base)
    res = cli.get(url, referer="https://arxiv.org/", accept=ACCEPT_FEED)
    items = _parse_feed(res.text, base)
    return _guard(query, res, items, "arxiv_api", limit)


# --------------------------------------------------------------------------------------
# Registry + priority
# --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Provider:
    name: str
    fetch: Callable[..., list[dict]]
    base: str
    kind: str
    note: str = ""


_PROVIDER_SPECS: tuple[Provider, ...] = (
    Provider("ddg_lite", fetch_ddg_lite, "https://lite.duckduckgo.com", "html",
             "GET then POST /lite/; 202 = duck challenge"),
    Provider("ddg_html", fetch_ddg_html, "https://html.duckduckgo.com", "html",
             "GET then POST /html/; uddg= unwrap"),
    Provider("searxng", fetch_searxng, "https://searx.be", "json+html",
             "per-INSTANCE failover: a walled instance is dropped, not the provider"),
    Provider("bing_cn", fetch_bing_cn, "https://cn.bing.com", "html",
             "honours zh queries; relevance gate catches rewritten answers"),
    Provider("mojeek", fetch_mojeek, "https://www.mojeek.com", "html",
             "independent index but no usable hits here -- tail of the ladder"),
    Provider("brave", fetch_brave, "https://search.brave.com", "html",
             "own index, aggressive 429"),
    Provider("baidu", fetch_baidu, "https://www.baidu.com", "html",
             "c-container/h3.t; /link?url= stubs"),
    Provider("baidu_news", fetch_baidu_news, "https://www.baidu.com", "html",
             "tn=news vertical"),
    Provider("sogou", fetch_sogou, "https://www.sogou.com", "html",
             "200 + SourceVerifyCode captcha page -> CAPTCHA, tail of the ladder"),
    Provider("so360", fetch_so360, "https://www.so.com", "html",
             "res-list/res-title"),
    Provider("yandex", fetch_yandex, "https://yandex.com", "html",
             "showcaptcha redirect detected"),
    Provider("google_news_rss", fetch_google_news_rss, "https://news.google.com", "rss",
             "no key, RSS only"),
    Provider("bing_news_rss", fetch_bing_news_rss, "https://www.bing.com", "rss",
             "format=RSS, no JS needed"),
    Provider("wiki_api", fetch_wiki_api, "https://zh.wikipedia.org", "json",
             "opensearch zh->en, origin=* + Api-User-Agent, REST summary fallback"),
    Provider("marginalia", fetch_marginalia, "https://search.marginalia.nu", "html",
             "small-web index, narrow"),
    Provider("hn_algolia", fetch_hn_algolia, "https://hn.algolia.com", "json",
             "HN search API, no key"),
    Provider("github_api", fetch_github_api, "https://api.github.com", "json",
             "10 req/min anonymous"),
    Provider("arxiv_api", fetch_arxiv_api, "http://export.arxiv.org", "atom",
             "Atom feed, English corpus"),
)

PROVIDERS: dict[str, Provider] = {spec.name: spec for spec in _PROVIDER_SPECS}

# Priority order, measured 2026-12-10 on the operator's box (direct egress, zh-CN):
#   verified-good : ddg_lite ddg_html bing_cn baidu so360 bing_news_rss google_news_rss hn_algolia
#   unverified    : brave yandex baidu_news wiki_api marginalia github_api arxiv_api
#   known-walled  : searxng (per-instance) sogou (SourceVerifyCode) mojeek (no usable hits)
# Verified-good providers lead, walled ones sit at the tail so `auto` stops burning a
# captcha round-trip on every query.  `last_good.json` can reorder the head at runtime.
DEFAULT_ORDER: tuple[str, ...] = (
    "ddg_lite",
    "ddg_html",
    "bing_cn",
    "baidu",
    "so360",
    "bing_news_rss",
    "google_news_rss",
    "hn_algolia",
    "searxng",
    "baidu_news",
    "brave",
    "yandex",
    "wiki_api",
    "marginalia",
    "github_api",
    "arxiv_api",
    "sogou",
    "mojeek",
)


def provider_names() -> list[str]:
    return list(DEFAULT_ORDER)


def fetch(
    provider: str, query: str, limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
) -> list[dict]:
    """Single-provider fetch. Raises ProviderFailure with a machine-readable reason."""
    spec = PROVIDERS.get(provider)
    if spec is None:
        raise ProviderFailure(NETWORK, f"unknown provider: {provider}")
    return spec.fetch(query, limit, timeout, client)


# --------------------------------------------------------------------------------------
# Cache
# --------------------------------------------------------------------------------------
def default_cache_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CACHE_HOME")
    if not base:
        base = str(Path.home() / ".cache")
    return Path(base) / "drl-search-cache"


def cache_key(provider: str, query: str, limit: int) -> str:
    digest = hashlib.sha1(f"{provider}\x00{query}\x00{int(limit)}".encode("utf-8"))
    return digest.hexdigest()


LAST_GOOD_FILE = "last_good.json"
HEALTH_FILE = "provider_health.json"
_RUNTIME_LAST_GOOD: str | None = None
_HEALTH: dict[str, dict] = {}


def last_good_provider(cache: "Cache | None" = None) -> str | None:
    """Persisted winner of the previous run, else this process's winner."""
    if cache is not None:
        name = cache.last_good()
        if name:
            return name
    return _RUNTIME_LAST_GOOD


def remember_last_good(name: str, cache: "Cache | None" = None) -> None:
    global _RUNTIME_LAST_GOOD
    if name not in PROVIDERS:
        return
    _RUNTIME_LAST_GOOD = name
    if cache is not None:
        cache.set_last_good(name)


def promote(names: Sequence[str], first: str | None) -> list[str]:
    """Move `first` to the head of the candidate list (no-op when absent)."""
    if not first or first not in names:
        return list(names)
    return [first] + [n for n in names if n != first]


class Cache:
    """Tiny on-disk JSON cache. One file per (provider, query, limit)."""

    def __init__(self, directory: Path | str | None = None, ttl: float = CACHE_TTL) -> None:
        self.dir = Path(directory) if directory else default_cache_dir()
        self.ttl = float(ttl)

    def _path(self, provider: str, query: str, limit: int) -> Path:
        return self.dir / f"{cache_key(provider, query, limit)}.json"

    def get(self, provider: str, query: str, limit: int) -> list[dict] | None:
        path = self._path(provider, query, limit)
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return None
        if not isinstance(payload, dict):
            return None
        created = payload.get("created_at")
        if not isinstance(created, (int, float)) or (time.time() - created) > self.ttl:
            return None
        items = payload.get("items")
        if not isinstance(items, list) or not items:
            return None
        return [it for it in items if isinstance(it, dict) and it.get("url")]

    def put(self, provider: str, query: str, limit: int, items: Sequence[dict]) -> None:
        if not items:
            return
        payload = {
            "provider": provider,
            "query": query,
            "limit": int(limit),
            "created_at": time.time(),
            "items": list(items),
        }
        self._write_json(f"{cache_key(provider, query, limit)}.json", payload)

    # -- last-good provider ---------------------------------------------------------
    # The complaint was "every run starts at the same endpoint that answers 402".  The
    # winner of the previous run is persisted and promoted to the head of the ladder.
    def last_good(self) -> str | None:
        try:
            payload = json.loads((self.dir / LAST_GOOD_FILE).read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return None
        name = payload.get("provider") if isinstance(payload, dict) else payload
        return name if isinstance(name, str) and name in PROVIDERS else None

    def set_last_good(self, provider: str) -> None:
        global _RUNTIME_LAST_GOOD
        if provider not in PROVIDERS:
            return
        _RUNTIME_LAST_GOOD = provider
        self._write_json(
            LAST_GOOD_FILE, {"provider": provider, "at": _iso_now(), "version": __version__}
        )

    # -- provider health ------------------------------------------------------------
    def health(self) -> dict[str, dict]:
        try:
            payload = json.loads((self.dir / HEALTH_FILE).read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return {}
        return payload if isinstance(payload, dict) else {}

    def set_health(self, data: dict[str, dict]) -> None:
        self._write_json(HEALTH_FILE, data)

    def _write_json(self, name: str, payload: Any) -> None:
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            (self.dir / name).write_text(
                json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except OSError:
            pass


# --------------------------------------------------------------------------------------
# Provider health registry (in-process + persisted next to the cache)
# --------------------------------------------------------------------------------------
def _iso_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime())


def record_health(
    provider: str, ok: bool, reason: str | None, cache: "Cache | None" = None
) -> dict:
    """Remember which backend is currently carrying the load."""
    entry = _HEALTH.setdefault(
        provider,
        {"ok": None, "last_reason": None, "last_ok_at": None, "last_checked_at": None},
    )
    now = _iso_now()
    entry["ok"] = bool(ok)
    entry["last_reason"] = None if ok else reason
    entry["last_checked_at"] = now
    if ok:
        entry["last_ok_at"] = now
    if cache is not None:
        merged = cache.health()
        merged[provider] = dict(entry)
        cache.set_health(merged)
    return entry


def load_health(cache: "Cache | None") -> None:
    """Merge persisted health into the process view (newer in-process data wins)."""
    if cache is None:
        return
    for name, entry in cache.health().items():
        if name in PROVIDERS and isinstance(entry, dict) and name not in _HEALTH:
            _HEALTH[name] = entry


def health_snapshot(names: Sequence[str] | None = None) -> dict[str, dict]:
    order = {name: i for i, name in enumerate(DEFAULT_ORDER)}
    picked = [n for n in _HEALTH if names is None or n in names]
    picked.sort(key=lambda n: (order.get(n, 999), n))
    return {n: dict(_HEALTH[n]) for n in picked}


# --------------------------------------------------------------------------------------
# Scheduler
# --------------------------------------------------------------------------------------
def resolve_candidates(
    backend: str = "auto",
    only: Sequence[str] | str | None = None,
    skip: Sequence[str] | str | None = None,
    order: Sequence[str] | None = None,
) -> list[str]:
    """Priority list -> concrete candidate list for this run."""
    base_order = list(order or DEFAULT_ORDER)
    unknown: list[str] = []
    if backend and backend not in ("auto", ""):
        names = [backend]
        if backend not in PROVIDERS:
            unknown.append(backend)
    elif only:
        names = _split_csv(only)
        unknown = [n for n in names if n not in PROVIDERS]
    else:
        names = base_order
    skipset = set(_split_csv(skip))
    if unknown:
        raise ValueError("unknown provider(s): " + ", ".join(unknown))
    out: list[str] = []
    for name in names:
        if name in PROVIDERS and name not in skipset and name not in out:
            out.append(name)
    return out


def _split_csv(value: Sequence[str] | str | None) -> list[str]:
    if not value:
        return []
    if isinstance(value, str):
        value = [value]
    out: list[str] = []
    for chunk in value:
        for part in str(chunk).replace(";", ",").split(","):
            name = part.strip()
            if name:
                out.append(name)
    return out


def _attempt_one(
    client: HttpClient,
    name: str,
    query: str,
    limit: int,
    timeout: float,
    cache: Cache | None,
    require_relevance: bool | None = None,
) -> tuple[list[dict] | None, dict]:
    """Run one provider. Never raises; returns (items|None, attempt-record)."""
    started = time.monotonic()
    if cache is not None:
        cached = cache.get(name, query, limit)
        if cached:
            record_health(name, True, None, cache)
            return cached, {
                "provider": name,
                "status": "hit",
                "reason": "CACHE",
                "ms": 0,
                "count": len(cached),
            }
    try:
        items = PROVIDERS[name].fetch(query, limit, timeout, client)
    except ProviderFailure as exc:
        record_health(name, False, exc.reason, cache)
        return None, exc.as_attempt(name, _ms_since(started))
    except Exception as exc:  # noqa: BLE001 - one provider must never break the pool
        record_health(name, False, NETWORK, cache)
        return None, {
            "provider": name,
            "status": "fail",
            "reason": NETWORK,
            "ms": _ms_since(started),
            "detail": f"{type(exc).__name__}: {exc}"[:200],
        }
    if not items:
        record_health(name, False, EMPTY, cache)
        return None, {
            "provider": name,
            "status": "fail",
            "reason": EMPTY,
            "ms": _ms_since(started),
        }
    if cache is not None:
        cache.put(name, query, limit, items)
    record_health(name, True, None, cache)
    return items, {
        "provider": name,
        "status": "ok",
        "reason": None,
        "ms": _ms_since(started),
        "count": len(items),
    }


def _envelope(
    query: str,
    provider: str | None,
    items: Sequence[dict],
    attempts: Sequence[dict],
    *,
    degraded: bool,
    error: str | None = None,
    started: float | None = None,
    names: Sequence[str] | None = None,
) -> dict:
    payload: dict[str, Any] = {
        "ok": provider is not None,
        "query": query,
        "provider": provider,
        "count": len(items),
        "attempts": list(attempts),
        "items": list(items),
        "degraded": bool(degraded),
        "schema": SCHEMA,
        "version": __version__,
    }
    health = health_snapshot(names)
    if health:
        payload["provider_health"] = health
    if error:
        payload["error"] = error
    if started is not None:
        payload["elapsed_ms"] = _ms_since(started)
    return payload


def search(
    query: str,
    *,
    limit: int = DEFAULT_LIMIT,
    backend: str = "auto",
    only: Sequence[str] | str | None = None,
    skip: Sequence[str] | str | None = None,
    parallel: bool = False,
    timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
    cache: Cache | None = None,
    max_workers: int = 6,
    order: Sequence[str] | None = None,
    require_relevance: bool | None = None,
) -> dict:
    """Run the fallback ladder. Always returns an envelope, never raises on provider errors."""
    started = time.monotonic()
    text = (query or "").strip()
    if not text:
        return _envelope("", None, [], [], degraded=True, error="EMPTY_QUERY", started=started)
    try:
        candidates = resolve_candidates(backend=backend, only=only, skip=skip, order=order)
    except ValueError as exc:
        return _envelope(text, None, [], [], degraded=True,
                         error=f"UNKNOWN_PROVIDER: {exc}", started=started)
    if not candidates:
        return _envelope(text, None, [], [], degraded=True, error="NO_CANDIDATE", started=started)

    load_health(cache)
    # `auto` with no explicit list starts from whoever carried the last run, so a run does
    # not begin by re-hitting the endpoint that just answered 402.
    autopick = backend in ("auto", "") and not only and not order
    if autopick:
        candidates = promote(candidates, last_good_provider(cache))

    cli = client or HttpClient(timeout=timeout)
    attempts: list[dict] = []

    if parallel:
        results: dict[str, tuple[list[dict] | None, dict]] = {}
        workers = max(1, min(int(max_workers), len(candidates)))
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {
                pool.submit(
                    _attempt_one, cli, name, text, limit, timeout, cache, require_relevance
                ): name
                for name in candidates
            }
            for future in concurrent.futures.as_completed(futures):
                name = futures[future]
                try:
                    results[name] = future.result()
                except Exception as exc:  # noqa: BLE001
                    results[name] = (None, {"provider": name, "status": "fail",
                                            "reason": NETWORK, "ms": 0,
                                            "detail": f"{type(exc).__name__}: {exc}"})
        for name in candidates:
            attempts.append(results.get(name, (None, {"provider": name, "status": "fail",
                                                      "reason": NETWORK, "ms": 0}))[1])
        for name in candidates:
            items, _ = results.get(name, (None, {}))
            if items:
                remember_last_good(name, cache)
                return _envelope(text, name, items, attempts, names=candidates,
                                 degraded=name != candidates[0], started=started)
        return _envelope(text, None, [], attempts, names=candidates, degraded=True,
                         error="ALL_PROVIDERS_FAILED", started=started)

    for name in candidates:
        items, record = _attempt_one(
            cli, name, text, limit, timeout, cache, require_relevance
        )
        attempts.append(record)
        if items:
            remember_last_good(name, cache)
            return _envelope(text, name, items, attempts, names=candidates,
                             degraded=name != candidates[0], started=started)
    return _envelope(text, None, [], attempts, names=candidates, degraded=True,
                     error="ALL_PROVIDERS_FAILED", started=started)


def probe(
    providers: Sequence[str] | None = None,
    *,
    query: str = "deep research",
    limit: int = 5,
    timeout: float = DEFAULT_TIMEOUT,
    client: HttpClient | None = None,
    max_workers: int = 8,
    skip: Sequence[str] | str | None = None,
    cache: "Cache | None" = None,
) -> dict:
    """Concurrent availability matrix: the only honest answer to "which backend is alive"."""
    names = [n for n in (providers or list(DEFAULT_ORDER)) if n in PROVIDERS]
    skipset = set(_split_csv(skip))
    names = [n for n in names if n not in skipset]
    load_health(cache)
    cli = client or HttpClient(timeout=timeout)
    started = time.monotonic()
    rows: list[dict] = []

    def _one(name: str) -> dict:
        t0 = time.monotonic()
        time.sleep(random.random() * 0.25)  # spread the burst, 8 workers hit 8 hosts at once
        try:
            items = PROVIDERS[name].fetch(query, limit, timeout, cli)
        except ProviderFailure as exc:
            record_health(name, False, exc.reason, cache)
            return {"provider": name, "ok": False, "reason": exc.reason,
                    "ms": _ms_since(t0), "count": 0, "sample": "", "detail": exc.detail[:160]}
        except Exception as exc:  # noqa: BLE001
            record_health(name, False, NETWORK, cache)
            return {"provider": name, "ok": False, "reason": NETWORK, "ms": _ms_since(t0),
                    "count": 0, "sample": "", "detail": f"{type(exc).__name__}: {exc}"[:160]}
        record_health(name, bool(items), None if items else EMPTY, cache)
        return {"provider": name, "ok": bool(items), "reason": None if items else EMPTY,
                "ms": _ms_since(t0), "count": len(items),
                "sample": (items[0]["title"][:80] if items else "")}

    workers = max(1, min(int(max_workers), max(1, len(names))))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        for row in pool.map(_one, names):
            rows.append(row)

    order = {name: i for i, name in enumerate(names)}
    rows.sort(key=lambda r: order.get(r["provider"], 999))
    alive = [r["provider"] for r in rows if r["ok"]]
    return {
        "ok": True,
        "schema": ACTIVEC_SCHEMA,
        "mode": "probe",
        "query": query,
        "elapsed_ms": _ms_since(started),
        "count_total": len(rows),
        "count_alive": len(alive),
        "usable": bool(alive),
        "alive": alive,
        "dead": [r["provider"] for r in rows if not r["ok"]],
        "rows": rows,
        "provider_health": health_snapshot(names),
    }


# --------------------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------------------
def _w(text: str) -> int:
    """Display width: CJK counts double."""
    width = 0
    for ch in text:
        width += 2 if re.match(rf"[{_CJK_CLASS}\uff00-\uffef\u3000-\u303f]", ch) else 1
    return width


def _pad(text: str, width: int) -> str:
    text = text if len(text) <= width else text[: max(1, width - 1)] + "…"
    return text + " " * max(0, width - _w(text))


def render_json(payload: dict) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2)


def render_md(payload: dict) -> str:
    if payload.get("mode") == "probe":
        lines = [
            f"# Search backend probe — `{payload.get('query', '')}`",
            "",
            f"- alive: **{payload.get('count_alive')}/{payload.get('count_total')}**",
            f"- elapsed: {payload.get('elapsed_ms')} ms",
            "",
            "| provider | ok | reason | ms | n | sample |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for row in payload.get("rows", []):
            lines.append(
                f"| {row['provider']} | {'yes' if row['ok'] else 'no'} | "
                f"{row.get('reason') or '-'} | {row['ms']} | {row['count']} | "
                f"{(row.get('sample') or '').replace('|', '/')} |"
            )
        return "\n".join(lines) + "\n"

    lines = [
        f"# Search — `{payload.get('query', '')}`",
        "",
        f"- ok: **{payload.get('ok')}**  provider: **{payload.get('provider') or '-'}**  "
        f"count: {payload.get('count')}  degraded: {payload.get('degraded')}",
    ]
    if payload.get("error"):
        lines.append(f"- error: `{payload['error']}`")
    lines += ["", "| # | title | provider | url |", "| --- | --- | --- | --- |"]
    for item in payload.get("items", []):
        lines.append(
            f"| {item.get('rank')} | {item.get('title', '').replace('|', '/')} | "
            f"{item.get('provider')} | {item.get('url', '').replace('|', '/')} |"
        )
    if payload.get("attempts"):
        lines += ["", "## attempts", "", "| provider | status | reason | ms |", "| --- | --- | --- | --- |"]
        for att in payload["attempts"]:
            lines.append(
                f"| {att['provider']} | {att['status']} | {att.get('reason') or '-'} | {att['ms']} |"
            )
    return "\n".join(lines) + "\n"


def render_table(payload: dict) -> str:
    if payload.get("mode") == "probe":
        head = ["provider", "ok", "reason", "ms", "n", "sample"]
        widths = [18, 4, 22, 7, 4, 40]
        out = ["  ".join(_pad(h, w) for h, w in zip(head, widths)),
               "  ".join("-" * w for w in widths)]
        for row in payload.get("rows", []):
            cells = [row["provider"], "yes" if row["ok"] else "no",
                     row.get("reason") or "-", str(row["ms"]), str(row["count"]),
                     row.get("sample") or ""]
            out.append("  ".join(_pad(c, w) for c, w in zip(cells, widths)))
        out.append("")
        out.append(f"alive {payload.get('count_alive')}/{payload.get('count_total')}"
                   f"  elapsed {payload.get('elapsed_ms')} ms")
        return "\n".join(out) + "\n"

    out = [
        f"query     {payload.get('query')}",
        f"ok        {payload.get('ok')}   provider {payload.get('provider') or '-'}"
        f"   count {payload.get('count')}   degraded {payload.get('degraded')}",
    ]
    if payload.get("error"):
        out.append(f"error     {payload['error']}")
    out.append("")
    widths = [4, 56, 14, 60]
    out.append("  ".join(_pad(h, w) for h, w in zip(["#", "title", "provider", "url"], widths)))
    out.append("  ".join("-" * w for w in widths))
    for item in payload.get("items", []):
        cells = [str(item.get("rank")), item.get("title", ""), str(item.get("provider")),
                 item.get("url", "")]
        out.append("  ".join(_pad(c, w) for c, w in zip(cells, widths)))
    if payload.get("attempts"):
        out.append("")
        aw = [18, 6, 22, 7]
        out.append("  ".join(_pad(h, w) for h, w in zip(["provider", "status", "reason", "ms"], aw)))
        out.append("  ".join("-" * w for w in aw))
        for att in payload["attempts"]:
            cells = [att["provider"], att["status"], att.get("reason") or "-", str(att["ms"])]
            out.append("  ".join(_pad(c, w) for c, w in zip(cells, aw)))
    return "\n".join(out) + "\n"


RENDERERS: dict[str, Callable[[dict], str]] = {
    "json": render_json,
    "md": render_md,
    "table": render_table,
}


def render(payload: dict, fmt: str = "json") -> str:
    return RENDERERS.get(fmt, render_json)(payload)


# --------------------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------------------
def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT,
                        help=f"per-request timeout seconds (default {DEFAULT_TIMEOUT})")
    parser.add_argument("--format", choices=sorted(RENDERERS), default="json",
                        help="output format (default json)")
    parser.add_argument("--save", default="", help="also write the rendered output to PATH (UTF-8)")
    parser.add_argument("--proxy", default="", help="http proxy, e.g. http://127.0.0.1:7890")
    parser.add_argument("--only", default="", help="comma separated provider allow-list")
    parser.add_argument("--skip", default="", help="comma separated provider deny-list")
    parser.add_argument("--cache-dir", default="",
                        help="cache directory (default %%LOCALAPPDATA%%\\drl-search-cache)")
    parser.add_argument("--no-cache", action="store_true",
                        help="disable the local cache, last_good.json and provider_health.json")
    parser.add_argument("--ttl", type=float, default=CACHE_TTL, help="cache TTL seconds (default 3600)")
    parser.add_argument("--no-warmup", action="store_true",
                        help="skip the per-provider homepage cookie warm-up")
    parser.add_argument("--insecure", action="store_true", help="do not verify TLS certificates")
    parser.add_argument("--max-workers", type=int, default=6, help="probe / parallel workers")


def _search_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="research_search_backends.py",
        description="Multi-backend web search with captcha / 402 / quota / relevance fallback.",
        epilog=(
            "subcommands:\n"
            "  probe    concurrent availability matrix for every provider\n"
            "\n"
            "examples:\n"
            '  python scripts/research_search_backends.py "深度研究 验证墙"\n'
            '  python scripts/research_search_backends.py "q" --backend ddg_lite --format md\n'
            '  python scripts/research_search_backends.py "q" --only ddg_lite,searxng --skip brave\n'
            '  python scripts/research_search_backends.py "q" --parallel-probe --save out.json\n'
            "  python scripts/research_search_backends.py probe --format table\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("query", nargs="+", help="search query")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="max results (default 10)")
    parser.add_argument("--backend", default="auto",
                        help="auto (default) or one provider name")
    parser.add_argument("--parallel-probe", action="store_true",
                        help="query every candidate concurrently, keep the best-priority success")
    parser.add_argument("--order", default="", help="comma separated custom priority order")
    parser.add_argument("--no-relevance-check", action="store_true",
                        help="disable the IRRELEVANT gate (accept rewritten result sets)")
    parser.add_argument("--searx-instances", default="",
                        help="comma separated SearXNG base URLs (overrides built-ins)")
    _add_common(parser)
    return parser


def _probe_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="research_search_backends.py probe",
        description="Concurrently probe every search provider and print an availability matrix.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  python scripts/research_search_backends.py probe\n"
            "  python scripts/research_search_backends.py probe --format table\n"
            "  python scripts/research_search_backends.py probe --only ddg_lite,bing_cn\n"
        ),
    )
    parser.add_argument("--query", default="deep research", help="probe query")
    parser.add_argument("--limit", type=int, default=5, help="results requested per provider")
    parser.add_argument("--searx-instances", default="", help="comma separated SearXNG base URLs")
    _add_common(parser)
    return parser


def _client_from_args(ns: argparse.Namespace, timeout: float) -> HttpClient:
    if getattr(ns, "no_warmup", False):
        set_warmup(False)
    return HttpClient(
        timeout=timeout,
        proxy=(getattr(ns, "proxy", "") or "").strip() or None,
        warmup=not getattr(ns, "no_warmup", False),
        insecure=bool(getattr(ns, "insecure", False)),
    )


def _cache_from_args(ns: argparse.Namespace) -> "Cache | None":
    if getattr(ns, "no_cache", False):
        return None
    raw = (getattr(ns, "cache_dir", "") or "").strip()
    directory = Path(raw).expanduser() if raw else default_cache_dir()
    return Cache(directory, ttl=float(getattr(ns, "ttl", CACHE_TTL) or CACHE_TTL))


def _emit(ns: argparse.Namespace, payload: dict, exit_code: int) -> int:
    text = render(payload, getattr(ns, "format", "json"))
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001 - older / wrapped streams
        pass
    sys.stdout.write(text if text.endswith("\n") else text + "\n")
    save = (getattr(ns, "save", "") or "").strip()
    if save:
        path = Path(save).expanduser()
        if path.parent and str(path.parent):
            path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    return exit_code


def main(argv: Sequence[str] | None = None) -> int:
    args = [str(a) for a in (sys.argv[1:] if argv is None else argv)]
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        pass

    if args and args[0] == "probe":
        ns = _probe_parser().parse_args(args[1:])
        if ns.searx_instances:
            set_searx_instances(_split_csv(ns.searx_instances))
        client = _client_from_args(ns, ns.timeout)
        try:
            names = resolve_candidates(only=ns.only or None, skip=ns.skip or None)
        except ValueError as exc:
            return _emit(ns, {"ok": False, "mode": "probe", "error": f"UNKNOWN_PROVIDER: {exc}"}, 2)
        payload = probe(
            names, query=ns.query, limit=ns.limit, timeout=ns.timeout,
            client=client, max_workers=ns.max_workers, skip=ns.skip or None,
            cache=_cache_from_args(ns),
        )
        return _emit(ns, payload, 0)

    parser = _search_parser()
    ns = parser.parse_args(args)
    if ns.searx_instances:
        set_searx_instances(_split_csv(ns.searx_instances))
    if ns.no_relevance_check:
        set_relevance_check(False)

    query = " ".join(ns.query).strip()
    client = _client_from_args(ns, ns.timeout)
    cache = _cache_from_args(ns)

    payload = search(
        query,
        limit=ns.limit,
        backend=ns.backend,
        only=ns.only or None,
        skip=ns.skip or None,
        parallel=ns.parallel_probe,
        timeout=ns.timeout,
        client=client,
        cache=cache,
        max_workers=ns.max_workers,
        order=_split_csv(ns.order) or None,
        require_relevance=False if ns.no_relevance_check else None,
    )
    if not payload.get("ok") and str(payload.get("error", "")).startswith("UNKNOWN_PROVIDER"):
        return _emit(ns, payload, 2)
    return _emit(ns, payload, 0 if payload.get("ok") else 3)


if __name__ == "__main__":
    raise SystemExit(main())
