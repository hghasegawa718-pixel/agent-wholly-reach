"""MarkItDown adapter - convert local documents or one URL to Markdown via Microsoft MarkItDown.

Runtime: vendor/runtime/markitdown/Lib/site-packages (isolated subprocess).
Supports common formats installed in this vendor: PDF, DOCX, PPTX, XLSX, HTML, CSV/JSON/TXT/XML,
and URL conversion (MarkItDown's URL path). Not a JS browser; rendered-only pages need a browser tier.

Usage:
    python research_markitdown.py --file <local path> [--output-dir DIR] [--json]
    python research_markitdown.py --url <URL> [--output-dir DIR] [--json]
    python research_markitdown.py --health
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

_SCHEMA = "research-markitdown-v1"
_THIS = Path(__file__).resolve()
_ROOT = _THIS.parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent


def _skill_roots() -> list[Path]:
    roots = [_SKILL_ROOT]
    for c in (_SKILL_ROOT.parent / "deep-research-loop", Path.home() / ".codex" / "skills" / "deep-research-loop"):
        try:
            if c.exists() and c.resolve() not in [x.resolve() for x in roots]:
                roots.append(c)
        except OSError:
            pass
    return roots


def runtime_dir() -> Path | None:
    for base in _skill_roots():
        for rel in ("vendor/runtime/markitdown/Lib/site-packages", "vendor/runtime/markitdown/site-packages"):
            p = base / rel
            if p.is_dir() and (p / "markitdown").is_dir():
                return p
    return None


def _env(sp: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONPATH"] = str(sp) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    return env


def _version(sp: Path) -> str:
    try:
        p = subprocess.run([sys.executable, "-X", "utf8", "-c", "import importlib.metadata as m; print(m.version('markitdown'))"],
                           env=_env(sp), capture_output=True, text=True, timeout=25)
        return p.stdout.strip() if p.returncode == 0 else ""
    except Exception:
        return ""


def health() -> dict[str, Any]:
    sp = runtime_dir()
    if sp is None:
        return {"ok": False, "error": "NEED_SETUP", "runtime": "markitdown",
                "hint": "Install markitdown into vendor/runtime/markitdown/Lib/site-packages"}
    ver = _version(sp)
    return {"ok": bool(ver), "runtime": str(sp), "markitdown_version": ver}


_RUNNER = r'''
from __future__ import annotations
import json, sys
from markitdown import MarkItDown
kind, target, out_s = sys.argv[1:4]
md = MarkItDown(enable_plugins=False)
if kind == "url":
    res = md.convert_url(target)
else:
    res = md.convert_local(target)
text = getattr(res, "markdown", None) or getattr(res, "text_content", "") or ""
with open(out_s, "w", encoding="utf-8") as f:
    json.dump({"markdown": str(text), "title": getattr(res, "title", "") or ""}, f, ensure_ascii=False)
'''


def convert(kind: str, target: str, output_dir: str | None = None) -> dict[str, Any]:
    sp = runtime_dir()
    if sp is None:
        return {"ok": False, "error": "NEED_SETUP", "hint": "vendor/runtime/markitdown not installed"}
    if kind == "file":
        # The runner runs in a temp cwd; resolve relative file paths against the caller's cwd first.
        target = str(Path(target).expanduser().resolve())
    with tempfile.TemporaryDirectory(prefix="drl-markitdown-") as td:
        runner = Path(td) / "runner.py"
        out_file = Path(td) / "out.json"
        runner.write_text(_RUNNER, encoding="utf-8")
        try:
            proc = subprocess.run([sys.executable, "-X", "utf8", str(runner), kind, target, str(out_file)],
                                  env=_env(sp), cwd=td, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "TIMEOUT"}
        if not out_file.exists():
            return {"ok": False, "error": proc.stderr[-400:] or f"markitdown exited {proc.returncode}"}
        try:
            payload = json.loads(out_file.read_text(encoding="utf-8"))
        except Exception as exc:
            return {"ok": False, "error": f"bad result: {exc}"}
        markdown = str(payload.get("markdown") or "")
        if output_dir and markdown:
            out = Path(output_dir)
            out.mkdir(parents=True, exist_ok=True)
            (out / "document.markitdown.md").write_text(markdown, encoding="utf-8")
        return {"ok": bool(markdown), "markdown": markdown, "title": payload.get("title") or "", "version": _version(sp)}, proc.stderr[-200:]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target_pos", nargs="?", help="local file path or URL (auto-detected)")
    ap.add_argument("--file", dest="file", default=None, help="local document path")
    ap.add_argument("--url", dest="url", default=None, help="document URL")
    ap.add_argument("--health", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--output-dir", default=None)
    args = ap.parse_args(argv)

    if args.health:
        h = health()
        print(json.dumps(h, ensure_ascii=False, indent=2))
        return 0 if h.get("ok") else 1
    kind, target = None, None
    if args.file:
        kind, target = "file", args.file
    elif args.url:
        kind, target = "url", args.url
    elif args.target_pos:
        t = args.target_pos
        kind, target = ("url", t) if t.lower().startswith(("http://", "https://")) else ("file", t)
    if not target:
        ap.print_usage()
        return 2
    res, err = convert(kind, target, args.output_dir)
    items = []
    if res.get("ok"):
        items = [{"id": f"markitdown:{target}", "kind": "document", "title": res.get("title") or "",
                  "url": target if kind == "url" else Path(target).resolve().as_uri(),
                  "text": res.get("markdown", "")[:100000], "text_chars": len(res.get("markdown", ""))}]
    result: dict[str, Any] = {
        "schema": _SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "ok" if items else "error" if res.get("error") else "empty",
        "runtime": "markitdown", "markitdown_version": res.get("version", ""),
        "target": target, "target_kind": kind,
        "text_chars": items[0]["text_chars"] if items else 0,
        "items": items, "rows_returned": len(items),
        "stop_reason": "OK" if items else "ERROR" if res.get("error") else "EMPTY",
        "note": res.get("error") or "",
        "limitations": [
            "Converts documents/HTML profiles supported by installed extras; no JS rendering or anti-bot bypass.",
            "URL conversion downloads through MarkItDown's own fetcher; complex sites may need a browser tier.",
        ],
    }
    if args.output_dir:
        out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
        (out / "markitdown-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif items:
        print(items[0]["text"])
    else:
        print(f"error: {result['note']}", file=sys.stderr)
    return 0 if items else 2


if __name__ == "__main__":
    raise SystemExit(main())
