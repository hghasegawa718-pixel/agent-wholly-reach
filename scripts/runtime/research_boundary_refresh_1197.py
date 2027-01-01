"""One-shot interface-level boundaries observed in turn 1197.

Fresh GETs for four X handles, one WBI-signed reverse-direction request on a
Bilibili dynamic, and one yt-dlp TikTok metadata read. Raw bodies and
SHA-256 are preserved. No login, cookie, token, browser profile, captcha
bypass, identity rotation or retry is used. Every case stays complete=false.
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

import os

import argparse
import datetime
import hashlib
import json
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import research_bilibili_comments as bc  # noqa: E402
import research_bilibili_wbi_comments as wbi  # noqa: E402
if str(_SKILL_ROOT) not in sys.path:
    sys.path.insert(0, str(_SKILL_ROOT))
from agent_wholly_reach import portable_runtime as rt

SCHEMA = "research-boundary-refresh-1197-v1"
X_CASES = [
    ("x_meta", "from%3AMeta", ["RATE_LIMITED", "SERVICE_UNAVAILABLE", "RSS_OK"]),
    ("x_google", "from%3AGoogle", ["RATE_LIMITED", "SERVICE_UNAVAILABLE"]),
    ("x_apple", "from%3AApple", ["RATE_LIMITED", "SERVICE_UNAVAILABLE"]),
    ("x_qwen", "from%3AQwen", ["RATE_LIMITED", "SERVICE_UNAVAILABLE"]),
]


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def get(url: str, proxy: str, timeout: int) -> dict[str, Any]:
    handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    opener = urllib.request.build_opener(*handlers)
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with opener.open(request, timeout=timeout) as response:
            return {"status": response.status, "raw": response.read(2_000_001)[:2_000_000], "error": None}
    except urllib.error.HTTPError as exc:
        return {"status": exc.code, "raw": exc.read(2_000_001)[:2_000_000], "error": None}
    except Exception as exc:
        return {"status": None, "raw": b"", "error": type(exc).__name__}


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "boundary-refresh-1197-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    for key, query, expect in X_CASES:
        url = f"https://nitter.kareem.one/search/rss?f=tweets&q={query}"
        got = get(url, args.proxy, args.timeout)
        name = key + ".bin"
        (out / name).write_bytes(got["raw"])
        kind = "RATE_LIMITED" if got["status"] == 429 else (
            "SERVICE_UNAVAILABLE" if got["status"] == 503 else (
            "RSS_OK" if got["status"] == 200 and b"<item>" in got["raw"] else "UNCLASSIFIED"))
        rows.append({"key": key, "url": url, "http_status": got["status"],
                     "transport_error": got["error"], "raw_file": name,
                     "raw_bytes": len(got["raw"]), "raw_sha256": sha(got["raw"]),
                     "classification": kind, "matched_expected": (kind in expect if isinstance(expect, list) else kind == expect)})
    nav = bc.api_get("https://api.bilibili.com/x/web-interface/nav", args.timeout)
    mixin = wbi.wbi_mixin_key(nav.get("json"))
    params = {
        "type": 11, "oid": "411665573", "mode": 3, "ps": 20,
        "web_location": 1315875, "plat": 1,
        "pagination_str": json.dumps({"offset": {"type": 1, "direction": 2,
                                                 "data": {"pn": 1}}}, separators=(",", ":")),
    }
    url = "https://api.bilibili.com/x/v2/reply/wbi/main?" + urllib.parse.urlencode(wbi.wbi_sign(params, mixin))
    nav_response = bc.api_get(url, args.timeout)
    raw = json.dumps(nav_response.get("json") or {}, ensure_ascii=False).encode("utf-8")
    (out / "bilibili-reverse.bin").write_bytes(raw)
    failure = bc.error_for(nav_response)
    rows.append({"key": "bilibili_reverse_cursor", "url": url.split("?")[0],
                 "http_status": nav_response.get("status"), "raw_file": "bilibili-reverse.bin",
                 "raw_bytes": len(raw), "raw_sha256": sha(raw),
                 "classification": "API_ERROR" if failure else "UNCLASSIFIED",
                 "api_error": failure, "matched_expected": bool(failure)})
    tiktok_dir = out / "tiktok_ytdlp"
    tiktok_dir.mkdir(exist_ok=True)
    prefix = [] if rt.restricted() else rt.resolve("yt-dlp", _SKILL_ROOT)[1]
    command = [*prefix, "--ignore-config", "--no-plugin-dirs", "--skip-download", "--write-info-json",
               "--write-comments", "--proxy", args.proxy, "--socket-timeout", "30",
               "-o", str(tiktok_dir / "%(id)s.%(ext)s"),
               "https://www.tiktok.com/@demlia/video/7304809083817774382"]
    proc = (subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=args.timeout + 60) if prefix else None)
    (tiktok_dir / "stdout.txt").write_text(proc.stdout if proc else "", encoding="utf-8")
    infos = sorted(tiktok_dir.glob("*.info.json")) if proc else []
    comments = 0
    info_hash = None
    if infos:
        payload = json.loads(infos[0].read_text(encoding="utf-8"))
        comments = len(payload.get("comments") or [])
        info_hash = sha(infos[0].read_bytes())
    rows.append({"key": "tiktok_ytdlp_comments", "url": "https://www.tiktok.com/@demlia/video/7304809083817774382",
                 "http_status": proc.returncode if proc else None, "raw_file": "tiktok_ytdlp/stdout.txt",
                 "raw_bytes": (tiktok_dir / "stdout.txt").stat().st_size,
                 "raw_sha256": sha((tiktok_dir / "stdout.txt").read_bytes()),
                 "classification": ("NEED_SETUP" if not proc else "UPSTREAM_ERROR" if not infos else
                                    "COMMENTS_ZERO" if comments == 0 else "COMMENTS_PRESENT"),
                 "comment_count": comments if infos else None, "info_json_sha256": info_hash,
                 "matched_expected": bool(infos) and comments == 0})
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "proxy": args.proxy,
        "receipts": rows, "all_expected": all(row["matched_expected"] for row in rows),
        "complete": False, "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "automatic_retries": 0,
        "limitations": ["One bounded observation per endpoint; 429/503/-400 are interface states, not proof of absent content.",
                        "Missing TikTok metadata is not evidence of zero comments; TikWM remains the separate bounded comment source.",
                        "No login, cookie, token, browser profile, captcha bypass or identity rotation is used."],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "all_expected": result["all_expected"],
                      "rows": [{k: row[k] for k in ("key", "classification", "http_status")} for row in rows],
                      "complete": False}, ensure_ascii=False, indent=2))
    return 0 if result["all_expected"] else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--output-dir", required=True)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())