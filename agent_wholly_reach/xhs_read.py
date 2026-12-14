"""xhs_read — obtain the ``xsec_token`` Xiaohongshu hands out, then read the note with it.

Measured 2026-12-11, anonymous, no login, no cookie value ever copied out
------------------------------------------------------------------------
``xsec_token`` is **server-issued and note-bound**. It is not a client-side
computation, so nothing here derives one: ``/explore/<id>`` without a token lands on
``/404/sec_*`` (``error_code=300031``, ``noteDetailMap`` empty), and a token minted for
a *different* note lands on the same 404. The only honest job is therefore: find the
note in a listing that hands tokens out, and keep the token bound to its id.

Where anonymous HTML *does* hand a token out (both verified live)
----------------------------------------------------------------
1. ``https://www.xiaohongshu.com/explore`` — SSR state ``.feed.feeds[].xsecToken``
   next to ``.id`` (28–30 rows per load, a fresh batch on every request).
2. ``https://www.xiaohongshu.com/user/profile/<uid>`` — ``.user.notes[0][]`` rows
   carrying ``.noteCard.{noteId,xsecToken}`` (up to 30). Measured once at 10:47; by
   10:57 the same egress and uid were 302'd to ``/login``, so this rung is
   *opportunistic* and reports which of the two it hit.
3. A share short link — the 302 it answers with carries ``?xsec_token=&xsec_source=``.
   ``xsec_source`` itself is *not* validated by the note page: ``pc_feed`` / ``pc_search``
   / ``pc_user`` / absent all render the same note, so it is recorded, not trusted.

Where it does not, however correctly the request is signed
----------------------------------------------------------
* ``POST edith.xiaohongshu.com/api/sns/web/v1/search/notes`` signed with the page's own
  ``_webmsxyw`` → ``200 {"code":-101,"msg":"无登录信息，或登录信息为空"}``; from a browser
  context that already holds the guest ``web_session`` → ``{"code":-104,"msg":"您当前登录
  的账号没有权限访问"}``. The signature is accepted; the *account* is what's missing.
* ``GET /api/sns/h5/v1/note_info`` and ``GET /api/sns/web/v2/comment/page`` →
  ``406`` (no ``a1``) or ``461 {"code":0,"success":true,"data":{}}`` (browser ``a1``,
  empty ``data`` = 0 comments). ``POST /api/sns/web/v1/feed`` → ``406``.

The note *body* is the mirror image: plain HTTP with the token renders the whole SSR
state, while a headless browser is bounced to ``/login``. So reads go over plain HTTP,
and ``sign_replay`` is used only for the (proven gated) search attempt.

Relative API paths must be sent to ``edith.xiaohongshu.com``: the same path on
``www`` answers ``500 create invoker failed``.

Read-only: no login, no publish/like/follow, no cookie value is read or stored.
"""
from __future__ import annotations

import json
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
import gzip
import zlib
from typing import Any

__all__ = [
    "DEFAULT_SOURCE",
    "SEARCH_API",
    "available",
    "obtain_token",
    "read_note",
    "search_notes",
]

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
ACCEPT_HTML = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
ACCEPT_JSON = "application/json, text/plain, */*"

EXPLORE_URL = "https://www.xiaohongshu.com/explore"
NOTE_TMPL = "https://www.xiaohongshu.com/explore/{note_id}"
PROFILE_TMPL = "https://www.xiaohongshu.com/user/profile/{user_id}"
SHORT_HOSTS = ("xhslink.com", "xhslink.cn", "xhsurl.com")

EDITH = "https://edith.xiaohongshu.com"
SEARCH_API = EDITH + "/api/sns/web/v1/search/notes"
NOTE_INFO_API = EDITH + "/api/sns/h5/v1/note_info"
COMMENT_API = EDITH + "/api/sns/web/v2/comment/page"

#: Where a token came from. ``pc_feed`` for the home feed, ``pc_user`` for a profile
#: listing — recorded as provenance, not as something the reader must match.
DEFAULT_SOURCE = "pc_feed"

NOTE_ID_RE = re.compile(r"[0-9a-f]{24}")
TOKEN_RE = re.compile(r"xsec_token=([A-Za-z0-9_\-+=%]{10,120})")
STATE_MARK = "__INITIAL_STATE__"
MAX_BODY = 4_000_000

#: Why the signed API calls stop. These are measurements, not guesses.
GATED = {
    "search_api": {"signed": "200 code=-101 无登录信息，或登录信息为空",
                   "guest_session": "200 code=-104 您当前登录的账号没有权限访问",
                   "unsigned": "406 code=-1"},
    "note_info": {"unsigned": "406 code=-1", "browser_a1": "461 code=0 data={}"},
    "comments": {"unsigned": "406 code=-1", "browser_a1": "461 code=0 data={}"},
    "feed": {"signed_plain": "406 code=-1", "browser_a1": "406 code=-1"},
}


# ---------------------------------------------------------------------------
# transport
# ---------------------------------------------------------------------------

def _http(url: str, *, timeout: float = 25.0, proxy: str | None = None,
          method: str = "GET", headers: dict[str, str] | None = None,
          body: str | None = None) -> dict[str, Any]:
    """One HTTP exchange. The single seam every caller (and every test) goes through.

    ``Accept-Encoding: gzip, deflate`` is **load-bearing, not a nicety**: measured, the
    *same* request without it is treated as a bot client and 302s to ``/login``
    (37 KB login shell, 0 tokens), while with it the real ``/explore`` SSR arrives
    (175 KB, 54 ``xsecToken``). So the body is decompressed here, stdlib only.

    Returns ``{"ok", "status", "url", "text", "json", "error", "redirected"}`` where
    ``url`` is the URL the exchange *ended* on — that is how a token-less note page
    tells you it bounced to ``/404/sec_*``.
    """
    hdrs = {"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9", "Accept": ACCEPT_HTML,
            "Accept-Encoding": "gzip, deflate", "Connection": "keep-alive"}
    hdrs.update(headers or {})
    handlers = [urllib.request.HTTPSHandler(context=ssl.create_default_context())]
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    data = body.encode("utf-8") if isinstance(body, str) else body
    request = urllib.request.Request(url, data=data, headers=hdrs,
                                     method=str(method or "GET").upper())
    out: dict[str, Any] = {"ok": False, "status": None, "url": url, "text": "",
                           "json": None, "error": None, "redirected": False, "bytes": 0}
    encoding = ""
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(MAX_BODY)
            encoding = str(response.headers.get("Content-Encoding") or "")
            out["status"] = int(getattr(response, "status", 0) or 0)
            out["url"] = str(getattr(response, "geturl", lambda: url)())
    except urllib.error.HTTPError as exc:
        try:
            raw = exc.read(MAX_BODY) if exc.fp else b""
        except OSError:
            raw = b""
        encoding = str((exc.headers or {}).get("Content-Encoding") or "")
        out["status"] = int(exc.code)
        out["error"] = f"http_{exc.code}"
    except Exception as exc:  # noqa: BLE001 - a transport failure is a recorded fact
        out["error"] = f"{type(exc).__name__}: {str(exc)[:160]}"
        return out
    raw = _decode_body(raw, encoding)
    out["bytes"] = len(raw)
    out["text"] = raw.decode("utf-8", "replace")
    out["redirected"] = out["url"].split("?")[0] != url.split("?")[0]
    try:
        out["json"] = json.loads(out["text"])
    except ValueError:
        out["json"] = None
    out["ok"] = out["status"] == 200 and out["error"] is None
    return out


def _decode_body(raw: bytes, encoding: str) -> bytes:
    """Undo ``Content-Encoding``. ``br`` is never asked for (no stdlib brotli)."""
    enc = (encoding or "").lower().strip()
    if not raw:
        return raw
    if "gzip" in enc:
        try:
            return gzip.decompress(raw)
        except OSError:
            return raw
    if "deflate" in enc:
        for wbits in (zlib.MAX_WBITS, -zlib.MAX_WBITS):
            try:
                return zlib.decompress(raw, wbits)
            except zlib.error:
                continue
        return raw
    return raw


def _sign(path: str, payload: Any, *, timeout: float, proxy: str | None) -> dict[str, Any]:
    """Mint X-s/X-t with the page's own ``_webmsxyw`` via :mod:`sign_replay`.

    Signing is a *convenience* here, never a requirement: every caller degrades to an
    unsigned request and reports what the platform said about it.
    """
    try:
        from . import sign_replay  # local import: keeps import cost off module load
    except ImportError:  # pragma: no cover - direct script execution
        try:
            import sign_replay  # type: ignore[no-redef]
        except ImportError:
            return {"ok": False, "reason": "sign_replay_missing", "headers": {}}
    try:
        signed = sign_replay.sign_headers("xiaohongshu", EXPLORE_URL, timeout=timeout,
                                          proxy=proxy, path=path, payload=payload)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "reason": "sign_failed", "headers": {},
                "error": f"{type(exc).__name__}: {str(exc)[:160]}"}
    headers = dict((signed or {}).get("headers") or {})
    return {"ok": bool(signed and signed.get("ok") and headers),
            "reason": None if headers else str((signed or {}).get("reason") or "no_headers"),
            "headers": headers, "signer": (signed or {}).get("signer"),
            "cookie_names": (signed or {}).get("cookie_names") or []}


# ---------------------------------------------------------------------------
# SSR state helpers
# ---------------------------------------------------------------------------

def _extract_state(html: str) -> str:
    """The raw ``window.__INITIAL_STATE__`` object literal, brace-matched.

    A non-greedy ``\\{.*?\\}`` stops at the first inner ``}`` on some pages, so the
    object is closed by counting braces outside of string literals.
    """
    if not html:
        return ""
    at = html.find(STATE_MARK)
    if at < 0:
        return ""
    start = html.find("{", at)
    if start < 0:
        return ""
    depth, in_str, esc = 0, False, False
    for pos in range(start, len(html)):
        ch = html[pos]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return html[start:pos + 1]
    return ""


def _js_to_json(blob: str) -> str:
    """JS object literal -> JSON: ``undefined``/``Set``/``Map`` have no JSON spelling."""
    fixed = re.sub(r"new Set\([^)]*\)", "[]", blob or "")
    fixed = re.sub(r"new Map\([^)]*\)", "{}", fixed)
    return re.sub(r"(?<![A-Za-z0-9_])undefined(?![A-Za-z0-9_])", "null", fixed)


def _state(html: str) -> dict[str, Any] | None:
    blob = _extract_state(html)
    if not blob:
        return None
    try:
        parsed = json.loads(_js_to_json(blob))
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


_ID_KEYS = ("noteId", "note_id", "id")
_TOKEN_KEYS = ("xsecToken", "xsec_token")


def _note_id_of(record: dict[str, Any]) -> str:
    """The 24-hex id a token-bearing record belongs to (row first, then its card)."""
    card = record.get("noteCard") or record.get("note_card")
    sources = (record, card) if isinstance(card, dict) else (record,)
    for source in sources:
        for key in _ID_KEYS:
            value = source.get(key)
            if isinstance(value, str) and NOTE_ID_RE.fullmatch(value):
                return value
    return ""


def _token_of(record: dict[str, Any]) -> str:
    """A *note* token. ``user.xsecToken`` is a different animal and never returned:
    measured, it does not open the note page."""
    for key in _TOKEN_KEYS:
        value = record.get(key)
        if isinstance(value, str) and value:
            return value
    for container in ("noteCard", "note_card"):
        card = record.get(container)
        if isinstance(card, dict):
            for key in _TOKEN_KEYS:
                value = card.get(key)
                if isinstance(value, str) and value:
                    return value
    return ""


def _token_index(state: dict[str, Any] | None) -> list[dict[str, str]]:
    """Every ``(note_id, xsec_token)`` pair the state hands out, with its path.

    Any record carrying a token is inspected; a record whose token sits under a
    ``user`` key is skipped (that is the author token, not the note token).
    """
    rows: list[dict[str, str]] = []

    def walk(node: Any, path: str) -> None:
        if isinstance(node, dict):
            token = _token_of(node) if "user" not in path.split(".")[-1:] else ""
            if token:
                note_id = _note_id_of(node)
                if note_id:
                    rows.append({"note_id": note_id, "xsec_token": token, "path": path})
            for key, value in node.items():
                if isinstance(value, (dict, list)):
                    walk(value, f"{path}.{key}")
        elif isinstance(node, list):
            for index, value in enumerate(node):
                if isinstance(value, (dict, list)):
                    walk(value, f"{path}[{index}]")

    walk(state or {}, "")
    return rows


def _source_for(path: str) -> str:
    if ".user.notes" in path or ".profile" in path:
        return "pc_user"
    return "pc_feed"


def _index_tokens(state: dict[str, Any] | None, source: str = "") -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for row in _token_index(state):
        out.setdefault(row["note_id"], {"xsec_token": row["xsec_token"],
                                        "path": row["path"],
                                        "xsec_source": source or _source_for(row["path"])})
    return out


#: The home feed re-rolls on every load, so a token handed out a moment ago is not in
#: the *next* batch. A short-lived in-process index keeps a seed readable without
#: pretending the platform is stable. Tokens are opaque strings, nothing else is kept.
INDEX_TTL = 180.0
_INDEX_CACHE: dict[str, Any] = {"at": 0.0, "index": {}}


def _cached_index() -> dict[str, dict[str, str]]:
    import time
    if _INDEX_CACHE["index"] and (time.time() - float(_INDEX_CACHE["at"])) < INDEX_TTL:
        return dict(_INDEX_CACHE["index"])
    return {}


def _remember_index(index: dict[str, dict[str, str]]) -> None:
    import time
    if not index:
        return
    merged = {**_cached_index(), **index}
    _INDEX_CACHE["index"] = dict(list(merged.items())[:800])
    _INDEX_CACHE["at"] = time.time()


def _forget_index() -> None:
    """Drop the cached index (tests, and any caller that wants a clean slate)."""
    _INDEX_CACHE["index"] = {}
    _INDEX_CACHE["at"] = 0.0


def _comment_rows(comments: Any) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    items = comments.get("list") if isinstance(comments, dict) else None
    for item in (items or []):
        if not isinstance(item, dict):
            continue
        text = str(item.get("content") or item.get("text") or "").strip()
        if not text:
            continue
        user = item.get("userInfo") or item.get("user_info") or item.get("user") or {}
        rows.append({"text": text,
                     "user": str((user or {}).get("nickname") or (user or {}).get("nickName") or "")})
    return rows


def _note_from_state(state: dict[str, Any] | None, note_id: str) -> dict[str, Any]:
    detail = ((state or {}).get("note") or {}).get("noteDetailMap") or {}
    wrapper = detail.get(note_id) or {}
    note = (wrapper or {}).get("note") or {}
    return note if isinstance(note, dict) else {}


def _parse_note(state: dict[str, Any] | None, note_id: str) -> dict[str, Any]:
    note = _note_from_state(state, note_id)
    detail = ((state or {}).get("note") or {}).get("noteDetailMap") or {}
    wrapper = detail.get(note_id) or {}
    comments_block = (wrapper or {}).get("comments") or {}
    user = note.get("user") or {}
    interact = note.get("interactInfo") or {}
    title = str(note.get("title") or "").strip()
    text = str(note.get("desc") or "").strip()
    return {
        "note_id": note_id,
        "title": title or (text.splitlines()[0][:80] if text else ""),
        "text": text,
        "author": str(user.get("nickname") or user.get("nickName") or ""),
        "author_id": str(user.get("userId") or ""),
        "likes": str(interact.get("likedCount") or ""),
        "collected": str(interact.get("collectedCount") or ""),
        "comment_count": str(interact.get("commentCount") or ""),
        "share_count": str(interact.get("shareCount") or ""),
        "images": [str((img or {}).get("urlDefault") or (img or {}).get("url") or "")
                   for img in (note.get("imageList") or []) if isinstance(img, dict)][:12],
        "comments": _comment_rows(comments_block),
        "comments_hint": {"list_len": len((comments_block or {}).get("list") or []),
                          "has_more": (comments_block or {}).get("hasMore"),
                          "cursor": (comments_block or {}).get("cursor", "")},
        "xsec_token_echo": str(note.get("xsecToken") or ""),
    }


def _looks_like_url(value: str) -> bool:
    return bool(re.match(r"^https?://", value or "", re.I))


def _from_url(url: str) -> dict[str, str]:
    """``(note_id, xsec_token)`` carried by a full note URL — including a nested one.

    A share link does not land on the note directly: it 302s to
    ``…/discovery/item/<id>?…&xsec_source=app_share&xsec_token=CB…`` and *that* may
    bounce to ``/404/sec_*?originalUrl=<the URL above>``. The token therefore has to be
    searched in the whole (percent-decoded) string, not just the query of the last hop.
    """
    text = urllib.parse.unquote(url or "")
    match = NOTE_ID_RE.search(text)
    tmatch = TOKEN_RE.search(text)
    smatch = re.search(r"xsec_source=([A-Za-z0-9_]+)", text)
    return {"note_id": match.group(0) if match else "",
            "xsec_token": urllib.parse.unquote(tmatch.group(1)) if tmatch else "",
            "xsec_source": smatch.group(1) if smatch else DEFAULT_SOURCE}


# ---------------------------------------------------------------------------
# obtain_token
# ---------------------------------------------------------------------------

def obtain_token(note_id: str = "", *, timeout: float = 25, proxy: str | None = None,
                 user_id: str = "", url: str = "", pages: int = 1,
                 sign: bool = False) -> dict[str, Any]:
    """Find the ``xsec_token`` the platform issued for ``note_id``.

    Order of attempts (cheapest honest surface first):

    1. ``input_url``  — a full note URL already carrying ``?xsec_token=``.
    2. ``short_link`` — ``xhslink.com`` / ``xhslink.cn``: follow the 302 and read the
       token out of the URL it lands on.
    3. ``explore_ssr`` — ``/explore`` renders ``.feed.feeds[].xsecToken`` for 28-30
       notes; ``pages`` reloads give a fresh batch (the feed is re-rolled per request).
    4. ``profile_ssr`` — ``/user/profile/<uid>`` renders up to 30 ``noteCard`` tokens.
    5. ``search_api``  — only with ``sign=True``: recorded for the evidence, because the
       endpoint answers ``-101`` (signed) / ``-104`` (guest session), never a token.

    ``note_id`` accepts a bare 24-hex id, a note URL, or a share short link. With no
    ``note_id`` the first token the feed hands out is returned (a seed for crawling).

    Returns ``{ok, note_id, xsec_token, xsec_source, via, attempts, reason, gated}``.
    """
    started_hint = {"requested": note_id or url}
    attempts: list[dict[str, Any]] = []
    target = ""
    token = ""
    source = DEFAULT_SOURCE
    via = ""

    raw = (url or note_id or "").strip()

    # 1. a full URL that already carries the token
    if raw and _looks_like_url(raw):
        carried = _from_url(raw)
        if carried["xsec_token"]:
            attempts.append({"via": "input_url", "ok": True, "note_id": carried["note_id"],
                             "note": "URL already carried xsec_token"})
            return {"ok": True, "note_id": carried["note_id"] or target,
                    "xsec_token": carried["xsec_token"],
                    "xsec_source": carried["xsec_source"], "via": "input_url",
                    "attempts": attempts, "reason": None, "gated": GATED,
                    **started_hint}
        target = carried["note_id"]
        host = urllib.parse.urlsplit(raw).netloc.lower()
        # 2. a share short link: the 302 Location is where the token lives
        if any(h in host for h in SHORT_HOSTS) or (not target and _looks_like_url(raw)):
            hop = _http(raw, timeout=timeout, proxy=proxy)
            landed = _from_url(hop.get("url") or "")
            attempts.append({"via": "short_link", "ok": bool(landed["xsec_token"] or landed["note_id"]),
                             "status": hop.get("status"), "final_url": (hop.get("url") or "")[:200],
                             "error": hop.get("error"),
                             "note": "302 target carries xsec_token + xsec_source"})
            if landed["xsec_token"]:
                return {"ok": True, "note_id": landed["note_id"], "xsec_token": landed["xsec_token"],
                        "xsec_source": landed["xsec_source"], "via": "short_link",
                        "attempts": attempts, "reason": None, "gated": GATED, **started_hint}
            target = target or landed["note_id"]
    else:
        match = NOTE_ID_RE.search(raw)
        target = match.group(0) if match else ""

    # 3. explore SSR: the anonymous home feed hands out note tokens with their ids
    want = target
    if want:
        cached = _cached_index()
        if want in cached:
            hit = cached[want]
            attempts.append({"via": "explore_ssr_cache", "ok": True, "matched": True,
                             "tokens": len(cached),
                             "note": "同一进程内刚拿到的 feed 批次（feed 每次刷新都重摇）"})
            return {"ok": True, "note_id": want, "xsec_token": hit["xsec_token"],
                    "xsec_source": hit["xsec_source"], "via": "explore_ssr_cache",
                    "attempts": attempts, "reason": None, "gated": GATED, **started_hint}
    for page in range(max(1, min(int(pages or 1), 5))):
        hop = _http(EXPLORE_URL, timeout=timeout, proxy=proxy,
                    headers={"Accept": "text/html"})
        state = _state(hop.get("text") or "")
        index = _index_tokens(state, "pc_feed") if state else {}
        _remember_index(index)
        attempts.append({"via": "explore_ssr", "ok": bool(index), "page": page + 1,
                         "status": hop.get("status"), "bytes": hop.get("bytes"),
                         "tokens": len(index), "matched": bool(want and want in index),
                         "redirected_to_login": "/login" in str(hop.get("url") or ""),
                         "error": hop.get("error"),
                         "note": ".feed.feeds[].xsecToken"})
        if not index:
            continue
        if want:
            hit = index.get(want)
            if hit:
                return {"ok": True, "note_id": want, "xsec_token": hit["xsec_token"],
                        "xsec_source": hit["xsec_source"], "via": "explore_ssr",
                        "attempts": attempts, "reason": None, "gated": GATED, **started_hint}
            continue
        first_id, first_row = next(iter(index.items()))
        return {"ok": True, "note_id": first_id, "xsec_token": first_row["xsec_token"],
                "xsec_source": first_row["xsec_source"], "via": "explore_ssr",
                "attempts": attempts, "reason": None, "gated": GATED,
                "note": "no note_id requested: this is the first token the feed offered",
                **started_hint}

    # 4. author profile listing (needs the uid; the listing itself is anonymous — when
    #    it renders. Measured 10:47 ok (30 tokens), 10:57 the same egress got 302 /login,
    #    so this rung is opportunistic and says which of the two it hit.)
    if user_id:
        profile_url = PROFILE_TMPL.format(user_id=user_id)
        hop = _http(profile_url, timeout=timeout, proxy=proxy, headers={"Accept": "text/html"})
        state = _state(hop.get("text") or "")
        index = _index_tokens(state, "pc_user") if state else {}
        login_wall = "/login" in str(hop.get("url") or "")
        attempts.append({"via": "profile_ssr", "ok": bool(index), "status": hop.get("status"),
                         "bytes": hop.get("bytes"), "tokens": len(index),
                         "matched": bool(want and want in index),
                         "redirected_to_login": login_wall, "error": hop.get("error"),
                         "note": (".user.notes[0][].noteCard.xsecToken" if not login_wall
                                  else "profile SSR 被 302 到 /login（该出口当前风控）")})
        hit = index.get(want) if want else (next(iter(index.values())) if index else None)
        if hit:
            return {"ok": True, "note_id": want or next(iter(index)),
                    "xsec_token": hit["xsec_token"], "xsec_source": hit["xsec_source"],
                    "via": "profile_ssr", "attempts": attempts, "reason": None,
                    "gated": GATED, **started_hint}
    elif want:
        attempts.append({"via": "profile_ssr", "ok": False, "skipped": True,
                         "note": "no user_id given: a profile listing is the only other "
                                 "anonymous surface that maps note_id -> token"})

    # 5. note_info 反查: the one API that once answered 200 code:0 anonymously. Its body
    #    never carried a token, and today it is 406 (no a1) / 461 data={} — probed, not
    #    assumed, because "it used to answer" is exactly the kind of folklore to check.
    if want:
        probe = _http(NOTE_INFO_API + "?" + urllib.parse.urlencode({"note_id": want}),
                      timeout=timeout, proxy=proxy,
                      headers={"Accept": ACCEPT_JSON, "Referer": EXPLORE_URL,
                               "Origin": "https://www.xiaohongshu.com"})
        payload = probe.get("json") if isinstance(probe.get("json"), dict) else {}
        body_tokens = _token_index(payload)
        attempts.append({"via": "note_info", "ok": bool(body_tokens),
                         "status": probe.get("status"), "code": payload.get("code"),
                         "bytes": probe.get("bytes"), "token_in_body": bool(body_tokens),
                         "note": "h5 note_info 从不下发 xsec_token；匿名 406 / 带 a1 461 data={}"})
        if body_tokens:
            # If the platform ever changes its mind, the value is used as-is: still only
            # ever a platform-issued token, never a computed one.
            hit = body_tokens[0]
            return {"ok": True, "note_id": hit["note_id"], "xsec_token": hit["xsec_token"],
                    "xsec_source": "pc_note_info", "via": "note_info",
                    "attempts": attempts, "reason": None, "gated": GATED, **started_hint}

    # 6. search stream: the documented way to get a token *for an arbitrary id* — and
    #    the one surface anonymous sessions are refused. Record it, don't fake it.
    if sign:
        search = search_notes(want or "小红书", timeout=timeout, proxy=proxy, sign=True)
        attempts.append({"via": "search_api", "ok": bool(search.get("ok")),
                         "status": (search.get("attempts") or [{}])[-1].get("status"),
                         "code": search.get("code"), "msg": search.get("msg"),
                         "reason": search.get("reason"),
                         "note": "signature accepted; the account is what is missing"})
        hit = next((it for it in (search.get("items") or []) if it.get("note_id") == want), None)
        if hit:
            return {"ok": True, "note_id": want, "xsec_token": hit["xsec_token"],
                    "xsec_source": "pc_search", "via": "search_api", "attempts": attempts,
                    "reason": None, "gated": GATED, **started_hint}

    if not want:
        return {"ok": False, "note_id": "", "xsec_token": "", "xsec_source": "",
                "via": "none", "attempts": attempts, "reason": "no_token_available",
                "gated": GATED, **started_hint}
    return {"ok": False, "note_id": want, "xsec_token": "", "xsec_source": "",
            "via": "none", "attempts": attempts,
            "reason": "note_not_in_anonymous_listing",
            "needs": ["把带 xsec_token 的分享链接直接传进来（obtain_token(url=...)）",
                      "或提供作者 user_id 走 profile_ssr（该路会被 302 到 /login，成不成看出口）",
                      "或带一个已登录 web_session 的会话：搜索流 search/notes 登录后返回每条的 xsec_token"],
            "gated": GATED, **started_hint}


# ---------------------------------------------------------------------------
# read_note
# ---------------------------------------------------------------------------

def _api_verdict(result: dict[str, Any], payload: Any) -> tuple[bool, str | None]:
    """200 + JSON is the only success. A 200 that is an HTML 404 page is not a read."""
    if result.get("status") != 200:
        return False, f"http_{result.get('status')}"
    if payload is None:
        return False, "non_json_response"
    if isinstance(payload, dict):
        code = payload.get("code")
        if code not in (None, 0):
            return False, f"code_{code}"
    return True, None


def read_note(note_id: str, xsec_token: str = "", *, timeout: float = 25,
              proxy: str | None = None, with_comments: bool = True,
              comments_signed: bool = False) -> dict[str, Any]:
    """Read one note's body (and whatever comments the platform will hand a guest).

    ``note_id`` may also be a full note URL or a share short link; the token is taken
    from it when present, otherwise :func:`obtain_token` is asked for one.

    ``with_comments`` probes the comment API once over plain HTTP (cheap, and the answer
    ``406`` is the evidence). ``comments_signed=True`` additionally mints X-s/X-t and
    retries, which is what produces the ``461 data={}`` answer — a browser launch, so it
    is opt-in.
    """
    attempts: list[dict[str, Any]] = []
    raw = str(note_id or "").strip()
    carried = _from_url(raw) if _looks_like_url(raw) else {}
    target = carried.get("note_id") or (NOTE_ID_RE.search(raw).group(0)
                                        if NOTE_ID_RE.search(raw) else "")
    token = (xsec_token or carried.get("xsec_token") or "").strip()
    source = carried.get("xsec_source") or DEFAULT_SOURCE

    if not target and not token:
        return {"ok": False, "note_id": "", "title": "", "text": "", "author": "",
                "likes": "", "comments": [], "via": "none", "attempts": attempts,
                "reason": "bad_note_id"}

    if not token:
        got = obtain_token(target or raw, timeout=timeout, proxy=proxy)
        attempts.append({"via": f"obtain_token:{got.get('via')}", "ok": bool(got.get("ok")),
                         "reason": got.get("reason"),
                         "attempts": [a.get("via") for a in (got.get("attempts") or [])]})
        if not got.get("ok"):
            return {"ok": False, "note_id": target, "title": "", "text": "", "author": "",
                    "likes": "", "comments": [], "via": "obtain_token", "attempts": attempts,
                    "reason": got.get("reason") or "no_token_available",
                    "needs": got.get("needs") or []}
        token = got.get("xsec_token") or ""
        target = target or got.get("note_id") or ""
        source = got.get("xsec_source") or source

    page_url = NOTE_TMPL.format(note_id=target) + "?" + urllib.parse.urlencode(
        {"xsec_token": token, "xsec_source": source})
    hop = _http(page_url, timeout=timeout, proxy=proxy, headers={"Accept": "text/html"})
    final_url = str(hop.get("url") or "")
    state = _state(hop.get("text") or "")
    present = _note_from_state(state, target)
    note = _parse_note(state, target)
    redirected_to_404 = "/404" in urllib.parse.urlsplit(final_url).path
    attempts.append({"via": "note_ssr", "ok": bool(present), "status": hop.get("status"),
                     "bytes": hop.get("bytes"), "final_url": final_url[:200],
                     "state": bool(state), "redirected_to_404": redirected_to_404,
                     "error": hop.get("error"),
                     "note": "window.__INITIAL_STATE__.note.noteDetailMap[<id>].note"})

    if not present:
        reason = ("note_not_rendered_404" if redirected_to_404 else
                  ("state_missing" if not state else "note_detail_empty"))
        return {"ok": False, "note_id": target, "title": "", "text": "", "author": "",
                "likes": "", "comments": [], "via": "note_ssr", "attempts": attempts,
                "reason": reason, "final_url": final_url[:200],
                "needs": ["xsec_token 必须与该 note_id 配对：绑错会同样落到 /404/sec_*"
                          if redirected_to_404 else "确认该笔记仍公开可见"]}

    comments = note["comments"]
    comments_reason: str | None = None
    if not comments and with_comments:
        query = {"note_id": target, "cursor": "", "top_comment_id": "",
                 "image_formats": "jpg,webp,avif", "xsec_token": token,
                 "xsec_source": source}
        plain = _http(COMMENT_API + "?" + urllib.parse.urlencode(query), timeout=timeout,
                      proxy=proxy, headers={"Accept": ACCEPT_JSON,
                                            "Referer": page_url,
                                            "Origin": "https://www.xiaohongshu.com"})
        ok, why = _api_verdict(plain, plain.get("json"))
        comments = _comment_rows(((plain.get("json") or {}).get("data") or {})) if ok else []
        attempts.append({"via": "comment_api_plain", "ok": ok, "status": plain.get("status"),
                         "code": (plain.get("json") or {}).get("code") if isinstance(
                             plain.get("json"), dict) else None,
                         "reason": why, "bytes": plain.get("bytes")})
        comments_reason = None if comments else (why or "comments_unavailable")
        if not ok and comments_signed:
            signed = _sign(COMMENT_API.replace(EDITH, "") + "?" + urllib.parse.urlencode(query),
                           None, timeout=timeout, proxy=proxy)
            attempts.append({"via": "comment_api_signed", "ok": bool(signed.get("ok")),
                             "reason": signed.get("reason"), "signer": signed.get("signer")})
            if signed.get("ok"):
                retry = _http(COMMENT_API + "?" + urllib.parse.urlencode(query),
                              timeout=timeout, proxy=proxy,
                              headers={"Accept": ACCEPT_JSON, "Referer": page_url,
                                       "Origin": "https://www.xiaohongshu.com",
                                       **signed["headers"]})
                ok, why = _api_verdict(retry, retry.get("json"))
                block = ((retry.get("json") or {}).get("data") or {}) if isinstance(
                    retry.get("json"), dict) else {}
                comments = _comment_rows(block) if ok else []
                attempts.append({"via": "comment_api_signed_fetch", "ok": bool(comments),
                                 "status": retry.get("status"),
                                 "code": (retry.get("json") or {}).get("code") if isinstance(
                                     retry.get("json"), dict) else None,
                                 "data_empty": not bool(block), "reason": why})
                comments_reason = None if comments else (
                    "comments_risk_control_empty" if retry.get("status") == 461
                    else (why or "comments_unavailable"))

    return {
        "ok": True,
        "note_id": target,
        "title": note["title"],
        "text": note["text"],
        "author": note["author"],
        "author_id": note["author_id"],
        "likes": note["likes"],
        "collected": note["collected"],
        "comment_count": note["comment_count"],
        "share_count": note["share_count"],
        "images": note["images"],
        "comments": comments,
        "comments_reason": comments_reason if not comments else None,
        "comments_hint": note["comments_hint"],
        "xsec_token": token,
        "xsec_source": source,
        "via": "note_ssr+comments" if comments else "note_ssr",
        "url": page_url,
        "attempts": attempts,
        "reason": None,
    }


# ---------------------------------------------------------------------------
# search_notes
# ---------------------------------------------------------------------------

def _search_item_rows(payload: Any) -> list[dict[str, str]]:
    data = (payload or {}).get("data") if isinstance(payload, dict) else None
    items = (data or {}).get("items") if isinstance(data, dict) else None
    rows: list[dict[str, str]] = []
    for item in (items or []):
        if not isinstance(item, dict):
            continue
        card = item.get("note_card") or item.get("noteCard") or {}
        note_id = str(item.get("id") or card.get("note_id") or card.get("noteId") or "")
        if not NOTE_ID_RE.fullmatch(note_id):
            continue
        token = (item.get("xsec_token") or item.get("xsecToken")
                 or card.get("xsec_token") or card.get("xsecToken") or "")
        title = str(card.get("display_title") or card.get("displayTitle")
                    or card.get("title") or "")
        rows.append({"note_id": note_id, "xsec_token": str(token), "title": title,
                     "url": (NOTE_TMPL.format(note_id=note_id) +
                             (f"?xsec_token={token}&xsec_source=pc_search" if token else ""))})
    return rows


def search_notes(keyword: str, *, timeout: float = 25, proxy: str | None = None,
                 page: int = 1, page_size: int = 20, sign: bool = True) -> dict[str, Any]:
    """Ask the search stream for note cards — the documented per-token source.

    Measured anonymous: the signature is *accepted* and the account is refused
    (``code=-101`` signed / ``-104`` from a guest session), so ``ok`` stays ``False``
    and the real code comes back. The card mapping (``data.items[].xsec_token``) is what
    a logged-in session would fill in.

    Returns ``{ok, keyword, items, attempts, reason, code, msg}``.
    """
    import uuid

    body = json.dumps({"keyword": str(keyword or ""), "page": int(page),
                       "page_size": int(page_size), "search_id": uuid.uuid4().hex[:16],
                       "sort": "general", "note_type": 0},
                      ensure_ascii=False, separators=(",", ":"))
    path = SEARCH_API.replace(EDITH, "")
    attempts: list[dict[str, Any]] = []
    headers = {"Accept": ACCEPT_JSON, "Content-Type": "application/json;charset=UTF-8",
               "Referer": EXPLORE_URL, "Origin": "https://www.xiaohongshu.com"}

    if sign:
        signed = _sign(path, json.loads(body), timeout=timeout, proxy=proxy)
        attempts.append({"via": "sign_headers", "ok": bool(signed.get("ok")),
                         "reason": signed.get("reason"), "signer": signed.get("signer")})
        if signed.get("ok"):
            headers = {**headers, **signed["headers"]}

    result = _http(SEARCH_API, timeout=timeout, proxy=proxy, method="POST",
                   headers=headers, body=body)
    payload = result.get("json")
    ok, why = _api_verdict(result, payload)
    code = payload.get("code") if isinstance(payload, dict) else None
    msg = str(payload.get("msg") or "") if isinstance(payload, dict) else ""
    items = _search_item_rows(payload) if ok else []
    attempts.append({"via": "search_api", "ok": ok, "status": result.get("status"),
                     "code": code, "msg": msg, "bytes": result.get("bytes"),
                     "signed": bool(sign and headers.get("X-s")),
                     "reason": why, "error": result.get("error")})

    if ok and not items:
        return {"ok": False, "keyword": keyword, "items": [], "attempts": attempts,
                "reason": "search_returned_no_items", "code": code, "msg": msg}
    if not ok:
        reason = ("login_required" if code == -101 else
                  "permission_denied" if code == -104 else
                  "signature_rejected" if result.get("status") == 406 else
                  "risk_control_empty" if result.get("status") == 461 else
                  (why or "search_failed"))
        return {"ok": False, "keyword": keyword, "items": [], "attempts": attempts,
                "reason": reason, "code": code, "msg": msg,
                "needs": ["签名已被接受，缺的是账号：search/notes 需要登录会话（web_session）",
                          "匿名替代：obtain_token() 走 /explore 或 /user/profile 的 SSR 列表"]}
    return {"ok": True, "keyword": keyword, "items": items, "attempts": attempts,
            "reason": None, "code": code, "msg": msg}


# ---------------------------------------------------------------------------
# available
# ---------------------------------------------------------------------------

def available() -> dict[str, Any]:
    """What this module can reach right now, and what was measured to be gated."""
    try:
        from . import sign_replay
        sign_state = sign_replay.available()
    except Exception as exc:  # noqa: BLE001
        sign_state = {"ok": False, "reason": f"{type(exc).__name__}: {str(exc)[:120]}"}
    return {
        "ok": True,
        "platform": "xiaohongshu",
        "anonymous": True,
        "cookies_read": False,
        "http": "urllib.request (stdlib)",
        "sign_replay": sign_state,
        "token_sources": [
            {"via": "explore_ssr", "url": EXPLORE_URL,
             "path": ".feed.feeds[].xsecToken", "xsec_source": "pc_feed",
             "verified": True,
             "note": "每次刷新重摇一批，28-32 条/次；实测 3/3 次成功"},
            {"via": "profile_ssr", "url": PROFILE_TMPL.format(user_id="{user_id}"),
             "path": ".user.notes[0][].noteCard.xsecToken", "xsec_source": "pc_user",
             "verified": False,
             "note": ("10:47 实测 30 条 token + 64 对 xsecToken；10:57 同一出口同一 uid 被 302 "
                      "到 /login —— 该路现在是机会性的，不是稳定源")},
            {"via": "short_link", "url": "https://xhslink.com/...",
             "path": "302 Location: ?xsec_token=&xsec_source=", "verified": True,
             "note": "真实短链解出 note_id + token + xsec_source=app_share；示例链的 token 已过期"},
            {"via": "search_api", "url": SEARCH_API,
             "path": "data.items[].xsec_token", "verified": False,
             "note": "签名可过，账号被拒：无登录 -101 / 游客会话 -104"},
        ],
        "gated": GATED,
        "note": "xsec_token 是平台下发的、与 note_id 绑定的令牌；本模块不做任何算法复刻。",
    }


# ---------------------------------------------------------------------------
# manual probe
# ---------------------------------------------------------------------------

def _main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="xhs_read manual probe")
    parser.add_argument("what", choices=("available", "token", "note", "search"))
    parser.add_argument("args", nargs="*")
    parser.add_argument("--timeout", type=float, default=25.0)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--no-sign", action="store_true")
    opts = parser.parse_args(argv)

    if opts.what == "available":
        out: Any = available()
    elif opts.what == "token":
        out = obtain_token(opts.args[0] if opts.args else "", timeout=opts.timeout,
                           proxy=opts.proxy, sign=not opts.no_sign)
    elif opts.what == "note":
        out = read_note(opts.args[0] if opts.args else "",
                        opts.args[1] if len(opts.args) > 1 else "",
                        timeout=opts.timeout, proxy=opts.proxy,
                        comments_signed=not opts.no_sign)
    else:
        out = search_notes(opts.args[0] if opts.args else "", timeout=opts.timeout,
                           proxy=opts.proxy, sign=not opts.no_sign)
    print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
    return 0 if out.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(_main())
