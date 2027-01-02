"""Fetch a page through a ladder of transports instead of giving up at the first wall.

Order (each step recorded in ``attempts``):

1. ``direct``      browser-like GET; a 200 with a thin body still counts as a wall, not success
2. ``json_state``  no network change: pull ``__INITIAL_STATE__`` / ``__NEXT_DATA__`` /
                   ``__NUXT__`` / JSON-LD out of the HTML already fetched. This is how SPA
                   price pages (即梦 / 可灵) are read without a browser.
3. ``jina_reader`` Jina Reader, China mirror first (see research_jina_reader.py)
4. ``wayback``     archive.org availability API -> snapshot URL
5. ``cors_proxy``  public CORS relays (kept last: they break often)

Everything is anonymous. No cookie/token is read. Wall detection is shared with
``research_egress_probe`` so "unreachable" and "walled" stay distinguishable.

CLI:
    python scripts/research_fetch_fallback.py URL [--want text|html|json] [--save OUT]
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
import json
import os
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from research_egress_probe import _visible_text, blocking_walls, detect_walls  # noqa: E402
from research_egress import (  # noqa: E402
    classify_error,
    detect_proxy,
    proxy_label,
    retry_disabled,
    should_retry,
)
from research_jina_reader import READER_ENDPOINTS, fetch_reader  # noqa: E402

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
THIN_BODY_CHARS = 150
#: Seconds to wait before the single 429 retry on the direct rung. Rate limiting is an
#: interface state the caller cannot see (and cannot know how long to wait for), so the
#: wait belongs here. Bounded to keep a fetch call predictable; 0 skips the wait but keeps
#: the single retry, which is what the test suite uses.
RATE_LIMIT_BACKOFF_SECONDS = 2.0
#: Upper bound on any single rate-limit wait, including one a host asks for via Retry-After.
RATE_LIMIT_MAX_WAIT_SECONDS = 60.0
#: Wording that marks a short page as the target's "not found" page rather than content.
#: Checked only on bodies under ~1200 visible chars, where such phrasing cannot plausibly be
#: the article itself talking about 404s.
NOT_FOUND_SIGNATURES = (
    "not found", "404", "no such", "does not exist", "page cannot be found",
    "页面不存在", "无法访问", "未找到", "找不到页面",
)

WAYBACK_AVAILABLE = "https://archive.org/wayback/available?url={url}"
WAYBACK_TEMPLATE = "https://web.archive.org/web/2025/{url}"
CORS_PROXIES = (
    "https://api.codetabs.com/v1/proxy?quest={url}",
    "https://api.allorigins.win/raw?url={url}",
)

STATE_PATTERNS = (
    r"window\.__INITIAL_STATE__\s*=\s*(\{.*?\})\s*;?\s*</script>",
    r"__NEXT_DATA__\"[^>]*>(\{.*?\})</script>",
    r"window\.__NUXT__\s*=\s*(\{.*?\})\s*;?\s*</script>",
    r"<script[^>]+type=\"application/ld\+json\"[^>]*>(\{.*?\})</script>",
)

#: Next.js App Router streams its payload as many sequential JS string literals:
#:   self.__next_f.push([1,"0:{\"a\":…"]);
#: There is no single JSON object to parse, so we decode each literal and concatenate
#: the flight payload before scanning it for prices/amounts.
RSC_PUSH_RE = re.compile(r"self\.__next_f\.push\(\[\s*1\s*,\s*(\"(?:[^\"\\]|\\.)*\")\s*\]\)", re.S)

#: Ordered by precision. Prices on Chinese SPA pricing pages appear as ¥/元 text,
#: as `"price"`/`"amount"` fields, or inside a `priceInfo`/`pricing` blob.
PRICE_PATTERNS = (
    re.compile(r'"?(?:discountPrice|originalPrice|salePrice|unitPrice|price|amount)"?\s*:\s*"?([0-9]+(?:\.[0-9]+)?)"?'),
    re.compile(r"[¥￥]\s*([0-9]+(?:\.[0-9]+)?)"),
    re.compile(r"([0-9]+(?:\.[0-9]+)?)\s*元\s*(?:/|每)?\s*(?:月|年|次|天|秒)?"),
    re.compile(r"([0-9]+)\s*积分"),
)


#: SEC's fair-access policy rejects a browser-shaped User-Agent with HTTP 403 and accepts a
#: descriptive one that names a contact. `sec-filings` always sent a compliant UA, but the
#: generic fetch ladder did not -- so every sec.gov URL through `drl fetch` returned
#: ok=False / 0 chars while the same URL inside the SEC adapter worked. Measured on the
#: NVDA 10-K index: browser UA 403, descriptive UA 200 / 13,550 bytes.
PROGRAMMATIC_UA = "AgentWhollyReach/3.2 (research; contact: local-operator@example.com)"
PROGRAMMATIC_UA_HOSTS = ("sec.gov",)


def _ua_for(url: str) -> str:
    host = urllib.parse.urlsplit(url).hostname or ""
    host = host.lower()
    return PROGRAMMATIC_UA if any(host == h or host.endswith("." + h)
                                  for h in PROGRAMMATIC_UA_HOSTS) else UA


def _request(url: str, timeout: float, referer: str | None = None,
             proxy: str | None = None) -> tuple[int | None, bytes, str | None, dict[str, str]]:
    """One GET. ``proxy=None`` is the direct exit; ``proxy=<url>`` goes through it."""
    headers = {
        "User-Agent": _ua_for(url),
        "Accept": "text/html,application/json,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Accept-Encoding": "identity",
    }
    if referer:
        headers["Referer"] = referer
    request = urllib.request.Request(url, headers=headers)
    context = ssl.create_default_context()
    try:
        # Direct keeps the exact call the ladder always made (``urlopen`` + context);
        # a proxied attempt needs an opener, and ``OpenerDirector.open`` takes no
        # ``context`` keyword — the TLS context rides on the HTTPSHandler instead.
        if proxy:
            opener = urllib.request.build_opener(
                urllib.request.ProxyHandler({"http": proxy, "https": proxy}),
                urllib.request.HTTPSHandler(context=context),
            )
            with opener.open(request, timeout=timeout) as response:
                # Third slot is the ERROR; every caller names it that way
                # (`status, raw, error = _request(...)`). Returning the final URL here put a
                # URL into every successful attempt's `error` field, so a healthy fetch
                # logged `error=https://...` and the one diagnostic that mattered (why a
                # fetch failed) was buried in noise.
                return (response.status, response.read(4_000_000), None,
                        {k.lower(): v for k, v in response.headers.items()})
        with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
            return (response.status, response.read(4_000_000), None,
                    {k.lower(): v for k, v in response.headers.items()})
    except urllib.error.HTTPError as exc:
        body = b""
        try:
            body = exc.read(500_000) if exc.fp else b""
        except OSError:
            body = b""
        return (exc.code, body, None,
                {k.lower(): v for k, v in (exc.headers or {}).items()})
    except Exception as exc:  # noqa: BLE001 - transport failure is a recorded fact
        return None, b"", f"{type(exc).__name__}: {exc}"[:160], {}


def _unpack_request(result) -> tuple[int | None, bytes, str | None, dict[str, str]]:
    """Accept both the 4-tuple _request returns and the 3-tuple test doubles return."""
    if len(result) >= 4:
        return result[0], result[1], result[2], dict(result[3] or {})
    return result[0], result[1], result[2] if len(result) > 2 else None, {}


def _parse_retry_after(value: str | None) -> float | None:
    """Seconds to wait from a Retry-After header (delta-seconds or HTTP-date)."""
    if not value:
        return None
    raw = str(value).strip()
    try:
        return max(0.0, float(raw))
    except ValueError:
        pass
    try:
        from email.utils import parsedate_to_datetime
        import datetime as _dt
        when = parsedate_to_datetime(raw)
        if when is None:
            return None
        now = _dt.datetime.now(when.tzinfo or _dt.timezone.utc)
        return max(0.0, (when - now).total_seconds())
    except Exception:  # noqa: BLE001
        return None


def _request_tolerant(url: str, timeout: float, referer: str | None,
                      proxy: str | None) -> tuple[int | None, bytes, str | None]:
    """``_request`` with the proxy kwarg, tolerating a narrower monkeypatched double."""
    try:
        return _request(url, timeout, referer=referer, proxy=proxy)
    except TypeError:
        return _request(url, timeout, referer=referer)


def _direct_via_proxy(url: str, timeout: float, referer: str | None,
                      proxy: str | None) -> dict[str, Any] | None:
    """Re-run the direct attempt through an exit proxy after a *transport* failure.

    Returns ``{"status", "raw", "error", "egress", "proxy_source", "direct_ok"}`` or
    ``None`` when the retry is disabled, not warranted (the peer already answered) or no
    proxy exists. The caller records both attempts, so nothing is swallowed.
    """
    if retry_disabled():
        return None
    found = detect_proxy(proxy)
    if not found["proxy"]:
        return None
    status, raw, error, _h = _unpack_request(
        _request_tolerant(url, timeout, referer, found["proxy"]))
    return {"status": status, "raw": raw, "error": error,
            "egress": proxy_label(found["proxy"]), "proxy_source": found["source"],
            "proxy": found["proxy"]}


def extract_rsc_text(html: str) -> str:
    """Decode Next.js flight payload chunks (`self.__next_f.push([1,"…"])`) and join them."""
    if "self.__next_f.push" not in html:
        return ""
    parts: list[str] = []
    for match in RSC_PUSH_RE.finditer(html):
        try:
            parts.append(json.loads(match.group(1)))
        except (json.JSONDecodeError, ValueError):
            continue
    return "".join(parts)


def extract_prices(text: str, limit: int = 40) -> list[str]:
    """Pull price-looking numbers out of a flight payload or a rendered body."""
    found: list[str] = []
    for pattern in PRICE_PATTERNS:
        for match in pattern.finditer(text or ""):
            value = match.group(1)
            try:
                if float(value) <= 0:
                    continue
            except ValueError:
                continue
            if value not in found:
                found.append(value)
            if len(found) >= limit:
                return found
    return found


def extract_json_state(html: str) -> dict[str, Any]:
    """Pull embedded JSON state out of an SPA shell. Returns {} when nothing parses."""
    found: dict[str, Any] = {}
    for index, pattern in enumerate(STATE_PATTERNS):
        for match in re.finditer(pattern, html, re.S):
            raw = match.group(1)
            candidates = [raw]
            if raw.startswith("{") and '\\"' in raw:
                candidates.append(raw.replace('\\"', '"'))
            for candidate in candidates:
                try:
                    parsed = json.loads(candidate)
                except (json.JSONDecodeError, ValueError):
                    continue
                found[f"state_{index}_{len(found)}"] = parsed
                break
    return found


def flatten_strings(node: Any, out: list[str], depth: int = 0) -> None:
    """Collect leaf strings from parsed JSON (bounded) so callers can grep prices/text."""
    if depth > 12 or len(out) > 4000:
        return
    if isinstance(node, str):
        if len(node) > 1:
            out.append(node)
    elif isinstance(node, bool):
        return
    elif isinstance(node, (int, float)):
        # Prices and counts are usually numeric leaves; keep them greppable.
        out.append(str(node))
    elif isinstance(node, dict):
        for value in node.values():
            flatten_strings(value, out, depth + 1)
    elif isinstance(node, list):
        for value in node:
            flatten_strings(value, out, depth + 1)


def try_json_state(html: str) -> dict[str, Any] | None:
    states = extract_json_state(html)
    if states:
        strings: list[str] = []
        for value in states.values():
            flatten_strings(value, strings)
        text = "\n".join(strings)
        return {"states": states, "text": text, "keys": list(states)[:12], "via": "embedded_json"}
    # Next.js App Router: no single object, but the flight payload still carries the data.
    rsc = extract_rsc_text(html)
    if rsc.strip():
        prices = extract_prices(rsc)
        return {"states": {}, "text": rsc, "keys": ["__next_f"], "via": "next_f_flight",
                "prices": prices}
    return None


def wayback(url: str, timeout: float) -> dict[str, Any]:
    status, body, error, _h = _unpack_request(
        _request(WAYBACK_AVAILABLE.format(url=urllib.parse.quote(url, safe="")), timeout))
    if error or not body:
        return {"ok": False, "reason": error or f"HTTP_{status}"}
    try:
        payload = json.loads(body.decode("utf-8", "replace"))
    except (json.JSONDecodeError, ValueError):
        return {"ok": False, "reason": "AVAILABILITY_NOT_JSON"}
    snapshot = (payload.get("archived_snapshots") or {}).get("closest") or {}
    if not snapshot.get("available") or not snapshot.get("url"):
        return {"ok": False, "reason": "NO_SNAPSHOT"}
    target = snapshot["url"]
    status, body, error, _h = _unpack_request(_request(target, timeout))
    if error or not body:
        return {"ok": False, "reason": error or f"HTTP_{status}", "snapshot": target}
    return {"ok": True, "snapshot": target, "status": status, "raw": body,
            "text": body.decode("utf-8", "replace")}


def _inspect(status: int | None, raw: bytes):
    """One payload -> ``(html, walls, visible, blocking, thin, ok)`` for either exit."""
    html = raw.decode("utf-8", "replace") if raw else ""
    visible = _visible_text(html) if html else ""
    walls = detect_walls(html) if html else []
    blocking = blocking_walls(html, len(visible)) if html else []
    thin = status == 200 and len(visible) < THIN_BODY_CHARS
    ok = bool(status == 200 and not blocking and not thin)
    return html, walls, visible, blocking, thin, ok


def fetch(url: str, *, want: str = "text", timeout: float = 20.0, use_jina: bool = True,
          use_wayback: bool = True, use_cors: bool = True,
          use_browser: bool | str = "auto", browser_wait_ms: int = 2500,
          prefer: str = "text", proxy: str | None = None) -> dict[str, Any]:
    """Fetch through the ladder, retrying a dead *direct* connection on the proxy once.

    ``proxy``      exit to use for that retry. ``None`` = discover (env -> Windows system
                   proxy -> known local ports); an explicit value is never overridden.
    ``egress_used``in every result: ``direct`` or ``proxy:7890`` — which exit produced
                   the payload, with ``direct_error`` keeping the first failure verbatim.
    """
    attempts: list[dict[str, Any]] = []
    origin = "{0.scheme}://{0.netloc}/".format(urllib.parse.urlparse(url))
    egress_used = "direct"
    direct_error: str | None = None
    direct_status: int | None = None

    def record(via: str, ok: bool, **extra: Any) -> dict[str, Any]:
        entry = {"via": via, "ok": ok, **extra}
        attempts.append(entry)
        return entry

    def with_egress(payload: dict[str, Any]) -> dict[str, Any]:
        payload.setdefault("egress_used", egress_used)
        payload.setdefault("direct_error", direct_error)
        payload.setdefault("direct_status", direct_status)
        return payload

    # 1. direct
    status, raw, error, _headers = _unpack_request(
        _request(url, timeout, referer=origin))
    retried_429 = False
    retry_wait = None
    if status == 429:
        # One bounded retry. The wait honours Retry-After when the host sends it (RFC 9110:
        # delta-seconds or HTTP-date), falling back to the fixed backoff otherwise. Capped at
        # RATE_LIMIT_MAX_WAIT_SECONDS so a host asking for an hour cannot hang a fetch.
        # The backoff constant only controls the WAIT: setting it to 0 keeps the single
        # retry (which is what the tests use) and skips the sleep.
        header_wait = _parse_retry_after(_headers.get("retry-after"))
        if header_wait is not None:
            retry_wait = min(max(header_wait, 0.0), RATE_LIMIT_MAX_WAIT_SECONDS)
        else:
            retry_wait = RATE_LIMIT_BACKOFF_SECONDS
        if retry_wait > 0:
            import time as _time
            _time.sleep(retry_wait)
        retry_status, retry_raw, retry_error, _rh = _unpack_request(
            _request(url, timeout, referer=origin))
        retried_429 = True
        status, raw, error = retry_status, retry_raw, retry_error
    direct_status = status
    direct_error = error
    html, walls, visible, blocking, direct_thin, direct_ok = _inspect(status, raw)
    # Record WHY direct missed. It used to log `reason: None`, so a failed run gave no way
    # to tell a 503 from a TLS reset from a truncated body (seen on the Federal Register
    # 2023-23055 text). Naming the cause costs nothing and does not change the ladder.
    record("direct", direct_ok,
           http_status=status, visible_chars=len(visible), walls=walls, error=error,
           reason=None if direct_ok else (
               f"http_{status}" if status is not None else "transport_error"),
           **({"retried_after_429": True} if retried_429 else {}),
           **({"retry_wait_seconds": round(retry_wait, 2)} if retried_429 else {}),
           egress="direct")
    if status is None and error and should_retry(classify_error(error)):
        # A transport death (TLS EOF / reset / timeout / DNS) is *our* exit talking, not
        # the platform: the same URL through the host's own proxy answers 200/429/403.
        retried = _direct_via_proxy(url, timeout, origin, proxy)
        if retried is not None:
            retried_ok = bool(retried["status"] is not None and 200 <= int(retried["status"]) < 300)
            record("direct_via_proxy", retried_ok, http_status=retried["status"],
                   egress=retried["egress"], proxy_source=retried["proxy_source"],
                   error=retried["error"], direct_error=error)
            if retried["status"] is not None:
                # Keep the proxy's answer as this rung's payload: a 429 through the proxy is
                # a platform verdict, a 200 is proof that direct was the broken part.
                status, raw, error = retried["status"], retried["raw"], retried["error"]
                egress_used = retried["egress"]
                html, walls, visible, blocking, direct_thin, direct_ok = _inspect(status, raw)
        else:
            record("direct_via_proxy", False, reason="egress_retry_skipped", error=error)

    # A PDF is not HTML: the usual rungs hand back raw bytes, and returning them as `text`
    # looks like a successful read of 90k characters that contain no words.
    if raw[:5] == b"%PDF-":
        record("direct", False, reason="pdf_detected", http_status=status)
        try:
            import research_pdf_text as _pdf
            extracted = _pdf.extract_from_bytes(raw, source=url)
        except Exception as exc:  # noqa: BLE001
            extracted = {"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:80]}"}
        if extracted.get("ok"):
            record("pdf_text", True, chars=extracted.get("chars"),
                   pages=extracted.get("pages"))
            return with_egress({
                "ok": True, "via": "pdf_text", "url": url,
                "text": extracted.get("text") or "", "walls": [], "attempts": attempts,
                "pdf_pages": extracted.get("pages"),
                "pdf_cmap_entries": extracted.get("cmap_entries"),
                "pdf_fonts": extracted.get("fonts"),
            })
        return with_egress({
            "ok": False, "via": None, "url": url, "text": "", "walls": [],
            "attempts": attempts, "reason": "pdf_text_unavailable",
            "hint": ("PDF body could not be decoded (no /ToUnicode CMap or non-Identity "
                     "encoding). Fall back to a secondary report for this document."),
            "pdf_error": extracted.get("error"),
        })

    # A direct 200 with real text wins outright; only go hunting inside the page when it did not.
    # ...unless the caller asked for prices: runwayml.com/pricing serves 9,347 chars of prose
    # with zero numbers, so a plain "direct succeeded" return would silently hand back a
    # price-less page. Judge the content the caller needs, not the transport.
    if direct_ok:
        body = html if want == "html" else visible
        direct_prices = extract_prices(body)
        if prefer == "price" and not direct_prices:
            record("direct", False, reason="no_prices_in_direct_text",
                   http_status=direct_status, visible_chars=len(visible))
        else:
            return with_egress({"ok": True,
                                "via": "direct" if egress_used == "direct" else "direct_via_proxy",
                                "url": url, "text": body, "prices": direct_prices,
                                "walls": [], "attempts": attempts,
                                "direct_status": direct_status})

    # 2. json_state from whatever HTML we already have (SPA shells)
    if html:
        state = try_json_state(html)
        if state and state["text"]:
            record("json_state", True, keys=state["keys"], chars=len(state["text"]),
                   state_via=state.get("via"), prices=len(state.get("prices") or []))
            return with_egress({"ok": True, "via": "json_state", "url": url, "text": state["text"],
                                "states": state["states"], "state_via": state.get("via"),
                                "prices": state.get("prices") or [], "walls": walls,
                                "attempts": attempts,
                                "note": "正文取自页面内嵌 JSON/flight 状态，非渲染后 DOM"})
        record("json_state", False, reason="no_embedded_state")

    # 3. jina reader (China mirror first)
    if use_jina:
        result = fetch_reader(url, None, int(timeout))
        jina_text = result.get("text") or ""
        # A mirror can hand back the *challenge page* with HTTP 200 -- zhihu's "安全验证"
        # interstitial is 573 chars of prose, and it used to be accepted as the article.
        jina_walls = blocking_walls(jina_text, len(jina_text)) if jina_text else []
        if result.get("status") == "ok" and jina_text and not jina_walls:
            # A mirror that "succeeds" can still hand back the marketing shell of an SPA
            # (measured on 即梦 pricing: 18k chars, zero prices, redirect to /ai-tool/home).
            # When the caller needs the numbers, that is not success -- keep descending.
            if prefer == "price" and not extract_prices(jina_text):
                record("jina_reader", False, reason="no_prices_in_mirror_text",
                       reader=result.get("reader"), chars=len(jina_text))
            else:
                record("jina_reader", True, reader=result.get("reader"), chars=len(jina_text),
                       prices=len(extract_prices(jina_text)))
                return with_egress({"ok": True, "via": "jina_reader", "url": url, "text": jina_text,
                                    "reader": result.get("reader"),
                                    "prices": extract_prices(jina_text), "walls": walls,
                                    "attempts": attempts})
        elif jina_walls:
            record("jina_reader", False, reason=f"mirror_served_wall:{jina_walls[0]}",
                   reader=result.get("reader"), chars=len(jina_text))
        else:
            record("jina_reader", False,
                   attempts=result.get("reader_attempts"), error=result.get("error"))

    # 4. wayback
    if use_wayback:
        snap = wayback(url, timeout)
        if snap.get("ok"):
            snap_text = snap["text"] if want == "html" else _visible_text(snap["text"])
            snap_prices = extract_prices(snap_text)
            if prefer == "price" and not snap_prices:
                record("wayback", False, reason="no_prices_in_snapshot", snapshot=snap["snapshot"],
                       chars=len(snap_text))
            else:
                record("wayback", True, snapshot=snap["snapshot"], chars=len(snap_text),
                       prices=len(snap_prices))
                return with_egress({"ok": True, "via": "wayback", "url": url, "text": snap_text,
                                    "snapshot": snap["snapshot"], "prices": snap_prices,
                                    "walls": [], "attempts": attempts})
        else:
            record("wayback", False, reason=snap.get("reason"))

    # 5. public CORS relays
    if use_cors:
        for template in CORS_PROXIES:
            proxied = template.format(url=urllib.parse.quote(url, safe=""))
            p_status, p_raw, p_error, _ph = _unpack_request(_request(proxied, timeout))
            p_text = p_raw.decode("utf-8", "replace") if p_raw else ""
            p_walls = detect_walls(p_text) if p_text else []
            ok = p_status == 200 and not p_walls and len(_visible_text(p_text)) >= THIN_BODY_CHARS
            # The relay's own 200 says nothing about the target. A 404 URL came back as
            # ok=True / 263 chars because the relay answered 200 with the target's error
            # page and 263 cleared THIN_BODY_CHARS. Judge the body: a short page carrying
            # not-found wording is a miss, not a read.
            visible_proxy = _visible_text(p_text)
            if ok and len(visible_proxy) < 1200:
                low = visible_proxy.lower()
                if any(sig in low for sig in NOT_FOUND_SIGNATURES):
                    ok = False
                    record("cors_proxy", False, endpoint=template.split("?")[0],
                           http_status=p_status, reason="relay_served_not_found_page",
                           visible_chars=len(visible_proxy))
                    continue
            proxy_body = p_text if want == "html" else _visible_text(p_text)
            proxy_prices = extract_prices(proxy_body)
            if ok and prefer == "price" and not proxy_prices:
                ok = False
            record("cors_proxy", ok, endpoint=template.split("?")[0], http_status=p_status,
                   walls=p_walls, error=p_error, prices=len(proxy_prices))
            if ok:
                return with_egress({"ok": True, "via": "cors_proxy", "url": url, "text": proxy_body,
                                    "endpoint": template.split("?")[0], "prices": proxy_prices,
                                    "attempts": attempts})

    # 5. cloakbrowser: stealth Chromium (Playwright drop-in) that hides the automation
    #    fingerprint, so it passes bot detection that the stock headless browser fails.
    #    Opt-in via CLOAKBROWSER_PYTHON or the agent-reach vendored venv.
    # Explicit opt-in only: the auto decision needs spa_shell/want_numbers, which are
    # computed for the stock browser rung below. Letting cloakbrowser run on "auto" here
    # meant reading variables defined further down (UnboundLocalError), and it also spent
    # a stealth-chromium launch on pages the cheap rungs already handle.
    if use_browser is True:
        try:
            import research_cloakbrowser as cloakbrowser
            cloak_py = cloakbrowser.find_python()
            if cloak_py:
                import tempfile as _ctmp
                _cd = Path(_ctmp.mkdtemp(prefix="cloakbrowser-"))
                _cp = subprocess.run(
                    [sys.executable, str(Path(__file__).resolve().with_name("research_cloakbrowser.py")),
                     "--url", url, "--output-dir", str(_cd),
                     "--timeout", str(max(int(timeout), 60))],
                    capture_output=True, text=True, encoding="utf-8", errors="replace",
                    timeout=max(timeout, 60) * 2)
                _ctext = ""
                if _cp.returncode in (0, 2):
                    _cr = _cd / "cloakbrowser-result.json"
                    if _cr.is_file():
                        import json as _json
                        try:
                            _cj = _json.loads(_cr.read_text(encoding="utf-8"))
                            _ctext = str(((_cj.get("items") or [{}])[0].get("text") or ""))
                        except Exception:
                            _ctext = ""
                if len(_ctext) >= THIN_BODY_CHARS:
                    record("cloakbrowser", True, chars=len(_ctext))
                    return with_egress({"ok": True, "via": "cloakbrowser", "url": url,
                                        "text": _ctext, "walls": [], "attempts": attempts})
                record("cloakbrowser", False, chars=len(_ctext), reason="thin_or_empty")
            else:
                pass  # no venv: the rung never ran, so it does not belong in attempts
        except Exception as exc:  # noqa: BLE001
            record("cloakbrowser", False, reason=f"{type(exc).__name__}")
    # use_browser off: rung skipped entirely, nothing appended to attempts

    # 5. headless browser: the only rung that executes the page's own JS. Reserved for
    #    SPA shells (200 + thin body, or a js_shell wall) because a render costs seconds.
    spa_shell = (status == 200 and direct_thin) or any(w.startswith("js_shell") for w in walls)
    want_numbers = prefer == "price"
    if use_browser is True or (use_browser == "auto" and (spa_shell or want_numbers)):
        try:
            import research_browser_render as browser_render

            rendered = browser_render.render(url, timeout=max(timeout, 30.0),
                                             wait_ms=browser_wait_ms, block_assets=False)
        except ImportError:
            rendered = {"ok": False, "reason": "browser_module_missing"}
        got_text = rendered.get("text") or ""
        record("browser_render", bool(rendered.get("ok") and got_text),
               reason=rendered.get("reason"), chars=len(got_text),
               prices=len(rendered.get("prices") or []), ms=rendered.get("ms"),
               engine=rendered.get("engine"))
        if rendered.get("ok") and got_text:
            return with_egress({"ok": True, "via": "browser_render", "url": url, "text": got_text,
                                "final_url": rendered.get("final_url"), "title": rendered.get("title"),
                                "prices": rendered.get("prices") or [], "walls": walls,
                                "attempts": attempts,
                                "note": "正文由本地无头浏览器渲染取得（页面自带 JS 已执行）"})

    return with_egress({"ok": False, "via": None, "url": url, "text": "", "walls": walls,
                        "attempts": attempts,
                        "hint": "全部通道失败：按 references/anti-wall-3.2.md 记 snippet_only + quote + about，"
                                "不要把它当成'内容不存在'"})


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("url")
    parser.add_argument("--want", choices=("text", "html"), default="text")
    parser.add_argument("--timeout", type=float, default=20.0)
    parser.add_argument("--no-jina", action="store_true")
    parser.add_argument("--no-wayback", action="store_true")
    parser.add_argument("--no-cors", action="store_true")
    parser.add_argument("--browser", choices=("auto", "on", "off"), default="auto",
                        help="headless render as the last rung (default: auto = SPA shells and price lookups)")
    parser.add_argument("--prefer", choices=("text", "price"), default="text",
                        help="price = reject mirror text that carries no numbers and render the page instead")
    parser.add_argument("--browser-wait-ms", type=int, default=2500)
    parser.add_argument("--proxy", default=None,
                        help="exit proxy for retrying a dead direct connection "
                             "(default: env -> wininet -> known local ports -> none)")
    parser.add_argument("--no-proxy-retry", action="store_true",
                        help="never retry a dead direct connection on the proxy")
    parser.add_argument("--save", default=None, help="write the fetched text here (UTF-8)")
    parser.add_argument("--preview", type=int, default=400)
    args = parser.parse_args(argv)

    if args.no_proxy_retry:
        os.environ["DRL_NO_EGRESS_RETRY"] = "1"
    started = time.time()
    result = fetch(args.url, want=args.want, timeout=args.timeout,
                   use_jina=not args.no_jina, use_wayback=not args.no_wayback,
                   use_cors=not args.no_cors,
                   use_browser={"auto": "auto", "on": True, "off": False}[args.browser],
                   browser_wait_ms=args.browser_wait_ms, prefer=args.prefer,
                   proxy=args.proxy)
    report = dict(result)
    if args.save and result.get("text"):
        path = Path(args.save)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(result["text"], encoding="utf-8")
        report["text_file"] = str(path)
    report["text"] = (result.get("text") or "")[: args.preview]
    report["chars"] = len(result.get("text") or "")
    report["elapsed_ms"] = int((time.time() - started) * 1000)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 3


if __name__ == "__main__":
    raise SystemExit(main())
