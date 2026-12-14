"""Read a public X following graph through Nitter, and optionally rebuild a feed.

X's own Following timeline is account-scoped: it ranks posts from the people the
signed-in account follows, so it cannot be read anonymously. The *graph* is a
different object and is public: `/<user>/following` lists the accounts a user
follows, and Nitter serves it without a session.

That gives two concrete capabilities:
  * the follow graph itself (who does @user follow, with display name and bio),
  * `--expand-timelines N`: fetch the latest public posts of the first N followed
    accounts and merge them by time. This is not X's ranked timeline - it is a
    chronological union over the same population, which is what most "I want to
    see what the people I follow are saying" requests actually want.

No cookie, no token, no account. Instances are probed because most Nitter mirrors
are dead; only the ones that answer are reported.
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
import html as htmllib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-x-following-public-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
# Probed live on 2026-11-26; most public Nitter mirrors are gone.
INSTANCES = (
    "nitter.mie.foundation",
    "nitter.net",
    "nitter.tiekoetter.com",
    "nitter.poast.org",
    "nitter.privacydev.net",
)
HANDLE_RE = re.compile(r"^[A-Za-z0-9_]{1,15}$")
USERNAME_RE = re.compile(r'class="username"[^>]*title="@([A-Za-z0-9_]{1,15})"')
FULLNAME_RE = re.compile(r'class="fullname"[^>]*title="([^"]{1,80})"')
BIO_RE = re.compile(r'class="profile-bio"[^>]*>(.*?)</p>', re.S)
TWEET_RE = re.compile(r'class="tweet-content[^"]*"[^>]*>(.*?)</div>', re.S)
DATE_RE = re.compile(r'class="tweet-date"[^>]*>\s*<a[^>]*title="([^"]{4,40})"')
ITEM_SPLIT = re.compile(r'<div class="timeline-item[^"]*"')


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def handle_from(value: str) -> str:
    """Accept @user, bare user, or any x.com/twitter.com profile URL."""
    raw = (value or "").strip()
    if "/" in raw:
        parts = [p for p in raw.split("?")[0].split("/") if p and ":" not in p]
        for candidate in reversed(parts):
            if HANDLE_RE.match(candidate) and candidate.lower() not in (
                    "x.com", "twitter.com", "www.x.com", "following", "followers"):
                return candidate
        raise SystemExit("could not read a handle from that URL")
    raw = raw.lstrip("@")
    if not HANDLE_RE.match(raw):
        raise SystemExit("a @handle or profile URL is required")
    return raw


def clean(fragment: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", fragment)
    text = re.sub(r"<[^>]+>", "", text)
    return htmllib.unescape(text).strip()


def fetch(instance: str, path: str, timeout: int, proxy: str = "") -> tuple[str, str]:
    url = f"https://{instance}{path}"
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
    opener = (urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": proxy, "https": proxy})) if proxy else None)
    try:
        handle = opener.open(req, timeout=timeout) if opener else \
            urllib.request.urlopen(req, timeout=timeout)
        with handle as resp:
            return resp.read().decode("utf-8", "replace"), ""
    except urllib.error.HTTPError as exc:
        return "", f"http_{exc.code}"
    except (urllib.error.URLError, OSError) as exc:
        return "", type(exc).__name__


def parse_following(body: str) -> list[dict]:
    names = USERNAME_RE.findall(body)
    fulls = FULLNAME_RE.findall(body)
    bios = [clean(b) for b in BIO_RE.findall(body)]
    rows, seen = [], set()
    for i, name in enumerate(names):
        if name.lower() in seen:
            continue
        seen.add(name.lower())
        rows.append({
            "id": name.lower(),
            "username": name,
            "fullname": htmllib.unescape(fulls[i]) if i < len(fulls) else "",
            "bio": (bios[i][:400] if i < len(bios) else ""),
            "profile_url": f"https://x.com/{name}",
        })
    return rows


def following_cursor(body: str) -> str | None:
    """Extract the show-more cursor so the following graph can be walked past page 1."""
    match = re.search(
        r'class="show-more"[^>]*>\s*<a href="([^"]+)"', body, re.S) or \
        re.search(r'href="(/[^"]*?cursor=[^"]+)"[^>]*>\s*(?:<[^>]+>\s*)*Show more', body, re.S) or \
        re.search(r'href="(/[^"]*?cursor=[^"]+)"', body)
    if not match:
        return None
    parsed = urllib.parse.urlparse(htmllib.unescape(match.group(1)))
    values = urllib.parse.parse_qs(parsed.query).get("cursor") or []
    return values[0] if values else None


def parse_timeline(body: str, owner: str, limit: int) -> list[dict]:
    """Split on timeline items so text and date stay paired."""
    chunks = ITEM_SPLIT.split(body)[1:]
    rows = []
    for chunk in chunks[:limit]:
        text_match = TWEET_RE.search(chunk)
        if not text_match:
            continue
        text = clean(text_match.group(1))
        if not text:
            continue
        date_match = DATE_RE.search(chunk)
        link = re.search(r'href="/([A-Za-z0-9_]{1,15})/status/(\d+)#', chunk)
        rows.append({
            "id": link.group(2) if link else "",
            "author": link.group(1) if link else owner,
            "text": text[:600],
            "created_at": date_match.group(1) if date_match else "",
            "url": (f"https://x.com/{link.group(1)}/status/{link.group(2)}"
                    if link else f"https://x.com/{owner}"),
        })
    return rows


def parse_stamp(text: str) -> float:
    """Parse Nitter's 'Nov 26, 2026 · 2:31 AM UTC' into an epoch.

    Sorting these as strings puts 'Nov 7' after 'Nov 26', so the printed form must
    be parsed before ordering.
    """
    cleaned = (text or "").replace("\u00b7", "").replace("UTC", "").strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    for fmt in ("%b %d, %Y %I:%M %p", "%b %d, %Y %H:%M", "%b %d, %Y"):
        try:
            parsed = datetime.datetime.strptime(cleaned, fmt)
            return parsed.replace(tzinfo=datetime.timezone.utc).timestamp()
        except ValueError:
            continue
    return 0.0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, help="@handle, bare handle, or profile URL")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--expand-timelines", type=int, default=0,
                        help="also fetch latest posts of the first N followed accounts (0-200)")
    parser.add_argument("--following-pages", type=int, default=1,
                        help="pages of the following graph to walk via the show-more "
                             "cursor (1-60); page 1 is ~70 handles, 20 pages gave 1,004")
    parser.add_argument("--posts-per-account", type=int, default=5)
    parser.add_argument("--resume-expansions", default="",
                        help="comma separated earlier output dirs; profiles that already returned posts there are skipped so retries only fetch the failures")
    parser.add_argument("--expand-pause", type=float, default=0.0,
                        help="sleep between profile fetches; Nitter answers "
                             "http_429 when many profiles are pulled back to back")
    parser.add_argument("--instances", default="", help="comma separated Nitter hosts to try first")
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--proxy", default="", help="egress proxy for the nitter host")
    args = parser.parse_args(argv)

    if not 0 <= args.expand_timelines <= 200:
        parser.error("--expand-timelines must be 0-200")
    if not 1 <= args.posts_per_account <= 20:
        parser.error("--posts-per-account must be 1-20")

    handle = handle_from(args.target)
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    order = [h.strip() for h in args.instances.split(",") if h.strip()] + list(INSTANCES)
    tried: list[dict] = []
    following: list[dict] = []
    instance_used = ""
    pages_read = 0
    for host in dict.fromkeys(order):
        body, error = fetch(host, f"/{handle}/following", args.timeout, proxy=args.proxy)
        tried.append({"instance": host, "error": error or None, "bytes": len(body)})
        if error or not body:
            continue
        found = parse_following(body)
        if not found:
            continue
        instance_used = host
        following = found
        pages_read = 1
        # Page 1 is only ~70 handles; the show-more cursor walks the rest of the graph.
        cursor = following_cursor(body) if args.following_pages > 1 else None
        stop_reason = 'COMPLETE' if not cursor else 'MAX_PAGES'
        seen_ids = {row["id"] for row in following}
        while cursor and pages_read < args.following_pages:
            query = "?" + urllib.parse.urlencode({"cursor": cursor})
            body, error = fetch(host, f"/{handle}/following{query}", args.timeout, proxy=args.proxy)
            if error or not body:
                stop_reason = 'THROTTLED'
                break
            page_rows = parse_following(body)
            fresh = [r for r in page_rows if r["id"] not in seen_ids]
            if not fresh:
                stop_reason = 'THROTTLED'
                break
            seen_ids.update(r["id"] for r in fresh)
            following.extend(fresh)
            pages_read += 1
            next_cursor = following_cursor(body)
            if next_cursor == cursor:
                break
            cursor = next_cursor
        break

    stop_reason = 'MAX_PAGES' if following else 'BLOCKED'
    if following and pages_read < args.following_pages and stop_reason == 'MAX_PAGES':
        # fewer pages than asked for without an explicit COMPLETE means the
        # instance stopped answering mid-crawl
        stop_reason = 'THROTTLED'

    posts: list[dict] = []
    expansions: list[dict] = []
    done: set[str] = set()
    for directory in [d.strip() for d in (getattr(args, "resume_expansions", "") or "").split(",") if d.strip()]:
        marker_path = Path(directory).expanduser() / "x-following-public-result.json"
        if not marker_path.is_file():
            continue
        try:
            prev = json.loads(marker_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        for row in prev.get("expansions") or []:
            if (row.get("posts") or 0) > 0 and row.get("username"):
                done.add(str(row["username"]).lower())

    if following and args.expand_timelines:
        fetched = 0
        for row in following:
            if fetched >= args.expand_timelines:
                break
            if str(row.get('username', '')).lower() in done:
                continue
            if args.expand_pause and len(expansions):
                time.sleep(max(0.0, args.expand_pause))
            body, error = fetch(instance_used, f"/{row['username']}", args.timeout, proxy=args.proxy)
            got = parse_timeline(body, row["username"], args.posts_per_account) if body else []
            fetched += 1
            expansions.append({"username": row["username"], "posts": len(got),
                               "error": error or None})
            posts.extend(got)

    # Chronological union over the same population. Order by the parsed timestamp,
    # never by the printed string.
    for post in posts:
        post["_ts"] = parse_stamp(post.get("created_at") or "")
    posts.sort(key=lambda p: p["_ts"], reverse=True)
    seen: set[str] = set()
    merged = []
    for post in posts:
        key = post["id"] or f"{post['author']}:{post['text'][:40]}"
        if key in seen:
            continue
        seen.add(key)
        post.pop("_ts", None)
        merged.append(post)

    status = "ok" if following else "not_found_or_blocked"
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": status,
        "target": handle,
        "target_url": f"https://x.com/{handle}/following",
        "following_pages_read": pages_read,
        "following_pages_requested": args.following_pages,
        "stop_reason": stop_reason,
        "instance": instance_used or None,
        "following": following,
        "following_count_returned": len(following),
        "timeline_proxy": merged,
        "timeline_proxy_count": len(merged),
        "expansions": expansions,
        "instances_tried": tried,
        "authentication": "none",
        "cookies_read": False,
        "credentials_persisted": False,
        "automatic_retries": 0,
        "complete": False,
        "note": ("timeline_proxy is a chronological union over the accounts this user "
                 "follows, NOT X's ranked Following timeline, which is account-scoped"),
        "limitations": [
            "Reads the public follow graph through a Nitter mirror; no cookie or account is used.",
            "X's own Following timeline ranks posts for the signed-in account and cannot be read anonymously; this returns the same population ordered by time instead.",
            "Nitter returns the following list as one page; it is whatever that instance caches.",
            "Mirror availability varies; only the instance that answered is reported.",
        ],
    }
    marker = out / "x-following-public-result.json"
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                "target", "instance",
                                                "following_pages_read",
                                                "following_pages_requested",
                                                "following_count_returned",
                                                "timeline_proxy_count")},
                     ensure_ascii=True))
    return 0 if following else 2


if __name__ == "__main__":
    raise SystemExit(main())
