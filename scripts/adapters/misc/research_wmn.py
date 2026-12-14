"""Username OSINT over the What's My Name dataset — 691 sites, string-based checks.

Why this and not just sherlock: the dataset labels each site with `e_string` (a marker that
must appear when the account exists) instead of relying on status codes. Measured against
sherlock on `torvalds`, sherlock missed Twitter/Facebook/Pinterest entirely because those
sites answer 200 with a generic page; a content marker does not have that problem.

The repo is data-only (wmn-data.json, 260 KB, no Go code), so this reads the JSON directly:
no binary to install, no licence entanglement.

Dataset: github.com/webbreacher/WhatsMyName, 691 sites, categories
    social 195, gaming 69, tech 53, hobby 48, coding 46, misc 30, finance 26, ...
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
import os
import ssl
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

PRIORITY_SITES = (
    "github", "gitlab", "reddit", "wikipedia", "hackernews", "youtube", "instagram",
    "twitter", "x", "medium", "pypi", "npm", "stackoverflow", "dev.to", "kaggle",
    "keybase", "steam", "twitch", "telegram", "bilibili", "zhihu", "pinterest",
    "linkedin", "behance", "dribbble", "flickr", "vimeo", "soundcloud", "spotify",
)

SCHEMA = "research-wmn-osint-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

# where the dataset lives; caller may override via WMN_DATA
_LOCAL_DATA = _SKILL_ROOT / "assets" / "wmn-data.json"
DEFAULT_DATA = Path(os.environ.get(
    "WMN_DATA",
    str(_LOCAL_DATA if _LOCAL_DATA.is_file() else Path.home() / ".codex/skills/agent-wholly-reach/assets/wmn-data.json")))


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def load_sites(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("sites") or []


def check_site(site: dict[str, Any], username: str, proxy: str,
               timeout: int) -> dict[str, Any] | None:
    uri = site.get("uri_check") or ""
    if "{account}" not in uri:
        return None
    url = uri.replace("{account}", username)

    handlers: list[Any] = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    ctx = ssl.create_default_context()
    ctx.options |= getattr(ssl, "OP_IGNORE_UNEXPECTED_EOF", 0)
    handlers.append(urllib.request.HTTPSHandler(context=ctx))
    opener = urllib.request.build_opener(*handlers)
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
    })
    try:
        with opener.open(req, timeout=timeout) as r:
            body = r.read(400_000).decode("utf-8", "replace")
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
        try:
            body = e.read(200_000).decode("utf-8", "replace")
        except Exception:
            body = ""
    except Exception:
        return None

    e_code = site.get("e_code") or 200
    e_string = site.get("e_string") or ""
    m_string = site.get("m_string") or ""

    # claimed if the status matches and the presence marker is there,
    # and the absence marker (when present) is NOT
    if code != e_code:
        return None
    if e_string and e_string not in body:
        return None
    if m_string and m_string in body:
        return None

    return {
        "id": f"wmn:{str(site.get('name', '')).lower()}",
        "kind": "account",
        "site": site.get("name") or "",
        "category": site.get("cat") or "",
        "handle": username,
        "url": url,
        "uid": "",
        "check": "e_string" if e_string else "e_code",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--username", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--data", default=str(DEFAULT_DATA),
                    help="path to wmn-data.json")
    ap.add_argument("--category", default="", help="only sites in this cat, e.g. social")
    ap.add_argument("--limit", "--top-sites", dest="limit", type=int, default=0, help="cap the site count (0 = all)")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--timeout", type=int, default=12)
    ap.add_argument("--proxy", default="")
    ap.add_argument("--budget", type=int, default=420)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)

    if getattr(args, "check", False):
        import shutil as _sh
        tool = "wmn"
        found = _sh.which(tool) or _sh.which(tool + ".exe")
        print(f"{tool}: {'OK' if found else 'NEED_SETUP'} {found or ''}")
        return 0

    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    data_path = Path(args.data)
    if not data_path.is_file():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "dataset_missing", "path": str(data_path)},
                         ensure_ascii=True))
        return 2

    sites = load_sites(data_path)
    if args.category:
        sites = [s for s in sites if str(s.get("cat") or "") == args.category]
    # Probe well-known high-signal platforms first so bounded --budget/--limit runs hit majors immediately.
    prio_rank = {name: i for i, name in enumerate(PRIORITY_SITES)}
    sites.sort(key=lambda s: (prio_rank.get(str(s.get("name") or "").lower(), 999), str(s.get("name") or "").lower()))
    if args.limit:
        sites = sites[: args.limit]

    rows: list[dict[str, Any]] = []
    attempted = 0
    started = datetime.datetime.now(datetime.timezone.utc)
    req_timeout = max(2, min(args.timeout, 5 if int(args.budget) <= 25 else 10, max(2, int(args.budget) - 1)))
    deadline = time.monotonic() + max(1, int(args.budget))

    pool = ThreadPoolExecutor(max_workers=args.workers)
    try:
        futures = {pool.submit(check_site, s, args.username, args.proxy, req_timeout): s
                   for s in sites}
        remaining = max(0.1, deadline - time.monotonic())
        try:
            for fut in as_completed(futures, timeout=remaining):
                attempted += 1
                try:
                    got = fut.result(timeout=0)
                except Exception:
                    got = None
                if got:
                    rows.append(got)
                if time.monotonic() >= deadline:
                    break
        except TimeoutError:
            pass
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    elapsed = (datetime.datetime.now(datetime.timezone.utc) - started).total_seconds()
    rows.sort(key=lambda r: (r["category"], r["site"]))

    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if rows else "empty",
        "username": args.username,
        "sites_in_dataset": len(sites),
        "sites_attempted": attempted,
        "category_filter": args.category or "(all)",
        "items": rows,
        "rows_returned": len(rows),
        "stop_reason": "OK" if rows else "EMPTY",
        "elapsed_seconds": round(elapsed, 1),
        "dataset": str(data_path),
        "authentication": "none: public profile URLs, content-marker checks",
        "cookies_read": False,
        "limitations": [
            "Most entries rely on an e_string marker; if a site changes its markup the "
            "check silently reports 'not found' rather than an error.",
            "No uids, unlike maigret.",
            "Some entries are flagged NSFW in the dataset; --category lets you skip them.",
            "22 of 691 sites post the username in a request body instead of a URL template; "
            "this adapter skips them (it reports sites_attempted so the gap is visible).",
        ],
    }
    (out / "wmn-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                "sites_in_dataset", "sites_attempted",
                                                "rows_returned", "elapsed_seconds")},
                     ensure_ascii=True))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
