"""Read Bluesky anonymously through the public AT Protocol AppView.

Measured 2026-11-29 against public.api.bsky.app with no token and no account:
    getProfile     200  followersCount=35,912,891 postsCount=929 description
    getAuthorFeed  200  5 posts, each with likeCount/replyCount/repostCount
    getPostThread  200  24 direct replies, 33 including nested (depth 6)
    resolveHandle  200  did
    searchPosts    403  needs authentication (documented exclusion)

Bluesky is the eighth platform in this bundle and the easiest of them: the AppView is
explicitly public, so there is no cookie, token or JS bridge involved.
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
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-bluesky-public-v1"
BASE = "https://public.api.bsky.app/xrpc/"
UA = "Mozilla/5.0 (compatible; agent-wholly-reach/0.3)"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def xrpc(method: str, timeout: int = 30, **params) -> tuple[int | None, Any]:
    url = BASE + method
    if params:
        url += "?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}),
                                    timeout=timeout) as r:
            return r.status, json.loads(r.read(1_500_000).decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return e.code, e.read(600).decode("utf-8", "replace")
    except Exception as e:
        return None, type(e).__name__


POST_RE = re.compile(r"(?:bsky\.app/profile/(?P<handle>[^/]+)/post/(?P<rkey>[A-Za-z0-9]+))")
AT_RE = re.compile(r"at://(?P<did>[^/]+)/app\.bsky\.feed\.post/(?P<rkey>[A-Za-z0-9]+)")


def resolve_uri(raw: str, timeout: int = 30) -> tuple[str, str]:
    """Return (post_at_uri, handle) from a bsky.app URL, an at:// URI, or a bare handle."""
    m = AT_RE.search(raw)
    if m:
        return f"at://{m.group('did')}/app.bsky.feed.post/{m.group('rkey')}", ""
    m = POST_RE.search(raw)
    if m:
        handle = m.group("handle")
        rkey = m.group("rkey")
        st, d = xrpc("com.atproto.identity.resolveHandle", timeout=timeout, handle=handle)
        if st == 200 and isinstance(d, dict) and d.get("did"):
            return (f"at://{d['did']}/app.bsky.feed.post/{rkey}", handle)
        return "", handle
    return "", raw.lstrip("@")


def walk(node: dict, depth: int, out: list[dict[str, Any]]) -> None:
    post = node.get("post") or {}
    rec = post.get("record") or {}
    author = post.get("author") or {}
    out.append({
        "id": post.get("uri") or "",
        "kind": "reply" if depth > 0 else "post",
        "text": str(rec.get("text") or ""),
        "author": author.get("handle") or "",
        "author_name": author.get("displayName") or "",
        "created_at": str(rec.get("createdAt") or ""),
        "likes": post.get("likeCount"),
        "replies": post.get("replyCount"),
        "reposts": post.get("repostCount"),
        "quotes": post.get("quoteCount"),
        "depth": depth,
        "url": (f"https://bsky.app/profile/{author.get('handle','')}/post/"
                f"{(post.get('uri') or '').rsplit('/', 1)[-1]}"),
    })
    for child in (node.get("replies") or []):
        walk(child, depth + 1, out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", default="", help="bsky.app post URL, at:// URI, or a handle")
    ap.add_argument("--handle", default="", help="profile handle, when not reading a post")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--depth", type=int, default=6, help="reply nesting depth")
    ap.add_argument("--feed-limit", type=int, default=20)
    ap.add_argument("--max", type=int, default=300)
    ap.add_argument("--timeout", type=int, default=30)
    args = ap.parse_args(argv)

    out_dir = Path(args.output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, Any]] = []
    profile: dict[str, Any] = {}
    stop = "OK"
    target = args.url or args.handle
    if not target:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "no_target"},
                         ensure_ascii=True))
        return 2

    post_uri, handle = resolve_uri(target, timeout=args.timeout)
    if not handle and not post_uri.startswith("at://"):
        handle = target.lstrip("@")

    if post_uri:
        st, d = xrpc("app.bsky.feed.getPostThread", timeout=args.timeout,
                     uri=post_uri, depth=args.depth)
        if st == 200 and isinstance(d, dict):
            thread = d.get("thread") or {}
            walk(thread, 0, rows)
            if not rows:
                stop = "EMPTY_THREAD"
        elif st == 403:
            stop = "AUTH_REQUIRED"
        else:
            stop = f"HTTP_{st}"
    else:
        # profile + author feed
        st, d = xrpc("app.bsky.actor.getProfile", timeout=args.timeout, actor=handle)
        if st == 200 and isinstance(d, dict):
            profile = {
                "did": d.get("did"), "handle": d.get("handle"),
                "display_name": d.get("displayName"),
                "followers": d.get("followersCount"),
                "follows": d.get("followsCount"),
                "posts": d.get("postsCount"),
                "description": (d.get("description") or "")[:500],
                "url": f"https://bsky.app/profile/{d.get('handle','')}",
            }
            st2, d2 = xrpc("app.bsky.feed.getAuthorFeed", timeout=args.timeout,
                           actor=handle, limit=args.feed_limit)
            if st2 == 200 and isinstance(d2, dict):
                for it in (d2.get("feed") or []):
                    post = (it or {}).get("post") or {}
                    rec = post.get("record") or {}
                    author = post.get("author") or {}
                    rows.append({
                        "id": post.get("uri") or "",
                        "kind": "post",
                        "text": str(rec.get("text") or ""),
                        "author": author.get("handle") or handle,
                        "created_at": str(rec.get("createdAt") or ""),
                        "likes": post.get("likeCount"),
                        "replies": post.get("replyCount"),
                        "reposts": post.get("repostCount"),
                        "quotes": post.get("quoteCount"),
                        "url": (f"https://bsky.app/profile/{author.get('handle','')}/post/"
                                f"{(post.get('uri') or '').rsplit('/', 1)[-1]}"),
                    })
            else:
                stop = f"FEED_HTTP_{st2}"
        elif st == 400:
            stop = "HANDLE_NOT_FOUND"
        else:
            stop = f"HTTP_{st}"

    rows = rows[: args.max]
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if rows else "empty",
        "target": target,
        "post_uri": post_uri,
        "profile": profile,
        "items": rows,
        "rows_returned": len(rows),
        "stop_reason": stop,
        "authentication": "none: the public AppView serves profile/feed/thread without a token",
        "cookies_read": False,
        "limitations": [
            "searchPosts needs authentication (403 without it).",
            "Only public posts are visible; deleted or takedown content returns 404.",
            "Follower counts are cached by the AppView and lag a few minutes.",
        ],
    }
    (out_dir / "bluesky-public-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                "rows_returned")}, ensure_ascii=True))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
