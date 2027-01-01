"""URL -> channel auto-dispatch for ``agent-wholly-reach read``.

The mapping is intentionally conservative: it only returns a channel that the
registry already declares, so ``read`` never invents capability.  Unknown hosts
fall back to the generic public reader when one is available.
"""
from __future__ import annotations

import ipaddress
import re
import urllib.parse

# A host must look like a dotted DNS name; this rejects "not a url", spaces and
# single-label garbage before any channel lookup.
_HOST_RE = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$")
_BLOCKED_HOST_SUFFIXES = (".localhost", ".local", ".internal", ".home.arpa", ".localdomain")


def is_public_host(host: str) -> bool:
    """Reject loopback, link-local, private IPs and internal hostnames (SSRF guard)."""
    h = (host or "").strip().lower().rstrip(".")
    if not h or h == "localhost" or any(h.endswith(s) for s in _BLOCKED_HOST_SUFFIXES):
        return False
    try:
        ipaddress.ip_address(h)
        # Never allow raw IP literals (loopback, RFC1918, cloud metadata, etc.)
        return False
    except ValueError:
        pass
    # Also reject numeric-only dotted IPv4-like forms (e.g. 0177.0.0.1)
    if all(part.isdigit() for part in h.split(".")):
        return False
    return bool(_HOST_RE.match(h))

# host suffix -> channel name (checked from most specific to least)
HOST_RULES: tuple[tuple[str, str], ...] = (
    ("mp.weixin.qq.com", "wechat_mp_article"),
    ("channels.weixin.qq.com", "wechat_channels"),
    ("weixin.qq.com", "wechat_mp_article"),
    ("xiaohongshu.com", "xiaohongshu"),
    ("xhslink.com", "xiaohongshu"),
    # iOS copies the share link as xhslink.cn; both hosts resolve to the same note.
    ("xhslink.cn", "xiaohongshu"),
    ("rednote.com", "xhs_rednote"),
    ("weibo.com", "weibo"),
    ("weibo.cn", "weibo"),
    ("bilibili.com", "bilibili"),
    ("b23.tv", "bilibili"),
    ("douyin.com", "douyin"),
    ("iesdouyin.com", "douyin"),
    ("kuaishou.com", "kuaishou_amagi"),
    ("chenzhongtech.com", "kuaishou_amagi"),
    ("instagram.com", "instagram"),
    ("facebook.com", "facebook"),
    ("fb.watch", "facebook"),
    ("tiktok.com", "tiktok"),
    ("reddit.com", "reddit"),
    ("redd.it", "reddit"),
    ("youtube.com", "youtube"),
    ("youtu.be", "youtube"),
    ("zhihu.com", "zhihu_answer_comments"),
    ("douban.com", "douban_group_topic"),
    ("tumblr.com", "tumblr"),
    ("tieba.baidu.com", "tieba"),
    ("smzdm.com", "smzdm_article"),
    ("ctrip.com", "ctrip_comments"),
    ("mafengwo.cn", "mafengwo_poi_comments"),
    ("dianping.com", "dianping_rank"),
    ("amap.com", "amap_review_gate"),
    ("jd.com", "jd_comment_gate"),
    ("taobao.com", "taobao_comment_boundary"),
    ("tmall.com", "taobao_comment_boundary"),
    ("qchannel.qq.com", "qq_channel_comments"),
    ("pd.qq.com", "qq_channel_comments"),
    ("goofish.com", "xianyu_item_mtop"),
    ("xianyu.taobao.com", "xianyu_item_mtop"),
    ("twitter.com", "x"),
    ("x.com", "x"),
)


def host_of(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return ""
    try:
        parsed = urllib.parse.urlsplit(raw if "://" in raw else "https://" + raw)
    except ValueError:
        return ""
    host = (parsed.hostname or "").lower().rstrip(".")
    return host if is_public_host(host) else ""


def resolve(url: str) -> tuple[str, str] | None:
    """Return ``(channel_name, matched_host)`` or ``None``."""
    raw = (url or "").strip()
    if not raw:
        return None
    try:
        parsed = urllib.parse.urlsplit(raw if "://" in raw else "https://" + raw)
        if parsed.scheme not in ("http", "https") or parsed.username is not None or parsed.password is not None:
            return None
        host = (parsed.hostname or "").lower().rstrip(".")
    except ValueError:
        return None
    if not is_public_host(host):
        return None
    path = parsed.path or ""
    # Path-specific rules win over host rules (weixin.qq.com/sph is Channels,
    # while mp.weixin.qq.com/s is an article).
    if (host == "weixin.qq.com" or host.endswith(".weixin.qq.com")) and path.startswith("/sph/"):
        return "wechat_channels", host
    if host == "channels.weixin.qq.com":
        return "wechat_channels", host
    # A public List is readable by anyone, unlike the account-scoped /home, so it
    # gets its own channel rather than falling into the generic x route.
    if host in ("x.com", "www.x.com", "mobile.x.com", "m.x.com",
                "twitter.com", "www.twitter.com", "mobile.twitter.com", "m.twitter.com") and path.startswith("/i/lists/"):
        return "x_list_public", host
    # Bluesky's public AppView serves profiles, feeds and whole reply trees with no token,
    # so any bsky.app link resolves to its own channel.
    if host in ("bsky.app", "www.bsky.app", "staging.bsky.app"):
        return "bluesky_public", host
    from .url_router import public_target
    target = public_target(raw)
    if target and target[0] not in ('youtube_video', 'bilibili_video', 'reddit_public', 'x_union', 'xhs_union', 'instagram_union'):
        return target[0], host
    for suffix, channel in HOST_RULES:
        if host == suffix or host.endswith("." + suffix):
            return channel, suffix
    # Any other host: hand it to the generic article extractor rather than giving up.
    # This is the last-resort route, so it lives after every specific rule.
    return "generic_article", host
