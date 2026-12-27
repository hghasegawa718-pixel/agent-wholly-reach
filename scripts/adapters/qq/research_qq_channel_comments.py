"""Read public Tencent QQ Channel post comments through the site's own browser.

The public post page issues its own anonymous `GetFeedComments` RPC. This
adapter saves the response bodies the site itself received and projects
comment/reply text. With --probe-cursor it also lets the site replay one
anonymous continuation request by rewriting only public request fields
(`from`, `attchInfo`) in the browser; no cookie, token, header value or
browser profile is read. A second anonymous capture rewrites only the public `replyListNum` field from 1 to 20 and unions the responses by id, exposing replies the first page omits. Counts are hints; every result is complete=false.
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
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from research_tumblr_notes import bridge_path, node_executable, playwright_modules  # noqa: E402

SCHEMA = "research-qq-channel-comments-v1"
RPC = "GetFeedComments"
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
POST_RE = re.compile(r"^https://pd\.qq\.com/g/[A-Za-z0-9_-]+/post/[A-Za-z0-9_]+")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def text_of(row: Any) -> str:
    if not isinstance(row, dict):
        return ""
    rich = row.get("richContents") or {}
    parts = []
    for item in rich.get("contents") or []:
        if isinstance(item, dict):
            part = ((item.get("text_content") or {}).get("text")
                    or (item.get("url_content") or {}).get("url")
                    or (item.get("emoji_content") or {}).get("text"))
            if part:
                parts.append(str(part))
    return "".join(parts)


def author_of(row: Any) -> str | None:
    if not isinstance(row, dict):
        return None
    user = row.get("postUser") or {}
    if not isinstance(user, dict):
        return None
    for key in ("nickname", "nick", "name"):
        if user.get(key):
            return str(user[key])
    return None


def project(row: dict[str, Any], source: str = "initial") -> dict[str, Any]:
    replies = []
    for reply in row.get("vecReply") or []:
        if isinstance(reply, dict):
            replies.append({"id": reply.get("id"), "author": author_of(reply),
                            "body": text_of(reply), "time": reply.get("createTime")})
    like = row.get("likeInfo") or {}
    return {
        "id": row.get("id"), "author": author_of(row), "body": text_of(row),
        "time": row.get("createTime"), "like_hint": like.get("count") if isinstance(like, dict) else None,
        "reply_count_hint": row.get("replyCount"),
        "replies": replies, "source": source,
    }


def capture(url: str, proxy: str | None, timeout: int,
            rewrite: dict[str, Any] | None = None) -> dict[str, Any]:
    task: dict[str, Any] = {
        "url": url, "persist": False, "headless": False,
        "waitUntil": "domcontentloaded", "timeout": timeout * 1000, "proxy": proxy,
        "captureNetwork": {"requests": True, "requestBody": True, "headerNames": True,
                           "urlIncludes": [RPC], "maxEntries": 12, "maxBodyBytes": 4_000_000},
        "actions": [{"type": "wait", "ms": 9000},
                    {"type": "scroll", "y": 900}, {"type": "wait", "ms": 2000},
                    {"type": "click", "selector": ".content-fold", "required": False},
                    {"type": "wait", "ms": 1500},
                    {"type": "scroll", "y": 1800}, {"type": "wait", "ms": 2000}],
        "extract": {"text": True, "html": False, "title": True, "url": True},
    }
    if rewrite:
        task["rewriteRequests"] = [{"urlIncludes": RPC, "set": rewrite}]
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(playwright_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    process = subprocess.run([node_executable(), str(bridge_path())],
                             input=json.dumps(task, ensure_ascii=False), text=True,
                             encoding="utf-8", errors="replace", capture_output=True,
                             timeout=timeout + 90, check=False, env=env)
    for line in reversed(process.stdout.splitlines()):
        if line.strip().startswith("{"):
            try:
                value = json.loads(line)
            except ValueError:
                continue
            if "network" in value:
                return value
    return {"error": "bridge_unparseable", "stderr": process.stderr[-1000:]}


def dedupe(comments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Union captures by comment id and reply id; later reply rows win."""
    roots: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for row in comments:
        key = str(row.get("id") or "")
        if not key:
            continue
        if key not in roots:
            roots[key] = {"replies": {}}
            order.append(key)
        current = roots[key]
        current["id"] = key
        for field in ("author", "body", "time", "like_hint", "reply_count_hint", "source"):
            if row.get(field) is not None:
                current[field] = row[field]
        for reply in row.get("replies") or []:
            reply_key = str(reply.get("id") or hashlib.sha256(
                json.dumps(reply, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest())
            current["replies"][reply_key] = reply
    merged = []
    for key in order:
        row = dict(roots[key])
        row["replies"] = list(row["replies"].values())
        merged.append(row)
    return merged


def ingest(browser: dict[str, Any], out: Path, receipts: list[dict[str, Any]],
           comments: list[dict[str, Any]], source: str) -> tuple[str | None, Any, list[dict[str, Any]]]:
    cursor: str | None = None
    retcode: Any = None
    shapes: list[dict[str, Any]] = []
    for index, net in enumerate(browser.get("network") or []):
        if net.get("kind") == "request" and net.get("body"):
            try:
                request = json.loads(net["body"])
            except ValueError:
                continue
            attch = request.get("attchInfo") or ""
            shapes.append({
                "method": net.get("method"), "rpc": RPC,
                "feed_id": request.get("feedId"), "list_num": request.get("listNum"),
                "reply_list_num": request.get("replyListNum"),
                "from": request.get("from"),
                "attch_present": bool(attch),
                "attch_sha256": hashlib.sha256(attch.encode("utf-8")).hexdigest() if attch else None,
                "header_names": net.get("headerNames") or [],
            })
            continue
        body = net.get("body") or ""
        if not body:
            continue
        path = out / f"comments-{len(receipts) + 1}.json"
        path.write_text(body, encoding="utf-8", errors="replace")
        raw = body.encode("utf-8")
        receipts.append({"url": str(net.get("url", ""))[:300], "bytes": len(raw),
                         "sha256": hashlib.sha256(raw).hexdigest(),
                         "raw_file": path.name, "source": source})
        try:
            payload = json.loads(body)
        except ValueError:
            continue
        retcode = payload.get("retcode") if retcode is None else retcode
        data = payload.get("data") or {}
        if data.get("attchInfo"):
            cursor = str(data["attchInfo"])
        for row in data.get("vecComment") or []:
            if isinstance(row, dict):
                comments.append(project(row, source))
    return cursor, retcode, shapes


def run(args: argparse.Namespace) -> int:
    if not POST_RE.match((args.url or "").strip()):
        raise SystemExit("a public pd.qq.com/<guild>/post/<id> URL is required")
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    out = Path(args.output_dir).resolve()
    marker = out / "qq-channel-comments-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    initial = capture(args.url, args.proxy, args.timeout)
    receipts: list[dict[str, Any]] = []
    comments: list[dict[str, Any]] = []
    cursor, retcode, shapes = ingest(initial, out, receipts, comments, "initial")
    reply_probe: dict[str, Any] = {"attempted": False, "reply_list_num": args.reply_list_num}
    if args.reply_list_num and 0 < args.reply_list_num <= 50:
        expanded = capture(args.url, args.proxy, args.timeout,
                           {"replyListNum": args.reply_list_num})
        _, expanded_retcode, expanded_shapes = ingest(expanded, out, receipts, comments,
                                                      "reply_list_expanded")
        comments = dedupe(comments)
        reply_probe = {
            "attempted": True,
            "reply_list_num": args.reply_list_num,
            "retcode": expanded_retcode,
            "rewrite_fields": ["replyListNum"],
            "roots_total": len(comments),
            "replies_total": sum(len(c["replies"]) for c in comments),
        }
        shapes = shapes + expanded_shapes
    hint = None
    finished = None
    # Keep the first response's counters as the public hint.
    for receipt in receipts:
        try:
            data = json.loads((out / receipt["raw_file"]).read_text(encoding="utf-8")).get("data") or {}
        except ValueError:
            continue
        if data.get("totalNum") is not None:
            hint = data["totalNum"]
            finished = data.get("isFinish")
            break
    probe: dict[str, Any] = {"attempted": False}
    if getattr(args, "probe_cursor", False) and cursor:
        probe = {"attempted": True, "cursor_sha256": hashlib.sha256(cursor.encode("utf-8")).hexdigest(),
                 "rewrite_fields": ["from", "attchInfo"]}
        before = len(comments)
        followed = capture(args.url, args.proxy, args.timeout,
                           {"from": 2, "attchInfo": cursor})
        _, probe["retcode"], probe["shapes"] = ingest(followed, out, receipts, comments, "cursor_probe")
        seen = set()
        unique = []
        for row in comments:
            if row["id"] in seen:
                continue
            seen.add(row["id"])
            unique.append(row)
        comments = unique
        probe["roots_added"] = len(comments) - before
        probe["roots_total"] = len(comments)
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "target_url": args.url,
        "authentication": "none", "cookies_read": False, "automatic_retries": 0,
        "complete": False, "comment_count_hint": hint, "is_finish": finished,
        "roots_read": len(comments),
        "replies_read": sum(len(c["replies"]) for c in comments),
        "comments": comments, "receipts": receipts,
        "request_shape": shapes, "cursor_probe": probe, "reply_list_probe": reply_probe,
        "browser_error": initial.get("error") or (expanded.get("error") if args.reply_list_num else None),
        "limitations": ["Only anonymous public RPC responses captured by the site itself are read.",
                        "Request names, public fields and cursor digests are recorded; no header value, cookie or token is read.",
                        "Service counters are hints; hidden comments and deeper reply pagination are not proven."],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "roots_read", "replies_read",
                                             "comment_count_hint", "is_finish", "complete", "cursor_probe")},
                     ensure_ascii=True))
    return 0 if comments else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=45)
    parser.add_argument("--probe-cursor", action="store_true")
    parser.add_argument("--reply-list-num", type=int, default=20,
                        help="public replyListNum field used in a second anonymous capture; 0 disables")
    args = parser.parse_args()
    if not 0 <= args.reply_list_num <= 50:
        raise SystemExit("reply_list_num must be between 0 and 50")
    run(args)


if __name__ == "__main__":
    main()
