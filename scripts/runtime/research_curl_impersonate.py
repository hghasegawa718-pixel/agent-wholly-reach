"""curl-impersonate adapter - browser TLS/HTTP2 fingerprint impersonation via real curl wrapper.

Runtime: vendor/tools/curl-impersonate (upstream source clone lwthiker/curl-impersonate;
Windows x86_64 binary used here comes from the maintained lexiforest/curl-impersonate v2.5.0 release).
This is a raw HTTP tier: no JavaScript execution, no cookie jar/login by default. The URL is passed
through a temporary curl --config file so query strings with & are never interpreted by the shell.

Usage:
    python research_curl_impersonate.py <url> [--profile chrome136] [--timeout S] [--output-dir DIR] [--json]
    python research_curl_impersonate.py --health
    python awr.py run curl_impersonate <url> --json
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

_SCHEMA = "research-curl-impersonate-v1"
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


def tool_dir() -> Path | None:
    for base in _skill_roots():
        for rel in ("vendor/tools/curl-impersonate", "vendor/curl-impersonate", "vendor/bin/curl-impersonate"):
            p = base / rel
            if (p / "curl-impersonate.exe").is_file():
                return p
    return None


def profiles(tdir: Path) -> list[str]:
    return sorted(p.stem[len("curl_"):] for p in tdir.glob("curl_*.bat"))


def _version(tdir: Path) -> str:
    try:
        r = subprocess.run([str(tdir / "curl-impersonate.exe"), "--version"], capture_output=True, text=True, timeout=15)
        return (r.stdout.splitlines() or [""])[0]
    except Exception:
        return ""


def health() -> dict[str, Any]:
    tdir = tool_dir()
    if tdir is None:
        return {"ok": False, "error": "NEED_SETUP", "hint": "Missing vendor/tools/curl-impersonate/curl-impersonate.exe"}
    profs = profiles(tdir)
    ver = _version(tdir)
    return {"ok": bool(profs and ver), "runtime": str(tdir), "version": ver, "profiles": profs,
            "js": False, "note": "Raw HTTP/TLS fingerprint tier; no JavaScript rendering."}


def _extract(html: bytes) -> tuple[str, str]:
    raw = html.decode("utf-8", "replace")
    try:
        from bs4 import BeautifulSoup  # bs4 is in vendor/runtime/extract or markitdown
        soup = BeautifulSoup(raw, "html.parser")
        title = (soup.title.get_text(" ", strip=True) if soup.title else "")
        for bad in soup(["script", "style", "noscript", "template"]):
            bad.decompose()
        text = soup.get_text(" ", strip=True)
        return title, text
    except Exception:
        import re
        title = ""
        m = re.search(r"<title[^>]*>(.*?)</title>", raw, re.I | re.S)
        if m:
            title = re.sub(r"\s+", " ", m.group(1)).strip()
        text = re.sub(r"<[^>]+>", " ", raw)
        text = re.sub(r"\s+", " ", text).strip()
        return title, text


def fetch(url: str, profile: str = "chrome136", timeout: float = 30.0, max_bytes: int = 5_000_000) -> dict[str, Any]:
    tdir = tool_dir()
    if tdir is None:
        return {"ok": False, "error": "NEED_SETUP"}
    bat = tdir / f"curl_{profile}.bat"
    if not bat.is_file():
        profs = profiles(tdir)
        return {"ok": False, "error": f"unknown profile '{profile}'; available: {', '.join(profs[:12])}"}
    with tempfile.TemporaryDirectory(prefix="drl-curl-imp-") as td:
        tdir_p = Path(td)
        body_p = tdir_p / "body.bin"
        hdr_p = tdir_p / "headers.txt"
        cfg = tdir_p / "request.cfg"
        lines = [
            f"url = {json.dumps(url)}", "silent", "show-error", "location",
            f"max-time = {int(max(1, round(timeout)))}", f"max-filesize = {max(1024, int(max_bytes))}",
            f"output = {json.dumps(str(body_p))}", f"dump-header = {json.dumps(str(hdr_p))}",
        ]
        cfg.write_text("\n".join(lines) + "\n", encoding="utf-8")
        cmd = [str(bat), "--config", str(cfg)]
        try:
            proc = subprocess.run(cmd, cwd=td, capture_output=True, timeout=int(timeout) + 8)
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "TIMEOUT"}
        out = body_p.read_bytes() if body_p.exists() else b""
        hdrs = hdr_p.read_text(encoding="utf-8", errors="replace") if hdr_p.exists() else ""
        status = None
        content_type = ""
        for hline in hdrs.splitlines():
            if hline.upper().startswith("HTTP/"):
                bits = hline.split()
                if len(bits) >= 2 and bits[1].isdigit():
                    status = int(bits[1])
            elif hline.lower().startswith("content-type:"):
                content_type = hline.split(":", 1)[1].strip()
        final_url = url
        stderr = proc.stderr.decode("utf-8", "replace")[-300:].strip()
        if proc.returncode != 0 or not out:
            return {"ok": False, "error": stderr or f"curl exit {proc.returncode}", "http_status": status,
                    "content_type": content_type, "final_url": final_url, "bytes": len(out)}
        title, text = _extract(out)
        return {"ok": True, "http_status": status, "content_type": content_type, "final_url": final_url,
                "title": title, "text": text[:200000], "text_chars": len(text), "bytes": len(out), "stderr": stderr}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url_pos", nargs="?")
    ap.add_argument("--url", dest="url_opt", default=None)
    ap.add_argument("--profile", default="chrome136", help="wrapper profile, e.g. chrome136/chrome146")
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--max-bytes", type=int, default=5_000_000)
    ap.add_argument("--health", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--output-dir", default=None)
    args = ap.parse_args(argv)

    if args.health:
        h = health()
        print(json.dumps(h, ensure_ascii=False, indent=2))
        return 0 if h.get("ok") else 1
    url = args.url_pos or args.url_opt
    if not url:
        ap.print_usage()
        return 2
    tdir = tool_dir()
    if tdir is not None:
        ext = None
        for base in _skill_roots():
            p = base / "vendor/runtime/extract/Lib/site-packages"
            if (p / "bs4").is_dir():
                ext = p
                break
        if ext is not None and str(ext) not in sys.path:
            sys.path.insert(0, str(ext))
    info = fetch(url, profile=args.profile, timeout=args.timeout, max_bytes=args.max_bytes)
    items = []
    if info.get("ok"):
        items = [{"id": f"curl-impersonate:{url}", "kind": "page", "title": info.get("title", ""),
                  "url": info.get("final_url") or url, "text": info.get("text", ""),
                  "http_status": info.get("http_status"), "content_type": info.get("content_type", ""),
                  "text_chars": info.get("text_chars", 0), "bytes": info.get("bytes", 0)}]
    ver = _version(tdir) if tdir else ""
    result: dict[str, Any] = {
        "schema": _SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "ok" if items else "error",
        "runtime": str(tdir) if tdir else None, "version": ver, "profile": args.profile,
        "target": url, "text_chars": info.get("text_chars", 0),
        "items": items, "rows_returned": len(items),
        "stop_reason": "OK" if items else ("TIMEOUT" if info.get("error") == "TIMEOUT" else "ERROR"),
        "note": info.get("error") or info.get("stderr") or "",
        "limitations": ["Raw TLS/HTTP2 fingerprint impersonation only; no JavaScript execution.",
                        "No login/cookie jar configured; public pages only.",
                        "Windows wrapper profiles are browser-version-specific; retry another --profile if rejected."],
    }
    if args.output_dir:
        out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
        (out / "curl-impersonate-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif items:
        if items[0].get("title"):
            print(f"# {items[0]['title']}")
        print(items[0]["text"])
    else:
        print(f"error: {result['note']}", file=sys.stderr)
    return 0 if items else 1


if __name__ == "__main__":
    raise SystemExit(main())
