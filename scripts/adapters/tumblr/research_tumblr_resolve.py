"""Resolve a bare Tumblr /post/<id> URL through public index results.

A bare post URL may show a human-verification page. A public search index often
contains the canonical /<blog>/<post_id> URL for the same post. This adapter
uses only that public index result to supply the blog name, then reads the
first-party server-rendered post with the existing credential-free adapter.
No login, cookie or browser profile is used.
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
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit

from research_tumblr_post import parse_post_url

SCHEMA = "research-tumblr-resolve-v1"
POST_ID = re.compile(r"^[0-9]{1,25}$")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def invoke(script: Path, args: list[str]) -> dict:
    command = [sys.executable, str(script), *args]
    done = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, encoding="utf-8",
                          errors="replace", check=False)
    return {"command": command, "returncode": done.returncode,
            "stdout": done.stdout[-4000:], "stderr": done.stderr[-4000:]}


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def blog_from_item(item: dict, post_id: str):
    if not isinstance(item, dict):
        return None
    url = str(item.get("url") or "")
    if post_id not in url:
        return None
    author = item.get("author")
    if isinstance(author, str) and re.fullmatch(r"[A-Za-z0-9-]{1,64}", author):
        return author
    parsed = urlsplit(url)
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) >= 2 and POST_ID.fullmatch(parts[1]):
        return parts[0]
    host = (parsed.hostname or "").casefold()
    if host.endswith(".tumblr.com"):
        return host[:-len(".tumblr.com")]
    return None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="Bare public Tumblr post URL")
    parser.add_argument("--post-id", help="Bare Tumblr post id")
    parser.add_argument("--query", help="Optional public index keyword for the post")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=40)
    args = parser.parse_args(argv)
    if bool(args.url) == bool(args.post_id):
        parser.error("provide exactly one of --url or --post-id")
    try:
        if args.post_id:
            if not POST_ID.fullmatch(args.post_id.strip()):
                raise ValueError("invalid_post_id")
            post_id = args.post_id.strip()
        else:
            post_id = parse_post_url(args.url)["post_id"]
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": str(exc)}, ensure_ascii=True))
        return 2
    output = Path(args.output_dir).resolve()
    marker = output / "tumblr-resolve-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    output.mkdir(parents=True, exist_ok=True)
    scripts = Path(__file__).resolve().parent
    searches = []
    blog = None
    items = []
    queries = [post_id] + ([args.query] if args.query and args.query != post_id else [])
    for index, query in enumerate(queries, 1):
        search_dir = output / ("public-index" if index == 1 else f"public-index-{index}")
        search_dir.mkdir(exist_ok=True)
        search_args = ["--platform", "tumblr", "--query", query,
                       "--output-dir", str(search_dir), "--timeout", str(args.timeout)]
        if args.proxy:
            search_args += ["--proxy", args.proxy]
        search = invoke(scripts / "research_platform_search.py", search_args)
        search_result = load(search_dir / "platform-search-result.json") or {}
        found_items = ((search_result.get("result") or {}).get("items") or [])
        searches.append({"query": query, "returncode": search["returncode"],
                         "route": (search_result.get("result") or {}).get("route"),
                         "items": len(found_items)})
        items.extend(found_items)
        blog = next((value for item in found_items
                     if (value := blog_from_item(item, post_id))), None)
        if blog:
            break
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "post_id": post_id,
        "status": "failed", "authentication": "none", "cookies_read": False,
        "automatic_retries": 0,
        "searches": searches,
        "resolved_blog": blog,
    }
    if not blog:
        result["error"] = "blog_not_found_in_public_index"
    else:
        post_dir = output / "post"
        post_dir.mkdir(exist_ok=True)
        post_args = ["--url", f"https://www.tumblr.com/post/{post_id}",
                     "--blog", blog, "--output-dir", str(post_dir),
                     "--timeout", str(args.timeout)]
        if args.proxy:
            post_args += ["--proxy", args.proxy]
        post = invoke(scripts / "research_tumblr_post.py", post_args)
        post_result = load(post_dir / "tumblr-post-result.json") or {}
        result["post"] = {"returncode": post["returncode"],
                          "status": post_result.get("status"),
                          "route": post_result.get("route"),
                          "classification": post_result.get("classification")}
        if post_result.get("status") == "ok":
            result["status"] = "ok"
        else:
            result["error"] = "post_read_failed"
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"],
                      "post_id": post_id, "blog": blog,
                      "error": result.get("error")}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
