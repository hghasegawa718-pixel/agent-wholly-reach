#!/usr/bin/env python3
"""DataXAPI free WeChat Channels comment export (first page, up to 30).

Provider: https://dataxapi.com/tools/wechat-channels-comment-export/
Public contract (2026-12): free, no login, 3 exports/day/IP; internally
  POST https://api.dataxapi.com/internal/tools/free/wechat-channels-comment-export
  step=pass   {human_token: <Cloudflare Turnstile token>}  -> human_pass
  step=export {link: <share link/id>, human_pass}           -> comments

The form's Turnstile human_token is mandatory.  Browser mode reuses AWR's
vendored Scrapling real-Chrome session plus its embedded-Turnstile solver
(`StealthySession._cloudflare_solver`), fills the form, submits it, and
parses the first-page result table.  API mode accepts a browser/Turnstile
token or human_pass directly.  No token -> no fabricated rows.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA = "research-wechat-channels-dataxapi-free-v1"
BASE = "https://api.dataxapi.com/internal/tools/free/wechat-channels-comment-export"
LIMITS = "free first page up to 30 comments; 3 exports/day per network address (no sign-in); paid continuation $0.0200/page ~24"


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _post(payload: dict[str, Any], timeout: int) -> tuple[int | None, dict[str, Any], str | None]:
    import requests
    try:
        r = requests.post(BASE, json=payload, timeout=timeout, headers={
            "Accept": "application/json", "Origin": "https://dataxapi.com",
            "Referer": "https://dataxapi.com/tools/wechat-channels-comment-export/",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
        })
        try:
            body = r.json()
        except Exception:  # noqa: BLE001
            body = {"raw": r.text[:500]}
        return r.status_code, body if isinstance(body, dict) else {"raw": body}, None
    except Exception as exc:  # noqa: BLE001
        return None, {}, f"{type(exc).__name__}: {exc}"[:240]


def normalize_export(data: dict[str, Any]) -> dict[str, Any]:
    comments = data.get("comments") if isinstance(data.get("comments"), list) else []
    rows: list[dict[str, Any]] = []
    for c in comments:
        if not isinstance(c, dict):
            continue
        rows.append({
            "comment_id": c.get("comment_id") or c.get("id"),
            "name": c.get("name") or c.get("nickname") or c.get("user_name"),
            "text": c.get("text") or c.get("content"),
            "published_at": c.get("published_at") or c.get("time") or c.get("publish_time"),
            "likes": c.get("likes") or c.get("like_count"),
            "replies": c.get("replies") or c.get("reply_count"),
            "location": c.get("location") or c.get("ip_location"),
        })
    video = {k: data.get(k) for k in ("video_id", "id", "title", "author", "url", "comment_count", "fetched_at", "kept", "day_spent")
             if k in data}
    return {"rows": rows, "video": video, "count": len(rows)}


def _scrapling_vendor() -> Path | None:
    cands = [Path(__file__).resolve().parents[2] / "vendor" / "runtime" / "scrapling",
             Path.home() / ".codex" / "skills" / "deep-research-loop" / "vendor" / "runtime" / "scrapling",
             Path.home() / ".agents" / "skills" / "deep-research-loop" / "vendor" / "runtime" / "scrapling"]
    for c in cands:
        if (c / "scrapling").is_dir():
            return c
    return None


def parse_result_text(text: str) -> dict[str, Any]:
    """Parse the dynamic DataXAPI result table out of page.inner_text()."""
    rows: list[dict[str, Any]] = []
    m = re.search(r"The first (\d+) comments\n", text or "")
    start = m.start() if m else (text or "").find("Commenter\tComment\tTime (UTC)\tLikes\tIP location")
    if start < 0:
        return {"rows": rows, "count": 0, "result_text": ""}
    block = (text or "")[start:]
    lines = block.splitlines()
    try:
        hdr = next(i for i, l in enumerate(lines) if l.strip() == "Commenter\tComment\tTime (UTC)\tLikes\tIP location")
    except StopIteration:
        return {"rows": rows, "count": 0, "result_text": block[:2000]}
    for line in lines[hdr + 1:]:
        if not line.strip():
            break
        if line.startswith("Source:") or line.startswith("Download CSV"):
            break
        parts = line.split("\t")
        if len(parts) < 5:
            continue
        rows.append({"name": parts[0].strip(), "text": parts[1].strip(),
                     "published_at": parts[2].strip(), "likes": int(parts[3]) if parts[3].strip().isdigit() else parts[3].strip(),
                     "location": parts[4].strip()})
    end = block.find("Source: DataXAPI")
    summary = block[:end].strip() if end > 0 else ""
    return {"rows": rows, "count": len(rows), "result_text": summary,
            "fetched_from_page": re.search(r"fetched ([0-9\- :]+UTC)", block).group(1) if re.search(r"fetched ([0-9\- :]+UTC)", block) else None}


def run_browser(link: str, timeout: int) -> dict[str, Any]:
    """Reuse AWR vendor Scrapling real-Chrome + _cloudflare_solver on the free tool page."""
    vendor = _scrapling_vendor()
    if vendor is None:
        return {"status": "SCRAPLING_UNAVAILABLE", "rows": [], "count": 0, "error": "vendor/runtime/scrapling not found"}
    if str(vendor) not in sys.path:
        sys.path.insert(0, str(vendor))
    from scrapling.fetchers import StealthySession
    url = "https://dataxapi.com/tools/wechat-channels-comment-export/"
    cap: dict[str, Any] = {"rows": [], "count": 0, "result_text": "", "page_errors": []}
    ref: dict[str, Any] = {}
    def action(page):
        try:
            page.bring_to_front()
            inp = page.locator('input[name="query"]')
            inp.click(); inp.fill(link)
            page.wait_for_timeout(7000)
            # Reuse the vendored Scrapling embedded-Turnstile solver (checkbox click).
            session = ref.get("s")
            if session is not None and hasattr(session, "_cloudflare_solver"):
                try:
                    session._cloudflare_solver(page)
                except Exception as exc:  # noqa: BLE001
                    cap["page_errors"].append("solver:" + type(exc).__name__ + ":" + str(exc)[:180])
            token = ""
            for i in range(12):
                page.wait_for_timeout(1500)
                token = page.evaluate("() => document.querySelector('[name=\"cf-turnstile-response\"]')?.value || ''")
                if token:
                    break
            cap["turnstile_token_len"] = len(token)
            if not token:
                cap["text"] = page.inner_text("body")
                return
            page.locator('button[type="submit"]').first.click()
            for j in range(12):
                page.wait_for_timeout(2500)
                rows = page.locator('[data-fx="result"] [data-fx="table"] tbody tr, [data-fx="table"] tbody tr').count()
                if rows > 0:
                    cap["text"] = page.inner_text("body")
                    cap["rows_count_dom"] = rows
                    break
            if "text" not in cap:
                cap["text"] = page.inner_text("body")
                cap["rows_count_dom"] = page.locator('[data-fx="table"] tbody tr').count()
        except Exception as exc:  # noqa: BLE001
            cap["page_errors"].append(type(exc).__name__ + ":" + str(exc)[:240])
    try:
        with StealthySession(headless=False, real_chrome=True, record_requests=True) as session:
            ref["s"] = session
            try:
                session.fetch(url, solve_cloudflare=True, page_action=action)
            except Exception as exc:  # noqa: BLE001
                cap["page_errors"].append("fetch:" + type(exc).__name__ + ":" + str(exc)[:200])
    except Exception as exc:  # noqa: BLE001
        return {"status": "BROWSER_FAILED", "rows": [], "count": 0, "error": type(exc).__name__ + ":" + str(exc)[:240]}
    parsed = parse_result_text(cap.get("text") or "")
    if parsed["rows"]:
        return {"status": "ok", "rows": parsed["rows"], "count": parsed["count"],
                "result_text": parsed.get("result_text"), "fetched_from_page": parsed.get("fetched_from_page"),
                "turnstile_token_len": cap.get("turnstile_token_len"), "rows_count_dom": cap.get("rows_count_dom"),
                "page_errors": cap["page_errors"], "method": "awr_scrapling_real_chrome+_cloudflare_solver+form_submit",
                "page_text_excerpt": (cap.get("text") or "")[:1200]}
    return {"status": "HUMAN_CHECK_REQUIRED" if not cap.get("turnstile_token_len") else "EXPORT_NO_ROWS",
            "rows": [], "count": 0, "turnstile_token_len": cap.get("turnstile_token_len"),
            "rows_count_dom": cap.get("rows_count_dom"), "page_errors": cap["page_errors"],
            "page_text_excerpt": (cap.get("text") or "")[:1200]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["browser", "api"], default="browser",
                    help="browser: AWR Scrapling real Chrome + _cloudflare_solver + form submit; api: direct two-step API with human token/pass")
    ap.add_argument("--link", required=True, help="weixin.qq.com/sph/... share link or numeric video id")
    ap.add_argument("--human-token", default="", help="Turnstile token from browser/other solver (step=pass)")
    ap.add_argument("--human-pass", default="", help="human_pass returned by a previous step=pass")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--timeout", type=int, default=30)
    args = ap.parse_args(argv)
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    if args.mode == "browser":
        browser_result = run_browser(args.link, args.timeout)
        result = {"schema": SCHEMA, "retrieved_at": _now(), "link": args.link, "mode": "browser",
                  "authentication": "none: DataXAPI free export first page; AWR Scrapling real Chrome + embedded Turnstile solver",
                  "free_limits": LIMITS, "complete": False, "paid_calls": 0, **browser_result}
        (out / "wechat-dataxapi-free-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "mode": "browser", "status": result["status"], "count": result.get("count", 0),
                          "method": result.get("method"), "turnstile_token_len": result.get("turnstile_token_len")}, ensure_ascii=False))
        return 0 if result["status"] == "ok" else 2
    result: dict[str, Any] = {"schema": SCHEMA, "retrieved_at": _now(), "link": args.link, "mode": "api",
                              "authentication": "none: DataXAPI free export (first page; Turnstile human check required)",
                              "free_limits": LIMITS, "complete": False, "rows": [], "api": {}, "paid_calls": 0}
    hp = args.human_pass.strip()
    if not hp:
        if not args.human_token.strip():
            result.update({"status": "HUMAN_CHECK_REQUIRED", "error": "No Turnstile human_token/human_pass supplied; free endpoint rejects empty token (human_check_failed).",
                           "notes": ["Use AWR Scrapling/CloakBrowser to load the tool page: inline Turnstile token was empty in tests.",
                                     "Or configure AWR CaptchaSolver (2captcha/anticaptcha/capmonster) and pass its Turnstile token as --human-token."]})
            (out / "wechat-dataxapi-free-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps({"schema": SCHEMA, "status": result["status"]}, ensure_ascii=False)); return 2
        st, body, err = _post({"step": "pass", "human_token": args.human_token.strip()}, args.timeout)
        result["api"]["pass"] = {"http_status": st, "body": body, "error": err}
        hp = str((body.get("data") or {}).get("human_pass") or "") if isinstance(body, dict) else ""
        if not hp:
            result.update({"status": "HUMAN_CHECK_FAILED", "error": (body.get("reason") if isinstance(body, dict) else None) or err or "no human_pass in response"})
            (out / "wechat-dataxapi-free-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps({"schema": SCHEMA, "status": result["status"], "error": result["error"]}, ensure_ascii=False)); return 2
    st, body, err = _post({"step": "export", "link": args.link, "human_pass": hp}, args.timeout)
    result["api"]["export"] = {"http_status": st, "body": body, "error": err}
    if st == 200 and isinstance(body, dict) and (body.get("code") in (None, "ok", 0, "0")):
        norm = normalize_export(body.get("data") or {})
        result.update({"status": "ok", "rows": norm["rows"], "count": norm["count"], "video": norm["video"]})
    else:
        result.update({"status": "EXPORT_FAILED", "error": (body.get("reason") if isinstance(body, dict) else None) or err or f"http_{st}"})
    (out / "wechat-dataxapi-free-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"], "count": result.get("count", 0)}, ensure_ascii=False))
    return 0 if result["status"] == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
