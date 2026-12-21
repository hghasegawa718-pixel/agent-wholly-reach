"""Read bounded public metadata for one known social post or video URL.

This route intentionally uses public metadata endpoints only. It never reads or
exports browser cookies, tokens, passwords or profiles. X uses the public
syndication tweet result with oEmbed fallback; Reddit and YouTube use their
public oEmbed endpoints; TikTok is probed only to classify region/access limits.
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
from pathlib import Path
import re
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen


SCHEMA = "research-public-metadata-v1"
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0 Safari/537.36"
)
PLATFORMS = {"x", "reddit", "youtube", "tiktok"}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def canonical_url(platform: str, value: str) -> tuple[str, dict[str, Any]]:
    parsed = urlsplit(value.strip())
    if (
        parsed.scheme != "https"
        or parsed.username
        or parsed.password
        or parsed.fragment
    ):
        raise ValueError("Expected a canonical public HTTPS URL without credentials or fragment")
    host = (parsed.hostname or "").casefold()
    path = parsed.path
    if platform == "x":
        if host not in {"x.com", "www.x.com", "twitter.com", "www.twitter.com"}:
            raise ValueError("Expected an x.com or twitter.com status URL")
        match = re.fullmatch(
            r"/([A-Za-z0-9_]{1,15})/status/([0-9]{1,25})/?",
            path,
        )
        if not match:
            raise ValueError("Expected /<account>/status/<id>")
        handle, post_id = match.groups()
        return (
            f"https://x.com/{handle}/status/{post_id}",
            {"kind": "status", "account": handle, "id": post_id},
        )
    if platform == "reddit":
        if host not in {"reddit.com", "www.reddit.com", "old.reddit.com"}:
            raise ValueError("Expected a reddit.com comments URL")
        match = re.fullmatch(
            r"/(r/[A-Za-z0-9_+-]+/comments/[A-Za-z0-9]+(?:/[^/]+)?/?)",
            path,
        )
        if not match:
            raise ValueError("Expected /r/<community>/comments/<id>/<slug>")
        canonical_path = "/" + match.group(1)
        if not canonical_path.endswith("/"):
            canonical_path += "/"
        return (
            "https://www.reddit.com" + canonical_path,
            {"kind": "post"},
        )
    if platform == "youtube":
        if host in {"youtu.be", "www.youtu.be"} and re.fullmatch(r"/[A-Za-z0-9_-]{6,}", path):
            video_id = path.strip("/")
        elif host in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
            video_id = parse_qs(parsed.query).get("v", [""])[0]
        else:
            raise ValueError("Expected a YouTube watch or youtu.be URL")
        if not re.fullmatch(r"[A-Za-z0-9_-]{6,20}", video_id):
            raise ValueError("Missing a bounded YouTube video id")
        return (
            f"https://www.youtube.com/watch?v={video_id}",
            {"kind": "video", "id": video_id},
        )
    if platform == "tiktok":
        if host not in {"tiktok.com", "www.tiktok.com"}:
            raise ValueError("Expected a canonical tiktok.com video URL")
        match = re.fullmatch(
            r"/@([A-Za-z0-9._-]{1,64})/video/([0-9]{1,25})/?",
            path,
        )
        if not match:
            raise ValueError("Expected /@<account>/video/<id>")
        account, post_id = match.groups()
        return (
            f"https://www.tiktok.com/@{account}/video/{post_id}",
            {"kind": "video", "account": account, "id": post_id},
        )
    raise ValueError("Unsupported public metadata platform")


def request_bytes(url: str, timeout: int) -> dict[str, Any]:
    request = Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json,text/html;q=0.8",
            "Accept-Language": "en-US,en;q=0.8",
        },
    )
    with urlopen(request, timeout=timeout) as response:
        raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError("Public metadata response exceeded 8 MiB")
        return {
            "status": int(response.status),
            "final_url": response.geturl(),
            "content_type": response.headers.get_content_type(),
            "raw": raw,
        }


def sanitize_urls(entities: Any) -> list[dict[str, str]]:
    if not isinstance(entities, dict):
        return []
    rows = entities.get("urls")
    if not isinstance(rows, list):
        return []
    result = []
    for row in rows[:20]:
        if not isinstance(row, dict):
            continue
        expanded = row.get("expanded_url")
        short = row.get("url")
        if isinstance(expanded, str) and expanded.startswith("https://"):
            result.append({
                "url": expanded[:2000],
                "short_url": short[:2000] if isinstance(short, str) else "",
            })
    return result


def normalize_x_tweet(payload: dict[str, Any], canonical: str) -> dict[str, Any]:
    user = payload.get("user") if isinstance(payload.get("user"), dict) else {}
    text = payload.get("text")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("X syndication response did not contain public tweet text")
    return {
        "source_url": canonical,
        "id": str(payload.get("id_str") or ""),
        "author": {
            "name": str(user.get("name") or "")[:500],
            "screen_name": str(user.get("screen_name") or "")[:100],
            "verified_type": str(user.get("verified_type") or "")[:100],
        },
        "text": text[:100_000],
        "created_at": str(payload.get("created_at") or "")[:100],
        "language": str(payload.get("lang") or "")[:30],
        "published_metrics": {
            "favorite_count": payload.get("favorite_count")
            if type(payload.get("favorite_count")) is int else None,
            "advertised_conversation_count": payload.get("conversation_count")
            if type(payload.get("conversation_count")) is int else None,
        },
        "expanded_urls": sanitize_urls(payload.get("entities")),
    }


def normalize_oembed(
    platform: str,
    payload: dict[str, Any],
    canonical: str,
) -> dict[str, Any]:
    return {
        "source_url": canonical,
        "title": str(payload.get("title") or "")[:2000],
        "author_name": str(payload.get("author_name") or "")[:500],
        "author_url": (
            payload.get("author_url")
            if isinstance(payload.get("author_url"), str)
            and payload["author_url"].startswith("https://") else ""
        ),
        "provider_name": str(payload.get("provider_name") or "")[:100],
        "type": str(payload.get("type") or "")[:100],
        "embed_html": str(payload.get("html") or "")[:200_000],
        "metadata_scope": (
            "post title/author only; body and comments require another route"
            if platform == "reddit"
            else "public oEmbed metadata"
        ),
    }


def fetch_public_metadata(
    platform: str,
    canonical: str,
    identity: dict[str, Any],
    timeout: int,
    fetch=request_bytes,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    attempts: list[dict[str, Any]] = []
    if platform == "x":
        syndication_url = (
            "https://cdn.syndication.twimg.com/tweet-result?"
            + urlencode({"id": identity["id"], "lang": "en", "token": "0"})
        )
        try:
            response = fetch(syndication_url, timeout)
            attempts.append({
                "route": "x_syndication_tweet_result",
                "http_status": response["status"],
                "content_type": response["content_type"],
                "response_sha256": sha256(response["raw"]),
            })
            payload = json.loads(response["raw"].decode("utf-8"))
            if not isinstance(payload, dict) or not payload:
                raise ValueError("Empty X syndication result")
            item = normalize_x_tweet(payload, canonical)
            return {
                "status": "ok",
                "route": "x_syndication_tweet_result",
                "item": item,
                "attempts": attempts,
                "limitations": [
                    "This is a single public tweet result.",
                    "The advertised conversation count is not a complete reply tree.",
                    "Native search, profile timelines and protected/deleted content remain unavailable.",
                ],
            }, response
        except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
            attempts[-1]["result"] = type(exc).__name__
        oembed_url = (
            "https://publish.twitter.com/oembed?"
            + urlencode({"url": canonical, "omit_script": "1", "dnt": "1"})
        )
        try:
            response = fetch(oembed_url, timeout)
            attempts.append({
                "route": "x_oembed",
                "http_status": response["status"],
                "content_type": response["content_type"],
                "response_sha256": sha256(response["raw"]),
            })
            payload = json.loads(response["raw"].decode("utf-8"))
            item = normalize_oembed(platform, payload, canonical)
            item["metadata_scope"] = "public single-tweet embed only"
            return {
                "status": "ok",
                "route": "x_oembed",
                "item": item,
                "attempts": attempts,
                "limitations": [
                    "oEmbed is a single-tweet fallback and does not provide a complete thread.",
                ],
            }, response
        except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
            attempts.append({"route": "x_oembed", "result": type(exc).__name__})
        return {
            "status": "unavailable",
            "route": None,
            "item": None,
            "attempts": attempts,
            "limitations": ["Known-post public metadata endpoints did not return readable content."],
        }, None

    endpoint = {
        "reddit": "https://www.reddit.com/oembed?",
        "youtube": "https://www.youtube.com/oembed?",
        "tiktok": "https://www.tiktok.com/oembed?",
    }.get(platform)
    if not endpoint:
        raise ValueError("Unsupported platform")
    query = {"url": canonical}
    if platform == "youtube":
        query["format"] = "json"
    request_url = endpoint + urlencode(query)
    try:
        response = fetch(request_url, timeout)
    except HTTPError as exc:
        attempts.append({"route": platform + "_oembed", "http_status": exc.code})
        return {
            "status": "login_required" if exc.code in (401, 403) else "unavailable",
            "route": None,
            "item": None,
            "attempts": attempts,
            "limitations": [f"Public oEmbed returned HTTP {exc.code}."],
        }, None
    except (URLError, TimeoutError, ValueError) as exc:
        attempts.append({"route": platform + "_oembed", "result": type(exc).__name__})
        return {
            "status": "unavailable",
            "route": None,
            "item": None,
            "attempts": attempts,
            "limitations": [type(exc).__name__],
        }, None
    attempts.append({
        "route": platform + "_oembed",
        "http_status": response["status"],
        "content_type": response["content_type"],
        "response_sha256": sha256(response["raw"]),
        "final_url": response["final_url"],
    })
    if platform == "tiktok":
        final = urlsplit(response["final_url"])
        if final.path.rstrip("/").casefold() in {"/in/about", "/legal/accessibility"}:
            return {
                "status": "region_or_access_limited",
                "route": None,
                "item": None,
                "attempts": attempts,
                "limitations": [
                    "TikTok redirected the public oEmbed request away from the requested video.",
                    "The redirect does not prove the video is deleted; it records the current access path.",
                ],
            }, response
    try:
        payload = json.loads(response["raw"].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return {
            "status": "unavailable",
            "route": None,
            "item": None,
            "attempts": attempts,
            "limitations": ["Public response was not JSON: " + type(exc).__name__],
        }, response
    if not isinstance(payload, dict) or not payload:
        return {
            "status": "unavailable",
            "route": None,
            "item": None,
            "attempts": attempts,
            "limitations": ["Public oEmbed returned no metadata."],
        }, response
    return {
        "status": "ok" if platform != "reddit" else "metadata_only",
        "route": platform + "_oembed",
        "item": normalize_oembed(platform, payload, canonical),
        "attempts": attempts,
        "limitations": [
            "Only the public oEmbed fields are retained.",
            "A post/video identity and metadata do not establish full body, comments or transcript coverage.",
        ],
    }, response


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--platform", choices=sorted(PLATFORMS), required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 120:
        parser.error("--timeout must be between 5 and 120 seconds")
    try:
        canonical, identity = canonical_url(args.platform, args.url)
    except ValueError as exc:
        parser.error(str(exc))
    output = Path(args.output_dir).resolve()
    marker = output / "public-metadata-result.json"
    if marker.exists():
        print(json.dumps({
            "schema": SCHEMA,
            "status": "failed",
            "error": "output_directory_already_consumed",
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2
    output.mkdir(parents=True, exist_ok=True)
    result, response = fetch_public_metadata(
        args.platform,
        canonical,
        identity,
        args.timeout,
    )
    files = []
    if response is not None:
        suffix = ".json" if response.get("content_type") == "application/json" else ".txt"
        raw_path = output / ("public-response" + suffix)
        raw_path.write_bytes(response["raw"])
        files.append({
            "relative_path": raw_path.name,
            "bytes": len(response["raw"]),
            "sha256": sha256(response["raw"]),
        })
    report = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "platform": args.platform,
        "source_url": canonical,
        "identity": identity,
        **result,
        "files": files,
        "automatic_retries": False,
        "credentials_used": False,
    }
    marker.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, ensure_ascii=True))
    return 0 if result["status"] in {"ok", "metadata_only"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
