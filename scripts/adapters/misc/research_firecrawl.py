"""Firecrawl self-hosted adapter — optional 4th extraction layer via REST.

Measured 2026-11-29 on self-hosted Firecrawl (5 containers, /v2/scrape):
    https://example.com                        200, 1.1s, correct title/markdown
    wikipedia RAG article                       200, 2.0s, 86,052 markdown chars
    quotes.toscrape.com/js/                     200, 1.2s, 143 chars (WEAKER than our
                                               Crawl4AI tier which gets 1,463)

So Firecrawl is not strictly better: it wins on raw static-page volume but loses on
JS-only pages. It is wired as an OPT-IN 4th tier (FIRECRAWL_URL env var), never required:
the default 3 tiers (trafilatura -> Jina -> Crawl4AI) stay the fallback chain.

Stack: API + nuq-postgres + rabbitmq + valkey, started with HOST=0.0.0.0 and
PROXY_SERVER pointing at the host proxy (host.docker.internal:7890 via --add-host).
Endpoints are /v2/*, NOT /v1/*. Licence AGPL-3.0: this adapter calls the self-hosted HTTP service;
the upstream source checkout lives separately in vendor/upstream/firecrawl for provenance/deployment
reference and is never imported into this process.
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
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-firecrawl-v1"
DEFAULT_URL = os.environ.get("FIRECRAWL_URL", "http://127.0.0.1:3002")
DEFAULT_BASE = DEFAULT_URL


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def scrape(base: str, url: str, wait_ms: int, timeout: int) -> tuple[int | None, dict, str]:
    """POST /v2/scrape. Returns (http_status, data, error)."""
    body = json.dumps({
        "url": url,
        "formats": ["markdown"],
        "waitFor": wait_ms,
    }).encode()
    req = urllib.request.Request(
        base.rstrip("/") + "/v2/scrape", data=body,
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            doc = json.loads(r.read(1_000_000).decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        raw = e.read(500).decode("utf-8", "replace")
        try:
            doc = json.loads(raw)
        except ValueError:
            return e.code, {}, raw[:150]
        return e.code, {}, str(doc.get("error") or doc.get("code") or raw[:150])
    except Exception as e:
        return None, {}, f"{type(e).__name__}: {str(e)[:90]}"

    if not doc.get("success"):
        return 200, {}, str(doc.get("error") or doc.get("code") or "unknown")
    return 200, (doc.get("data") or {}), ""


def health(base: str = DEFAULT_BASE) -> dict[str, Any]:
    """Check whether the self-hosted Firecrawl HTTP endpoint is reachable (no scraping call)."""
    result: dict[str, Any] = {"ok": False, "base": base, "runtime": "firecrawl-selfhosted-http",
                               "requires_service": True, "crawler_mode": "REST /v2/scrape"}
    try:
        req = urllib.request.Request(base.rstrip("/") + "/", method="GET")
        with urllib.request.urlopen(req, timeout=3) as r:
            result.update({"ok": True, "http_status": getattr(r, "status", 200)})
    except urllib.error.HTTPError as exc:
        # Any HTTP response proves something is listening on the endpoint; 5xx is treated as unhealthy.
        status = getattr(exc, "code", None)
        result.update({"ok": bool(status and status < 500), "http_status": status, "error": str(exc)[:120]})
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
    if not result["ok"]:
        result["hint"] = "Self-hosted stack not running. Start Docker Desktop, then from DRL root run: python scripts/runtime/firecrawl_local_stack.py --start (or set FIRECRAWL_URL/--base)."
    return result

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--health", action="store_true", help="check self-hosted Firecrawl endpoint reachability")
    ap.add_argument("--url", default=None, help="page URL to scrape")
    ap.add_argument("--output-dir", default=None)
    ap.add_argument("--base", default=DEFAULT_URL)
    ap.add_argument("--wait", type=int, default=0, help="waitFor in ms (for JS pages)")
    ap.add_argument("--timeout", type=int, default=180)
    args = ap.parse_args(argv)
    if args.health:
        print(json.dumps(health(args.base), ensure_ascii=False, indent=2))
        return 0 if health(args.base)["ok"] else 1
    if not args.url or not args.output_dir:
        ap.error("--url and --output-dir are required (or use --health)")
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    status, data, err = scrape(args.base, args.url, args.wait, args.timeout)
    markdown = str(data.get("markdown") or "")
    meta = data.get("metadata") or {}
    ok = bool(markdown)

    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if ok else "empty",
        "target": args.url,
        "base": args.base,
        "http_status": status,
        "title": meta.get("title") or "",
        "description": meta.get("description") or "",
        "status_code": meta.get("statusCode"),
        "text_chars": len(markdown),
        "items": [{
            "id": f"firecrawl:{args.url}",
            "kind": "article",
            "text": markdown[:50000],
            "title": meta.get("title") or "",
            "url": args.url,
        }] if ok else [],
        "rows_returned": 1 if ok else 0,
        "stop_reason": "OK" if ok else ("EMPTY" if status == 200 else "UNAVAILABLE"),
        "note": err,
        "authentication": "none: self-hosted with USE_DB_AUTHENTICATION=false",
        "cookies_read": False,
        "limitations": [
            "Self-host requires 5 containers (API + nuq-postgres + rabbitmq + valkey "
            "+ proxy) and ~2.6 GB of images; this adapter only calls the REST API, it "
            "does not start the stack.",
            "Endpoints are /v2/*; /v1/scrape returns 404 on this revision.",
            "On JS-only pages it can return very little (143 chars on quotes.toscrape/js "
            "vs Crawl4AI's 1,463); it is an optional 4th tier, not a replacement.",
            "AGPL-3.0: called over HTTP, source is never vendored into this package.",
        ],
    }
    (out / "firecrawl-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                "target", "text_chars", "title", "note")},
                     ensure_ascii=True))
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
