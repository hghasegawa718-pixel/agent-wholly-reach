"""Record the anonymous comment boundary of a public WeChat Channels feed.

The finder-preview page for a public sph link is fetched anonymously. Its own
same-origin JavaScript bundle is read as a public asset and searched for
comment API markers. The observed preview bundle has no comment-list request;
its comment control hands off to WeixinJSBridge / a QR prompt. This adapter
records that interface-level fact with raw bytes and SHA-256 receipts. It does
not read cookies, tokens, browser profiles or login state, and it never claims
a comment list is complete.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-wechat-channels-comment-gate-v1"
SPH_RE = re.compile(r"^(?:https?://(?:www\.)?weixin\.qq\.com/sph/)?([A-Za-z0-9_-]{6,40})/?$")
SCRIPT_RE = re.compile(r"<script[^>]+src=[\"']([^\"']+)[\"']", re.I)
COMMENT_API_MARKERS = (
    "get_comment_list", "getCommentList", "comment/list", "commentListApi",
    "api/feed/comment", "cgi-bin/comment", "appmsg_comment",
)
WECHAT_REDIRECT_MARKERS = (
    "WeixinJSBridge", "\u626b\u7801\u524d\u5f80\u5fae\u4fe1\u89c6\u9891\u53f7",
    "\u67e5\u770b\u8bc4\u8bba", "\\u626b\\u7801\\u524d\\u5f80\\u5fae\\u4fe1\\u89c6\\u9891\\u53f7",
    "\\u67e5\\u770b\\u8bc4\\u8bba", "openFinderView",
)
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sph_id(value: str) -> str:
    match = SPH_RE.match((value or "").strip())
    if not match:
        raise ValueError("public sph URL or bare sph id required")
    return match.group(1)


def opener_for(proxy: str | None):
    if not proxy:
        return urllib.request.build_opener()
    return urllib.request.build_opener(urllib.request.ProxyHandler(
        {"http": proxy, "https": proxy}))


def fetch_bytes(opener, url: str, referer: str | None, timeout: int, limit: int) -> dict[str, Any]:
    headers = {"User-Agent": UA, "Accept": "*/*"}
    if referer:
        headers["Referer"] = referer
    try:
        with opener.open(urllib.request.Request(url, headers=headers), timeout=timeout) as response:
            raw = response.read(limit + 1)
            return {"http_status": response.status, "raw": raw[:limit],
                    "final_url": response.geturl(), "error": None}
    except urllib.error.HTTPError as exc:
        return {"http_status": exc.code, "raw": exc.read(min(4096, limit)),
                "final_url": None, "error": "http_" + str(exc.code)}
    except Exception as exc:
        return {"http_status": None, "raw": b"", "final_url": None,
                "error": type(exc).__name__}


def markers(text: str, values: tuple[str, ...]) -> list[str]:
    return [value for value in values if value in text]


def run(args: argparse.Namespace) -> int:
    short = sph_id(args.target)
    out = Path(args.output_dir).resolve()
    marker = out / "wechat-channels-comment-gate-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    opener = opener_for(args.proxy)
    page_url = "https://channels.weixin.qq.com/finder-preview/pages/sph?id=" + short
    page = fetch_bytes(opener, page_url, None, args.timeout, 2_000_000)
    page_path = out / "finder-page.html"
    page_path.write_bytes(page["raw"])
    page_text = page["raw"].decode("utf-8", "replace")
    scripts = []
    script_texts = []
    if page["error"] is None and len(page["raw"]) <= 2_000_000:
        for src in SCRIPT_RE.findall(page_text)[:args.max_scripts]:
            script_url = urllib.parse.urljoin(page["final_url"] or page_url, src)
            if not script_url.startswith(("https://res.wx.qq.com/", "https://channels.weixin.qq.com/")):
                continue
            got = fetch_bytes(opener, script_url, page_url, args.timeout, 8_000_000)
            digest = sha256(got["raw"]) if got["raw"] else None
            if digest:
                js_dir = out / "js"
                js_dir.mkdir(exist_ok=True)
                (js_dir / (digest[:16] + ".js")).write_bytes(got["raw"])
            scripts.append({
                "url_origin": urllib.parse.urlsplit(script_url).netloc,
                "http_status": got["http_status"], "bytes": len(got["raw"]),
                "sha256": digest, "error": got["error"],
            })
            if got["error"] is None:
                script_texts.append(got["raw"].decode("utf-8", "replace"))
    combined = page_text + "\n" + "\n".join(script_texts)
    api_markers = markers(combined, COMMENT_API_MARKERS)
    redirect_markers = markers(combined, WECHAT_REDIRECT_MARKERS)
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "target_id": short,
        "page_url": page_url,
        "http_status": page["http_status"],
        "page_sha256": sha256(page["raw"]) if page["raw"] else None,
        "page_bytes": len(page["raw"]),
        "error": page["error"],
        "authentication": "none",
        "cookies_read": False,
        "tokens_read": False,
        "browser_profile_used": False,
        "automatic_retries": 0,
        "proxy_used": bool(args.proxy),
        "scripts": scripts,
        "comment_api_markers_found": api_markers,
        "wechat_redirect_markers_found": redirect_markers,
        "comment_api_found": bool(api_markers),
        "wechat_comment_handoff_found": bool(redirect_markers),
        "comment_count_hint_present": bool(re.search(r"commentCountFmt", combined)),
        "complete": False,
        "limitations": [
            "This is an anonymous boundary probe, not a comment reader.",
            "Only the public preview page and its same-origin/WeChat-hosted scripts are inspected.",
            "A public comment counter is a hint and never proves equal coverage.",
            "No login, cookie, token, CAPTCHA bypass or identity rotation is performed.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "schema": SCHEMA, "status": "ok" if page["error"] is None else "failed",
        "scripts": len(scripts), "comment_api_found": result["comment_api_found"],
        "wechat_comment_handoff_found": result["wechat_comment_handoff_found"],
        "complete": False,
    }, ensure_ascii=True))
    return 0 if page["error"] is None else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, help="public sph URL or bare id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None,
                        help="Optional explicit http(s)://host:port proxy, no credentials")
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--max-scripts", type=int, default=12)
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 120 or not 1 <= args.max_scripts <= 30:
        parser.error("timeout 5-120 and max-scripts 1-30 required")
    try:
        return run(args)
    except (ValueError, OSError) as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": str(exc) if isinstance(exc, ValueError) else type(exc).__name__},
                         ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
