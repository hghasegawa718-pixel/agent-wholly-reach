"""bypass_kernel — turn "verification walls" into an enumerable, auditable ladder.

Five capability groups, all pure stdlib, all returning a structured trace so
nothing degrades silently:

    A. (removed) junk scoring         the calling agent judges which hits are spam
    B. detect_wall / fetch_with_bypass wall detection + 6-level content ladder
    C. platform_fallbacks             PLATFORM_BLOCKED / LOGIN_REQUIRED -> next route
    D. PLATFORM_ALIASES / resolve_platform   37 platform names + nearest neighbour
    E. reachability                   DNS/TLS/connect/timeout classification, egress
                                      rotation, host-form degradation, measured
                                      platform matrix with cache

Design rules
------------
* No level is skipped silently: every level writes an attempt row, including
  "skipped" rows that say *why* it never ran.
* Level 2 (``json_state``) runs before any third-party mirror. A JS pricing page
  (即梦 / 可灵) usually ships its prices inside ``__NEXT_DATA__`` /
  ``__INITIAL_STATE__``; that is the cheapest correct answer and it does not
  hand the URL to a stranger.
* "200 OK" is not content. A page that answers 200 with 56 visible characters
  and a 安全检测 badge is a wall, and this module says so.
* Network-layer failure is a *different* verdict from a platform wall: DNS,
  connect, TLS and timeout each get their own ``error_kind`` so the CLI can tell
  "the platform blocked us" apart from "we cannot reach it from this host".
"""
from __future__ import annotations

import difflib
import gzip
import html as _html
import ipaddress
import json
import os
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from pathlib import Path

try:  # the package module, or the loose copy next to a script-root install
    from . import egress as _egress
except Exception:  # noqa: BLE001 - slim installs may drop the module
    try:
        import egress as _egress  # type: ignore[no-redef]
    except Exception:  # noqa: BLE001
        _egress = None  # type: ignore[assignment]

__all__ = [
    "ALLOWED_LINK_HOSTS",
    "BROWSER_UA",
    "JUNK_THRESHOLDS",
    "PLATFORM_ALIASES",
    "PLATFORM_PROBES",
    "READER_SEARCH_TEMPLATE",
    "SITE_DOMAINS",
    "available_platforms",
    "canonical_platforms",
    "detect_wall",
    "egress_candidates",
    "extract_json_state",
    "fetch_subtitle",
    "fetch_with_bypass",
    "host_variants",
    "is_hollow_text",
    "matrix_load",
    "matrix_path",
    "matrix_summary",
    "network_error_kind",
    "platform_fallbacks",
    "probe_platforms",
    "provider_blocked",
    "provider_mark",
    "resolve_platform",
    "search_via_reader",
    "text_quality",
    "url_variants",
    "wall_stop_reason",
]

PKG_ROOT = Path(__file__).resolve().parents[1]

BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# ---------------------------------------------------------------------------
# D. platform enumeration
# ---------------------------------------------------------------------------

# canonical -> aliases (lowercase, underscore form). 37 canonical platforms.
PLATFORM_ALIASES: dict[str, tuple[str, ...]] = {
    "bilibili": ("bilibili", "bili", "b站", "哔哩哔哩", "bilibili_video"),
    "wikipedia": ("wikipedia", "wiki", "维基", "维基百科"),
    "weibo": ("weibo", "微博", "weibo_com", "sina_weibo"),
    "wechat": ("wechat", "weixin", "微信公众号", "公众号", "gzh", "mp_wechat"),
    "baidu_map": ("baidu_map", "baidumap", "百度地图", "baidu_lbs"),
    "hn": ("hn", "hackernews", "hacker_news", "ycombinator"),
    "github": ("github", "gh", "github_repo"),
    "zhihu": ("zhihu", "知乎", "zhihu_question", "zhihu_answer"),
    "xiaohongshu": ("xiaohongshu", "xhs", "rednote", "小红书", "xhs_note"),
    "douyin": ("douyin", "抖音", "douyin_video", "aweme"),
    "kuaishou": ("kuaishou", "快手", "ks"),
    "tieba": ("tieba", "贴吧", "baidu_tieba"),
    "douban": ("douban", "豆瓣", "douban_group", "douban_topic"),
    "smzdm": ("smzdm", "什么值得买", "zhidemai"),
    "ctrip": ("ctrip", "携程"),
    "mafengwo": ("mafengwo", "马蜂窝"),
    "youtube": ("youtube", "yt", "油管", "youtu"),
    "reddit": ("reddit", "红迪"),
    "x": ("x", "twitter", "推特", "tweet", "x_com"),
    "instagram": ("instagram", "ig", "ins", "照片墙"),
    "facebook": ("facebook", "fb", "脸书"),
    "tiktok": ("tiktok", "抖音国际版", "douyin_intl"),
    "tumblr": ("tumblr", "汤不热"),
    "bluesky": ("bluesky", "bsky", "蓝sky"),
    "xianyu": ("xianyu", "闲鱼", "goofish"),
    "dianping": ("dianping", "大众点评", "点评"),
    "jd": ("jd", "京东", "jingdong"),
    "taobao": ("taobao", "淘宝", "tmall", "天猫"),
    "qq_channel": ("qq_channel", "视频号", "qq视频号", "channels"),
    "xiaoyuzhou": ("xiaoyuzhou", "podcast", "小宇宙", "播客"),
    "linkedin": ("linkedin", "领英"),
    "boss": ("boss", "boss直聘", "zhipin"),
    "amap": ("amap", "高德", "gaode", "amap_review"),
    "v2ex": ("v2ex", "v站"),
    "xueqiu": ("xueqiu", "雪球"),
    "fliggy": ("fliggy", "飞猪"),
}

_ALIAS_TO_CANONICAL: dict[str, str] = {}
for _canon, _aliases in PLATFORM_ALIASES.items():
    _ALIAS_TO_CANONICAL[_canon] = _canon
    for _alias in _aliases:
        _ALIAS_TO_CANONICAL[_alias] = _canon


def _norm_platform(name: str) -> str:
    """Fold a user-typed platform name into the alias vocabulary."""
    raw = str(name or "").strip().lower()
    raw = raw.replace("-", "_").replace(" ", "_").replace("/", "_").replace("·", "_")
    raw = re.sub(r"[^0-9a-z_\u4e00-\u9fff]+", "_", raw)
    return re.sub(r"_+", "_", raw).strip("_")


def available_platforms() -> list[str]:
    """Every canonical platform name, sorted (the list a BAD_INPUT hint carries)."""
    return sorted(PLATFORM_ALIASES)


def canonical_platforms() -> list[str]:
    """Alias of :func:`available_platforms` for callers that prefer the longer name."""
    return available_platforms()


def resolve_platform(name: str) -> tuple[str | None, str]:
    """Map any user-typed platform label to its canonical name.

    Returns ``(canonical, "")`` on a hit and ``(None, suggestion)`` on a miss,
    where ``suggestion`` is the nearest canonical platform (difflib).
    """
    key = _norm_platform(name)
    if not key:
        return None, ""
    hit = _ALIAS_TO_CANONICAL.get(key)
    if hit:
        return hit, ""
    pool = sorted(_ALIAS_TO_CANONICAL)
    close = difflib.get_close_matches(key, pool, n=1, cutoff=0.55)
    if not close:
        return None, ""
    return None, _ALIAS_TO_CANONICAL[close[0]]


# ---------------------------------------------------------------------------
# A. junk / traffic-farming discrimination
# ---------------------------------------------------------------------------

# Phrase weight is additive but the phrase component is capped, so one weak word
# ("接单") never condemns an otherwise good result.
_JUNK_PHRASES: tuple[tuple[str, float, str], ...] = (
    (r"日入", 0.34, "phrase:日入"),
    (r"日赚", 0.34, "phrase:日赚"),
    (r"日入上千", 0.45, "phrase:日入上千"),
    (r"月入过万", 0.45, "phrase:月入过万"),
    (r"一天\s*[0-9零一二三四五六七八九十百千]{1,7}\s*(元|块|米|w|万)", 0.32, "phrase:一天N元"),
    (r"一天\s*(收入|赚|挣|进账|到手)\s*[0-9零一二三四五六七八九十百千]{2,7}", 0.3, "phrase:一天收入N"),
    (r"(听歌|刷视频|看广告|挂机|做任务)\s*[0-9]{2,6}", 0.35, "phrase:任务型收益"),
    (r"搞钱野路子", 0.28, "phrase:搞钱野路子"),
    (r"赚点小钱", 0.22, "phrase:赚点小钱"),
    (r"赚钱\s*APP", 0.25, "phrase:赚钱APP"),
    (r"看广告赚米", 0.45, "phrase:看广告赚米"),
    (r"听歌.{0,8}(赚|提现|收益)", 0.4, "phrase:听歌赚钱"),
    (r"一站式变现", 0.45, "phrase:一站式变现"),
    (r"免费带", 0.4, "phrase:免费带"),
    (r"招收学员", 0.4, "phrase:招收学员"),
    (r"带你", 0.22, "phrase:带你"),
    (r"带做", 0.3, "phrase:带做"),
    (r"接单", 0.2, "phrase:接单"),
    (r"私我", 0.32, "phrase:私我"),
    (r"进群", 0.3, "phrase:进群"),
    (r"加微", 0.34, "phrase:加微"),
    (r"加v", 0.34, "phrase:加V"),
    (r"项目对接", 0.3, "phrase:项目对接"),
    (r"passive\s+income", 0.4, "phrase:passive income"),
    (r"dm\s+me", 0.34, "phrase:dm me"),
    (r"link\s+in\s+bio", 0.34, "phrase:link in bio"),
    (r"telegram:", 0.3, "phrase:telegram"),
    (r"whatsapp", 0.26, "phrase:whatsapp"),
)
_JUNK_PHRASE_CAP = 0.75
_JUNK_PHRASE_RE = tuple(
    (re.compile(pattern, re.I), weight, label) for pattern, weight, label in _JUNK_PHRASES
)

# Hosts a Chinese/technical answer may legitimately point at. Anything outside
# this list is only "suspicious" when it *also* looks like a short/affiliate hop.
ALLOWED_LINK_HOSTS: tuple[str, ...] = (
    "bilibili.com", "bili2233.cn", "zhihu.com", "zhimg.com", "weibo.com", "weibo.cn",
    "xiaohongshu.com", "xhslink.com", "douyin.com", "iesdouyin.com", "kuaishou.com",
    "36kr.com", "huxiu.com", "tmtpost.com", "jiqizhixin.com", "qbitai.com",
    "volcengine.com", "cloud.tencent.com", "tencent.com", "aliyun.com", "huaweicloud.com",
    "github.com", "gitlab.com", "gitee.com", "arxiv.org", "wikipedia.org", "wikimedia.org",
    "nature.com", "science.org", "sciencedirect.com", "springer.com", "acm.org", "ieee.org",
    "ssrn.com", "ncbi.nlm.nih.gov", "pubmed.ncbi.nlm.nih.gov", "doi.org", "openalex.org",
    "crossref.org", "semanticscholar.org", "sec.gov", "worldbank.org", "imf.org",
    "gdeltproject.org", "who.int", "un.org", "news.ycombinator.com", "ycombinator.com",
    "baidu.com", "baiducontent.com", "jianshu.com", "csdn.net", "juejin.cn", "cnblogs.com",
    "segmentfault.com", "infoq.cn", "oschina.net", "medium.com", "substack.com",
    "youtube.com", "youtu.be", "reddit.com", "redd.it", "x.com", "twitter.com",
    "instagram.com", "facebook.com", "tiktok.com", "tumblr.com", "bsky.app",
    "linkedin.com", "douban.com", "smzdm.com", "jd.com", "taobao.com", "tmall.com",
    "goofish.com", "dianping.com", "ctrip.com", "mafengwo.cn", "qunar.com", "meituan.com",
    "qq.com", "weixin.qq.com", "mp.weixin.qq.com", "openai.com", "anthropic.com",
    "microsoft.com", "google.com", "apple.com", "python.org", "pypi.org", "npmjs.com",
    "apache.org", "mozilla.org", "w3.org", "huggingface.co", "kaggle.com",
    "stackoverflow.com", "stackexchange.com", "archive.org", "jina.ai",
    "xiaoyuzhoufm.com", "v2ex.com", "xueqiu.com", "fliggy.com", "zhipin.com",
    "cloudflare.com", "amazon.com", "aws.amazon.com", "notion.so", "feishu.cn",
    "jianying.com", "klingai.com", "kuaishouzt.com",
)

# Short-link / referral hosts: never mind the allow-list, these are hops.
_SHORTLINK_HOSTS = (
    "t.cn", "url.cn", "dwz.cn", "suo.im", "sourl.cn", "bit.ly", "tinyurl.com",
    "cutt.ly", "rebrand.ly", "is.gd", "rb.gy", "ow.ly", "goo.gl", "t.ly", "s.id",
)
_SHORTLINK_PREFIXES = ("fk.", "dw.", "go.", "link.", "url.", "t.", "s.")
_REFERRAL_QUERY_RE = re.compile(
    r"(^|&)(ref|ref_|from|from_|invite|invite_code|aff|affiliate|promo|share_code|"
    r"channel_code|spm|scm|utm_source|utm_medium)=", re.I
)
_URL_RE = re.compile(r"https?://[^\s\"'<>()\[\]{}，。；、）】]+", re.I)
_EXCLAIM_RE = re.compile(r"[!！?？]")
_EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F0FF]"
)
_BRACKET_HOOK_RE = re.compile(r"^\s*【[^】]{1,24}】")
_PUNCT_RE = re.compile(r"[\s\u3000!！?？,，.。;；:：\"'“”‘’()（）\[\]【】\-—~·、/\\|+*#@&]+")

JUNK_THRESHOLDS = {"off": 1.01, "auto": 0.6, "strict": 0.3}


def _as_text(value) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return str(value)
    return ""


def _item_text(item: dict) -> str:
    if not isinstance(item, dict):
        return _as_text(item)
    bits = []
    for key in ("title", "text", "snippet", "description", "summary", "content",
                "author", "name", "url"):
        value = item.get(key)
        if isinstance(value, str) and value.strip():
            bits.append(value)
    return "\n".join(bits)


def _host_of(url: str) -> str:
    try:
        parsed = urllib.parse.urlsplit(url if "://" in url else "https://" + url)
    except ValueError:
        return ""
    return (parsed.hostname or "").lower().rstrip(".")


def _host_allowed(host: str) -> bool:
    host = (host or "").lower().lstrip(".")
    return any(host == suffix or host.endswith("." + suffix) for suffix in ALLOWED_LINK_HOSTS)


def _norm_title(text: str) -> str:
    return _PUNCT_RE.sub("", (text or "").lower())[:80]


# ---------------------------------------------------------------------------
# B. wall detection + content ladder
# ---------------------------------------------------------------------------

_CF_MARKERS = (
    "just a moment", "cf-challenge", "__cf_chl", "cf_chl_opt", "checking your browser",
    "attention required! | cloudflare", "cf-error-details", "cf-browser-verification",
)
_CAPTCHA_MARKERS = (
    "antip=", "captcha", "geetest", "hcaptcha", "recaptcha", "nc_1_n1z",
    "slide-verify", "slideverify", "verify-slider", "滑块验证", "sourceverifycode",
)
_SECURITY_MARKERS = (
    "安全检测", "访问验证", "滑动验证", "人机验证", "安全验证", "环境异常", "异常访问",
    "访问过于频繁", "请完成验证", "安全检查", "verify you are human",
    "unusual traffic", "access denied", "request blocked", "verifying your browser",
    "we suspect this request is automated",
)
_LOGIN_MARKERS = (
    "请登录", "登录后查看", "登录后可见", "登录以继续", "请先登录", "需要登录",
    "sign in to continue", "log in to continue", "login required", "please sign in",
)
_JS_MARKERS = (
    "enable javascript", "please enable javascript", "requires javascript",
    "需要启用 javascript", "请启用javascript", "请开启javascript",
)

_TAG_SCRIPT_RE = re.compile(r"(?is)<(script|style|noscript|template)\b[^>]*>.*?</\1>")
_COMMENT_RE = re.compile(r"(?s)<!--.*?-->")
_BLOCK_RE = re.compile(r"(?i)<(br|/p|/div|/li|/h[1-6]|/tr)\s*/?>")
_ANY_TAG_RE = re.compile(r"(?s)<[^>]+>")
_WS_RE = re.compile(r"[ \t\u00a0]+")
_BLANKLINE_RE = re.compile(r"\n\s*\n+")


def _visible_text(html: str) -> str:
    """Tags/scripts/comments stripped: what a reader would actually see."""
    text = _COMMENT_RE.sub(" ", html or "")
    text = _TAG_SCRIPT_RE.sub(" ", text)
    text = _BLOCK_RE.sub("\n", text)
    text = _ANY_TAG_RE.sub(" ", text)
    text = _html.unescape(text)
    text = _WS_RE.sub(" ", text)
    text = _BLANKLINE_RE.sub("\n", text)
    return text.strip()


def visible_chars(html: str) -> int:
    """Whitespace-free visible character count — the "is there a body" metric."""
    return len(re.sub(r"\s+", "", _visible_text(html)))


_CSS_JS_NOISE_RE = re.compile(
    r"(box-sizing|transform\s*:|@media|@font-face|@keyframes|<script|"
    r"function\s*\(|var\s+\w+\s*=|window\.__|\{[\w-]+\s*:\s*[^}]{0,80};\s*\})", re.I)
_CJK_ANY_RE = re.compile(r"[\u4e00-\u9fff]")


def text_quality(text: str) -> int:
    """Rough "is this prose or boilerplate" score.

    Chinese characters and words count up; CSS/JS scaffolding counts down. A
    successful fetch that only returned the anti-bot page's inline stylesheet
    scores near zero, which is what lets the CLI prefer the mirror's real body.
    """
    if not text:
        return 0
    cjk = len(_CJK_ANY_RE.findall(text))
    words = len(re.findall(r"[A-Za-z]{2,}", text))
    noise = len(_CSS_JS_NOISE_RE.findall(text))
    return cjk * 2 + words - noise * 12


def is_hollow_text(text: str) -> bool:
    """True when a "successful" extraction is really an empty/wall shell."""
    if not isinstance(text, str) or not text.strip():
        return True
    wall = detect_wall(text, 200)
    if wall["wall"] in _HARD_WALLS:
        return True
    return visible_chars(text) < 80


def _evidence_around(text: str, needle: str) -> str:
    lowered = (text or "").lower()
    idx = lowered.find(needle.lower())
    if idx < 0:
        return needle[:80]
    start = max(0, idx - 60)
    return _WS_RE.sub(" ", (text or "")[start: idx + 100]).strip()


def detect_wall(html, status: int | None = None) -> dict:
    """Name the wall standing between the caller and the page body.

    ``wall`` is one of ``security_check`` / ``captcha`` / ``cf_challenge`` /
    ``login_wall`` / ``js_shell`` / ``empty`` / ``None``.
    """
    # _http_get hands us bytes; str-only coercion turned every body into "" and made this
    # function return None for pages that plainly say 安全验证 / captcha / Just a moment.
    if isinstance(html, (bytes, bytearray)):
        raw = bytes(html).decode("utf-8", "replace")
    elif isinstance(html, str):
        raw = html
    else:
        raw = ""
    low = raw.lower()
    visible = _visible_text(raw)
    vlen = len(re.sub(r"\s+", "", visible))
    status = status if isinstance(status, int) else None

    for marker in _CF_MARKERS:
        if marker in low:
            return {"wall": "cf_challenge", "evidence": _evidence_around(raw, marker),
                    "visible_chars": vlen, "status": status}

    noscript_js = bool(re.search(r"(?is)<noscript>.*?(javascript|enable|启用).*?</noscript>", raw))
    empty_root = bool(re.search(r'(?is)<div[^>]+id="(root|app|__next)"[^>]*>\s*</div>', raw))
    # An unrendered SPA shell is a *rendering* wall, not a challenge wall, even
    # when its bundle happens to contain the word "captcha".
    if vlen < 200 and empty_root:
        return {"wall": "js_shell", "evidence": _evidence_around(raw, "root"),
                "visible_chars": vlen, "status": status}

    hard_error = status in (403, 412, 429, 451, 503) if status else False
    # "captcha"/"recaptcha"/"hcaptcha" also appear in the config blob of an
    # ordinary page (zhihu ships {"captcha":"https://captcha.zhihu.com"}). Those
    # weak words only count when the page also *looks* like a challenge.
    weak_captcha = ("captcha", "recaptcha", "hcaptcha")
    visible_low = (visible or "").lower()
    for marker in _CAPTCHA_MARKERS:
        if marker in low:
            # A weak word buried in a <script> config blob is not a wall: a real
            # challenge puts it in the rendered text the reader sees.
            if marker in weak_captcha and not hard_error and marker not in visible_low:
                continue
            return {"wall": "captcha", "evidence": _evidence_around(raw, marker),
                    "visible_chars": vlen, "status": status}
    for marker in _SECURITY_MARKERS:
        if marker in low and (vlen < 1200 or hard_error):
            return {"wall": "security_check", "evidence": _evidence_around(raw, marker),
                    "visible_chars": vlen, "status": status}
    # Zhihu's EdgeOne refusal at the API layer is JSON, not HTML:
    #   {"error":{"message":"您当前请求存在异常，暂时限制本次访问。","code":40362}}
    # It has no markup and none of the wording above, so every HTML-shaped check misses it and
    # the ladder reports EGRESS_BLOCKED -- advice to rotate proxies, which changes nothing.
    for marker in ("40362", "您当前请求存在异常", "当前请求存在异常"):
        if marker in raw:
            return {"wall": "security_check", "evidence": _evidence_around(raw, marker),
                    "visible_chars": vlen, "status": status}
    # Wechat's verify page carries no 安全验证 wording -- only these three fingerprints.
    # Without them the shell is classed js_shell, which understates what is happening.
    for marker in ("secitptpage", "wappoc_appmsgcaptcha", "captcha.gtimg.com"):
        if marker in raw:
            return {"wall": "security_check", "evidence": _evidence_around(raw, marker),
                    "visible_chars": vlen, "status": status}
    for marker in _LOGIN_MARKERS:
        # 4,000 used to be the threshold, which flagged a 2,431-char 大众点评 city page
        # as a login wall merely because its footer says 请登录. A real login wall is thin.
        if marker in low and vlen < 1200:
            return {"wall": "login_wall", "evidence": _evidence_around(raw, marker),
                    "visible_chars": vlen, "status": status}

    if vlen < 200 and (noscript_js or "__next_data__" not in low):
        if noscript_js or any(marker in low for marker in _JS_MARKERS):
            return {"wall": "js_shell", "evidence": _evidence_around(raw, "javascript"),
                    "visible_chars": vlen, "status": status}
    if status == 404 or (vlen < 20 and not raw.strip()):
        return {"wall": "empty", "evidence": "", "visible_chars": vlen, "status": status}
    if vlen < 20 and _ANY_TAG_RE.search(raw or ""):
        # Markup but no readable text is a shell awaiting render, not an empty page. Calling it
        # `empty` made weibo (9,038 chars of HTML) look like a blank response.
        return {"wall": "js_shell", "evidence": _evidence_around(raw, "script"),
                "visible_chars": vlen, "status": status}
    return {"wall": None, "evidence": "", "visible_chars": vlen, "status": status}


_WALL_TO_STOP = {
    "security_check": "WALL_SECURITY_CHECK",
    "captcha": "WALL_CAPTCHA",
    "cf_challenge": "WALL_SECURITY_CHECK",
    "js_shell": "WALL_JS_SHELL",
    "login_wall": "LOGIN_REQUIRED",
    "empty": "NO_DATA",
    "ssrf_blocked": "SSRF_BLOCKED",
}


def wall_stop_reason(wall: str | None) -> str:
    """Map a detected wall to the canonical ``stop_reason`` vocabulary."""
    if not wall:
        return ""
    return _WALL_TO_STOP.get(str(wall), "")


# --- JSON state extraction (level 2) ---------------------------------------

_PRICE_KEY_RE = re.compile(
    r"(price|amount|cost|fee|charge|套餐|价格|原价|现价|售价|月费|年费|会员价|折扣|优惠|"
    r"discount|monthly|annual|yearly|per_month)", re.I)
_NAME_KEY_RE = re.compile(
    r"(name|title|sku|product|label|套餐名|名称|标题|plan|tier)", re.I)
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _has_cjk(text: str) -> bool:
    return bool(_CJK_RE.search(text or ""))


def _looks_numeric(value: str) -> bool:
    return bool(re.fullmatch(r"\s*[¥$￥]?\s*\d+(\.\d+)?\s*(元|块|/月|/年|w|万)?\s*", str(value)))


def _balanced_from(text: str, start: int, limit: int = 400_000) -> str:
    """Return the balanced ``{...}``/``[...]`` starting at/after ``start``."""
    window = text[start:start + limit]
    open_idx = -1
    opener = closer = ""
    for i, ch in enumerate(window):
        if ch in "{[":
            open_idx = i
            opener, closer = ch, "}" if ch == "{" else "]"
            break
    if open_idx < 0:
        return ""
    depth = 0
    in_str = False
    quote = ""
    escape = False
    for i in range(open_idx, len(window)):
        ch = window[i]
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == quote:
                in_str = False
            continue
        if ch in "\"'":
            in_str, quote = True, ch
            continue
        if ch == opener:
            depth += 1
        elif ch == closer:
            depth -= 1
            if depth == 0:
                return window[open_idx: i + 1]
    return ""


def _loads_loose(raw: str):
    """json.loads with the JS-isms these pages actually use."""
    if not raw:
        return None
    for candidate in (raw, re.sub(r"(?<![\w\"'])undefined(?![\w\"'])", "null", raw)):
        try:
            return json.loads(candidate)
        except (ValueError, TypeError):
            continue
    return None


def _walk_state(node, prices: list[str], texts: list[str], depth: int = 0) -> None:
    if depth > 14:
        return
    if isinstance(node, dict):
        price_bits: list[str] = []
        name_bits: list[str] = []
        for key, value in node.items():
            key_str = str(key)
            if isinstance(value, (int, float)) or (
                isinstance(value, str) and _looks_numeric(value)
            ):
                if _PRICE_KEY_RE.search(key_str):
                    price_bits.append(f"{key_str}={value}")
            elif isinstance(value, str):
                if _NAME_KEY_RE.search(key_str) and 1 < len(value) <= 60:
                    name_bits.append(value)
        if price_bits:
            prices.append(" ".join(name_bits[:2] + price_bits))
        for value in node.values():
            _walk_state(value, prices, texts, depth + 1)
    elif isinstance(node, (list, tuple)):
        for value in node:
            _walk_state(value, prices, texts, depth + 1)
    elif isinstance(node, str):
        text = node.strip()
        if 4 <= len(text) <= 500 and (_has_cjk(text) or len(text) > 24):
            texts.append(text)


_NEXT_F_RE = re.compile(r'self\.__next_f\.push\(\[\s*\d+\s*,\s*"((?:[^"\\]|\\.)*)"\s*\]\)')
_FLIGHT_PRICE_RE = re.compile(
    r'\\?"(?:price|salePrice|originPrice|amount|套餐价|价格)\\?"\s*:\s*\\?"?([\d.]+)')


def extract_json_state(html: str, limit: int = 40_000) -> dict:
    """Pull body text / price fields out of a JS shell's embedded state blobs.

    This is the intended answer for 即梦 / 可灵 style pricing pages: the numbers
    are already in the HTML, just not in the rendered DOM.
    """
    raw = html if isinstance(html, str) else ""
    values: list = []
    sources: list[str] = []

    for match in re.finditer(r'(?is)<script[^>]+id="__NEXT_DATA__"[^>]*>(.*?)</script>', raw):
        parsed = _loads_loose(match.group(1))
        if parsed is not None:
            values.append(parsed)
            sources.append("__NEXT_DATA__")

    for name in ("__INITIAL_STATE__", "__NUXT__", "__PRELOADED_STATE__", "__DATA__",
                 "__APOLLO_STATE__"):
        for match in re.finditer(re.escape(name) + r"\s*=\s*", raw):
            tail = raw[match.end(): match.end() + 200]
            parsed = None
            if tail.lstrip().startswith("JSON.parse("):
                quoted = re.search(r"""JSON\.parse\(\s*(['"])(.*?)\1\s*\)""", tail, re.S)
                if quoted:
                    parsed = _loads_loose(quoted.group(2))
            if parsed is None:
                parsed = _loads_loose(_balanced_from(raw, match.end()))
            if parsed is not None:
                values.append(parsed)
                sources.append(name)

    for match in re.finditer(r'(?is)<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>', raw):
        parsed = _loads_loose(match.group(1))
        if parsed is not None:
            values.append(parsed)
            sources.append("ld+json")

    flight = _NEXT_F_RE.findall(raw)
    flight_text = ""
    if flight:
        decoded = []
        for chunk in flight:
            try:
                decoded.append(json.loads('"' + chunk + '"'))
            except ValueError:
                decoded.append(chunk)
        flight_text = "".join(decoded)
        sources.append("self.__next_f")

    prices: list[str] = []
    texts: list[str] = []
    for value in values:
        _walk_state(value, prices, texts)
    if flight_text:
        for match in _FLIGHT_PRICE_RE.finditer(flight_text):
            prices.append(f"flight price={match.group(1)}")
        for match in re.finditer(r'"([^"\\]{6,80})"', flight_text):
            candidate = match.group(1)
            if _has_cjk(candidate):
                texts.append(candidate)

    ordered_prices = list(dict.fromkeys(prices))
    ordered_texts = list(dict.fromkeys(texts))
    parts = []
    if ordered_prices:
        parts.append(" | ".join(ordered_prices[:80]))
    if ordered_texts:
        parts.append("\n".join(ordered_texts[:400]))
    text = "\n".join(parts)[:limit]
    return {
        "ok": bool(text.strip()),
        "sources": list(dict.fromkeys(sources)),
        "price_lines": ordered_prices[:80],
        "has_price": bool(ordered_prices),
        "chars": len(text),
        "text": text,
    }


# --- E. network-layer classification ---------------------------------------

# Ordered: the first matching family wins. Timeout is checked before "connect"
# because a socket timeout string often contains neither host nor port.
_ERROR_MARKERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("timeout", ("timed out", "timeout", "10060")),
    ("dns_fail", ("name or service not known", "getaddrinfo failed", "nodename nor servname",
                  "no address associated", "name resolution", "11001", "errno -2",
                  "errno -3", "temporary failure in name resolution", "not known")),
    ("tls_error", ("ssl:", "ssl error", "certificate_verify_failed", "certificate verify failed",
                   "wrong_version_number", "tlsv1", "sslerror", "handshake failure")),
    ("connect_refused", ("connection refused", "10061", "econnrefused")),
    ("connect_reset", ("connection reset", "10054", "econnreset", "remote end closed",
                       "remotedisconnected")),
    ("unreachable", ("no route to host", "10065", "network is unreachable", "errno 101")),
    ("proxy_error", ("tunnel connection failed", "proxy error", "407", "cannot connect to proxy")),
    ("egress_blocked", ("region", "not available in your country", "geo-block", "geoblock",
                        "451")),
)


def network_error_kind(message: str) -> str:
    """Classify a socket/urllib error string into a stable ``error_kind``."""
    low = (message or "").lower()
    if not low:
        return ""
    for kind, markers in _ERROR_MARKERS:
        for marker in markers:
            if marker in low:
                return kind
    return "network_error"


def _reach_state(reach: dict, kind: str, ok: bool) -> dict:
    """Update the DNS/TLS reachability flags from one classified failure."""
    if ok:
        reach["dns"] = True if reach.get("dns") is None else reach["dns"]
        reach["tls"] = True if reach.get("tls") is None else reach["tls"]
        return reach
    if kind == "dns_fail":
        reach["dns"] = False
    elif kind == "tls_error":
        reach["dns"] = True if reach.get("dns") is None else reach["dns"]
        reach["tls"] = False
    elif kind in ("connect_refused", "connect_reset", "proxy_error", "egress_blocked"):
        reach["dns"] = True if reach.get("dns") is None else reach["dns"]
    return reach


def _egress_label(row: dict) -> str:
    """``{"url": ""}`` -> ``direct``; ``{"url": "http://127.0.0.1:7890"}`` -> ``proxy:7890``."""
    if not row.get("url"):
        return "direct"
    if _egress is not None:
        return _egress.proxy_label(row["url"])
    return "proxy"


def egress_candidates(proxy_url: str | None = None, include_pool: bool = True) -> list[dict]:
    """Ordered egress identities: explicit --proxy, host/system proxy, proxy pool."""
    rows: list[dict] = []
    seen: set[str] = set()

    def push(name: str, url: str, source: str) -> None:
        url = (url or "").strip()
        if not url or url in seen:
            return
        seen.add(url)
        rows.append({"name": name, "url": url, "source": source})

    if proxy_url:
        push("explicit", proxy_url, "--proxy")
    try:
        from . import proxy as _proxy
    except Exception:  # noqa: BLE001 - standalone import of this module
        _proxy = None
    if _proxy is not None:
        try:
            sys_proxy = _proxy.system_proxy()
        except Exception:  # noqa: BLE001
            sys_proxy = ""
        if sys_proxy:
            push("system", sys_proxy, "env/系统代理")
        if include_pool:
            try:
                pool = (_proxy._read() or {}).get("proxies") or []
            except Exception:  # noqa: BLE001 - pool file unreadable
                pool = []
            for item in pool:
                if isinstance(item, dict) and item.get("url"):
                    push(str(item.get("name") or "pool"), str(item["url"]), "proxy pool")
    if not rows:
        rows.append({"name": "direct", "url": "", "source": "direct"})
    return rows


def url_variants(url: str, enabled: bool = True) -> list[dict]:
    """Main host -> mobile host -> alt mobile -> api host -> share page.

    This is the "domain is unreachable" degradation path. Each row is
    ``{"url", "kind", "note"}``; the first row is always the original URL.
    """
    rows = [{"url": url, "kind": "origin", "note": "原始地址"}]
    if not enabled:
        return rows
    try:
        parsed = urllib.parse.urlsplit(url)
    except ValueError:
        return rows
    host = (parsed.hostname or "").lower()
    if not host:
        return rows
    # An IP literal has no m./mobi./api. sibling; inventing one only produces
    # DNS noise that masks the real (connect/TLS) verdict.
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        return rows
    path = parsed.path or "/"
    query = f"?{parsed.query}" if parsed.query else ""
    scheme = parsed.scheme or "https"

    def add(candidate_host: str, kind: str, note: str) -> None:
        if not candidate_host or candidate_host == host:
            return
        candidate = f"{scheme}://{candidate_host}{path}{query}"
        if all(row["url"] != candidate for row in rows):
            rows.append({"url": candidate, "kind": kind, "note": note})

    base = host[4:] if host.startswith("www.") else host
    add(f"m.{base}", "mobile", "移动端域名（通常不挂 PC 端验证墙）")
    add(f"mobi.{base}", "mobile_alt", "mobi 移动端域名")
    add(f"api.{base}", "api_host", "公开 API 域名")

    # Share pages that serve SSR without a signature.
    if "douyin.com" in base:
        match = re.search(r"/video/(\d{6,})", path)
        if match:
            rows.append({"url": f"https://www.iesdouyin.com/share/video/{match.group(1)}/",
                         "kind": "share_page", "note": "抖音免签分享页（SSR 带 desc/统计）"})
    if "bilibili.com" in base:
        add(f"m.{base}", "mobile", "B站移动端 play 页")
    if "weibo.com" in base:
        add("m.weibo.cn", "mobile_api", "微博移动端容器接口")
    return rows


# --- level 5/6 endpoint tables --------------------------------------------

JINA_PREFIX = "https://r.jina.ai/"
WAYBACK_AVAILABLE = "http://archive.org/wayback/available?url={url}"
WAYBACK_SNAPSHOT = "https://web.archive.org/web/2025/{url}"
CORS_PROXIES: tuple[tuple[str, str], ...] = (
    ("codetabs", "https://api.codetabs.com/v1/proxy?quest={url}"),
    ("allorigins", "https://api.allorigins.win/raw?url={url}"),
    ("corsproxy", "https://corsproxy.io/?{url}"),
)
BING_CACHE = "https://cc.bingj.com/cache.aspx?q={url}"

DEFAULT_ENDPOINTS = {
    "jina": JINA_PREFIX + "{url}",
    "wayback_available": WAYBACK_AVAILABLE,
    "wayback_snapshot": WAYBACK_SNAPSHOT,
    "cors": [template for _name, template in CORS_PROXIES],
    "bing": BING_CACHE,
}

_DEFAULT_HEADERS = {
    "User-Agent": BROWSER_UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate",
    "Connection": "close",
    "Upgrade-Insecure-Requests": "1",
}


def _proxy_handler(proxy_url: str | None):
    if not proxy_url:
        return urllib.request.build_opener()
    handlers = [urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url})]
    return urllib.request.build_opener(*handlers)


def _decode_body(body: bytes, content_type: str = "") -> str:
    match = re.search(r"charset=([\w\-]+)", content_type or "", re.I)
    candidates = []
    if match:
        candidates.append(match.group(1))
    candidates += ["utf-8", "gb18030", "big5", "latin-1"]
    for encoding in candidates:
        try:
            return body.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            continue
    return body.decode("utf-8", "replace")


def _http_get(url: str, *, timeout: float = 20.0, headers: dict | None = None,
              proxy: str | None = None, max_bytes: int = 4_000_000) -> dict:
    """One GET with browser-ish headers, manual gzip/deflate, classified errors.

    Never raises: a malformed URL, a dead socket and a 500 all come back as a
    result dict with ``ok=False`` plus an ``error_kind``.
    """
    if "://" not in (url or ""):
        url = "https://" + (url or "").lstrip("/")
    merged = dict(_DEFAULT_HEADERS)
    if headers:
        merged.update({k: v for k, v in headers.items() if v is not None})
    started = time.monotonic()
    opener = _proxy_handler(proxy)
    status = None
    body = b""
    content_type = ""
    final_url = url
    error = ""
    error_kind = ""
    encoding = ""
    try:
        request = urllib.request.Request(url, headers=merged)
        with opener.open(request, timeout=timeout) as response:
            status = getattr(response, "status", None) or 200
            content_type = response.headers.get("Content-Type", "") or ""
            final_url = response.geturl()
            body = response.read(max_bytes)
            encoding = (response.headers.get("Content-Encoding") or "").lower()
    except urllib.error.HTTPError as exc:
        status = exc.code
        content_type = exc.headers.get("Content-Type", "") if exc.headers else ""
        try:
            body = exc.read() or b""
        except Exception:  # noqa: BLE001 - body already consumed/closed
            body = b""
        error = f"HTTP {exc.code}"
        # 403/451 *used* to be called an egress verdict unconditionally, but a 403 can carry a
        # wall page (tieba answers 403 with a 2,410-byte 「百度安全验证」 body). Ask the body
        # first: if it matches a known wall, that is a content verdict and the caller should
        # not go rotating proxies.
        if exc.code in (403, 451):
            _decoded = body.decode("utf-8", "replace")[:20_000] if body else ""
            try:
                from . import research_egress_probe as _eg  # type: ignore[attr-defined]
            except Exception:  # noqa: BLE001
                try:
                    import research_egress_probe as _eg  # type: ignore[no-redef]
                except Exception:  # noqa: BLE001
                    _eg = None
            _walls = []
            if _eg is not None and _decoded:
                try:
                    _walls = _eg.detect_walls(_decoded)
                except Exception:  # noqa: BLE001
                    _walls = []
            if _walls:
                error_kind = "provider_wall"
            else:
                error_kind = "egress_blocked"
    except (urllib.error.URLError, OSError, ValueError, RuntimeError) as exc:
        error = f"{type(exc).__name__}: {exc}"[:300]
        error_kind = network_error_kind(error)
        return {"ok": False, "status": None, "body": "", "content_type": "",
                "final_url": url, "error": error, "error_kind": error_kind,
                "bytes": 0, "ms": int((time.monotonic() - started) * 1000),
                "proxy": bool(proxy)}
    if encoding == "gzip":
        try:
            body = gzip.decompress(body)
        except (OSError, zlib.error):
            pass
    # Do not trust the header alone: a body that starts with the gzip magic is compressed even
    # when Content-Encoding never said so. Measured on tieba's 403 -- the 1,236-byte body began
    # with \x1f\x8b, stayed compressed, and every wall check downstream saw mojibake.
    if isinstance(body, (bytes, bytearray)) and bytes(body[:2]) == b"\x1f\x8b":
        try:
            body = gzip.decompress(bytes(body))
        except (OSError, zlib.error):
            pass
    elif isinstance(body, str) and body[:2] == "\x1f\x8b":
        try:
            body = gzip.decompress(body.encode("latin-1", "ignore")).decode("utf-8", "replace")
        except (OSError, zlib.error, UnicodeDecodeError, ValueError):
            pass
    elif encoding == "deflate":
        try:
            body = zlib.decompress(body, -zlib.MAX_WBITS)
        except zlib.error:
            try:
                body = zlib.decompress(body)
            except zlib.error:
                pass
    text = _decode_body(body, content_type)
    ok = status is not None and 200 <= status < 300 and bool(text)
    return {
        "ok": ok,
        "status": status,
        "body": text,
        "content_type": content_type,
        "final_url": final_url,
        "error": "" if ok else (error or f"status {status}"),
        "error_kind": error_kind,
        "bytes": len(body),
        "ms": int((time.monotonic() - started) * 1000),
        "proxy": bool(proxy),
    }


def _is_private_target(url: str) -> bool:
    try:
        parsed = urllib.parse.urlsplit(url if "://" in url else "https://" + url)
        host = (parsed.hostname or "").strip().lower()
    except ValueError:
        return True
    if not host:
        return True
    if host == "localhost" or host.endswith((".local", ".internal", ".localhost")):
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return bool(address.is_private or address.is_loopback or address.is_link_local
                or address.is_reserved or address.is_multicast)


def _referer_for(url: str) -> str:
    try:
        parsed = urllib.parse.urlsplit(url)
    except ValueError:
        return "https://www.google.com/"
    if not parsed.scheme or not parsed.netloc:
        return "https://www.google.com/"
    return f"{parsed.scheme}://{parsed.netloc}/"


def _fetch_any(url: str, *, timeout: float, headers: dict | None, proxy: str | None,
               candidates: list, record: list, limit: int = 2) -> dict:
    """GET a mirror URL, rotating the egress identity when the *network* fails.

    A wall or a 4xx answer means we reached the mirror, so rotation stops there;
    only DNS/connect/TLS/timeout failures (or a proxy that cannot tunnel) are
    retried on the next egress.
    """
    last: dict = {}
    for egress in candidates[:max(1, limit)]:
        got = _http_get(url, timeout=timeout, headers=headers, proxy=egress["url"] or None)
        record.append({"egress": egress["name"], "source": egress["source"],
                       "url": url, "status": got.get("status"),
                       "ok": bool(got.get("ok")),
                       "error_kind": got.get("error_kind", ""),
                       "error": (got.get("error") or "")[:160]})
        last = got
        if got.get("status") is not None or got.get("ok"):
            return got
    return last


def _attempt(level: int, via: str, *, ok: bool = False, status=None, chars: int = 0,
             wall: str | None = None, error: str = "", ms: int = 0, **extra) -> dict:
    row = {"level": level, "via": via, "ok": bool(ok), "status": status,
           "chars": chars, "wall": wall, "error": error[:300] if error else "",
           "ms": ms}
    row.update(extra)
    return row


def _jina_failed_body(text: str) -> str:
    low = (text or "").lower()
    for marker in ("target url returned error", "maybe not yet fully loaded",
                   "warning: this page", "failed to fetch", "403 forbidden"):
        if marker in low[:800]:
            return marker
    return ""


def _mirror_failed_body(text: str) -> str:
    """Mirror-side refusal pages look like content but are not content.

    ``api.codetabs.com`` now answers anonymous callers with a
    ``keyless_legacy_url`` notice, and Wayback answers with its own 404 page.
    Treat both as a failed attempt instead of a 200-char "success".
    """
    low = (text or "").lower()[:600]
    for marker in ("keyless_legacy_url", "keyless", "legacy_url", "missing url",
                   "please provide a url", "invalid url", "upstream connect error",
                   "the wayback machine has not archived", "not archived",
                   "this url has been excluded from the wayback machine",
                   "no longer available", "proxy error", "could not be resolved",
                   "submitteddatamalformed", "unable to resolve host"):
        if marker in low:
            return marker
    return ""


def _extract_text(body: str, source: str = "html") -> str:
    """Turn one payload into reader text.

    * markdown/plain mirrors (jina) pass through untouched;
    * JSON passes through untouched;
    * HTML becomes visible text, and — because a JS pricing page hides its
      numbers in ``__NEXT_DATA__`` — the extracted price lines are appended as a
      ``[state_prices]`` block so 即梦/可灵 style pages stop returning "no body".
    """
    if not body:
        return ""
    if source in ("jina", "markdown", "json"):
        return body
    stripped = body.lstrip()
    if stripped[:1] in "{[":
        return body
    text = _visible_text(body)
    state = extract_json_state(body)
    if state.get("has_price"):
        payload = "\n".join(state["price_lines"][:60])
        text = (text + "\n\n[state_prices]\n" + payload).strip()
    return text


def _content_ok(text: str, want: str = "text") -> tuple[bool, str]:
    """Is this payload usable content (not a wall shell, not a 56-character stub)?"""
    if not text:
        return False, "empty_body"
    stripped = text.strip()
    if want == "json" and stripped[:1] in "{[":
        try:
            json.loads(stripped)
        except ValueError:
            pass
        else:
            return True, ""
    if stripped[:1] in "{[":
        try:
            json.loads(stripped)
        except ValueError:
            pass
        else:
            return (len(stripped) >= 40), ("too_short" if len(stripped) < 40 else "")
    vlen = visible_chars(text)
    if vlen < 120:
        return False, f"too_thin({vlen})"
    return True, ""


_HARD_WALLS = ("security_check", "captcha", "cf_challenge", "login_wall", "js_shell")


def _judge(got: dict, want: str, source: str) -> dict:
    """Classify one HTTP result into ``{usable, why, text, wall, status}``."""
    body = got.get("body") or ""
    status = got.get("status")
    wall = detect_wall(body, status)
    text = _extract_text(body, source)
    usable, why = _content_ok(text, want)
    if wall["wall"] in _HARD_WALLS and usable:
        usable, why = False, wall["wall"]
    if not got.get("ok") and got.get("status") is None:
        usable, why = False, got.get("error_kind") or got.get("error") or "network_error"
    return {"usable": bool(usable) and bool(got.get("ok")), "why": why, "text": text,
            "wall": wall["wall"], "status": status, "visible": wall["visible_chars"],
            "raw_chars": len(body)}


def fetch_with_bypass(url: str, *, want: str = "text", timeout: float = 20.0,
                      proxy: str | None = None, endpoints: dict | None = None,
                      allow_private: bool = False, max_levels: int = 6,
                      hosts: bool = True, rotate_egress: bool = True,
                      proxies: list | None = None, max_requests: int = 12,
                      log_skipped: bool = True,
                      extra_headers: dict | None = None) -> dict:
    """Fetch a page through the ladder, logging every level and every egress.

    Levels: ``direct`` -> ``json_state`` -> ``jina_reader`` -> ``wayback`` ->
    ``cors_proxies`` -> ``bing_cache``.  Before a level is abandoned for the
    *next* level, network-layer failures rotate the egress identity (explicit
    proxy -> system proxy -> pool) and degrade the host form (main -> m. ->
    mobi. -> api. -> share page), because "cannot reach" and "blocked" are
    different problems.

    When the host has a local proxy but no configured/system one, ``egress.detect_proxy``
    finds it (env -> Windows system proxy -> well-known local ports) and it is queued
    right after ``direct``. So the measured shape is ``direct -> proxy:7890``: the same
    URL, and a TLS EOF on the direct attempt stops being a platform verdict.
    ``egress_used`` / ``direct_error`` on the result say which exit produced the answer
    and what the first attempt died of. ``AWR_NO_EGRESS_RETRY=1`` disables the queued
    proxy entirely (tests and offline hosts).
    """
    targets = dict(DEFAULT_ENDPOINTS)
    if endpoints:
        targets.update(endpoints)
    attempts: list[dict] = []
    egress_attempts: list[dict] = []
    variant_rows: list[dict] = []
    reach = {"dns": None, "tls": None, "last_error": "", "error_kind": ""}
    result = {
        "ok": False, "url": url, "want": want, "text": "", "via": "",
        "attempts": attempts, "egress_attempts": egress_attempts,
        "url_variants": variant_rows, "wall": None, "stop_reason": "",
        "status": None, "chars": 0, "final_url": url, "levels_tried": 0,
        "reachability": reach, "egress_used": "direct", "direct_error": None,
    }
    # Which exit actually produced the answer (``direct`` / ``proxy:7890``), kept next to
    # the first transport failure so "exit interfered with" stays distinguishable from
    # "platform refused" in the receipt.
    egress_state = {"used": "direct", "direct_error": None}
    if _is_private_target(url) and not allow_private:
        attempts.append(_attempt(0, "guard", error="private_or_loopback_target",
                                 wall="ssrf_blocked"))
        result.update(wall="ssrf_blocked", stop_reason="SSRF_BLOCKED")
        return result

    budget = {"left": max(1, int(max_requests))}

    def spend() -> bool:
        if budget["left"] <= 0:
            return False
        budget["left"] -= 1
        return True

    headers = {"Referer": _referer_for(url)}
    if extra_headers:
        # Per-target headers win. Wikimedia is the case that forced this: its API answers
        # 429 to a browser-shaped UA and 200 to a descriptive bot UA, so the probe has to
        # be able to say who it is.
        headers.update({str(k): str(v) for k, v in extra_headers.items()})
    variants = url_variants(url, enabled=hosts)
    for row in variants:
        variant_rows.append({"url": row["url"], "kind": row["kind"], "note": row["note"],
                             "tried": False})
    candidates = egress_candidates(proxy) if rotate_egress else [
        {"name": "explicit" if proxy else "direct", "url": proxy or "", "source": "--proxy"}
    ]
    if proxies:
        for extra in proxies:
            if isinstance(extra, str) and extra:
                candidates.append({"name": "extra", "url": extra, "source": "proxies[]"})
    # direct -> proxy, L1 only, and *lazily*: the proxy is discovered only after a genuine
    # direct attempt died in transport (TLS EOF / reset / timeout / DNS). It is appended
    # after the direct candidate, so nothing opens through a proxy, no local port is probed
    # on a healthy host, and an HTTP answer (403/429/503) still stops the search.
    if candidates:
        # The exit that was tried *first* is the honest default when nothing answers
        # (an explicit --proxy is not "direct" just because it also failed).
        egress_state["used"] = _egress_label(candidates[0])

    def add_egress_fallback() -> None:
        if not rotate_egress or proxy or _egress is None or _egress.retry_disabled():
            return
        if result.get("egress_proxy"):
            return
        found = _egress.detect_proxy()
        if found["proxy"] and all(row["url"] != found["proxy"] for row in candidates):
            candidates.append({"name": _egress.proxy_label(found["proxy"]),
                               "url": found["proxy"], "source": found["source"]})
            result["egress_proxy"] = found["proxy"]
            result["egress_proxy_source"] = found["source"]

    html_cache = ""
    reached_status = None
    # The origin host's verdict is the honest one; degraded host forms (m./mobi.)
    # failing their DNS must not overwrite "origin refused the connection".
    origin_kind = ""

    def finish(via: str, text: str, status, final_url: str, raw_chars: int = 0) -> dict:
        result.update(ok=True, text=text, via=via, status=status,
                      chars=len(text), final_url=final_url or url,
                      wall=None, stop_reason="",
                      raw_chars=raw_chars or len(text),
                      egress_used=egress_state["used"],
                      direct_error=egress_state["direct_error"])
        if want == "json":
            try:
                result["json"] = json.loads(text)
            except ValueError:
                pass
        return result

    # -- level 1: direct, with egress rotation + host degradation -----------
    result["levels_tried"] = 1
    reached = False
    for variant in variants:
        if reached:
            break
        for row in variant_rows:
            if row["url"] == variant["url"]:
                row["tried"] = True
        index = 0
        while index < len(candidates) and index < 4:
            # ``candidates`` may grow while we walk it: a transport death on the direct
            # attempt injects the discovered proxy as the *next* exit.
            egress = candidates[index]
            index += 1
            if not spend():
                attempts.append(_attempt(1, f"direct[{variant['kind']}]",
                                         error="request_budget_exhausted",
                                         egress=egress["name"]))
                break
            got = _http_get(variant["url"], timeout=timeout, headers=headers,
                            proxy=egress["url"] or None)
            body = got.get("body") or ""
            kind = got.get("error_kind") or ""
            _reach_state(reach, kind, got.get("ok") or got.get("status") is not None)
            if kind:
                reach["error_kind"] = kind
                reach["last_error"] = got.get("error") or kind
                if variant["kind"] == "origin" and not origin_kind:
                    origin_kind = kind
            judged = _judge(got, want, "html")
            usable, why = judged["usable"], judged["why"]
            wall = {"wall": judged["wall"], "visible_chars": judged["visible"]}
            egress_attempts.append({
                "egress": egress["name"], "source": egress["source"],
                "variant": variant["kind"], "status": got.get("status"),
                "ok": bool(got.get("ok")), "error_kind": kind,
                "error": (got.get("error") or "")[:160],
            })
            attempts.append(_attempt(
                1, f"direct[{variant['kind']}]", ok=usable,
                status=got.get("status"), chars=len(body), wall=wall["wall"],
                error="" if usable else (kind or got.get("error") or why),
                ms=got.get("ms", 0), bytes=got.get("bytes", 0),
                egress=egress["name"], error_kind=kind,
                visible_chars=wall["visible_chars"]))
            if usable:
                egress_state["used"] = _egress_label(egress)
                return finish(f"direct[{variant['kind']}]", judged["text"],
                              got.get("status"), got.get("final_url"), len(body))
            if got.get("status") is None and not body and not egress["url"]:
                # The origin itself died in transport: remember the very first failure
                # before the proxy retry overwrites ``reach['last_error']``.
                if not egress_state["direct_error"]:
                    egress_state["direct_error"] = got.get("error") or kind
                # ... and this is exactly the moment to look for another exit. Same policy
                # as everywhere else: transport verdicts only, never an HTTP status.
                if _egress is not None and _egress.should_retry(kind):
                    add_egress_fallback()
            if got.get("status") is not None or body:
                # We *reached* the server; a wall will not be fixed by another
                # egress or another hostname, so stop the network search here.
                reached = True
                reached_status = got.get("status")
                if body and not html_cache:
                    html_cache = body
                    result["wall"] = wall["wall"]
                    result["status"] = got.get("status")
                if got.get("status") is not None:
                    # The peer answered (even with a wall): name the exit that got there.
                    egress_state["used"] = _egress_label(egress)
                break  # next host variant is pointless once an HTTP answer arrived
        # end egress loop

    # -- level 2: embedded JSON state (no extra network) --------------------
    if max_levels >= 2:
        state = {"ok": False, "text": "", "sources": [], "has_price": False, "chars": 0}
        if html_cache:
            state = extract_json_state(html_cache)
        state_ok = bool(state["text"].strip()) and (state["has_price"] or state["chars"] >= 60)
        attempts.append(_attempt(
            2, "json_state", ok=state_ok, status=reached_status,
            chars=state["chars"],
            wall=None if state_ok else (result["wall"] or "no_embedded_state"),
            error="" if state_ok else ("no_embedded_state" if not state["sources"]
                                       else "state_too_thin"),
            sources=state["sources"], has_price=state["has_price"],
            skipped=not bool(html_cache)))
        result["levels_tried"] = 2
        if state_ok:
            return finish("json_state:" + (state["sources"][0] if state["sources"] else "inline"),
                          state["text"], reached_status, url)

    if max_levels >= 3:
        # -- level 3: jina reader -------------------------------------------
        jina_url = targets["jina"].format(
            url=urllib.parse.quote(url, safe=":/?&=#%+@!$,;'()*[]~-._"))
        got = _fetch_any(jina_url, timeout=timeout, headers={"Accept": "text/plain",
                                                             "Referer": "https://r.jina.ai/"},
                         proxy=proxy, candidates=candidates, record=egress_attempts)
        body = got.get("body") or ""
        failure = _jina_failed_body(body) or _mirror_failed_body(body)
        judged = _judge(got, want, "jina")
        ok = judged["usable"] and not failure
        attempts.append(_attempt(3, "jina_reader", ok=ok, status=got.get("status"),
                                 chars=len(body), wall=judged["wall"],
                                 error="" if ok else (failure or got.get("error")
                                                      or judged["why"]),
                                 ms=got.get("ms", 0), error_kind=got.get("error_kind", "")))
        result["levels_tried"] = 3
        if ok:
            return finish("jina_reader", judged["text"], got.get("status"), jina_url, len(body))
        if "could not be resolved" in body.lower():
            # Jina resolves independently of this host: its 422 proves the
            # domain does not exist for anyone, so no mirror can rescue it.
            result.update(ok=False, text="", chars=0,
                          stop_reason="UNREACHABLE_DNS")
            reach["error_kind"] = "dns_fail"
            reach["dns"] = False
            return result

    if max_levels >= 4:
        # -- level 4: wayback ------------------------------------------------
        availability_url = targets["wayback_available"].format(
            url=urllib.parse.quote(url, safe=""))
        avail = _fetch_any(availability_url, timeout=timeout, headers=None, proxy=proxy,
                           candidates=candidates, record=egress_attempts)
        snapshot = ""
        if avail.get("ok"):
            try:
                payload = json.loads(avail.get("body") or "{}")
                snap = (payload.get("archived_snapshots") or {}).get("closest") or {}
                if snap.get("available"):
                    snapshot = str(snap.get("url") or "")
            except ValueError:
                snapshot = ""
        attempts.append(_attempt(4, "wayback:availability", ok=bool(snapshot),
                                 status=avail.get("status"), chars=len(avail.get("body") or ""),
                                 error="" if snapshot else (avail.get("error") or "no_snapshot"),
                                 error_kind=avail.get("error_kind", ""),
                                 snapshot=snapshot or None))
        if not snapshot:
            snapshot = targets["wayback_snapshot"].format(url=url)
        got = _fetch_any(snapshot, timeout=timeout, headers=headers, proxy=proxy,
                         candidates=candidates, record=egress_attempts)
        body = got.get("body") or ""
        failure = _mirror_failed_body(body)
        judged = _judge(got, want, "html")
        ok = judged["usable"] and not failure
        attempts.append(_attempt(4, "wayback:snapshot", ok=ok, status=got.get("status"),
                                 chars=len(body), wall=judged["wall"],
                                 error="" if ok else (failure or got.get("error")
                                                      or judged["why"]),
                                 ms=got.get("ms", 0), url=snapshot,
                                 error_kind=got.get("error_kind", "")))
        result["levels_tried"] = 4
        if ok:
            return finish("wayback", judged["text"], got.get("status"), snapshot, len(body))

    if max_levels >= 5:
        # -- level 5: public CORS proxies ------------------------------------
        result["levels_tried"] = 5
        for name, template in zip(("codetabs", "allorigins", "corsproxy"), targets["cors"]):
            if not spend():
                attempts.append(_attempt(5, f"cors_proxies:{name}",
                                         error="request_budget_exhausted"))
                break
            mirror = template.format(url=urllib.parse.quote(url, safe=""))
            got = _fetch_any(mirror, timeout=timeout, headers=None, proxy=proxy,
                             candidates=candidates, record=egress_attempts, limit=1)
            body = got.get("body") or ""
            failure = _mirror_failed_body(body)
            judged = _judge(got, want, "html")
            ok = judged["usable"] and not failure
            attempts.append(_attempt(5, f"cors_proxies:{name}", ok=ok,
                                     status=got.get("status"), chars=len(body),
                                     wall=judged["wall"],
                                     error="" if ok else (failure or got.get("error")
                                                          or judged["why"]),
                                     ms=got.get("ms", 0), url=mirror,
                                     error_kind=got.get("error_kind", "")))
            if ok:
                return finish(f"cors_proxies:{name}", judged["text"], got.get("status"),
                              mirror, len(body))

    if max_levels >= 6:
        # -- level 6: bing cache ---------------------------------------------
        mirror = targets["bing"].format(url=urllib.parse.quote(url, safe=""))
        got = _fetch_any(mirror, timeout=timeout, headers=None, proxy=proxy,
                         candidates=candidates, record=egress_attempts, limit=1)
        body = got.get("body") or ""
        failure = _mirror_failed_body(body)
        judged = _judge(got, want, "html")
        ok = judged["usable"] and not failure
        attempts.append(_attempt(6, "bing_cache", ok=ok, status=got.get("status"),
                                 chars=len(body), wall=judged["wall"],
                                 error="" if ok else (failure or got.get("error")
                                                      or judged["why"]),
                                 ms=got.get("ms", 0), url=mirror,
                                 error_kind=got.get("error_kind", "")))
        result["levels_tried"] = 6
        if ok:
            return finish("bing_cache", judged["text"], got.get("status"), mirror, len(body))

    kind = origin_kind or reach.get("error_kind") or ""
    if kind:
        reach["error_kind"] = kind
    result.update(ok=False, text="", chars=0,
                  egress_used=egress_state["used"],
                  direct_error=egress_state["direct_error"])
    if kind and not result["wall"]:
        result["stop_reason"] = {
            "dns_fail": "UNREACHABLE_DNS",
            "tls_error": "UNREACHABLE_TLS",
            "connect_refused": "UNREACHABLE_CONNECT",
            "connect_reset": "UNREACHABLE_CONNECT",
            "timeout": "UNREACHABLE_TIMEOUT",
            "unreachable": "UNREACHABLE_NETWORK",
            "proxy_error": "EGRESS_BLOCKED",
            "egress_blocked": "EGRESS_BLOCKED",
        }.get(kind, "UNREACHABLE_NETWORK")
        if egress_state["direct_error"] and any(
                str(row.get("egress") or "").startswith("proxy") for row in egress_attempts):
            # Direct died AND the proxy retry died too. The stop_reason vocabulary stays
            # canonical; this flag says both exits were tried before calling it unreachable.
            result["both_egress_failed"] = True
    else:
        result["stop_reason"] = wall_stop_reason(result["wall"]) or "NO_DATA"
    return result


GENERAL_ANTIBOT_PLANS = {
    "cloudflare_or_captcha": ["scrapling_stealth_solve", "cloakbrowser", "crawl4ai", "browser_render", "jina_reader"],
    "datadome_or_perimeterx": ["curl_impersonate", "scrapling_stealth_solve", "cloakbrowser", "crawl4ai", "browser_render"],
    "akamai_or_tls": ["curl_impersonate", "scrapling_stealth", "cloakbrowser", "crawl4ai", "browser_render"],
    "js_shell": ["crawl4ai", "scrapling_stealth", "cloakbrowser", "browser_render", "jina_reader"],
    "login_wall": ["curl_impersonate", "scrapling_stealth", "cloakbrowser", "crawl4ai", "jina_reader"],
    "rate_limited": ["curl_impersonate", "jina_reader", "fetch_fallback"],
    "region_or_redirect": ["egress_route", "jina_reader", "fetch_fallback"],
    "api_signature": ["browser_render", "scrapling_stealth_solve", "cloakbrowser", "crawl4ai"],
    "unknown": ["curl_impersonate", "scrapling_stealth", "cloakbrowser", "crawl4ai", "browser_render", "jina_reader"],
}


def classify_anti_bot_wall(body: str, wall: str | None = None, status: int | None = None) -> str:
    """Classify generic anti-bot vendors/mechanisms from real page bytes."""
    low = (body or "").lower()
    # Pure signed-API / anti-bot JS challenge families need real JS execution.
    if any(x in low for x in ("x-s", "x-t", "a_bogus", "x-gorgon", "x-khronos", "mstoken",
                              "verifyfp", "x-signature", "h5st", "x-argus", "x-ladon",
                              "signature invalid", "invalid signature", "签名错误", "签名验证")):
        return "api_signature"
    if status == 451 or any(x in low for x in (
            "not available in your country", "not available in your region", "geo-block",
            "geo blocked", "region restricted", "unavailable in your region", "国家/地区", "地区限制", "仅限.*地区")):
        return "region_or_redirect"
    if any(x in low for x in ("turnstile", "cf-challenge", "cloudflare", "just a moment", "checking your browser", "__cf_chl")):
        return "cloudflare_or_captcha"
    if any(x in low for x in ("datadome", "geo.captcha-delivery", "captchadelivery")):
        return "datadome_or_perimeterx"
    if any(x in low for x in ("_px", "px-captcha", "perimeterx", "human error", "access to this page has been denied")):
        return "datadome_or_perimeterx"
    if any(x in low for x in ("akamai", "ak_bmsc", "_abck", "bm-verify")):
        return "akamai_or_tls"
    if wall == "js_shell":
        return "js_shell"
    if wall in ("login_wall", "security_check") and any(x in low for x in ("sign in", "log in", "登录", "注册")):
        return "login_wall"
    if status == 429 or any(x in low for x in ("too many requests", "rate limit", "访问过于频繁")):
        return "rate_limited"
    if wall in ("cf_challenge", "captcha"):
        return "cloudflare_or_captcha"
    return "unknown"


def anti_bot_fetch(url: str, *, wall: str | None = None, timeout: float = 45.0,
                   proxy: str | None = None, out_dir: str | None = None,
                   body_hint: str = "", status: int | None = None) -> dict:
    """Run the generic wall-type -> built-in tool chain and return first usable text.

    Not platform-specific: any page can enter this ladder. Every attempted tool and
    its rc/bytes/error is recorded; the first usable text wins.
    """
    import subprocess, tempfile, sys
    runtime = Path(__file__).resolve().parent.parent / "scripts" / "runtime"
    root = Path(out_dir or tempfile.mkdtemp(prefix="awr-antibot-"))
    root.mkdir(parents=True, exist_ok=True)
    category = classify_anti_bot_wall(body_hint, wall, status)
    plan = GENERAL_ANTIBOT_PLANS[category]
    attempts = []
    proxy_args = ["--proxy", proxy] if proxy else []
    for tool in plan:
        d = root / ("tool-" + tool); d.mkdir(parents=True, exist_ok=True)
        t = max(15, min(int(timeout), 180))
        run_timeout = t
        if tool == "egress_route":
            script = runtime / "research_public_egress_route.py"
            cmd = [sys.executable, "-B", str(script), "--url", url, "--output-dir", str(d), "--timeout", str(min(t, 30))]
            if proxy: cmd += ["--proxy", proxy]
        elif tool == "curl_impersonate":
            script = runtime / "research_curl_impersonate.py"
            cmd = [sys.executable, "-B", str(script), url, "--json", "--timeout", str(min(t, 60)), "--output-dir", str(d)]
        elif tool in ("scrapling_stealth", "scrapling_stealth_solve"):
            script = runtime / "research_scrapling.py"
            if tool.endswith("_solve"):
                t = max(t, 150); run_timeout = t + 15
            cmd = [sys.executable, "-B", str(script), "--url", url, "--output-dir", str(d), "--mode", "stealth", "--timeout", str(t)]
            if tool.endswith("_solve"):
                cmd.append("--solve-cloudflare"); run_timeout = t + 15
        elif tool == "cloakbrowser":
            script = runtime / "research_cloakbrowser.py"
            cmd = [sys.executable, "-B", str(script), "--url", url, "--output-dir", str(d), "--timeout", str(t), *proxy_args]
        elif tool == "crawl4ai":
            script = runtime / "research_crawl4ai.py"
            cmd = [sys.executable, "-B", str(script), url, "--json", "--timeout", str(min(t, 90))]
        elif tool == "browser_render":
            script = runtime / "research_browser_render.py"
            cmd = [sys.executable, "-B", str(script), url, "--json", "--save", str(d / "rendered.html"), "--timeout", str(min(t, 60))]
        elif tool == "jina_reader":
            script = runtime / "research_jina_reader.py"
            cmd = [sys.executable, "-B", str(script), "https://r.jina.ai/" + url]
        elif tool == "fetch_fallback":
            script = runtime / "research_fetch_fallback.py"
            cmd = [sys.executable, "-B", str(script), url, "--want", "text", "--timeout", str(min(t, 60))]
        else:
            continue
        if not script.is_file():
            attempts.append({"tool": tool, "ok": False, "error": "script_missing"}); continue
        started = time.monotonic()
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  timeout=run_timeout, cwd=str(runtime.parent.parent))
        except Exception as exc:  # noqa: BLE001
            attempts.append({"tool": tool, "ok": False, "error": type(exc).__name__}); continue
        elapsed = int((time.monotonic() - started) * 1000)
        text = ""
        # Prefer explicit JSON stdout fields, then any receipt JSON in output dir.
        try:
            payload = json.loads(proc.stdout.strip())
            for key in ("text", "markdown", "content", "body", "html", "result"):
                v = payload.get(key)
                if isinstance(v, str) and len(v) > len(text): text = v
        except Exception:
            text = proc.stdout or ""
        if len(text) < 300:
            for fp in sorted(d.glob("*.json")):
                try:
                    obj = json.loads(fp.read_text(encoding="utf-8", errors="replace"))
                    stack = [obj]
                    while stack:
                        cur = stack.pop()
                        if isinstance(cur, dict):
                            for key in ("text", "markdown", "content", "body", "html", "clean_text"):
                                v = cur.get(key)
                                if isinstance(v, str) and len(v) > len(text): text = v
                            stack.extend(cur.values())
                        elif isinstance(cur, list): stack.extend(cur)
                except Exception:
                    pass
        # Challenge/error pages put their marker near the top. Do not reject a
        # successfully solved page just because its article links to Cloudflare docs.
        headtxt = text.strip()[:900].lower()
        error_page = any(m in headtxt for m in (
            "error code 522", "error 521", "error 524", "connection timed out",
            "origin is unreachable", "web server is down", "just a moment",
            "checking your browser", "enable javascript and cookies", "access denied",
            "attention required", "sorry, you have been blocked",
            "正在进行安全验证", "请稍候", "verify you are human", "verify you are human",
            "www.cloudflare.com?utm_source=challenge"))
        usable = bool(text.strip()) and len(text.strip()) > 250 and not error_page
        attempts.append({"tool": tool, "ok": usable, "returncode": proc.returncode,
                         "bytes": len(text), "chars": len(text.strip()), "elapsed_ms": elapsed,
                         "error": "" if usable else (proc.stderr or "")[:200]})
        if usable:
            return {"ok": True, "via": "antibot:" + tool, "category": category, "text": text,
                    "attempts": attempts, "plan": plan}
    return {"ok": False, "via": "", "category": category, "text": "", "attempts": attempts, "plan": plan}


# --- subtitles (bilibili / youtube) ---------------------------------------

def _bilibili_ids(url: str) -> tuple[str, str]:
    match = re.search(r"(BV[0-9A-Za-z]{10})", url or "")
    if match:
        return "bvid", match.group(1)
    match = re.search(r"/video/av(\d+)", url or "")
    if match:
        return "aid", match.group(1)
    return "", ""


def _youtube_id(url: str) -> str:
    match = re.search(r"(?:v=|youtu\.be/|/shorts/|/embed/)([0-9A-Za-z_-]{11})", url or "")
    return match.group(1) if match else ""


def fetch_subtitle(url: str, *, timeout: float = 15.0, proxy: str | None = None) -> dict:
    """Best-effort subtitle text for a Bilibili or YouTube video URL.

    ``status`` is ``ok`` / ``no_subtitle`` / ``blocked`` / ``unsupported`` and
    ``fallback`` names what to read instead when a video ships no captions.
    """
    try:
        host = (urllib.parse.urlsplit(
            url if "://" in url else "https://" + url).hostname or "").lower()
    except ValueError:
        host = ""
    attempts: list[dict] = []
    payload = {"ok": False, "status": "unsupported", "via": "", "lang": "",
               "text": "", "chars": 0, "attempts": attempts,
               "fallback": ["assistant", "danmaku"]}
    if "bilibili.com" in host or "b23.tv" in host:
        kind, ident = _bilibili_ids(url)
        if not ident:
            payload.update(status="unsupported", via="bilibili:id_not_found")
            return payload
        headers = {"Referer": url}
        view_url = (f"https://api.bilibili.com/x/web-interface/view?bvid={ident}"
                    if kind == "bvid" else
                    f"https://api.bilibili.com/x/web-interface/view?aid={ident}")
        view = _http_get(view_url, timeout=timeout, proxy=proxy, headers=headers)
        aid = cid = ""
        if view.get("ok"):
            try:
                data = json.loads(view.get("body") or "{}").get("data") or {}
                aid = str(data.get("aid") or "")
                pages = data.get("pages") or []
                cid = str((pages[0].get("cid") if pages else data.get("cid")) or "")
            except (ValueError, AttributeError, IndexError):
                pass
        attempts.append(_attempt(1, "bilibili:view", ok=bool(aid and cid),
                                 status=view.get("status"),
                                 error="" if aid and cid else (view.get("error") or "no_cid"),
                                 aid=aid or None, cid=cid or None,
                                 error_kind=view.get("error_kind", "")))
        found: list[str] = []
        for level, endpoint in enumerate((
            "https://api.bilibili.com/x/player/v2?aid={aid}&cid={cid}",
            "https://api.bilibili.com/x/player/wbi/v2?aid={aid}&cid={cid}",
        ), start=2):
            if not (aid and cid):
                break
            got = _http_get(endpoint.format(aid=aid, cid=cid), timeout=timeout,
                            proxy=proxy, headers=headers)
            subtitles: list[dict] = []
            if got.get("ok"):
                try:
                    data = json.loads(got.get("body") or "{}").get("data") or {}
                    subtitles = ((data.get("subtitle") or {}).get("subtitles") or [])
                except ValueError:
                    subtitles = []
            attempts.append(_attempt(level, "bilibili:player_v2", ok=bool(subtitles),
                                     status=got.get("status"), chars=len(subtitles),
                                     error="" if subtitles else (got.get("error")
                                                                 or "no_subtitle_tracks"),
                                     error_kind=got.get("error_kind", "")))
            if not subtitles:
                continue
            for track in subtitles:
                track_url = str(track.get("subtitle_url") or "")
                if track_url.startswith("//"):
                    track_url = "https:" + track_url
                if not track_url:
                    continue
                body = _http_get(track_url, timeout=timeout, proxy=proxy, headers=headers)
                if not body.get("ok"):
                    attempts.append(_attempt(level, f"bilibili:subtitle_json({track.get('lan')})",
                                             ok=False, status=body.get("status"),
                                             error=body.get("error") or "fetch_failed"))
                    continue
                try:
                    rows = json.loads(body.get("body") or "{}").get("body") or []
                except ValueError:
                    rows = []
                text = "\n".join(str(row.get("content") or "").strip() for row in rows
                                 if isinstance(row, dict)).strip()
                attempts.append(_attempt(level, f"bilibili:subtitle_json({track.get('lan')})",
                                         ok=bool(text), status=body.get("status"),
                                         chars=len(text),
                                         error="" if text else "empty_track"))
                if text:
                    found.append(text)
            if found:
                payload.update(ok=True, status="ok", via="bilibili:player_v2",
                               lang=str(subtitles[0].get("lan") or ""),
                               text="\n".join(found)[:200_000])
                payload["chars"] = len(payload["text"])
                payload["fallback"] = []
                return payload
        # An empty track list on an answered player/v2 call means "this video has
        # no anonymous captions", not "we were blocked" — say which one it is.
        answered = any(row.get("status") == 200 for row in attempts)
        payload.update(status="no_subtitle" if answered else "blocked",
                       via="bilibili:player_v2")
        return payload

    video_id = _youtube_id(url)
    if "youtube.com" in host or "youtu.be" in host:
        if not video_id:
            payload.update(status="unsupported", via="youtube:id_not_found")
            return payload
        page = _http_get(f"https://www.youtube.com/watch?v={video_id}", timeout=timeout,
                         proxy=proxy, headers={"Referer": "https://www.youtube.com/"})
        tracks: list[dict] = []
        if page.get("ok"):
            match = re.search(r'"captionTracks":\s*(\[.*?\])', page.get("body") or "", re.S)
            if match:
                try:
                    tracks = json.loads(match.group(1))
                except ValueError:
                    tracks = []
        attempts.append(_attempt(1, "youtube:watch_page", ok=bool(tracks),
                                 status=page.get("status"), chars=len(tracks),
                                 error="" if tracks else (page.get("error")
                                                          or "no_caption_tracks")))
        for track in tracks[:3]:
            base = str(track.get("baseUrl") or "")
            if not base:
                continue
            got = _http_get(base, timeout=timeout, proxy=proxy,
                            headers={"Referer": f"https://www.youtube.com/watch?v={video_id}"})
            text = re.sub(r"<[^>]+>", " ", got.get("body") or "")
            text = _html.unescape(_WS_RE.sub(" ", text)).strip()
            attempts.append(_attempt(2, f"youtube:timedtext({track.get('languageCode')})",
                                     ok=bool(text), status=got.get("status"), chars=len(text),
                                     error="" if text else "empty_track"))
            if text:
                payload.update(ok=True, status="ok", via="youtube:timedtext",
                               lang=str(track.get("languageCode") or ""),
                               text=text[:200_000], fallback=[])
                payload["chars"] = len(payload["text"])
                return payload
        payload.update(status="no_subtitle", via="youtube:watch_page")
        return payload

    payload.update(status="unsupported", via="unsupported_host")
    return payload


# ---------------------------------------------------------------------------
# C. platform fallback chains
# ---------------------------------------------------------------------------

_SCRIPT_CACHE: dict[str, bool] = {}


def scripts_dir() -> Path:
    return PKG_ROOT / "scripts"


def script_available(name: str) -> bool:
    if not name:
        return False
    if name not in _SCRIPT_CACHE:
        direct = scripts_dir() / name
        _SCRIPT_CACHE[name] = direct.is_file() or next(scripts_dir().rglob(name), None) is not None
    return _SCRIPT_CACHE[name]


def _route(name: str, kind: str, target: str, note: str, needs=("text",),
           requires: str = "", **extra) -> dict:
    row = {"route": name, "kind": kind, "target": target, "note": note,
           "needs": list(needs)}
    if requires:
        row["requires"] = requires
    row.update(extra)
    return row


def _adapter_route(name: str, preferred: str, alternatives: tuple[str, ...],
                   note: str, needs=("text",), **extra) -> dict:
    """Pick the first adapter that actually exists; record what was missing."""
    candidates = (preferred,) + tuple(alternatives)
    chosen = next((script for script in candidates if script_available(script)), "")
    missing = [script for script in candidates if not script_available(script)]
    row = _route(name, "adapter", chosen or preferred, note, needs, **extra)
    row["missing"] = missing
    if missing:
        row["note"] = (note + f"（缺失：{', '.join(missing)}；实际用 {chosen or '无'}）").strip()
    if not chosen:
        row["available"] = False
    return row


def _static_chain(key: str) -> tuple[list[dict], bool]:
    """The hand-written chain for one platform, plus "was it platform-specific".

    Kept as the *fallback* for :func:`platform_fallbacks`: when the endpoint
    table (``platform_endpoints.ENDPOINTS``) is missing or has no entry for this
    platform, this is still the answer.
    """
    chains: dict[str, list[dict]] = {
        "wechat": [
            _route("wechat_mp_direct", "http",
                   "https://mp.weixin.qq.com/s?__biz={biz}&mid={mid}&idx={idx}&sn={sn}",
                   "公众号正文对匿名公开：直接 GET 原始 /s 链接，绕开搜索页的验证墙",
                   ("text",)),
            _adapter_route("wechat_mp_article", "research_wechat_mp_article.py",
                           ("research_wechat_index_body.py",),
                           "正文适配器：文章 HTML → 标题/作者/正文/发布时间", ("text",)),
            _adapter_route("wechat_search_sogou", "research_sogou_wechat.py",
                           ("research_wechat_message_digest.py",),
                           "搜狗微信关键词检索；验证码/反爬时下游切百度微信与公共索引", ("search", "text")),
            _adapter_route("wechat_search_baidu", "research_wechat_search_baidu.py",
                           ("research_wechat_search.py",),
                           "百度微信搜索：搜狗验证码时切换第二搜索源", ("search", "text")),
            _adapter_route("wechat_search_multi", "research_wechat_search_multi.py",
                           (), "微信多引擎公共索引汇总（sogou/百度/bing 交叉回退）", ("search", "text")),
            _adapter_route("wechat_index_body", "research_wechat_index_body.py",
                           ("research_wechat_mp_article.py",),
                           "索引页/正文兜底（缓存页与镜像正文）", ("text",)),
            _route("wechat_jina", "mirror", "https://r.jina.ai/{url}",
                   "r.jina.ai 渲染代理：直取被安全检测挡住的公众号文章", ("text",)),
            _route("wechat_mp_comments", "client_bridge", "research_wechat_mp_comments.py",
                   "评论需要微信会话（客户端桥）才能读到；匿名链到此为止",
                   ("comments",), requires="client_bridge_required"),
        ],
        "weibo": [
            _route("weibo_mobile_api", "http",
                   "https://m.weibo.cn/api/container/getIndex?type=uid&value={uid}",
                   "移动端 m.weibo.cn 公开容器接口：不要 cookie，先取 statuses",
                   ("text", "comments")),
            _adapter_route("weibo_light", "research_weibo_light.py",
                           ("research_weibo_visitor_boundary.py",),
                           "匿名轻量正文/转发窗口（research_weibo_public.py 不存在）", ("text",)),
            _adapter_route("weibo_pc_search", "research_weibo_pc_search.py",
                           ("research_weibo_new_param_probe.py",),
                           "PC 搜索窗口（research_weibo_search.py 不存在，已降级）", ("search",)),
            _adapter_route("weibo_comments", "research_weibo_comments.py",
                           ("research_weibo_sdk_replies.py",),
                           "评论窗口：visitor cookie 适配器自动取；深翻会撞 LOGIN_REQUIRED",
                           ("comments",)),
            _route("weibo_jina", "mirror", "https://r.jina.ai/{url}",
                   "r.jina.ai 读 m.weibo.cn 详情页，绕开 PC 端登录弹窗", ("text",)),
            _adapter_route("weibo_session_deep", "research_weibo_session_deep.py",
                           ("research_weibo_service_gate_1787.py",),
                           "超过匿名上限后的深翻，需要本人会话", ("comments",),
                           requires="authorized_session"),
        ],
        "zhihu": [
            _adapter_route("zhihu_question_corpus", "research_zhihu_question_answer_corpus.py",
                           ("research_zhihu_salt_market.py",),
                           "问题→回答→公开评论语料（tardis 适配器不存在，已降级）",
                           ("text", "comments")),
            _adapter_route("zhihu_answer_comments", "research_zhihu_answer_comments.py",
                           ("research_zhihu_article_comments.py",), "单回答评论窗口",
                           ("comments",)),
            _route("zhihu_jina", "mirror", "https://r.jina.ai/{url}",
                   "r.jina.ai 渲染知乎详情页：绕过 403 与「安全验证」", ("text",)),
            _route("zhihu_api_x_zse", "http",
                   "https://www.zhihu.com/api/v4/questions/{qid}/answers?include=content",
                   "公开 api.zhihu.com 需要 x-zse-93/x-zse-96 签名；尽力尝试，签名取自内联脚本",
                   ("text",), requires="x-zse-93"),
            _adapter_route("zhihu_proxy_window", "research_zhihu_proxy_window_1793.py",
                           ("research_zhihu_salt_market.py",),
                           "出口代理窗口：换 IP 后重试同一条匿名链", ("text",), requires="proxy"),
        ],
        "xiaohongshu": [
            _adapter_route("xhs_ssr_state", "research_xhs_ssr_state.py",
                           ("research_xhs_ssr_note.py",),
                           "页面 SSR 里的 __INITIAL_STATE__ 直出正文，不调评论接口", ("text",)),
            _adapter_route("xhs_dom_full", "research_xhs_dom_full.py",
                           ("research_xhs_browser.py",), "完整 DOM 渲染（需要浏览器运行时）",
                           ("text",), requires="browser"),
            _route("xhs_note_api", "http",
                   "https://edith.xiaohongshu.com/api/sns/web/v1/feed",
                   "笔记详情 API：必须带 xsec_token + xsec_source，缺参数一律 404",
                   ("text", "comments"), requires_params=["xsec_token", "xsec_source"]),
            _adapter_route("xhs_comments_guest", "research_xhs_comments_guest.py",
                           ("research_xhs_rednote_comments.py",),
                           "游客评论窗口（同样依赖 xsec_token）", ("comments",),
                           requires_params=["xsec_token", "xsec_source"]),
            _route("xhs_jina", "mirror", "https://r.jina.ai/{url}",
                   "r.jina.ai 读带 token 的笔记页", ("text",)),
        ],
        "douyin": [
            _adapter_route("douyin_video", "research_douyin_video.py",
                           ("research_douyin_video_media.py",), "分享页/详情接口正文与元数据",
                           ("text",)),
            _adapter_route("douyin_abogus", "research_douyin_abogus.py",
                           ("research_douyin_browser_api.py",),
                           "a_bogus 签名本地生成后直连评论接口（签名不需要登录）",
                           ("comments",), requires="a_bogus"),
            _route("douyin_share_page", "share",
                   "https://www.iesdouyin.com/share/video/{video_id}/",
                   "免签分享页：SSR 里带 desc/统计/封面，绕开 a_bogus", ("text",)),
            _adapter_route("douyin_reply_tree", "research_douyin_complete_reply_tree.py",
                           ("research_douyin_reply_tree_sfkj.py",),
                           "评论全树（需要 a_bogus 或分享页 aweme_id）", ("comments",)),
        ],
        "bilibili": [
            _adapter_route("bilibili_wbi_search", "research_bilibili_wbi_search.py", (),
                           "WBI 签名搜索：关键词→视频列表", ("search",)),
            _adapter_route("bilibili_wbi_comments", "research_bilibili_wbi_comments.py",
                           ("research_bilibili_wbi_typed_comments.py",),
                           "WBI 评论窗口（根评+子回复）", ("comments",)),
            _adapter_route("bilibili_article_wbi_tree", "research_bilibili_article_wbi_tree.py",
                           (), "专栏文章全树", ("text",)),
            _route("bilibili_subtitle", "http",
                   "https://api.bilibili.com/x/player/v2?aid={aid}&cid={cid}",
                   "字幕：player/v2 → subtitle.subtitles[].subtitle_url → JSON body[].content",
                   ("text",), requires_params=["aid", "cid"]),
            _route("bilibili_subtitle_fallback", "adapter", "research_bilibili_danmaku_corpus.py",
                   "无字幕时回退弹幕语料或助手转写", ("text",)),
            _route("bilibili_mobile", "share", "https://m.bilibili.com/video/{bvid}",
                   "移动端 play 页，PC 端风控不生效时可用", ("text",)),
        ],
        "youtube": [
            _adapter_route("youtube_ytdlp_watch", "research_youtube_video.py", (),
                           "yt-dlp 多客户端回退（web_embedded/tv_embedded/android_vr）：登录墙/机器人验证下取视频元数据", ("text",)),
            _route("youtube_embedded", "http", "https://www.youtube.com/embed/{vid}",
                   "嵌入播放页，绕过主站未登录/consent 拦截读取视频信息", ("text",)),
            _route("youtube_jina", "mirror", "https://r.jina.ai/{url}",
                   "Jina 渲染代理读取被登录墙拦住的主站页面", ("text",)),
        ],
        "tieba": [
            _adapter_route("tieba_aiotieba", "research_tieba_aiotieba.py", (), "贴吧公开 JSON 主路线", ("text", "search")),
            _adapter_route("tieba_visible_html", "research_visible_tieba.py", (), "贴吧被风控/需登录时回退可见 HTML 帖子", ("text", "search")),
            _route("tieba_jina", "mirror", "https://r.jina.ai/{url}", "贴吧页面渲染镜像", ("text",)),
        ],
        "baidu_map": [
            _adapter_route("baidu_map_places", "research_baidu_map_places.py", (), "百度地图 POI 主路线", ("text", "search")),
            _adapter_route("amap_search_browser", "research_amap_search_browser.py", (), "reCAPTCHA/风控时切换高德地图 POI 浏览搜索交叉取证", ("text", "search")),
            _adapter_route("baidu_map_comments", "research_baidu_map_comments.py", (), "百度地图评论回退", ("comments",)),
        ],
        "instagram": [
            _adapter_route("instagram_search", "research_instagram_search.py", (), "Instagram 公共索引搜索（Yahoo 被挡时自动切换 360）", ("search",)),
            _adapter_route("instagram_ssr_comments", "research_instagram_ssr_comments.py", (), "Instagram SSR/浏览器渲染回退", ("text", "comments")),
        ],
        "dianping": [
            _adapter_route("dianping_search", "research_dianping_search.py", (), "点评公共索引搜索（360 被挡时自动切换 Yahoo）", ("search",)),
            _adapter_route("dianping_shop", "research_dianping_shop.py", (), "点评公开 shop.bin 页面回退", ("text",)),
        ],
        "xueqiu": [
            _adapter_route("xueqiu_public", "research_xueqiu.py", (), "行情/搜索主路线（Tencent 被挡时自动回退新浪行情）", ("text", "search")),
        ],
    }

    generic = [
        _route("generic_http_ladder", "http", "{url}",
               "任意公开网页：direct → json_state → jina → wayback → cors → bing cache",
               ("text",)),
        _route("generic_mobile", "share", "m.{url}",
               "主域不可达时降级移动端域名", ("text",)),
        _route("generic_jina", "mirror", "https://r.jina.ai/{url}",
               "r.jina.ai 渲染代理", ("text",)),
        _route("generic_wayback", "mirror", "https://web.archive.org/web/2025/{url}",
               "Wayback 快照（可拿到被删/被墙的历史正文）", ("text",)),
    ]

    if key in chains:
        chain = list(chains[key]) + [row for row in generic if row["kind"] in ("mirror", "share")]
        return chain, True
    return list(generic), False


def _endpoint_module():
    """``agent_wholly_reach.platform_endpoints`` or ``None`` when not shipped."""
    try:
        from . import platform_endpoints as module  # type: ignore[import-not-found]
    except Exception:  # noqa: BLE001 - slim installs may drop the module
        try:
            import platform_endpoints as module  # type: ignore[import-not-found]
        except Exception:  # noqa: BLE001
            return None
    return module


# Endpoint ``serves`` values that map onto a kernel row's ``needs`` vocabulary.
_SERVE_NEEDS = {"text": "text", "comments": "comments", "search": "search",
                "cookie": "cookie", "asset": "text"}
# Needs no URL juggling can satisfy; they are capabilities, not parameters.
_CAPABILITY_NEEDS = ("js_runtime", "browser", "session", "visitor_cookie",
                     "proxy_egress", "mobile_ua")


def _endpoint_row(ep: dict) -> dict:
    """One ``platform_endpoints`` rung, shaped like a kernel route row.

    The legacy row contract (``route``/``kind``/``target``/``note``) is what
    ``cli.py`` prints, so every endpoint rung carries it too; the endpoint's own
    provenance (level/confidence/source/checked_at) rides along as extra keys.
    """
    url = str(ep.get("url") or "")
    name = str(ep.get("name") or "")
    if "r.jina.ai" in url:
        kind = "mirror"
    elif "share/" in url or "v.douyin.com" in url:
        kind = "share"
    else:
        kind = "http"
    serves = [s for s in (ep.get("serves") or []) if s in _SERVE_NEEDS]
    needs = [_SERVE_NEEDS[s] for s in serves] or ["text"]
    capabilities = [n for n in (ep.get("needs") or []) if n in _CAPABILITY_NEEDS]
    params = [n for n in (ep.get("needs") or []) if n not in _CAPABILITY_NEEDS]
    note = " ".join(part for part in (
        f"[{ep.get('confidence', 'hypothesis')}]",
        f"L{ep.get('level', '?')}",
        str(ep.get("parse") or "")[:120],
        str(ep.get("note") or ""),
    ) if part).strip()
    row = _route(
        name, kind, url, note,
        needs=needs,
        requires=",".join(capabilities),
        level=ep.get("level"),
        confidence=ep.get("confidence", "hypothesis"),
        source=ep.get("source", ""),
        checked_at=ep.get("checked_at", ""),
        method=ep.get("method", "GET"),
        returns=ep.get("returns", ""),
        endpoint_headers=dict(ep.get("headers") or {}),
        requires_params=params,
        kernel_route=ep.get("kernel_route", ""),
        evidence=ep.get("evidence", ""),
    )
    if not row.get("requires"):
        row.pop("requires", None)
    return row


def _endpoint_rows(platform: str, need: str) -> list[dict]:
    """Kernel rows from the endpoint table; ``[]`` when the table says nothing."""
    module = _endpoint_module()
    if module is None:
        return []
    try:
        chain = module.endpoint_chain(platform, need)
    except Exception:  # noqa: BLE001 - a broken table must never break the chain
        return []
    return [_endpoint_row(ep) for ep in (chain or [])]


def _merge_endpoint_chain(legacy: list[dict], endpoints: list[dict],
                          platform_specific: bool) -> list[dict]:
    """Enrich the static chain with real endpoints instead of replacing it.

    * A rung that names a legacy ``kernel_route`` upgrades that row in place, so
      ordering guarantees already promised to callers stay intact.
    * Extra rungs land next to their anchor, cookie bootstraps go first, and the
      rest sit before the first mirror (mirrors stay last-resort).
    """
    if not endpoints:
        return legacy
    if not platform_specific:
        # No hand-written chain for this platform: the endpoint table *is* the
        # platform chain; the generic ladder stays behind it.
        return list(endpoints) + list(legacy)
    index = {row["route"]: pos for pos, row in enumerate(legacy)}
    anchored: dict[str, dict] = {}
    after: dict[str, list[dict]] = {}
    fresh: list[dict] = []
    for row in endpoints:
        anchor = str(row.get("kernel_route") or "")
        if anchor and anchor in index and anchor not in anchored:
            anchored[anchor] = row
        elif anchor and anchor in index:
            after.setdefault(anchor, []).append(row)
        else:
            fresh.append(row)
    merged: list[dict] = []
    for row in legacy:
        out = dict(row)
        ep = anchored.get(row["route"])
        if ep:
            out.update({
                "level": ep.get("level"),
                "confidence": ep.get("confidence"),
                "source": ep.get("source"),
                "checked_at": ep.get("checked_at"),
                "endpoint": ep["route"],
                "endpoint_url": ep.get("target"),
                "method": ep.get("method"),
                "returns": ep.get("returns"),
                "headers": ep.get("endpoint_headers") or {},
                "requires_params": ep.get("requires_params") or [],
                "evidence": ep.get("evidence", ""),
                "note": " ｜ ".join(part for part in (row.get("note", ""), ep.get("note", ""))
                                   if part),
            })
            if ep.get("requires") and not out.get("requires"):
                out["requires"] = ep["requires"]
        merged.append(out)
        for extra in after.get(row["route"], ()):
            merged.append(extra)
    if fresh:
        bootstraps = [row for row in fresh if row["needs"][:1] == ["cookie"]]
        rest = [row for row in fresh if row["needs"][:1] != ["cookie"]]
        if bootstraps:
            merged = bootstraps + merged
        if rest:
            # Platform-specific rows first, then the real endpoints, then the
            # mirrors/generic ladder - "a stranger reads it last", not earlier.
            cut = len(merged)
            for pos, row in enumerate(merged):
                route = str(row.get("route") or "")
                if row.get("kind") == "mirror" or route.startswith("generic_"):
                    cut = pos
                    break
            merged[cut:cut] = rest
    return merged


#: Platforms whose read API needs a signature only the page's own bundle can mint.
#: One rung per platform: what to open, what to listen for, what a capture means.
SIGN_REPLAY_TARGETS: dict[str, dict] = {
    "xiaohongshu": {
        "route": "xhs_sign_replay",
        "target": "https://www.xiaohongshu.com/explore",
        "note": "页面自身的 JS 签名（window._webmsxyw → X-s/X-t），或直接截页面 XHR："
                "笔记详情现走 /api/sns/h5/v1/note_info，评论截 /api/sns/web/v2/comment/page"
                "（签名的 web API 在 edith.xiaohongshu.com，www 上同路径返回 500）；"
                "匿名 explore 首页不出 homefeed，需真实 note_id + xsec_token",
        "pattern": r"/api/sns/(?:h5|web)/v[12]/",
    },
    "zhihu": {
        "route": "zhihu_sign_replay",
        "target": "https://www.zhihu.com/question/{qid}",
        "note": "x-zse-96 在 webpack 模块内、未挂 window：不自己签名，"
                "直接截页面自身 /api/v4/answers 等 XHR；匿名访问可能先撞反爬验证页",
        "pattern": r"/api/v4/",
    },
    "douyin": {
        "route": "douyin_sign_replay",
        "target": "https://www.douyin.com/video/{aweme_id}",
        "note": "a_bogus 由 byted_acrawler/webmssdk 现算：优先截视频页自身 "
                "/aweme/v1/web/comment/list/ 响应，其次才尝试调用页面签名入口",
        "pattern": r"/aweme/v1/web/",
    },
}


def _sign_replay_rung(key: str, need: str) -> dict | None:
    """The ``sign_replay`` rung for one platform, shaped like every other row.

    ``kind="sign_replay"`` means: the answer lives in a browser that signs for us.
    The row carries the call to make (``module``/``fn``/``args``) so a caller can
    act on it without re-deriving the platform's URL shape.
    """
    spec = SIGN_REPLAY_TARGETS.get(key)
    if not spec:
        return None
    wants = ["comments"] if need in ("comments", "comment") else ["text"]
    return _route(
        spec["route"], "sign_replay", spec["target"], spec["note"], wants,
        requires="browser_js_runtime",
        module="agent_wholly_reach.sign_replay",
        fn="capture_api",
        args={"page_url": spec["target"], "url_pattern": spec["pattern"]},
        pattern=spec["pattern"],
        signer="window._webmsxyw" if key == "xiaohongshu" else (
            "byted_acrawler.sign" if key == "douyin" else "not_exposed(use capture)"),
    )


def search_via_yahoo(query: str, *, site: str = "", limit: int = 8,
                     timeout: float = 25.0, proxy: str | None = None) -> dict:
    """Site-restricted public Yahoo index fallback (no API key).

    Used after the reader/DDG route is empty or blocked.  This is a public
    search index, not a platform-native search API; callers label it
    via=yahoo_public_index and keep the domain filter strict.
    """
    q = f"site:{site} {query}".strip() if site else query
    url = "https://search.yahoo.com/search?" + urllib.parse.urlencode({"p": q})
    body = ""
    got = {"status": None, "error": "not_attempted"}
    for attempt in range(5):
        try:
            import requests
            sess = requests.Session()
            sess.trust_env = False
            rr = sess.get(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                "Accept-Language": "zh-CN,zh;q=0.9", "Accept": "text/html,application/xhtml+xml",
                "Connection": "close"}, proxies=({"http": proxy, "https": proxy} if proxy else None),
                timeout=timeout)
            body = rr.text
            got = {"status": rr.status_code, "error": ("" if rr.status_code == 200 else f"HTTP {rr.status_code}")}
            if rr.status_code < 500:
                break
        except Exception as exc:
            body = ""
            got = {"status": None, "error": f"{type(exc).__name__}: {exc}"[:200]}
        if attempt < 4:
            time.sleep(0.8 * (attempt + 1))
    hits: list[dict] = []
    seen: set[str] = set()
    error = got.get("error") or ""
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(body, "html.parser")
        for d in soup.select("div.algo"):
            a = d.select_one("a[href]")
            if not a:
                continue
            href = a.get("href", "")
            m = re.search(r"/RU=([^/]+)/", href)
            target = urllib.parse.unquote(m.group(1)) if m else href
            host = _host_of(target)
            if not target.startswith(("http://", "https://")) or not host:
                continue
            if site and not (host == site or host.endswith("." + site)):
                continue
            if target in seen:
                continue
            seen.add(target)
            title = " ".join(a.get_text(" ", strip=True).split())
            snippet = " ".join(d.get_text(" ", strip=True).split())
            if not title:
                continue
            hits.append({"title": title[:240], "url": target, "host": host,
                         "snippet": snippet[:320], "via": "yahoo_public_index"})
            if len(hits) >= max(1, limit):
                break
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"[:200]
    if not hits and not error:
        error = "no_result_links"
    return {"ok": bool(hits), "via": "yahoo_public_index", "query": q,
            "status": got.get("status"), "error": "" if hits else error,
            "items": hits, "raw_chars": len(body)}


def search_via_bing(query: str, *, site: str = "", limit: int = 8,
                    timeout: float = 25.0, proxy: str | None = None) -> dict:
    """Site-restricted Bing HTML public-index fallback (no API key)."""
    q = f"site:{site} {query}".strip() if site else query
    url = "https://www.bing.com/search"
    body = ""
    got = {"status": None, "error": "not_attempted"}
    for attempt in range(4):
        try:
            import requests
            sess = requests.Session(); sess.trust_env = False
            rr = sess.get(url, params={"q": q, "count": str(max(4, min(limit * 2, 20)))},
                          headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                                   "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.7"},
                          proxies=({"http": proxy, "https": proxy} if proxy else None),
                          timeout=timeout)
            body = rr.text
            got = {"status": rr.status_code, "error": ("" if rr.status_code == 200 else f"HTTP {rr.status_code}")}
            if rr.status_code < 500:
                break
        except Exception as exc:
            body = ""; got = {"status": None, "error": f"{type(exc).__name__}: {exc}"[:200]}
        if attempt < 3:
            time.sleep(0.7 * (attempt + 1))
    import base64
    hits: list[dict] = []; seen: set[str] = set(); error = got.get("error") or ""
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(body, "html.parser")
        for block in soup.select("li.b_algo"):
            a = block.select_one("h2 a")
            if not a:
                continue
            href = a.get("href", "")
            if "bing.com/ck/a" in href:
                query_params = urllib.parse.parse_qs(urllib.parse.urlsplit(href).query)
                encoded = (query_params.get("u") or [""])[0]
                if encoded.startswith("a1"):
                    b = encoded[2:]
                    b += "=" * (-len(b) % 4)
                    try:
                        href = base64.urlsafe_b64decode(b.encode("ascii")).decode("utf-8", "replace")
                    except Exception:
                        pass
            host = _host_of(href)
            if not href.startswith(("http://", "https://")) or not host:
                continue
            if site and not (host == site or host.endswith("." + site)):
                continue
            if href in seen:
                continue
            seen.add(href)
            title = " ".join(a.get_text(" ", strip=True).split())
            snippet = " ".join(block.get_text(" ", strip=True).split())
            if not title:
                continue
            hits.append({"title": title[:240], "url": href, "host": host,
                         "snippet": snippet[:320], "via": "bing_public_index"})
            if len(hits) >= max(1, limit):
                break
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"[:200]
    if not hits and not error:
        error = "no_result_links"
    return {"ok": bool(hits), "via": "bing_public_index", "query": q,
            "status": got.get("status"), "error": "" if hits else error,
            "items": hits, "raw_chars": len(body)}


def platform_fallbacks(platform: str, need: str = "auto") -> list[dict]:
    """Ordered next routes after ``PLATFORM_BLOCKED`` / ``LOGIN_REQUIRED``.

    Each row is ``{"route", "kind", "target", "note", "needs"}``; ``kind`` is
    ``adapter`` (a ``scripts/research_*.py``), ``http`` (a URL template or an
    anonymous public endpoint), ``mirror`` (jina/wayback class readers),
    ``share`` (免签分享页), ``client_bridge`` (needs a logged-in client) or
    ``sign_replay`` (hand the request to the page's own JS — see
    :func:`_sign_replay_rung`).

    The chain is built from ``platform_endpoints.endpoint_chain()`` first — real,
    dated endpoints with a confidence grade — and falls back to the static chain
    below when that table has nothing for the platform (or the module is absent).
    """
    canon, _suggestion = resolve_platform(platform)
    key = canon or _norm_platform(platform)
    need = (need or "auto").strip().lower()

    chain, platform_specific = _static_chain(key)
    endpoint_chain = _endpoint_rows(canon or key, need)
    if endpoint_chain:
        chain = _merge_endpoint_chain(chain, endpoint_chain, platform_specific)
    rung = _sign_replay_rung(key, need)
    if rung and not any(row.get("kind") == "sign_replay" for row in chain):
        # Platform-specific before the generic/mirror tail, same rule the rest of
        # the ladder follows: a stranger (jina/wayback) is always the last resort.
        cut = len(chain)
        for pos, row in enumerate(chain):
            if row.get("kind") == "mirror" or str(row.get("route", "")).startswith("generic_"):
                cut = pos
                break
        chain.insert(cut, rung)
    if need in ("comments", "comment", "search"):
        order = {"comments": 0, "text": 1, "search": 2} if need != "search" else \
                {"search": 0, "text": 1, "comments": 2}
        chain.sort(key=lambda row: order.get(row["needs"][0] if row["needs"] else "text", 3))
    return chain


# ---------------------------------------------------------------------------
# E. measured platform matrix (probe + cache)
# ---------------------------------------------------------------------------

PLATFORM_PROBES: dict[str, str] = {
    "bilibili": "https://api.bilibili.com/x/web-interface/nav",
    "wikipedia": "https://zh.wikipedia.org/w/api.php?action=query&format=json&origin=*&titles=%E4%B8%BB%E9%A1%B5",
    "weibo": "https://m.weibo.cn/api/config",
    "wechat": "https://mp.weixin.qq.com/",
    # A homepage is a terrible probe for an SPA or a login-walled site: it returns a JS
    # shell or a sign-in page and the matrix then reports "unreadable" for a platform whose
    # *content* API answers fine. Probe the content endpoint where one exists.
    "baidu_map": "https://map.baidu.com/?qt=s&wd=%E5%8C%97%E4%BA%AC&c=1",
    "hn": "https://hacker-news.firebaseio.com/v0/topstories.json",
    "github": "https://api.github.com/rate_limit",
    "zhihu": "https://daily.zhihu.com/api/4/news/latest",
    "xiaohongshu": "https://www.xiaohongshu.com/explore",
    "douyin": "https://api5-normal-c-hl.amemv.com/aweme/v1/feed/?aweme_id=7665930064613199114&aid=1128",
    "kuaishou": "https://www.kuaishou.com/",
    "tieba": "https://tieba.baidu.com/f?kw=ai",
    "douban": "https://www.douban.com/",
    "smzdm": "https://www.smzdm.com/",
    "ctrip": "https://www.ctrip.com/",
    "youtube": "https://www.youtube.com/oembed?url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3DdQw4w9WgXcQ&format=json",
    "reddit": "https://www.reddit.com/",
    "x": "https://x.com/",
    "tiktok": "https://www.tiktok.com/oembed?url=https://www.tiktok.com/@tiktok/video/6718335390845095173",
    "tumblr": "https://staff.tumblr.com/rss",
    "bluesky": "https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed?actor=bsky.app",
    "xianyu": "https://www.goofish.com/",
    # measured 2026-12-11 13:25 with the VPN up: 6,853 B / 2,160 visible chars. The same
    # URL gave 38 visible chars without the VPN — this platform's readability depends on
    # the exit, so the probe verdict must be read together with `egress_used`.
    "fliggy": "https://www.fliggy.com/",
    # measured 2026-12-11: the city page renders 2,431 visible chars (the homepage is a shell)
    "dianping": "https://www.dianping.com/beijing",
    "jd": "https://www.jd.com/",
    "taobao": "https://www.taobao.com/",
    "qq_channel": "https://channels.weixin.qq.com/",
    "linkedin": "https://www.linkedin.com/",
    "boss": "https://www.zhipin.com/",
    "v2ex": "https://www.v2ex.com/api/topics/hot.json",
    "xueqiu": "https://xueqiu.com/",
    # measured 2026-12-11 13:45, no browser: /ssr/api/getCityList returns 94,251 B of real
    # JSON while the homepage gives 22 visible chars. The /ssr/api/* family (getCip,
    # getIpLocation, getDistrict, getCityList) plus /service/weather is unsigned; only POI
    # search (/service/poiInfo) still needs the rendered page.
    "amap": "https://www.amap.com/ssr/api/getCityList?version=",
    # --- deliberately absent (no parameterless probe exists) -------------------
    # instagram : homepage is a login shell; the embed page keeps its payload inside
    #             <script> JSON (635 KB of bytes, 0 visible chars). Real route is
    #             read_instagram_via_rsshub() / embed JSON, both need a shortcode.
    # amap      : the POI endpoint returns an 84 KB JS shell; data lives in page JS state.
    # mafengwo  : every path answers 202 with a 209-byte anti-bot stub.
    # facebook  : 400 on plugin/embed without a valid post id; mbasic is a login page.
    # fliggy    : the recommend endpoint answers 200 but its 16 KB body is 38 visible chars.
    # xiaoyuzhou: route renamed — /discover 404, /feed 404, api 401.
    # These are reported as `no_probe` (= unmeasured), never as "unreadable".
}

#: Platforms with no parameterless probe, and what would actually be needed. This is the
#: difference between "I could not measure it" and "the platform is unreadable" -- the
#: matrix used to say `empty` for these and every reader (including me) took it as a verdict.
PLATFORM_NO_PROBE_REASONS: dict[str, dict[str, str]] = {
    "mafengwo": {
        "why": "阿里云 WAF 阻断页，不是 JS 挑战",
        "evidence": ("202 + 209 B，页面引用 /<token>/probe.js；渲染后 191 字符是"
                     "'您的请求已中断…Web应用防护服务检测您当前访问存在Web安全风险'；"
                     "拿到 w_tsfp + x-waf-captcha-referer 后重放仍 403"),
        "needs": "真实浏览器指纹（非 headless）或住宅出口",
        "note": ("w_tsfp 机制（知乎《某蜂窝w_tsfp参数分析》）：probe.js 生成，RC4 + 随机 "
                 "32 位 md5 fingerprint + checksum，且 probe.js 会加载两次。headless 连第一"
                 "轮都过不去，所以逆向收益为零"),
    },
    "instagram": {
        "why": "require_login + oembed 只给骨架",
        "evidence": ("/api/v1/media/<id>/info/ 401 {\"require_login\":true}（两个域都试过）；"
                     "?__a=1 是 404 登录壳；post page 700 KB 全是 React 壳、"
                     "/static/bundles/*.js 0 命中；embed 页 623 KB 里 'cristiano' 0 命中；"
                     "**graph.facebook.com/v18.0/instagram_oembed 无 token 返回 200/6,653 B，"
                     "但 block 是 #F4F4F4 占位骨架**（真实内容由 embeds.js 客户端注入）；"
                     "RSSHub 10 个公共实例同日全挂（503/403/504/timeout/URLError）"),
        "needs": "自建 RSSHub 实例，或提供会话",
        "note": ("oembed 这条是本轮新挖到的：它证明帖子存在，但取不到 caption —— "
                 "read_instagram_post() 会对这种情形返回 ok:false / oembed_skeleton_only，"
                 "不假装读到了"),
    },
    "facebook": {
        "why": "plugin 页只有 8 个可见字符，主页 SSL 间歇",
        "evidence": ("plugins/page.php 200 / 75 KB 但可见 8 字符；plugins/post.php 400；"
                     "mbasic.facebook.com 是登录页；www.facebook.com 间歇 "
                     "SSL UNEXPECTED_EOF"),
        "needs": "会话，或具体的公开 post id + 可用 embed 参数",
        "note": "Graph API 需要 app token，属于 licensed_service 层",
    },
    "xiaoyuzhou": {
        "why": "首页是 landing page；官方 RSS 需要有效 feed id",
        "evidence": ("__NEXT_DATA__ 的 pageProps 为空 {}；/_next/data/<buildId>/index.json "
                     "200 但返回 HTML（路由未启用）；/discover 404、/feed 404、api 401；"
                     "渲染后 195 字符全是页脚备案；**Apple Podcasts 搜索能拿到小宇宙官方 "
                     "feed 域名 feed.xyzfm.space/<id>，但那个 id 直取返回 200/1,980 B 的 "
                     "'403 · 无法访问' 页**"),
        "needs": "具体的播客/单集 id（播客有 RSS，但要从播客页反查有效 feed id）",
        "note": ("小宇宙 → RSS 这个方向是对的（GitHub 有 xyz2rss 在做同样的事："
                 "core.py 的'官方 feed 反查'），只是探针没有 id 可给"),
    },
}

#: Per-target request headers for the probe. Wikimedia's API policy is the reason this
#: exists: a browser-shaped UA gets 429, a descriptive bot UA gets 200 / 99 B JSON.
PLATFORM_PROBE_HEADERS: dict[str, dict[str, str]] = {
    "wikipedia": {
        "User-Agent": "AgentWhollyReach/3.2 (anonymous research; contact: local operator)",
        "Api-User-Agent": "AgentWhollyReach/3.2 (anonymous research; contact: local operator)",
    },
}

#: Platforms whose probe result is a JS shell that a renderer resolves. Measured 2026-12-11:
#: tieba's /f page renders to 1,638 chars of real forum content ("ai吧-百度贴吧" + thread
#: list) while the raw response has 11,183 bytes of script and no visible text. Kept as an
#: allow-list because a render costs ~10 s and most js_shell verdicts are genuine
#: (channels.weixin.qq.com renders to login.html, so rendering it proves nothing new).
PROBE_RENDER_ALLOWED: frozenset[str] = frozenset({"tieba"})


def _render_probe(url: str, *, timeout: float = 30.0) -> dict:
    """Render a page for the probe verdict. Returns {} when the browser stack is absent."""
    import sys
    from pathlib import Path

    scripts = Path(__file__).resolve().parent.parent / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    try:
        import research_browser_render as renderer  # type: ignore
    except ImportError:
        return {}
    try:
        return renderer.render(url, timeout=timeout, wait_ms=3000, block_assets=False)
    except Exception as exc:  # noqa: BLE001 - a render must never break the sweep
        return {"ok": False, "reason": f"render_failed:{type(exc).__name__}"}

MATRIX_TTL = 3600  # seconds a measurement stays "fresh"


def matrix_path() -> Path:
    """Where the measured platform matrix is cached."""
    override = os.environ.get("AWR_MATRIX_FILE", "").strip()
    if override:
        return Path(override).expanduser()
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CACHE_HOME")
    if base:
        return Path(base) / "agent-wholly-reach" / "platform-matrix.json"
    return Path.home() / ".cache" / "agent-wholly-reach" / "platform-matrix.json"


def matrix_load() -> dict:
    path = matrix_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
    except (OSError, ValueError):
        return {"probed_at": None, "platforms": {}}
    if not isinstance(data, dict) or not isinstance(data.get("platforms"), dict):
        return {"probed_at": None, "platforms": {}}
    return data


def matrix_save(data: dict) -> None:
    path = matrix_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass


def _classify_probe(row: dict) -> tuple[str, str]:
    """(state, detail) from one fetch_with_bypass result."""
    if row.get("ok"):
        return "readable", row.get("via") or ""
    wall = row.get("wall")
    if wall in ("security_check", "captcha", "cf_challenge", "login_wall", "js_shell"):
        return f"walled:{wall}", row.get("stop_reason") or ""
    stop = row.get("stop_reason") or ""
    if stop.startswith("UNREACHABLE") or stop == "EGRESS_BLOCKED":
        return "unreachable", stop
    if wall == "empty":
        return "empty", stop
    return "degraded", stop or (wall or "")


#: What each verdict actually means. The matrix used to say "empty"/"degraded" and readers
#: took it as "this platform is unreadable", when it usually means "this one probe URL
#: returned no prose" -- the content route may still work with a real id (a note, an aweme,
#: a video). Keep the label honest so nobody writes "Instagram 不可读" off an empty homepage.
PROBE_STATE_MEANING: dict[str, str] = {
    "readable": "探测端点返回了正文/JSON —— 该平台现在能读",
    "walled:security_check": "探测端点命中安全检测 —— 换镜像（jina/wayback）或浏览器级",
    "walled:captcha": "探测端点命中验证码 —— 换出口或上会话",
    "walled:cf_challenge": "Cloudflare 挑战 —— 换出口或浏览器级",
    "walled:login_wall": "探测端点需要登录 —— 内容接口可能仍匿名可用，用真实 id 再试",
    "walled:js_shell": "响应是 JS 壳 —— 需要渲染（render）或页面内截包（capture_api）",
    "unreachable": "本机出口到不了（DNS/TLS/连接）—— 换出口；不代表平台封禁",
    "empty": "探测端点返回空 —— 多半是端点选错（首页无数据），**不等于不可读**",
    "degraded": "探测端点无正文但站点可达 —— 同上，换真实内容端点再判",
    "no_probe": "没有为该平台配置探测端点 —— 未知，不是不可读",
}


def probe_platform(platform: str, *, timeout: float = 12.0, proxy: str | None = None,
                   allow_private: bool = False) -> dict:
    """Measure one platform with a single cheap request and classify the verdict."""
    canon, suggestion = resolve_platform(platform)
    key = canon or _norm_platform(platform)
    url = PLATFORM_PROBES.get(key, "")
    row = {"platform": key, "probe": url, "state": "no_probe", "detail": "",
           "measured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "via": "",
           "stop_reason": "", "status": None, "reachability": {}}
    if suggestion and not canon:
        row["suggestion"] = suggestion
    if not url:
        return row
    # max_levels=3, not 2: level 3 is the reader mirror, and several platforms are only
    # readable *through* it (fliggy's homepage is a 38-char shell but the mirror returns
    # 14,306 chars). Stopping at json_state made those look empty.
    got = fetch_with_bypass(url, timeout=timeout, proxy=proxy, max_levels=3,
                            hosts=False, rotate_egress=True,
                            allow_private=allow_private, max_requests=3,
                            extra_headers=PLATFORM_PROBE_HEADERS.get(key))
    state, detail = _classify_probe(got)
    row.update(state=state, detail=detail, via=got.get("via") or "",
               stop_reason=got.get("stop_reason") or "", status=got.get("status"),
               egress_used=got.get("egress_used") or "direct",
               direct_error=got.get("direct_error"),
               reachability=got.get("reachability") or {})
    if state == "walled:js_shell" and key in PROBE_RENDER_ALLOWED:
        rendered = _render_probe(url, timeout=max(timeout * 2, 30.0))
        text = (rendered.get("text") or "")
        row["render"] = {"ok": bool(rendered.get("ok")), "chars": len(text),
                         "final_url": rendered.get("final_url"),
                         "reason": rendered.get("reason")}
        if rendered.get("ok") and len(text) >= 300:
            row.update(state="readable", detail="browser_render", via="browser_render",
                       needs="render", stop_reason="", status=rendered.get("status") or 200)
    return row


def probe_platforms(platforms=None, *, timeout: float = 12.0, proxy: str | None = None,
                    refresh: bool = False, allow_private: bool = False,
                    max_platforms: int = 40) -> dict:
    """Measure (or read cached) reachability for a set of platforms."""
    from concurrent.futures import ThreadPoolExecutor

    wanted = []
    for item in (platforms or available_platforms()):
        canon, _sug = resolve_platform(item)
        key = canon or _norm_platform(item)
        if key and key not in wanted:
            wanted.append(key)
    wanted = wanted[:max_platforms]

    cache = matrix_load()
    rows = dict(cache.get("platforms") or {})
    now = time.time()
    need: list[str] = []
    for key in wanted:
        cached = rows.get(key)
        fresh = False
        if isinstance(cached, dict) and cached.get("epoch"):
            fresh = (now - float(cached["epoch"])) < MATRIX_TTL
        if refresh or not fresh:
            need.append(key)

    if need:
        workers = max(1, min(6, len(need)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(probe_platform, key, timeout=timeout, proxy=proxy,
                                   allow_private=allow_private): key for key in need}
            for future, key in futures.items():
                try:
                    row = future.result()
                except Exception as exc:  # noqa: BLE001 - one platform must not kill the sweep
                    row = {"platform": key, "state": "probe_error",
                           "detail": f"{type(exc).__name__}: {exc}"[:160]}
                row["epoch"] = now
                rows[key] = row
        # A transport failure under a 6-way sweep is often just contention, not a verdict:
        # bluesky / reddit / v2ex / tiktok / x each flipped to UNREACHABLE_* on one sweep
        # and answered fine on the next. Sample the unreachable ones once more with more
        # time and record BOTH verdicts, so a flaky exit is visible as flaky instead of
        # being written down as "this platform is unreachable".
        retry = [k for k in need if str((rows.get(k) or {}).get("state")) == "unreachable"]
        if retry:
            with ThreadPoolExecutor(max_workers=max(1, min(3, len(retry)))) as pool:
                futures = {pool.submit(probe_platform, key, timeout=timeout * 1.5,
                                       proxy=proxy, allow_private=allow_private): key
                           for key in retry}
                for future, key in futures.items():
                    try:
                        row = future.result()
                    except Exception:  # noqa: BLE001 - keep the first verdict on failure
                        continue
                    first = dict(rows.get(key) or {})
                    samples = [first.get("state"), row.get("state")]
                    row["samples"] = samples
                    row["flaky"] = samples[0] != samples[1]
                    if row.get("state") != "readable" and first.get("state") == "readable":
                        # keep the optimistic sample: a single timeout is not a capability loss
                        row = dict(first)
                        row["samples"] = samples
                        row["flaky"] = True
                    row["retried"] = True
                    row["epoch"] = now
                    rows[key] = row
        cache["platforms"] = rows
        cache["probed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        matrix_save(cache)

    selected = {key: rows.get(key, {"platform": key, "state": "unmeasured"})
                for key in wanted}
    states: dict[str, int] = {}
    for row in selected.values():
        state = str(row.get("state", "unmeasured"))
        states[state] = states.get(state, 0) + 1
    return {
        "probed_at": cache.get("probed_at"),
        "cache_file": str(matrix_path()),
        "ttl_seconds": MATRIX_TTL,
        "refreshed": need,
        "platforms": selected,
        "states": states,
    }


def matrix_summary() -> dict:
    """Cached-only summary (no network) for doctor/boundaries/find."""
    cache = matrix_load()
    rows = cache.get("platforms") or {}
    now = time.time()
    fresh = {key: row for key, row in rows.items()
             if isinstance(row, dict) and (now - float(row.get("epoch") or 0)) < MATRIX_TTL}
    readable = sorted(key for key, row in fresh.items() if row.get("state") == "readable")
    walled = sorted(key for key, row in fresh.items()
                    if str(row.get("state", "")).startswith("walled"))
    unreachable = sorted(key for key, row in fresh.items() if row.get("state") == "unreachable")
    # "empty"/"degraded" mean the *probe URL* produced no prose, which for an SPA or a
    # login-walled front page says nothing about the content route. Report them separately
    # so a reader never turns them into "this platform is unreadable".
    inconclusive = sorted(key for key, row in fresh.items()
                          if row.get("state") in ("empty", "degraded", "no_probe"))
    states = {key: {"state": row.get("state"), "detail": row.get("detail"),
                    "probe": row.get("probe"), "flaky": bool(row.get("flaky")),
                    "samples": row.get("samples"),
                    "meaning": PROBE_STATE_MEANING.get(str(row.get("state")), ""),
                    **({"no_probe_reason": PLATFORM_NO_PROBE_REASONS[key]}
                       if row.get("state") == "no_probe" and key in PLATFORM_NO_PROBE_REASONS
                       else {})}
              for key, row in fresh.items()}
    no_probe_explained = {key: PLATFORM_NO_PROBE_REASONS[key]
                          for key in inconclusive if key in PLATFORM_NO_PROBE_REASONS}
    flaky = sorted(key for key, row in fresh.items() if row.get("flaky"))
    return {
        "measured": bool(rows),
        "cache_file": str(matrix_path()),
        "probed_at": cache.get("probed_at"),
        "fresh_count": len(fresh),
        "readable": readable,
        "walled": walled,
        "unreachable": unreachable,
        "inconclusive": inconclusive,
        "no_probe_explained": no_probe_explained,
        "states": states,
        "flaky": flaky,
        "caveat": ("empty/degraded 只说明探测 URL 没拿到正文，不说明平台不可读；"
                   "判断可读性要用真实 id 走 endpoint_chain。"
                   "flaky 里的平台两次采样结果不一致 —— 那是出口在抖，不是平台状态"),
        "stale": sorted(set(rows) - set(fresh)),
    }


# --- provider health (search engines that answer with a challenge) ---------

_PROVIDER_CACHE: dict | None = None


def _provider_path() -> Path:
    return matrix_path().with_name("provider-health.json")


def _provider_load() -> dict:
    global _PROVIDER_CACHE
    if _PROVIDER_CACHE is None:
        try:
            data = json.loads(_provider_path().read_text(encoding="utf-8-sig",
                                                        errors="replace"))
        except (OSError, ValueError):
            data = {}
        _PROVIDER_CACHE = data if isinstance(data, dict) else {}
    return _PROVIDER_CACHE


def provider_mark(name: str, state: str, reason: str = "", ttl: int = 900) -> dict:
    """Record that a search provider answered with a challenge / rate limit."""
    data = _provider_load()
    entry = {"state": state, "reason": reason[:200],
             "until": time.time() + max(30, int(ttl)),
             "marked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    data[str(name)] = entry
    try:
        path = _provider_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass
    return entry


def provider_blocked(name: str) -> str:
    """Return the reason a provider is in backoff, or '' when it is allowed."""
    entry = _provider_load().get(str(name))
    if not isinstance(entry, dict):
        return ""
    if float(entry.get("until") or 0) > time.time():
        return str(entry.get("reason") or entry.get("state") or "backoff")
    return ""


def provider_failure_reason(status, body: str) -> str:
    """Name a provider-side challenge so ``find`` can back off instead of lying."""
    text = body or ""
    low = text.lower()
    if "sourceverifycode" in low or "antispider" in low:
        return "provider:captcha_page"
    if "verifying your browser" in low or "checking your browser" in low:
        return "provider:browser_verify"
    if "we suspect this request is automated" in low:
        return "provider:rate_limited"
    if status == 429:
        return "provider:rate_limited"
    if status in (403, 451):
        return "provider:blocked"
    return ""


# --- reader-rendered search: the last-resort keyword route -----------------

SITE_DOMAINS: dict[str, str] = {
    "bilibili": "bilibili.com", "wikipedia": "zh.wikipedia.org", "weibo": "weibo.com",
    "wechat": "mp.weixin.qq.com", "baidu_map": "map.baidu.com", "hn": "news.ycombinator.com",
    "github": "github.com", "zhihu": "zhihu.com", "xiaohongshu": "xiaohongshu.com",
    "douyin": "douyin.com", "kuaishou": "kuaishou.com", "tieba": "tieba.baidu.com",
    "douban": "douban.com", "smzdm": "smzdm.com", "ctrip": "ctrip.com",
    "mafengwo": "mafengwo.cn", "youtube": "youtube.com", "reddit": "reddit.com",
    "x": "x.com", "instagram": "instagram.com", "facebook": "facebook.com",
    "tiktok": "tiktok.com", "tumblr": "tumblr.com", "bluesky": "bsky.app",
    "xianyu": "goofish.com", "dianping": "dianping.com", "jd": "jd.com",
    "taobao": "taobao.com", "qq_channel": "pd.qq.com",
    "xiaoyuzhou": "xiaoyuzhoufm.com", "linkedin": "linkedin.com", "boss": "zhipin.com",
    "amap": "amap.com", "v2ex": "v2ex.com", "xueqiu": "xueqiu.com", "fliggy": "fliggy.com",
}

READER_SEARCH_TEMPLATE = "https://r.jina.ai/https://html.duckduckgo.com/html/?q={q}"
_DDG_REDIRECT_RE = re.compile(r"^https?://(?:duckduckgo\.com|html\.duckduckgo\.com)/l/\?uddg=([^&]+)")
_MD_LINK_RE = re.compile(r"\[([^\]]{3,200})\]\((https?://[^)\s]+)\)")
# Site chrome the engine happily returns but nobody wants as a "result".
_SEARCH_CHROME_RE = re.compile(
    r"^\s*(登录|注册|首页|下载|分享到|关于我们|联系我们|客户端|"
    r"log\s*in|sign\s*in|sign\s*up|home|download)", re.I)


def _unwrap_search_link(url: str) -> str:
    """DuckDuckGo wraps results as /l/?uddg=<percent-encoded target>."""
    match = _DDG_REDIRECT_RE.match(url or "")
    if not match:
        return url
    target = urllib.parse.unquote(match.group(1))
    return target if target.startswith("http") else url


def search_via_reader(query: str, *, site: str = "", limit: int = 8,
                      timeout: float = 25.0, proxy: str | None = None,
                      template: str | None = None) -> dict:
    """Keyword search through a reader-rendered engine (r.jina.ai + DuckDuckGo).

    This is the route that still works when the platform's own search page
    answers with a captcha: the fetch happens on Jina's egress, and we only need
    the link list. Results are filtered to the target domain so a generic query
    cannot silently turn into off-platform noise.
    """
    q = f"site:{site} {query}".strip() if site else query
    url = (template or READER_SEARCH_TEMPLATE).format(q=urllib.parse.quote(q))
    got = _http_get(url, timeout=timeout, proxy=proxy,
                    headers={"Accept": "text/plain", "Referer": "https://r.jina.ai/"})
    body = got.get("body") or ""
    failure = _jina_failed_body(body) or _mirror_failed_body(body)
    hits: list[dict] = []
    seen: set[str] = set()
    for title, link in _MD_LINK_RE.findall(body):
        if title.startswith("!["):
            continue
        target = _unwrap_search_link(link)
        host = _host_of(target)
        if not host or target in seen:
            continue
        if site and not (host == site or host.endswith("." + site)):
            continue
        clean_title = title.strip()
        if _SEARCH_CHROME_RE.match(clean_title) or clean_title.lower() == host:
            continue
        seen.add(target)
        hits.append({"title": clean_title, "url": target, "host": host})
        if len(hits) >= max(1, limit):
            break
    return {
        "ok": bool(hits) and not failure,
        "via": "jina_reader:duckduckgo",
        "query": q,
        "status": got.get("status"),
        "error": "" if hits else (failure or got.get("error") or "no_result_links"),
        "items": hits,
        "raw_chars": len(body),
    }
