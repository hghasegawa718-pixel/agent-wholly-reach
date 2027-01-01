#!/usr/bin/env python3
"""Anonymous Instagram public profile metadata via CloakBrowser.

AgentReach's upstream opencli profile action currently reports
`UPSTREAM_BROKEN: User not found` even for existing profiles.  This adapter
loads the public profile page in stealth Chromium and projects title, display
name, followers/following counts and bio.  It does NOT claim exact date joined:
Instagram's "About this account" (Date joined/country/former usernames) needs
a logged-in session or a licensed API (e.g. DataXAPI instagram.users.history.get).
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SCHEMA = "research-instagram-profile-v1"
RUNNER = r'''
import json, sys, time
from cloakbrowser import launch
username = sys.argv[1]
browser = launch(headless=True)
try:
    page = browser.new_page(viewport={"width":1440,"height":900})
    page.goto(f"https://www.instagram.com/{username}/", wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(10000)
    data = page.evaluate("""() => ({
      title: document.title || '',
      body: document.body ? document.body.innerText : '',
      description: (document.querySelector('meta[name="description"],meta[property="og:description"]') || {}).content || '',
      canonical: (document.querySelector('link[rel="canonical"]') || {}).href || '',
      has_about: /about this account|about this profile|关于此账号/i.test(document.body ? document.body.innerText : ''),
    })""")
    print(json.dumps(data, ensure_ascii=False))
finally:
    browser.close()
'''


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'runtime'))
from research_cloakbrowser import existing_browser, find_python


def parse_title(title: str) -> tuple[str | None, str | None]:
    m = re.match(r"^\s*(.+?)\s*\(@([A-Za-z0-9._]+)\)\s*[·|•]", title or "")
    return (m.group(1).strip(), m.group(2).lower()) if m else (None, None)


def _num(text: str) -> int | None:
    m = re.search(r"([\d.,]+)\s*([万亿])?", text or "")
    if not m:
        return None
    try:
        n = float(m.group(1).replace(",", ""))
    except ValueError:
        return None
    unit = m.group(2)
    if unit == "万":
        n *= 10_000
    elif unit == "亿":
        n *= 100_000_000
    return int(n)


def project_profile(payload: dict[str, Any], username: str) -> dict[str, Any]:
    title = str(payload.get("title") or "")
    body = str(payload.get("body") or "")
    name, handle = parse_title(title)
    handle = (handle or username).lower()
    lines = [x.strip() for x in body.splitlines() if x.strip()]
    followers_text = following_text = posts_text = None
    stats_i = following_i = -1
    for i, line in enumerate(lines):
        if ("粉丝" in line or "followers" in line.lower()) and _num(line) is not None:
            followers_text = line; stats_i = i
        elif ("关注" in line or "following" in line.lower()) and _num(line) is not None and following_text is None:
            following_text = line; following_i = i
        elif ("帖子" in line or "posts" in line.lower()) and _num(line) is not None and posts_text is None:
            posts_text = line
    bio_lines: list[str] = []
    if stats_i >= 0:
        start = max(stats_i, following_i) + 1
        for line in lines[start:start + 8]:
            if any(x in line for x in ("发布", "显示", "你可能", "添加", "关注", "查看", "更多", "注册", "登录")):
                break
            if line in (name, handle) or "粉丝" in line:
                continue
            bio_lines.append(line)
    # meta description fallback: "9.5万 Followers, 78 Following, 1,234 Posts - See ..."
    desc = str(payload.get("description") or "")
    if not followers_text and desc:
        mf = re.search(r"([\d.,]+[万亿]?)\s+Followers", desc, re.I)
        if mf: followers_text = mf.group(1) + " Followers"
    if not following_text and desc:
        mg = re.search(r"([\d.,]+[万亿]?)\s+Following", desc, re.I)
        if mg: following_text = mg.group(1) + " Following"
    if not posts_text and desc:
        mp = re.search(r"([\d.,]+[万亿]?)\s+Posts", desc, re.I)
        if mp: posts_text = mp.group(1) + " Posts"
    exists = bool(name or followers_text) and "Page Not Found" not in title and "页面不存在" not in title
    return {
        "username": handle, "name": name or None, "exists": exists,
        "followers_text": followers_text, "followers": _num(followers_text or ""),
        "following_text": following_text, "following": _num(following_text or ""),
        "posts_text": posts_text, "posts": _num(posts_text or ""),
        "bio": "\n".join(bio_lines).strip() or None,
        "description": desc or None, "page_title": title or None,
        "canonical": payload.get("canonical") or None,
        "joined_month": None, "joined_available": False,
        "joined_note": ("Instagram About this account (date joined/country/former usernames) "
                        "requires a logged-in session or a licensed API; anonymous profile page has no Date joined."),
        "source": "instagram_public_profile_cloakbrowser",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--username", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--timeout", type=int, default=100)
    args = ap.parse_args(argv)
    username = args.username.strip().lstrip("@").lower()
    if "instagram.com/" in username:
        username = username.split("instagram.com/", 1)[1].split("/")[0]
    if not re.fullmatch(r"[a-z0-9._]{1,30}", username):
        raise SystemExit("instagram username required")
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    import importlib.util
    py = find_python() or (sys.executable if importlib.util.find_spec('cloakbrowser') else '')
    exe = existing_browser()
    payload: dict[str, Any] = {}
    err = None
    if not py or not exe:
        err = "CLOAKBROWSER_UNAVAILABLE"
    else:
        with tempfile.TemporaryDirectory(prefix="ig-profile-") as td:
            runner = Path(td) / "runner.py"; runner.write_text(RUNNER, encoding="utf-8")
            try:
                env = {k:v for k,v in os.environ.items() if k.upper() in ('PATH','TEMP','TMP','SYSTEMROOT','WINDIR')}
                env.update(CLOAKBROWSER_EXE=str(exe), HOME=td, USERPROFILE=td, PYTHONUTF8='1')
                proc = subprocess.run([py, str(runner), username], env=env, capture_output=True, text=True,
                                      encoding="utf-8", errors="replace", timeout=args.timeout)
                raw = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ""
                payload = json.loads(raw) if raw.startswith("{") else {}
                if not payload:
                    err = (proc.stderr or "empty_runner_output")[-300:]
            except Exception as exc:  # noqa: BLE001
                err = f"{type(exc).__name__}: {exc}"[:300]
    profile = project_profile(payload, username)
    result = {
        "schema": SCHEMA, "retrieved_at": now(), "input_username": username,
        "status": "ok" if profile["exists"] else ("login_required" if "login" in (payload.get("title") or "").lower() else "not_found_or_blocked"),
        "profile": profile, "error": err, "complete": False,
        "authentication": "none: public profile page via CloakBrowser stealth Chromium",
        "cookies_read": False, "raw_sha256": hashlib.sha256(json.dumps(payload, ensure_ascii=False).encode("utf-8")).hexdigest() if payload else None,
        "limitations": [
            "Public profile HTML only; posts are bounded in research_instagram_public_posts.py.",
            "Exact date joined is unavailable anonymously; use an authorized session or licensed API for About this account.",
            "Follower counts are parsed from localized display text (万/亿 approximation).",
        ],
    }
    (out / "instagram-profile-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"], "username": username,
                      "followers": profile.get("followers_text"), "name": profile.get("name")}, ensure_ascii=False))
    return 0 if profile["exists"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
