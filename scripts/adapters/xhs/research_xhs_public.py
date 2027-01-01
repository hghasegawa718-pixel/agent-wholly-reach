#!/usr/bin/env python3
"""Wrap hiroyuki879/xhs-public-scraper for anonymous XHS note/feed reads.

The upstream tool opens xiaohongshu.com as a guest in Edge/Chrome via
Playwright and reads the page's own note state + captured /api/sns/ responses.
No login, no signature code, no captcha solving.

Modes:
  note --url <note url>      note body, tags, publish time, author, metrics;
                             upstream attempts first-page comments (often 0 in
                             our guest runs even when comment_count > 0).
  feed --limit N             guest homepage recommendation notes with
                             xsec_token-bearing note URLs.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _browser_runtime import MissingRuntime, executable, rt as portable, venv_interpreter

SCHEMA = "research-xhs-public-v1"


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def find_tool() -> Path | None:
    cands = []
    if os.environ.get("XHS_PUBLIC_SCRAPER_DIR"):
        cands.append(Path(os.environ["XHS_PUBLIC_SCRAPER_DIR"]).expanduser())
    cands += [Path.home() / ".agent-reach" / "tools" / "xhs-public-scraper",
              Path.cwd() / "_boundary-fix-tools" / "xhs-public-scraper"]
    for c in cands:
        if (c / "xhs_public.py").is_file():
            return c / "xhs_public.py"
    return None


def find_python() -> str:
    py = venv_interpreter("XHS_PUBLIC_PYTHON", Path.home() / ".agent-reach/tools/cloakbrowser/venv")
    if not py and os.getenv("XHS_PUBLIC_PYTHON"):
        raise MissingRuntime("xhs_public_python_invalid")
    return py or executable("python")


def browser_channel() -> str:
    # Upstream accepts Playwright channels, not arbitrary executable paths.
    for tool, channel in (("edge", "msedge"), ("chrome", "chrome")):
        if portable.resolve(tool, Path(__file__).resolve().parents[3])[1]:
            return channel
    raise MissingRuntime("browser_not_found")


def normalize_note(rec: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": rec.get("note_id"), "title": rec.get("title"), "desc": rec.get("desc"),
        "tags": rec.get("tags"), "type": rec.get("type"), "publish_time": rec.get("publish_time"),
        "liked_count": rec.get("liked_count"), "collected_count": rec.get("collected_count"),
        "comment_count": rec.get("comment_count"), "share_count": rec.get("share_count"),
        "counts_approx": rec.get("counts_approx"), "author_id": rec.get("author_id"),
        "author_nickname": rec.get("author_nickname"), "author_profile_url": rec.get("author_profile_url"),
        "comments_fetched": rec.get("comments_fetched", 0), "comments_has_more": rec.get("comments_has_more"),
        "url": rec.get("url"),
    }


def normalize_comment(c: dict[str, Any]) -> dict[str, Any]:
    return {"comment_id": c.get("comment_id"), "parent_id": c.get("parent_id") or None,
            "user_id": c.get("user_id"), "nickname": c.get("nickname"), "content": c.get("content"),
            "like_count": c.get("like_count"), "ip_location": c.get("ip_location"), "time": c.get("time"),
            "is_author": c.get("is_author"), "sub_comment_count": c.get("sub_comment_count")}


def normalize_feed(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{"id": r.get("note_id"), "title": r.get("title"), "type": r.get("type"),
             "liked_count": r.get("liked_count"), "author_id": r.get("author_id"),
             "author_nickname": r.get("author_nickname"), "xsec_token": r.get("xsec_token"),
             "url": r.get("note_url")} for r in rows if isinstance(r, dict)]


def normalize_user(u: dict[str, Any]) -> dict[str, Any]:
    return {"user_id": u.get("user_id"), "red_id": u.get("red_id"), "nickname": u.get("nickname"),
            "desc": u.get("desc"), "gender": u.get("gender"), "ip_location": u.get("ip_location"),
            "tags": u.get("tags"), "follows": u.get("follows"), "fans": u.get("fans"),
            "liked_and_collected": u.get("liked_and_collected"),
            "notes_on_first_page": u.get("notes_on_first_page"), "avatar": u.get("avatar"),
            "profile_url": u.get("profile_url")}


def normalize_user_note(n: dict[str, Any]) -> dict[str, Any]:
    return {"user_id": n.get("user_id"), "id": n.get("note_id") or None, "title": n.get("title"),
            "type": n.get("type"), "liked_count": n.get("liked_count"), "sticky": n.get("sticky"),
            "publish_time": n.get("publish_time"), "cover": n.get("cover"),
            "xsec_token": n.get("xsec_token"), "url": n.get("note_url") or None}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["note", "feed", "user"], default="note")
    ap.add_argument("--url", default="")
    ap.add_argument("--user-id", default="")
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--timeout", type=int, default=120)
    args = ap.parse_args(argv)
    if args.mode == "note" and not args.url.strip():
        raise SystemExit("--url required for note")
    target_user = (args.user_id or args.url or "").strip()
    if args.mode == "user":
        import re as _re
        mm = _re.search(r"[0-9a-f]{24}", target_user, _re.I)
        if not mm:
            raise SystemExit("--user-id (24 hex) or profile URL required for user mode")
        target_user = mm.group(0).lower()
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    tool = find_tool()
    if tool is None:
        result = {"schema": SCHEMA, "retrieved_at": _now(), "mode": args.mode, "status": "adapter_missing",
                  "error": "xhs_public.py not found (set XHS_PUBLIC_SCRAPER_DIR)", "items": [], "notes": []}
        (out / "xhs-public-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": "adapter_missing"})); return 2
    rt = out / "xhs_public_raw"; rt.mkdir(parents=True, exist_ok=True)
    try:
        cmd = [find_python(), "-X", "utf8", str(tool), args.mode]
        channel = browser_channel()
    except MissingRuntime as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}))
        return 2
    if args.mode == "note":
        cmd += [args.url.strip()]
    elif args.mode == "user":
        cmd += [target_user]
    else:
        cmd += ["--limit", str(max(1, min(args.limit, 50)))]
    cmd += ["--out", str(rt), "--browser", channel, "--no-raw", "--profile", str(rt / "guest_profile")]
    if args.mode in ("note", "user"):
        # Visible browser window is required for guest comment XHRs / profile
        # notes to render; headless runs returned 0 comments or hung on user.
        cmd += ["--show"]
    err = None; proc_out = ""
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=args.timeout)
        proc_out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    except Exception as exc:  # noqa: BLE001
        err = f"{type(exc).__name__}: {exc}"[:240]
    notes: list[dict[str, Any]] = []; feed: list[dict[str, Any]] = []; comments: list[dict[str, Any]] = []
    users: list[dict[str, Any]] = []; user_notes: list[dict[str, Any]] = []
    if args.mode == "user":
        pattern = "users_*.json"
    elif args.mode == "note":
        pattern = "notes_*.json"
    else:
        pattern = "feed_*.json"
    files = sorted(rt.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True)
    if files and not err:
        try:
            raw = json.loads(files[0].read_text(encoding="utf-8"))
            if args.mode == "note":
                notes = [normalize_note(x) for x in raw if isinstance(x, dict)]
                cfiles = sorted(rt.glob("comments_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
                if cfiles and cfiles[0].stat().st_mtime + 5 >= files[0].stat().st_mtime:
                    crows = json.loads(cfiles[0].read_text(encoding="utf-8"))
                    comments = [normalize_comment(x) for x in crows if isinstance(x, dict)]
            elif args.mode == "user":
                users = [normalize_user(x) for x in raw if isinstance(x, dict)]
                nfiles = sorted(rt.glob("user_notes_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
                if nfiles and nfiles[0].stat().st_mtime + 5 >= files[0].stat().st_mtime:
                    nrows = json.loads(nfiles[0].read_text(encoding="utf-8"))
                    user_notes = [normalize_user_note(x) for x in nrows if isinstance(x, dict)]
            else:
                feed = normalize_feed(raw)
        except Exception as exc:  # noqa: BLE001
            err = f"parse_error:{type(exc).__name__}:{exc}"[:240]
    items = notes if args.mode == "note" else (users if args.mode == "user" else feed)
    ok = bool(items) and not err
    result = {
        "schema": SCHEMA, "retrieved_at": _now(), "mode": args.mode, "input_url": args.url or None,
        "target_user": target_user or None,
        "status": "ok" if ok else "failed", "items": items, "notes": notes, "comments": comments,
        "users": users, "user_notes": user_notes,
        "items_returned": len(items), "comments_returned": len(comments), "user_notes_returned": len(user_notes),
        "error": err or (None if ok else "no_output_rows"), "raw_json": str(files[0]) if files else None,
        "upstream_stdout_tail": proc_out[-1000:], "upstream": {"name": "hiroyuki879/xhs-public-scraper"},
        "authentication": "none: guest Edge/Chrome via Playwright; page-own API captures; no login or signing",
        "complete": False,
        "limitations": [
            "Note/user modes require a visible browser window (--show): headless note returned 0 guest comments or hung on user; windowed returned 11 comments and user profile/30 notes.",
            "Guest comments beyond the first page require login; comments_has_more=true means the captured set is partial.",
            "Guest comment/profile capture is IP/session-sensitive and may hit login/risk pages; failures are reported without fabricated rows.",
            "User mode: first-page notes only; per-note note_id is blank in guest profile feeds (xsec_token present but note_url empty) — verify by opening via a share/feed link.",
            "User counts (fans/liked_and_collected) are guest approximate strings like 1千+/1万+.",
            "Feed mode returns the guest recommendation stream, not keyword search; URLs carry xsec_token.",
            "A page may occasionally hang or hit risk-control; timeout reports failure without fabricated rows.",
        ],
    }
    (out / "xhs-public-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "mode": args.mode, "status": result["status"], "items_returned": len(items),
                      "comments_returned": len(comments), "user_notes_returned": len(user_notes)}, ensure_ascii=False))
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
