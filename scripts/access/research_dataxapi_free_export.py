#!/usr/bin/env python3
"""DataXAPI free first-page comment export across Douyin / XHS / Instagram / WeChat Channels.

Reuses AWR's vendored Scrapling real-Chrome session and its embedded
Turnstile solver (`StealthySession._cloudflare_solver`) to tick the inline
widget on dataxapi.com free-tool pages, submits the page's own form, and
parses the dynamic result table.  Free quota: first page (platform-dependent
up to 20/30/80/100 comments), 3 exports/IP/day, no account/login.
```
--from-text out.json   # offline reparse of a saved probe {"text": "..."} or plain text
```
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA = "research-dataxapi-free-export-v1"
PLATFORMS = {
    "wechat_channels": "https://dataxapi.com/tools/wechat-channels-comment-export/",
    "xiaohongshu": "https://dataxapi.com/tools/xiaohongshu-comment-export/",
    "douyin": "https://dataxapi.com/tools/douyin-comment-export/",
    "instagram": "https://dataxapi.com/tools/instagram-comment-export/",
}


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _scrapling_vendor() -> Path | None:
    for c in (Path(__file__).resolve().parents[2] / "vendor" / "runtime" / "scrapling",
              Path.home() / ".codex" / "skills" / "deep-research-loop" / "vendor" / "runtime" / "scrapling",
              Path.home() / ".agents" / "skills" / "deep-research-loop" / "vendor" / "runtime" / "scrapling"):
        if (c / "scrapling").is_dir():
            return c
    return None


def _num(v: Any) -> Any:
    if isinstance(v, (int, float)):
        return v
    s = str(v or "").replace(",", "").strip()
    return int(s) if s.isdigit() else (s or None)


def parse_result_text(text: str) -> dict[str, Any]:
    """Parse DataXAPI dynamic result block: 'The first N comments' + table."""
    out: dict[str, Any] = {"rows": [], "count": 0, "summary": "", "fetched_from_page": None, "header": None}
    t = text or ""
    m = re.search(r"The first (\d+) comments\n", t)
    if not m:
        return out
    block = t[m.start():]
    end = block.find("Download CSV")
    if end > 0:
        block = block[:end]
    lines = block.splitlines()
    hdr_i = None
    headers: list[str] = []
    for i, line in enumerate(lines):
        if "\t" not in line:
            continue
        cols = [c.strip() for c in line.split("\t")]
        if cols and cols[0] in ("Commenter", "Username"):
            hdr_i = i; headers = cols; break
    if hdr_i is None:
        out["summary"] = block[:2000]
        return out
    rows: list[dict[str, Any]] = []
    for line in lines[hdr_i + 1:]:
        if not line.strip() or line.startswith("Source:"):
            break
        parts = line.split("\t")
        if len(parts) < len(headers):
            continue
        rec: dict[str, Any] = {}
        for h, v in zip(headers, parts):
            key = {"Commenter": "name", "Username": "name", "Comment": "text", "Time (UTC)": "published_at",
                   "Likes": "likes", "Replies": "replies", "IP location": "location"}.get(h, h)
            rec[key] = _num(v) if key in ("likes", "replies") else v.strip()
        rows.append(rec)
    fm = re.search(r"fetched ([0-9\- :]+UTC)", block)
    out.update({"rows": rows, "count": len(rows), "header": headers, "summary": block[:hdr_i].strip(),
                "fetched_from_page": fm.group(1) if fm else None})
    return out


def run_browser(platform: str, link: str, timeout: int = 150) -> dict[str, Any]:
    tool_url = PLATFORMS.get(platform)
    if not tool_url:
        return {"status": "UNKNOWN_PLATFORM", "rows": [], "count": 0}
    vendor = _scrapling_vendor()
    if vendor is None:
        return {"status": "SCRAPLING_UNAVAILABLE", "rows": [], "count": 0}
    if str(vendor) not in sys.path:
        sys.path.insert(0, str(vendor))
    from scrapling.fetchers import StealthySession
    cap: dict[str, Any] = {"text": "", "errors": [], "turnstile_token_len": 0}
    ref: dict[str, Any] = {}

    def action(page):
        try:
            page.bring_to_front()
            inp = page.locator('input[name="query"]')
            inp.click(); inp.fill(link)
            page.wait_for_timeout(7000)
            session = ref.get("s")
            if session is not None and hasattr(session, "_cloudflare_solver"):
                try:
                    session._cloudflare_solver(page)
                except Exception as exc:  # noqa: BLE001
                    cap["errors"].append("solver:" + type(exc).__name__ + ":" + str(exc)[:180])
            token = ""
            for _ in range(12):
                page.wait_for_timeout(1500)
                token = page.evaluate("() => document.querySelector('[name=\"cf-turnstile-response\"]')?.value || ''")
                if token:
                    break
            cap["turnstile_token_len"] = len(token)
            if not token:
                cap["text"] = page.inner_text("body"); return
            page.locator('button[type="submit"]').first.click()
            for _ in range(14):
                page.wait_for_timeout(2500)
                rows = page.locator('[data-fx="table"] tbody tr').count()
                if rows > 0:
                    cap["rows_dom"] = rows; break
            cap["text"] = page.inner_text("body")
        except Exception as exc:  # noqa: BLE001
            cap["errors"].append(type(exc).__name__ + ":" + str(exc)[:240])

    try:
        with StealthySession(headless=False, real_chrome=True, record_requests=True) as session:
            ref["s"] = session
            try:
                session.fetch(tool_url, solve_cloudflare=True, page_action=action)
            except Exception as exc:  # noqa: BLE001
                cap["errors"].append("fetch:" + type(exc).__name__ + ":" + str(exc)[:200])
    except Exception as exc:  # noqa: BLE001
        return {"status": "BROWSER_FAILED", "rows": [], "count": 0, "error": type(exc).__name__ + ":" + str(exc)[:240]}
    parsed = parse_result_text(cap.get("text") or "")
    if parsed["rows"]:
        return {"status": "ok", "platform": platform, "tool_url": tool_url, **parsed,
                "rows_dom": cap.get("rows_dom"), "turnstile_token_len": cap.get("turnstile_token_len"),
                "errors": cap["errors"], "method": "awr_scrapling_real_chrome+_cloudflare_solver+form_submit",
                "page_text_excerpt": (cap.get("text") or "")[:1200]}
    return {"status": "HUMAN_CHECK_REQUIRED" if not cap.get("turnstile_token_len") else "EXPORT_NO_ROWS",
            "platform": platform, "tool_url": tool_url, "rows": [], "count": 0,
            "turnstile_token_len": cap.get("turnstile_token_len"), "rows_dom": cap.get("rows_dom"),
            "errors": cap["errors"], "page_text_excerpt": (cap.get("text") or "")[:1200]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--platform", choices=sorted(PLATFORMS), default="douyin")
    ap.add_argument("--link", default="", help="post/video/note link or id (required for browser mode)")
    ap.add_argument("--from-text", default="", help="offline parse a saved page text JSON/plain text instead of launching browser")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--timeout", type=int, default=150)
    args = ap.parse_args(argv)
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    if args.from_text:
        raw = Path(args.from_text).read_text(encoding="utf-8", errors="replace")
        try:
            j = json.loads(raw)
            text = j.get("text") or ""
        except Exception:  # noqa: BLE001
            text = raw
        parsed = parse_result_text(text)
        result = {"schema": SCHEMA, "retrieved_at": _now(), "mode": "from_text", "platform": args.platform,
                  "source_text": str(args.from_text), "status": "ok" if parsed["rows"] else "NO_ROWS", **parsed}
    else:
        if not args.link:
            raise SystemExit("--link required in browser mode")
        res = run_browser(args.platform, args.link, args.timeout)
        result = {"schema": SCHEMA, "retrieved_at": _now(), "mode": "browser", "link": args.link, **res}
    (out / "dataxapi-free-export-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "platform": args.platform, "status": result["status"], "count": result.get("count", 0),
                      "method": result.get("method"), "turnstile_token_len": result.get("turnstile_token_len")}, ensure_ascii=False))
    return 0 if result["status"] == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
