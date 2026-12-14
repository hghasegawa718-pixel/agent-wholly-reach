"""Read any URL through feedgrab's CLI and normalise it into our receipt format.

Why this exists: feedgrab (github.com/iBigQiang/feedgrab, MIT) covers platforms we do not —
HackerNews, Medium, Discourse forums, Feishu, FlowUs, Zrxx, paid news walls — and its X tier
returns seven interaction metrics where our own x route returns a subset.

Measured 2026-11-29:
  X single post  -> Tier 0.3 FxTwitter, no cookie, 4s, likes/RT/replies/bookmarks/views/quotes
                    + followers_count in the YAML front matter
  XHS single     -> falls back to Jina and returns navigation noise (our xhs_ssr_note is better,
                    so this adapter is NOT added to the xiaohongshu chain)

The CLI writes Markdown into OUTPUT_DIR; this adapter parses that file back into rows.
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
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "research-feedgrab-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def find_feedgrab() -> str | None:
    """Locate the feedgrab console script next to the running interpreter."""
    here = Path(sys.executable).parent
    for name in ("feedgrab.exe", "feedgrab"):
        cand = here / name
        if cand.is_file():
            return str(cand)
    # fall back to PATH
    from shutil import which
    return which("feedgrab")


FRONT_RE = re.compile(r"^---\n(.*?)\n---\n(.*)$", re.S)


def parse_front_matter(text: str) -> tuple[dict[str, Any], str]:
    m = FRONT_RE.match(text)
    if not m:
        return {}, text
    raw, body = m.group(1), m.group(2)
    meta: dict[str, Any] = {}
    key = None
    for line in raw.splitlines():
        if not line.strip():
            continue
        if line.startswith("  - ") or line.startswith("- "):
            if key:
                if not isinstance(meta[key], list):
                    meta[key] = []
                meta[key].append(line.split("- ", 1)[1].strip().strip('"'))
            continue
        if ":" in line:
            k, v = line.split(":", 1)
            key = k.strip()
            v = v.strip().strip('"')
            if v == "":
                meta[key] = ""
            else:
                meta[key] = v
    return meta, body.strip()


def to_int(value: Any) -> int | None:
    try:
        return int(str(value).replace(",", ""))
    except (TypeError, ValueError):
        return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--proxy", default="")
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--min-chars", type=int, default=80,
                    help="reject bodies shorter than this (Jina noise guard)")
    args = ap.parse_args(argv)

    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    work = out / "feedgrab-work"
    work.mkdir(parents=True, exist_ok=True)

    exe = find_feedgrab()
    if exe is None:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "feedgrab_not_installed"}, ensure_ascii=True))
        return 2

    env = dict(os.environ)
    env["OUTPUT_DIR"] = str(work / "output")
    env.setdefault("FEEDGRAB_LOG_LEVEL", "WARNING")
    if args.proxy:
        env["FEEDGRAB_PROXY_ENABLED"] = "true"
        env["FEEDGRAB_PROXY_URL"] = args.proxy

    started = datetime.datetime.now(datetime.timezone.utc)
    try:
        proc = subprocess.run([exe, args.url], capture_output=True, timeout=args.timeout,
                              env=env, cwd=str(work))
        elapsed = (datetime.datetime.now(datetime.timezone.utc) - started).total_seconds()
    except subprocess.TimeoutExpired:
        print(json.dumps({"schema": SCHEMA, "status": "timeout",
                          "stop_reason": "TIMEOUT"}, ensure_ascii=True))
        return 2
    except Exception as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": f"{type(exc).__name__}: {str(exc)[:120]}"},
                         ensure_ascii=True))
        return 2

    # newest markdown feedgrab produced
    mds = sorted((work / "output").rglob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
    items: list[dict[str, Any]] = []
    note = ""
    if not mds:
        note = "no markdown produced"
    else:
        text = mds[0].read_text(encoding="utf-8", errors="replace")
        meta, body = parse_front_matter(text)
        # A real fetch has either engagement numbers or a body past the noise threshold.
        # Jina fallback pages carry zero engagement and page chrome ("Need auto-translation?").
        has_engagement = any(to_int(meta.get(k)) for k in
                             ("likes", "retweets", "replies", "bookmarks", "views", "followers_count"))
        jina_noise = any(k in body for k in
                         ("Need auto-translation?", "You can manage translation",
                          "Final URL:", "[Explore](", "[Post]("))
        if jina_noise and not has_engagement:
            note = f"Jina navigation noise ({len(body)} chars, zero engagement)"
        elif len(body) < args.min_chars and not has_engagement:
            note = f"body too short ({len(body)} chars) and no engagement data"
        else:
            rid = str(meta.get("item_id") or mds[0].stem)
            items.append({
                "id": rid,
                "kind": "post",
                "text": body[:4000],
                "title": str(meta.get("title") or "")[:200],
                "author": (meta.get("author_name")
                           or (meta.get("author") or [""])[0] if isinstance(meta.get("author"), list)
                           else str(meta.get("author") or "")),
                "created_at": str(meta.get("published") or ""),
                "url": str(meta.get("source") or args.url),
                "likes": to_int(meta.get("likes")),
                "reposts": to_int(meta.get("retweets")),
                "replies": to_int(meta.get("replies")),
                "bookmarks": to_int(meta.get("bookmarks")),
                "views": to_int(meta.get("views")),
                "quotes": to_int(meta.get("quotes")),
                "followers": to_int(meta.get("followers_count")),
                "source_file": mds[0].name,
            })

    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if items else "empty",
        "url": args.url,
        "items": items,
        "rows_returned": len(items),
        "stop_reason": "OK" if items else "EMPTY",
        "elapsed_seconds": round(elapsed, 1),
        "note": note,
        "feedgrab_exe": exe,
        "feedgrab_version": "0.26.2",
        "authentication": "none: uses feedgrab's FxTwitter/Syndication tiers",
        "cookies_read": False,
        "limitations": [
            "Xiaohongshu single notes are WORSE here than our own xhs_ssr_note route.",
            "X keyword search needs XClientTransaction + cookies.",
            "Body shorter than --min-chars is treated as Jina navigation noise, not content.",
        ],
    }
    marker = out / "feedgrab-result.json"
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                "rows_returned", "elapsed_seconds")},
                     ensure_ascii=True))
    return 0 if items else 2


if __name__ == "__main__":
    raise SystemExit(main())
