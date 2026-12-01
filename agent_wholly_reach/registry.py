"""Unified channel registry: anonymous channels + 2.0 access-layer + 3.0 primary/analytics routes.

Every route carries ``platform``, ``access_mode`` and ``kind`` so routing can
walk the access ladder (anonymous -> official_api -> authorized_session ->
user_client_bridge -> licensed_service) per platform or invoke 3.0 primary-source,
quantitative, and adversarial research engines directly.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .channels import CHANNELS as LEGACY

ACCESS_ORDER = ("anonymous", "official_api", "authorized_session", "user_client_bridge", "licensed_service")

PLATFORM_KEYWORDS = (
    ("wechat_channels", ("wechat_channels", "channels_preview", "finder")),
    ("wechat_mp", ("wechat", "sogou", "weixin")),
    ("xiaohongshu", ("xhs", "xiaohongshu", "rednote")),
    ("bilibili", ("bilibili", "bili_")),
    ("weibo", ("weibo",)),
    ("douyin", ("douyin",)),
    ("kuaishou", ("kuaishou",)),
    ("tiktok", ("tiktok", "tikwm")),
    ("instagram", ("instagram", "igwatcher")),
    ("facebook", ("facebook",)),
    ("reddit", ("reddit", "arctic", "pullpush", "redlib")),
    ("youtube", ("youtube", "piped", "invidious", "innertube")),
    ("x", ("x_", "nitter", "twitter", "socialfetch", "xcrap", "fxtwitter")),
    ("tumblr", ("tumblr",)),
    ("zhihu", ("zhihu",)),
    ("douban", ("douban",)),
    ("tieba", ("tieba",)),
    ("qq_channel", ("qq_channel", "qchannel")),
    ("dianping", ("dianping", "meituan")),
    ("jd", ("jd_",)),
    ("taobao", ("taobao",)),
    ("xianyu", ("xianyu",)),
    ("ctrip", ("ctrip",)),
    ("mafengwo", ("mafengwo",)),
    ("fliggy", ("fliggy",)),
    ("amap", ("amap",)),
    ("baidu_map", ("baidu_map",)),
    ("smzdm", ("smzdm",)),
    ("bluesky", ("bluesky", "bsky")),
)


def infer_platform(name: str, actions: tuple[str, ...], script: str) -> str:
    hay = " ".join((name, script, *actions)).lower()
    for platform, keys in PLATFORM_KEYWORDS:
        if platform in actions:
            return platform
        if any(k in hay for k in keys):
            return platform
    return "general"


@dataclass(frozen=True)
class Route:
    name: str
    platform: str
    access_mode: str
    kind: str  # data | boundary_probe | plan | diagnostic
    script: str
    args: tuple[str, ...] = ()
    needs: tuple[str, ...] = ()
    notes: str = ""
    actions: tuple[str, ...] = field(default_factory=tuple)


def _legacy_routes() -> list[Route]:
    seen: dict[str, int] = {}
    out = []
    for c in LEGACY:
        name = c.name
        if name in seen:  # keep duplicates uniquely addressable
            seen[name] += 1
            name = f"{name}_{seen[c.name]}"
        else:
            seen[name] = 1
        licensed = c.level == "optional" or "licensed" in c.actions
        boundary = "boundary" in c.actions or "boundary" in c.name
        out.append(Route(
            name=name,
            platform=infer_platform(c.name, c.actions, c.script),
            access_mode="licensed_service" if licensed else "anonymous",
            kind="plan" if licensed else ("boundary_probe" if boundary else "data"),
            script=c.script,
            needs=("user API key (env)",) if licensed else (),
            notes=c.notes,
            actions=c.actions,
        ))
    return out


AUTH_PLATFORMS = ("xiaohongshu", "weibo", "zhihu", "bilibili", "douyin", "kuaishou", "tiktok",
                  "instagram", "facebook", "x", "reddit", "youtube", "tieba", "douban")


def _v2_routes() -> list[Route]:
    rows = [
        Route("official_youtube_comments", "youtube", "official_api", "data", "research_official_api.py",
              ("youtube-comments",), ("YOUTUBE_API_KEY",),
              "YouTube Data API v3 commentThreads + comments.list(parentId): every reply expanded"),
        Route("official_reddit_thread", "reddit", "official_api", "data", "research_official_api.py",
              ("reddit-thread",), ("REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "REDDIT_USER_AGENT"),
              "Reddit OAuth full tree with /api/morechildren until no stubs"),
        Route("official_x_conversation", "x", "official_api", "data", "research_official_api.py",
              ("x-conversation",), ("X_BEARER_TOKEN", "--max-usd"),
              "X API v2 pay-per-use conversation_id search (7-day recent window) with budget guard"),
        Route("official_x_search", "x", "official_api", "data", "research_official_api.py",
              ("x-search",), ("X_BEARER_TOKEN", "--max-usd"), "X API v2 recent search with budget guard"),
        Route("official_x_user_timeline", "x", "official_api", "data", "research_official_api.py",
              ("x-user-timeline",), ("X_BEARER_TOKEN", "--max-usd"), "X API v2 user timeline with budget guard"),
        Route("wechat_channels_wxdl", "wechat_channels", "user_client_bridge", "data",
              "research_wechat_channels_wxdl.py", ("comments",),
              ("wx_channels_download running locally (user-installed)",),
              "Native WeChat Channels root comments + level-two replies via the user's own WeChat PC client"),
        Route("access_doctor", "general", "anonymous", "diagnostic", "research_access_doctor.py", (), (),
              "Which non-anonymous routes are ready right now, per boundary"),
        Route("authorized_status", "general", "authorized_session", "diagnostic",
              "research_authorized_browser.py", ("status",), (), "Login state of the dedicated profile per platform"),
    ]
    for p in AUTH_PLATFORMS:
        rows.append(Route(f"authorized_{p}", p, "authorized_session", "data", "research_authorized_browser.py",
                          ("capture", "--platform", p), (f"one-time `login --platform {p}` by the user",),
                          f"User-authorized dedicated browser profile; observes {p}'s own comment API responses",
                          ("comments", "replies", "post", "timeline", "tree")))
    # 3.0 high-density primary source, global breadth, deep doc/crawl, quantitative & adversarial routes
    rows.extend([
        Route("citation_snowball", "academic", "anonymous", "data", "research_citation_snowball.py", (), (),
              "OpenAlex backward/forward citation snowballing + Crossref retraction/correction check",
              ("paper", "citation", "retraction", "academic")),
        Route("arxiv_search", "academic", "anonymous", "data", "research_global_breadth.py", ("arxiv",), (),
              "arXiv official Atom API primary preprint search", ("paper", "preprint", "academic", "search")),
        Route("pubmed_search", "academic", "anonymous", "data", "research_global_breadth.py", ("pubmed",), (),
              "NCBI PubMed E-utilities biomedical/clinical literature search", ("paper", "medical", "academic", "search")),
        Route("sec_filings", "finance", "anonymous", "data", "research_primary_sources.py", ("sec-filings",), (),
              "SEC EDGAR official 10-K/10-Q/8-K filings & XBRL financial time series", ("sec", "filings", "financials", "xbrl")),
        Route("worldbank_indicator", "macro", "anonymous", "data", "research_primary_sources.py", ("worldbank",), (),
              "World Bank v2 official macro economic time series", ("macro", "gdp", "data", "timeseries")),
        Route("github_archaeology", "dev", "anonymous", "data", "research_primary_sources.py", ("github-archaeology",), (),
              "GitHub REST API repo metadata, releases, commits & issue archaeology", ("github", "code", "issues", "releases")),
        Route("hn_search", "dev", "anonymous", "data", "research_global_breadth.py", ("hn",), (),
              "Hacker News Algolia high-signal engineering discussion search", ("hn", "engineering", "discussion", "search")),
        Route("gdelt_global_news", "global_news", "anonymous", "data", "research_global_breadth.py", ("gdelt",), (),
              "GDELT v2 DOC API global news & volume timeline across 100+ languages", ("news", "global", "multilang", "timeline")),
        Route("wiki_multilang_refs", "global_news", "anonymous", "data", "research_global_breadth.py", ("wiki-multilang",), (),
              "Cross-lingual Wikipedia external reference mining (zh/en/ja/de/fr/ru)", ("wiki", "multilang", "references", "primary")),
        Route("policy_text_diff", "deep_doc", "anonymous", "data", "research_primary_sources.py", ("text-diff",), (),
              "Clause-level diff between two law/policy/ToS versions with SHA-256", ("diff", "policy", "law", "revision")),
        Route("deep_doc_extract", "deep_doc", "anonymous", "data", "research_deep_doc.py", (), (),
              "Long HTML/PDF/CSV/JSON section indexer, lossless table extractor & regex locator", ("pdf", "html", "table", "extract")),
        Route("sitemap_discover", "deep_crawl", "anonymous", "data", "research_deep_crawl.py", ("sitemap",), (),
              "Official robots.txt -> sitemap.xml/.gz regex URL discovery", ("sitemap", "official", "discover")),
        Route("rss_monitor", "deep_crawl", "anonymous", "data", "research_deep_crawl.py", ("rss",), (),
              "RSS 2.0 / Atom official feed monitor", ("rss", "atom", "feed")),
        Route("primary_link_hop", "deep_crawl", "anonymous", "data", "research_deep_crawl.py", ("link-hop",), (),
              "Bounded 1-hop outbound primary attachment (PDF/DOI/dataset/gov) fetcher", ("crawl", "links", "pdf", "hop")),
        Route("comment_analytics", "analytics", "anonymous", "data", "research_comment_analytics.py", (), (),
              "Full-corpus comment stats, Gini, z-score bursts + timeline.svg, clustering, stratified sample", ("analytics", "comments", "quant")),
        Route("calc_sandbox", "analytics", "anonymous", "data", "research_calc_sandbox.py", (), (),
              "Safe AST reproducible calculation & OAT Tornado sensitivity + tornado.svg", ("calc", "sensitivity", "quant")),
        Route("ach_matrix", "analytics", "anonymous", "diagnostic", "research_ach.py", (), (),
              "Analysis of Competing Hypotheses (Heuer inconsistency ranking) + falsification calibration", ("ach", "hypothesis")),
        Route("grounding_audit", "analytics", "anonymous", "diagnostic", "research_grounding_audit.py", (), (),
              "Sentence-level grounding, numeric drift, 7-tuple caliber audit & blind Red-Team packet", ("audit", "grounding", "redteam")),
        Route("info_gain_diff", "analytics", "anonymous", "diagnostic", "research_info_gain.py", (), (),
              "Per-round independent family gain / anti-spin monitor & Living Research Diff", ("gain", "diff", "monitor")),
        Route("source_memory", "analytics", "anonymous", "diagnostic", "research_source_memory.py", (), (),
              "Persistent cross-task source reputation, multilingual terminology & primary DB memory", ("memory", "reputation", "terms")),
        Route("evidence_graph", "analytics", "anonymous", "diagnostic", "research_evidence_graph.py", (), (),
              "Self-contained interactive HTML Evidence Graph integrating claims, ACH, audit & SVGs", ("graph", "html", "workbench")),
    ])
    return rows


def _build_routes() -> tuple[Route, ...]:
    v2 = _v2_routes()
    used = {r.name for r in v2}
    legacy = []
    for r in _legacy_routes():
        if r.name in used:
            suffix = 2
            while f"{r.name}_legacy_{suffix}" in used:
                suffix += 1
            r = Route(f"{r.name}_legacy_{suffix}", r.platform, r.access_mode, r.kind,
                      r.script, r.args, r.needs, r.notes, r.actions)
        used.add(r.name)
        legacy.append(r)
    return tuple(v2 + legacy)


ROUTES: tuple[Route, ...] = _build_routes()


def by_name(name: str) -> Route:
    for r in ROUTES:
        if r.name == name:
            return r
    raise KeyError(name)


def platforms() -> list[str]:
    return sorted({r.platform for r in ROUTES})


def for_platform(platform: str, need: str | None = None, include_probes: bool = False) -> list[Route]:
    rows = [r for r in ROUTES if r.platform == platform and r.kind != "diagnostic"]
    if not include_probes:
        rows = [r for r in rows if r.kind != "boundary_probe"]
    if need:
        need_l = need.lower().rstrip("s")
        rows = [r for r in rows if need_l in " ".join((r.name, *r.actions, *r.args, r.notes)).lower()] or rows
    return sorted(rows, key=lambda r: (ACCESS_ORDER.index(r.access_mode), r.kind != "data", r.name))
