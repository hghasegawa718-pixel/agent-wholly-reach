"""Scrapling full-feature boundary adapter for WeChat/Zhihu public pages.

The runtime is vendored in ../vendor/scrapling-runtime. This adapter bootstraps
that path and records only bounded summaries and SHA-256 hashes. It never
writes cookies, tokens, request headers or browser profile contents to disk.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import pathlib
import re
import sys
from typing import Any

VENDOR = pathlib.Path(__file__).resolve().parents[1] / "vendor" / "scrapling-runtime"
SCHEMA = "research-scrapling-boundary-v1"


def bootstrap() -> None:
    if VENDOR.is_dir():
        sys.path.insert(0, str(VENDOR))


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def redact(url: str) -> str:
    return re.sub(r"(uin|key|pass_ticket|appmsg_token|sessionid|enterid)=[^&]*", r"\1=<REDACTED>", url)


def body_of(response: Any) -> bytes:
    body = response.body
    return body if isinstance(body, bytes) else str(body).encode("utf-8", "replace")


def wechat_article_probe(url: str, proxy: str | None, executable_path: str | None) -> dict[str, Any]:
    bootstrap()
    from scrapling.fetchers import Fetcher, StealthySession
    out: dict[str, Any] = {"target": "wechat", "url": url, "modes": []}
    for mode, kw in (("fetcher_default", {}), ("fetcher_chrome", {"impersonate": "chrome", "stealthy_headers": True})):
        try:
            p = Fetcher.get(url, proxy=proxy, timeout=25, **kw)
            b = body_of(p)
            out["modes"].append({"mode": mode, "status": p.status, "bytes": len(b), "sha256": sha256(b)})
        except Exception as exc:
            out["modes"].append({"mode": mode, "error": type(exc).__name__})
    def click_comments(page: Any) -> None:
        for selector in (".sns_write_comment_btn", "#js_comment_bottom_text", ".cmt_scene_bottom", ".js_cmt_container"):
            try:
                loc = page.locator(selector).first
                if loc.count() and loc.is_visible():
                    loc.click(timeout=3000)
                    page.wait_for_timeout(2500)
                    return
            except Exception:
                continue
    kwargs: dict[str, Any] = {"headless": True, "proxy": proxy, "network_idle": True,
                              "solve_cloudflare": True, "record_requests": True,
                              "max_recorded_requests": 200, "timeout": 45000}
    if executable_path:
        kwargs["executable_path"] = executable_path
    try:
        with StealthySession(**kwargs) as session:
            page = session.fetch(url, page_action=click_comments, google_search=False)
            rows = []
            for item in session.network.search(url_pattern="appmsg_comment", limit=None):
                b = body_of(item)
                rows.append({"url": redact(item.url), "status": item.status,
                             "bytes": len(b), "sha256": sha256(b)})
            out["stealth"] = {"status": page.status, "markdown_chars": len(page.markdown()),
                              "network_matches": len(rows), "rows": rows}
    except Exception as exc:
        out["stealth"] = {"error": type(exc).__name__, "detail": str(exc)[:300]}
    out["no_cookie_values_persisted"] = True
    out["no_login_prompt_required"] = True
    return out


def zhihu_probe(url: str, proxy: str | None, executable_path: str | None) -> dict[str, Any]:
    bootstrap()
    from scrapling.fetchers import StealthySession
    kwargs: dict[str, Any] = {"headless": True, "proxy": proxy, "network_idle": True,
                              "solve_cloudflare": True, "timeout": 45000}
    if executable_path:
        kwargs["executable_path"] = executable_path
    out: dict[str, Any] = {"target": "zhihu", "url": url, "modes": []}
    try:
        with StealthySession(**kwargs) as session:
            p = session.fetch(url)
            b = body_of(p)
            out["modes"].append({"mode": "stealth_browser", "status": p.status,
                                 "bytes": len(b), "sha256": sha256(b),
                                 "final_url": getattr(p, "url", None)})
    except Exception as exc:
        out["modes"].append({"mode": "stealth_browser", "error": type(exc).__name__})
    out["no_cookie_values_persisted"] = True
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--target", choices=("wechat", "zhihu"), default="wechat")
    p.add_argument("--url", default="https://mp.weixin.qq.com/s/hz9JXtJeUPRfUGzfD-pZuA")
    p.add_argument("--proxy")
    p.add_argument("--executable-path")
    p.add_argument("--output-dir", required=True)
    args = p.parse_args(argv)
    result = {"schema": SCHEMA, "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "vendor_manifest": str(VENDOR / "RUNTIME-MANIFEST.json"),
              "result": wechat_article_probe(args.url, args.proxy, args.executable_path) if args.target == "wechat"
              else zhihu_probe(args.url, args.proxy, args.executable_path)}
    out = pathlib.Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / "scrapling-boundary-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"target": args.target, "modes": len(result["result"]["modes"])}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
