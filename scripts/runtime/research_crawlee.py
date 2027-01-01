"""Crawlee adapter - Node.js Crawlee 4 (CheerioCrawler) HTTP/HTML crawl, bounded same-domain follow.

Runtime: vendor/node/crawlee/node_modules/crawlee + a Node >=22.15 executable.
Crawlee is a Node.js crawling framework (Apache-2.0). This adapter uses CheerioCrawler: static HTTP
requests + Cheerio DOM parsing, request queue, basic same-domain link following. It does not run a
browser (use crawl4ai/Scrapling/CloakBrowser for rendered pages).

Usage:
    python research_crawlee.py <url> [--max-pages N] [--timeout S] [--output-dir DIR] [--json]
    python research_crawlee.py --health
    python awr.py run crawlee <url> --json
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

_SCHEMA = "research-crawlee-v1"
_THIS = Path(__file__).resolve()
_ROOT = _THIS.parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent

if str(_SKILL_ROOT) not in sys.path:
    sys.path.insert(0, str(_SKILL_ROOT))
from agent_wholly_reach import portable_runtime as rt


def crawlee_dir() -> Path | None:
    for relative in ('vendor/node/crawlee/node_modules/crawlee', 'node_modules/crawlee'):
        package = _SKILL_ROOT / relative
        if (package / 'package.json').is_file():
            return package
    return None


def _node_exe() -> tuple[str | None, str]:
    _, argv = rt.resolve('node', _SKILL_ROOT)
    if len(argv) == 1:
        try:
            proc = subprocess.run([*argv, '--version'], capture_output=True, text=True, timeout=10)
            if proc.returncode == 0 and proc.stdout.startswith('v'):
                return argv[0], proc.stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            pass
    return None, ''


def _entry(cdir: Path) -> Path | None:
    try:
        pj = json.loads((cdir / "package.json").read_text(encoding="utf-8"))
        exp = pj.get("exports") or {}
        rel = exp.get(".", "./index.js") if isinstance(exp, dict) else "./index.js"
        if isinstance(rel, dict):
            rel = rel.get("import") or rel.get("default") or "./index.js"
        p = cdir / str(rel)
        return p if p.is_file() else (cdir / "index.js" if (cdir / "index.js").is_file() else None)
    except Exception:
        return None


def _version(cdir: Path) -> str:
    try:
        return json.loads((cdir / "package.json").read_text(encoding="utf-8")).get("version", "")
    except Exception:
        return ""


def _version_tuple(v: str) -> tuple[int, ...]:
    nums = []
    for part in v.lstrip("v").split("."):
        digits = "".join(ch for ch in part if ch.isdigit())
        nums.append(int(digits) if digits else 0)
    return tuple(nums[:3])


def health() -> dict[str, Any]:
    cdir = crawlee_dir()
    node, nv = _node_exe()
    entry = _entry(cdir) if cdir else None
    ok_node = bool(node) and _version_tuple(nv) >= (22, 15, 0)
    ok = False
    issue = "missing module, runner or compatible Node"
    if cdir and entry and ok_node and _THIS.with_name('research_crawlee_runner.mjs').is_file():
        try:
            check = subprocess.run([node, '--input-type=module', '-e',
                                    'const m = await import(process.argv[1]); '
                                    'if (typeof m.CheerioCrawler !== "function") process.exit(1)',
                                    entry.as_uri()], capture_output=True, timeout=40)
            ok = check.returncode == 0
            issue = f"Crawlee import failed (exit {check.returncode})"
        except (OSError, subprocess.TimeoutExpired) as exc:
            issue = type(exc).__name__
    return {"ok": ok, "runtime": str(cdir) if cdir else None,
            "crawlee_version": _version(cdir) if cdir else "", "node": node, "node_version": nv,
            "node_min": ">=22.15.0", "entry": str(entry) if entry else None,
            "optional_browser": False,
            "hint": None if ok else issue + ": Verify the local Crawlee 4 module and native Node >=22.15."}


def run(url: str, max_pages: int = 1, timeout: float = 30.0) -> dict[str, Any]:
    h = health()
    if not h.get("ok"):
        return {"ok": False, "error": h.get("hint") or "NEED_SETUP"}
    runner = _THIS.with_name("research_crawlee_runner.mjs")
    if not runner.is_file():
        return {"ok": False, "error": "runner missing: research_crawlee_runner.mjs"}
    with tempfile.TemporaryDirectory(prefix="drl-crawlee-") as td:
        out_file = Path(td) / "out.json"
        env = os.environ.copy()
        env["CRAWLEE_ENTRY"] = str(h["entry"])
        env["CRAWLEE_PERSIST_STORAGE"] = "false"
        env["CRAWLEE_LOG_LEVEL"] = "ERROR"
        env["PYTHONUTF8"] = "1"
        try:
            proc = subprocess.run([h["node"], str(runner), url, str(max(1, max_pages)), str(timeout), str(out_file)],
                                  cwd=td, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  timeout=max(45, int(timeout * max_pages + 20)))
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "TIMEOUT"}
        if not out_file.exists():
            return {"ok": False, "error": (proc.stderr or "")[-400:] or f"node exited {proc.returncode}"}
        try:
            data = json.loads(out_file.read_text(encoding="utf-8"))
        except Exception as exc:
            return {"ok": False, "error": f"bad result: {exc}"}
        if data.get("error"):
            return {"ok": False, "error": data["error"], "stderr": (proc.stderr or "")[-300:]}
        rows = data.get("rows") or []
        items = [{"id": f"crawlee:{r.get('url')}", "kind": "page", "url": r.get("url"), "title": r.get("title", ""),
                  "text": r.get("text", ""), "status": r.get("status"), "text_chars": r.get("text_chars", 0),
                  "html_chars": r.get("html_chars", 0)} for r in rows]
        return {"ok": bool(items), "rows": items, "finish_reason": data.get("finish_reason"), "stderr": (proc.stderr or "")[-200:]}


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
    res = run(url, max_pages=max(1, args.max_pages), timeout=args.timeout)
    items = res.get("rows", []) if res.get("ok") else []
    cdir = crawlee_dir()
    result: dict[str, Any] = {
        "schema": _SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "ok" if items else ("empty" if not res.get("error") else "error"),
        "runtime": "crawlee", "crawler": "CheerioCrawler",
        "crawlee_version": _version(cdir) if cdir else "",
        "target": url, "max_pages": args.max_pages,
        "text_chars": sum(int(x.get("text_chars") or 0) for x in items),
        "items": items, "rows_returned": len(items),
        "stop_reason": "OK" if items else "ERROR" if res.get("error") else "EMPTY",
        "note": res.get("error") or res.get("finish_reason") or "",
        "limitations": [
            "CheerioCrawler is HTTP/HTML only and does not execute JavaScript; rendered SPA pages need a browser tier.",
            "Same-domain following is bounded by --max-pages; default max-pages=1 fetches only the supplied URL.",
            "No authenticated session/proxy rotation configured by this adapter; public pages only.",
        ],
    }
    if args.output_dir:
        out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
        (out / "crawlee-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif items:
        for it in items:
            if it.get("title"):
                print(f"# {it['title']}")
            print(it.get("text", ""))
    else:
        print(f"error: {result['note']}", file=sys.stderr)
    return 0 if items else 1


if __name__ == "__main__":
    raise SystemExit(main())
