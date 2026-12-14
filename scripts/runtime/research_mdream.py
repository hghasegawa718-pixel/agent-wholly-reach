"""mdream bridge: the fastest HTML->Markdown converter (Rust core, zero deps),
run through the vendored Node + native binding. Optimized for LLM token efficiency.

Usage:
    python research_mdream.py <url>                    fetch + convert
    python research_mdream.py --html <file>            local HTML -> Markdown
    python research_mdream.py --html - < stdin         管道模式
    --json / --preset minimal|default / --format md|text

Runs on the playwright-driver Node shipped inside the skill vendor dir, so no
system Node is required.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

_THIS = Path(__file__).resolve()
_ROOT = _THIS.parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent

SCHEMA = "research-mdream-v1"


def node_exe() -> Path | None:
    cands = sorted((_SKILL_ROOT / "vendor").rglob("node.exe"))
    return cands[0] if cands else None


def mdream_entry() -> Path | None:
    p = _SKILL_ROOT / "vendor" / "node" / "mdream" / "package" / "dist" / "index.mjs"
    return p if p.is_file() else None


def health() -> dict:
    out = {"ok": bool(node_exe() and mdream_entry()),
           "node": str(node_exe()) if node_exe() else None,
           "entry": str(mdream_entry()) if mdream_entry() else None}
    if not out["ok"]:
        out["hint"] = ("vendor/node/mdream 或 vendor 内 node.exe 缺失：重新解包插件")
    return out


def convert(html: str, fmt: str = "md", preset: str = "minimal") -> dict:
    h = health()
    if not h["ok"]:
        return {"ok": False, "error": "NEED_SETUP", "health": h}
    js = (
        f"import {{ htmlToMarkdown }} from 'file:///{mdream_entry().as_posix()}';\n"
        f"import {{ readFileSync }} from 'fs';\n"
        f"const html = readFileSync(0, 'utf8');\n"
        f"process.stdout.write(htmlToMarkdown(html, {{ minimal: {json.dumps(preset == 'minimal')}, clean: true }}));"
    )
    try:
        proc = subprocess.run(
            [str(node_exe()), "--input-type=module", "-e", js],
            input=html, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=120)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "error": str(exc)}
    if proc.returncode != 0:
        return {"ok": False, "error": "mdream_failed",
                "stderr": proc.stderr[:500]}
    return {"ok": True, "content": proc.stdout, "chars": len(proc.stdout)}


def fetch(url: str, timeout: int = 30) -> bytes:
    import urllib.request
    req = urllib.request.Request(url, headers={
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/131.0 Safari/537.36"),
        "Accept": "text/html,application/xhtml+xml",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", nargs="?")
    ap.add_argument("--html", default=None, help="local HTML file ('-' for stdin)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--preset", default="minimal", choices=("minimal", "default"))
    ap.add_argument("--format", default="md", choices=("md", "text"))
    ap.add_argument("--timeout", type=int, default=30)
    args = ap.parse_args(argv)

    if not args.url and not args.html:
        ap.print_usage()
        return 2
    try:
        if args.html:
            raw = (sys.stdin.buffer.read() if args.html == "-"
                   else Path(args.html).read_bytes())
        else:
            raw = fetch(args.url, timeout=args.timeout)
        html = raw.decode("utf-8", errors="replace")
    except Exception as exc:  # noqa: BLE001
        result = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    else:
        result = convert(html, fmt=args.format, preset=args.preset)

    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif result.get("ok"):
        print(result["content"])
    else:
        print(f"error: {result.get('error')}", file=sys.stderr)
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
