"""Route a URL to the adapters that can read it, in two lanes.

The 265 `research_*.py` adapters are useless to a caller that does not already know which one
to run. `read` used to walk only the generic ladder, so a zhihu question page came back with
comments even though an answer-corpus adapter existed.

Round 7 built a single-lane router and then removed the comment adapters because routing to
one yields ``comments_only`` -- which quietly put those adapters back out of reach. Comments
are data too (they are the corpus any 舆情 analysis runs on), so routing is split:

* BODY lane    -- adapters that return the page's own text (verified list, not a heuristic).
* COMMENT lane -- adapters that return comment trees, replies, danmaku or notes.

`read` runs the body lane first, then the comment lane, and reports what each returned.
Platforms with no adapter at all fall through to the generic ladder unchanged.
"""
from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlsplit

#: platform bucket -> adapters returning the page's OWN text, best first.
BODY_READERS: dict[str, tuple[str, ...]] = {
    # --- routed by the reachability sweep (adapters that existed but had no route) ---
    # Order matters: the stealth-browser reader works (the document answers 403 but the page
    # still hydrates, and answers come out of .RichText), while the api/v4 corpus adapter
    # returns PLATFORM_BLOCKED. Best-first, so the working one leads.
    # v.douyin.com short links 302 to iesdouyin.com/share/video/<id>; without this key the
    # short-link read returns NO_DATA even though the redirect resolves fine.
    "iesdouyin.com": ('douyin_video',),
    "zhihu.com": ('zhihu_question', 'zhihu_question_answer_corpus'),
    "dianping.com": ('dianping_rank',),
    "tumblr.com": ('tumblr_post',),
    "bluesky.app": ('bluesky_public',),
    "rsshub.app": ('rsshub_feed',),
    # Arctic Shift /api/posts/ids returns title + selftext for a post id. This is the only
    # anonymous route that yields a reddit post's own text: reddit.com/*.json is 403 without
    # OAuth, old.reddit.com serves a 340 KB "Welcome to Reddit" login shell, and every other
    # reddit adapter in this collection reads comments.
    "reddit.com": ("reddit_post_body",),
    # GitHub and V2EX expose anonymous JSON APIs; both sit in the body lane because what they
    # return is content (repo metadata + README, topic body), not comments.
    # YouTube: subtitle/transcript via yt-dlp (cookie-aware) or Invidious mirrors.
    # Note: in the current environment every path is gated (see
    # references/youtube-subtitle-diagnosis.md); the rung stays registered so a cookie file
    # or a future yt-dlp fix takes effect without a code change.
    "youtube.com": ("youtube_subtitle",),
    "youtu.be": ("youtube_subtitle",),
    "github.com": ("github",),
    # Xueqiu: quote/search/hot_stocks via the anonymous xq_a_token bootstrap.
    "xueqiu.com": ("xueqiu",),
    "v2ex.com": ("v2ex",),
    "redd.it": ("reddit_post_body",),
    # zhuanlan is a distinct host whose article body comes from the generic extractor;
    # listing it empty keeps the parent-domain walk from claiming a wrong adapter.

    "bilibili": ("bilibili_article", "bilibili_article_media", "bilibili_article_wbi_tree"),
    "firecrawl": ("firecrawl",),
    "generic": ("generic_article",),
    "nodriver": ("nodriver",),
    "rsshub": ("rsshub_feed",),
    "tumblr": ("tumblr_post",),
    "wechat": ("wechat_mp_article",),
    "xhs": ("xhs_ssr_note", "xhs_ssr_state"),
    "zhihu": ("zhihu_question_answer_corpus",),
}

#: platform bucket -> adapters returning comment trees / replies / danmaku.
COMMENT_READERS: dict[str, tuple[str, ...]] = {
    # --- routed by the reachability sweep (adapters that existed but had no route) ---
    "tiktok.com": ('tiktok_comments',),
    "youtube.com": ('youtube_comments_api',),
    "smzdm.com": ('smzdm_comments',),
    # Exact host first: mp.weixin.qq.com would otherwise match the "qq" bucket below
    # through the parent-domain walk and return QQ-channel adapters for a WeChat page.
    "mp.weixin.qq.com": ("wechat_mp_comments", "wechat_comment_token_variants"),
    "authorized": ("authorized_browser",),
    "baidu": ("baidu_map_comments",),
    "bilibili": ("bilibili_bas_package", "bilibili_danmaku_xml"),
    "bluesky": ("bluesky_public",),
    "dianping": ("dianping_rank",),
    "douyin": ("douyin_browser_api", "douyin_comments", "douyin_complete_reply_tree", "douyin_video"),
    "facebook": ("facebook_adlicio", "facebook_comment_plugin_boundary", "facebook_mobile_replies", "facebook_permalink_comments"),
    "instagram": ("instagram_anon_comments", "instagram_igwatcher_replies", "instagram_public_graphql"),
    "kuaishou": ("kuaishou_amagi_comments", "kuaishou_dom_comments", "kuaishou_h5_photo", "kuaishou_sub_gate"),
    "official": ("official_api",),
    "qq": ("qq_channel_comments", "qq_channel_replies"),
    "reddit": ("reddit_archive", "reddit_arctic_window", "reddit_gql", "reddit_light", "reddit_redlib"),
    # A short link is an ordinary post; it had no comment lane at all, which is why
    # redd.it/17e3dmj returned comments_only from the body adapter and nothing else.
    "redd.it": ('reddit_light', 'reddit_redlib', 'reddit_archive', 'reddit_arctic_window', 'reddit_gql'),
    "old.reddit.com": ('reddit_light', 'reddit_redlib', 'reddit_archive', 'reddit_arctic_window', 'reddit_gql'),
    "session": ("session_fetch",),
    "smzdm": ("smzdm_comments",),
    "tiktok": ("tiktok_comments",),
    "tumblr": ("tumblr_bare_embed_boundary", "tumblr_canonical_notes"),
    "wechat": ("wechat_comment_token_variants", "wechat_mp_comments"),
    "xhs": ("xhs_api", "xhs_browser", "xhs_comment_boundary", "xhs_comments_guest", "xhs_dom_full", "xhs_rednote_comments"),
    "youtube": ("youtube_comments_api",),
    "zhihu": ("zhihu_answer_comments", "zhihu_article_comments", "zhihu_question_hot_comments"),
}

#: Path-scoped overrides: one host can serve several URL shapes with different adapters.
PATH_BODY: tuple[tuple[str, tuple[str, ...]], ...] = (
    # The stealth-browser reader leads: the api/v4 corpus adapter returns PLATFORM_BLOCKED,
    # while research_zhihu_question reads .RichText out of the hydrated DOM (measured: 4 items,
    # ok=True, despite the document request answering 403).
    (r"^https?://(?:www\.)?zhihu\.com/question/\d+", ("zhihu_question", "zhihu_question_answer_corpus")),
    (r"^https?://(?:www\.)?bilibili\.com/(?:video|read)/",
     ("bilibili_article_media", "bilibili_article")),
    (r"^https?://(?:www\.)?xiaohongshu\.com/explore/", ("xhs_ssr_note", "xhs_ssr_state")),
    (r"^https?://mp\.weixin\.qq\.com/", ("wechat_mp_article",)),
)

PATH_COMMENT: tuple[tuple[str, tuple[str, ...]], ...] = (
    (r"^https?://(?:www\.)?zhihu\.com/question/\d+",
     ("zhihu_question_hot_comments", "zhihu_answer_comments")),
    (r"^https?://zhuanlan\.zhihu\.com/p/\d+", ("zhihu_article_comments",)),
    (r"^https?://(?:www\.)?reddit\.com/r/[^/]+/comments/",
     ("reddit_light", "reddit_redlib", "reddit_arctic_window")),
    (r"^https?://(?:www\.)?bilibili\.com/", ("bilibili_danmaku_xml",)),
    (r"^https?://(?:www\.)?douyin\.com/", ("douyin_comments", "douyin_complete_reply_tree")),
    (r"^https?://(?:www\.)?kuaishou\.com/", ("kuaishou_dom_comments",)),
    (r"^https?://(?:www\.)?tiktok\.com/", ("tiktok_comments",)),
    (r"^https?://(?:www\.)?instagram\.com/", ("instagram_anon_comments",)),
    (r"^https?://(?:www\.)?facebook\.com/", ("facebook_permalink_comments",)),
)


def _runnable(names: list[str]) -> list[str]:
    """Keep names that have a scripts/research_<name>.py behind them.

    The first router guessed names from memory and produced "weibo_comments", which does not
    exist; script existence is the honest test, because that is what actually gets executed.
    """
    scripts = Path(__file__).resolve().parent.parent / "scripts"
    return [n for n in names if (scripts / f"research_{n}.py").is_file()]


def _host(url: str) -> str:
    try:
        return (urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""


def _match(url: str, path_rules, host_rules: dict[str, tuple[str, ...]]) -> list[str]:
    for pattern, names in path_rules:
        if re.search(pattern, url, re.I):
            return _runnable([n for n in names if n])
    host = _host(url)
    if not host:
        return []
    for candidate in [host] + host.split(".")[1:]:
        names = host_rules.get(candidate)
        if names:
            return _runnable([n for n in names if n])
    for suffix, names in host_rules.items():
        if host.endswith("." + suffix):
            return _runnable([n for n in names if n])
    return []


def body_adapters(url: str) -> list[str]:
    """Adapters that can return the page's own text for this URL."""
    return _match(url, PATH_BODY, BODY_READERS)


def comment_adapters(url: str) -> list[str]:
    """Adapters that can return comment trees for this URL."""
    return _match(url, PATH_COMMENT, COMMENT_READERS)


def adapters_for(url: str) -> list[str]:
    """Body lane, then comment lane, then identifier adapters.

    The identifier lane matters for platforms whose readers take --handle/--post-id instead of
    --url (x.com is the main one): without it those platforms reported "no adapter" even though
    id_adapters_for() could name one.
    """
    names = body_adapters(url) + comment_adapters(url)
    for adapter, _args in id_adapters_for(url):
        if adapter not in names:
            names.append(adapter)
    return names


#: Adapters that accept any URL. Used only when the platform lanes return nothing: these are
#: the same rungs the generic ladder already walks, exposed so the caller can see them in
#: router_adapters instead of having them happen invisibly.
GENERIC_BODY_FALLBACK: tuple[str, ...] = (
    "scrapling",          # stealth/Cloudflare tier, takes --url
    "feedgrab",           # normaliser, takes --url
    "wayback",            # archived snapshot, takes --url
)

#: URL -> adapter-argument extractors for adapters that need one identifier instead of --url.
#: Each returns (adapter_name, {arg: value}) or None.
#: x.com paths that are navigation, not accounts. Without this, x.com/explore captured
#: --handle explore and dispatched a profile adapter against a navigation page.
RESERVED_X_PATHS: frozenset[str] = frozenset({
    "explore", "home", "search", "settings", "i", "messages", "notifications", "compose",
    "login", "logout", "signup", "tos", "privacy", "about", "download", "jobs", "help",
    "intent", "share", "hashtag", "topics", "who_to_follow", "account", "boats", "premium",
    "verified", "lists", "bookmarks", "communities", "grok",
})

_URL_ID_RULES: tuple[tuple[str, str, str], ...] = (
    # --- id rules, second batch: reader verbs that name their identifier differently ---
    (r"^https?://(?:www\.)?douban\.com/group/topic/(\d+)", "douban_group_topic", "--topic-url@full"),
    (r"^https?://(?:www\.)?instagram\.com/(?:p|reel)/([A-Za-z0-9_-]{5,})", "instagram_toolzer_union", "--shortcode"),
    (r"^https?://(?:www|v)\.douyin\.com/video/(\d+)", "douyin_abogus", "--video"),
    # --- id rules added by the reachability sweep ---
    (r"^https?://(?:www\.)?iesdouyin\.com/share/video/(\d+)", "douyin_reply_tree_sfkj", "--video-id"),
    (r"^https?://(?:www\.)?bilibili\.com/video/(BV[A-Za-z0-9]{10,})", "bilibili_danmaku_segments", "--bvid"),
    (r"^https?://(?:www\.)?bilibili\.com/video/av(\d+)", "bilibili_wbi_typed_comments", "--aid"),
    (r"^https?://(?:www\.)?bilibili\.com/dynamic/(\d+)", "bilibili_dynamic_route_probe", "--dynamic-id"),
    (r"^https?://(?:www\.)?douyin\.com/video/(\d+)", "douyin_reply_tree_sfkj", "--video-id"),
    (r"^https?://(?:www\.)?youtube\.com/watch\?(?:.*&)?v=([A-Za-z0-9_-]{11})", "youtube_invidious_tree", "--video-id"),
    (r"^https?://youtu\.be/([A-Za-z0-9_-]{11})", "youtube_invidious_tree", "--video-id"),
    (r"^https?://nitter\.[^/]+/([A-Za-z0-9_]{1,15})/?$", "nitter_public", "--handle"),
    (r"^https?://(?:www\.)?mafengwo\.cn/poi/(\d+)", "mafengwo_wxapp_closure_1775", "--poi-id"),
    # (regex with one capture group, adapter, argument name)
    # A tweet permalink carries the id after /status/; match it before the bare-handle rule,
    # which would otherwise not match at all (the path has extra segments).
    (r"^https?://(?:www\.)?x\.com/[^/]+/status/(\d{6,})", "x_xcrap", "--url"),
    (r"^https?://(?:www\.)?twitter\.com/[^/]+/status/(\d{6,})", "x_xcrap", "--url"),
    (r"^https?://(?:www\.)?x\.com/i/web/status/(\d{6,})", "x_xcrap", "--url"),
    (r"^https?://(?:www\.)?x\.com/([A-Za-z0-9_]{1,15})/?$", "x_xcrap", "--handle"),
    (r"^https?://(?:www\.)?twitter\.com/([A-Za-z0-9_]{1,15})/?$", "x_xcrap", "--handle"),
    (r"^https?://(?:www\.)?weibo\.com/\d+/([A-Za-z0-9]{6,})(?:\?|$)",
     "weibo_pc_search", "--post-id"),
    (r"^https?://(?:www\.)?amap\.com/.*?poiid?[=/]([A-Za-z0-9]+)", "amap_review_gate", "--poi-id"),
    (r"^https?://(?:www\.)?mafengwo\.cn/poi/(\d+)", "mafengwo_poi_comments", "--poi-id"),
    (r"^https?://(?:www\.)?ctrip\.com/.*?/(\d+)\.html", "ctrip_comments", "--poi-id"),
)


def id_adapters_for(url: str) -> list[tuple[str, dict[str, str]]]:
    """Adapters that need one identifier, plus the value parsed out of the URL."""
    import re as _re
    out: list[tuple[str, dict[str, str]]] = []
    for pattern, adapter, argument in _URL_ID_RULES:
        match = _re.search(pattern, url, _re.I)
        if not match:
            continue
        # "--arg@full" means the adapter wants the whole URL (douban_group_topic
        # --topic-url), while a bare "--arg" means it wants just the captured id
        # (--handle, --post-id, --video-id).
        wants_full = argument.endswith("@full")
        flag = argument[:-5] if wants_full else argument
        value = url if wants_full else match.group(1)
        if not value:
            continue
        if flag == "--handle" and value.lower() in RESERVED_X_PATHS:
            continue
        scripts = Path(__file__).resolve().parent.parent / "scripts"
        if (scripts / f"research_{adapter}.py").is_file():
            out.append((adapter, {flag: value}))
    return out
