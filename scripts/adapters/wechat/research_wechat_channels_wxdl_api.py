#!/usr/bin/env python3
"""WeChat Channels (视频号) comments through the wx_channels_download local API.

This is the **authorized completion** route for the WeChat Channels comment
boundary.  Anonymous HTTP cannot reach native comments: the public preview SDK
exposes only ``getFeedInfo``/``getProfileInfo``, and comments are handed to
``WeixinJSBridge.openFinderView``; the native CGI
(``pc_findergetcommentlist`` cgi_cmdid=10753, ``pc_findergetcommentdetail``
cgi_cmdid=5259) needs a client-issued ``h5AuthToken``.

``ltaoo/wx_channels_download`` bridges that: it hooks
``finderGetCommentList``/``finderGetCommentDetail`` inside a running WeChat
client and republishes them on ``http://127.0.0.1:<PORT>/channels/feed_comment_list``.

Preconditions the user must satisfy *before* running this script
----------------------------------------------------------------
1. The WeChat desktop client is running with the target Channels page open.
2. ``wx_channels_download`` has been started once and the user has explicitly
   approved its root-certificate install and system-proxy change.
3. The local API is reachable on ``--base-url``.

This script therefore refuses to run without ``--authorize-local-api`` and
labels every receipt ``authorized=true``.  It never reads platform cookies and
never prints the local API's tokens.

Reference: references/wechat-channels-client-mitm-and-wxdl-route-1.6.388.md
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
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_BASE = "http://127.0.0.1:2020"
USER_AGENT = "agent-wholly-reach/0.3.463 wechat-channels-wxdl"


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def get_json(url: str, timeout: int) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
            return {"ok": True, "status": resp.status, "body": body}
    except urllib.error.HTTPError as exc:
        return {"ok": False, "status": exc.code, "body": exc.read() if hasattr(exc, "read") else b""}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {"ok": False, "status": 0, "body": b"", "error": type(exc).__name__}


def parse_rows(payload: dict) -> list[dict]:
    """Normalise commentInfo / levelTwoComment into flat rows with parent edges."""
    rows: list[dict] = []

    def take(items, parent: str | None = None) -> None:
        for item in items or []:
            if not isinstance(item, dict):
                continue
            cid = str(item.get("commentId") or item.get("id") or "")
            rows.append({
                "id": cid,
                "parent_id": parent,
                "author": (item.get("nickname") or item.get("username")
                           or (item.get("userInfo") or {}).get("nickname", "")),
                "text": item.get("content") or item.get("commentContent") or "",
                "like_count": item.get("likeCount") or item.get("like_count"),
                "created_at": item.get("createTime") or item.get("createtime"),
                "ip_region": item.get("ipRegion") or item.get("location"),
            })
            take(item.get("levelTwoComment") or item.get("subComments") or [], cid)

    take(payload.get("commentInfo") or payload.get("comments") or [])
    return rows


def probe_local_api(base: str, timeout: int) -> dict:
    """One harmless GET; proves the bridge process is alive."""
    resp = get_json(base.rstrip("/") + "/", timeout)
    return {"reachable": bool(resp["ok"] or resp["status"]), "status": resp["status"],
            "error": resp.get("error")}


def run(args) -> int:
    if not args.authorize_local_api:
        print(json.dumps({
            "ok": False,
            "error": {
                "code": "NEED_AUTHORIZATION",
                "hint": "wx_channels_download installs a root certificate and changes the system proxy. "
                        "Re-run with --authorize-local-api only after you personally approved both.",
            },
        }, ensure_ascii=True))
        return 2

    out = Path(args.output_dir).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    receipt: dict = {
        "schema": "research-wechat-channels-wxdl-v1",
        "retrieved_at": now(),
        "authorized": True,
        "route": "wx_channels_download_local_api",
        "base_url": args.base_url,
        "oid": args.oid,
        "nid": args.nid,
        "items": [],
        "pages": [],
        "files": [],
        "limitations": [
            "Requires the WeChat desktop client and a user-authorized wx_channels_download bridge.",
            "The bridge installs a root certificate and system proxy; that is a user-side trust change, not an anonymous route.",
            "Comments beyond the client's own visible window depend on the bridge and remain bounded.",
        ],
        "complete": False,
        "boundary_confirmed": False,
    }
    probe = probe_local_api(args.base_url, args.timeout)
    receipt["local_api"] = probe
    if not probe["reachable"]:
        receipt["status"] = "local_api_unreachable"
        receipt["error"] = {"code": "LOCAL_API_UNREACHABLE",
                            "hint": f"start wx_channels_download and confirm {args.base_url}"}
        _save(out, receipt, [])
        return _emit(receipt, 2)

    marker = args.next_marker
    seen: set[str] = set()
    for page in range(args.max_pages):
        params = {"oid": args.oid, "nid": args.nid}
        if marker:
            params["next_marker"] = marker
        if args.comment_id:
            params["comment_id"] = args.comment_id
        url = args.base_url.rstrip("/") + "/channels/feed_comment_list?" + urllib.parse.urlencode(params)
        resp = get_json(url, args.timeout)
        raw_name = f"page-{page:03d}.json"
        (out / raw_name).write_bytes(resp["body"])
        receipt["files"].append({"relative_path": raw_name, "bytes": len(resp["body"]),
                                 "sha256": sha256(resp["body"])})
        if not resp["ok"]:
            receipt["pages"].append({"page": page, "status": f"http_{resp['status']}",
                                     "error": resp.get("error"), "rows": 0})
            break
        try:
            payload = json.loads(resp["body"].decode("utf-8", "replace"))
        except json.JSONDecodeError:
            receipt["pages"].append({"page": page, "status": "not_json", "rows": 0})
            break
        rows = parse_rows(payload)
        new = [r for r in rows if r["id"] and r["id"] not in seen]
        for r in new:
            seen.add(r["id"])
        receipt["items"].extend(new)
        marker = payload.get("lastBuffer") or payload.get("nextMarker") or payload.get("next_marker")
        count_info = payload.get("countInfo") or {}
        receipt["pages"].append({"page": page, "status": "ok", "rows": len(new),
                                 "total_rows": len(rows), "next_marker_present": bool(marker),
                                 "count_info": count_info})
        if not new or not marker:
            break

    receipt["status"] = "ok" if receipt["items"] else "empty"
    total_hint = None
    for page in receipt["pages"]:
        if isinstance(page.get("count_info"), dict):
            total_hint = page["count_info"].get("totalCount") or page["count_info"].get("total")
    receipt["coverage"] = {"unique_nodes": len(seen), "total_hint": total_hint}
    receipt["complete"] = bool(total_hint is not None and len(seen) >= int(total_hint))
    _save(out, receipt, receipt["items"])
    return _emit(receipt, 0 if receipt["items"] else 2)


def _save(out: Path, receipt: dict, items: list) -> None:
    result = dict(receipt)
    (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                     encoding="utf-8")
    (out / "comments.json").write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")
    receipt.setdefault("files", []).append({
        "relative_path": "result.json",
        "bytes": (out / "result.json").stat().st_size,
        "sha256": sha256((out / "result.json").read_bytes()),
    })


def _emit(payload: dict, code: int) -> int:
    payload.setdefault("ok", code == 0)
    print(json.dumps(payload, ensure_ascii=True))
    return code


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="WeChat Channels comments via the wx_channels_download local API.")
    p.add_argument("--base-url", default=DEFAULT_BASE)
    p.add_argument("--oid", required=True)
    p.add_argument("--nid", required=True)
    p.add_argument("--comment-id", default=None)
    p.add_argument("--next-marker", default=None)
    p.add_argument("--max-pages", type=int, default=20)
    p.add_argument("--timeout", type=int, default=30)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--authorize-local-api", action="store_true")
    return run(p.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
