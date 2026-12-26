"""Scrapy adapter - isolated Scrapy framework crawl for one URL (optional same-domain following).

Runtime: vendor/runtime/scrapy/Lib/site-packages (isolated subprocess; no import into the main process).
Scrapy is a framework (BSD-3-Clause); this adapter runs a small generic Spider, captures each
response's status/title/text plus basic HTML length, and never executes JavaScript itself.

Usage:
    python research_scrapy.py <url> [--max-pages N] [--timeout S] [--output-dir DIR] [--json]
    python research_scrapy.py --health
    python awr.py run scrapy <url> --json
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

_SCHEMA = "research-scrapy-v1"
_THIS = Path(__file__).resolve()
_ROOT = _THIS.parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent


def _skill_roots() -> list[Path]:
    roots = [_SKILL_ROOT]
    cands = [
        _SKILL_ROOT.parent / "deep-research-loop",
        Path.home() / ".codex" / "skills" / "deep-research-loop",
        Path.home() / ".agents" / "skills" / "deep-research-loop",
    ]
    for c in cands:
        try:
            if c.exists() and c.resolve() not in [x.resolve() for x in roots]:
                roots.append(c)
        except OSError:
            pass
    return roots


def runtime_dir() -> Path | None:
    for base in _skill_roots():
        for rel in ("vendor/runtime/scrapy/Lib/site-packages", "vendor/runtime/scrapy/site-packages"):
            p = base / rel
            if p.is_dir() and (p / "scrapy").is_dir():
                return p
    return None


def _child_env(sp: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONPATH"] = str(sp) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env.setdefault("SCRAPY_SETTINGS_MODULE", "")
    return env


def _version(sp: Path) -> str:
    try:
        p = subprocess.run([sys.executable, "-X", "utf8", "-c", "import scrapy;print(scrapy.__version__)"],
                           env=_child_env(sp), capture_output=True, text=True, timeout=25)
        return p.stdout.strip() if p.returncode == 0 else ""
    except Exception:
        return ""


def health() -> dict[str, Any]:
    sp = runtime_dir()
    if sp is None:
        return {"ok": False, "error": "NEED_SETUP", "runtime": "scrapy",
                "hint": "Install isolated Scrapy runtime into vendor/runtime/scrapy/Lib/site-packages"}
    version = _version(sp)
    return {"ok": bool(version), "runtime": str(sp), "scrapy_version": version,
            "optional_js": False}


_RUNNER = r'''
from __future__ import annotations
import json, sys
from pathlib import Path
from urllib.parse import urlparse
from scrapy import Spider
from scrapy.crawler import CrawlerProcess
from scrapy.selector import Selector

url, max_pages_s, timeout_s, out_s = sys.argv[1:5]
max_pages = max(1, int(max_pages_s))
timeout = max(1.0, float(timeout_s))
out_path = Path(out_s)

class GenericPageSpider(Spider):
    name = "drl_generic_page"
    custom_settings = {
        "LOG_ENABLED": False,
        "LOG_STDOUT": False,
        "ROBOTSTXT_OBEY": False,
        "CONCURRENT_REQUESTS": 4,
        "CONCURRENT_REQUESTS_PER_DOMAIN": 2,
        "DOWNLOAD_TIMEOUT": timeout,
        "COOKIES_ENABLED": False,
        "TELNETCONSOLE_ENABLED": False,
        "MEMUSAGE_ENABLED": False,
        "RETRY_TIMES": 1,
        "REQUEST_FINGERPRINTER_IMPLEMENTATION": "2.7",
        "CLOSESPIDER_TIMEOUT": max(30, int(timeout * max_pages + 10)),
    }
    def __init__(self, url: str, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.start_urls = [url]
        self.rows = []
        self._seen = set()
        host = urlparse(url).hostname or ""
        if host:
            self.allowed_domains = [host]
    def parse(self, response):
        if response.url in self._seen:
            return
        self._seen.add(response.url)
        html = response.text or ""
        title = response.css("title::text").get(default="").strip()
        try:
            sel = Selector(text=html)
            sel.css("script, style, noscript, template").drop()
            parts = [t.strip() for t in sel.css("body *::text").getall() if t and t.strip()]
            text = " ".join(parts)
            if not text:
                text = " ".join(sel.xpath("string(.)").getall()).strip()
        except Exception:
            text = ""
        self.rows.append({
            "url": response.url,
            "status": response.status,
            "title": title,
            "text": text[:200000],
            "text_chars": len(text),
            "html_chars": len(html),
        })
        if max_pages > 1 and len(self.rows) < max_pages:
            hrefs = []
            for h in response.css("a::attr(href)").getall():
                h = (h or "").strip()
                if h and not h.startswith(("#", "javascript:", "mailto:", "tel:")):
                    hrefs.append(h)
            for h in hrefs[:25]:
                yield response.follow(h, callback=self.parse)
    def closed(self, reason):
        try:
            out_path.write_text(json.dumps({"rows": self.rows, "finish_reason": reason}, ensure_ascii=False), encoding="utf-8")
        except Exception as exc:
            out_path.write_text(json.dumps({"rows": self.rows, "finish_reason": reason, "write_error": str(exc)}, ensure_ascii=False), encoding="utf-8")

settings = {
    "LOG_ENABLED": False, "LOG_STDOUT": False, "ROBOTSTXT_OBEY": False,
    "COOKIES_ENABLED": False, "TELNETCONSOLE_ENABLED": False, "MEMUSAGE_ENABLED": False,
}
try:
    process = CrawlerProcess(settings=settings)
    process.crawl(GenericPageSpider, url=url)
    process.start()
    if not out_path.exists():
        out_path.write_text(json.dumps({"rows": [], "finish_reason": "NO_OUTPUT"}), encoding="utf-8")
except Exception as exc:
    out_path.write_text(json.dumps({"rows": [], "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False), encoding="utf-8")
    raise
'''


def run(url: str, max_pages: int = 1, timeout: float = 30.0) -> dict[str, Any]:
    sp = runtime_dir()
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    if sp is None:
        return {"ok": False, "error": "NEED_SETUP", "hint": "vendor/runtime/scrapy not installed"}
    with tempfile.TemporaryDirectory(prefix="drl-scrapy-") as td:
        runner = Path(td) / "runner.py"
        out_file = Path(td) / "out.json"
        runner.write_text(_RUNNER, encoding="utf-8")
        env = _child_env(sp)
        env["SCRAPY_SETTINGS_MODULE"] = ""
        try:
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", str(runner), url, str(max_pages), str(timeout), str(out_file)],
                cwd=td, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=max(30, int(timeout * max_pages + 20)),
            )
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "TIMEOUT", "target": url}
        try:
            data = json.loads(out_file.read_text(encoding="utf-8")) if out_file.exists() else {}
        except Exception as exc:
            return {"ok": False, "error": f"bad runner output: {exc}", "stderr": proc.stderr[-300:]}
        if proc.returncode != 0 and not data.get("rows"):
            return {"ok": False, "error": data.get("error") or f"scrapy exited {proc.returncode}", "stderr": proc.stderr[-300:]}
        rows = data.get("rows") or []
        items = [{"id": f"scrapy:{r.get('url')}", "kind": "page", "url": r.get("url"), "title": r.get("title", ""),
                  "text": r.get("text", ""), "status": r.get("status"), "text_chars": r.get("text_chars", 0),
                  "html_chars": r.get("html_chars", 0)} for r in rows]
        return {"ok": bool(items), "rows": items, "finish_reason": data.get("finish_reason"), "stderr": proc.stderr[-200:]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url_pos", nargs="?", help="page URL")
    ap.add_argument("--url", dest="url_opt", default=None)
    ap.add_argument("--health", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--output-dir", default=None)
    ap.add_argument("--max-pages", type=int, default=1)
    ap.add_argument("--timeout", type=float, default=30.0)
    args = ap.parse_args(argv)

    if args.health:
        h = health()
        print(json.dumps(h, ensure_ascii=False, indent=2))
        return 0 if h.get("ok") else 1
    url = args.url_pos or args.url_opt
    if not url:
        ap.print_usage()
        return 2
    sp = runtime_dir()
    res = run(url, max_pages=max(1, args.max_pages), timeout=args.timeout)
    items = res.get("rows", []) if res.get("ok") else []
    result: dict[str, Any] = {
        "schema": _SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "ok" if items else "empty",
        "runtime": "scrapy", "scrapy_version": _version(sp) if sp else "",
        "target": url, "max_pages": args.max_pages,
        "text_chars": sum(int(x.get("text_chars") or 0) for x in items),
        "items": items,
        "rows_returned": len(items),
        "stop_reason": "OK" if items else ("TIMEOUT" if res.get("error") == "TIMEOUT" else "EMPTY"),
        "note": res.get("error") or res.get("finish_reason") or "",
        "limitations": [
            "Scrapy does not execute JavaScript; SPA pages may return only an HTML shell.",
            "HTML-only capture; no browser interaction and no login/session unless configured externally.",
            "Optional same-domain following is bounded by --max-pages and a simple link budget.",
        ],
    }
    if args.output_dir:
        out = Path(args.output_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "scrapy-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        if items:
            for it in items:
                if it.get("title"):
                    print(f"# {it['title']}")
                print(it.get("text", ""))
        else:
            print(f"error: {result['note']}", file=sys.stderr)
    return 0 if items else 1


if __name__ == "__main__":
    raise SystemExit(main())
