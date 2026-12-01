"""Anonymous, one-command routing: URL in, bounded public comments out.

This module is the "just paste the link" layer.  It contains **no** credential
path: every route here is anonymous public reading.  The user supplies a URL;
the router decides which adapter(s) to call and extracts whatever id the adapter
needs from that URL, so no numeric parameter has to be typed by hand.

Several platforms have more than one anonymous window (Relay + widget, hotflow +
buildComments, Arctic + Redlib, ...).  ``get`` runs the whole chain and unions
the results by comment id, which is how the anonymous coverage gets as deep as
the platform allows.
"""
from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass, field
from typing import Callable


@dataclass(frozen=True)
class Route:
    channel: str
    build: Callable[[str], list[str]]
    note: str = ""
    # (flag, value) pairs applied only when the script's --help declares the flag.
    # This lets ``get`` bound a script whose own default is aggressive without
    # hard-coding per-script knowledge here.
    extra: tuple[tuple[str, str], ...] = ()
    # Used instead of ``extra`` when the caller asks for depth (``get --deep``).
    # Paging caps live here because they, not the platform, decide the ceiling:
    # weibo returned 118 comments at ajax-pages=5 and 418 at 60 on the same post.
    deep_extra: tuple[tuple[str, str], ...] = ()


def _path(url: str) -> str:
    return urllib.parse.urlsplit(url).path


def _query(url: str) -> dict[str, str]:
    return {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).items()}


def _first(patterns: tuple[str, ...], text: str) -> str:
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(1)
    return ""


# --------------------------------------------------------------------------- id extractors

_WEIBO_B62 = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _weibo_bid_to_mid(bid: str) -> str:
    """Decode a standard Weibo PC base62 bid (e.g. 'Oz8aB1cDe') into a numeric mid."""
    if not bid or not all(ch in _WEIBO_B62 for ch in bid):
        return ""
    chunks: list[str] = []
    idx = len(bid)
    while idx > 0:
        start = max(0, idx - 4)
        part = bid[start:idx]
        num = 0
        for ch in part:
            num = num * 62 + _WEIBO_B62.index(ch)
        chunks.append(str(num).zfill(7) if start > 0 else str(num))
        idx = start
    mid = "".join(reversed(chunks))
    return mid if mid.isdigit() and len(mid) >= 10 else ""


def weibo_mid(url: str) -> str:
    path = _path(url).rstrip("/")
    mid = _first((r"/detail/(\d+)", r"/status/(\d+)", r"/(\d{16})$", r"/(\d{10,})$"), path)
    if mid:
        return mid
    q = _query(url)
    if q.get("mid") or q.get("id"):
        return q.get("mid", "") or q.get("id", "")
    bid_match = re.fullmatch(r"/\d+/([0-9A-Za-z]{8,10})", path)
    if bid_match:
        return _weibo_bid_to_mid(bid_match.group(1))
    return ""


def bilibili_bvid(url: str) -> str:
    return _first((r"(BV[0-9A-Za-z]{10})", r"(av\d+)", r"/video/(\d+)"), url)


def xhs_note_id(url: str) -> str:
    return _first((r"/explore/([0-9a-f]{24})", r"/discovery/item/([0-9a-f]{24})",
                   r"/note/([0-9a-f]{24})", r"noteId=([0-9a-f]{24})"), url)


def wechat_channels_id(url: str) -> str:
    return _first((r"[?&]id=([A-Za-z0-9_-]+)", r"/sph/([A-Za-z0-9_-]+)",
                   r"/feed/([A-Za-z0-9_-]+)"), url)


def ctrip_resource_id(url: str) -> str:
    return _first((r"/you/youDetail/(\d+)", r"/(\d{5,})(?:\.html)?", r"resourceId=(\d+)"), url)


def mafengwo_poi_id(url: str) -> str:
    return _first((r"/poi/(\d+)", r"/travel/hotel/(\d+)", r"poiId=(\d+)"), url)


def qq_channel_post(url: str) -> str:
    return _first((r"/post/([A-Za-z0-9_-]+)", r"feedId=([A-Za-z0-9_-]+)"), url)


def smzdm_id(url: str) -> str:
    return _first((r"/p(\d+)", r"/article/(\d+)"), url)


def douyin_id(url: str) -> str:
    return _first((r"/video/(\d+)", r"modal_id=(\d+)"), url)


def tiktok_id(url: str) -> str:
    return _first((r"/video/(\d+)",), url)


def reddit_post_id(url: str) -> str:
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    if host.endswith("redd.it"):
        return _first((r"^/([a-z0-9]+)",), _path(url))
    return _first((r"/comments/([a-z0-9]+)", r"/s/([a-z0-9]+)"), url)


def youtube_id(url: str) -> str:
    return _first((r"[?&]v=([\w-]{11})", r"youtu\.be/([\w-]{11})",
                   r"/(?:shorts|live|embed|v)/([\w-]{11})"), url)


def _x_path(url: str) -> str:
    return _path(url if "://" in url else "https://" + url)


def x_home_timeline(url: str) -> bool:
    return _x_path(url).rstrip("/").lower() == "/home"


def x_following_user(url: str) -> str:
    """Return the handle for ``/<user>/following``, which is public, unlike /home."""
    match = re.fullmatch(r"/([A-Za-z0-9_]{1,15})/following/?", _x_path(url))
    return match.group(1) if match else ""


_X_HOSTS = frozenset({
    "x.com", "www.x.com", "mobile.x.com", "m.x.com",
    "twitter.com", "www.twitter.com", "mobile.twitter.com", "m.twitter.com",
})


def x_list_id(url: str) -> str:
    """Return the id for ``/i/lists/<id>``; a public list needs no login."""
    parsed = urllib.parse.urlsplit(url if "://" in url else "https://" + url)
    if (parsed.hostname or "").lower() not in _X_HOSTS:
        return ""
    match = re.fullmatch(r"/i/lists/(\d{3,25})/?", parsed.path or "")
    return match.group(1) if match else ""


def x_post_id(url: str) -> str:
    # A URL nested in a query or fragment does not identify the page itself.
    match = re.fullmatch(r"/(?:[A-Za-z0-9_]{1,15}/statuses|[A-Za-z0-9_]{1,15}/status|i/web/status)"
                         r"/([0-9]+)(?:/(?:photo|video)/[0-9]+)?/?", _x_path(url))
    return match.group(1) if match else ""


def instagram_shortcode(url: str) -> str:
    return _first((r"/(?:p|reel|tv)/([\w-]+)",), url)


def zhihu_id(url: str) -> str:
    return _first((r"/question/(\d+)", r"/answer/(\d+)", r"/p/(\d+)"), url)


def douban_topic_id(url: str) -> str:
    return _first((r"/group/topic/(\d+)", r"/topic/(\d+)"), url)


def tieba_id(url: str) -> str:
    return _first((r"/p/(\d+)",), url)


def kuaishou_id(url: str) -> str:
    return _first((r"/short-video/([\w-]+)", r"/video/([\w-]+)"), url)


def tumblr_post(url: str) -> str:
    return url


# --------------------------------------------------------------------------- route chains

def _url_args(url: str) -> list[str]:
    return ["--url", url]


def _first_arg(flag: str, value: str) -> Callable[[str], list[str]]:
    return lambda _u: ([flag, value] if value else [])


PLATFORM_ROUTES: dict[str, list[Route]] = {
    "bilibili": [
        Route("bilibili", lambda u: ["--input", u], "public comment API (auto WBI fallback on -352/-412) + video metadata",
              extra=(("--pages", "3"), ("--limit", "20")),
              deep_extra=(("--pages", "10"), ("--limit", "49"), ("--expand-replies", ""))),
    ],
    "weibo": [
        # The light route pages the PC endpoint directly and is both faster and
        # deeper than the heavyweight adapter; the latter stays as a fallback.
        Route("weibo_light", lambda u: (["--post", weibo_mid(u)] if weibo_mid(u) else []),
              "direct buildComments paging, both orders merged, plus second-level replies",
              extra=(("--pages", "40"), ("--flow", "both"), ("--include-replies", ""),
                     ("--max-reply-roots", "10"), ("--reply-pages", "2"),
                     ("--empty-retries", "2")),
              deep_extra=(("--pages", "250"), ("--flow", "both"), ("--include-replies", ""),
                          ("--max-reply-roots", "40"), ("--reply-pages", "4"))),
        Route("weibo", lambda u: (["--post", weibo_mid(u)] if weibo_mid(u) else []),
              "mobile hotflow + PC AJAX dual order (fallback: richer reply expansion)",
              extra=(("--ajax-pages", "40"), ("--pages", "3"), ("--legacy-pages", "0"),
                     ("--visitor", "off"), ("--flow", "both"), ("--retries", "2")),
              deep_extra=(("--ajax-pages", "200"), ("--pages", "5"), ("--legacy-pages", "2"),
                          ("--visitor", "auto"), ("--flow", "both"), ("--retries", "4"))),
    ],
    "instagram": [
        Route("instagram_anon", _url_args, "logged-out Relay cursor, deepest public root window",
              extra=(("--max-pages", "40"),), deep_extra=(("--max-pages", "150"),)),
        Route("instagram_igwatcher_replies", _url_args, "public widget child replies (small budget; deeper runs need `run` with more time)",
              extra=(("--pages", "5"), ("--max-reply-roots", "15"), ("--reply-pages", "3"),
                     ("--send", "")),
              deep_extra=(("--pages", "10"), ("--max-reply-roots", "40"), ("--reply-pages", "6"),
                          ("--send", ""))),
    ],
    "facebook": [
        Route("facebook_permalink_comments", _url_args,
              "Page post permalink in a real browser: inline thread renders for "
              "logged-out visitors even though the Comments plugin is retired"),

        # This viewer endpoint returns at most ~50 comments; asking for more yields
        # zero, so the cap is the endpoint's, not a budget choice.
        Route("facebook_adlicio", _url_args, "public viewer comment sample (endpoint caps at ~50)"),
        Route("facebook_mobile", _url_args, "mobile web rendered roots and visible replies",
              extra=(("--scrolls", "4"), ("--expand-passes", "2")),
              deep_extra=(("--scrolls", "10"), ("--expand-passes", "4"))),
    ],
    "reddit": [
        Route("reddit_light", _url_args, "fast Arctic Shift + PullPush archive merge",
              extra=(("--pages", "1"), ("--timeout", "12")), deep_extra=(("--pages", "10"), ("--timeout", "20"))),
        Route("reddit_arctic_window", _url_args, "Arctic Shift wide window (slower, deeper)",
              extra=(("--pages", "2"), ("--timeout", "12")), deep_extra=(("--pages", "20"),)),
        Route("reddit_redlib", _url_args, "Redlib public mirror cross-check",
              extra=(("--timeout", "8"), ("--max-instances", "2"), ("--budget", "12")),
              deep_extra=(("--timeout", "15"), ("--max-instances", "4"), ("--budget", "35"))),
    ],
    "x": [
        Route("x", lambda u: (["--mode", "conversation", "--post-id", x_post_id(u)]
                              if x_post_id(u) else []),
              "FxTwitter public v2 conversation",
              extra=(("--pages", "3"),), deep_extra=(("--pages", "12"),)),
        Route("nitter", lambda u: (["--mode", "status", "--status-url", u]
                                   if x_post_id(u) else []),
              "public Nitter mirror status page",
              extra=(("--pages", "2"),), deep_extra=(("--pages", "6"),)),
        Route("feedgrab", _url_args,
              "feedgrab CLI fallback: FxTwitter/Syndication tiers with 7 interaction metrics; also covers 20+ platforms we lack"),
    ],
    "x_list": [
        Route("x_list_public",
              lambda u: (["--list", x_list_id(u)] if x_list_id(u) else []),
              "public X List timeline: readable by anyone, unlike the "
              "account-scoped /home; ~100 recent tweets per list"),
    ],
    "x_following": [
        Route("x_following_public",
              lambda u: (["--target", x_following_user(u)] if x_following_user(u) else []),
              "public follow graph via a Nitter mirror; 10 following pages + bounded timeline expansion for 45s budget, deeper with --deep",
              extra=(("--following-pages", "10"), ("--expand-timelines", "5"),
                     ("--posts-per-account", "3")),
              deep_extra=(("--following-pages", "40"), ("--expand-timelines", "40"),
                          ("--posts-per-account", "5"))),  # 22 pages covers @sama (1,034)
    ],
    "youtube": [
        Route("youtube_innertube", _url_args,
              "anonymous watch-page Innertube continuations; bounded default for 45s budget, deeper with --deep",
              extra=(("--pages", "4"), ("--max-comments", "200")),
              deep_extra=(("--pages", "80"), ("--max-comments", "8000"))),
        Route("youtube", _url_args, "yt-dlp fallback",
              extra=(("--comment-limit", "40"),), deep_extra=(("--comment-limit", "500"),)),
    ],
    "zhihu": [
        Route("zhihu_question_corpus", _url_args, "question -> answers -> public comments (with SSR hot fallback)",
              extra=(("--max-answers", "2"), ("--max-root-pages", "2"),
                     ("--max-child-roots", "5"), ("--max-child-pages", "1")),
              deep_extra=(("--max-answers", "6"), ("--max-root-pages", "10"),
                          ("--max-child-roots", "20"), ("--max-child-pages", "3"))),
        Route("zhihu_answer_comments", _url_args, "public Tardis-shaped answer comment endpoint"),
    ],
    "douyin": [
        Route("douyin_comments", _url_args, "ephemeral same-origin public comment API",
              extra=(("--pages", "3"),)),
    ],
    "kuaishou": [
        Route("kuaishou_amagi", _url_args,
              "anonymous H5 signed comments; --number is a row budget the adapter "
              "allows up to 500, so 3 was leaving 99% of it unused",
              extra=(("--number", "60"),), deep_extra=(("--number", "300"),)),
        Route("kuaishou_dom_comments", _url_args, "public DOM comment sample"),
    ],
    "tumblr": [
        Route("tumblr_thread", lambda u: ["--post", u],
              "anonymous replies endpoint with parent ids", extra=(("--pages", "3"),)),
        Route("tumblr", _url_args, "first-party RSS/SSR fallback"),
    ],
    "xiaohongshu": [
        Route("xhs_ssr_note", _url_args,
              "server-rendered note state: body + counts with no token/cookie/signature; comment CONTENT is not in it"),

        Route("xhs_dom", _url_args, "ephemeral browser DOM read with xsec_token",
              extra=(("--scroll-steps", "4"), ("--wait-ms", "8000")),
              deep_extra=(("--scroll-steps", "10"), ("--wait-ms", "8000"),
                          ("--try-expand", ""))),
        Route("xhs_rednote", _url_args, "guest session against webapi.rednote.com",
              extra=(("--root-pages", "3"), ("--sub-pages", "2"))),
    ],
    "wechat_mp": [
        Route("wechat_mp_article", _url_args, "public article body via js_content"),
        Route("wechat_mp_comments", _url_args,
              "article comments via /mp/appmsg_comment; requires a wap_sid2 "
              "session, otherwise exits NEED_AUTH (experimental params)"),
    ],
    "wechat_channels": [
        Route("wechat_channels", lambda u: (["--target", wechat_channels_id(u)]
                                            if wechat_channels_id(u) else []),
              "anonymous preview feed: metadata, description, counts"),
    ],
    "tieba": [
        Route("tieba", lambda u: (["--action", "thread", "--input", tieba_id(u)] if tieba_id(u) else []),
              "aiotieba public routes with has_more paging", extra=(("--pages", "3"),)),
    ],
    "douban": [
        Route("douban_rexxar",
              lambda u: (["--topic", douban_topic_id(u)] if douban_topic_id(u) else []),
              "anonymous rexxar comment tree"),
        Route("douban_group_topic", lambda u: ["--topic-url", u],
              "public topic body and visible replies"),
    ],
    "qq_channel": [
        Route("qq_channel_comments", _url_args, "guest service_type=1 comment list"),
    ],
    "smzdm": [
        Route("smzdm_comments", _url_args, "public ajax_comment_list root cursor",
              extra=(("--max-pages", "3"),), deep_extra=(("--max-pages", "20"),)),
    ],
    "ctrip": [
        Route("ctrip_comments",
              lambda u: (["--resource-id", ctrip_resource_id(u)] if ctrip_resource_id(u) else []),
              "public SOA2 getCommentCollapseList", extra=(("--pages", "3"),)),
    ],
    "mafengwo": [
        Route("mafengwo_poi_comments",
              lambda u: (["--poi-id", mafengwo_poi_id(u)] if mafengwo_poi_id(u) else []),
              "wxapp public tag windows", extra=(("--pages", "3"),)),
    ],
    "tiktok": [
        Route("tiktok", _url_args, "mirror-first anonymous comment windows",
              extra=(("--pages", "3"),)),
    ],
    "generic": [
        Route("generic_article", _url_args,
              "trafilatura or stdlib HTML extraction (+ Jina/browser fallback) for any page no platform rule claims"),
    ],
    "generic_article": [
        Route("generic_article", _url_args,
              "trafilatura or stdlib HTML extraction (+ Jina/browser fallback) for any page no platform rule claims"),
    ],
    "bluesky": [
        Route("bluesky_public", _url_args,
              "public AppView thread: root plus nested replies with counters"),
    ],
    "dianping": [
        Route("dianping_rank", _url_args, "anonymous SSR musteat/mustplay/muststay ranklist"),
    ],
    "xianyu": [
        Route("xianyu_item_mtop", _url_args, "anonymous MTOP public item details"),
    ],
    "amap": [
        Route("amap_review_gate", _url_args, "public Amap POI review boundary check"),
    ],
    "jd": [
        Route("jd_comment_gate", _url_args, "public JD comment boundary check"),
    ],
    "taobao": [
        Route("taobao_comment_boundary", _url_args, "anonymous Taobao login-wall boundary check"),
    ],
}


def xhs_link_problem(url: str) -> str:
    """Explain why an XHS note URL cannot resolve, before spending a browser run.

    Xiaohongshu answers a missing/incorrect ``xsec_token``, a dropped
    ``xsec_source`` and a deleted note with the *same* ``/404/sec_...`` page, so
    without this check "no comments" is indistinguishable from "wrong link".
    Short ``xhslink`` links redirect to a tokenised URL and are left alone.
    """
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    if not (host == "xiaohongshu.com" or host.endswith(".xiaohongshu.com")):
        return ""
    if not re.search(r"/(?:explore|discovery/item|note)/", _path(url)):
        return "NOT_A_NOTE_URL"
    query = _query(url)
    if not query.get("xsec_token"):
        return "MISSING_XSEC_TOKEN"
    if not query.get("xsec_source"):
        return "MISSING_XSEC_SOURCE"
    return ""


def chain_for(platform: str) -> list[Route]:
    return PLATFORM_ROUTES.get(platform, [])
