"""Resolve a public Tumblr reblog to its canonical post, then read its notes.

A bare /post/<id> or reblog URL can show a verification page or expose only a
small reblog note set. The first-party SSR object often carries canonicalUrl
for the original post. This adapter resolves that public canonical route from
the same SSR page and then calls the site's anonymous note API on the original
post. It never reads user cookies, login state, tokens or browser profiles.
All note sets stay bounded and are recorded with complete=false.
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
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import research_tumblr_notes as notes  # noqa: E402
import research_tumblr_post as post  # noqa: E402

SCHEMA = "research-tumblr-canonical-notes-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def resolve(url: str, blog: str | None, timeout: int, proxy: str | None) -> dict[str, Any]:
    parsed = post.parse_post_url(url, blog)
    response = post.fetch_page(url, timeout, proxy)
    problem = post.classify_page(response["raw"], response["content_type"])
    if problem is not None:
        return {"status": "failed", "error": problem, "response": response,
                "requested": parsed, "canonical": None}
    text = response["raw"].decode("utf-8", "replace")
    match = post.STATE.search(text)
    if match is None:
        return {"status": "failed", "error": "initial_state_not_found", "response": response,
                "requested": parsed, "canonical": None}
    try:
        state = json.loads(match.group(1))
    except ValueError:
        return {"status": "failed", "error": "invalid_initial_state", "response": response,
                "requested": parsed, "canonical": None}
    obj = post.find_post_object(state, parsed["post_id"])
    if obj is None:
        return {"status": "failed", "error": "post_not_in_state", "response": response,
                "requested": parsed, "canonical": None}
    normalized = post.normalize_post(obj, parsed["post_id"])
    canonical_url = normalized.get("canonical_url")
    if isinstance(canonical_url, str) and canonical_url.startswith("https://"):
        try:
            canonical = post.parse_post_url(canonical_url, None)
        except ValueError:
            canonical = {"blog": normalized.get("blog") or parsed["blog"],
                         "post_id": parsed["post_id"]}
    else:
        canonical = {"blog": normalized.get("blog") or parsed["blog"],
                     "post_id": parsed["post_id"]}
        canonical_url = None
    canonical_blog = canonical.get("blog")
    if not canonical_blog:
        return {"status": "failed", "error": "canonical_blog_missing", "response": response,
                "requested": parsed, "canonical": canonical}
    canonical_route = f"https://www.tumblr.com/{canonical_blog}/{canonical['post_id']}"
    return {
        "status": "ok", "error": None, "response": response,
        "requested": parsed, "canonical": canonical,
        "canonical_url": canonical_url or canonical_route,
        "route": canonical_route,
        "post": normalized,
    }


def file_entry(path: Path, out: Path) -> dict[str, Any]:
    return {"relative_path": path.relative_to(out).as_posix(),
            "bytes": path.stat().st_size,
            "sha256": notes.file_sha256(path)}


def run(args: argparse.Namespace) -> dict[str, Any]:
    out = Path(args.output_dir).resolve()
    marker = out / "tumblr-canonical-notes-result.json"
    if marker.exists():
        return {"schema": SCHEMA, "status": "failed",
                "error": "output_directory_already_consumed"}
    resolved = resolve(args.url, args.blog, args.timeout, args.proxy)
    out.mkdir(parents=True, exist_ok=True)
    files: list[dict[str, Any]] = []
    if "response" in resolved and resolved["response"].get("raw"):
        ssr_path = out / "tumblr-canonical-ssr.html"
        ssr_path.write_bytes(resolved["response"]["raw"])
        files.append(file_entry(ssr_path, out))
    if resolved["status"] != "ok":
        result = {"schema": SCHEMA, "status": "failed", "error": resolved.get("error"),
                  "requested_url": args.url, "complete": False,
                  "automatic_retries": 0, "files": files}
        marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return result

    blog = resolved["canonical"]["blog"]
    post_id = resolved["canonical"]["post_id"]
    raw = notes.run_browser(
        resolved["route"],
        notes.evaluate_js(blog, post_id, args.modes, args.pages),
        args.timeout,
        args.proxy,
    )
    raw_path = out / "tumblr-canonical-notes-raw.json"
    raw_path.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    files.append(file_entry(raw_path, out))
    normalized = notes.normalize(raw) if not raw.get("error") else {"notes": [], "notes_returned": 0,
        "replies_returned": 0, "reply_count_hint": None, "reply_sample_matches_hint": False,
        "count_hints": {}, "modes": []}
    post_metrics = (resolved.get("post") or {}).get("metrics") or {}
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if normalized["notes_returned"] and not raw.get("error") else "failed",
        "error": raw.get("error"),
        "requested_url": args.url,
        "requested_blog": resolved["requested"].get("blog"),
        "requested_post_id": resolved["requested"]["post_id"],
        "canonical_blog": blog,
        "canonical_post_id": post_id,
        "canonical_url": resolved["canonical_url"],
        "canonical_route": resolved["route"],
        "canonical_changed_route": (blog, post_id) != (
            resolved["requested"].get("blog"), resolved["requested"]["post_id"]),
        "ssr_metrics": post_metrics,
        "modes_requested": args.modes,
        "pages_per_mode": args.pages,
        **normalized,
        "complete": False,
        "cookies_read": False,
        "cookie_values_persisted": False,
        "credential_values_persisted": False,
        "automatic_retries": 0,
        "tool": {"name": "tumblr-canonical-notes", "read_only": True},
        "files": files,
        "limitations": [
            "The canonical route comes from public first-party SSR metadata; no private index or search graph is inferred.",
            "Notes are a bounded public feed; a nested conversation tree is not claimed.",
            "The site-issued anonymous session belongs to a fresh non-persistent browser; no user cookie, token, login state or browser profile is read.",
            "Total counts are service hints and do not prove the sample equals the full set.",
            "The explicit proxy, when used, applies to both the SSR fetch and the browser note request through the same configured route.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Public Tumblr post or reblog URL")
    parser.add_argument("--blog", help="Optional public blog name for bare /post/<id> URLs")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--modes", nargs="+", default=["replies", "conversation"],
                        choices=("replies", "conversation", "likes", "reblogs", "all"))
    parser.add_argument("--pages", type=int, default=10)
    parser.add_argument("--proxy", help="Optional http(s)://host:port proxy for the SSR fetch")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args(argv)
    if not 1 <= args.pages <= 50 or not 10 <= args.timeout <= 300:
        parser.error("pages 1-50 and timeout 10-300 required")
    result = run(args)
    print(json.dumps({key: result.get(key) for key in (
        "schema", "status", "canonical_blog", "canonical_post_id", "canonical_changed_route",
        "notes_returned", "replies_returned", "reply_count_hint", "error")}, ensure_ascii=True))
    return 0 if result.get("status") == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
