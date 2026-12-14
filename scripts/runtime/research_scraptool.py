"""scrapper-tool bridge: curl-cffi TLS-impersonation ladder for protected pages.

Wraps the vendored scrapper-tool (MIT) — its `http.vendor_client` and the
IMPERSONATE_LADDER retry walk — as a CLI tier. This is the HTTP fingerprint layer
between plain fetch and the full browser tiers.

Usage:
    python research_scraptool.py <url>                 fetch with the impersonation ladder
    python research_scraptool.py <url> --json          JSON envelope (body + vendor + hops)
    python research_scraptool.py --health              check vendored readiness
    --timeout N  --max-bytes N  --no-ladder            single-shot first vendor

Never reads cookies, tokens or browser profiles; it only varies the TLS/browser
fingerprint per hop.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_THIS = Path(__file__).resolve()
_ROOT = _THIS.parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent

for _sub in ("runtime/crawl4ai", "runtime/extract", "runtime/scrapling",
             "browseruse-runtime"):
    _sp = _SKILL_ROOT / "vendor" / _sub / "Lib" / "site-packages"
    if _sp.is_dir() and str(_sp) not in sys.path:
        sys.path.insert(0, str(_sp))
if str(_SKILL_ROOT / "vendor" / "runtime" / "scrapling") not in sys.path:
    sys.path.insert(0, str(_SKILL_ROOT / "vendor" / "runtime" / "scrapling"))

SCHEMA = "research-scraptool-v1"


def health() -> dict:
    out = {"ok": True, "runtime": str(_SKILL_ROOT / "vendor" / "runtime" / "crawl4ai")}
    try:
        import scrapper_tool
        from scrapper_tool import http, ladder
        out["vendors"] = getattr(ladder, "IMPERSONATE_LADDER", [])[:6]
    except Exception as exc:  # noqa: BLE001
        out["ok"] = False
        out["error"] = f"scrapper_tool import failed: {exc}"
    return out


def fetch(url: str, timeout: int = 60, max_bytes: int = 5 * 1024 * 1024,
          no_ladder: bool = False) -> dict:
    h = health()
    if not h["ok"]:
        return {"ok": False, "error": h.get("error"), "health": h}
    import asyncio
    from scrapper_tool import http

    async def _run() -> dict:
        async with http.vendor_client(timeout=timeout,
                                      use_curl_cffi=True) as client:
            resp = await http.request_with_retry(
                client, "GET", url, max_attempts=1 if no_ladder else 3)
            body = resp.content[:max_bytes]
            text = body.decode(resp.encoding or "utf-8", errors="replace")
            return {"ok": True, "url": str(resp.url), "status": resp.status_code,
                    "text": text, "chars": len(text)}

    try:
        return asyncio.run(_run())
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", nargs="?")
    ap.add_argument("--health", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--timeout", type=int, default=60)
    ap.add_argument("--max-bytes", type=int, default=5 * 1024 * 1024)
    ap.add_argument("--no-ladder", action="store_true")
    args = ap.parse_args(argv)

    if args.health:
        print(json.dumps(health(), ensure_ascii=False, indent=2))
        return 0 if health()["ok"] else 1
    if not args.url:
        ap.print_usage()
        return 2

    result = fetch(args.url, timeout=args.timeout, max_bytes=args.max_bytes,
                   no_ladder=args.no_ladder)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif result.get("ok"):
        print(result["text"][:args.max_bytes])
    else:
        print(f"error: {result.get('error')}", file=sys.stderr)
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
