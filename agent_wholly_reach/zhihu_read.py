"""Zhihu read routes that do **not** need an account — and an honest map of the wall.

Why this module exists
----------------------
``platform_endpoints`` already declares six zhihu rungs, but a probe run on
2026-12-11 showed the important distinction: *the question page and the answers API
are walled, the rest of zhihu is not.*  ``read_question`` therefore walks a ladder of
anonymous routes and records **every** attempt (status / bytes / error) instead of
returning a bare "blocked".

Measured on 2026-12-11 from this host (all anonymous, no account cookies)
--------------------------------------------------------------------------
====================================  ======  ========  ==================================
route                                 status  bytes     what came back
====================================  ======  ========  ==================================
``www/question/<qid>`` (any UA)        403     650     HTML wall, ``<meta id="zh-zse-ck">``
``api/v4/questions/<qid>/answers``     403     214     ``{"code":40362,...}`` 您当前请求存在异常
``api.zhihu.com/questions/<qid>/...``  403     214     same 40362, different host
``api.zhihu.com/questions/<qid>``      403      89     ``code:10003`` 请求参数异常 (app headers)
``api/v4/answers/<aid>``               403     243     ``need_login:true`` -> /account/unhuman
``/api/v4/answers/<aid>/comments``     200   13825     **verified**: 11 comments, Tardis referer
``/tardis/*/ans/<aid>``                200    1255     React shell only, body is client-side
``open.zhihu.com/mssp/.../landing``    200     95     ``{"code":-1,"msg":"Result Is Spam"}``
``www/`` with mobile UA                200  148753     guest feed SSR: 3 answers **with body**
``daily.zhihu.com/api/4/news/<id>``    200    8248     **verified**: full 知乎日报 article body
``rsshub.app/zhihu/question/<qid>``    403    5216     Cloudflare "Just a moment"
``rsshub.* mirrors``                   503    6-7k     RSSHub welcome page, route disabled
``r.jina.ai/<question url>``           200     787     re-renders the unhuman wall, 0 answers
``web.archive.org``                    429       —     rate limited; wayback API: 0 snapshots
``legacy /node/QuestionAnswerListV2``  200      20     ``{"r":0,"msg":[]}`` — retired
====================================  ======  ========  ==================================

Verdict the probe supports
--------------------------
``40362`` is **not** a cookie problem and **not** a blanket IP ban: the comment route
answered 200 from the same IP, in the same second, with no ``x-zse-96``.  Adding a
harvested ``d_c0``, a computed ``x-zse-96`` (three formula variants), the mobile UA and
every ``Referer`` changed nothing — 40362 every time.  The wall is a per-route
risk gate keyed on the requesting IP/device, so the only fixes are a different egress
or a session.  What *does* work anonymously is recorded in ``available()``.

Read-only: no writes, no login, no account cookies.  The only cookies ever carried are
site-issued anonymous ones (``d_c0`` / ``_xsrf``) harvested from the public homepage.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from typing import Any, Iterable

CHECKED_AT = "2026-12-11"

BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
MOBILE_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
             "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
ZSE_93 = "101_3_3.0"
#: the fixed fingerprint the 403 page's own bundle falls back to when ``__g.ck`` is absent
#: (``static.zhihu.com/zse-ck/v4/<hash>.js`` -> ``sc()``); the cookie is "<prefix>-<meta>"
ZSE_CK_PREFIX = ("001_jW6qUp+4t0d1tRMeRGJagzy/QiV+9G/wVKxrqR9JXPCoOooi0pyfL3r5soZ+=3+kFYDElU"
                 "dvxo2uiOHS/hkTIBRmF+fo5sK8qIFXqINikoWzXTZX/5Ug8AxHyopuLC2P")
ZSE_CK_META = re.compile(r'<meta id="zh-zse-ck"[^>]*content="([^"]+)"')

#: base hosts for every route; tests point these at a local server.
HOSTS: dict[str, Any] = {
    "www": "https://www.zhihu.com",
    "api": "https://api.zhihu.com",
    "open": "https://open.zhihu.com",
    "daily": "https://daily.zhihu.com",
    "jina": "https://r.jina.ai",
    "wayback_api": "https://archive.org",
    "wayback": "https://web.archive.org",
    # public RSSHub instances, tried in order; the official one is fronted by Cloudflare
    "rsshub": [
        "https://rsshub.app",
        "https://rsshub.rssforever.com",
        "https://hub.slarker.me",
    ],
}

CACHE_DIR = os.environ.get("AWR_ZHIHU_CACHE") or os.path.join(
    os.path.expanduser("~"), ".cache", "awr", "zhihu")
CACHE_TTL = 3 * 24 * 3600

#: what the wall looks like, keyed by the exact payload fragments measured on 2026-12-11
BLOCK_CODES = {
    "ip_blocked_40362": "您当前请求存在异常",
    "login_required_40353": "请您登录后查看更多专业优质内容",
    "signature_required_10003": "请求参数异常",
    "result_is_spam": "Result Is Spam",
    "token_illegal": "Token Illegal",
    "token_not_found": "not found token",
    "unknown_channel": "unknown source",
    "rsshub_unavailable": "Welcome to RSSHub",
    "cloudflare_challenge": "Just a moment",
    "unhuman_html": "zh-zse-ck",
}

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"[ \t\r\f\v]+")


# ---------------------------------------------------------------------------
# transport
# ---------------------------------------------------------------------------

def _decode(raw: bytes, encoding: str) -> bytes:
    enc = (encoding or "").lower()
    try:
        if "gzip" in enc:
            return gzip.decompress(raw)
        if "deflate" in enc:
            try:
                return zlib.decompress(raw)
            except zlib.error:
                return zlib.decompress(raw, -zlib.MAX_WBITS)
    except Exception:  # noqa: BLE001 - a broken body is a recorded fact, not a crash
        return raw
    return raw


def _http(method: str, url: str, *, headers: dict[str, str] | None = None,
          body: bytes | str | None = None, timeout: float = 20.0,
          proxy: str | None = None) -> dict[str, Any]:
    """One request. Never raises: failures become ``{"status": None, "error": ...}``."""
    hdrs = {
        "User-Agent": BROWSER_UA,
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.6",
        "Accept-Encoding": "identity",
    }
    hdrs.update(headers or {})
    data = body.encode("utf-8") if isinstance(body, str) else body
    handlers: list[urllib.request.BaseHandler] = [
        urllib.request.HTTPSHandler(context=ssl.create_default_context())]
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    request = urllib.request.Request(url, data=data, headers=hdrs, method=method.upper())
    started = time.time()
    set_cookie: list[str] = []
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = _decode(response.read(4_000_000), response.headers.get("content-encoding", ""))
            status = response.status
            final = response.geturl()
            set_cookie = response.headers.get_all("Set-Cookie") or []
    except urllib.error.HTTPError as exc:
        try:
            raw = _decode(exc.read(400_000) or b"", exc.headers.get("content-encoding", "") if exc.headers else "")
        except OSError:
            raw = b""
        status, final = exc.code, url
        set_cookie = (exc.headers.get_all("Set-Cookie") or []) if exc.headers else []
    except Exception as exc:  # noqa: BLE001 - transport failure is evidence
        return {"status": None, "bytes": 0, "text": "", "url": url, "final": url,
                "ms": int((time.time() - started) * 1000),
                "error": f"{type(exc).__name__}: {str(exc)[:120]}"}
    text = raw.decode("utf-8", "replace")
    jar: dict[str, str] = {}
    for header in set_cookie:
        piece = header.split(";", 1)[0]
        if "=" in piece:
            name, value = piece.split("=", 1)
            if name.strip() and value.strip():
                jar[name.strip()] = value.strip()
    return {"status": status, "bytes": len(raw), "text": text, "url": url, "final": final,
            "ms": int((time.time() - started) * 1000), "error": None,
            "content_type": "", "headers": {}, "cookies": jar}


def _json(text: str) -> Any:
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        return None


# ---------------------------------------------------------------------------
# wall classification
# ---------------------------------------------------------------------------

def classify(status: int | None, text: str, *, route: str = "") -> str | None:
    """Name the wall a response hit, or ``None`` when it is a real payload.

    Codes are stable strings a caller can switch on; every one of them is pinned to a
    payload observed in the 2026-12-11 probe (see the module docstring).
    """
    body = text or ""
    if '"code": 40362' in body or '"code":40362' in body or "您当前请求存在异常" in body:
        return "ip_blocked_40362"
    if ('"need_login": true' in body or '"need_login":true' in body or '"code": 40353' in body
            or "请您登录后查看更多专业优质内容" in body):
        return "login_required_40353"
    if ('"code": 10003' in body or '"code":10003' in body
            or "请求参数异常" in body):
        return "signature_required_10003"
    for code, marker in BLOCK_CODES.items():
        if marker in body:
            return code
    if status is None:
        return None
    if status == 200:
        return None
    return f"http_{status}"


def x_zse_96(path_query: str, d_c0: str, *, zse_93: str = ZSE_93) -> str:
    """Best-effort ``x-zse-96``: ``"2.0_" + md5("101_3_3.0+<path?query>+<d_c0>")``.

    The web bundle computes this in JS.  It is reproduced here because a wrong value
    costs nothing (the server answers 40362 either way from this IP), but the caller
    must not read a 40362 as proof that the formula is wrong — see ``available()``.
    """
    payload = f"{zse_93}+{path_query}+{d_c0}"
    return "2.0_" + hashlib.md5(payload.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# parsing helpers
# ---------------------------------------------------------------------------

def _strip_html(value: str, *, limit: int = 6000) -> str:
    text = _TAG_RE.sub(" ", value or "")
    text = (text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<")
            .replace("&gt;", ">").replace("&quot;", '"').replace("&#39;", "'"))
    text = _WS_RE.sub(" ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    return text[:limit]


def _ssr_payload(html: str) -> dict[str, Any] | None:
    match = re.search(r'<script id="js-initialData" type="text/json">(.*?)</script>',
                      html or "", re.S)
    if not match:
        return None
    payload = _json(match.group(1))
    if isinstance(payload, dict):
        return payload
    return None


def _answer_rows(entities: dict[str, Any]) -> Iterable[dict[str, Any]]:
    answers = entities.get("answers") if isinstance(entities, dict) else None
    if not isinstance(answers, dict):
        return []
    rows = []
    for aid, answer in answers.items():
        if not isinstance(answer, dict):
            continue
        author = answer.get("author") if isinstance(answer.get("author"), dict) else {}
        question = answer.get("question") if isinstance(answer.get("question"), dict) else {}
        content = answer.get("content") or ""
        rows.append({
            "id": str(answer.get("id") or aid),
            "author": str(author.get("name") or ""),
            "text": _strip_html(content),
            "text_chars": len(_strip_html(content, limit=1_000_000)),
            "voteup": answer.get("voteupCount") if answer.get("voteupCount") is not None else answer.get("voteup_count"),
            "comments": answer.get("commentCount") if answer.get("commentCount") is not None else answer.get("comment_count"),
            "question_id": str(question.get("id") or ""),
            "question_title": str(question.get("title") or ""),
        })
    return rows


def _question_title(payload: dict[str, Any], qid: str) -> str:
    ents = (payload.get("initialState") or {}).get("entities") or {}
    questions = ents.get("questions") if isinstance(ents, dict) else None
    if isinstance(questions, dict):
        node = questions.get(str(qid))
        if isinstance(node, dict) and node.get("title"):
            return str(node["title"])
    for row in _answer_rows(ents if isinstance(ents, dict) else {}):
        if row.get("question_id") == str(qid) and row.get("question_title"):
            return row["question_title"]
    return ""


def _rss_items(text: str) -> list[dict[str, Any]]:
    items = []
    for match in re.finditer(r"<item>(.*?)</item>", text or "", re.S):
        chunk = match.group(1)
        def pick(tag: str) -> str:
            m = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", chunk, re.S)
            if not m:
                return ""
            value = m.group(1)
            value = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", value, flags=re.S)
            return value.strip()
        body = pick("description") or pick("content:encoded")
        items.append({
            "title": _strip_html(pick("title"), limit=300),
            "link": pick("link"),
            "author": _strip_html(pick("author"), limit=120),
            "text": _strip_html(body),
            "published": pick("pubDate"),
        })
    return items


# ---------------------------------------------------------------------------
# anonymous cookie harvest (site-issued only)
# ---------------------------------------------------------------------------

def _harvest_cookies(timeout: float, proxy: str | None) -> dict[str, str]:
    """GET the public homepage with a mobile UA; keep only anonymous site cookies."""
    result = _http("GET", HOSTS["www"].rstrip("/") + "/", headers={
        "User-Agent": MOBILE_UA, "Accept": "text/html,application/xhtml+xml"}, timeout=timeout,
        proxy=proxy)
    jar = result.get("cookies") or {}
    return {k: v for k, v in jar.items() if k in ("d_c0", "_xsrf", "BEC")}


# ---------------------------------------------------------------------------
# attempts bookkeeping
# ---------------------------------------------------------------------------

def _attempt(route: str, url: str, result: dict[str, Any], code: str | None, *,
             extra: dict[str, Any] | None = None) -> dict[str, Any]:
    status = result.get("status")
    if status is None:
        code = "transport_error"
    row = {
        "route": route,
        "url": url,
        "status": status,
        "bytes": int(result.get("bytes") or 0),
        "error": result.get("error") or code,
        "ms": result.get("ms"),
    }
    if code:
        row["block"] = code
    if extra:
        row.update(extra)
    return row


# ---------------------------------------------------------------------------
# cache (only consulted after every live route failed)
# ---------------------------------------------------------------------------

def _cache_file(kind: str, key: str) -> str:
    safe = re.sub(r"[^0-9A-Za-z_.-]", "_", str(key))[:80]
    return os.path.join(CACHE_DIR, f"{kind}_{safe}.json")


def _cache_write(kind: str, key: str, payload: dict[str, Any]) -> None:
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        blob = {"saved_at": time.time(), "payload": payload}
        with open(_cache_file(kind, key), "w", encoding="utf-8") as handle:
            json.dump(blob, handle, ensure_ascii=False)
    except OSError:
        pass


def _cache_read(kind: str, key: str, ttl: float = CACHE_TTL) -> dict[str, Any] | None:
    path = _cache_file(kind, key)
    try:
        with open(path, encoding="utf-8") as handle:
            blob = json.load(handle)
    except (OSError, ValueError):
        return None
    saved = float(blob.get("saved_at") or 0)
    if ttl and time.time() - saved > ttl:
        return None
    payload = blob.get("payload")
    if isinstance(payload, dict):
        payload = dict(payload)
        payload["cached"] = True
        payload["cache_age_s"] = int(time.time() - saved)
        return payload
    return None


# ---------------------------------------------------------------------------
# route: question page (desktop + mobile UA)
# ---------------------------------------------------------------------------

def _route_question_html(qid: str, *, ua: str, timeout: float, proxy: str | None,
                         label: str) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    url = f"{HOSTS['www'].rstrip('/')}/question/{urllib.parse.quote(str(qid))}"
    result = _http("GET", url, headers={"User-Agent": ua,
                                        "Accept": "text/html,application/xhtml+xml",
                                        "Referer": HOSTS["www"].rstrip("/") + "/"},
                   timeout=timeout, proxy=proxy)
    code = classify(result.get("status"), result.get("text"), route=label)
    payload = _ssr_payload(result.get("text") or "")
    rows: list[dict[str, Any]] = []
    title = ""
    if payload:
        ents = (payload.get("initialState") or {}).get("entities") or {}
        rows = [r for r in _answer_rows(ents) if r["question_id"] == str(qid)]
        title = _question_title(payload, qid)
    ok = bool(rows)
    attempt = _attempt(label, url, result, None if ok else code or "no_ssr_answers",
                       extra={"answers": len(rows), "ssr": bool(payload)})
    return ({"answers": rows, "title": title} if ok else None), attempt


# ---------------------------------------------------------------------------
# route: the zse-ck JS challenge, solved the way the page's own bundle solves it
# ---------------------------------------------------------------------------

def zse_ck_cookie(challenge: str, *, prefix: str = ZSE_CK_PREFIX) -> str:
    """Build ``__zse_ck`` exactly as ``sc()`` in the 403 page's bundle does."""
    return f"{prefix}-{challenge}"


def _route_zse_ck(qid: str, *, timeout: float, proxy: str | None
                  ) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Read the 403 challenge, replay its cookie, and report whether it cleared.

    Measured 2026-12-11: the cookie is accepted syntactically but the server hands back a
    *fresh* ``zh-zse-ck`` meta on every replay (3 attempts, desktop + iPhone UA), i.e. the
    static ``001_`` prefix is not the fingerprint the gate wants.  Reproducing the real
    ``__g.ck`` means re-running the obfuscated bundle, which is the "browser" rung again.
    """
    url = f"{HOSTS['www'].rstrip('/')}/question/{urllib.parse.quote(str(qid))}"
    headers = {"User-Agent": BROWSER_UA, "Accept": "text/html,application/xhtml+xml",
               "Referer": HOSTS["www"].rstrip("/") + "/"}
    first = _http("GET", url, headers=headers, timeout=timeout, proxy=proxy)
    attempts: list[dict[str, Any]] = []
    match = ZSE_CK_META.search(first.get("text") or "")
    if not match:
        attempts.append(_attempt("zse_ck_challenge", url, first,
                                 classify(first.get("status"), first.get("text"))
                                 or "no_challenge"))
        return None, attempts
    cookie = f"__zse_ck={zse_ck_cookie(match.group(1))}"
    replay = _http("GET", url, headers={**headers, "Cookie": cookie,
                                        "Accept-Language": "zh-CN,zh;q=0.9"},
                   timeout=timeout, proxy=proxy)
    payload = _ssr_payload(replay.get("text") or "")
    rows: list[dict[str, Any]] = []
    title = ""
    if payload:
        ents = (payload.get("initialState") or {}).get("entities") or {}
        rows = [r for r in _answer_rows(ents) if r["question_id"] == str(qid)]
        title = _question_title(payload, qid)
    ok = bool(rows)
    rotated = bool(ZSE_CK_META.search(replay.get("text") or ""))
    code = None if ok else classify(replay.get("status"), replay.get("text")) or "challenge_unsolved"
    attempts.append(_attempt("zse_ck_replay", url, replay, code,
                             extra={"challenge_rotated": rotated,
                                    "cookie_sent": True}))
    return ({"answers": rows, "title": title} if ok else None), attempts


# ---------------------------------------------------------------------------
# route: answers API (with anonymous cookie + best-effort signature)
# ---------------------------------------------------------------------------

def _route_answers_api(qid: str, *, timeout: float, proxy: str | None, limit: int
                       ) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    jar = _harvest_cookies(timeout, proxy)
    d_c0 = jar.get("d_c0", "")
    path_query = (f"/api/v4/questions/{qid}/answers?include=content,excerpt,voteup_count,"
                  f"comment_count&limit={limit}&offset=0")
    url = HOSTS["www"].rstrip("/") + path_query
    headers = {
        "User-Agent": BROWSER_UA,
        "Referer": f"{HOSTS['www'].rstrip('/')}/question/{qid}",
        "x-requested-with": "fetch",
        "x-zse-93": ZSE_93,
        "Accept": "application/json, text/plain, */*",
    }
    if d_c0:
        headers["x-zse-96"] = x_zse_96(path_query, d_c0)
        headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in jar.items())
    result = _http("GET", url, headers=headers, timeout=timeout, proxy=proxy)
    code = classify(result.get("status"), result.get("text"))
    payload = _json(result.get("text") or "")
    rows: list[dict[str, Any]] = []
    if isinstance(payload, dict):
        data = payload.get("data")
        if isinstance(data, list):
            for item in data:
                if not isinstance(item, dict):
                    continue
                author = item.get("author") if isinstance(item.get("author"), dict) else {}
                rows.append({
                    "id": str(item.get("id") or ""),
                    "author": str(author.get("name") or ""),
                    "text": _strip_html(item.get("content") or item.get("excerpt") or ""),
                    "text_chars": len(_strip_html(item.get("content") or "", limit=10 ** 6)),
                    "voteup": item.get("voteup_count"),
                    "comments": item.get("comment_count"),
                    "question_id": str(qid),
                    "question_title": str((item.get("question") or {}).get("title") or "")
                    if isinstance(item.get("question"), dict) else "",
                })
    ok = bool(rows)
    attempt = _attempt("api_v4_answers", url, result, None if ok else code or "no_rows",
                       extra={"answers": len(rows), "signed": bool(d_c0), "d_c0": bool(d_c0)})
    return ({"answers": rows, "title": ""} if ok else None), attempt


# ---------------------------------------------------------------------------
# route: open.zhihu.com mssp landing renderer (third-party channel)
# ---------------------------------------------------------------------------

def _route_mssp_landing(qid: str, answer_hint: str, *, timeout: float, proxy: str | None
                        ) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    token = f"{HOSTS['www'].rstrip('/')}/tardis/sogou/qus/{qid}"
    if answer_hint:
        token = f"{HOSTS['www'].rstrip('/')}/tardis/sogou/ans/{answer_hint}"
    url = HOSTS["open"].rstrip("/") + "/mssp/zhihu/api/v1/landing"
    body = json.dumps({"token": token, "referer": token, "ua": MOBILE_UA})
    result = _http("POST", url, headers={"Content-Type": "application/json",
                                        "User-Agent": MOBILE_UA,
                                        "X-Requested-With": "XMLHttpRequest",
                                        "Referer": token},
                   body=body, timeout=timeout, proxy=proxy)
    payload = _json(result.get("text") or "")
    code = classify(result.get("status"), result.get("text"))
    rows: list[dict[str, Any]] = []
    title = ""
    if isinstance(payload, dict) and payload.get("code") == 0:
        content = payload.get("content") or {}
        if not isinstance(content, dict):
            content = {}
        title = str(content.get("title") or "")
        body_html = content.get("content") or ""
        cards = content.get("candidates") or content.get("answers") or []
        if body_html:
            rows.append({"id": answer_hint, "author": str(content.get("author") or ""),
                         "text": _strip_html(str(body_html)), "text_chars": len(
                             _strip_html(str(body_html), limit=10 ** 6)),
                         "voteup": None, "comments": None, "question_id": str(qid),
                         "question_title": title})
        if isinstance(cards, list):
            for card in cards:
                if isinstance(card, dict) and card.get("content"):
                    rows.append({"id": str(card.get("id") or ""),
                                 "author": str((card.get("author") or {}).get("name") or "")
                                 if isinstance(card.get("author"), dict) else "",
                                 "text": _strip_html(str(card["content"])),
                                 "text_chars": len(_strip_html(str(card["content"]), limit=10 ** 6)),
                                 "voteup": card.get("voteup_count"), "comments": None,
                                 "question_id": str(qid), "question_title": title})
    ok = bool(rows)
    attempt = _attempt("mssp_landing", url, result, None if ok else code or "no_content",
                       extra={"code": payload.get("code") if isinstance(payload, dict) else None,
                              "msg": (payload.get("msg") if isinstance(payload, dict) else "") or ""})
    return ({"answers": rows, "title": title} if ok else None), attempt


# ---------------------------------------------------------------------------
# route: RSSHub public instances
# ---------------------------------------------------------------------------

def _route_rsshub(qid: str, *, timeout: float, proxy: str | None
                  ) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    attempts: list[dict[str, Any]] = []
    for base in HOSTS["rsshub"]:
        url = f"{base.rstrip('/')}/zhihu/question/{qid}"
        result = _http("GET", url, headers={"User-Agent": BROWSER_UA,
                                            "Accept": "application/rss+xml,application/xml,*/*"},
                       timeout=timeout, proxy=proxy)
        items = _rss_items(result.get("text") or "")
        code = classify(result.get("status"), result.get("text"), route="rsshub")
        ok = bool(items)
        attempts.append(_attempt("rsshub", url, result, None if ok else code or "no_items",
                                 extra={"items": len(items)}))
        if ok:
            rows = [{"id": "", "author": item["author"], "text": item["text"],
                     "text_chars": len(item["text"]), "voteup": None, "comments": None,
                     "question_id": str(qid), "question_title": item["title"]}
                    for item in items]
            title = next((item["title"] for item in items if item["title"]), "")
            return {"answers": rows, "title": title}, attempts
    return None, attempts


# ---------------------------------------------------------------------------
# route: wayback snapshot
# ---------------------------------------------------------------------------

def _route_wayback(qid: str, *, timeout: float, proxy: str | None
                   ) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    target = f"zhihu.com/question/{qid}"
    avail_url = (f"{HOSTS['wayback_api'].rstrip('/')}/wayback/available?url="
                 + urllib.parse.quote(target, safe=""))
    avail = _http("GET", avail_url, timeout=timeout, proxy=proxy)
    attempts: list[dict[str, Any]] = []
    payload = _json(avail.get("text") or "")
    snapshot = ""
    if isinstance(payload, dict):
        snap = (payload.get("archived_snapshots") or {}).get("closest") or {}
        if isinstance(snap, dict) and snap.get("available") and snap.get("url"):
            snapshot = str(snap["url"])
    attempts.append(_attempt("wayback_api", avail_url, avail,
                             None if snapshot else classify(avail.get("status"),
                                                            avail.get("text")) or "no_snapshot"))
    if not snapshot:
        return None, attempts
    result = _http("GET", snapshot, headers={"User-Agent": BROWSER_UA}, timeout=timeout,
                   proxy=proxy)
    page = _ssr_payload(result.get("text") or "")
    rows: list[dict[str, Any]] = []
    title = ""
    if page:
        ents = (page.get("initialState") or {}).get("entities") or {}
        rows = [r for r in _answer_rows(ents) if r["question_id"] == str(qid)]
        title = _question_title(page, qid)
    code = classify(result.get("status"), result.get("text"))
    attempts.append(_attempt("wayback_snapshot", snapshot, result,
                             None if rows else code or "no_ssr_answers",
                             extra={"answers": len(rows)}))
    return ({"answers": rows, "title": title} if rows else None), attempts


# ---------------------------------------------------------------------------
# route: r.jina.ai reader
# ---------------------------------------------------------------------------

def _route_jina(qid: str, *, timeout: float, proxy: str | None
                ) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    target = f"{HOSTS['www'].rstrip('/')}/question/{qid}"
    url = f"{HOSTS['jina'].rstrip('/')}/{target}"
    result = _http("GET", url, headers={"User-Agent": BROWSER_UA, "Accept": "text/plain",
                                        "X-Return-Format": "markdown"},
                   timeout=timeout, proxy=proxy)
    text = result.get("text") or ""
    walled = "Final URL: " in text and "/account/unhuman" in text
    code = "unhuman_html" if walled else classify(result.get("status"), text)
    attempt = _attempt("jina_reader", url, result, code,
                       extra={"walled": walled})
    return None, attempt


# ---------------------------------------------------------------------------
# route: guest feed SSR (the one anonymous page that still carries bodies)
# ---------------------------------------------------------------------------

def _route_guest_feed(qid: str, *, timeout: float, proxy: str | None
                      ) -> tuple[dict[str, Any] | None, dict[str, Any], list[str]]:
    url = HOSTS["www"].rstrip("/") + "/"
    result = _http("GET", url, headers={"User-Agent": MOBILE_UA,
                                        "Accept": "text/html,application/xhtml+xml"},
                   timeout=timeout, proxy=proxy)
    payload = _ssr_payload(result.get("text") or "")
    code = classify(result.get("status"), result.get("text"))
    aids: list[str] = []
    rows: list[dict[str, Any]] = []
    title = ""
    if payload:
        ents = (payload.get("initialState") or {}).get("entities") or {}
        all_rows = list(_answer_rows(ents))
        aids = [r["id"] for r in all_rows if r.get("id")]
        rows = [r for r in all_rows if r["question_id"] == str(qid)]
        title = _question_title(payload, qid)
    ok = bool(rows)
    attempt = _attempt("guest_feed_ssr", url, result,
                       None if payload else code or "no_ssr",
                       extra={"answers": len(rows), "feed_answers": len(aids),
                              "feed_hit": ok})
    return ({"answers": rows, "title": title} if ok else None), attempt, aids


# ---------------------------------------------------------------------------
# tardis comments (verified route)
# ---------------------------------------------------------------------------

def read_answer_comments(answer_id: str, *, timeout: float = 20.0, proxy: str | None = None,
                         limit: int = 20, max_pages: int = 2, cache: bool = True
                         ) -> dict[str, Any]:
    """Read an answer's comments through the Tardis comment API.

    This route is *verified*: it answered anonymously on 2026-12-11 with only the
    Tardis referer (no ``x-zse-96``, no ``d_c0``, no login) while the answer body was
    walled with 40362 from the same IP in the same second.
    """
    answer_id = str(answer_id).strip()
    attempts: list[dict[str, Any]] = []
    comments: list[dict[str, Any]] = []
    offset = 0
    pages = 0
    reason: str | None = None
    total = None
    while pages < max(1, int(max_pages)):
        url = (f"{HOSTS['www'].rstrip('/')}/api/v4/answers/"
               f"{urllib.parse.quote(answer_id)}/comments"
               f"?order=normal&limit={int(limit)}&offset={offset}&status=open")
        result = _http("GET", url, headers={
            "User-Agent": BROWSER_UA,
            "Referer": f"{HOSTS['www'].rstrip('/')}/tardis/landing/zm/ans/{answer_id}",
            "x-requested-with": "XMLHttpRequest",
            "Accept": "application/json, text/plain, */*",
        }, timeout=timeout, proxy=proxy)
        payload = _json(result.get("text") or "")
        code = classify(result.get("status"), result.get("text"))
        rows: list[dict[str, Any]] = []
        next_url = ""
        if isinstance(payload, dict):
            if payload.get("common_counts") is not None:
                total = payload.get("common_counts")
            for item in payload.get("data") or []:
                if not isinstance(item, dict):
                    continue
                author = item.get("author") if isinstance(item.get("author"), dict) else {}
                rows.append({
                    "id": str(item.get("id") or ""),
                    "text": _strip_html(item.get("content") or ""),
                    "author": str(author.get("name") or ""),
                    "voteup": item.get("vote_count"),
                    "created_time": item.get("created_time"),
                    "child_count": item.get("child_comment_count"),
                })
            paging = payload.get("paging") or {}
            if isinstance(paging, dict):
                next_url = str(paging.get("next") or "")
        ok = bool(payload) and code is None
        attempts.append(_attempt("tardis_comments", url, result,
                                 None if ok else code or "no_payload",
                                 extra={"comments": len(rows), "offset": offset}))
        if not ok:
            reason = code or "no_payload"
            break
        comments.extend(rows)
        pages += 1
        if not rows or not next_url:
            break
        offset += len(rows)
    if comments:
        result_doc = {"ok": True, "via": "tardis_comments", "answer_id": answer_id,
                      "comments": comments, "total": total, "attempts": attempts,
                      "reason": None, "cached": False}
        if cache:
            _cache_write("comments", answer_id, result_doc)
        return result_doc
    if cache:
        cached = _cache_read("comments", answer_id)
        if cached and cached.get("comments"):
            cached["attempts"] = attempts + [{"route": "cache", "status": None, "bytes": 0,
                                              "error": None, "cached": True}]
            return cached
    return {"ok": False, "via": "tardis_comments", "answer_id": answer_id, "comments": [],
            "total": None, "attempts": attempts, "cached": False,
            "reason": reason or "comments_blocked"}


# ---------------------------------------------------------------------------
# question reader
# ---------------------------------------------------------------------------

def read_question(qid: str, *, timeout: float = 20.0, proxy: str | None = None,
                  limit: int = 20, answer_hint: str = "", cache: bool = True
                  ) -> dict[str, Any]:
    """Read one question's answers through the whole anonymous ladder.

    Order is cheapest-and-most-likely first.  Every route leaves an ``attempts`` row
    with ``route``/``status``/``bytes``/``error`` — nothing is swallowed.

    When no route yields a body but comments are readable, the result is
    ``ok=True`` with ``reason="body_blocked_comments_ok"``: a caller that only needs
    the discussion should not be told the whole platform is down.
    """
    qid = str(qid).strip()
    attempts: list[dict[str, Any]] = []

    ladder = [
        ("question_html", lambda: _route_question_html(qid, ua=BROWSER_UA, timeout=timeout,
                                                       proxy=proxy, label="question_html")),
        ("question_html_mobile", lambda: _route_question_html(
            qid, ua=MOBILE_UA, timeout=timeout, proxy=proxy, label="question_html_mobile")),
        ("zse_ck_replay", None),    # returns a list of attempts
        ("api_v4_answers", lambda: _route_answers_api(qid, timeout=timeout, proxy=proxy,
                                                      limit=limit)),
        ("mssp_landing", lambda: _route_mssp_landing(qid, answer_hint, timeout=timeout,
                                                     proxy=proxy)),
        ("guest_feed_ssr", None),   # handled below, returns three items
        ("rsshub", None),
        ("wayback", None),
        ("jina_reader", lambda: _route_jina(qid, timeout=timeout, proxy=proxy)),
    ]

    hit: dict[str, Any] | None = None
    via = "none"
    blockers: dict[str, int] = {}

    for name, runner in ladder:
        if name == "guest_feed_ssr":
            doc, attempt, _aids = _route_guest_feed(qid, timeout=timeout, proxy=proxy)
            attempts.append(attempt)
            if attempt.get("block"):
                blockers[attempt["block"]] = blockers.get(attempt["block"], 0) + 1
            if doc and not hit:
                hit, via = doc, "guest_feed_ssr"
            continue
        if name == "zse_ck_replay":
            doc, rows = _route_zse_ck(qid, timeout=timeout, proxy=proxy)
            attempts.extend(rows)
            for row in rows:
                if row.get("block"):
                    blockers[row["block"]] = blockers.get(row["block"], 0) + 1
            if doc and not hit:
                hit, via = doc, "zse_ck_replay"
            continue
        if name == "rsshub":
            doc, rows = _route_rsshub(qid, timeout=timeout, proxy=proxy)
            attempts.extend(rows)
            for row in rows:
                if row.get("block"):
                    blockers[row["block"]] = blockers.get(row["block"], 0) + 1
            if doc and not hit:
                hit, via = doc, "rsshub"
            continue
        if name == "wayback":
            doc, rows = _route_wayback(qid, timeout=timeout, proxy=proxy)
            attempts.extend(rows)
            for row in rows:
                if row.get("block"):
                    blockers[row["block"]] = blockers.get(row["block"], 0) + 1
            if doc and not hit:
                hit, via = doc, "wayback"
            continue
        doc, attempt = runner()  # type: ignore[misc]
        attempts.append(attempt)
        if attempt.get("block"):
            blockers[attempt["block"]] = blockers.get(attempt["block"], 0) + 1
        if doc and not hit:
            hit, via = doc, name

    answers = hit.get("answers", []) if hit else []
    title = (hit or {}).get("title", "")

    # comments fallback: a readable conversation is better than a bare failure.
    # Only answer ids that provably belong to *this* question are used: an explicit
    # ``answer_hint`` from the caller, or ids parsed out of a body route.  Borrowing an
    # id from the guest feed would attach a stranger's comments to this qid.
    aids: list[str] = []
    if answer_hint:
        aids.append(str(answer_hint))
    aids.extend(a["id"] for a in answers if a.get("id") and a["id"] not in aids)
    comments: list[dict[str, Any]] = []
    comments_total = None
    comments_attempts: list[dict[str, Any]] = []
    for aid in aids[:2]:
        doc = read_answer_comments(aid, timeout=timeout, proxy=proxy, limit=limit,
                                   max_pages=1, cache=cache)
        comments_attempts.extend(doc.get("attempts") or [])
        if doc.get("comments"):
            comments = doc["comments"]
            comments_total = doc.get("total")
            if not hit:
                via = "tardis_comments"
            break
    attempts.extend(comments_attempts)

    if answers:
        doc = {"ok": True, "via": via, "title": title, "answers": answers,
               "comments": comments, "comments_total": comments_total,
               "attempts": attempts, "reason": None,
               "partial": via in ("guest_feed_ssr",),
               "cached": False, "blockers": blockers, "qid": qid}
        if cache:
            _cache_write("question", qid, doc)
        return doc

    if comments:
        doc = {"ok": True, "via": "tardis_comments", "title": title, "answers": [],
               "comments": comments, "comments_total": comments_total,
               "attempts": attempts,
               "reason": "body_blocked_comments_ok", "body_blocked": True,
               "cached": False, "blockers": blockers, "qid": qid}
        if cache:
            _cache_write("question", qid, doc)
        return doc

    if cache:
        cached = _cache_read("question", qid)
        if cached:
            cached["attempts"] = attempts + [{"route": "cache", "status": None,
                                              "bytes": 0, "error": None, "cached": True}]
            cached["reason"] = "cached_after_block"
            cached["blockers"] = blockers
            return cached

    reason = "ip_blocked_40362" if blockers.get("ip_blocked_40362") else (
        next(iter(blockers), None) or (attempts[-1]["error"] if attempts else "no_route"))
    return {"ok": False, "via": via, "title": title, "answers": [], "comments": [],
            "comments_total": None, "attempts": attempts, "reason": reason, "cached": False,
            "blockers": blockers, "qid": qid}


# ---------------------------------------------------------------------------
# daily.zhihu.com — the part of zhihu that never got walled
# ---------------------------------------------------------------------------

def read_daily(*, timeout: float = 20.0, proxy: str | None = None, limit: int = 5,
               date: str = "") -> dict[str, Any]:
    """Read 知乎日报: the digest API is open, and its article bodies are full text.

    Measured 2026-12-11: ``/api/4/news/latest`` 200 / 3152 B, a story 200 / 8248 B with
    ``body`` HTML.  Useful precisely because question bodies are walled: "知乎 is
    unreadable" is a false statement, "zhihu Q&A bodies are walled from this IP" is not.
    """
    base = HOSTS["daily"].rstrip("/")
    path = f"/api/4/news/before/{date}" if date else "/api/4/news/latest"
    url = base + path
    result = _http("GET", url, headers={"User-Agent": BROWSER_UA,
                                        "Accept": "application/json"}, timeout=timeout,
                   proxy=proxy)
    payload = _json(result.get("text") or "")
    attempts = [_attempt("daily_list", url, result,
                         None if isinstance(payload, dict) else "no_json")]
    stories: list[dict[str, Any]] = []
    if isinstance(payload, dict):
        for story in (payload.get("stories") or [])[:max(0, int(limit))]:
            if not isinstance(story, dict):
                continue
            sid = str(story.get("id") or "")
            detail_url = f"{base}/api/4/news/{sid}"
            detail = _http("GET", detail_url, headers={"User-Agent": BROWSER_UA,
                                                       "Accept": "application/json"},
                           timeout=timeout, proxy=proxy)
            body_payload = _json(detail.get("text") or "")
            text = ""
            if isinstance(body_payload, dict):
                text = _strip_html(str(body_payload.get("body") or ""), limit=8000)
            attempts.append(_attempt("daily_story", detail_url, detail,
                                     None if text else "no_body", extra={"id": sid}))
            stories.append({"id": sid, "title": str(story.get("title") or ""),
                            "url": str(story.get("url") or ""),
                            "text": text, "text_chars": len(text),
                            "hint": str(story.get("hint") or "")})
    ok = any(s["text"] for s in stories)
    return {"ok": ok, "via": "daily", "date": str((payload or {}).get("date") or date)
            if isinstance(payload, dict) else date, "stories": stories,
            "attempts": attempts,
            "reason": None if ok else (classify(result.get("status"), result.get("text"))
                                       or "no_story_body")}


# ---------------------------------------------------------------------------
# 专栏 articles (a fourth readable surface, next to daily / comments / guest feed)
# ---------------------------------------------------------------------------

_WALL_TEXT = ("安全验证 - 知乎", "account/unhuman", "没有知识存在的荒原", "登录后查看")
MIRROR_ENDPOINTS = ("https://r.jina.ai/", "https://r.jinaai.cn/")


def read_article(article_id: str, *, timeout: float = 25.0,
                 proxy: str | None = None) -> dict[str, Any]:
    """Read a 专栏 article through the reader mirror.

    Question bodies are walled from this IP; 专栏 articles are not. Measured 2026-12-11:
    ``zhuanlan.zhihu.com/p/2051627750994229178`` → direct 403, mirror **200 / 11,943 chars
    of real body**. The mirror is judged by its *text*, never by its status: zhihu also
    serves 573 chars of "安全验证 - 知乎" with HTTP 200, and that used to count as success.
    """
    aid = str(article_id or "").strip()
    if not aid.isdigit():
        return {"ok": False, "article_id": aid, "reason": "bad_article_id", "attempts": []}
    target = f"https://zhuanlan.zhihu.com/p/{aid}"
    attempts: list[dict[str, Any]] = []
    for endpoint in MIRROR_ENDPOINTS:
        result = _http("GET", endpoint + target,
                       headers={"User-Agent": BROWSER_UA, "Accept": "text/plain"},
                       timeout=timeout, proxy=proxy)
        text = str(result.get("text") or "")
        wall = next((marker for marker in _WALL_TEXT if marker in text), None)
        attempts.append({"route": "mirror", "endpoint": endpoint,
                         "status": result.get("status"), "bytes": result.get("bytes"),
                         "chars": len(text), "wall": wall})
        if result.get("status") == 200 and text and not wall:
            title_match = re.search(r"Title:\s*(.+)", text)
            return {"ok": True, "article_id": aid, "url": target, "via": "mirror",
                    "title": title_match.group(1).strip() if title_match else "",
                    "text": text, "chars": len(text), "attempts": attempts}
    return {"ok": False, "article_id": aid, "url": target, "via": None,
            "reason": (attempts[-1]["wall"] if attempts and attempts[-1]["wall"]
                       else "mirror_unavailable"),
            "attempts": attempts}


# ---------------------------------------------------------------------------
# capability map
# ---------------------------------------------------------------------------

def available() -> dict[str, Any]:
    """What is actually readable from this IP right now, with the evidence behind it."""
    return {
        "platform": "zhihu",
        "anonymous": True,
        "cookies_read": False,
        "checked_at": CHECKED_AT,
        "capabilities": {
            "answer_comments": {
                "ok": True, "via": "tardis_comments",
                "endpoint": "/api/v4/answers/{aid}/comments?order=normal&limit=20&offset=0&status=open",
                "needs": ["Tardis Referer", "x-requested-with: XMLHttpRequest"],
                "evidence": "200, 13825 B, 11 comments (limit=20 offset=0); no x-zse-96, no d_c0",
            },
            "daily_articles": {
                "ok": True, "via": "daily",
                "endpoint": "daily.zhihu.com/api/4/news/{id}",
                "evidence": "latest 200/3152 B; story 200/8248 B with full body HTML",
            },
            "guest_feed_bodies": {
                "ok": True, "via": "guest_feed_ssr", "partial": True,
                "endpoint": "www.zhihu.com/ with a mobile UA -> js-initialData.entities.answers",
                "evidence": "200/148753 B, 3 answers with content (1454/197/3080 chars)",
                "note": "only answers already in the anonymous feed; cannot target a qid",
            },
            "question_bodies": {
                "ok": False, "block": "ip_blocked_40362",
                "endpoint": "www.zhihu.com/question/{qid} and /api/v4/questions/{qid}/answers",
                "evidence": ("403/650 B HTML wall (meta id=zh-zse-ck) for browser, iPhone and "
                             "Googlebot/Baiduspider/Sogoubot UAs; 403/214 B code=40362 for the "
                             "API with and without d_c0 + x-zse-96; api.zhihu.com mirrors it"),
                "fix": "different egress or a logged-in session — no header combination clears it",
            },
            "third_party_landing": {
                "ok": False, "block": "result_is_spam",
                "endpoint": "open.zhihu.com/mssp/zhihu/api/v1/landing (POST token=<tardis url>)",
                "evidence": ("token accepted for /tardis/{sogou,landing/baidu,landing/m/360,"
                             "landing/zm}/...; every request returns {\"code\":-1,\"msg\":"
                             "\"Result Is Spam\"} for 3 distinct real answers and 2 hosts"),
                "note": "same IP reputation gate as 40362; content-independent by test",
            },
            "rsshub": {
                "ok": False, "block": "rsshub_unavailable",
                "evidence": "rsshub.app 403 Cloudflare 'Just a moment' (5216 B); 5 mirrors 503 Welcome to RSSHub",
            },
            "wayback": {
                "ok": False, "block": "no_snapshot",
                "evidence": "archive/wayback/available -> archived_snapshots {}; direct fetch 429",
            },
            "jina_reader": {
                "ok": False, "block": "unhuman_html",
                "evidence": "200/787 B markdown whose Final URL is /account/unhuman?type=U4E3Z1",
            },
        },
        "wall": {
            "code": 40362,
            "message": "您当前请求存在异常，暂时限制本次访问",
            "scope": "per-route, IP/device-keyed",
            "not": ["cookie-level", "blanket IP ban", "header-level", "UA-level"],
            "proof": ("same IP, same second: /api/v4/answers/<aid>/comments -> 200 (48 comments) "
                      "while /api/v4/questions/<qid>/answers -> 40362; d_c0 harvested from the "
                      "homepage plus 3 x-zse-96 formula variants still -> 40362; mobile UA, "
                      "crawler UAs, x-requested-with and both API hosts all -> 40362"),
        },
        "route_order": ["question_html", "question_html_mobile", "api_v4_answers",
                        "mssp_landing", "guest_feed_ssr", "rsshub", "wayback", "jina_reader",
                        "tardis_comments"],
    }
