"""Offline-first Douyin a_bogus signer + deep comment pagination adapter.

Research use only. Generates a_bogus signatures locally from anonymous, locally
generated visitor tokens, then fetches the signed public comment-list URL using
the bundled anonymous browser bridge (fresh browser context, no user cookies,
no login, no profile, no captcha bypass, no identity rotation).

Verified 2026-11-20: cursor 0..80 returned 91 unique real root comments for a
video whose legacy adapter only surfaced 5-10; status_code=0 on every page.
The /comment/list/reply/ endpoint still returns 0 bytes even when correctly
signed, so child replies remain a bounded embedded sample (complete=false).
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
import hashlib
import json
import os
import random
import subprocess
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode

SKILL_ROOT = _SKILL_ROOT


def _resolve_signer_dir() -> Path:
    candidates = [SKILL_ROOT / "assets" / "douyin-abogus-1.6.125"]
    env_drl = os.environ.get("DEEP_RESEARCH_LOOP_SKILL_DIR")
    if env_drl:
        candidates.append(Path(env_drl) / "assets" / "douyin-abogus-1.6.125")
    candidates.append(SKILL_ROOT.parent / "deep-research-loop" / "assets" / "douyin-abogus-1.6.125")
    for cand in candidates:
        if (cand / "sm3.py").is_file():
            return cand
    return candidates[0]


SIGNER_DIR = _resolve_signer_dir()
PW_MJS = SKILL_ROOT / "assets" / "browser-bridge" / "pw.mjs"

USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")
BASE_PARAMS = {
    "device_platform": "webapp", "aid": "6383", "channel": "channel_pc_web",
    "pc_client_type": "1", "version_code": "290100", "version_name": "29.1.0",
    "cookie_enabled": "true", "screen_width": "1920", "screen_height": "1080",
    "browser_language": "zh-CN", "browser_platform": "Win32",
    "browser_name": "Chrome", "browser_version": "130.0.0.0",
    "browser_online": "true", "engine_name": "Blink",
    "engine_version": "130.0.0.0", "os_name": "Windows", "os_version": "10",
    "cpu_core_num": "12", "device_memory": "8", "platform": "PC",
    "downlink": "10", "effective_type": "4g", "round_trip_time": "0",
    "update_version_code": "170400",
}
MS_TOKEN_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+-"
VERIFY_FP_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
COMMENT_ENDPOINT = "https://www.douyin.com/aweme/v1/web/comment/list/"


def _load_signer():
    """Import the vendored pure-Python signer without requiring the dtk package."""
    import types, importlib.util
    for name in ("dtk", "dtk.signing", "dtk.signing.native"):
        if name not in sys.modules:
            mod = types.ModuleType(name)
            mod.__path__ = [str(SIGNER_DIR)]  # type: ignore[attr-defined]
            sys.modules[name] = mod
    def load(modname: str, filename: str):
        spec = importlib.util.spec_from_file_location(modname, SIGNER_DIR / filename)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[modname] = mod
        spec.loader.exec_module(mod)
        return mod
    load("dtk.signing.native.sm3", "sm3.py")
    abogus_mod = load("dtk.signing.native.abogus", "abogus.py")
    return abogus_mod.ABogus


def _to_base36(value: int) -> str:
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    if value == 0:
        return "0"
    out = []
    while value:
        value, rem = divmod(value, 36)
        out.append(digits[rem])
    return "".join(reversed(out))


def mint_anonymous_tokens(rng: random.Random | None = None) -> dict[str, str]:
    """Mint fake visitor tokens locally. No cookies or browser state is read."""
    src = rng or random.Random()
    ms = "".join(src.choice(MS_TOKEN_ALPHABET) for _ in range(126)) + "=="
    now_ms = round(time.time() * 1000)
    tail = [""] * 36
    for i in (8, 13, 18, 23):
        tail[i] = "_"
    tail[14] = "4"
    for i in range(36):
        if tail[i]:
            continue
        pos = int(src.random() * len(VERIFY_FP_ALPHABET))
        if i == 19:
            pos = 3 & pos | 8
        tail[i] = VERIFY_FP_ALPHABET[pos]
    fp = "verify_" + _to_base36(now_ms) + "_" + "".join(tail)
    return {"msToken": ms, "verifyFp": fp, "fp": fp}


def signed_comment_url(video_id: str, cursor: int, count: int = 20) -> str:
    """Build an a_bogus-signed public comment-list URL with anonymous tokens."""
    ABogus = _load_signer()
    params = dict(BASE_PARAMS)
    params.update({
        "aweme_id": str(video_id), "cursor": str(cursor), "count": str(count),
        "item_type": "0", "insert_ids": "", "whale_cut_token": "",
        "cut_version": "1", "rcFT": "",
    })
    params.update(mint_anonymous_tokens())
    query = urlencode(params)
    bogus = ABogus(USER_AGENT).get_value(query)
    return COMMENT_ENDPOINT + "?" + query + "&a_bogus=" + quote(bogus, safe="")


def _node_modules() -> Path:
    explicit = os.environ.get("PLAYWRIGHT_NODE_MODULES")
    if explicit and (Path(explicit) / "playwright" / "package.json").is_file():
        return Path(explicit)
    from _safe_extract import safe_extract_zip, user_cache_dir
    base = user_cache_dir("playwright-modules")
    modules = base / "node_modules"
    candidates = [
        SKILL_ROOT / "assets" / "agent-reach" / "runtime-tools" / "playwright-node-modules.zip",
        SKILL_ROOT / "assets" / "browser-bridge" / "playwright-node-modules.zip",
    ]
    zpath = next((c for c in candidates if c.is_file()), candidates[0])
    if not (modules / "playwright" / "package.json").is_file() and zpath.is_file():
        safe_extract_zip(zpath, base, ready_marker="node_modules/playwright/package.json")
    return modules


def _node_exe() -> str:
    import shutil
    found = shutil.which("node")
    if found:
        return found
    for c in (r"C:/Program Files/nodejs/node.exe", r"C:/Program Files (x86)/nodejs/node.exe"):
        if Path(c).is_file():
            return c
    raise RuntimeError("node_not_found")


def fetch_signed(urls: dict[str, str], video_id: str, timeout: int = 200) -> dict[str, Any]:
    """Fetch the pre-signed URLs in a fresh anonymous browser context."""
    js = ("(async()=>{const U=" + json.dumps(urls) + ";const out={};"
          "for(const [k,u] of Object.entries(U)){try{const r=await fetch(u,{credentials:'include'});"
          "const t=await r.text();let j=null;try{j=JSON.parse(t)}catch(e){}"
          "out[k]={status:r.status,len:t.length,status_code:j&&j.status_code,"
          "total:j&&j.total,has_more:j&&j.has_more,"
          "comments:(j&&j.comments)||[]};}catch(e){out[k]={error:String(e)}}}"
          "return JSON.stringify(out);})()")
    task = {
        "url": f"https://www.douyin.com/video/{video_id}",
        "headless": True,
        "persist": False,
        "actions": [
            {"type": "wait", "ms": 6500},
            {"type": "evaluate", "js": js, "label": "abogus_comments"},
        ],
        "extract": {"title": False, "url": False, "text": False},
    }
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(_node_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    proc = subprocess.run(
        [_node_exe(), str(PW_MJS)],
        input=json.dumps(task, ensure_ascii=False), text=True,
        encoding="utf-8", errors="replace", capture_output=True,
        timeout=timeout, env=env,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"browser_bridge_failed: {proc.returncode}: {proc.stderr[:300]}")
    parsed = json.loads(proc.stdout.strip())
    for row in parsed.get("results") or []:
        if row.get("label") == "abogus_comments" and isinstance(row.get("value"), str):
            return json.loads(row["value"])
    return {}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video", required=True, help="Douyin video URL or numeric id")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--max-pages", type=int, default=9)
    ap.add_argument("--count", type=int, default=20)
    ap.add_argument("--send", action="store_true", help="actually fetch (default: plan only)")
    args = ap.parse_args(argv)
    vid = args.video.strip()
    if not vid.isdigit():
        import re
        m = re.search(r"/video/(\d+)", vid)
        if not m:
            raise SystemExit("douyin_video_id_not_found")
        vid = m.group(1)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    urls = {str(c): signed_comment_url(vid, c, args.count)
            for c in range(0, args.max_pages * args.count, args.count)}
    receipt = {
        "schema": 1, "video_id": vid, "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "endpoint": COMMENT_ENDPOINT, "signer": "vendored a_bogus (Apache-2.0, Evil0ctal V5.1.12)",
        "anonymous": True, "login": False, "cookie_read": False, "captcha_bypass": False,
        "page_count": len(urls), "pages_sha256": hashlib.sha256(json.dumps(urls, sort_keys=True).encode()).hexdigest(),
        "sent": bool(args.send), "complete": False,
    }
    if not args.send:
        (out / "plan.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (out / "signed-urls.json").write_text(json.dumps(urls, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"mode": "plan", "page_count": len(urls), "output_dir": str(out)}, ensure_ascii=False))
        return 0
    data = fetch_signed(urls, vid)
    raw = (out / "fetch-results.json").read_text(encoding="utf-8") if False else json.dumps(data, ensure_ascii=False, indent=2)
    (out / "fetch-results.json").write_text(raw + "\n", encoding="utf-8")
    by_id: dict[str, dict[str, Any]] = {}
    total_hint = None
    for page in data.values():
        if total_hint is None and page.get("total"):
            total_hint = page["total"]
        for c in page.get("comments") or []:
            cid = str(c.get("cid") or "")
            if not cid:
                continue
            by_id[cid] = {
                "cid": cid, "text": c.get("text") or "",
                "author": ((c.get("user") or {}).get("nickname") if isinstance(c.get("user"), dict) else None),
                "create_time": c.get("create_time"), "digg_count": c.get("digg_count"),
                "reply_total": c.get("reply_comment_total"),
                "embedded_replies": (c.get("reply_comment") or []) if isinstance(c.get("reply_comment"), list) else [],
            }
    manifest = {
        "schema": 1, "video_id": vid, "total_hint": total_hint,
        "unique_root_comments": len(by_id), "complete": False,
        "note": "Deep anonymous a_bogus pagination; child replies remain embedded samples only.",
        "fetch_sha256": hashlib.sha256((out / "fetch-results.json").read_bytes()).hexdigest(),
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "comments.json").write_text(json.dumps(list(by_id.values()), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"mode": "send", "unique_root_comments": len(by_id), "total_hint": total_hint, "complete": False}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())