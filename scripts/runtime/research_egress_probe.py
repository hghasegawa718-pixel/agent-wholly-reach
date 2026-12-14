"""Egress reachability probe: separate "this machine cannot reach it" from "the platform blocked you".

`research_access_doctor.py` answers *which credentialed route is ready*. This answers a different
question that used to be collapsed into one useless `PLATFORM_BLOCKED`:

    DNS_FAIL / CONNECT_REFUSED / TLS_ERROR / TIMEOUT   -> unreachable_from_here
    HTTP 402 / 429 / 451 / area block / captcha / WAF  -> blocked_by_platform
    HTTP 200 + thin body + wall fingerprint            -> walled_soft (200 but not readable)
    HTTP 200 + real body                               -> reachable

Stdlib only. No credentials are read; every request is an anonymous GET.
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
import concurrent.futures
import json
import os
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from research_egress import (  # noqa: E402
    classify_error,
    describe as describe_egress,
    direct_token,
    open_with_egress,
    retry_disabled,
)

SCHEMA = "research-egress-probe-v1"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

#: url -> human label. Deliberately small: enough to tell "my network" from "the platform".
DEFAULT_TARGETS: dict[str, str] = {
    "bilibili": "https://www.bilibili.com/",
    "weibo": "https://m.weibo.cn/",
    "zhihu": "https://www.zhihu.com/",
    "xiaohongshu": "https://www.xiaohongshu.com/",
    "douyin": "https://www.douyin.com/",
    "wechat_mp": "https://mp.weixin.qq.com/",
    "github": "https://api.github.com/",
    "x": "https://api.x.com/",
    "reddit": "https://www.reddit.com/",
    "youtube": "https://www.youtube.com/",
    "36kr": "https://36kr.com/",
    "volcengine": "https://www.volcengine.com/",
    "jina_reader": "https://r.jina.ai/https://example.com/",
    "wayback": "https://web.archive.org/",
    "searx": "https://searx.be/",
    "duckduckgo": "https://lite.duckduckgo.com/lite/?q=test",
}

WALL_SIGNATURES: dict[str, list[str]] = {
    "quota": ["Insufficient Balance", "insufficient_quota", "余额不足"],
    # Deliberately specific. A bare "captcha"/"验证码" matched the *normal login UI* of
    # zhihu (which offers "验证码登录" as a button) and flagged a readable page as walled.
    "captcha": ["antip=", "SourceVerifyCode", "geetest", "nc_1_n1z", "sec-captcha",
                "captcha-image", "click to verify", "verify you are human",
                "请完成下方验证", "请拖动滑块", "点击按钮开始验证"],
    "cf_challenge": ["Just a moment", "__cf_chl", "cf-challenge"],
    "security_check": ["安全检测", "访问验证", "人机验证", "滑动验证", "请完成验证"],
    "login_wall": ["请登录后查看", "登录后查看", "sign in to continue"],
    "js_shell": ["enable JavaScript", "需要开启 JavaScript"],
    # "SSRF" alone is a normal word in security write-ups; only the proxy fingerprint means a wall.
    "ssrf_proxy": ["benchmarking range", "Fake-IP", "is in a benchmarking range"],
    "area_block": ["not available in your region", "该内容暂不支持在当前地区"],
    # Anti-bot interstitial that *renders as a page*: mirrors hand back 573 chars of
    # "安全验证 - 知乎" with HTTP 200, which used to count as a successful read.
    "unhuman": ["安全验证 - 知乎", "account/unhuman", "您当前请求存在异常"],
    # Baidu's interstitial, usually served to a mirror rather than to us: jina answers
    # 200 with "Title: 百度安全验证 … Warning: Target URL returned error 403: Forbidden".
    # A ledger entry was recorded as access=opened/content=valid on exactly this page and
    # then cited as evidence -- the red-team auditor caught it. Both the title and jina's
    # own "Returned error <code>" preface are walls, because a mirror relaying a blocked
    # page is not a read.
    "security_check_baidu": ["百度安全验证", "Baidu Security Verification",
                             "Target URL returned error", "Returned error 403"],
    # Zhihu's own soft-404 ("you have reached a wasteland with no knowledge").
    "dead_page": ["没有知识存在的荒原"],
    # Wechat's verify page has three faces. Only the first says 环境异常; the other two do not,
    # so a mobile-UA response (17,692 chars) read as content while actually being
    # "var PAGE_MID='mmbizwap:secitptpage/verify.html'" plus the TCaptcha bundle.
    "wechat_verify": ["环境异常", "secitptpage/verify.html", "wappoc_appmsgcaptcha",
                      "TCaptcha.js", "captcha.gtimg.com/TCaptcha"],
    # tieba answers 403 with an empty body -- not a proxy failure, a refusal. Naming it keeps
    # EGRESS_BLOCKED meaning "my side is broken" rather than "they said no".
    "tieba_refused": ["tieba.baidu.com", "百度贴吧"],
    # reddit's logged-out shell. old.reddit.com answers 200 with ~340 KB of markup whose title
    # is "Welcome to Reddit"; there is no post text anywhere in it (class="md" appears zero
    # times). Deliberately a HARD wall: the body is huge, so the soft-wall length guard would
    # never fire, and a 340 KB login screen is exactly what a naive reader treats as success.
    "reddit_login": ["Welcome to Reddit",
                     "Log in or sign up to personalize your feed",
                     "reddit.com/login?dest"],
}

THIN_BODY_CHARS = 150
#: Walls that only count as walls when the page body is thin. A 780-character page that
#: merely *mentions* a captcha widget (bilibili ships one in a login modal) is readable.
SOFT_WALL_KINDS = frozenset({"captcha", "cf_challenge", "security_check", "js_shell",
                             "login_wall"})
SOFT_WALL_MAX_CHARS = 600
#: 198.18.0.0/15 is RFC 2544 benchmarking space; local proxies (Clash/Surge fake-IP) hand these out.
#: Scrapers that refuse benchmarking ranges surface it as an SSRF error, which looks like a site block.
FAKE_IP_PREFIXES = ("198.18.", "198.19.")


def is_fake_ip(address: str) -> bool:
    return any(address.startswith(prefix) for prefix in FAKE_IP_PREFIXES)


def _visible_text(body: str) -> str:
    import re

    text = re.sub(r"<script[\s\S]*?</script>", " ", body, flags=re.I)
    text = re.sub(r"<style[\s\S]*?</style>", " ", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def detect_walls(body: str) -> list[str]:
    low = body.lower()
    hits = []
    for wall, signatures in WALL_SIGNATURES.items():
        for sig in signatures:
            if sig.lower() in low:
                hits.append(f"{wall}:{sig}")
                break
    return hits


def blocking_walls(body: str, visible_chars: int) -> list[str]:
    """Walls that actually justify calling the page unreadable.

    Soft kinds (captcha / CF challenge / security check / JS shell) only block when the
    visible body is thin, because their markers also appear in ordinary pages as UI text.
    """
    hits = detect_walls(body)
    return [hit for hit in hits
            if hit.split(":", 1)[0] not in SOFT_WALL_KINDS or visible_chars < SOFT_WALL_MAX_CHARS]


def probe_one(url: str, timeout: float = 8.0, proxy: str | None = None) -> dict[str, Any]:
    """Probe one URL and, when the *network* fails, ask the same URL on the proxy once.

    The bucket vocabulary does not change. What changes is that "direct died" is no
    longer the final word: a transport failure (TLS EOF / reset / timeout / DNS) gets one
    retry through the host's own proxy (see ``research_egress``). When that retry gets an
    HTTP answer, ``reason`` says so — ``DIRECT_SSL_EOF_PROXY_OK`` means "this host's exit
    was interfered with"; the same URL on another exit was readable.
    """
    host = urllib.parse.urlparse(url).hostname or ""
    result: dict[str, Any] = {"url": url, "host": host, "dns": False, "tcp": False, "tls": None,
                              "http_status": None, "visible_chars": 0, "walls": [], "ms": 0,
                              "reachable": False, "blocked_by_platform": False, "unreachable_from_here": False,
                              "reason": None, "egress_used": "direct", "direct_error": None,
                              "proxy_source": "none"}
    started = time.time()
    failure_reason: str | None = None
    failure_detail = ""
    try:
        infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
        result["dns"] = True
        resolved = sorted({info[4][0] for info in infos})
        result["resolved"] = resolved[:3]
        if any(is_fake_ip(addr) for addr in resolved):
            result["fake_ip_dns"] = True
            result["fake_ip_note"] = (
                "DNS 返回 198.18/15（代理 fake-IP 段）。抓取工具若做 SSRF 防护会据此拒抓，"
                "表现为 'benchmarking range' 报错——这是本机代理特征，不是网站封禁。"
            )
    except OSError as exc:
        failure_reason = f"DNS_FAIL: {type(exc).__name__}"
        failure_detail = f"{type(exc).__name__}: {exc}"[:300]

    if failure_reason is None:
        try:
            sock = socket.create_connection((host, 443), timeout=timeout)
            result["tcp"] = True
            context = ssl.create_default_context()
            with context.wrap_socket(sock, server_hostname=host) as tls_sock:
                result["tls"] = tls_sock.version()
        except (OSError, ssl.SSLError) as exc:
            failure_reason = (f"{'TLS_ERROR' if isinstance(exc, ssl.SSLError) else 'CONNECT_FAIL'}: "
                              f"{type(exc).__name__}")
            failure_detail = f"{type(exc).__name__}: {exc}"[:300]

    headers = {
        "User-Agent": UA,
        "Accept": "text/html,application/json,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Accept-Encoding": "identity",
    }
    body = ""
    if failure_reason is None:
        request = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=timeout, context=ssl.create_default_context()) as resp:
                result["http_status"] = resp.status
                body = resp.read(300_000).decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            result["http_status"] = exc.code
            try:
                body = exc.read(120_000).decode("utf-8", "replace") if exc.fp else ""
            except OSError:
                body = ""
        except Exception as exc:  # noqa: BLE001 - any transport failure is a reachability fact
            failure_reason = f"FETCH_FAIL: {type(exc).__name__}"
            failure_detail = f"{type(exc).__name__}: {exc}"[:300]

    # --- one proxy retry when the transport (not the platform) failed -----------
    direct_failed = False
    direct_token_used = ""
    if failure_reason is not None:
        result["direct_error"] = failure_detail or failure_reason
        got = open_with_egress(url, headers=headers, timeout=timeout, explicit_proxy=proxy,
                               skip_direct=True, direct_error=failure_detail or failure_reason)
        result["retry_skipped"] = got.get("retry_skipped") or ""
        result["egress_attempts"] = got.get("attempts") or []
        if got.get("status") is not None:
            # The proxy reached the peer: the failure was this host's exit, not a ban.
            direct_failed = True
            direct_token_used = direct_token(classify_error(failure_detail or failure_reason))
            result["egress_used"] = got.get("egress") or "direct"
            result["proxy_source"] = got.get("proxy_source") or "none"
            result["http_status"] = got.get("status")
            result["dns"] = True
            result["tcp"] = True
            body = got.get("text") or ""
        else:
            if len(got.get("attempts") or []) > 1:
                result["proxy_source"] = got.get("proxy_source") or "none"
                result["reason"] = (f"DIRECT_{direct_token(classify_error(failure_detail or failure_reason))}"
                                    f"_PROXY_FAIL")
            else:
                result["reason"] = failure_reason
            result["unreachable_from_here"] = True
            result["ms"] = int((time.time() - started) * 1000)
            return result

    visible = _visible_text(body)
    result["visible_chars"] = len(visible)
    result["walls"] = detect_walls(body)
    result["head"] = visible[:120]

    blocking = blocking_walls(body, len(visible))
    status = result["http_status"]
    prefix = f"DIRECT_{direct_token_used}_" if direct_failed else ""
    if status in (402, 429, 451) or (status and status >= 500 and not blocking):
        result["blocked_by_platform"] = True
        result["reason"] = f"{prefix}HTTP_{status}" if direct_failed else f"HTTP_{status}"
    elif blocking:
        result["blocked_by_platform"] = True
        result["reason"] = (f"{prefix}{blocking[0].split(':')[0]}" if direct_failed
                            else blocking[0].split(":")[0])
    elif status == 200 and len(visible) >= THIN_BODY_CHARS:
        result["reachable"] = True
        if direct_failed:
            # "direct died, the same URL answered on another exit": an egress problem.
            result["reason"] = f"{prefix}PROXY_OK"
    elif status == 200:
        result["blocked_by_platform"] = True
        result["reason"] = (f"{prefix}THIN_BODY_WALLED_SOFT" if direct_failed
                            else "THIN_BODY_WALLED_SOFT")
    else:
        result["blocked_by_platform"] = True
        result["reason"] = f"{prefix}HTTP_{status}" if direct_failed else f"HTTP_{status}"
    result["ms"] = int((time.time() - started) * 1000)
    return result


def probe_all(targets: dict[str, str] | None = None, timeout: float = 8.0,
              workers: int = 8, proxy: str | None = None) -> dict[str, Any]:
    targets = targets or DEFAULT_TARGETS
    results: dict[str, Any] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {}
        for name, url in targets.items():
            # Positional (url, timeout) keeps probe_one cache/test doubles working;
            # the proxy only rides along when the caller actually named one.
            futures[pool.submit(probe_one, url, timeout) if not proxy
                    else pool.submit(probe_one, url, timeout, proxy)] = name
        for future in concurrent.futures.as_completed(futures):
            results[futures[future]] = future.result()
    buckets = {
        "reachable": sorted(k for k, v in results.items() if v["reachable"]),
        "blocked_by_platform": sorted(k for k, v in results.items() if v["blocked_by_platform"]),
        "unreachable_from_here": sorted(k for k, v in results.items() if v["unreachable_from_here"]),
    }
    return {
        "schema": SCHEMA,
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "anonymous_only": True,
        "credentials_read": False,
        "egress": describe_egress(None if not retry_disabled()
                                  else {"proxy": "", "source": "disabled"}),
        "egress_used": {k: v.get("egress_used") for k, v in results.items()},
        "buckets": buckets,
        "results": results,
        "interpretation": {
            "reachable": "DNS+TCP+TLS+HTTP 都通，且有实质正文——读不到页面时问题在解析/登录态，不在网络",
            "blocked_by_platform": "网络通但被平台挡：验证码/安全检测/登录墙/区域限制/配额——换镜像或换出口",
            "unreachable_from_here": "本机到不了：DNS/端口/TLS/超时——换出口或代理，换平台没意义",
            "DIRECT_*_PROXY_OK": "直连传输层失败、代理拿到 HTTP 应答：是本机出口被干扰，不是平台封禁"
                                 "（egress_used=proxy:PORT, direct_error 保留第一次失败原因）",
        },
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", action="append", default=None,
                        help="extra/override target as name=https://... (repeatable)")
    parser.add_argument("--only", default=None, help="comma separated target names to keep")
    parser.add_argument("--timeout", type=float, default=8.0)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--proxy", default=None,
                        help="explicit egress proxy for the retry (default: env -> wininet -> "
                             "known local ports -> none)")
    parser.add_argument("--no-proxy-retry", action="store_true",
                        help="never retry a dead direct connection on the proxy")
    parser.add_argument("--output", default=None, help="write JSON report to this path (UTF-8)")
    args = parser.parse_args(argv)

    targets = dict(DEFAULT_TARGETS)
    for item in args.target or []:
        if "=" not in item:
            parser.error("--target must be name=https://url")
        name, url = item.split("=", 1)
        targets[name.strip()] = url.strip()
    if args.only:
        keep = {n.strip() for n in args.only.split(",") if n.strip()}
        unknown = keep - set(targets)
        if unknown:
            parser.error(f"unknown target(s): {sorted(unknown)}; known: {sorted(targets)}")
        targets = {k: v for k, v in targets.items() if k in keep}

    if args.no_proxy_retry:
        os.environ["DRL_NO_EGRESS_RETRY"] = "1"
    report = probe_all(targets, timeout=args.timeout, workers=args.workers,
                       proxy=args.proxy)
    if args.output:
        from pathlib import Path

        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        report["output"] = str(path)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
