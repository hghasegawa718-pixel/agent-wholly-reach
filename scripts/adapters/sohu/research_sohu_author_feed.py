#!/usr/bin/env python3
"""Sohu Video author feed reader (uid -> paginated 视频 feed items).

Why this exists
---------------
The public author page (`https://tv.sohu.com/s/follow/authorHome.html?uid=...`)
renders its feed from an XHR API:

    https://hd-pc.my.tv.sohu.com/feed/public/pc/v1/home/list?lastId=&userId=<uid>&num=10

A plain requests call to that API gets `{"name":"滑块验证","code":1}`.  Loading the
author page in CloakBrowser can produce the first JSON response as a browser
side-effect; this adapter captures that response, then tries the same in-page
session for later pages.  It is deliberately honest about the slider wall:
if the feed response cannot be observed, return status=blocked and
stop_reason=WALL_SLIDER instead of fabricating data.

The adapter uses the CloakBrowser Python venv selected by CLOAKBROWSER_PYTHON or
the standard agent-reach install location.  It never stores cookie values.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA = "research-sohu-author-feed-v1"
RUNNER = r'''
import json, sys, time
from cloakbrowser import launch

uid, wait_ms, max_pages, num, start_last = sys.argv[1:6]
wait_ms = int(wait_ms); max_pages = int(max_pages); num = int(num)
browser = launch(headless=True)
try:
    page = browser.new_page()
    captured = {"j": None}
    def on_response(resp):
        try:
            if "/feed/public/pc/v1/home/list" in resp.url and captured["j"] is None:
                captured["j"] = json.loads(resp.body().decode("utf-8", "replace"))
        except Exception:
            pass
    page.on("response", on_response)
    page.goto(f"https://tv.sohu.com/s/follow/authorHome.html?uid={uid}",
              wait_until="domcontentloaded", timeout=60000)
    time.sleep(wait_ms / 1000.0)
    if captured["j"] is None:
        # A scroll sometimes triggers the feed XHR after initial DOM is ready.
        try:
            page.mouse.wheel(0, 1200)
            time.sleep(4)
        except Exception:
            pass
    pages = []
    j = captured["j"]
    if j is not None:
        pages.append(j)
        for _ in range(max(1, max_pages) - 1):
            d = j.get("data") or {}
            last = d.get("lastId")
            if not d.get("hasmore") or not last:
                break
            url = ("https://hd-pc.my.tv.sohu.com/feed/public/pc/v1/home/list?lastId="
                   + str(last) + "&userId=" + str(uid) + "&num=" + str(num))
            try:
                txt = page.evaluate(
                    "async (u) => { const r = await fetch(u,{credentials:'include'}); return await r.text(); }", url)
                jj = json.loads(txt)
            except Exception:
                break
            if jj.get("status") != 200 or not jj.get("data"):
                break
            pages.append(jj)
            j = jj
    out = {
        "title": page.title() or "",
        "body_excerpt": (page.locator("body").inner_text() or "")[:500],
        "api_pages": pages,
    }
    print(json.dumps(out, ensure_ascii=False))
finally:
    browser.close()
'''


def find_python() -> str:
    explicit = os.environ.get("CLOAKBROWSER_PYTHON", "").strip()
    if explicit and Path(explicit).is_file():
        return explicit
    home = Path.home()
    candidates = [
        home / ".agent-reach" / "tools" / "cloakbrowser" / "venv" / "Scripts" / "python.exe",
        home / ".github" / "agent-reach" / "tools" / "cloakbrowser" / "venv" / "Scripts" / "python.exe",
        home / ".agents" / "skills" / "agent-wholly-reach" / "tools" / "cloakbrowser" / "venv" / "Scripts" / "python.exe",
        Path(r"C:\Users\hghas\.agent-reach\tools\cloakbrowser\venv\Scripts\python.exe"),
    ]
    for c in candidates:
        if c.is_file():
            return str(c)
    return ""


def extract_items(pages: list[dict]) -> list[dict]:
    out, seen = [], set()
    for page in pages:
        d = page.get("data") or {}
        for f in d.get("feeds") or []:
            key = f.get("feedId") or f.get("lastId") or f.get("anchorId")
            if key in seen:
                continue
            seen.add(key)
            c = f.get("content") or {}
            cv = c.get("content_video") or {}
            out.append({
                "id": key,
                "kind": f.get("type"),
                "title": f.get("title") or c.get("title") or cv.get("video_name") or "",
                "vid": cv.get("vid"),
                "publish_time": f.get("feedTime") or c.get("publishTime"),
                "lastId": f.get("lastId"),
                "url": (f"https://tv.sohu.com/v/{cv.get('vid')}.html" if cv.get("vid") else None),
                "text": c.get("contentText") or c.get("content") or "",
                "pic": cv.get("hor_big_pic") or cv.get("small_pic"),
            })
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--uid", default="300622406")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--max-pages", type=int, default=2)
    ap.add_argument("--num", type=int, default=10)
    ap.add_argument("--wait-ms", type=int, default=12000)
    ap.add_argument("--attempts", type=int, default=1)
    args = ap.parse_args(argv)
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    py = find_python()
    pages, note = [], ""
    if py:
        with tempfile.TemporaryDirectory(prefix="sohu-author-") as td:
            runner = Path(td) / "runner.py"
            runner.write_text(RUNNER, encoding="utf-8")
            for attempt in range(max(1, args.attempts)):
                try:
                    proc = subprocess.run([py, "-X", "utf8", str(runner), args.uid, str(args.wait_ms), str(args.max_pages), str(args.num), ""], capture_output=True, timeout=120)
                    text = proc.stdout.decode("utf-8", "replace").strip()
                    # cloakbrowser may print an update notice before JSON
                    idx = text.find('{"title"')
                    if idx < 0:
                        idx = text.find("{")
                    if idx >= 0:
                        payload = json.loads(text[idx:])
                        pages = payload.get("api_pages") or []
                        if pages:
                            note = (payload.get("title") or "")[:120]
                            break
                    note = (proc.stderr.decode("utf-8", "replace") or text)[-200:]
                except Exception as exc:  # noqa: BLE001
                    note = f"{type(exc).__name__}: {str(exc)[:120]}"
    items = extract_items(pages)
    first = pages[0] if pages else {}
    d = (first.get("data") or {}) if isinstance(first, dict) else {}
    result = {
        "schema": SCHEMA,
        "status": "ok" if items else "blocked",
        "stop_reason": None if items else "WALL_SLIDER",
        "note": note,
        "uid": args.uid,
        "pages_read": len(pages),
        "returned": len(items),
        "hasmore": d.get("hasmore") if isinstance(d, dict) else None,
        "lastId": d.get("lastId") if isinstance(d, dict) else None,
        "items": items,
    }
    (out / "sohu-author-feed-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))
    return 0 if items else 2


if __name__ == "__main__":
    raise SystemExit(main())
