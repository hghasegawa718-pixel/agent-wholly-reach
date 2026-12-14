"""Client for the USER'S locally running wx_channels_download (WeChat Channels comments).

access_mode="user_client_bridge" - never counted as anonymous coverage.

Verified upstream API (2026-11-25):
  ltaoo/wx_channels_download @892cdf7 (MIT)  API default http://127.0.0.1:2022 (api.port),
      MITM proxy 127.0.0.1:2023; GET /api/status (version), GET /api/channels/status
      ({"available": bool}), GET /api/channels/feed/comment/list?oid&nid&comment_id&next_marker,
      MCP at /mcp (tool get_wxchannels_video_comments). Envelope {code,msg,data:{errCode,errMsg,
      data:{commentInfo[],countInfo,lastBuffer,downContinueFlag}}}.
  nobiyou/wx_channel @e73a239 (fork)  API default http://127.0.0.1:2026 (proxy 2025, MCP 2027),
      same path; accepts object_id|oid, nonce_id|nid, comment_id, next_marker.

This script only talks to a service the user started on localhost. It never downloads or runs
the tool, never installs certificates, never changes the system proxy, never starts MITM.
Subcommands: probe | comments | setup-guide. One JSON summary line on stdout.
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
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-wechat-channels-wxdl-v2.0"
ACCESS_MODE = "user_client_bridge"
DEFAULT_BASES = ("http://127.0.0.1:2022", "http://127.0.0.1:2026")
COMMENT_PATH = "/api/channels/feed/comment/list"
# Local-only opener: never route 127.0.0.1 through the system proxy.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

SOURCES = {
    "ltaoo/wx_channels_download": "https://github.com/ltaoo/wx_channels_download",
    "routes.go": "https://github.com/ltaoo/wx_channels_download/blob/892cdf7a177c9dd7b4b10c617f590eb8d0d44559/internal/adapter/wxchannels/routes.go",
    "openapi": "https://github.com/ltaoo/wx_channels_download/blob/892cdf7a177c9dd7b4b10c617f590eb8d0d44559/docs/public/openapi/channels/feed_comment_list.json",
    "channels.ws.js": "https://github.com/ltaoo/wx_channels_download/blob/892cdf7a177c9dd7b4b10c617f590eb8d0d44559/pkg/scraper/wxchannels/inject/channels.ws.js",
    "config.go(api.port=2022)": "https://github.com/ltaoo/wx_channels_download/blob/892cdf7a177c9dd7b4b10c617f590eb8d0d44559/internal/config/config.go",
    "nobiyou/wx_channel": "https://github.com/nobiyou/wx_channel",
    "fork search.go": "https://github.com/nobiyou/wx_channel/blob/e73a23945c4d378d788a155406648ee825767f7b/internal/api/search.go",
}

# Field-name variants seen across upstream versions / forks / MCP wrappers.
LIST_KEYS = ("commentInfo", "comment_info", "commentList", "comment_list", "comments", "list", "items")
CURSOR_KEYS = ("lastBuffer", "last_buffer", "nextMarker", "next_marker", "nextBuffer", "cursor")
MORE_KEYS = ("downContinueFlag", "down_continue_flag", "continueFlag", "continue_flag", "hasMore",
             "has_more")
ID_KEYS = ("commentId", "comment_id", "commentID", "id", "cid")
TEXT_KEYS = ("content", "text", "commentContent", "comment_content")
NICK_KEYS = ("nickname", "nickName", "nick_name", "author", "userName")
UID_KEYS = ("username", "userName", "user_name", "authorId", "author_id")
TIME_KEYS = ("createtime", "createTime", "create_time", "createdAt", "created_at")
LIKE_KEYS = ("likeCount", "like_count", "likeNum", "likes")
REPLYN_KEYS = ("expandCommentCount", "expand_comment_count", "replyCount", "reply_count",
               "subCommentCount", "levelTwoCommentCount")
CHILD_KEYS = ("levelTwoComment", "level_two_comment", "levelTwoComments", "replies", "subComments",
              "sub_comments", "replyList")
TOTAL_KEYS = ("commentCount", "comment_count", "total", "totalCount")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def pick(d: Any, keys: tuple[str, ...], default: Any = None) -> Any:
    if not isinstance(d, dict):
        return default
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    return default


def as_int(v: Any) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def unwrap(payload: Any) -> tuple[dict[str, Any] | None, str | None]:
    """Descend envelopes ({code,msg,data:{errCode,errMsg,data:{...}}}) to the comment page."""
    cur, depth = payload, 0
    while isinstance(cur, dict) and depth < 6:
        code = cur.get("code")
        if code not in (None, 0, "0", 200) and not any(k in cur for k in LIST_KEYS):
            return None, f"code={code} msg={cur.get('msg') or cur.get('message')}"
        err = cur.get("errCode", cur.get("errcode"))
        if err not in (None, 0, "0") and not any(k in cur for k in LIST_KEYS):
            return None, f"errCode={err} errMsg={cur.get('errMsg') or cur.get('errmsg')}"
        if any(k in cur for k in LIST_KEYS):
            return cur, None
        nxt = cur.get("data") if isinstance(cur.get("data"), dict) else cur.get("result")
        if not isinstance(nxt, dict):
            return cur, None
        cur, depth = nxt, depth + 1
    return (cur if isinstance(cur, dict) else None), None


def page_fields(page: dict[str, Any]) -> dict[str, Any]:
    items = pick(page, LIST_KEYS, []) or []
    cursor = pick(page, CURSOR_KEYS, "") or ""
    more = pick(page, MORE_KEYS)
    if isinstance(more, str):
        more = more.strip().lower() in ("1", "true", "yes")
    count = pick(page, ("countInfo", "count_info"), {}) or {}
    total = as_int(pick(count, TOTAL_KEYS)) if isinstance(count, dict) else None
    if total is None:
        total = as_int(pick(page, TOTAL_KEYS))
    return {"items": items if isinstance(items, list) else [], "cursor": str(cursor),
            "more": None if more is None else bool(more), "total": total}


def norm_comment(c: dict[str, Any], parent: str | None, root: str | None, src: str) -> dict[str, Any]:
    author = c.get("authorContact") if isinstance(c.get("authorContact"), dict) else {}
    cid = str(pick(c, ID_KEYS, ""))
    ts = pick(c, TIME_KEYS)
    created = None
    if as_int(ts) is not None and as_int(ts) > 10**8:
        n = as_int(ts)
        created = datetime.datetime.fromtimestamp(n / 1000 if n > 10**11 else n,
                                                  datetime.timezone.utc).isoformat()
    elif ts:
        created = str(ts)
    reply_to = pick(c, ("replyCommentId", "reply_comment_id", "replyToCommentId"))
    return {"id": cid, "parent_id": parent, "root_id": root or cid, "platform": "wechat_channels",
            "author": pick(c, NICK_KEYS) or pick(author, ("nickname",)),
            "author_id": pick(c, UID_KEYS) or pick(author, ("username",)),
            "text": pick(c, TEXT_KEYS), "created_at": created, "like_count": as_int(pick(c, LIKE_KEYS)),
            "reply_count": as_int(pick(c, REPLYN_KEYS)) if parent is None else None,
            "reply_to_comment_id": None if str(reply_to) in ("0", "None", "") else str(reply_to),
            "ip_region": pick(c.get("ipRegionInfo") or {}, ("regionText",)),
            "source": src, "access_mode": ACCESS_MODE}


class Local:
    def __init__(self, base: str, out: Path | None, timeout: float, auth_header: str | None = None):
        host = urllib.parse.urlparse(base).hostname or ""
        if host not in ("127.0.0.1", "localhost", "::1"):
            raise SystemExit("refusing non-local base: this route only talks to the user's local service")
        self.base = base.rstrip("/")
        self.out = out
        self.timeout = timeout
        self.auth = auth_header
        self.requests = 0
        self.manifest: list[dict[str, Any]] = []
        if out:
            (out / "raw").mkdir(parents=True, exist_ok=True)

    def get(self, path: str, params: dict[str, Any] | None, label: str) -> tuple[int | str, Any]:
        url = self.base + path + ("?" + urllib.parse.urlencode(params) if params else "")
        headers = {"Accept": "application/json", "User-Agent": "deep-research-loop/2.0 wxdl-client"}
        if self.auth:
            headers["X-Local-Auth"] = self.auth
        self.requests += 1
        try:
            resp = OPENER.open(urllib.request.Request(url, headers=headers), timeout=self.timeout)
            status, raw = (getattr(resp, "status", None) or resp.getcode()), resp.read()
        except urllib.error.HTTPError as exc:
            status, raw = exc.code, (exc.read() if exc.fp is not None else b"")
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            self.manifest.append({"seq": self.requests, "label": label, "url": url,
                                  "status": "unreachable", "error": type(exc).__name__})
            return "unreachable", None
        if self.out:
            name = f"raw/{self.requests:04d}-{re.sub(r'[^A-Za-z0-9_.-]+', '_', label)[:60]}.json"
            (self.out / name).write_bytes(raw)
            self.manifest.append({"seq": self.requests, "file": name, "label": label, "url": url,
                                  "status": status, "bytes": len(raw),
                                  "sha256": hashlib.sha256(raw).hexdigest(), "fetched_at": utc_now()})
        try:
            return status, json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return status, None


def probe_base(base: str, timeout: float, auth: str | None = None) -> dict[str, Any]:
    cli = Local(base, None, timeout, auth)
    res: dict[str, Any] = {"base": base, "up": False, "version": None, "channels_available": None}
    st, data = cli.get("/api/status", None, "status")
    if st != "unreachable":
        res["up"] = True
        res["status_http"] = st
        inner = data.get("data") if isinstance(data, dict) and isinstance(data.get("data"), dict) else data
        if isinstance(inner, dict):
            res["version"] = inner.get("version")
    st2, data2 = cli.get("/api/channels/status", None, "channels-status")
    if st2 != "unreachable":
        res["up"] = True
        res["channels_status_http"] = st2
        inner = data2.get("data") if isinstance(data2, dict) and isinstance(data2.get("data"), dict) else data2
        if isinstance(inner, dict):
            avail = inner.get("available", inner.get("ready", inner.get("connected")))
            if avail is None and isinstance(inner.get("clients"), list):
                avail = bool(inner["clients"])
            res["channels_available"] = None if avail is None else bool(avail)
    return res


def cmd_probe(args: argparse.Namespace) -> int:
    bases = [args.base] if args.base else list(DEFAULT_BASES)
    results = [probe_base(b, args.timeout, _auth()) for b in bases]
    up = [r for r in results if r["up"]]
    summary = {"schema": SCHEMA, "ok": True, "access_mode": ACCESS_MODE, "probed_at": utc_now(),
               "service_up": bool(up), "ready": any(r.get("channels_available") for r in up),
               "base": up[0]["base"] if up else None, "results": results,
               "hint": None if up else "service not running; see `setup-guide` (user-side steps only)"}
    if up and not summary["ready"]:
        summary["hint"] = "service up but no WeChat Channels page connected: open a 视频号 video in WeChat PC"
    if args.output_dir:
        out = Path(args.output_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "wxdl-probe.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                             encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=True))
    return 0


def _auth() -> str | None:
    import os
    v = (os.environ.get("WX_CHANNEL_API_TOKEN") or "").strip()
    return v or None


def ids_from_url(url: str) -> tuple[str | None, str | None]:
    qs = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    oid = (qs.get("oid") or qs.get("object_id") or qs.get("objectId") or qs.get("feedId") or [None])[0]
    nid = (qs.get("nid") or qs.get("nonce_id") or qs.get("objectNonceId") or qs.get("nonceId") or [None])[0]
    return oid, nid


def find_key(obj: Any, keys: tuple[str, ...], depth: int = 0) -> str | None:
    if depth > 8:
        return None
    if isinstance(obj, dict):
        for k in keys:
            v = obj.get(k)
            if isinstance(v, (str, int)) and str(v) not in ("", "0"):
                return str(v)
        for v in obj.values():
            hit = find_key(v, keys, depth + 1)
            if hit:
                return hit
    elif isinstance(obj, list):
        for v in obj[:20]:
            hit = find_key(v, keys, depth + 1)
            if hit:
                return hit
    return None


def fetch_pages(cli: Local, oid: str, nid: str | None, comment_id: str | None, max_pages: int,
                label: str) -> dict[str, Any]:
    """Page one list (roots or replies of one root) until markers are exhausted."""
    marker, pages, seen_markers = "", 0, set()
    items: list[dict[str, Any]] = []
    total, exhausted, error = None, False, None
    while True:
        if max_pages and pages >= max_pages:
            break
        params = {"oid": oid, "object_id": oid, "next_marker": marker}
        if nid:
            params.update(nid=nid, nonce_id=nid)
        if comment_id:
            params["comment_id"] = comment_id
        st, data = cli.get(COMMENT_PATH, params, f"{label}-p{pages + 1}")
        pages += 1
        if st == "unreachable":
            error = "service_unreachable"
            break
        page, err = unwrap(data)
        if page is None:
            error = err or f"http_{st}_non_json"
            break
        f = page_fields(page)
        if total is None:
            total = f["total"]
        before = len(items)
        items.extend(x for x in f["items"] if isinstance(x, dict))
        cursor = f["cursor"]
        more = f["more"] if f["more"] is not None else bool(cursor)
        if not more or not cursor:
            exhausted = True
            break
        if cursor in seen_markers or (len(items) == before and pages > 1):
            error = "marker_loop"
            break
        seen_markers.add(cursor)
        marker = cursor
    return {"items": items, "pages": pages, "exhausted": exhausted, "error": error, "total": total}


def cmd_comments(args: argparse.Namespace) -> int:
    oid, nid = args.oid, args.nid
    if args.feed_url:
        u_oid, u_nid = ids_from_url(args.feed_url)
        oid, nid = oid or u_oid, nid or u_nid
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    base = args.base
    if not base:
        for b in DEFAULT_BASES:
            if probe_base(b, 2.0, _auth())["up"]:
                base = b
                break
    if args.feed_url and base and (not oid or not nid):
        # Share links (weixin.qq.com/sph/...) carry no ids: ask the user's local service to resolve.
        st, data = Local(base, out, args.timeout, _auth()).get(
            "/api/channels/shared_feed/profile", {"url": args.feed_url}, "resolve-feed-url")
        oid = oid or find_key(data, ("objectId", "object_id", "oid", "id"))
        nid = nid or find_key(data, ("objectNonceId", "object_nonce_id", "nonceId", "nid"))
    if not oid or not nid:
        raise SystemExit("need --oid and --nid (or a --feed-url the local service can resolve)")
    summary: dict[str, Any] = {"schema": SCHEMA, "ok": True, "platform": "wechat_channels",
                               "access_mode": ACCESS_MODE, "sent": True, "base": base, "oid": oid,
                               "requests": 0, "roots": 0, "replies": 0, "unique_items": 0,
                               "hint_total": None, "complete": False, "complete_basis": "",
                               "stop_reason": ""}
    rows: dict[str, dict[str, Any]] = {}
    gaps: list[dict[str, Any]] = []
    cli = None
    if not base:
        summary.update(ok=False, sent=False, stop_reason="service_not_running",
                       complete_basis="no local wx_channels_download service; run setup-guide")
    else:
        cli = Local(base, out, args.timeout, _auth())
        roots = fetch_pages(cli, oid, nid, None, args.max_pages, "roots")
        summary["hint_total"] = roots["total"]
        for c in roots["items"]:
            r = norm_comment(c, None, None, "wxdl.feed.comment.list")
            if not r["id"]:
                continue
            rows[r["id"]] = r
            for ch in pick(c, CHILD_KEYS, []) or []:
                if isinstance(ch, dict):
                    cr = norm_comment(ch, r["id"], r["id"], "wxdl.feed.comment.list.inline")
                    if cr["id"]:
                        rows.setdefault(cr["id"], cr)
        reply_lists_ok = True
        for root in [r for r in list(rows.values()) if r["parent_id"] is None]:
            expected = root["reply_count"] or 0
            have = sum(1 for x in rows.values() if x["parent_id"] == root["id"])
            if expected <= have:
                continue
            if not args.with_replies:
                reply_lists_ok = False
                gaps.append({"root": root["id"], "expected": expected, "have": have, "fetched": False})
                continue
            rep = fetch_pages(cli, oid, nid, root["id"], args.max_reply_pages, f"replies-{root['id'][-12:]}")
            for ch in rep["items"]:
                # Variant: reply pages may echo the root with children nested under levelTwoComment.
                if str(pick(ch, ID_KEYS, "")) == root["id"]:
                    nested = [x for x in (pick(ch, CHILD_KEYS, []) or []) if isinstance(x, dict)]
                else:
                    nested = [ch]
                for x in nested:
                    cr = norm_comment(x, root["id"], root["id"], "wxdl.feed.comment.list.replies")
                    if cr["id"] and cr["id"] != root["id"]:
                        rows.setdefault(cr["id"], cr)
            have = sum(1 for x in rows.values() if x["parent_id"] == root["id"])
            if not rep["exhausted"] or have < expected:
                reply_lists_ok = False
                gaps.append({"root": root["id"], "expected": expected, "have": have,
                             "exhausted": rep["exhausted"], "error": rep["error"]})
        summary["requests"] = cli.requests
        if roots["error"]:
            summary["stop_reason"] = roots["error"]
            if roots["error"] in ("service_unreachable",) or not rows:
                summary["ok"] = False
        elif not roots["exhausted"]:
            summary["stop_reason"] = "max_pages"
        else:
            summary["stop_reason"] = "exhausted"
        summary["complete"] = bool(roots["exhausted"] and not roots["error"] and reply_lists_ok)
        summary["complete_basis"] = ("root markers exhausted and every root's replies >= expandCommentCount"
                                     if summary["complete"] else
                                     "root markers not exhausted or per-root reply counts not matched")
    n_roots = sum(1 for r in rows.values() if r["parent_id"] is None)
    summary.update(roots=n_roots, replies=len(rows) - n_roots, unique_items=len(rows))
    if summary["hint_total"] is not None:
        summary["hint_gap"] = summary["hint_total"] - len(rows)
    with (out / "comments.jsonl").open("w", encoding="utf-8") as fh:
        for r in rows.values():
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    manifest = cli.manifest if cli else []
    (out / "raw").mkdir(exist_ok=True)
    (out / "raw" / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                               encoding="utf-8")
    receipt = {"schema": SCHEMA, "access_mode": ACCESS_MODE, "anonymous_coverage": False,
               "finished_at": utc_now(), "args": {k: v for k, v in vars(args).items() if k != "func"},
               "summary": summary, "reply_gaps": gaps, "requests": manifest, "sources": SOURCES,
               "consent": "Runs only against a wx_channels_download instance the user installed and started "
                          "themselves, using the user's own logged-in WeChat PC client. No cert/proxy changes "
                          "were made by this script.",
               "notes": ["countInfo.commentCount includes hidden/folded comments; hint_gap is informational."]}
    (out / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=True))
    return 0 if summary["ok"] else 2


SETUP_GUIDE = """# 用户侧步骤（本脚本绝不代做）
1. 自行从 https://github.com/ltaoo/wx_channels_download/releases 下载与系统匹配的版本
   （或 fork https://github.com/nobiyou/wx_channel/releases）。核对发布页与校验值。
2. 由用户本人以管理员身份运行；首次启动该工具会**自行安装根证书并设置系统代理**（MITM 127.0.0.1:2023，
   fork 为 2025）。这会改变本机信任链 —— 是否同意由用户决定；研究助手不会安装证书、不会改代理。
3. 等终端提示「代理服务启动成功」；API 默认 http://127.0.0.1:2022（fork：2026）。
4. 打开微信 PC 客户端，进入目标视频号视频页面（让注入脚本建立 /ws/channels 连接）。
5. 运行： python scripts/research_wechat_channels_wxdl.py probe   → ready=true 才继续。
6. 运行： python scripts/research_wechat_channels_wxdl.py comments --oid <objectId> --nid <objectNonceId>
          --output-dir <D> --with-replies
7. 结束后由用户自行关闭工具；如需撤销，在工具设置或系统证书管理中删除其根证书并恢复代理。
"""


def cmd_setup(args: argparse.Namespace) -> int:
    print(SETUP_GUIDE)
    print(json.dumps({"schema": SCHEMA, "ok": True, "access_mode": ACCESS_MODE, "action": "setup-guide",
                      "performed_setup": False, "sources": SOURCES}, ensure_ascii=True))
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("probe")
    p.add_argument("--base", default=None, help="default: try 127.0.0.1:2022 then :2026")
    p.add_argument("--timeout", type=float, default=2.0)
    p.add_argument("--output-dir", default=None)
    p.set_defaults(func=cmd_probe)
    p = sub.add_parser("comments")
    p.add_argument("--oid")
    p.add_argument("--nid")
    p.add_argument("--feed-url", default=None)
    p.add_argument("--base", default=None)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--max-pages", type=int, default=0, help="0 = until markers exhausted")
    p.add_argument("--max-reply-pages", type=int, default=0)
    p.add_argument("--with-replies", action="store_true")
    p.add_argument("--timeout", type=float, default=70.0)
    p.set_defaults(func=cmd_comments)
    p = sub.add_parser("setup-guide")
    p.set_defaults(func=cmd_setup)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
