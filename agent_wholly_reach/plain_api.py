"""Plain-HTTP platform APIs that need no signature at all.

Some platforms expose an *app* endpoint next to the guarded web one. Douyin is the clear
case: `/aweme/v1/web/aweme/detail/` sits behind the Argus gateway (403
`Blocked by ArgusSecurityPlugin Uifid Not Found`), while the app feed endpoint answers the
same question with no cookie, no `a_bogus`, no `UIFID`:

    https://api5-normal-c-hl.amemv.com/aweme/v1/feed/?aweme_id=<id>&aid=1128
    https://aweme.snssdk.com/aweme/v1/feed/?aweme_id=<id>&aid=1128        (backup)

Measured 2026-12-11: HTTP 200, 443 KB, 7 aweme objects, real `desc`/`author`/`statistics`
for a video whose web detail endpoint returned 403 in the same session.

Read-only, anonymous, no credentials. Mobile UA matters: the web UA gets the guarded path.
"""
from __future__ import annotations

import json
import ssl
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

MOBILE_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
             "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
ANDROID_UA = ("Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/131.0.0.0 Mobile Safari/537.36")

#: platform -> name -> ordered endpoint templates (first success wins).
ENDPOINTS: dict[str, dict[str, tuple[str, ...]]] = {
    "douyin": {
        # App feed protocol: bypasses ArgusSecurityPlugin entirely.
        "detail": (
            "https://api5-normal-c-hl.amemv.com/aweme/v1/feed/?aweme_id={aweme_id}&aid=1128",
            "https://aweme.snssdk.com/aweme/v1/feed/?aweme_id={aweme_id}&aid=1128",
        ),
        # Hot search billboard is also plain JSON.
        "hotsearch": ("https://iesdouyin.com/web/api/v2/hotsearch/billboard/word/",),
    },
}

TEXT_KEYS = ("desc", "text", "content", "title")


def _request_json(url: str, *, timeout: float = 15.0, ua: str = MOBILE_UA,
                  proxy: str | None = None) -> dict[str, Any]:
    headers = {
        "User-Agent": ua,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.5",
        "Accept-Encoding": "identity",
    }
    handlers = [urllib.request.HTTPSHandler(context=ssl.create_default_context())]
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    request = urllib.request.Request(url, headers=headers)
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(2_000_000)
            status = response.status
    except urllib.error.HTTPError as exc:
        body = b""
        try:
            body = exc.read(200_000) if exc.fp else b""
        except OSError:
            body = b""
        return {"ok": False, "status": exc.code, "bytes": len(body),
                "error": _classify(body.decode("utf-8", "replace")),
                "url": url}
    except Exception as exc:  # noqa: BLE001 - transport failure is a recorded fact
        return {"ok": False, "status": None, "bytes": 0,
                "error": f"{type(exc).__name__}: {str(exc)[:120]}", "url": url}
    text = raw.decode("utf-8", "replace")
    try:
        payload = json.loads(text)
    except ValueError:
        return {"ok": False, "status": status, "bytes": len(raw),
                "error": "non_json_response", "text_head": text[:200], "url": url}
    if isinstance(payload, dict) and payload.get("status_code") not in (None, 0):
        return {"ok": False, "status": status, "bytes": len(raw),
                "error": f"status_code={payload.get('status_code')}", "json": payload, "url": url}
    return {"ok": True, "status": status, "bytes": len(raw), "json": payload, "url": url}


def _classify(text: str) -> str:
    low = (text or "").lower()
    if "argussecurityplugin" in low or "uifid" in low:
        return "ARGUS_BLOCKED"
    if any(marker in low for marker in ("verify", "captcha")) or \
            any(marker in (text or "") for marker in ("滑块", "验证", "人机", "安全检测")):
        return "CAPTCHA"
    if "forbidden" in low or "403" in low:
        return "HTTP_403"
    return "HTTP_ERROR"


def _aweme_rows(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Turn an app-feed payload into evidence rows (main post + author stats)."""
    rows: list[dict[str, Any]] = []
    items = payload.get("aweme_list") or []
    if not isinstance(items, list):
        return rows
    for item in items:
        if not isinstance(item, dict):
            continue
        author = item.get("author") if isinstance(item.get("author"), dict) else {}
        stats = item.get("statistics") if isinstance(item.get("statistics"), dict) else {}
        text = next((item[k] for k in TEXT_KEYS if isinstance(item.get(k), str) and item[k].strip()), "")
        if not text:
            continue
        rows.append({
            "id": str(item.get("aweme_id") or ""),
            "kind": "post",
            "text": text[:4000],
            "author": str(author.get("nickname") or ""),
            "url": f"https://www.douyin.com/video/{item.get('aweme_id')}" if item.get("aweme_id") else "",
            "metrics": {k: stats.get(k) for k in ("digg_count", "comment_count", "share_count",
                                                  "collect_count", "play_count")
                        if stats.get(k) is not None},
            "source": "plain_api:douyin_mobile_feed",
        })
    return rows


def douyin_detail(aweme_id: str, *, timeout: float = 15.0, proxy: str | None = None) -> dict[str, Any]:
    """Read one Douyin video via the app feed endpoint (no cookie, no signature)."""
    attempts: list[dict[str, Any]] = []
    for template in ENDPOINTS["douyin"]["detail"]:
        url = template.format(aweme_id=urllib.parse.quote(str(aweme_id)))
        result = _request_json(url, timeout=timeout, proxy=proxy)
        attempts.append({"url": url, "ok": result["ok"], "status": result.get("status"),
                         "bytes": result.get("bytes"), "error": result.get("error")})
        if not result["ok"]:
            continue
        rows = _aweme_rows(result["json"])
        # The app feed answers with the requested aweme *plus* a recommendation list.
        # Keep the requested one first and report the rest as recommendations, so a
        # caller never mistakes a recommended video for the one it asked about.
        matched = [r for r in rows if r["id"] == str(aweme_id)]
        others = [r for r in rows if r["id"] != str(aweme_id)]
        ordered = matched + others
        return {"ok": bool(ordered), "via": "douyin_mobile_feed", "rows": ordered,
                "matched": bool(matched), "recommended_count": len(others),
                "aweme_count": len((result["json"].get("aweme_list") or [])),
                "bytes": result.get("bytes"), "attempts": attempts,
                "reason": None if ordered else "no_aweme_rows"}
    return {"ok": False, "via": "douyin_mobile_feed", "rows": [], "attempts": attempts,
            "reason": attempts[-1]["error"] if attempts else "no_endpoint"}


def run(platform: str, **params: Any) -> dict[str, Any]:
    """Dispatch a plain-HTTP platform read. Returns {ok, via, rows, attempts, reason}."""
    if platform == "douyin" and params.get("aweme_id"):
        return douyin_detail(str(params["aweme_id"]),
                             timeout=float(params.get("timeout", 15.0)),
                             proxy=params.get("proxy"))
    return {"ok": False, "via": f"plain_api:{platform}", "rows": [], "attempts": [],
            "reason": "no_plain_endpoint_for_platform"}


def available() -> dict[str, Any]:
    return {"platforms": sorted(ENDPOINTS), "anonymous": True, "cookies_read": False}
