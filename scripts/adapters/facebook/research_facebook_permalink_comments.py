"""Read Facebook Page post comments anonymously via the rendered permalink.

The project previously recorded Facebook comments as unreachable because Meta retired the
Comments *plugin* (plugins/feedback.php) on 2026-02-10. That is true for the plugin. But a
Page's own post permalink still renders an inline thread for logged-out visitors.

Measured on /NASA/posts/pfbid0p1m...: 11 role=article nodes, **10 of them comments**,
gated=false, each carrying author name, body text, relative time, and a `comment_id`
(base64 of `comment:<digits>`) inside the author's profile link.

So the surface that vanished is the embed widget; the permalink thread remains. This
adapter uses a real browser because Facebook answers plain HTTP with 400.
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
from _browser_runtime import native_path, rt


import argparse
import base64
import datetime
import json
import re
from pathlib import Path
from typing import Any

SCHEMA = "research-facebook-permalink-comments-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

# author line, relative time, like count are all in innerText; the id is in the href
TIME_RE = re.compile(r"(?:\b(\d+)([smhdwy])\b|\b(Just now)\b)\s*$", re.I)


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def decode_comment_id(raw: str) -> str:
    """comment_id comes base64-encoded as 'comment:<digits>'."""
    if not raw:
        return ""
    try:
        text = base64.b64decode(raw + "=" * (-len(raw) % 4)).decode("utf-8", "replace")
    except Exception:
        return ""
    m = re.fullmatch(r"comment:(\d{6,25})", text.strip())
    return m.group(1) if m else ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="facebook Page post permalink")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default="")
    parser.add_argument("--wait-ms", type=int, default=12000)
    parser.add_argument("--scrolls", type=int, default=3)
    parser.add_argument("--headed", action="store_true")
    args = parser.parse_args(argv)

    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "playwright_required"}, ensure_ascii=True))
        return 2

    rows: list[dict[str, Any]] = []
    page_title = ""
    gated = False
    launch = {"headless": not args.headed,
              "args": ["--no-sandbox", "--disable-blink-features=AutomationControlled"]}
    source, browser_argv = rt.resolve("browser", _SKILL_ROOT)
    if source == "restricted":
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "browser_unsupported_platform"}))
        return 2
    with sync_playwright() as p:
        if browser_argv:
            launch["executable_path"] = browser_argv[0]
        elif not native_path(p.chromium.executable_path):
            print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "browser_not_found"}))
            return 2
        try:
            browser = p.chromium.launch(**launch)
        except Exception as exc:
            print(json.dumps({"schema": SCHEMA, "status": "failed",
                              "error": f"browser_launch_failed:{type(exc).__name__}"}))
            return 2
        ctx_kwargs: dict[str, Any] = {"user_agent": UA,
                                      "viewport": {"width": 1400, "height": 1400},
                                      "locale": "en-US"}
        if args.proxy:
            ctx_kwargs["proxy"] = {"server": args.proxy}
        ctx = browser.new_context(**ctx_kwargs)
        page = ctx.new_page()
        try:
            page.goto(args.url, wait_until="domcontentloaded", timeout=90000)
            page.wait_for_timeout(args.wait_ms)
            for _ in range(max(0, args.scrolls)):
                page.mouse.wheel(0, 1500)
                page.wait_for_timeout(2500)
            page_title = page.title()[:200]
            payload = page.evaluate(r"""() => {
                const gated = /log in to continue|you must log in/i
                    .test(document.body ? document.body.innerText : '');
                const out = [];
                document.querySelectorAll('[role=article]').forEach((a, i) => {
                    const label = a.getAttribute('aria-label') || '';
                    const txt = (a.innerText || '').replace(/\s+/g, ' ').trim();
                    if (!txt) return;
                    // author: first in-node profile link carrying a comment_id
                    let cid = '', author = '', profile = '';
                    const links = Array.from(a.querySelectorAll('a[href*="comment_id="]'));
                    if (links.length) {
                        const href = links[0].href;
                        const m = href.match(/comment_id=([A-Za-z0-9_\-=%]+)/);
                        if (m) cid = decodeURIComponent(m[1]);
                        profile = href.split('?')[0];
                        const pm = profile.match(/facebook\.com\/(?:people|profile\.php|[^/]+)\/(?:[^/?]+\/)?([^/?]+)/);
                        if (pm) author = pm[1].replace(/-/g, ' ');
                    }
                    // fall back to the first anchor's own text (usually the display name)
                    if (!author) {
                        const firstA = a.querySelector('a[href]');
                        if (firstA) author = (firstA.innerText || '').replace(/\s+/g, ' ').trim();
                    }
                    out.push({i, label, isComment: /comment/i.test(label), text: txt,
                              cid, author, profile});
                });
                return {gated, nodes: out};
            }""")
            gated = bool(payload.get("gated"))
            for node in payload.get("nodes") or []:
                if not node.get("isComment"):
                    continue
                text = node.get("text") or ""
                # first line is the author, trailing token is the relative time
                parts = text.split(" ")
                author = (node.get("author") or "").strip() or (parts[0] if parts else "")
                tm = TIME_RE.search(text)
                stamp = tm.group(0).strip() if tm else ""
                body = text
                if author and body.startswith(author):
                    body = body[len(author):].strip()
                if stamp and body.endswith(stamp):
                    body = body[: -len(stamp)].strip()
                cid = decode_comment_id(node.get("cid") or "")
                rows.append({
                    "id": cid or f"fb_{len(rows)}",
                    "kind": "comment",
                    "author": author,
                    "text": body[:1200],
                    "created_at": stamp,
                    "comment_id_raw": node.get("cid") or "",
                })
        except Exception as exc:
            print(json.dumps({"schema": SCHEMA, "status": "failed",
                              "error": f"{type(exc).__name__}: {str(exc)[:160]}"},
                             ensure_ascii=True))
        finally:
            ctx.close()
            browser.close()

    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if rows else ("gated" if gated else "empty"),
        "url": args.url,
        "page_title": page_title,
        "items": rows,
        "comments_returned": len(rows),
        "stop_reason": ("OK" if rows else ("LOGIN_REQUIRED" if gated else "NO_COMMENTS")),
        "browser_used": True,
        "cookies_read": False,
        "credentials_persisted": False,
        "limitations": [
            "Rendered permalink thread only; the retired Comments plugin is not used.",
            "Logged-out rendering shows a bounded first window of comments (~10), not the full tree.",
            "Facebook answers plain HTTP with 400, so a real browser engine is required.",
        ],
    }
    marker = out / "facebook-permalink-comments-result.json"
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                "comments_returned")}, ensure_ascii=True))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
