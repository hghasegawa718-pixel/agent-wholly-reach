#!/usr/bin/env python3
"""Read public gallery/post METADATA from 100+ sites via vendored gallery-dl.

gallery-dl (mikf, 20k star, PyPI, GPL-2.0) is invoked as a SEPARATE PROCESS so
its copyleft license stays outside the plugin.  Read-only by default: never
downloads media unless --download is explicitly passed.  Anonymous by default
(no cookies/login/profile); only --cookies-from-browser opts into an authorized
session.  Fills platform gaps absent from AWR (Pixiv / DeviantArt / Danbooru /
Gelbooru / Imgur / ArtStation and 100+ more).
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
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "awr-gallery-dl-v1"

# Anonymous-first public search templates.  {q} is URL-encoded by the caller.
# These are the 100+ sites gallery-dl covers that AWR had no native adapter for;
# each maps a short preset name to a public listing URL.  Login-gated sites are
# deliberately omitted (Pixiv tag search / Instagram need auth) — use --url with
# --cookies-from-browser for those.
PRESETS: dict[str, str] = {
    "danbooru": "https://danbooru.donmai.us/posts?tags={q}",
    "gelbooru": "https://gelbooru.com/index.php?page=post&s=list&tags={q}",
    "safebooru": "https://safebooru.org/index.php?page=post&s=list&tags={q}",
    "konachan": "https://konachan.com/post?tags={q}",
    "yandere": "https://yande.re/post?tags={q}",
    "rule34": "https://rule34.xxx/index.php?page=post&s=list&tags={q}",
    "imgur_album": "https://imgur.com/a/{q}",
    "deviantart_gallery": "https://www.deviantart.com/{q}/gallery",
    "artstation_user": "https://www.artstation.com/{q}",
}


def _classify(rc: int, stderr: str, stdout: str) -> tuple[str | None, str]:
    text = (stderr + "\n" + stdout).lower()
    if "no extractor" in text or "unsupported url" in text:
        return "NO_EXTRACTOR", "empty"
    if "429" in text or "rate limit" in text:
        return "RATE_LIMITED", "empty"
    if "403" in text or "forbidden" in text:
        return "PLATFORM_BLOCKED", "empty"
    if "login" in text or "authentication required" in text:
        return "LOGIN_REQUIRED", "empty"
    if rc != 0:
        return "ADAPTER_ERROR", "error"
    return None, "ok"

def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    if args.proxy:
        env["HTTPS_PROXY"] = env["HTTP_PROXY"] = args.proxy
    exe = shutil.which("gallery-dl")
    if not exe:
        result = {"status": "error", "ok": False, "schema": SCHEMA, "result_count": 0,
                  "item_kind": "media_meta", "complete": False,
                  "error": {"code": "ADAPTER_MISSING", "hint": "pip install gallery-dl"}}
        print(json.dumps(result, ensure_ascii=True)); return 2
    # gallery-dl CLI: --simulate extracts metadata without downloading media;
    # --dump-json emits one JSON array of [event, metadata] pairs on stdout.
    # (Not --json/--no-download.)  --download is an EXPLICIT opt-in that drops
    # --simulate so gallery-dl actually saves media; default stays read-only.
    cmd = [exe]
    if args.download:
        cmd += ["--destination", str(out / "media")]
        cmd += ["--range", "1-%d" % max(1, args.max)]
    else:
        cmd += ["--simulate", "--range", "1-%d" % max(1, args.max)]
    cmd += ["--dump-json"]
    if args.cookies_from_browser:
        cmd += ["--cookies-from-browser", args.cookies_from_browser]
    cmd += [args.url]
    items: list[dict[str, Any]] = []
    raw = ""
    dbg: dict[str, Any] = {}
    stop, status = None, "ok"
    try:
        cp = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                            errors="replace", timeout=args.timeout, env=env)
        raw = cp.stdout
        dbg = {"rc": cp.returncode, "stderr": cp.stderr[:300], "stdout_len": len(cp.stdout)}
        stop, status = _classify(cp.returncode, cp.stderr, cp.stdout)
        if status == "ok":
            # --dump-json emits ONE JSON array of [event_id, metadata] pairs,
            # pretty-printed across many lines.  event_id 2 = a real item;
            # -1 = an error event.  Parse the whole document, not line-by-line.
            try:
                events = json.loads(raw)
            except json.JSONDecodeError:
                events = []
            for ev in events if isinstance(events, list) else []:
                if not isinstance(ev, list) or len(ev) < 2 or ev[0] != 2:
                    continue
                d = ev[1]
                if not isinstance(d, dict):
                    continue
                items.append({
                    "id": str(d.get("id") or d.get("filename") or ""),
                    "kind": "media_meta",
                    "url": d.get("file_url") or d.get("url") or "",
                    "title": d.get("title"), "author": d.get("artist") or d.get("author"),
                    "date": d.get("date"), "description": d.get("description"),
                    "tags": d.get("tags"), "source": "gallery-dl",
                })
    except subprocess.TimeoutExpired:
        stop, status = "TIMEOUT", "error"
    except Exception as exc:
        stop, status = type(exc).__name__.upper(), "error"
    result = {
        "status": status, "ok": status == "ok", "schema": SCHEMA,
        "result_count": len(items), "item_kind": "media_meta", "complete": False,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "platform": (args.url.split("/")[2] if "//" in args.url else ""),
        "login_free": not bool(args.cookies_from_browser),
        "download_requested": bool(args.download),
        "stop_reason": stop if status == "empty" else None,
        "items": items[:args.max],
    }
    if status == "error":
        err = {"code": stop or "UNKNOWN",
               "hint": "gallery-dl subprocess failed; check URL and network"}
        if args.debug:
            err["debug"] = dbg
        result["error"] = err
    digest = hashlib.sha256(json.dumps(result, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    result["result_sha256"] = digest
    (out / "gallery-dl-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "gallery-dl-raw.txt").write_text(raw, encoding="utf-8")
    print(json.dumps(result, ensure_ascii=True))
    return 0 if status == "ok" else (1 if status == "empty" else 2)

def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", default="", help="full gallery URL (or use --preset + --query)")
    p.add_argument("--preset", default="", choices=sorted(PRESETS),
                   help="public-site search preset; combined with --query")
    p.add_argument("--query", default="", help="search term / user / tag for --preset")
    p.add_argument("--list-presets", action="store_true", help="print preset->URL template map and exit")
    p.add_argument("--max", type=int, default=50)
    p.add_argument("--timeout", type=int, default=60)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--proxy", default="")
    p.add_argument("--cookies-from-browser", default="",
                   help="opt-in authorized session; empty = anonymous")
    p.add_argument("--download", action="store_true",
                   help="EXPLICIT opt-in to media download (default: metadata only)")
    p.add_argument("--debug", action="store_true", help="include subprocess rc/stderr in error")
    args = p.parse_args()
    if args.list_presets:
        print(json.dumps({"presets": PRESETS, "note": "{q} = URL-encoded --query"}, ensure_ascii=True))
        return 0
    if args.preset:
        if not args.query:
            print(json.dumps({"status": "error", "schema": SCHEMA, "ok": False,
                              "error": {"code": "QUERY_REQUIRED", "hint": "--preset needs --query"}}))
            return 2
        import urllib.parse
        args.url = PRESETS[args.preset].format(q=urllib.parse.quote(args.query, safe=""))
    if not args.url:
        print(json.dumps({"status": "error", "schema": SCHEMA, "ok": False,
                          "error": {"code": "URL_REQUIRED", "hint": "provide --url or --preset+--query"}}))
        return 2
    return run(args)

if __name__ == "__main__":
    raise SystemExit(main())
