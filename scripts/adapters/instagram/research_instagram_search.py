#!/usr/bin/env python3
"""Public search-index discovery for Instagram accounts/posts (Yahoo Search).

Instagram's native account search needs a session (AgentReach upstream
UPSTREAM_BROKEN).  This adapter queries Yahoo's public web index with
``site:instagram.com <query>``, decodes Yahoo's redirect links, and separates
account profiles (/<handle>/) from posts (/p/), reels (/reel/), etc.  It is a
third-party index fallback, not Instagram native search.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import urllib.parse
from pathlib import Path
from typing import Any

SCHEMA = "research-instagram-search-v1"
RESERVED = {"p", "reel", "reels", "explore", "tv", "stories", "accounts", "directory",
            "developer", "legal", "about", "privacy", "help", "graphql", "api", "embed"}
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def decode_yahoo(href: str) -> str:
    m = re.search(r"/RU=([^/]+)/", href or "")
    if not m:
        return href or ""
    return urllib.parse.unquote(m.group(1))


def parse_results(html: str, accounts_only: bool, limit: int) -> list[dict[str, Any]]:
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for d in soup.select("div.algo"):
        a = d.select_one("a[href]")
        if not a:
            continue
        url = decode_yahoo(a.get("href", ""))
        try:
            u = urllib.parse.urlsplit(url)
        except Exception:  # noqa: BLE001
            continue
        host = (u.hostname or "").lower()
        if not (host == "instagram.com" or host.endswith(".instagram.com")):
            continue
        parts = [p for p in u.path.split("/") if p]
        if not parts:
            continue
        kind = "profile"; handle = parts[0].lower(); canonical = f"https://www.instagram.com/{handle}/"
        if parts[0].lower() in RESERVED:
            kind = "reel" if parts[0].lower() == "reel" else ("post" if parts[0].lower() == "p" else parts[0].lower())
            handle = None; canonical = "https://www.instagram.com/" + "/".join(parts)
        if kind != "profile":
            # Ignore profile subpages such as /<handle>/reels: map back to profile only for /reels? keep post content only
            if len(parts) >= 2 and parts[0].lower() not in RESERVED and parts[1].lower() in ("reels", "tagged", "followers"):
                kind = "profile"; handle = parts[0].lower(); canonical = f"https://www.instagram.com/{handle}/"
            else:
                canonical = "https://www.instagram.com/" + "/".join(parts)
        if accounts_only and kind != "profile":
            continue
        key = canonical.rstrip("/").lower()
        if key in seen:
            continue
        seen.add(key)
        title_el = d.select_one("h3") or a
        title = re.sub(r"\s+", " ", title_el.get_text(" ", strip=True)).strip()[:240]
        txt = re.sub(r"\s+", " ", d.get_text(" ", strip=True)).strip()
        mf = re.search(r"([\d.,]+[KMB]?)\s+Followers", txt, re.I)
        mp = re.search(r"([\d.,]+[KMB]?)\s+Posts", txt, re.I)
        out.append({"handle": handle, "kind": kind, "url": canonical, "title": title,
                    "snippet": txt[:420], "followers_text": mf.group(1) if mf else None,
                    "posts_text": mp.group(1) if mp else None, "source": "yahoo_public_index"})
        if len(out) >= max(1, limit):
            break
    return out


def parse_so360(html: str, accounts_only: bool, limit: int) -> list[dict[str, Any]]:
    """Parse Instagram links from 360 Search results (including URL-encoded redirects)."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    candidates = []
    for a in soup.select("a[href]"):
        href = urllib.parse.unquote(a.get("href", ""))
        candidates.extend(re.findall(r"https?://(?:www\.)?instagram\.com/[^\s\"'<>]+", href))
    candidates.extend(re.findall(r"https?://(?:www\.)?instagram\.com/[^\s\"'<>]+", urllib.parse.unquote(html)))
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in candidates:
        u = urllib.parse.urlsplit(raw.rstrip(').,'))
        host = (u.hostname or "").lower()
        if not (host == "instagram.com" or host.endswith(".instagram.com")):
            continue
        parts = [p for p in u.path.split("/") if p]
        if not parts:
            continue
        kind = "profile"; handle = parts[0].lower(); canonical = f"https://www.instagram.com/{handle}/"
        if parts[0].lower() in RESERVED:
            kind = "reel" if parts[0].lower() == "reel" else ("post" if parts[0].lower() == "p" else parts[0].lower())
            handle = None; canonical = "https://www.instagram.com/" + "/".join(parts)
        if accounts_only and kind != "profile":
            continue
        key = canonical.rstrip("/").lower()
        if key in seen:
            continue
        seen.add(key)
        out.append({"handle": handle, "kind": kind, "url": canonical, "title": handle or "/".join(parts),
                    "snippet": "", "followers_text": None, "posts_text": None,
                    "source": "so360_instagram_index"})
        if len(out) >= max(1, limit):
            break
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--query", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--accounts-only", action="store_true")
    ap.add_argument("--timeout", type=int, default=25)
    args = ap.parse_args(argv)
    import requests
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    q = f"site:instagram.com {args.query}".strip()
    url = "https://search.yahoo.com/search?" + urllib.parse.urlencode({"p": q})
    err = None; html = ""; status = None
    try:
        s = requests.Session(); s.trust_env = False
        r = s.get(url, timeout=args.timeout, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9",
                                                      "Accept": "text/html,application/xhtml+xml", "Connection": "close"})
        status = r.status_code; html = r.text
    except Exception as exc:  # noqa: BLE001
        err = f"{type(exc).__name__}: {exc}"[:240]
    rows = parse_results(html, args.accounts_only, args.limit) if html else []
    fallback_url = None
    if not rows:
        # Yahoo blocked/empty: fall through to 360's public web index.
        fallback_url = "https://www.so.com/s?" + urllib.parse.urlencode({"q": q})
        try:
            s2 = requests.Session(); s2.trust_env = False
            r2 = s2.get(fallback_url, timeout=args.timeout, headers={"User-Agent": UA,
                      "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8", "Connection": "close"})
            rows2 = parse_so360(r2.text, args.accounts_only, args.limit)
            if rows2:
                rows, status, err = rows2, r2.status_code, None
        except Exception as exc2:  # noqa: BLE001
            err = (err + "; " if err else "") + f"so360:{type(exc2).__name__}: {exc2}"[:200]
    result = {"schema": SCHEMA, "retrieved_at": _now(), "query": args.query, "accounts_only": bool(args.accounts_only),
              "request_url": url, "fallback_url": fallback_url, "http_status": status, "status": "ok" if rows else ("BLOCKED" if err else "empty"),
              "items": rows, "items_returned": len(rows), "error": err, "authentication": "none: Yahoo public index",
              "complete": False, "limitations": ["Third-party public web index, not Instagram native account search.",
                                                   "Index snippets are approximate counts, not real-time.", "Yahoo may rate-limit; no retries."]}
    (out / "instagram-search-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"], "items_returned": len(rows)}, ensure_ascii=False))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
