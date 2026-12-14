"""Read a public WeChat Channels (视频号) short-link feed anonymously.

The public finder-preview endpoint accepts an anonymous request when
baseReq.generalToken is empty and normal Origin/Referer headers are sent.
Only public description, author and counters are projected. Site-signed media
URLs and tokens stay in memory and are never written to the receipt.
No cookie, login state, browser profile or challenge bypass is used.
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
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-wechat-channels-feed-v1"
API = "https://channels.weixin.qq.com/finder-preview/api/feed/get_feed_info"
SPH_RE = re.compile(r"^(?:https?://(?:www\.)?weixin\.qq\.com/sph/)?([A-Za-z0-9_-]{6,40})/?$")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")


def sph_id(value: str) -> str:
    match = SPH_RE.match(value.strip())
    if not match:
        raise SystemExit("a public weixin.qq.com/sph/<id> link or bare sph id is required")
    return match.group(1)


def project(payload: dict[str, Any]) -> dict[str, Any]:
    data = payload.get("data") or {}
    info = data.get("feedInfo") or {}
    author = data.get("authorInfo") or {}
    scene = data.get("sceneInfo") or {}
    description = str(info.get("description") or "")
    counts = {key: info.get(key) for key in (
        "favCountFmt", "likeCountFmt", "forwardCountFmt", "commentCountFmt")}
    return {
        "description": description,
        "description_chars": len(description),
        "author_nickname": author.get("nickname") or "",
        "location": (info.get("jumpInfo") or {}).get("wording") or "",
        "create_time": info.get("createtime"),
        "counts": counts,
        "cover_present": bool(info.get("coverUrl")),
        "dynamic_export_id_present": bool(scene.get("dynamicExportId")),
        "err_code": payload.get("errCode"),
        "err_msg_type": ((payload.get("errMsg") or {}).get("type")
                         if isinstance(payload.get("errMsg"), dict) else None),
    }


def post_feed(short_id: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    body = {"baseReq": {"generalToken": ""}, "shortUri": short_id}
    raw_body = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
    request = urllib.request.Request(API, data=raw_body, method="POST", headers={
        "User-Agent": UA,
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Content-Type": "application/json",
        "Origin": "https://channels.weixin.qq.com",
        "Referer": "https://channels.weixin.qq.com/finder-preview/pages/sph?id=" + short_id,
    })
    opener = (urllib.request.build_opener(urllib.request.ProxyHandler(
        {"http": proxy, "https": proxy})) if proxy else urllib.request.build_opener())
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(500_001)
            status = response.status
    except urllib.error.HTTPError as exc:
        raw = exc.read(500_001)
        status = exc.code
    except Exception as exc:
        return {"http_status": None, "raw": b"", "error": type(exc).__name__}
    return {"http_status": status, "raw": raw, "error": None}


def run(args: argparse.Namespace) -> int:
    short = sph_id(args.target)
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    got = post_feed(short, args.proxy, args.timeout)
    raw = got["raw"]
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "target_id": short,
        "endpoint": API,
        "request_shape": {"baseReq": {"generalToken": ""}, "shortUri": short},
        "http_status": got["http_status"],
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "error": got["error"],
        "authentication": "none",
        "cookies_read": False,
        "signed_media_urls_persisted": False,
        "automatic_retries": 0,
        "complete": False,
    }
    try:
        result["feed"] = project(json.loads(raw.decode("utf-8", "replace")))
    except Exception:
        result["feed"] = project({})
        result["parse_error"] = True
    (out / "wechat-channels-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "description.txt").write_text(result["feed"]["description"], encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": "ok" if result["feed"]["description"] else "empty",
                      "bytes": result["bytes"], "sha256": result["sha256"],
                      "chars": result["feed"]["description_chars"], "complete": False}))
    return 0 if result["feed"]["description"] else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, help="public sph URL or bare sph id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None, help="optional proxy URL")
    parser.add_argument("--timeout", type=int, default=25)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
