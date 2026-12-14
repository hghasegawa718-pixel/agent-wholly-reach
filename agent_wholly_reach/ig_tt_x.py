"""Instagram / TikTok / X — three hard anonymous reads behind one module.

Each platform needs a *different* answer, so each one gets its own ladder of rungs and
every rung records ``status`` / ``bytes`` / ``error``. Nothing here invents a credential,
a signature or a doc id: a rung either got bytes the site really served or it did not.

Measured 2026-12-11 (Asia/Shanghai), all anonymous, no cookies read, no login:

Instagram
    * ``instagram.com`` answers **every** path with the same ~623 KB logged-out shell
      (6 bundles, zero ``doc_id`` occurrences) — ``/``, ``/accounts/login/``,
      ``/p/<shortcode>/``, ``/p/<shortcode>/embed/``, ``/explore/tags/...``.
    * ``i.instagram.com/api/v1/users/web_profile_info/?username=`` → **404** (20 445 B
      HTML). With ``x-ig-app-id: 936619743392459`` the same 404: the app-id is required,
      still not sufficient.
    * ``/graphql/query/?doc_id=`` is a login wall now, not a parameter gap:
      401 ``{"require_login": true}`` for ``PolarisLoggedOutDesktopWWW…`` and
      200 + ``data: null`` + ``errors[].severity=CRITICAL`` for ``PolarisLOXMobile…``.
    * **RSSHub still works** and is therefore rung 1: ``/instagram/user/<name>`` on a
      public instance returns the real feed (captions, shortcodes, media URLs, dates).

TikTok
    * The page signs its own XHR: ``capture_api`` on a profile page replays
      ``/api/post/item_list/`` (HTTP 200, real ``itemList``, real ``desc``) with no
      ``X-Bogus`` computed by us — the same trick that works for Douyin.
    * ``/api/comment/list/`` does **not** fire on a cold video page; it needs the comment
      panel actually opened (a trusted click), and the video page itself is sometimes
      answered with a WAF challenge (``waf-aiso`` bootstrap, empty ``<body>``).

X
    * ``cdn.syndication.twimg.com/tweet-result`` → 200, real tweet JSON (text is the
      legacy 140-char window). ``api.fxtwitter.com`` → 200. ``api.vxtwitter.com`` → 403
      Cloudflare interstitial from this egress.
    * ``api.x.com/2/tweets/…`` → 401: it needs a real App-only Bearer, which this module
      never fabricates. ``X_BEARER_TOKEN`` in the environment turns that rung on.
"""

from __future__ import annotations

import html as _html
import json
import os
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

__all__ = [
    "ig_find_doc_id",
    "ig_post",
    "ig_user_rss",
    "read_instagram_via_rsshub",
    "tiktok_capture",
    "tiktok_item",
    "x_read",
    "available",
    "RSSHUB_INSTANCES",
    "IG_KNOWN_DOC_IDS",
]

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0.0.0 Safari/537.36")
RSS_ACCEPT = "application/rss+xml, application/xml;q=0.9, text/xml;q=0.8, */*;q=0.5"

# ---------------------------------------------------------------------------
# Instagram — rung 1 is RSSHub, doc_id discovery is the fallback
# ---------------------------------------------------------------------------

#: Public RSSHub instances, best first. Each one is tried in order; a failure moves on.
#: Measured 2026-12-11: ktachibana 200 / 87 926 B / 29 items, rsshub.app 403,
#: rssforever 503, pseudoyu + shab.fun TLS EOF.
RSSHUB_INSTANCES: tuple[str, ...] = (
    "rsshub.ktachibana.party",
    "rsshub.app",
    "rsshub.rssforever.com",
    "rsshub.pseudoyu.com",
    "rss.shab.fun",
)

IG_APP_ID = "936619743392459"
IG_HOME = "https://www.instagram.com/"
IG_POST_URL = "https://www.instagram.com/p/{shortcode}/"
#: Meta's official oembed endpoint. Measured 2026-12-11 **without any token**: HTTP 200 /
#: 6,653 B, {"version":"1.0","provider_name":"Instagram","type":"rich",…,"html":"<blockquote
#: class=\"instagram-media\" data-instgrm-captioned …>"}. This is the only Instagram route
#: that is both anonymous and first-party — the RSSHub pool is third-party and currently
#: down, and /api/v1/media/<id>/info/ answers 401 require_login.
IG_OEMBED = "https://graph.facebook.com/v18.0/instagram_oembed?url={url}"

#: The relay operation table as the site ships it — a module whose single export is the
#: doc id: ``__d("PolarisX_instagramRelayOperation",[],(function(t,n,r,o,a,i){a.exports="123…"}),null)``.
#: The argument letters differ between builds, so they are matched, never hard-coded.
IG_RELAY_OP = re.compile(
    r'__d\("([A-Za-z0-9_]+)_instagramRelayOperation",\s*\[\s*\],\s*'
    r'\(function\([^)]*\)\{[a-zA-Z]\.exports="(\d{10,22})"\}\)')
#: Current builds ship ``static.cdninstagram.com/rsrc.php/…``; older ones ``/static/bundles/``.
IG_BUNDLE_URL = re.compile(r"https://static\.cdninstagram\.com/rsrc\.php/[A-Za-z0-9_.\-/]+\.js")
IG_LEGACY_BUNDLE_URL = re.compile(r"/static/bundles/[A-Za-z0-9_.\-/]+\.js")

#: Doc ids recovered from the last successful bundle scan (receipt
#: ``assets/live-receipts-1.6.259/instagram-current-docids-1659``). They are site-published
#: static identifiers, not credentials — but they *rotate*, so they are a seed, never proof:
#: discovered ids always win, and ``ig_find_doc_id`` labels these ``stale``.
IG_KNOWN_DOC_IDS: dict[str, str] = {
    "PolarisLoggedOutDesktopWWWPostCommentsPaginationQuery": "29066632289630283",
    "PolarisLOXMobileCommentsSheetQuery": "39412505921728124",
    "PolarisPostCommentsContainerQuery": "28967752479583802",
    "PolarisFeedCommentsDialogQuery": "39109337345379630",
    "PolarisMobileAllCommentsPageQuery": "28503036852729787",
    "PolarisCommentActionsTranslateCommentQuery": "28389051917396379",
    "PolarisPostCommentTranslationPromptQuery": "28211127251804123",
    "PolarisCommentTranslationPromptQuery": "27646995241622893",
    "PolarisPostGifCommentQuery": "39308198785492927",
    "PolarisCommentActionsLikeMutation": "27184292767848867",
    "PolarisCommentActionsUnlikeMutation": "27318337671093716",
    "PolarisCommentActionsDeleteMutation": "28973546118903529",
    "PolarisLiveCreationGiftCommentQuery": "28687865597530786",
}

#: Query ops that can serve a public post's comments, most likely first.
IG_COMMENT_OPS = (
    "PolarisLoggedOutDesktopWWWPostCommentsPaginationQuery",
    "PolarisLOXMobileCommentsSheetQuery",
    "PolarisPostCommentsContainerQuery",
    "PolarisFeedCommentsDialogQuery",
    "PolarisMobileAllCommentsPageQuery",
)

#: What a caller can vary for the graphql rung. ``Polaris*`` ops take only ``shortcode``
#: plus a few relay provider flags; a bad ``variables`` shape answers ``invalid request``.
IG_GRAPHQL_VARIABLES: dict[str, Any] = {"first": 30, "after": None, "before": None}

# ---------------------------------------------------------------------------
# TikTok — the page signs its own XHR
# ---------------------------------------------------------------------------

TT_COMMENT_PATTERN = r"/api/comment/list/"
TT_ITEM_PATTERN = r"/api/(?:post|related)/item_list/"
TT_VIDEO_URL = "https://www.tiktok.com/@{author}/video/{video_id}"
TT_OEMBED = "https://www.tiktok.com/oembed?url={url}"

#: Read-only DOM trigger: open the comment panel. Vetted by ``sign_replay.WRITE_TOKENS``
#: before the browser is launched, so it must stay free of write verbs.
TT_COMMENT_ACTION = (
    "(()=>{const s=['[data-e2e=\"comment-icon\"]','[data-e2e=\"browse-comment\"]',"
    "'[data-e2e=\"comment-count\"]','[class*=\"CommentIcon\"]'];"
    "for(const q of s){const el=document.querySelector(q);"
    "if(el){el.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,view:window}));"
    "return 'opened:'+q;}}return 'no-comment-affordance';})()"
)
TT_COMMENT_SELECTORS = (
    '[data-e2e="comment-icon"]',
    '[data-e2e="browse-comment"]',
    '[data-e2e="comment-count"]',
    '[class*="CommentIcon"]',
    '[class*="comment"]',
)
#: Empty-body / status_code=5 answers mean "signature missing", not "no comments".
TT_SIGNATURE_STATUS = 5

# ---------------------------------------------------------------------------
# X — three verified zero-auth mirrors, then an explicit bearer wall
# ---------------------------------------------------------------------------

X_RUNGS: tuple[tuple[str, str], ...] = (
    ("syndication", "https://cdn.syndication.twimg.com/tweet-result?id={tweet_id}&token=a"),
    ("fxtwitter", "https://api.fxtwitter.com/status/{tweet_id}"),
    ("vxtwitter", "https://api.vxtwitter.com/status/{tweet_id}"),
)
X_V2 = ("https://api.x.com/2/tweets/{tweet_id}"
        "?tweet.fields=created_at,public_metrics,lang,text&expansions=author_id")
X_BEARER_ENV = "X_BEARER_TOKEN"
X_BEARER_HOW = ("set X_BEARER_TOKEN: developer.x.com -> create a project/app -> "
                "Keys and tokens -> Bearer Token (App-only). Free tier is enough for "
                "GET /2/tweets/:id")

MAX_BYTES = 6_000_000


# ---------------------------------------------------------------------------
# plumbing
# ---------------------------------------------------------------------------

def _ms(started: float) -> int:
    return int((time.time() - started) * 1000)


def _opener(proxy: str | None):
    handlers: list[Any] = [urllib.request.HTTPSHandler(context=ssl.create_default_context())]
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    return urllib.request.build_opener(*handlers)


def _json_or_none(text: str) -> Any:
    try:
        return json.loads(text) if text else None
    except ValueError:
        return None


def _http(url: str, *, headers: dict[str, str] | None = None, timeout: float = 20.0,
          proxy: str | None = None, accept: str | None = None,
          max_bytes: int = MAX_BYTES, tries: int = 2) -> dict[str, Any]:
    """One GET. Returns ``{ok,status,bytes,text,json,ct,url,error,ms,set_cookie}``.

    A transport failure is a recorded fact, not an exception: every rung above needs to
    be able to say *why* it lost. ``cdninstagram`` drops TLS handshakes intermittently
    (``UNEXPECTED_EOF_WHILE_READING``), and a bundle that is worth 21 doc ids must not be
    written off because of one handshake — so transport errors retry, HTTP errors do not.
    """
    started = time.time()
    head = {
        "User-Agent": UA,
        "Accept": accept or "*/*",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "identity",
    }
    if headers:
        head.update({k: v for k, v in headers.items() if v is not None})
    out: dict[str, Any] = {"ok": False, "status": None, "bytes": 0, "text": "", "json": None,
                           "ct": "", "url": url, "error": None, "ms": 0, "set_cookie": [],
                           "tries": 0}
    for attempt in range(max(1, int(tries))):
        out["tries"] = attempt + 1
        try:
            with _opener(proxy).open(urllib.request.Request(url, headers=head),
                                     timeout=timeout) as response:
                raw = response.read(max_bytes)
                out.update(status=int(response.status), bytes=len(raw),
                           ct=response.headers.get("content-type", "") or "",
                           set_cookie=response.headers.get_all("set-cookie") or [],
                           text=raw.decode("utf-8", "replace"), error=None)
            break
        except urllib.error.HTTPError as exc:
            raw = b""
            try:
                raw = exc.read(400_000) if exc.fp else b""
            except OSError:
                raw = b""
            out.update(status=int(exc.code), bytes=len(raw),
                       text=raw.decode("utf-8", "replace"),
                       ct=(exc.headers.get("content-type", "") if exc.headers else "") or "",
                       set_cookie=(exc.headers.get_all("set-cookie") or [])
                       if exc.headers else [],
                       error=f"http_{exc.code}")
            break
        except Exception as exc:  # noqa: BLE001 - transport failure is evidence
            out.update(error=f"{type(exc).__name__}: {str(exc)[:120]}", status=None,
                       bytes=0, text="")
    out["json"] = _json_or_none(out["text"])
    out["ok"] = out["status"] == 200
    out["ms"] = _ms(started)
    if out["ok"] and not out["ct"]:
        out["ct"] = ""
    return out


def _rung(url: str, result: dict[str, Any], *, name: str = "",
          extra: dict[str, Any] | None = None) -> dict[str, Any]:
    """Compact, uniform per-rung record: status / bytes / error always present."""
    row = {
        "name": name or (extra or {}).get("name") or "",
        "url": url,
        "ok": bool(result.get("ok")),
        "status": result.get("status"),
        "bytes": result.get("bytes"),
        "error": result.get("error"),
        "ms": result.get("ms"),
    }
    if extra:
        row.update({k: v for k, v in extra.items() if k != "name"})
        if name:
            row["name"] = name
    return row


# ---------------------------------------------------------------------------
# A. Instagram — RSSHub feed (rung 1)
# ---------------------------------------------------------------------------

_ITEM = re.compile(r"<item>(.*?)</item>", re.S)
_TITLE = re.compile(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", re.S)
_LINK = re.compile(r"<link>(.*?)</link>", re.S)
_GUID = re.compile(r"<guid[^>]*>(.*?)</guid>", re.S)
_PUB = re.compile(r"<pubDate>(.*?)</pubDate>", re.S)
_CREATOR = re.compile(r"<dc:creator>(.*?)</dc:creator>", re.S)
_IMG = re.compile(r'<img[^>]+src="([^"]+)"')
_SHORTCODE = re.compile(r"/p/([A-Za-z0-9_-]{4,20})")


def _strip(value: str) -> str:
    return _html.unescape(re.sub(r"<[^>]+>", "", value or "")).strip()


def _rss_items(xml: str) -> list[dict[str, Any]]:
    """Parse an RSSHub Instagram feed into rows (caption, shortcode, media, date)."""
    rows: list[dict[str, Any]] = []
    for chunk in _ITEM.findall(xml or ""):
        cap = _TITLE.search(chunk)
        link = _LINK.search(chunk)
        guid = _GUID.search(chunk)
        pub = _PUB.search(chunk)
        creator = _CREATOR.search(chunk)
        img = _IMG.search(chunk)
        url = _strip(link.group(1)) if link else ""
        shortcode = ""
        if url:
            found = _SHORTCODE.search(url)
            shortcode = found.group(1) if found else ""
        caption = _strip(cap.group(1)) if cap else ""
        rows.append({
            "caption": caption,
            "shortcode": shortcode,
            "url": url,
            "media_id": _strip(guid.group(1)) if guid else "",
            "pub_date": _strip(pub.group(1)) if pub else "",
            "author": _strip(creator.group(1)) if creator else "",
            "image": _html.unescape(img.group(1)) if img else "",
            "source": "rsshub:instagram",
        })
    return rows


def ig_user_rss(username: str, *, timeout: float = 30.0, proxy: str | None = None,
                instances: tuple[str, ...] | None = None) -> dict[str, Any]:
    """Read a public Instagram profile feed through a public RSSHub instance.

    This is rung 1 because it is the only Instagram route measured alive on 2026-12-11:
    real captions, real shortcodes, real ``pubDate``. Instances are tried in order and
    each attempt keeps its own status/bytes/error, so a caller can see where it stuck.
    Comments are *not* in the feed — that stays a session-gated read.
    """
    started = time.time()
    user = str(username or "").strip().lstrip("@")
    attempts: list[dict[str, Any]] = []
    if not user:
        return {"ok": False, "via": "rsshub", "username": "", "items": [], "attempts": [],
                "reason": "needs_username", "ms": _ms(started)}
    for host in (instances or RSSHUB_INSTANCES):
        url = f"https://{host}/instagram/user/{urllib.parse.quote(user)}"
        result = _http(url, accept=RSS_ACCEPT, timeout=timeout, proxy=proxy)
        items = _rss_items(result["text"])
        attempt = _rung(url, result, name=f"rsshub:{host}",
                        extra={"instance": host, "items": len(items),
                               "demo": bool(result.get("json"))})
        if not items and result["ok"]:
            lowered = (result["text"] or "").lower()
            attempt["error"] = attempt["error"] or (
                "rsshub_error_reply" if "<rss" not in lowered else "empty_feed")
        attempts.append(attempt)
        if items:
            return {"ok": True, "via": f"rsshub:{host}", "instance": host, "username": user,
                    "items": items, "count": len(items), "title": _rss_channel_title(result["text"]),
                    "attempts": attempts, "reason": None, "ms": _ms(started)}
    return {"ok": False, "via": "rsshub", "username": user, "items": [], "count": 0,
            "attempts": attempts, "reason": attempts[-1]["error"] if attempts else "no_instance",
            "needs": ["换一个 RSSHUB 实例", "或改用 ig_post(shortcode) 直接读单帖"],
            "ms": _ms(started)}


def _rss_channel_title(xml: str) -> str:
    head = (xml or "")[:4000]
    found = _TITLE.search(head)
    return _strip(found.group(1)) if found else ""


def read_instagram_via_rsshub(username: str, *, timeout: float = 30.0,
                              proxy: str | None = None) -> dict[str, Any]:
    """Alias kept explicit for callers that name the route instead of the platform."""
    return ig_user_rss(username, timeout=timeout, proxy=proxy)


def read_instagram_post(post_url: str, *, timeout: float = 25.0,
                        proxy: str | None = None) -> dict[str, Any]:
    """Read one Instagram post through Meta's official oembed (no token, no session).

    Measured 2026-12-11: ``graph.facebook.com/v18.0/instagram_oembed?url=<post>`` answers
    **200 / 6,653 B** with ``{"version":"1.0","provider_name":"Instagram","type":"rich",
    "html":"<blockquote class=\\"instagram-media\\" data-instgrm-captioned …>"}``.  The
    blockquote carries the caption and the permalink; comments are not included.

    Preferred over the RSSHub rung because it is first-party: the 10 public RSSHub
    instances were all down (503/403/504/timeout) on the same day.
    """
    url = str(post_url or "").strip()
    match = re.search(r"/(?:p|reel|reels|tv)/([A-Za-z0-9_-]{5,20})", url)
    if not match:
        return {"ok": False, "via": "ig_oembed", "reason": "needs_post_url",
                "post_url": url, "attempts": []}
    shortcode = match.group(1)
    canonical = IG_POST_URL.format(shortcode=shortcode)
    endpoint = IG_OEMBED.format(url=urllib.parse.quote(canonical, safe=""))
    result = _http(endpoint, headers={"User-Agent": UA, "Accept": "*/*"},
                   timeout=timeout, proxy=proxy)
    attempts = [{"route": "graph_oembed", "status": result.get("status"),
                 "bytes": result.get("bytes"), "error": result.get("error")}]
    payload = _json_or_none(result.get("text") or "")
    if not isinstance(payload, dict) or not payload.get("html"):
        return {"ok": False, "via": "ig_oembed", "shortcode": shortcode, "post_url": canonical,
                "reason": "no_oembed_html", "attempts": attempts,
                "needs": ["Meta 偶发 SSL EOF；重试 2-3 次通常成功"]}
    block = str(payload.get("html") or "")
    caption = ""
    caption_match = re.search(r'class="Caption"[^>]*>([\s\S]{5,800}?)</div>', block)
    if caption_match:
        caption = re.sub(r"<[^>]+>", " ", caption_match.group(1))
        caption = re.sub(r"\s+", " ", _html.unescape(caption)).strip()
    # Measured 2026-12-11: the block is a *skeleton* -- every text node is a grey
    # placeholder div (background:#F4F4F4), and the real caption is injected client-side
    # by embeds.js. So a 200 here proves the post exists but carries no prose. Say that
    # instead of returning ok:True with an empty caption (or worse, the "View this post on
    # Instagram" boilerplate).
    placeholder = block.count("#F4F4F4") >= 4
    prose = [_html.unescape(re.sub(r"<[^>]+>", " ", chunk)).strip()
             for chunk in re.findall(r">([^<>]{25,400})<", block)]
    prose = [p for p in prose if "View this post on Instagram" not in p]
    if not caption:
        caption = prose[0] if prose else ""
    if not caption:
        return {"ok": False, "via": "ig_oembed", "shortcode": shortcode,
                "post_url": canonical, "block_len": len(block),
                "reason": ("oembed_skeleton_only" if placeholder else "no_caption_in_block"),
                "attempts": attempts,
                "note": ("Meta 的 oembed 返回 embed 骨架（#F4F4F4 占位块），正文由 "
                         "embeds.js 在客户端注入，所以它只能证明帖子存在，取不到 caption"),
                "needs": ["会话", "或自建 RSSHub 实例"]}
    return {"ok": True, "via": "ig_oembed", "shortcode": shortcode,
            "post_url": canonical, "caption": caption[:2000],
            "author_name": payload.get("author_name") or "",
            "block_len": len(block), "attempts": attempts,
            "comments": [], "comments_reason": "oembed 不含评论（需会话）"}


# ---------------------------------------------------------------------------
# A. Instagram — doc_id discovery (fallback rung)
# ---------------------------------------------------------------------------

def _bundle_urls(html: str) -> list[str]:
    """Every bundle URL a served page points at, de-duplicated, order preserved."""
    found = IG_BUNDLE_URL.findall(html or "")
    for path in IG_LEGACY_BUNDLE_URL.findall(html or ""):
        found.append(urllib.parse.urljoin(IG_HOME, path))
    seen: set[str] = set()
    ordered: list[str] = []
    for url in found:
        if url not in seen:
            seen.add(url)
            ordered.append(url)
    return ordered


def ig_find_doc_id(*, timeout: float = 25.0, proxy: str | None = None,
                   page_url: str = IG_HOME, max_bundles: int = 24) -> dict[str, Any]:
    """Discover current ``doc_id`` values by scanning the bundles Instagram serves.

    The method is the site's own: the web client ships one module per relay operation
    whose sole export is the doc id. Scan the page for bundles, then read
    ``__d("<Name>_instagramRelayOperation",[],(function(…){a.exports="<id>"})`` out of them.

    Honest outcome matters more than a number: when the served page is the logged-out
    shell (6 bundles, no relay table) the answer is ``ok: False`` with
    ``reason="bundles_are_login_shell"`` — the seeded :data:`IG_KNOWN_DOC_IDS` are
    returned separately, marked ``stale``, never passed off as freshly discovered.
    """
    started = time.time()
    attempts: list[dict[str, Any]] = []
    out: dict[str, Any] = {
        "ok": False, "doc_ids": {}, "source_url": "", "attempts": attempts,
        "bundles": 0, "scanned": 0, "reason": None, "known": dict(IG_KNOWN_DOC_IDS),
        "known_note": "上次成功扫描(cdninstagram bundle)的值; 会轮换, 只作 seed",
        "ms": 0,
    }
    page = _http(page_url, headers={"Accept": "text/html,application/xhtml+xml,*/*;q=0.8"},
                 timeout=timeout, proxy=proxy)
    bundles = _bundle_urls(page["text"])
    inline = dict(IG_RELAY_OP.findall(page["text"] or ""))
    attempts.append(_rung(page_url, page, name="html",
                          extra={"bundles": len(bundles), "inline_ops": len(inline),
                                 "shell": _looks_logged_out_shell(page)}))
    out["bundles"] = len(bundles)
    if inline:
        out.update(ok=True, doc_ids=inline, source_url=page_url, reason=None, ms=_ms(started))
        return out
    if not bundles:
        out.update(reason=page.get("error") or "no_bundles_found", ms=_ms(started),
                   needs=["页面未给出 bundle: 可能是登录壳(623KB)或网络失败"])
        return out
    for url in bundles[:max(0, int(max_bundles))]:
        result = _http(url, accept="application/javascript,*/*;q=0.8", timeout=timeout,
                       proxy=proxy)
        ops = dict(IG_RELAY_OP.findall(result["text"] or ""))
        out["scanned"] += 1
        attempts.append(_rung(url, result, name="bundle",
                              extra={"ops": len(ops), "names": sorted(ops)[:4]}))
        if ops:
            out["doc_ids"].update(ops)
    out["ms"] = _ms(started)
    if out["doc_ids"]:
        out.update(ok=True, source_url=page_url, reason=None)
        return out
    out["reason"] = ("bundles_are_login_shell" if _looks_logged_out_shell(page)
                     else "no_relay_ops_in_bundles")
    out["needs"] = [
        "换出口/带代理再抓 (登录壳是出口级判定, 不是 URL 级)",
        "或直接走 ig_user_rss(username) —— RSSHub 一级路由今天仍活",
    ]
    return out


def _looks_logged_out_shell(result: dict[str, Any]) -> bool:
    """The 623 KB anonymous shell: HTML, huge, and none of it is the relay table."""
    return (bool(result.get("ok")) and "html" in (result.get("ct") or "")
            and 500_000 <= int(result.get("bytes") or 0) <= 800_000)


def _ig_graphql_url(doc_id: str, shortcode: str) -> str:
    variables = dict(IG_GRAPHQL_VARIABLES, shortcode=shortcode,
                     __relay_internal__pv__PolarisIsLoggedInrelayprovider=False,
                     __relay_internal__pv__PolarisShareSheetV3relayprovider=False)
    payload = urllib.parse.quote(json.dumps(variables, separators=(",", ":")))
    return (f"https://www.instagram.com/graphql/query/?doc_id={doc_id}"
            f"&variables={payload}")


def _ig_graphql_failure(result: dict[str, Any]) -> str | None:
    """Name the wall precisely: login wall, execution error, or a real payload."""
    payload = result.get("json")
    if isinstance(payload, dict):
        if payload.get("require_login"):
            return "needs_session(require_login)"
        if payload.get("data"):
            return None
        errors = payload.get("errors") or []
        if errors:
            first = errors[0] if isinstance(errors[0], dict) else {"message": str(errors[0])}
            return f"execution_error({str(first.get('message'))[:40]})"
        if payload.get("message"):
            return f"ig_message({str(payload['message'])[:40]})"
    if result.get("status") == 200 and not (result.get("text") or "").strip():
        return "empty_body"
    return result.get("error") or "no_payload"


def _ig_media_node(payload: Any) -> dict[str, Any]:
    """Find the media object wherever this op puts it (``shortcode_media`` / ``xdt_…``)."""
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict):
        return {}
    for key in ("shortcode_media", "xdt_shortcode_media", "media"):
        node = data.get(key)
        if isinstance(node, dict):
            return node
    for value in data.values():
        if isinstance(value, dict) and ("edge_media_to_caption" in value
                                        or "edge_media_to_parent_comment" in value):
            return value
    return {}


def _ig_caption(node: dict[str, Any]) -> str:
    for key in ("edge_media_to_caption", "edge_media_to_caption_v2"):
        edges = ((node.get(key) or {}).get("edges") or [])
        for edge in edges:
            text = ((edge or {}).get("node") or {}).get("text")
            if isinstance(text, str) and text.strip():
                return text.strip()
    if isinstance(node.get("caption"), str):
        return node["caption"].strip()
    return ""


def _ig_comments(node: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    block = node.get("edge_media_to_parent_comment") or node.get("edge_media_to_comment") or {}
    for edge in (block.get("edges") or []):
        item = (edge or {}).get("node") or {}
        text = item.get("text")
        if not isinstance(text, str) or not text.strip():
            continue
        owner = item.get("owner") if isinstance(item.get("owner"), dict) else {}
        rows.append({
            "text": text.strip(),
            "author": str(owner.get("username") or ""),
            "created_at": item.get("created_at"),
            "likes": item.get("edge_liked_by", {}).get("count") if isinstance(
                item.get("edge_liked_by"), dict) else item.get("like_count"),
            "id": str(item.get("id") or ""),
        })
    return rows


def _capture(page_url: str, pattern: str, **kwargs: Any) -> dict[str, Any]:
    """Single seam onto ``sign_replay.capture_api`` (tests replace this)."""
    from .sign_replay import capture_api
    return capture_api(page_url, pattern, **kwargs)


def _open_session(**kwargs: Any):
    """Single seam onto ``sign_replay._Session`` (tests replace this)."""
    from .sign_replay import _Session
    return _Session(**kwargs)


def ig_post(shortcode: str, *, timeout: float = 25.0, proxy: str | None = None,
            doc_ids: dict[str, str] | None = None,
            page_url: str | None = None) -> dict[str, Any]:
    """Read one public post: caption + whatever comments the site will hand out.

    Rungs, in order: graphql ``doc_id`` (discovered, else seeded) → page-signed capture →
    embed page. Each attempt carries ``status``/``bytes``/``error`` and the final
    ``reason`` names the wall instead of guessing (``needs_session(require_login)``).
    """
    started = time.time()
    code = str(shortcode or "").strip()
    post_url = page_url or IG_POST_URL.format(shortcode=code)
    attempts: list[dict[str, Any]] = []
    out: dict[str, Any] = {"ok": False, "shortcode": code, "caption": "",
                           "comments": [], "via": None, "attempts": attempts,
                           "reason": None, "url": post_url, "ms": 0}
    if not code:
        out.update(reason="needs_shortcode", ms=_ms(started))
        return out

    table = dict(IG_KNOWN_DOC_IDS)
    table.update(doc_ids or {})
    headers = {
        "x-ig-app-id": IG_APP_ID,
        "x-ig-www-claim": "0",
        "x-requested-with": "XMLHttpRequest",
        "Origin": "https://www.instagram.com",
        "Referer": post_url,
        "Accept": "*/*",
    }
    for op in IG_COMMENT_OPS[:3]:
        doc_id = table.get(op)
        if not doc_id:
            continue
        url = _ig_graphql_url(doc_id, code)
        result = _http(url, headers=headers, timeout=timeout, proxy=proxy)
        failure = _ig_graphql_failure(result)
        attempts.append(_rung(url, result, name=f"graphql:{op}",
                              extra={"doc_id": doc_id, "reason": failure,
                                     "data": bool((result.get("json") or {}).get("data"))}))
        if failure is None:
            node = _ig_media_node(result.get("json"))
            caption = _ig_caption(node)
            comments = _ig_comments(node)
            if caption or comments:
                out.update(ok=True, caption=caption, comments=comments,
                           via=f"graphql:{op}", reason=None, ms=_ms(started))
                return out
        if failure.startswith("needs_session"):
            # require_login is an account verdict, not a per-op one: the remaining ops
            # would each spend a timeout to be told the same thing.
            break

    captured = _capture(post_url, r"(?:graphql|/api/v1/media)", timeout=timeout,
                        proxy=proxy, scroll=1, wait_ms=2500)
    payload = captured.get("json") if isinstance(captured, dict) else None
    node = _ig_media_node(payload) if isinstance(payload, dict) else {}
    caption = _ig_caption(node)
    comments = _ig_comments(node)
    attempts.append({
        "name": "capture", "url": post_url, "ok": bool(captured.get("ok")),
        "status": captured.get("status"), "bytes": len(captured.get("text") or ""),
        "error": captured.get("error"),
        "matches": (captured.get("matches") or [])[:3],
        "final_url": captured.get("final_url"),
    })
    if caption or comments:
        out.update(ok=True, caption=caption, comments=comments, via="capture",
                   reason=None, ms=_ms(started))
        return out

    embed_url = post_url.rstrip("/") + "/embed/captioned/?omitscript=true"
    embed = _http(embed_url, headers={"Referer": "https://www.instagram.com/"},
                  timeout=timeout, proxy=proxy)
    embed_caption = _ig_embed_caption(embed["text"] or "")
    attempts.append(_rung(embed_url, embed, name="embed",
                          extra={"caption": bool(embed_caption),
                                 "shell": _looks_logged_out_shell(embed)}))
    if embed_caption:
        out.update(ok=True, caption=embed_caption, comments=[], via="embed",
                   reason=None, ms=_ms(started))
        return out

    out["ms"] = _ms(started)
    out["reason"] = _last_ig_reason(attempts, embed)
    out["needs"] = ["Instagram 公开帖正文/评论今天需要会话 (require_login)",
                    "IG 一级改为 ig_user_rss(username): RSSHub 仍能出 caption"]
    return out


def _ig_embed_caption(text: str) -> str:
    """A real embed page carries the caption; the login shell carries nothing."""
    if not text or len(text) < 1000:
        return ""
    for pattern in (r'<meta[^>]+property="og:description"[^>]+content="([^"]{3,})"',
                    r'class="Caption"[^>]*>(.*?)</div>'):
        found = re.search(pattern, text, re.S)
        if found:
            value = _strip(found.group(1))
            if value and "not available" not in value.lower():
                return value
    return ""


def _last_ig_reason(attempts: list[dict[str, Any]], embed: dict[str, Any]) -> str:
    for row in attempts:
        reason = row.get("reason")
        if isinstance(reason, str) and reason.startswith("needs_session"):
            return "needs_session(require_login)"
    for row in attempts:
        reason = row.get("reason")
        if isinstance(reason, str) and reason.startswith("execution_error"):
            return reason
    if _looks_logged_out_shell(embed):
        return "login_shell"
    return embed.get("error") or "no_caption_found"


# ---------------------------------------------------------------------------
# B. TikTok
# ---------------------------------------------------------------------------

def _tt_ids(video_url: str) -> tuple[str, str]:
    """``(author, video_id)`` out of a TikTok URL; empty strings when absent."""
    text = str(video_url or "")
    author = ""
    found = re.search(r"tiktok\.com/@([A-Za-z0-9_.\-]+)", text)
    if found:
        author = found.group(1)
    video_id = ""
    found = re.search(r"/video/(\d{6,25})", text)
    if found:
        video_id = found.group(1)
    return author, video_id


def _tt_comments(payload: Any) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    items = (payload or {}).get("comments") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        return rows
    for item in items:
        if not isinstance(item, dict):
            continue
        text = item.get("text")
        if not isinstance(text, str) or not text.strip():
            continue
        user = item.get("user") if isinstance(item.get("user"), dict) else {}
        rows.append({
            "text": text.strip(),
            "author": str(user.get("unique_id") or user.get("nickname") or ""),
            "likes": item.get("digg_count"),
            "replies": item.get("reply_comment_total"),
            "created": item.get("create_time"),
            "cid": str(item.get("cid") or ""),
        })
    return rows


def _tt_failure(payload: Any, text: str, status: int | None) -> str | None:
    """Classify a signed-endpoint answer. ``status_code=5`` is a signature verdict."""
    if isinstance(payload, dict):
        code = payload.get("status_code")
        if code == TT_SIGNATURE_STATUS:
            return "signature_rejected(status_code=5)"
        if code not in (None, 0):
            return f"status_code={code}"
        if payload.get("comments") is not None:
            return None
    lowered = (text or "").lower()
    if "captcha" in lowered or "verify" in lowered:
        return "captcha"
    if status and status != 200:
        return f"http_{status}"
    if not (text or "").strip():
        return "empty_body_unsigned"
    return "no_comments_field"


def _tt_capture_once(video_url: str, *, timeout: float, proxy: str | None,
                     action: str | None) -> dict[str, Any]:
    kwargs: dict[str, Any] = {"timeout": timeout, "proxy": proxy, "scroll": 2,
                              "wait_ms": 4000}
    if action:
        kwargs["action"] = action
    try:
        return _capture(video_url, TT_COMMENT_PATTERN, **kwargs)
    except Exception as exc:  # noqa: BLE001 - a broken browser must not raise
        return {"ok": False, "status": None, "error": f"{type(exc).__name__}: {exc}"[:200],
                "text": "", "json": None, "matches": [], "seen": [], "final_url": ""}


def _tt_trusted_click(video_url: str, *, timeout: float, proxy: str | None,
                      author: str = "") -> dict[str, Any]:
    """Second rung: open the comment panel with a *trusted* click and watch the XHR.

    TikTok mounts the comment list on interaction; a synthesised ``el.click()`` from
    ``page.evaluate`` does not always mount it, a real mouse click does. A warm-up visit to
    the author profile sets ``ttwid``/``msToken`` first, which also dodges the WAF
    challenge that a cold video page sometimes answers with.
    """
    started = time.time()
    out: dict[str, Any] = {"ok": False, "status": None, "bytes": 0, "error": None,
                           "json": None, "text": "", "clicked": None, "warm": None,
                           "final_url": "", "dom": {}}
    hits: list[Any] = []
    seen: list[str] = []
    try:
        with _open_session(proxy=proxy, timeout=timeout, block_assets=True) as session:
            page = session.page

            def _on_response(response: Any) -> None:
                try:
                    url = str(getattr(response, "url", "") or "")
                except Exception:  # noqa: BLE001
                    return
                if TT_COMMENT_PATTERN.strip("/") in url:
                    if len(hits) < 6:
                        hits.append(response)
                elif len(seen) < 12 and "/api/" in url:
                    seen.append(url[:160])

            page.on("response", _on_response)
            if author:
                try:
                    page.goto(f"https://www.tiktok.com/@{author}", timeout=int(timeout * 1000))
                    out["warm"] = "profile"
                except Exception as exc:  # noqa: BLE001
                    out["warm"] = f"failed:{type(exc).__name__}"
                try:
                    page.wait_for_timeout(3000)
                except Exception:  # noqa: BLE001
                    pass
            try:
                page.goto(video_url, timeout=int(timeout * 1000))
            except Exception as exc:  # noqa: BLE001
                out["error"] = f"goto:{type(exc).__name__}"
            try:
                page.wait_for_timeout(4000)
            except Exception:  # noqa: BLE001
                pass
            for selector in TT_COMMENT_SELECTORS:
                if hits:
                    break
                try:
                    element = page.query_selector(selector)
                except Exception:  # noqa: BLE001
                    element = None
                if element is None:
                    continue
                try:
                    element.click(timeout=5000)
                    out["clicked"] = selector
                except Exception as exc:  # noqa: BLE001
                    out.setdefault("click_errors", []).append(f"{selector}:{type(exc).__name__}")
                    continue
                try:
                    page.wait_for_timeout(4000)
                except Exception:  # noqa: BLE001
                    pass
            if not hits:
                for _ in range(3):
                    try:
                        page.mouse.wheel(0, 1200)
                        page.wait_for_timeout(1000)
                    except Exception:  # noqa: BLE001
                        break
                    if hits:
                        break
            try:
                out["final_url"] = str(page.url)
                out["dom"] = page.evaluate(
                    "(()=>{const q=s=>document.querySelectorAll(s).length;"
                    "return {affordance:q('[data-e2e]'),comment:q('[class*=omment]'),"
                    "body:q('body *')};})()")
            except Exception:  # noqa: BLE001
                pass
            try:
                out["cookies"] = session.cookie_names()
            except Exception:  # noqa: BLE001
                out["cookies"] = []
            if hits:
                best = None
                for response in hits:
                    try:
                        text = response.text() or ""
                    except Exception:  # noqa: BLE001
                        continue
                    payload = _json_or_none(text)
                    if _tt_comments(payload) or (best is None):
                        best = {"status": int(getattr(response, "status", 0) or 0),
                                "text": text, "json": payload, "url": str(response.url)}
                    if _tt_comments(payload):
                        break
                if best:
                    out.update(best)
    except Exception as exc:  # noqa: BLE001 - browser problems are data
        out["error"] = f"{type(exc).__name__}: {exc}"[:200]
    out["seen"] = seen
    out["elapsed"] = _ms(started)
    out["ok"] = bool(out.get("status") == 200 and isinstance(out.get("json"), dict))
    return out


def tiktok_capture(video_url: str, *, timeout: float = 40.0,
                   proxy: str | None = None) -> dict[str, Any]:
    """Read a video's comments by letting the page sign its own ``/api/comment/list/``.

    Rung 1: ``capture_api`` with a read-only "open the comment panel" action.
    Rung 2: a real browser, a trusted click on the comment icon, plus a profile warm-up
    that sets ``ttwid``/``msToken`` before the (WAF-sensitive) video page is opened.

    ``via`` says which rung produced the rows; ``reason`` names the failure class
    (``signature_rejected(status_code=5)``, ``waf_challenge``, ``empty_body_unsigned``).
    """
    started = time.time()
    author, video_id = _tt_ids(video_url)
    attempts: list[dict[str, Any]] = []
    out: dict[str, Any] = {"ok": False, "via": None, "video_url": video_url,
                           "author": author, "video_id": video_id, "comments": [],
                           "total": None, "status": None, "bytes": 0, "attempts": attempts,
                           "reason": None, "ms": 0}
    if not video_id:
        out.update(reason="needs_video_url", ms=_ms(started),
                   needs=["形如 https://www.tiktok.com/@user/video/<id>"])
        return out

    first = _tt_capture_once(video_url, timeout=timeout, proxy=proxy,
                             action=TT_COMMENT_ACTION)
    attempts.append(_tt_attempt("capture_action", video_url, first))
    rows = _tt_comments(first.get("json"))
    if rows:
        return _tt_success(out, first, rows, "capture_action", started)

    second = _tt_trusted_click(video_url, timeout=timeout, proxy=proxy, author=author)
    attempts.append(_tt_attempt("capture_trusted_click", video_url, second))
    rows = _tt_comments(second.get("json"))
    if rows:
        return _tt_success(out, second, rows, "capture_trusted_click", started)

    last = second if second.get("status") else first
    failure = _tt_failure(last.get("json"), last.get("text") or "", last.get("status"))
    dom = second.get("dom") or {}
    if failure and failure.startswith("no_comments"):
        if not dom.get("body"):
            failure = "waf_challenge"
    out.update(status=last.get("status"), bytes=len(last.get("text") or ""),
               reason=failure or "no_comments", total=(last.get("json") or {}).get("total")
               if isinstance(last.get("json"), dict) else None,
               dom=dom, clicked=second.get("clicked"), ms=_ms(started))
    out["needs"] = ["评论面板需要真实点击; 若 body 为空则是 WAF 挑战",
                    "签名路径(X-Bogus/X-Gnarly)未在页面暴露给本模块, 不做自造"]
    return out


def _tt_attempt(name: str, url: str, result: dict[str, Any]) -> dict[str, Any]:
    payload = result.get("json")
    return {
        "name": name,
        "url": url,
        "ok": bool(result.get("ok")),
        "status": result.get("status"),
        "bytes": len(result.get("text") or ""),
        "error": result.get("error") or _tt_failure(payload, result.get("text") or "",
                                                    result.get("status")),
        "comments": len(_tt_comments(payload)),
        "status_code": (payload or {}).get("status_code") if isinstance(payload, dict) else None,
        "matches": (result.get("matches") or [])[:3],
        "final_url": result.get("final_url"),
        "seen": (result.get("seen") or [])[:4],
        "clicked": result.get("clicked"),
    }


def _tt_success(out: dict[str, Any], result: dict[str, Any], rows: list[dict[str, Any]],
                via: str, started: float) -> dict[str, Any]:
    payload = result.get("json") if isinstance(result.get("json"), dict) else {}
    out.update(ok=True, via=via, comments=rows, total=payload.get("total"),
               status=result.get("status"), bytes=len(result.get("text") or ""),
               reason=None, ms=_ms(started))
    return out


def tiktok_item(video_id: str, *, timeout: float = 30.0, proxy: str | None = None,
                author: str = "") -> dict[str, Any]:
    """Read one video's metadata from the item list the video page fetches itself.

    The video page normally fires ``/api/post/item_list/`` (its own signature, its own
    ``msToken``) and ``/api/related/item_list/``; the requested id is picked out of the
    payload when present, otherwise ``matched: False`` says the row is a neighbour rather
    than the video that was asked for.
    """
    started = time.time()
    vid = str(video_id or "").strip()
    attempts: list[dict[str, Any]] = []
    out: dict[str, Any] = {"ok": False, "via": None, "video_id": vid, "item": None,
                           "matched": False, "attempts": attempts, "reason": None, "ms": 0}
    if not re.fullmatch(r"\d{6,25}", vid):
        out.update(reason="needs_video_id", ms=_ms(started))
        return out
    pages: list[tuple[str, str]] = []
    if author:
        # The author's own profile fires /api/post/item_list/ reliably (measured: 200,
        # 16 items) — a video page is the flakier one (WAF challenge on a cold visit).
        pages.append(("profile_item_list", f"https://www.tiktok.com/@{author}"))
    pages.append(("video_item_list",
                  TT_VIDEO_URL.format(author=author or "tiktok", video_id=vid)))
    candidate: dict[str, Any] | None = None
    for name, page_url in pages:
        # scroll matters: the cold video page only fires related/item_list after the
        # related-videos rail is scrolled into view (measured: scroll=0 -> no match,
        # scroll=4 -> 200 with 15 itemList entries and real desc/author).
        result = _capture(page_url, TT_ITEM_PATTERN, timeout=timeout, proxy=proxy, scroll=4,
                          wait_ms=4000)
        payload = result.get("json") if isinstance(result.get("json"), dict) else {}
        items = payload.get("itemList") if isinstance(payload.get("itemList"), list) else []
        attempts.append(_tt_attempt(name, page_url, result))
        for item in items:
            if not isinstance(item, dict):
                continue
            if str(item.get("id") or "") == vid:
                out.update(ok=True, via=name, item=_tt_item_row(item), matched=True,
                           status=result.get("status"),
                           bytes=len(result.get("text") or ""), reason=None, ms=_ms(started))
                return out
            if candidate is None:
                candidate = item
        if candidate is not None:
            # A neighbour is not the answer: keep looking on the next page first.
            out.update(item=_tt_item_row(candidate), matched=False, status=result.get("status"),
                       bytes=len(result.get("text") or ""))
    if candidate is not None:
        out.update(ok=True, via="neighbour_item", reason=None, ms=_ms(started),
                   note="页面里没有该 id, 返回的是同页相邻视频 (matched=False)")
        return out
    # The oembed fallback needs a full URL; when the caller only gave an id, build the
    # canonical form TikTok accepts (the @user segment is optional for oembed).
    page_url = (f"https://www.tiktok.com/@{author}/video/{vid}" if author
                else f"https://www.tiktok.com/video/{vid}")
    oembed = _http(TT_OEMBED.format(url=urllib.parse.quote(page_url, safe="")),
                   timeout=timeout, proxy=proxy)
    attempts.append(_rung(TT_OEMBED.format(url=page_url), oembed, name="oembed",
                          extra={"degenerate": oembed.get("bytes", 0) < 700}))
    out.update(status=result.get("status"), reason=_tt_failure(payload, result.get("text") or "",
                                                               result.get("status")),
               ms=_ms(started))
    out["reason"] = out["reason"] or "item_not_in_page_payload"
    out["needs"] = ["item_list 只由页面自己发; 视频页偶发 WAF 挑战时换 session 重试"]
    return out


def _tt_item_row(item: dict[str, Any]) -> dict[str, Any]:
    stats = item.get("stats") if isinstance(item.get("stats"), dict) else {}
    stats = stats or (item.get("statsV2") if isinstance(item.get("statsV2"), dict) else {})
    author = item.get("author") if isinstance(item.get("author"), dict) else {}
    return {
        "id": str(item.get("id") or ""),
        "desc": str(item.get("desc") or "")[:4000],
        "author": str(author.get("uniqueId") or author.get("nickname") or ""),
        "created": item.get("createTime"),
        "metrics": {k: stats.get(k) for k in
                    ("diggCount", "commentCount", "shareCount", "playCount",
                     "collectCount") if stats.get(k) is not None},
        "url": TT_VIDEO_URL.format(author=author.get("uniqueId") or "",
                                   video_id=item.get("id") or ""),
    }


# ---------------------------------------------------------------------------
# C. X
# ---------------------------------------------------------------------------

def _x_rows(name: str, payload: Any) -> dict[str, Any]:
    """Normalise one rung's payload into ``{text, author, metrics, …}``."""
    row: dict[str, Any] = {"text": "", "author": "", "metrics": {}, "created": None,
                           "lang": None, "media": [], "note": None}
    if not isinstance(payload, dict):
        return row
    if name == "syndication":
        user = payload.get("user") if isinstance(payload.get("user"), dict) else {}
        row.update(text=str(payload.get("text") or ""),
                   author=str(user.get("screen_name") or ""),
                   created=payload.get("created_at"), lang=payload.get("lang"),
                   metrics={"likes": payload.get("favorite_count"),
                            "replies": payload.get("conversation_count"),
                            "quotes": payload.get("quote_count")})
        photos = payload.get("photos") if isinstance(payload.get("photos"), list) else []
        row["media"] = [str(p.get("url")) for p in photos if isinstance(p, dict) and p.get("url")]
        if payload.get("video"):
            row["media"].append("video")
        row["note"] = "syndication 文本是旧版 140 字窗口"
        return row
    if name == "fxtwitter":
        tweet = payload.get("tweet") if isinstance(payload.get("tweet"), dict) else {}
        author = tweet.get("author") if isinstance(tweet.get("author"), dict) else {}
        row.update(text=str(tweet.get("text") or ""),
                   author=str(author.get("screen_name") or ""),
                   created=tweet.get("created_at"), lang=tweet.get("lang"),
                   metrics={"likes": tweet.get("likes"), "replies": tweet.get("replies"),
                            "retweets": tweet.get("retweets"), "views": tweet.get("views")})
        media = tweet.get("media") if isinstance(tweet.get("media"), dict) else {}
        for key in ("photos", "videos"):
            for item in (media.get(key) or []):
                if isinstance(item, dict) and item.get("url"):
                    row["media"].append(str(item["url"]))
        return row
    if name == "vxtwitter":
        row.update(text=str(payload.get("text") or ""),
                   author=str(payload.get("user_screen_name") or ""),
                   created=payload.get("date"), lang=payload.get("lang"),
                   metrics={"likes": payload.get("likes"), "replies": payload.get("replies"),
                            "retweets": payload.get("retweets")})
        for key in ("mediaURLs", "qrtURL"):
            value = payload.get(key)
            if isinstance(value, list):
                row["media"].extend(str(v) for v in value[:4])
            elif isinstance(value, str) and value:
                row["media"].append(value)
        return row
    return row


def _x_bearer(tweet_id: str, *, timeout: float, proxy: str | None) -> dict[str, Any]:
    """The v2 rung. With no ``X_BEARER_TOKEN`` it reports the wall, it never invents one."""
    token = (os.environ.get(X_BEARER_ENV) or "").strip()
    url = X_V2.format(tweet_id=tweet_id)
    if not token:
        return {"ok": False, "status": None, "bytes": 0, "error": "needs_user_bearer",
                "reason": "needs_user_bearer", "how": X_BEARER_HOW, "url": url,
                "needs": [f"{X_BEARER_ENV}=<your app-only bearer>"]}
    result = _http(url, headers={"Authorization": f"Bearer {token}"}, timeout=timeout,
                   proxy=proxy)
    row = _rung(url, result, name="x_v2_bearer",
                extra={"v2": bool((result.get("json") or {}).get("data"))})
    row["how"] = None if result.get("ok") else "bearer rejected: 换一个 app-only token"
    return row


def x_read(tweet_id: str, *, timeout: float = 20.0, proxy: str | None = None,
           with_bearer: bool = True) -> dict[str, Any]:
    """Read one tweet: syndication → fxtwitter → vxtwitter, then the bearer rung.

    The three anonymous rungs are independent mirrors, so a 403 from one is not a verdict
    on the others; ``attempts`` keeps all three. ``bearer`` is reported separately and
    stays ``needs_user_bearer`` unless ``X_BEARER_TOKEN`` is set by the operator.
    """
    started = time.time()
    tid = str(tweet_id or "").strip()
    attempts: list[dict[str, Any]] = []
    out: dict[str, Any] = {"ok": False, "tweet_id": tid, "via": None, "text": "",
                           "author": "", "url": "", "metrics": {}, "media": [],
                           "created": None, "lang": None, "attempts": attempts,
                           "reason": None, "bearer": None, "ms": 0}
    # Twitter's earliest snowflake ids are short (status/20 is jack's first tweet);
    # only reject obviously non-numeric input.
    if not re.fullmatch(r"\d{1,25}", str(tid or "").strip()):
        out.update(reason="needs_tweet_id", ms=_ms(started))
        return out
    for name, template in X_RUNGS:
        url = template.format(tweet_id=tid)
        result = _http(url, accept="application/json, */*;q=0.5", timeout=timeout,
                       proxy=proxy)
        row = _x_rows(name, result.get("json"))
        attempts.append(_rung(url, result, name=name,
                              extra={"text": bool(row["text"]), "chars": len(row["text"]),
                                     "cloudflare": "just a moment" in (result.get("text") or "").lower()}))
        if row["text"]:
            out.update(ok=True, via=name, text=row["text"], author=row["author"],
                       url=f"https://x.com/i/status/{tid}", metrics=row["metrics"],
                       media=row["media"], created=row["created"], lang=row["lang"],
                       reason=None, note=row["note"], ms=_ms(started))
            break
    if with_bearer:
        bearer = _x_bearer(tid, timeout=timeout, proxy=proxy)
        out["bearer"] = bearer
        if not out["ok"] and bearer.get("v2"):
            data = (bearer.get("json") or {}).get("data") if "json" in bearer else None
            if isinstance(data, dict) and data.get("text"):
                out.update(ok=True, via="x_v2_bearer", text=str(data["text"]),
                           author="", url=f"https://x.com/i/status/{tid}", reason=None)
    if out["ok"]:
        out["ms"] = _ms(started)
        return out
    bearer = out.get("bearer") or {}
    out.update(ms=_ms(started))
    if bearer.get("reason") == "needs_user_bearer" or bearer.get("error") == "needs_user_bearer":
        out.update(reason="needs_user_bearer", how=X_BEARER_HOW,
                   needs=[f"{X_BEARER_ENV}=<app-only bearer>"])
        return out
    out.update(reason=attempts[-1]["error"] if attempts else "no_rung",
               needs=["三条零鉴权镜像全灭时, 只剩 X_BEARER_TOKEN 一条路"])
    return out


# ---------------------------------------------------------------------------
# capability report
# ---------------------------------------------------------------------------

def available() -> dict[str, Any]:
    """What each platform route needs right now, without spending a request."""
    browser: dict[str, Any] = {"ok": False}
    try:
        from .sign_replay import available as browser_available
        browser = browser_available()
    except Exception as exc:  # noqa: BLE001 - a missing stack is a fact
        browser = {"ok": False, "reason": f"{type(exc).__name__}: {exc}"[:160]}
    token = (os.environ.get(X_BEARER_ENV) or "").strip()
    return {
        "ok": True,
        "instagram": {
            "rung1": "rsshub:instagram/user",
            "instances": list(RSSHUB_INSTANCES),
            "instances_status": ("measured 2026-12-11 13:35 with the VPN up: 10 instances all "
                                 "down — ktachibana/rssforever/woodland 503, rsshub.app 403, "
                                 "liumingye 504, slarker/isrss timeout, pseudoyu/shab.fun/"
                                 "mubibai URLError. The route works when an instance is up "
                                 "(one run returned 87,926 B / 29 posts), so this is instance "
                                 "availability, not a code path."),
            "rung2": "graphql doc_id (seeded) — require_login",
            "doc_id_discovery": ("post page returns a 700 KB React shell with 0 /static/bundles/ "
                                 "matches, so bundle scanning finds nothing; app api "
                                 "/api/v1/media/<id>/info/ answers 401 require_login:true "
                                 "(measured both i.instagram.com and www.instagram.com)"),
            "doc_id_seeded": len(IG_KNOWN_DOC_IDS),
            "comments": "needs_session",
            "verdict": ("匿名只剩 RSSHub 一条路，且要等实例恢复。embed 页不含帖子内容 "
                        "（'cristiano' 0 命中、'edge_media_to_caption' 0 命中，623 KB 全是 "
                        "React 模块清单）；app api 与 __a=1 均 401/404。要稳定读 IG 请自建 "
                        "RSSHub 实例或提供会话。"),
        },
        "tiktok": {
            "route": "capture_api 截页面自签的 /api/comment/list/",
            "signer_exposed": False,
            "note": "X-Bogus/X-Gnarly 由 webmssdk 生成, 页面未把 signer 挂到 window",
            "oembed": "542 B iframe 壳, 无正文",
        },
        "x": {
            "anonymous_rungs": [name for name, _ in X_RUNGS],
            "bearer_env": X_BEARER_ENV,
            "bearer_present": bool(token),
            "bearer_how": X_BEARER_HOW,
        },
        "browser": {"ok": bool(browser.get("ok")), "engine": browser.get("engine"),
                    "chromium": browser.get("chromium"), "reason": browser.get("reason")},
    }
