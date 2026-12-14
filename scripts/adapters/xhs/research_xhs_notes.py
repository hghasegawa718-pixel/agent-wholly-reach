"""Discover and read public Xiaohongshu notes via the bundled browser bridge.

Xiaohongshu note detail pages require the xsec_token query parameter that appears
in public feed/share links. Without it the site returns a 300031 "note unavailable"
page. This helper first reads a public feed/search page to collect real note links
(with their public share tokens), then opens each note to retain visible body text
and comments. It uses only the bundled Playwright bridge and an optional explicit
proxy; it never reads cookies, tokens from the browser profile, or logs in.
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
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent
SKILL_ROOT = _SKILL_ROOT
sys.path.insert(0, str(HERE))

SCHEMA = "research-xhs-notes-v1"
NOTE_ID = re.compile(r"(?:discovery/item|explore)/([0-9a-f]{24})")
SECURITY_MARKERS = ("300012", "网络存在风险", "安全验证", "captcha", "访问异常")
LOGIN_MARKERS = ("登录后查看全部评论", "手机号登录", "扫码登录")


def _setup():
    try:
        from research_agent_reach_setup import bundled_node, runtime_environment
        return str(bundled_node()), runtime_environment()
    except (ImportError, OSError, ValueError):
        return "node", dict(__import__("os").environ)


def _browser_script(explicit=None):
    candidates = [
        explicit,
        __import__("os").environ.get("RESEARCH_PUBLIC_BROWSER_SCRIPT"),
        str(SKILL_ROOT / "assets" / "browser-bridge" / "pw.mjs"),
        str(Path.home() / ".codex" / "tools" / "pw.mjs"),
    ]
    for c in candidates:
        if c and Path(c).is_file():
            return str(Path(c).resolve())
    raise ValueError("browser_bridge_not_found")


def run_page(node, script, env, url, proxy, wait_ms, links=False, text=True, limit=20000):
    task = {
        "url": url,
        "headless": True,
        "persist": False,
        "timeout": 60000,
        "actions": [{"type": "wait", "ms": wait_ms}],
        "extract": {"text": text, "html": False, "title": True, "url": True, "links": links},
        "textLimit": limit,
        "proxy": proxy,
    }
    proc = subprocess.run(
        [node, script],
        input=json.dumps(task, ensure_ascii=False),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        env=env,
        check=False,
    )
    try:
        page = json.loads(proc.stdout)
    except json.JSONDecodeError:
        page = {"ok": False, "error": (proc.stderr or proc.stdout or "invalid JSON")[:500]}
    page["_returncode"] = proc.returncode
    return page


def discover(node, script, env, proxy, feed_url, wait_ms, limit, host="www.xiaohongshu.com"):
    page = run_page(node, script, env, feed_url, proxy, wait_ms, links=True, text=False)
    links = page.get("links") or []
    seen = {}
    for row in links:
        href = str(row.get("href") or "")
        m = NOTE_ID.search(href)
        if not m:
            continue
        qs = parse_qs(urlsplit(href).query)
        token = qs.get("xsec_token", [None])[0]
        if not token:
            continue
        note_id = m.group(1)
        if note_id not in seen:
            canonical = f"https://{host}/explore/{note_id}?xsec_token={token}&xsec_source=pc_feed"
            seen[note_id] = canonical
    return page.get("url"), list(seen.values())[:limit], page.get("title")


def read_notes(node, script, env, proxy, urls, wait_ms, text_limit):
    rows = []
    for url in urls:
        page = run_page(node, script, env, url, proxy, wait_ms, text=True, limit=text_limit)
        text = str(page.get("text") or "")
        final = str(page.get("url") or "")
        folded = f"{page.get('title','')}\n{text}".casefold()
        security = any(m.casefold() in folded for m in SECURITY_MARKERS)
        body_markers = ("编辑于", "共 ", "条评论", "#")
        has_body = any(m in text for m in body_markers) and "当前笔记暂时无法浏览" not in text
        status = (
            "access_challenge" if security else
            "note_read" if has_body else
            "login_gate" if any(m in text for m in LOGIN_MARKERS) else
            "empty"
        )
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        rows.append({
            "source_url": url,
            "final_url": final,
            "title": page.get("title"),
            "status": status,
            "characters": len(text),
            "sha256": digest,
            "text": text if status == "note_read" else text[:500],
            "returncode": page.get("_returncode"),
            "error": page.get("error"),
        })
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--feed-url", default="https://www.xiaohongshu.com/explore")
    parser.add_argument("--host", choices=("www.xiaohongshu.com", "www.rednote.com"), default="www.xiaohongshu.com", help="Public host for canonical note URLs")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--wait-ms", type=int, default=9000)
    parser.add_argument("--text-limit", type=int, default=30000)
    parser.add_argument("--proxy")
    parser.add_argument("--browser-script")
    parser.add_argument("--reuse-existing", action="store_true")
    args = parser.parse_args(argv)

    if not 1 <= args.limit <= 20:
        parser.error("--limit must be 1..20")
    if args.proxy and not re.match(r"^https?://[^\s:/]+:\d+$", args.proxy):
        parser.error("--proxy must be an http(s)://host:port URL")

    out = Path(args.output_dir).resolve()
    marker = out / "xhs-notes-result.json"
    if marker.exists() and not args.reuse_existing:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)

    node, env = _setup()
    script = _browser_script(args.browser_script)
    if not shutil.which(node) and not Path(node).is_file():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "node_not_found"}, ensure_ascii=True))
        return 2

    final_url, note_urls, feed_title = discover(
        node, script, env, args.proxy, args.feed_url, args.wait_ms, args.limit, args.host
    )
    notes = read_notes(node, script, env, args.proxy, note_urls, args.wait_ms, args.text_limit)
    read_count = sum(1 for n in notes if n["status"] == "note_read")
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "feed_url": args.feed_url,
        "feed_final_url": final_url,
        "feed_title": feed_title,
        "discovered_count": len(note_urls),
        "read_count": read_count,
        "proxy": args.proxy,
        "notes": notes,
        "automatic_retries": False,
        "limitations": [
            "Note links and public share tokens are discovered from the public feed page only.",
            "Only visible text after the declared wait is retained; no login or hidden API is used.",
            "Comment text is a bounded visible sample, not a complete reply tree.",
            "No cookie, browser profile or account token is copied into the result.",
        ],
    }
    (out / "xhs-notes-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (out / "summary.json").write_text(
        json.dumps({
            "discovered_count": len(note_urls), "read_count": read_count,
            "status": "ok" if read_count else "no_notes_read", "proxy": args.proxy,
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "discovered_count": len(note_urls), "read_count": read_count,
        "status": "ok" if read_count else "no_notes_read",
    }, ensure_ascii=True))
    return 0 if read_count else 2


if __name__ == "__main__":
    raise SystemExit(main())
