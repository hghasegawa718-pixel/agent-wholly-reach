"""Automatic escalation ladder for the anonymous read path.

`awr get` used to stop at the first wall and hand the caller a static
``fallback_chain`` to work through by hand.  This module *walks* the ladder and
reports every rung, so "unreadable" can become "readable" in one call::

    L0 anonymous        the existing chain (adapters + bypass_kernel transports)
    L1 anon_cookie      GET the platform home, keep the ANONYMOUS cookies it sets
                        (visitor / visitorId / ttwid / twitter_sess ...), then
                        replay the same read with those cookies
    L2 browser_profile  read the operator's OWN daily browser profile (read-only),
                        decrypt the cookies, replay   [local machine only]
    L3 authorized       the cookie the user explicitly stored with
                        ``awr auth set <platform> --cookie ...``
    L4 client_bridge    local wx_channels_download bridge (WeChat Channels only)
    L5 human            NEEDS_HUMAN: name the page and the click

A lot of ``LOGIN_REQUIRED`` verdicts are really "no cookie yet", not "needs an
account": the anonymous visitor cookie is what the page's own JS would have set.
L1 exploits exactly that and still counts as anonymous coverage.

Hard rules
----------
* **Reachability first.**  DNS / TCP / TLS / timeout failures are transport facts,
  not walls: an unreachable host skips L1/L2 entirely (reading a local cookie for
  a host you cannot reach cannot help) and gets an egress suggestion instead.
* **L0-L2 only run by default.**  L3/L4 use the user's own credentials and never
  start on their own; the envelope carries an executable ``next`` instead.
  ``--no-escalate`` / ``--max-escalation {0,1,2,3}`` control the ceiling.
* **Every rung is bounded** (<= ``PROBE_TIMEOUT`` = 8s per platform probe) and a
  failing rung always degrades into a recorded attempt — this module never raises
  out of :func:`escalate` and never blocks the caller indefinitely.
* **Cookie names only.**  Values live in process memory for the replay and are
  never written to the envelope, receipts, attempts or logs.  Attempt rows carry
  ``cookie_names_only`` (names), never ``cookie``.
* **Accounting.**  L0/L1 are ``anonymous`` coverage; L2+ is ``authorized_session``
  and is marked ``counts_as_anonymous=False`` so it can never inflate the
  anonymous numbers.
"""
from __future__ import annotations

import json
import os
import re
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from . import auth

__all__ = [
    "DEFAULT_MAX_ESCALATION",
    "ESCALATE_TRIGGERS",
    "LADDER",
    "LEVEL_ORDER",
    "PROBE_TIMEOUT",
    "UNREACHABLE_CODES",
    "authorized_cookie",
    "browser_profile_cookies",
    "client_bridge",
    "collect_anon_cookies",
    "cookie_names",
    "escalate",
    "judge_body",
    "ladder_table",
    "reachability",
    "replay",
]

# --- ladder definition ------------------------------------------------------
LEVEL_ORDER = (
    "anonymous",       # L0
    "anon_cookie",     # L1
    "browser_profile", # L2
    "authorized",      # L3
    "client_bridge",   # L4
    "human",           # L5
)
LEVEL_NUM = {name: idx for idx, name in enumerate(LEVEL_ORDER)}

LADDER = (
    {"level": "anonymous", "num": 0, "auto": True,
     "does": "existing anonymous chain: adapters + bypass_kernel six transport levels",
     "credentials": "none"},
    {"level": "anon_cookie", "num": 1, "auto": True,
     "does": "GET the platform home for the anonymous visitor cookie, replay the read with it",
     "credentials": "anonymous cookie the platform hands out to everyone",
     "counts_as": "anonymous"},
    {"level": "browser_profile", "num": 2, "auto": True,
     "does": "read the operator's own daily browser profile (read-only), decrypt, replay",
     "credentials": "the operator's own logged-in session on this machine",
     "counts_as": "authorized_session"},
    {"level": "authorized", "num": 3, "auto": False,
     "does": "replay with the cookie the user stored via `awr auth set`",
     "credentials": "user-supplied via AWR auth store", "counts_as": "authorized_session"},
    {"level": "client_bridge", "num": 4, "auto": False,
     "does": "local wx_channels_download bridge (WeChat Channels only)",
     "credentials": "user-installed client bridge", "counts_as": "authorized_session"},
    {"level": "human", "num": 5, "auto": False,
     "does": "NEEDS_HUMAN: say which page to open and what to click",
     "credentials": "human in the loop", "counts_as": "authorized_session"},
)

DEFAULT_MAX_ESCALATION = 2

# A wall only escalates when the network reached the platform and the platform
# (or its middlebox) refused.  `NO_DATA` belongs here too: "every anonymous route
# came back empty" is usually a session-shaped hole (the route answered, the body
# did not), and L1 costs one home fetch plus one replay to disprove.  Transport
# failures are handled separately and never escalate.
ESCALATE_TRIGGERS = frozenset({
    "NO_DATA", "LOGIN_REQUIRED", "NEED_LOGIN", "PLATFORM_BLOCKED", "RATE_LIMITED",
    "ACCESS_DENIED", "PROTECTED", "WALL_CAPTCHA", "WALL_SECURITY_CHECK",
    "VISIBILITY_UNCONFIRMED",
})

UNREACHABLE_CODES = frozenset({
    "UNREACHABLE_DNS", "UNREACHABLE_TLS", "UNREACHABLE_CONNECT", "UNREACHABLE_TIMEOUT",
    "UNREACHABLE_NETWORK", "EGRESS_BLOCKED", "PROVIDER_WALL",
})

# Upper bound for ONE platform probe (DNS+TCP+TLS, cookie fetch, or browser read).
PROBE_TIMEOUT = 8.0
# One HTTP replay / home fetch is shorter than the probe cap so a probe can try
# several URLs inside its 8s window.
FETCH_TIMEOUT = 4.0
REPLAY_TIMEOUT = 6.0
# Whole-ladder cap; also clamped by whatever budget `get` has left.
LADDER_BUDGET = 20.0

MIN_VISIBLE = 200      # a readable body has at least this many visible chars
MIN_QUALITY = 40       # bypass_kernel.text_quality floor (prose, not a stylesheet)

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")

# Anonymous home pages whose response sets the visitor cookie.  When a platform is
# missing here the target's own origin root is used instead (see `_home_urls`).
PLATFORM_HOME = {
    "weibo": ("https://weibo.com/", "https://m.weibo.cn/"),
    "x": ("https://x.com/",),
    "twitter": ("https://x.com/",),
    "xiaohongshu": ("https://www.xiaohongshu.com/explore",),
    "bilibili": ("https://www.bilibili.com/",),
    "douyin": ("https://www.douyin.com/",),
    "kuaishou": ("https://www.kuaishou.com/",),
    "zhihu": ("https://www.zhihu.com/",),
    "douban": ("https://www.douban.com/",),
    "tieba": ("https://tieba.baidu.com/",),
    "tiktok": ("https://www.tiktok.com/",),
    "instagram": ("https://www.instagram.com/",),
    "facebook": ("https://www.facebook.com/",),
    "reddit": ("https://www.reddit.com/",),
    "youtube": ("https://www.youtube.com/",),
    "tumblr": ("https://www.tumblr.com/",),
    "wechat_mp": ("https://mp.weixin.qq.com/",),
    "wechat_channels": ("https://channels.weixin.qq.com/",),
    "qq_channel": ("https://channels.weixin.qq.com/",),
    "smzdm": ("https://www.smzdm.com/",),
    "dianping": ("https://www.dianping.com/",),
    "jd": ("https://www.jd.com/",),
    "taobao": ("https://www.taobao.com/",),
    "xianyu": ("https://www.goofish.com/",),
    "ctrip": ("https://www.ctrip.com/",),
    "mafengwo": ("https://www.mafengwo.cn/",),
}

# Domains a browser profile is filtered by (L2).  Suffix match, leading "." ok.
PLATFORM_DOMAINS = {
    "weibo": ("weibo.com", "weibo.cn"),
    "x": ("x.com", "twitter.com"),
    "twitter": ("x.com", "twitter.com"),
    "xiaohongshu": ("xiaohongshu.com",),
    "bilibili": ("bilibili.com",),
    "douyin": ("douyin.com", "iesdouyin.com"),
    "kuaishou": ("kuaishou.com",),
    "zhihu": ("zhihu.com",),
    "douban": ("douban.com",),
    "tieba": ("tieba.baidu.com", "baidu.com"),
    "tiktok": ("tiktok.com",),
    "instagram": ("instagram.com",),
    "facebook": ("facebook.com",),
    "reddit": ("reddit.com",),
    "youtube": ("youtube.com", "google.com"),
    "tumblr": ("tumblr.com",),
    "wechat_mp": ("mp.weixin.qq.com", "qq.com"),
    "wechat_channels": ("channels.weixin.qq.com", "weixin.qq.com", "qq.com"),
    "qq_channel": ("channels.weixin.qq.com", "qq.com"),
}

# Cookie NAMES per platform: used for the `next` advice and to describe what a
# session needs.  Names are not secrets; values never appear here.
PLATFORM_COOKIE_HINTS = {
    "weibo": ("SUB", "SUBP"),
    "x": ("auth_token", "ct0"),
    "twitter": ("auth_token", "ct0"),
    "xiaohongshu": ("a1", "web_session"),
    "bilibili": ("SESSDATA", "bili_jct"),
    "douyin": ("sessionid", "ttwid"),
    "kuaishou": ("did", "kuaishou.live.core"),
    "zhihu": ("z_c0", "d_c0"),
    "douban": ("dbcl2",),
    "tieba": ("BDUSS",),
    "tiktok": ("sessionid", "ttwid"),
    "instagram": ("sessionid", "csrftoken"),
    "facebook": ("c_user", "xs"),
    "reddit": ("reddit_session",),
    "youtube": ("SID", "HSID"),
    "tumblr": ("tumblr_token", "tumblr_uuid"),
    "wechat_mp": ("wxuin", "slave_sid"),
}

# One-line egress advice per transport verdict (never a cookie suggestion).
_EGRESS_ADVICE = {
    "UNREACHABLE_DNS": "本机解析不到该域名：换 DNS（8.8.8.8）、换出口，或改用镜像域名重试",
    "UNREACHABLE_TLS": "TLS 握手/证书失败：换出口，或经由透明代理后重试",
    "UNREACHABLE_CONNECT": "TCP 连不上（拒绝/重置）：多为出口被封，换代理池里下一个出口",
    "UNREACHABLE_TIMEOUT": "连接或读取超时：换出口、加大 --timeout，或改走镜像",
    "UNREACHABLE_NETWORK": "网络层不可达（路由/防火墙）：确认出口后换镜像域名",
    "EGRESS_BLOCKED": "出口被区域/ASN 风控：换另一个地区的出口再试",
    "PROVIDER_WALL": "检索源回了验证码/限速页：换源或等退避窗口",
}

BRIDGE_BASE = os.environ.get("AWR_WX_BRIDGE", "http://127.0.0.1:2020")


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------
def _try_import(name: str):
    """Import an optional sibling module without ever raising."""
    try:
        from importlib import import_module
        return import_module(f".{name}", __package__)
    except Exception:  # pragma: no cover - optional dependency
        return None


def _kernel():
    return _try_import("bypass_kernel")


def _ms(started: float) -> float:
    return round((time.monotonic() - started) * 1000.0, 1)


def _slice(deadline: float, cap: float) -> float:
    """Timeout for one ladder step that fits both its own cap and the ladder deadline."""
    left = deadline - time.monotonic()
    if left <= 0.5:
        return 0.5
    return max(0.5, min(float(cap), left))


def cookie_names(cookie_header_or_names) -> list[str]:
    """Names from a Cookie header string, ``[(name, value)]`` or a name list.

    The single sanitizer every attempt row goes through: whatever it is handed,
    only names come out (no ``=``, no values, bounded to 24 rows).
    """
    names: list[str] = []
    if not cookie_header_or_names:
        return names
    if isinstance(cookie_header_or_names, str):
        parts = cookie_header_or_names.split(";")
        for part in parts:
            head = part.strip().split("=", 1)[0].strip()
            if head:
                names.append(head)
    elif isinstance(cookie_header_or_names, dict):
        names = [str(k) for k in cookie_header_or_names]
    else:
        for item in cookie_header_or_names:
            if isinstance(item, dict):
                value = item.get("name")
                if value:
                    names.append(str(value))
            elif isinstance(item, (list, tuple)) and item:
                names.append(str(item[0]))
            else:
                text = str(item).strip().split("=", 1)[0].strip()
                if text:
                    names.append(text)
    seen: set[str] = set()
    out: list[str] = []
    for name in names:
        if name and name not in seen:
            seen.add(name)
            out.append(name)
    return out[:24]


def _origin(url: str) -> str:
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return ""
    if not parts.scheme or not parts.netloc:
        return ""
    return f"{parts.scheme}://{parts.netloc}/"


def _host(url: str) -> str:
    try:
        return (urllib.parse.urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""


def _coerce_level(value) -> int:
    try:
        level = int(value)
    except (TypeError, ValueError):
        return DEFAULT_MAX_ESCALATION
    return max(0, min(3, level))


def _dedupe(values, limit: int = 8) -> list[str]:
    out: list[str] = []
    for value in values or ():
        text = str(value)
        if text and text not in out:
            out.append(text)
    return out[:limit]


def _attempt(level: str, ok: bool, *, wall: str = "", reason: str = "", ms: float = 0.0,
             sources=(), cookie_names_only=(), notes: str = "", **extra) -> dict:
    """One ladder rung record.  Cookie values can never enter this shape."""
    row = {
        "level": level,
        "ok": bool(ok),
        "wall": wall or "",
        "reason": reason or "",
        "ms": round(float(ms or 0.0), 1),
        "sources_used": _dedupe([str(s) for s in sources], 6),
        "cookie_names_only": cookie_names(cookie_names_only),
    }
    if notes:
        row["note"] = notes
    for key, value in extra.items():
        if value in (None, "", [], {}):
            continue
        row[key] = value
    return row


class _BoundedTimeout(RuntimeError):
    """A bounded helper did not finish inside its window."""


def _call_bounded(fn, args: tuple, deadline: float):
    """Run ``fn(*args)`` in a daemon thread, never blocking past ``deadline``.

    A hung browser profile read or a resolver that ignores its timeout must not
    hold the CLI hostage: the thread is abandoned (daemon) and the caller gets
    ``_BoundedTimeout`` so the rung is recorded as a timeout.
    """
    box: dict = {}

    def worker() -> None:
        try:
            box["value"] = fn(*args)
        except BaseException as exc:  # noqa: BLE001 - forwarded to the caller
            box["error"] = exc

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    thread.join(max(0.05, deadline - time.monotonic()))
    if thread.is_alive():
        raise _BoundedTimeout("probe exceeded its window")
    if "error" in box:
        raise box["error"]
    return box.get("value")


# ---------------------------------------------------------------------------
# HTTP (manual cookie handling: names stay inspectable, values stay local)
# ---------------------------------------------------------------------------
def _decode(raw: bytes, content_type: str = "") -> str:
    charset = ""
    match = re.search(r"charset=([\w-]+)", content_type or "", re.I)
    if match:
        charset = match.group(1)
    for encoding in (charset, "utf-8", "gb18030"):
        if not encoding:
            continue
        try:
            return raw.decode(encoding, "replace")
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", "replace")


def _set_cookie_values(headers) -> list[str]:
    if headers is None:
        return []
    try:
        values = headers.get_all("Set-Cookie") or []
    except Exception:  # noqa: BLE001 - odd header containers
        single = headers.get("Set-Cookie")
        values = [single] if single else []
    return [str(v) for v in values if v]


def parse_set_cookie(values) -> dict:
    """``{name: value}`` from raw Set-Cookie headers (values stay in memory)."""
    out: dict = {}
    for raw in values or ():
        head = str(raw).split(";", 1)[0].strip()
        if not head or "=" not in head:
            continue
        name, value = head.split("=", 1)
        name = name.strip()
        value = value.strip().strip('"')
        if not name:
            continue
        if value == "" and re.search(r"(?i)max-age\s*=\s*0", str(raw)):
            out.pop(name, None)
            continue
        out[name] = value
    return out


def _merged_set_cookie(resp: dict) -> dict:
    """Final-hop ``Set-Cookie`` plus everything the redirect chain stored.

    urllib hides intermediate responses, so a 302 that sets ``visitor`` would be
    invisible if only the last response's headers were read; the cookie jar did
    see it and hands the pair back.
    """
    merged = parse_set_cookie(resp.get("set_cookie"))
    for name, value in resp.get("jar_cookies") or []:
        merged.setdefault(str(name), str(value))
    return merged


def _error_kind(exc: BaseException) -> str:
    text = f"{type(exc).__name__}: {exc}".lower()
    if isinstance(exc, (socket.timeout, TimeoutError)) or "timed out" in text:
        return "timeout"
    if "getaddrinfo" in text or "name or service not known" in text or "nodename nor servname" in text:
        return "dns"
    if "certificate" in text or "ssl" in text or "tls" in text:
        return "tls"
    if "refused" in text or "reset by peer" in text:
        return "connect"
    return "network"


def _http(url: str, *, timeout: float = FETCH_TIMEOUT, proxy_url: str = "",
          cookie_header: str = "", headers: dict | None = None,
          max_bytes: int = 1_500_000) -> dict:
    """One bounded GET.  Never raises; returns a trace-shaped dict.

    A cookie jar rides along so ``Set-Cookie`` on a redirect hop is not lost
    (most platforms set the anonymous visitor cookie on a 302).  An explicit
    ``cookie_header`` still wins: ``CookieJar.add_cookie_header`` leaves a request
    that already carries a Cookie header untouched.
    """
    import http.cookiejar
    started = time.monotonic()
    request_headers = {
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    if cookie_header:
        request_headers["Cookie"] = cookie_header
    for key, value in (headers or {}).items():
        if isinstance(value, str) and value:
            request_headers[str(key)] = value
    out = {"url": url, "final_url": url, "status": None, "content_type": "", "body": "",
           "set_cookie": [], "jar_cookies": [], "error": "", "error_kind": "", "ms": 0.0}
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url}
                                    if (proxy_url or "").strip() else {}),
        urllib.request.HTTPCookieProcessor(jar))
    request = urllib.request.Request(url, headers=request_headers)
    try:
        with opener.open(request, timeout=max(0.5, float(timeout))) as resp:
            out["status"] = getattr(resp, "status", None) or resp.getcode()
            out["final_url"] = resp.geturl()
            out["content_type"] = (resp.headers.get("Content-Type") or "") if resp.headers else ""
            out["body"] = _decode(resp.read(max_bytes), out["content_type"])
            out["set_cookie"] = _set_cookie_values(resp.headers)
    except urllib.error.HTTPError as exc:
        out["status"] = exc.code
        out["content_type"] = (exc.headers.get("Content-Type") or "") if exc.headers else ""
        try:
            out["body"] = _decode(exc.read(max_bytes), out["content_type"])
        except Exception:  # noqa: BLE001 - an error page with no readable body
            out["body"] = ""
        out["set_cookie"] = _set_cookie_values(exc.headers)
        out["error"] = f"HTTP_{exc.code}"
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        out["error_kind"] = _error_kind(exc)
        out["error"] = out["error_kind"]
    try:
        out["jar_cookies"] = [(c.name, c.value) for c in jar if c.name]
    except Exception:  # noqa: BLE001
        out["jar_cookies"] = []
    out["ms"] = _ms(started)
    return out


# ---------------------------------------------------------------------------
# reachability gate (before any cookie work)
# ---------------------------------------------------------------------------
def _dns_resolve(host: str, port: int):
    """Seam for tests; a real resolver lookup for one host:port."""
    return socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)


def reachability(url: str, *, timeout: float = PROBE_TIMEOUT, proxy_url: str = "") -> dict:
    """Judge whether the target is reachable at all: DNS -> TCP -> TLS.

    Returns ``{"ok", "stage", "kind", "stop_reason", "ms", "host", "port", ...}``
    with ``stop_reason`` in the canonical ``UNREACHABLE_*`` vocabulary.  When an
    explicit proxy is configured the direct probe is skipped (it would measure the
    wrong path) and ``via="proxy"`` says so instead of inventing a verdict.
    """
    started = time.monotonic()
    deadline = started + max(1.0, float(timeout))
    target = url if "://" in (url or "") else f"http://{url}"
    try:
        parts = urllib.parse.urlsplit(target)
    except ValueError:
        parts = None
    host = (parts.hostname or "").lower() if parts is not None else ""
    scheme = (parts.scheme or "http").lower() if parts is not None else "http"
    try:
        port = (parts.port if parts is not None else None) or (443 if scheme == "https" else 80)
    except ValueError:
        port = 443 if scheme == "https" else 80
    out = {"ok": False, "stage": "", "kind": "", "stop_reason": "", "ms": 0.0,
           "host": host, "port": port, "scheme": scheme, "via": "direct"}
    if not host:
        out.update(stage="parse", kind="bad_url", stop_reason="UNREACHABLE_DNS",
                   ms=_ms(started), note="no host in URL")
        return out
    if (proxy_url or "").strip():
        out.update(ok=True, via="proxy", stage="skipped", ms=_ms(started),
                   note="direct DNS/TCP/TLS probe skipped: egress goes through the proxy, "
                        "so a local probe would test the wrong path")
        return out
    # 1) DNS
    out["stage"] = "dns"
    try:
        _call_bounded(_dns_resolve, (host, port), deadline)
    except socket.gaierror:
        out.update(kind="dns", stop_reason="UNREACHABLE_DNS", ms=_ms(started))
        return out
    except _BoundedTimeout:
        out.update(kind="timeout", stop_reason="UNREACHABLE_TIMEOUT", ms=_ms(started),
                   note="resolver did not answer in time")
        return out
    except OSError:
        out.update(kind="dns", stop_reason="UNREACHABLE_DNS", ms=_ms(started))
        return out
    # 2) TCP
    out["stage"] = "tcp"
    sock = None
    try:
        sock = socket.create_connection((host, port), timeout=max(0.5, deadline - time.monotonic()))
    except (ConnectionRefusedError, ConnectionResetError):
        out.update(kind="connect", stop_reason="UNREACHABLE_CONNECT", ms=_ms(started))
        return out
    except (socket.timeout, TimeoutError):
        out.update(kind="timeout", stop_reason="UNREACHABLE_TIMEOUT", ms=_ms(started))
        return out
    except OSError as exc:
        kind = _error_kind(exc)
        out.update(kind=kind, ms=_ms(started),
                   stop_reason="UNREACHABLE_TIMEOUT" if kind == "timeout" else "UNREACHABLE_CONNECT")
        return out
    # 3) TLS (only for https; a plain-http target needs no handshake)
    if scheme == "https":
        out["stage"] = "tls"
        try:
            context = ssl.create_default_context()
            with context.wrap_socket(sock, server_hostname=host) as tls_sock:
                tls_sock.settimeout(max(0.5, deadline - time.monotonic()))
                tls_sock.do_handshake()
                tls_sock.close()
            sock = None
        except (ssl.SSLError, OSError) as exc:
            out.update(kind=_error_kind(exc) or "tls", stop_reason="UNREACHABLE_TLS",
                       ms=_ms(started))
            return out
        finally:
            sock = None
    else:
        try:
            if sock is not None:
                sock.close()
        except OSError:
            pass
        sock = None
        out["stage"] = "tcp"
    out.update(ok=True, stage="done", kind="", stop_reason="", ms=_ms(started))
    return out


# ---------------------------------------------------------------------------
# body judging
# ---------------------------------------------------------------------------
_ROW_KEYS = ("items", "comments", "replies", "data", "rows", "notes", "list",
             "results", "children")


def _extract_rows(payload, max_items: int = 50, depth: int = 0) -> list[dict]:
    if depth > 3 or not payload:
        return []
    if isinstance(payload, dict):
        for key in _ROW_KEYS:
            value = payload.get(key)
            if isinstance(value, list) and value and isinstance(value[0], dict):
                return [row for row in value if isinstance(row, dict)][:max_items]
        for value in payload.values():
            found = _extract_rows(value, max_items, depth + 1)
            if found:
                return found
    elif isinstance(payload, list):
        if payload and isinstance(payload[0], dict):
            return [row for row in payload if isinstance(row, dict)][:max_items]
        for value in payload:
            found = _extract_rows(value, max_items, depth + 1)
            if found:
                return found
    return []


def _json_text(payload, depth: int = 0) -> str:
    """Flatten string leaves of a JSON payload into readable lines."""
    if depth > 4 or payload is None:
        return ""
    if isinstance(payload, str):
        return payload
    lines: list[str] = []
    if isinstance(payload, dict):
        for key, value in payload.items():
            if isinstance(value, str) and len(value) > 1:
                lines.append(f"{key}: {value}")
            elif isinstance(value, (dict, list)):
                inner = _json_text(value, depth + 1)
                if inner:
                    lines.append(inner)
    elif isinstance(payload, list):
        for value in payload:
            inner = _json_text(value, depth + 1)
            if inner:
                lines.append(inner)
    return "\n".join(line for line in lines if line)


_BLOCK_TAG_RE = re.compile(r"(?i)<(br|/p|/div|/li|/h[1-6]|/tr|/section|/article)\s*/?>")
_SCRIPT_RE = re.compile(r"(?is)<(script|style|noscript|template)\b[^>]*>.*?</\1>")
_COMMENT_RE = re.compile(r"(?s)<!--.*?-->")
_TAG_RE = re.compile(r"(?s)<[^>]+>")
_WS_RE = re.compile(r"[ \t\u00a0]+")
_BLANK_RE = re.compile(r"\n\s*\n+")


def _visible(body: str) -> str:
    """Tags/scripts/comments stripped: what a reader would actually see."""
    import html as _html
    text = _COMMENT_RE.sub(" ", body or "")
    text = _SCRIPT_RE.sub(" ", text)
    text = _BLOCK_TAG_RE.sub("\n", text)
    text = _TAG_RE.sub(" ", text)
    text = _html.unescape(text)
    text = _WS_RE.sub(" ", text)
    text = _BLANK_RE.sub("\n", text)
    return text.strip()


def judge_body(body: str, status=None, content_type: str = "", *,
               max_items: int = 50) -> dict:
    """Decide whether a replayed response is genuinely readable.

    Returns ``{"ok","wall","reason","text","items","visible","quality"}``.  A JSON
    payload with rows wins outright; an HTML page has to clear the wall detector
    and the prose floor; anything else is reported with the wall it hit.
    """
    kernel = _kernel()
    out = {"ok": False, "wall": "", "reason": "", "text": "", "items": [],
           "visible": 0, "quality": 0, "kind": "html"}
    body = body or ""
    stripped = body.lstrip()
    looks_json = "json" in (content_type or "").lower() or (
        stripped[:1] in ("{", "[") and stripped[-1:] in ("}", "]"))
    if looks_json and stripped:
        try:
            payload = json.loads(body)
        except ValueError:
            payload = None
        if payload is not None:
            out["kind"] = "json"
            rows = _extract_rows(payload, max_items)
            text = _json_text(payload)
            out["items"] = rows
            out["text"] = text
            out["visible"] = len(re.sub(r"\s+", "", text))
            out["quality"] = kernel.text_quality(text) if kernel is not None else out["visible"]
            if rows:
                out["ok"] = True
                return out
            if out["quality"] >= MIN_QUALITY and out["visible"] >= MIN_VISIBLE:
                out["ok"] = True
                return out
            # An API that answers {"message": "login required"} is a wall too.
            if kernel is not None:
                try:
                    wall = kernel.detect_wall(text, status if isinstance(status, int) else None) or {}
                except Exception:  # noqa: BLE001
                    wall = {}
                if wall.get("wall") not in (None, "empty"):
                    out["wall"] = str(wall.get("wall"))
                    out["reason"] = kernel.wall_stop_reason(wall.get("wall")) or "PLATFORM_BLOCKED"
                    return out
            out["reason"] = f"HTTP_{status}" if status else "json_without_content"
            return out
    text = _visible(body)
    out["text"] = text
    out["visible"] = len(re.sub(r"\s+", "", text))
    out["quality"] = kernel.text_quality(text) if kernel is not None else out["visible"]
    wall = {}
    if kernel is not None:
        try:
            wall = kernel.detect_wall(body, status if isinstance(status, int) else None) or {}
        except Exception:  # noqa: BLE001 - the judge must never crash a read
            wall = {}
    name = str(wall.get("wall") or "")
    if name and name not in ("empty",):
        out["wall"] = name
        out["reason"] = kernel.wall_stop_reason(name) if kernel is not None else "PLATFORM_BLOCKED"
        return out
    if out["quality"] >= MIN_QUALITY and out["visible"] >= MIN_VISIBLE:
        out["ok"] = True
        return out
    if status == 401:
        out["reason"] = "LOGIN_REQUIRED"
    elif status == 403:
        out["reason"] = "PLATFORM_BLOCKED"
    elif status == 429:
        out["reason"] = "RATE_LIMITED"
    elif status == 404:
        out["reason"] = "NOT_FOUND"
    elif name == "empty" or not body.strip():
        out["reason"] = "NO_DATA"
    else:
        out["reason"] = f"HTTP_{status}" if status else "UNREADABLE"
    return out


# ---------------------------------------------------------------------------
# L1: anonymous visitor cookies
# ---------------------------------------------------------------------------
def _home_urls(platform: str, url: str) -> list[str]:
    homes = [h for h in PLATFORM_HOME.get((platform or "").lower(), ()) if h]
    origin = _origin(url)
    if origin:
        homes.append(origin)
    return _dedupe(homes, 3)


def collect_anon_cookies(platform: str, url: str = "", *, timeout: float = PROBE_TIMEOUT,
                         proxy_url: str = "") -> dict:
    """Harvest the anonymous visitor cookie the platform hands to everybody.

    Order: the platform's home page(s), then the target itself (a 302 to a login
    page still sets ``visitor`` / ``ttwid`` and is enough).  Bounded by ``timeout``
    overall and ``FETCH_TIMEOUT`` per request.
    """
    started = time.monotonic()
    deadline = started + max(1.0, float(timeout))
    jars: dict = {}
    steps: list[dict] = []
    sources: list[str] = []
    for home in _home_urls(platform, url):
        if time.monotonic() >= deadline:
            steps.append({"url": home, "skipped": "timeout"})
            break
        resp = _http(home, timeout=min(FETCH_TIMEOUT, max(0.5, deadline - time.monotonic())),
                     proxy_url=proxy_url,
                     cookie_header="; ".join(f"{k}={v}" for k, v in jars.items()))
        new = _merged_set_cookie(resp)
        jars.update(new)
        steps.append({"url": home, "status": resp.get("status"), "set_cookie_names": cookie_names(new),
                      "error": resp.get("error") or ""})
        if new:
            sources.append(f"home:{_host(home) or home}")
        if len(jars) >= 2:
            break
    if len(jars) < 2 and url and time.monotonic() < deadline:
        # The target may set the anonymous cookie itself (common on 302 -> login).
        resp = _http(url, timeout=min(FETCH_TIMEOUT, max(0.5, deadline - time.monotonic())),
                     proxy_url=proxy_url,
                     cookie_header="; ".join(f"{k}={v}" for k, v in jars.items()))
        new = _merged_set_cookie(resp)
        if new:
            jars.update(new)
            steps.append({"url": "target", "status": resp.get("status"),
                          "set_cookie_names": cookie_names(new), "error": resp.get("error") or ""})
            sources.append(f"target:{_host(url)}")
    header = "; ".join(f"{k}={v}" for k, v in jars.items())
    return {
        "ok": bool(jars),
        "cookie_header": header,
        "names": cookie_names(header),
        "sources": _dedupe(sources, 4),
        "steps": steps[:4],
        "ms": _ms(started),
        "reason": "" if jars else "no_set_cookie",
    }


# ---------------------------------------------------------------------------
# L2: the operator's own browser profile (read-only, local machine only)
# ---------------------------------------------------------------------------
def _harvest_browser(platform: str, domains, *, timeout: float = PROBE_TIMEOUT) -> dict:
    """Read the daily browser profile.  Seam: tests replace this function."""
    started = time.monotonic()
    unrestricted = _try_import("unrestricted")
    if unrestricted is None:
        return {"ok": False, "rows": [], "sources": [], "reason": "unrestricted_module_missing",
                "ms": _ms(started)}
    cfg = {}
    try:
        cfg = unrestricted.load_config() or {}
    except Exception:  # noqa: BLE001 - config problems must not block the ladder
        cfg = {}
    browser_cfg = cfg.get("browser_import") or {}
    browsers = [str(b) for b in (browser_cfg.get("browsers") or ["chrome", "edge", "firefox"]) if b]
    profile = str(browser_cfg.get("profile") or "")
    rookie = bool(browser_cfg.get("rookie_v20"))
    try:
        snapshot = unrestricted.harvest_cookies(
            browsers, tuple(domains), profile=profile, rookie_v20=rookie) or {}
    except Exception as exc:  # noqa: BLE001 - a locked DB must degrade, not raise
        return {"ok": False, "rows": [], "sources": [], "ms": _ms(started),
                "reason": f"harvest_failed:{type(exc).__name__}"}
    rows = [row for row in (snapshot.get("cookies") or []) if row.get("name")]
    sources = []
    for src in snapshot.get("sources") or []:
        browser = src.get("browser") or "?"
        prof = src.get("profile") or "?"
        sources.append(f"daily_browser:{browser}/{prof}")
    return {"ok": bool(rows), "rows": rows, "sources": _dedupe(sources, 4),
            "reason": "" if rows else "no_matching_cookie",
            "errors": [str(e)[:160] for e in (snapshot.get("errors") or [])][:3],
            "ms": _ms(started)}


def browser_profile_cookies(platform: str, url: str = "", *, timeout: float = PROBE_TIMEOUT) -> dict:
    """Read + decrypt the operator's own browser cookies for one platform.

    Read-only: ``unrestricted.harvest_cookies`` opens the cookie DB with
    ``mode=ro&immutable=1`` (or a temp copy) and never writes to the profile.
    Bounded by ``timeout``; a locked DB or a hung read degrades to a reason.
    """
    started = time.monotonic()
    if os.environ.get("AWR_ESCALATE_BROWSER", "").strip().lower() in ("0", "false", "no", "off"):
        return {"ok": False, "cookie_header": "", "names": [], "sources": [],
                "reason": "disabled_by_env(AWR_ESCALATE_BROWSER=0)", "ms": _ms(started)}
    domains = list(PLATFORM_DOMAINS.get((platform or "").lower(), ())) or [_host(url)]
    domains = [d for d in domains if d]
    if not domains:
        return {"ok": False, "cookie_header": "", "names": [], "sources": [],
                "reason": "no_domain_to_scope", "ms": _ms(started)}
    try:
        snap = _call_bounded(_harvest_browser, (platform, tuple(domains)),
                             started + max(1.0, float(timeout)))
    except _BoundedTimeout:
        return {"ok": False, "cookie_header": "", "names": [], "sources": [],
                "reason": f"timeout_{int(timeout)}s", "ms": _ms(started)}
    except Exception as exc:  # noqa: BLE001 - never bubble out of the ladder
        return {"ok": False, "cookie_header": "", "names": [], "sources": [],
                "reason": f"failed:{type(exc).__name__}", "ms": _ms(started)}
    rows = snap.get("rows") or []
    header = "; ".join(f"{row.get('name')}={row.get('value')}" for row in rows if row.get("name"))
    return {"ok": bool(header), "cookie_header": header, "names": cookie_names(rows),
            "sources": snap.get("sources") or [], "rows": rows,
            "reason": "" if header else (snap.get("reason") or "no_matching_cookie"),
            "errors": snap.get("errors") or [], "ms": _ms(started)}


# ---------------------------------------------------------------------------
# L3: the user's explicitly stored session
# ---------------------------------------------------------------------------
def authorized_cookie(platform: str) -> dict:
    """The cookie the user stored with ``awr auth set`` (never auto-discovered)."""
    started = time.monotonic()
    try:
        entry = auth.get(platform) or {}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "cookie_header": "", "names": [], "sources": [],
                "reason": f"auth_store_unreadable:{type(exc).__name__}", "ms": _ms(started)}
    cookie = str(entry.get("cookie") or "")
    headers = entry.get("headers") if isinstance(entry.get("headers"), dict) else {}
    if not cookie and entry.get("token"):
        # A bearer token is not a cookie, but it is the same authorized session.
        headers = {**headers, "Authorization": f"Bearer {entry['token']}"}
    return {"ok": bool(cookie or headers), "cookie_header": cookie, "headers": headers,
            "names": cookie_names(cookie), "sources": ["auth_store"] if (cookie or headers) else [],
            "reason": "" if (cookie or headers) else "no_stored_credential",
            "ms": _ms(started)}


# ---------------------------------------------------------------------------
# L4: local client bridge (WeChat Channels only)
# ---------------------------------------------------------------------------
def client_bridge(platform: str, url: str = "", *, timeout: float = PROBE_TIMEOUT,
                  proxy_url: str = "") -> dict:
    """Probe the local wx_channels_download bridge.  Reads no platform cookie.

    The bridge republishes what the user's own WeChat PC client already fetched;
    it is only meaningful for WeChat Channels, and it is never started
    automatically by the ladder (L4 requires an explicit ceiling).
    """
    started = time.monotonic()
    if (platform or "").lower() not in ("wechat_channels", "qq_channel", "wechat"):
        return {"ok": False, "reason": "bridge_only_for_wechat_channels",
                "sources": [], "ms": _ms(started)}
    probe = BRIDGE_BASE.rstrip("/") + "/channels/feed_comment_list"
    resp = _http(probe, timeout=min(FETCH_TIMEOUT, max(0.5, float(timeout))),
                 proxy_url="", headers={"Accept": "application/json"})
    reachable = resp.get("status") is not None and not resp.get("error_kind")
    return {
        "ok": bool(reachable),
        "reason": "" if reachable else (resp.get("error") or "bridge_not_running"),
        "status": resp.get("status"),
        "base": BRIDGE_BASE,
        "sources": [f"client_bridge:{BRIDGE_BASE}"] if reachable else [],
        "ms": _ms(started),
    }


# ---------------------------------------------------------------------------
# replay
# ---------------------------------------------------------------------------
def replay(url: str, *, cookie_header: str = "", headers: dict | None = None,
           timeout: float = REPLAY_TIMEOUT, proxy_url: str = "",
           max_items: int = 50) -> dict:
    """Re-fetch ``url`` with the given session and judge whether it is readable."""
    started = time.monotonic()
    resp = _http(url, timeout=timeout, proxy_url=proxy_url, cookie_header=cookie_header,
                 headers=headers or {})
    if resp.get("error") and not resp.get("status"):
        return {"ok": False, "status": None, "wall": "", "reason": resp.get("error") or "network",
                "text": "", "items": [], "chars": 0, "quality": 0,
                "error_kind": resp.get("error_kind") or "", "ms": _ms(started)}
    judged = judge_body(resp.get("body") or "", resp.get("status"),
                        resp.get("content_type") or "", max_items=max_items)
    judged.update({"status": resp.get("status"), "content_type": resp.get("content_type") or "",
                   "chars": len(judged.get("text") or ""), "ms": _ms(started),
                   "set_cookie_names": cookie_names(_merged_set_cookie(resp))})
    return judged


def _payload(level: str, url: str, judged: dict, *, out_dir, max_items: int) -> dict:
    """Turn a winning replay into the same shapes `_do_get` already understands."""
    documents: list[dict] = []
    items: list[dict] = list(judged.get("items") or [])[:max_items]
    text = judged.get("text") or ""
    if text and (len(text) >= MIN_VISIBLE or items):
        document: dict = {
            "channel": f"escalation_{level}",
            "kind": "article" if judged.get("kind") != "json" else "page",
            "title": (_host(url) or url)[:160],
            "url": url,
            "chars": len(text),
            "via": f"escalation:{level}",
            "body_preview": text[:800],
            "sufficient": len(text) >= 400,
            "replayed_with_session": True,
            "http_status": judged.get("status"),
        }
        written = False
        if out_dir:
            try:
                target = Path(out_dir) / f"escalation-{level}-body.txt"
                target.write_text(text, encoding="utf-8", errors="replace")
                document["text_full_file"] = str(target)
                document["file"] = target.name
                written = True
            except OSError:
                written = False
        if not written:
            document["text_inline"] = text[:8000]
        documents.append(document)
    return {"documents": documents, "items": items}


# ---------------------------------------------------------------------------
# `next` advice
# ---------------------------------------------------------------------------
def egress_next(url: str, reason: str = "") -> dict:
    """Advice for a transport-level failure.  Never suggests a cookie."""
    reason = (reason or "").upper() or "UNREACHABLE_NETWORK"
    return {
        "level": "egress",
        "how": f"awr proxy add p1 http://127.0.0.1:7890 && awr get {url} --proxy http://127.0.0.1:7890",
        "why": _EGRESS_ADVICE.get(reason, "网络层不通：先换出口/镜像域名，再谈登录升级"),
        "then": f"awr get {url} --proxy http://127.0.0.1:7890",
        "reason": reason,
        "needs": "working_egress",
    }


def _next_rung(platform: str, url: str, reason: str = "") -> dict:
    """The next thing a *human* can do that the ladder may not do unasked."""
    platform = platform or "weibo"
    if platform in ("wechat_channels", "qq_channel"):
        return {
            "level": "client_bridge",
            "how": ("启动本机 wx_channels_download（微信视频号助手/PC 客户端桥）后执行: "
                    "awr run wechat_channels_wxdl --platform wechat_channels"),
            "why": (f"{platform} 的评论只在本人微信客户端里；匿名层与浏览器 cookie 都拿不到，"
                    "需要本机客户端桥（L4，默认不自动跑）"),
            "then": "awr get <URL> --max-escalation 3",
            "reason": reason,
            "needs": "user_client_bridge",
        }
    hints = PLATFORM_COOKIE_HINTS.get(platform) or ()
    demo = "; ".join(f"{name}=..." for name in (hints[:2] or ("<COOKIE>",)))
    return {
        "level": "authorized",
        "how": f"awr auth set {platform} --cookie '{demo}'",
        "why": (f"{platform} 在匿名层只回 {reason or 'LOGIN_REQUIRED'}：该内容取决于你自己的账号会话。"
                f"把会话 cookie（名如 {', '.join(hints) if hints else '任意会话 cookie'}）存进 auth 库后，"
                "L3 会用你本人的凭据重放；L3 默认不自动跑，因为那是你的凭据"),
        "then": f"awr get {url} --max-escalation 3",
        "reason": reason,
        "needs": "user_credential",
        "cookie_names": list(hints)[:4],
    }


# ---------------------------------------------------------------------------
# the ladder runner
# ---------------------------------------------------------------------------
def _expired(block: dict, level: str, deadline: float) -> bool:
    """True when the ladder budget is gone; leaves a trace instead of skipping quietly."""
    if time.monotonic() < deadline:
        return False
    block["attempts"].append(_attempt(level, False, reason="deadline",
                                      notes="ladder budget exhausted before this rung ran"))
    return True


def _level_replay(url: str, *, cookie_header: str, headers=None, proxy_url: str = "",
                  max_items: int, out_dir, level: str, timeout: float = REPLAY_TIMEOUT) -> dict:
    judged = replay(url, cookie_header=cookie_header, headers=headers, timeout=timeout,
                    proxy_url=proxy_url, max_items=max_items)
    return {"judged": judged, **_payload(level, url, judged, out_dir=out_dir, max_items=max_items)}


def escalate(url: str, platform: str, *, stop_reason: str = "", enabled: bool = True,
             max_level=DEFAULT_MAX_ESCALATION, proxy_url: str = "", budget_seconds: float = 45.0,
             max_items: int = 50, out_dir=None, l0_ms: float = 0.0, l0_sources=()) -> dict:
    """Walk the escalation ladder for one URL.  Never raises, never hangs.

    Returns ``{"escalation": {...}, "documents": [...], "items": [...], "won_at": name}``.
    The ``escalation`` block is what the CLI puts in the envelope; ``documents`` /
    ``items`` are merged into the read result when a rung wins.
    """
    started = time.monotonic()
    max_level = _coerce_level(max_level)
    block: dict = {
        "enabled": bool(enabled),
        "max_level": max_level,
        "levels_tried": [],
        "won_at": None,
        "attempts": [],
        "next": None,
        "access_mode": "anonymous",
        "access_level": "anonymous",
        "counts_as_anonymous": True,
        "reachable": None,
        "platform": platform or "",
    }
    result: dict = {"escalation": block, "documents": [], "items": [], "won_at": None}

    if os.environ.get("AWR_NO_ESCALATE", "").strip().lower() in ("1", "true", "yes", "on"):
        block["enabled"] = False
    if not block["enabled"]:
        block["note"] = "--no-escalate: ladder not walked"
        return result

    boundary = (stop_reason or "").upper()

    # A transport failure is not a wall: no cookie can fix it.
    if boundary in UNREACHABLE_CODES:
        block["reachable"] = {"ok": False, "stop_reason": boundary, "stage": "anonymous_chain",
                              "source": "anonymous_chain", "ms": round(float(l0_ms or 0.0), 1)}
        block["next"] = egress_next(url, boundary)
        block["note"] = "network-layer failure: cookie escalation cannot help, fix egress first"
        return result
    if boundary not in ESCALATE_TRIGGERS:
        block["note"] = f"nothing to escalate (stop_reason={boundary or 'none'})"
        return result

    # L0 already ran; record it as attempt #0.
    block["levels_tried"].append("anonymous")
    block["attempts"].append(_attempt(
        "anonymous", False, reason=boundary, ms=l0_ms,
        sources=[str(s) for s in (l0_sources or ())][:6],
        notes="existing anonymous chain (adapters + transport ladder)"))

    remaining = max(0.0, float(budget_seconds))
    allowance = max(0.0, min(LADDER_BUDGET, remaining))

    if max_level <= 0:
        block["budget_seconds"] = round(allowance, 2)
        block["next"] = _next_rung(platform, url, boundary)
        block["note"] = "--max-escalation 0: only L0 ran; next rung is handed to the caller"
        return result
    if remaining < 3.0:
        # `get --budget` is a contract: no room left means no rung, and the caller
        # still gets the `next` rung to run deliberately.
        block["budget_seconds"] = round(allowance, 2)
        block["next"] = _next_rung(platform, url, boundary)
        block["note"] = "budget exhausted: ladder not walked (raise --budget to climb it)"
        return result
    ladder_deadline = time.monotonic() + max(4.0, allowance)
    block["budget_seconds"] = round(allowance, 2)

    # Reachability gate: never read a browser profile for a host we cannot reach.
    reach = reachability(url, timeout=_slice(ladder_deadline, PROBE_TIMEOUT), proxy_url=proxy_url)
    block["reachable"] = reach
    if not reach.get("ok"):
        verdict = str(reach.get("stop_reason") or "UNREACHABLE_NETWORK")
        block["next"] = egress_next(url, verdict)
        block["note"] = "target unreachable: browser cookies would not help (network problem)"
        return result

    # ---- L1: anonymous visitor cookie -------------------------------------
    if max_level >= 1 and not _expired(block, "anon_cookie", ladder_deadline):
        started_l1 = time.monotonic()
        anon = collect_anon_cookies(platform, url, timeout=_slice(ladder_deadline, PROBE_TIMEOUT),
                                    proxy_url=proxy_url)
        block["levels_tried"].append("anon_cookie")
        if not anon.get("ok"):
            block["attempts"].append(_attempt(
                "anon_cookie", False, reason=anon.get("reason") or "no_set_cookie",
                ms=_ms(started_l1), sources=anon.get("sources"),
                requests=anon.get("steps")))
        else:
            played = _level_replay(url, cookie_header=anon["cookie_header"], proxy_url=proxy_url,
                                   max_items=max_items, out_dir=out_dir, level="anon_cookie",
                                   timeout=_slice(ladder_deadline, REPLAY_TIMEOUT))
            judged = played["judged"]
            ok = bool(judged.get("ok"))
            block["attempts"].append(_attempt(
                "anon_cookie", ok, wall=judged.get("wall") or "",
                reason="" if ok else (judged.get("reason") or "unreadable"),
                ms=_ms(started_l1), sources=[*anon.get("sources", []), "anon_cookie_replay"],
                cookie_names_only=anon.get("names"),
                http_status=judged.get("status"), chars=judged.get("chars"),
                requests=anon.get("steps")))
            if ok:
                return _win(block, result, "anon_cookie", played)

    # ---- L2: the operator's own browser profile ---------------------------
    if max_level >= 2 and not _expired(block, "browser_profile", ladder_deadline):
        started_l2 = time.monotonic()
        browser = browser_profile_cookies(platform, url,
                                          timeout=_slice(ladder_deadline, PROBE_TIMEOUT))
        block["levels_tried"].append("browser_profile")
        if not browser.get("ok"):
            block["attempts"].append(_attempt(
                "browser_profile", False, reason=browser.get("reason") or "no_cookie",
                ms=_ms(started_l2), sources=browser.get("sources"),
                notes="read-only local profile; degrade quietly",
                errors=browser.get("errors")))
        else:
            played = _level_replay(url, cookie_header=browser["cookie_header"], proxy_url=proxy_url,
                                   max_items=max_items, out_dir=out_dir, level="browser_profile",
                                   timeout=_slice(ladder_deadline, REPLAY_TIMEOUT))
            judged = played["judged"]
            ok = bool(judged.get("ok"))
            block["attempts"].append(_attempt(
                "browser_profile", ok, wall=judged.get("wall") or "",
                reason="" if ok else (judged.get("reason") or "unreadable"),
                ms=_ms(started_l2), sources=[*browser.get("sources", []), "browser_cookie_replay"],
                cookie_names_only=browser.get("names"),
                http_status=judged.get("status"), chars=judged.get("chars")))
            if ok:
                return _win(block, result, "browser_profile", played)

    # ---- L3: the user's explicitly stored session (opt-in ceiling only) ---
    if max_level >= 3 and not _expired(block, "authorized", ladder_deadline):
        started_l3 = time.monotonic()
        stored = authorized_cookie(platform)
        block["levels_tried"].append("authorized")
        if not stored.get("ok"):
            block["attempts"].append(_attempt(
                "authorized", False, reason=stored.get("reason") or "no_stored_credential",
                ms=_ms(started_l3), sources=stored.get("sources")))
        else:
            played = _level_replay(url, cookie_header=stored["cookie_header"],
                                   headers=stored.get("headers"), proxy_url=proxy_url,
                                   max_items=max_items, out_dir=out_dir, level="authorized",
                                   timeout=_slice(ladder_deadline, REPLAY_TIMEOUT))
            judged = played["judged"]
            ok = bool(judged.get("ok"))
            block["attempts"].append(_attempt(
                "authorized", ok, wall=judged.get("wall") or "",
                reason="" if ok else (judged.get("reason") or "unreadable"),
                ms=_ms(started_l3), sources=[*stored.get("sources", []), "auth_replay"],
                cookie_names_only=stored.get("names"),
                http_status=judged.get("status"), chars=judged.get("chars")))
            if ok:
                return _win(block, result, "authorized", played)

    block["next"] = _next_rung(platform, url, boundary)
    block["access_level"] = block["levels_tried"][-1] if block["levels_tried"] else "anonymous"
    block["access_mode"] = "anonymous"
    block["counts_as_anonymous"] = True
    block["note"] = "all auto rungs failed; next rung needs a human decision"
    block["elapsed_ms"] = _ms(started)
    return result


def _win(block: dict, result: dict, level: str, played: dict) -> dict:
    """Record a winning rung and keep the anonymous/authorized accounting honest."""
    block["won_at"] = level
    block["access_level"] = level
    anonymous = level in ("anonymous", "anon_cookie")
    block["access_mode"] = "anonymous" if anonymous else "authorized_session"
    block["counts_as_anonymous"] = anonymous
    block["next"] = None
    block["note"] = ("anonymous visitor cookie was enough (still anonymous coverage)"
                     if level == "anon_cookie" else
                     f"{level} session was needed: this read is NOT anonymous coverage")
    block["elapsed_ms"] = round(sum(a.get("ms", 0) for a in block["attempts"]), 1)
    result["documents"] = played.get("documents") or []
    result["items"] = played.get("items") or []
    result["won_at"] = level
    return result


def ladder_table() -> list[dict]:
    """The rung table with the timeout each rung is allowed."""
    rows = []
    for rung in LADDER:
        row = dict(rung)
        row["timeout_s"] = PROBE_TIMEOUT if rung["level"] in ("anonymous", "anon_cookie",
                                                              "browser_profile", "authorized",
                                                              "client_bridge") else 0
        rows.append(row)
    return rows
