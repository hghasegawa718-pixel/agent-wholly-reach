"""Readable-content extraction with the vendored extract-runtime (trafilatura +
markdown-this stack). Offline-first: HTML in -> clean Markdown out.

Usage:
    python research_extract.py <url>                     fetch + extract to Markdown
    python research_extract.py --html <file.html>        extract a local HTML file
    python research_extract.py --html - < stdin          extract HTML from stdin
    --format md|text                                     output format (default md)
    --json                                               machine-readable JSON envelope

The extract-runtime lives at vendor/runtime/extract (pure-Python wheels, Python 3.10+),
so this script runs with zero pip installs. It never executes page JavaScript and never
reads cookies or credentials; it is a plain fetch + readability extraction tier.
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

_EXTRACT = _SKILL_ROOT / "vendor" / "runtime" / "extract" / "Lib" / "site-packages"
if _EXTRACT.is_dir() and str(_EXTRACT) not in sys.path:
    sys.path.insert(0, str(_EXTRACT))
_VENDOR = _SKILL_ROOT / "vendor" / "runtime" / "scrapling"
if _VENDOR.is_dir() and str(_VENDOR) not in sys.path:
    sys.path.insert(0, str(_VENDOR))



def health() -> dict:
    """Vendored runtime readiness (JSON-friendly)."""
    deps = []
    try:
        import trafilatura  # noqa: F401
        deps.append({"module": "trafilatura", "ok": True})
    except Exception as exc:  # noqa: BLE001
        deps.append({"module": "trafilatura", "ok": False, "error": str(exc)[:120]})
    try:
        import readability  # noqa: F401
        deps.append({"module": "readability", "ok": True})
    except Exception as exc:  # noqa: BLE001
        deps.append({"module": "readability", "ok": False, "error": str(exc)[:120]})
    ok = all(d["ok"] for d in deps)
    return {"ok": ok, "deps": deps,
            "hint": None if ok else "vendor runtime 缺包：重新解包插件"}

SCHEMA = "research-extract-v1"


def fetch(url: str, timeout: int = 30) -> bytes:
    """Plain GET with a browser-ish UA. No cookies, no auth, no JS."""
    import urllib.request
    req = urllib.request.Request(url, headers={
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/131.0 Safari/537.36"),
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def extract(html: str | bytes, url: str | None = None,
            fmt: str = "md", favor_precision: bool = True) -> tuple[str, str]:
    """Extract readable content. Returns (title, content)."""
    import trafilatura
    if isinstance(html, bytes):
        try:
            html = html.decode("utf-8")
        except UnicodeDecodeError:
            import charset_normalizer
            html = str(charset_normalizer.from_bytes(html).best())
    kw = dict(favor_precision=favor_precision,
              include_comments=False, include_tables=True,
              output_format="markdown" if fmt == "md" else "txt")
    if url:
        kw["url"] = url
    content = trafilatura.extract(html, **kw) or ""
    title = ""
    try:
        import trafilatura.metadata as tmeta
        doc = tmeta.extract_metadata(html)
        title = (doc.title or "").strip()
    except Exception:  # noqa: BLE001
        pass
    # de-duplicate: trafilatura may emit the h1 heading that equals the title
    if title and content:
        first = content.splitlines()[0].lstrip("# ").strip()
        if first and (first == title or title.startswith(first[:20])):
            content = "\n".join(content.splitlines()[1:]).lstrip("\n")
    return title, content


def extract_markdown_this(url: str) -> tuple[str, str, str]:
    """Convenience layer: URL -> (title, markdown, fallback_text). Handles
    GitHub repos and arXiv pages natively."""
    from markdown_this import extract_main_content
    title, md, fallback, _ = extract_main_content(url)
    return title or "", md or "", fallback or ""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", nargs="?", help="URL to fetch and extract")
    ap.add_argument("--html", default=None, help="local HTML file ('-' for stdin)")
    ap.add_argument("--format", choices=("md", "text"), default="md")
    ap.add_argument("--json", action="store_true", help="JSON envelope")
    ap.add_argument("--health", action="store_true")
    ap.add_argument("--timeout", type=int, default=30)
    ap.add_argument("--precision", action="store_true", default=True,
                    help="favor precision over recall (default on)")
    ap.add_argument("--recall", action="store_true",
                    help="favor recall (longer, noisier output)")
    args = ap.parse_args(argv)
    if args.health:
        print(json.dumps(health(), ensure_ascii=False, indent=2))
        return 0 if health()["ok"] else 1

    title, content = "", ""
    err = None
    try:
        if args.html:
            raw = (sys.stdin.buffer.read() if args.html == "-"
                   else Path(args.html).read_bytes())
            title, content = extract(raw, fmt=args.format,
                                     favor_precision=not args.recall)
        elif args.url:
            raw = fetch(args.url, timeout=args.timeout)
            if args.format == "md":
                try:
                    title, content, fallback = extract_markdown_this(args.url)
                    if not content and fallback:
                        content = fallback
                except Exception:  # noqa: BLE001
                    pass
            if not content:
                title, content = extract(raw, url=args.url, fmt=args.format,
                                         favor_precision=not args.recall)
        else:
            ap.print_usage()
            return 2
    except Exception as exc:  # noqa: BLE001
        err = f"{type(exc).__name__}: {exc}"

    if args.json:
        print(json.dumps({"ok": not err, "error": err,
                          "title": title, "content": content,
                          "chars": len(content)}, ensure_ascii=False))
    else:
        if err:
            print(f"error: {err}", file=sys.stderr)
            return 1
        if title:
            print(f"# {title}\n")
        print(content)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
