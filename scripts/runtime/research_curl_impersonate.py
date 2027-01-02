"""curl-impersonate adapter - browser TLS/HTTP2 fingerprint impersonation via real curl wrapper.

Runtime: vendor/tools/curl-impersonate (upstream source clone lwthiker/curl-impersonate;
Windows x86_64 binary used here comes from the maintained lexiforest/curl-impersonate v2.5.0 release).
This is a raw HTTP tier: no JavaScript execution, no cookie jar/login by default. The URL is passed
through a temporary curl --config file so query strings with & are never interpreted by the shell.

On Windows the vendored curl-impersonate.exe is used. On Linux/Android the same ladder
runs through Python curl_cffi when curl-impersonate is not installed.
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


def _curl_cffi():
    """Return (module, requests) for the Python TLS-impersonation backend."""
    try:
        import curl_cffi
        from curl_cffi import requests as creq
        return curl_cffi, creq
    except Exception:
        return None, None


def _python_profiles() -> list[str]:
    try:
        from typing import get_args
        from curl_cffi.requests.impersonate import BrowserTypeLiteral
        return sorted(set(get_args(BrowserTypeLiteral)))
    except Exception:
        return ["chrome"]


def health() -> dict[str, Any]:
    tdir = tool_dir()
    if tdir is not None:
        profs = profiles(tdir)
        ver = _version(tdir)
        return {"ok": bool(profs and ver), "runtime": str(tdir), "version": ver, "profiles": profs,
                "js": False, "note": "Raw HTTP/TLS fingerprint tier; no JavaScript rendering."}
    cc, _creq = _curl_cffi()
    if cc is not None:
        return {"ok": True, "runtime": "python:curl_cffi",
                "version": getattr(cc, "__version__", ""), "profiles": _python_profiles(),
                "js": False, "note": "Python curl_cffi TLS/HTTP2 impersonation backend (Linux/Android)."}
    return {"ok": False, "error": "NEED_SETUP",
            "hint": "Missing vendor/tools/curl-impersonate/curl-impersonate.exe (Windows) or Python curl_cffi (pip install curl_cffi)"}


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


def _fetch_curl_cffi(url: str, profile: str, timeout: float, max_bytes: int,
                     proxy: str | None = None) -> dict[str, Any]:
    _cc, creq = _curl_cffi()
    if creq is None:
        return {"ok": False, "error": "NEED_SETUP"}
    kwargs: dict[str, Any] = {"timeout": timeout, "impersonate": profile,
                              "allow_redirects": True, "stream": True}
    if proxy:
        kwargs["proxies"] = {"http": proxy, "https": proxy}
    try:
        response = creq.get(url, **kwargs)
    except Exception as exc:  # noqa: BLE001 - network errors are part of this tier's contract
        return {"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:200]}"}
    raw = b""
    try:
        for chunk in response.iter_content(65536):
            if not chunk:
                continue
            raw += chunk
            if len(raw) >= max_bytes:
                raw = raw[:max_bytes]
                break
        status = getattr(response, "status_code", None)
        content_type = (getattr(response, "headers", {}) or {}).get("content-type", "") or ""
        final_url = str(getattr(response, "url", url))
    finally:
        close = getattr(response, "close", None)
        if callable(close):
            close()
    if not raw:
        return {"ok": False, "error": f"empty body (HTTP {status})", "http_status": status,
                "content_type": content_type, "final_url": final_url, "bytes": 0}
    title, text = _extract(raw)
    return {"ok": True, "http_status": status, "content_type": content_type, "final_url": final_url,
            "title": title, "text": text[:200000], "text_chars": len(text), "bytes": len(raw)}


def fetch(url: str, profile: str = "chrome136", timeout: float = 30.0, max_bytes: int = 5_000_000,
          proxy: str | None = None) -> dict[str, Any]:
    tdir = tool_dir()
    if tdir is None:
        if _curl_cffi()[1] is None:
            return {"ok": False, "error": "NEED_SETUP"}
        return _fetch_curl_cffi(url, profile, timeout, max_bytes, proxy=proxy)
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
    ap.add_argument("--proxy", default="", help="HTTP(S) proxy for retries")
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
    info = fetch(url, profile=args.profile, timeout=args.timeout, max_bytes=args.max_bytes,
                 proxy=args.proxy or None)
    if not info.get("ok") and info.get("error") and "impersonate" in str(info.get("error")).lower():
        # Unknown/stale profile names (e.g. chrome136 on an older curl_cffi) degrade to chrome.
        info = fetch(url, profile="chrome", timeout=args.timeout, max_bytes=args.max_bytes,
                     proxy=args.proxy or None)
    items = []
    if info.get("ok"):
        items = [{"id": f"curl-impersonate:{url}", "kind": "page", "title": info.get("title", ""),
                  "url": info.get("final_url") or url, "text": info.get("text", ""),
                  "http_status": info.get("http_status"), "content_type": info.get("content_type", ""),
                  "text_chars": info.get("text_chars", 0), "bytes": info.get("bytes", 0)}]
    if tdir:
        run_label = str(tdir)
        ver = _version(tdir)
    else:
        _cc, _creq = _curl_cffi()
        run_label = "python:curl_cffi" if _creq is not None else None
        ver = getattr(_cc, "__version__", "") if _cc is not None else ""
    result: dict[str, Any] = {
        "schema": _SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "ok" if items else "error",
        "runtime": run_label, "version": ver, "profile": args.profile,
        "target": url, "text_chars": info.get("text_chars", 0),
        "items": items, "rows_returned": len(items),
        "stop_reason": "OK" if items else ("TIMEOUT" if info.get("error") == "TIMEOUT" else "ERROR"),
        "note": info.get("error") or info.get("stderr") or "",
        "limitations": ["Raw TLS/HTTP2 fingerprint impersonation only; no JavaScript execution.",
                        "No login/cookie jar configured; public pages only.",
                        "Profiles are browser-version-specific; retry another --profile if rejected.",
                        "Linux/Android uses Python curl_cffi when the Windows wrapper is absent."],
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
