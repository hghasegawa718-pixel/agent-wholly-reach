"""Read a public WeChat Channels feed through the anonymous finder-preview API.

The public finder-preview page issues an unauthenticated POST to
``/finder-preview/api/feed/get_feed_info`` with ``baseReq.generalToken = ""``
and a short sph URI. This adapter reproduces that request with no cookies,
tokens, browser profile or login state, saves the raw response, and extracts
metadata plus the parameters that the public page hands to WeixinJSBridge.

It also probes a bounded set of guessed anonymous comment-list endpoints using
the discovered dynamicExportId / commentScene, and records their exact status
and body classification. Native comments are only reported when an endpoint
actually returns a comment list; otherwise ``comments`` stays empty and
``complete`` stays false.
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
import datetime
import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any

SCHEMA = "research-wechat-channels-preview-api-v1"
SPH_RE = re.compile(r"^(?:https?://(?:www\.)?weixin\.qq\.com/sph/)?([A-Za-z0-9_-]{6,40})/?$")
PAGE = "https://channels.weixin.qq.com/finder-preview/pages/sph"
API_BASE = "https://channels.weixin.qq.com/finder-preview/api"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

# Bounded, explicitly guessed read paths. No path here is known to be public.
CANDIDATE_COMMENT_PATHS = (
    "/feed/get_comment_list", "/feed/get_comments", "/feed/comment_list",
    "/feed/get_feed_comment_list", "/feed/get_feed_comment",
    "/comment/get_comment_list", "/comment/get_comments",
    "/comment/list_comment", "/comments/get_list",
    "/feed_comment/get_comment_list", "/feedcomment/get_comment_list",
)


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


def post_json(opener, url: str, body: dict[str, Any], referer: str,
              timeout: int, limit: int = 4_000_000) -> dict[str, Any]:
    req = urllib.request.Request(
        url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Origin": "https://channels.weixin.qq.com",
            "Referer": referer,
            "User-Agent": UA,
            "Accept": "application/json, text/plain, */*",
        },
    )
    try:
        with opener.open(req, timeout=timeout) as response:
            raw = response.read(limit + 1)
            return {"http_status": response.status, "raw": raw[:limit],
                    "error": None}
    except urllib.error.HTTPError as exc:
        return {"http_status": exc.code, "raw": exc.read(min(8192, limit)),
                "error": "http_" + str(exc.code)}
    except Exception as exc:
        return {"http_status": None, "raw": b"", "error": type(exc).__name__}


def feed_url(rid: str) -> str:
    return (API_BASE + "/feed/get_feed_info?_rid=" + rid +
            "&_pageUrl=" + urllib.parse.quote(PAGE, safe=""))


def classify(raw: bytes, status: int | None) -> str:
    if status == 201 or status == 200:
        try:
            data = json.loads(raw.decode("utf-8", "replace"))
        except Exception:
            return "non_json_body"
        if isinstance(data, dict) and "error" in data:
            return "server_error_body"
        if isinstance(data, dict) and "data" in data:
            return "wrapped_data"
        return "other_json_body"
    if status is None:
        return "transport_error"
    return "http_" + str(status)


def run(args: argparse.Namespace) -> int:
    short = sph_id(args.target)
    out = Path(args.output_dir).resolve()
    marker = out / "preview-api-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    opener = opener_for(args.proxy)
    page_url = PAGE + "?id=" + short
    rid = uuid.uuid4().hex
    body = {"baseReq": {"generalToken": ""}, "shortUri": short}
    got = post_json(opener, feed_url(rid), body, page_url, args.timeout)
    (out / "get-feed-info-request.json").write_text(
        json.dumps({"method": "POST", "url": feed_url("<RID_REDACTED>"),
                    "rid_sha256": sha256(rid.encode()),
                    "body": body,
                    "headers_sent": ["Content-Type", "Origin", "Referer",
                                     "User-Agent", "Accept"],
                    "auth_headers_sent": False,
                    "cookie_sent": False}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    parsed: dict[str, Any] = {}
    loaded_full: dict[str, Any] = {}
    try:
        loaded = json.loads(got["raw"].decode("utf-8", "replace"))
        if isinstance(loaded, dict):
            loaded_full = loaded
            parsed = loaded.get("data") if isinstance(loaded.get("data"), dict) else loaded
    except Exception:
        pass

    def redact_signed(value):
        if not value:
            return None, None
        digest = sha256(str(value).encode("utf-8"))
        return _redact_url(str(value)), digest
    def _redact_url(value):
        parts = urllib.parse.urlsplit(value)
        if not parts.scheme or not parts.query:
            return value
        pairs = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
        if not any(k.lower() in ("token", "encfilekey", "key", "sign", "signature") for k, _ in pairs):
            return value
        safe = [(k, "<REDACTED>" if k.lower() in ("token", "encfilekey", "key", "sign", "signature") else v)
                for k, v in pairs]
        return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path,
                                        urllib.parse.urlencode(safe), parts.fragment))
    def _sanitize(obj):
        if isinstance(obj, dict):
            return {k: _redact_url(v) if isinstance(v, str) else _sanitize(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [_sanitize(v) for v in obj]
        return obj

    raw_sha = sha256(got["raw"]) if got["raw"] else None
    sanitized_raw = got["raw"]
    if loaded_full:
        sanitized_raw = json.dumps(_sanitize(loaded_full), ensure_ascii=False).encode("utf-8")
    (out / "get-feed-info-response.json").write_bytes(sanitized_raw)
    (out / "response-sanitization.json").write_text(json.dumps({
        "original_sha256": raw_sha, "original_bytes": len(got["raw"]),
        "saved_sanitized_sha256": sha256(sanitized_raw),
        "redacted_query_keys": ["token", "encfilekey", "key", "sign", "signature"],
        "note": "signed CDN query values are not persisted; hash binds the original"},
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    author = parsed.get("authorInfo") or {}
    feed = parsed.get("feedInfo") or {}
    scene = parsed.get("sceneInfo") or {}
    comment_hint_raw = str(feed.get("commentCountFmt") or "").strip()
    target_has_no_comments_hint = bool(re.fullmatch(r"0(?:\.0+)?", comment_hint_raw))
    cover_safe, cover_digest = redact_signed(feed.get("coverUrl"))
    dynamic_export_id = scene.get("dynamicExportId")
    context_id = None
    if all(scene.get(k) is not None for k in ("entryScene", "entryCardType", "commentScene")):
        context_id = "%s-%s-%s-%d" % (
            scene.get("entryScene"), scene.get("entryCardType"),
            scene.get("commentScene"), int(datetime.datetime.now().timestamp()))
    handoff = None
    if dynamic_export_id:
        handoff = {
            "action": "openFinderFeed",
            "feedID": dynamic_export_id,
            "notGetReleatedList": 1,
            "commentScene": scene.get("commentScene"),
        }
    alternate_web_feed = None
    if dynamic_export_id and context_id:
        alternate_web_feed = (
            "https://channels.weixin.qq.com/web/pages/feed?eid=" +
            urllib.parse.quote(str(dynamic_export_id), safe="") +
            "&context_id=" + context_id + "&entrance_id=1019")

    probes: list[dict[str, Any]] = []
    comment_rows: list[dict[str, Any]] = []
    if args.probe_comments and dynamic_export_id:
        for path in CANDIDATE_COMMENT_PATHS[:args.max_probes]:
            pbody = {
                "baseReq": {"generalToken": ""},
                "exportId": dynamic_export_id,
                "dynamicExportId": dynamic_export_id,
                "feedID": dynamic_export_id,
                "commentScene": scene.get("commentScene"),
                "scene": scene.get("commentScene"),
                "limit": 20, "offset": 0, "pageSize": 20,
            }
            pres = post_json(opener, API_BASE + path, pbody, page_url,
                             min(args.timeout, 20), 200_000)
            kind = classify(pres["raw"], pres["http_status"])
            probes.append({
                "path": path, "http_status": pres["http_status"],
                "body_class": kind, "bytes": len(pres["raw"]),
                "sha256": sha256(pres["raw"]) if pres["raw"] else None,
                "body_preview": pres["raw"].decode("utf-8", "replace")[:240],
            })
            if kind in ("wrapped_data", "other_json_body"):
                try:
                    ploaded = json.loads(pres["raw"].decode("utf-8", "replace"))
                    rows = (ploaded.get("data") or {}).get("commentList") or ploaded.get("commentList") or []
                    if isinstance(rows, list):
                        comment_rows.extend(rows)
                except Exception:
                    pass
    (out / "comment-endpoint-probes.json").write_text(
        json.dumps(probes, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "target_id": short,
        "page_url": page_url,
        "api_url_pattern": feed_url("<RID_REDACTED>"),
        "authentication": "none",
        "cookies_read": False,
        "tokens_read": False,
        "browser_profile_used": False,
        "request": {
            "http_status": got["http_status"],
            "body_class": classify(got["raw"], got["http_status"]),
            "bytes": len(got["raw"]),
            "sha256": sha256(got["raw"]) if got["raw"] else None,
            "error": got["error"],
        },
        "err_code": loaded_full.get("errCode"),
        "metadata": {
            "nickname": author.get("nickname"),
            "head_img_url": author.get("headImgUrl"),
            "description": feed.get("description"),
            "like_count_fmt": feed.get("likeCountFmt"),
            "comment_count_fmt": feed.get("commentCountFmt"),
            "comment_count_hint_raw": comment_hint_raw,
            "target_has_no_comments_hint": target_has_no_comments_hint,
            "forward_count_fmt": feed.get("forwardCountFmt"),
            "fav_count_fmt": feed.get("favCountFmt"),
            "cover_url_redacted": cover_safe,
            "cover_url_sha256": cover_digest,
            "create_time": feed.get("createtime"),
            "jump_wording": (feed.get("jumpInfo") or {}).get("wording"),
        },
        "handoff": {
            "weixin_js_bridge_invocation": handoff,
            "alternate_web_feed_url": alternate_web_feed,
            "scene": {k: scene.get(k) for k in (
                "dynamicExportId", "commentScene", "entryScene",
                "entryCardType", "requestScene", "expiredTime")},
            "comment_api_found": False,
            "wechat_app_handoff_found": bool(handoff),
            "anonymous_comment_api_absent": not bool(comment_rows),
        },
        "comment_probes": {
            "attempted": len(probes),
            "returned_comment_rows": len(comment_rows),
            "rows": comment_rows[:200],
        },
        "comments": comment_rows[:200],
        "complete": bool(comment_rows),
        "limitations": [
            "get_feed_info returns metadata and handoff parameters, not a native comment list.",
            "comment_count_fmt is a hint and never proves equal coverage.",
            "A target with target_has_no_comments_hint=true cannot be used as evidence that the comment API is unavailable; use a target with a positive hint.",
            "The alternate web feed URL may require a WeChat client version and is not a comment source.",
            "Guessed endpoints are recorded as interface evidence; no bypass, login or identity rotation is used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in (
        "schema", "target_id", "complete")} | {
        "request_status": result["request"]["http_status"],
        "metadata_read": bool(result["metadata"].get("description")),
        "comment_count_hint": result["metadata"].get("comment_count_fmt"),
        "target_has_no_comments_hint": target_has_no_comments_hint,
        "handoff_found": result["handoff"]["wechat_app_handoff_found"],
        "comment_rows": len(comment_rows)}, ensure_ascii=True))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--target", required=True,
                    help="public sph URL or bare short id")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--proxy", help="optional http(s) proxy")
    ap.add_argument("--timeout", type=int, default=30)
    ap.add_argument("--probe-comments", action="store_true",
                    help="probe bounded guessed anonymous comment endpoints")
    ap.add_argument("--max-probes", type=int, default=11)
    return run(ap.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
