#!/usr/bin/env python3
"""Read a public Reddit post's own text (title + selftext) anonymously.

Why this exists: every reddit adapter in this collection reads *comments*. `reddit_light` walks
Arctic Shift's and PullPush's comment endpoints (`link_id=t3_<post>`), so `read` on a reddit
thread reports comments_only even when the post has a body. Reddit's own JSON endpoints answer
403 without OAuth, and old.reddit.com serves a 340 KB "Welcome to Reddit" login shell.

The archive's *posts* endpoint is keyed by id and needs no key:

    GET https://arctic-shift.photon-reddit.com/api/posts/ids?ids=<post_id>

Measured 2026-12-11 on three threads in the same topic:

    17e3dmj  is_self=False  selftext=''          url=cepa.org/article/...
    18a9egu  is_self=False  selftext=''          url=x.com/dylan522p/status/...
    179zu8w  is_self=False  selftext='Key points: ...'   (author wrote a summary)

An empty selftext on a link post is the post's *shape*, not a failed read: the body IS the
linked URL. The adapter says so explicitly via ``body_kind`` instead of returning nothing.

Usage:
    python research_reddit_post_body.py --url <reddit permalink> --output-dir DIR
    python research_reddit_post_body.py --post-id 17e3dmj --output-dir DIR

Output envelope (JSON on stdout):
    {ok, schema, platform, post_id, items[], body_kind, body_url, post{}, ...}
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
import json
import re
import ssl
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = "https://arctic-shift.photon-reddit.com/api/posts/ids"
UA = "deep-research-loop/3.0 (research; contact: local-operator@example.com)"
SCHEMA = "research-reddit-post-body-v1"
PERMALINK_RE = re.compile(r"/r/[^/]+/comments/([a-z0-9]{5,10})", re.I)


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def post_id_from(url: str) -> str:
    match = PERMALINK_RE.search(url or "")
    if match:
        return match.group(1)
    match = re.search(r"/comments/([a-z0-9]{5,10})", url or "", re.I)
    return match.group(1) if match else ""


def http_json(url: str, timeout: float) -> tuple[int | None, object, str | None]:
    context = ssl.create_default_context()
    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=context))
    request = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "application/json"})
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(4_000_000)
            return response.status, json.loads(raw.decode("utf-8", "replace")), None
    except urllib.error.HTTPError as exc:
        return exc.code, None, f"http_{exc.code}"
    except urllib.error.URLError as exc:
        return None, None, f"URLError: {str(exc.reason)[:120]}"
    except (ValueError, OSError) as exc:
        return None, None, f"{type(exc).__name__}: {str(exc)[:120]}"


def classify_body(post: dict) -> tuple[str, str]:
    """(body_kind, body_url) -- say what the post's text actually is."""
    selftext = str(post.get("selftext") or "").strip()
    linked = str(post.get("url") or "").strip()
    is_self = bool(post.get("is_self"))
    if selftext:
        return ("selftext" if is_self else "selftext_with_link"), linked if not is_self else ""
    if linked and not linked.startswith("https://www.reddit.com/"):
        return "link_post", linked
    if is_self:
        return "self_post_empty", ""
    return "no_body", linked


def build_item(post: dict) -> dict:
    body_kind, body_url = classify_body(post)
    selftext = str(post.get("selftext") or "").strip()
    title = str(post.get("title") or "").strip()
    # A link post carries no text of its own; the title plus the note is all there is, and
    # inventing a body from the linked page would be a different source.
    text = selftext or (f"[link post] {title}\nTarget: {body_url}" if body_url else title)
    return {
        "id": str(post.get("id") or ""),
        "kind": "post",
        "title": title,
        "text": text,
        "body_kind": body_kind,
        "body_url": body_url,
        "is_self": bool(post.get("is_self")),
        "author": post.get("author") or "",
        "subreddit": post.get("subreddit") or "",
        "score": post.get("score"),
        "num_comments": post.get("num_comments"),
        "created_utc": post.get("created_utc"),
        "permalink": f"https://www.reddit.com{post.get('permalink') or ''}",
    }


def run(args) -> int:
    post_id = args.post_id or post_id_from(args.url)
    out_dir = Path(args.output_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)

    envelope: dict = {
        "ok": False,
        "schema": SCHEMA,
        "platform": "reddit",
        "retrieved_at": now(),
        "post_id": post_id,
        "login_free": True,
        "access_mode": "anonymous",
        "items": [],
        "body_kind": None,
        "body_url": "",
        "limitations": [
            "Reads Arctic Shift, a community archive (~15 min behind live Reddit).",
            "Deleted or never-archived posts stay out of scope.",
            "selftext is truncated by the archive at 20000 chars.",
            "A link post has no selftext by design: its body is the linked URL.",
        ],
        "complete": False,
    }
    if not post_id:
        envelope["error"] = {"code": "BAD_INPUT",
                             "hint": "pass --url <reddit permalink> or --post-id"}
        _emit(envelope, out_dir, 2)
        return 2

    status, payload, error = http_json(f"{API}?ids={post_id}", args.timeout)
    envelope["request"] = {"url": f"{API}?ids={post_id}", "status": status, "error": error}
    if status != 200 or not isinstance(payload, dict):
        envelope["error"] = {"code": error or "UPSTREAM_FAILED",
                             "hint": "arctic shift posts endpoint did not answer"}
        _emit(envelope, out_dir, 1)
        return 1

    rows = payload.get("data") or []
    if not rows:
        envelope["error"] = {"code": "NOT_ARCHIVED",
                             "hint": f"post {post_id} is not in the archive"}
        _emit(envelope, out_dir, 1)
        return 1

    item = build_item(rows[0])
    envelope["items"] = [item]
    envelope["post"] = {k: item[k] for k in ("title", "author", "subreddit", "score",
                                             "num_comments", "created_utc", "permalink")}
    envelope["body_kind"] = item["body_kind"]
    envelope["body_url"] = item["body_url"]
    envelope["ok"] = True
    # complete stays False: an archive snapshot is bounded, and a link post's body lives
    # outside reddit entirely.
    envelope["complete"] = item["body_kind"] == "selftext"
    _emit(envelope, out_dir, 0)
    return 0


def _emit(envelope: dict, out_dir: Path, code: int) -> None:
    for name in ("result.json", "run-summary.json"):
        try:
            (out_dir / name).write_text(
                json.dumps(envelope, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass
    print(json.dumps(envelope, ensure_ascii=False))
    raise SystemExit(code)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default="", help="reddit permalink")
    parser.add_argument("--post-id", default="", help="reddit post id (e.g. 17e3dmj)")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--timeout", type=float, default=30.0)
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_stdio()
    return run(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
