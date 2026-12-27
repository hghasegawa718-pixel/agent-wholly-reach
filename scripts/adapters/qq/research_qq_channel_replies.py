"""Read QQ Channel next-page replies through the site's anonymous RPC.

The public post page supplies GetFeedComments roots and each root's public
attachInfo. The bundled browser bridge then calls the site's own
GetNextPageReplies endpoint with the public fields observed in the official
front-end bundle: comment_id, attach_info, feed_id, page_size=5 and the numeric
guild_id/channel_id from the same page. No Cookie, token, browser profile or
header value is read or stored.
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
from research_qq_channel_comments import POST_RE, PROXY, project, author_of, text_of  # noqa: E402

SCHEMA = "research-qq-channel-replies-v1"
RPC = "GetNextPageReplies"
ENDPOINT = "https://pd.qq.com/qunng/guild/gotrpc/noauth/trpc.qchannel.commreader.ComReader/GetNextPageReplies"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def run_bridge(task: dict[str, Any], timeout: int) -> dict[str, Any]:
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(playwright_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    process = subprocess.run([node_executable(), str(bridge_path())],
                             input=json.dumps(task, ensure_ascii=False), text=True,
                             encoding="utf-8", errors="replace", capture_output=True,
                             timeout=timeout + 90, check=False, env=env)
    try:
        return json.loads(process.stdout)
    except ValueError:
        return {"error": "bridge_unparseable", "stderr": process.stderr[-1000:],
                "stdout_tail": process.stdout[-1000:]}


def capture_initial(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    task: dict[str, Any] = {
        "url": url, "persist": False, "headless": False,
        "waitUntil": "domcontentloaded", "timeout": timeout * 1000, "proxy": proxy,
        "captureNetwork": {"requests": True, "requestBody": True, "headerNames": False,
                           "urlIncludes": ["GetFeedComments", "textGetGuildinfo",
                                           "forGuildId", "GetFeedDetail"],
                           "maxEntries": 40, "maxBodyBytes": 4_000_000},
        "actions": [{"type": "wait", "ms": 9000},
                    {"type": "scroll", "y": 900}, {"type": "wait", "ms": 1500}],
        "extract": {"text": False, "html": False, "title": False, "url": False},
    }
    return run_bridge(task, timeout)


def find_guild_id(network: list[dict[str, Any]]) -> str | None:
    for net in network:
        body = str(net.get("body") or "")
        match = re.search(r'"uint64_guild_id"\s*:\s*"(\d+)"', body)
        if match:
            return match.group(1)
        match = re.search(r'"guild_id"\s*:\s*"(\d+)"', body)
        if match:
            return match.group(1)
    return None


def find_channel_id(url: str, network: list[dict[str, Any]]) -> str | None:
    match = re.search(r"[?&]subc=(\d+)", url)
    if match:
        return match.group(1)
    for net in network:
        body = str(net.get("body") or "")
        match = re.search(r'"channel_id"\s*:\s*"(\d+)"', body)
        if match:
            return match.group(1)
    return None


def parse_initial(browser: dict[str, Any], out: Path) -> tuple[list[dict[str, Any]], dict[str, Any], list[dict[str, Any]]]:
    roots: list[dict[str, Any]] = []
    receipt: dict[str, Any] = {}
    hints: dict[str, Any] = {}
    for index, net in enumerate(browser.get("network") or []):
        body = str(net.get("body") or "")
        if not body:
            continue
        path = out / f"initial-{index + 1}.json"
        path.write_bytes(body.encode("utf-8", errors="replace"))
        raw = body.encode("utf-8")
        try:
            payload = json.loads(body)
        except ValueError:
            continue
        data = payload.get("data") or {}
        if isinstance(data, dict) and isinstance(data.get("vecComment"), list):
            if not receipt:
                receipt = {"url": str(net.get("url", ""))[:300], "bytes": len(raw),
                           "sha256": hashlib.sha256(raw).hexdigest(), "raw_file": path.name,
                           "source": "initial"}
                hints = {"comment_count_hint": data.get("totalNum"),
                         "is_finish": data.get("isFinish")}
            for row in data["vecComment"]:
                if isinstance(row, dict):
                    roots.append(row)
    return roots, receipt, hints


def evaluate_next_pages(payloads: list[dict[str, Any]], max_pages: int,
                        timeout: int) -> dict[str, Any]:
    js = ("(async()=>{const endpoint=" + json.dumps(ENDPOINT) + ";const payloads=" +
          json.dumps(payloads, ensure_ascii=False) + ";const maxPages=" + str(max_pages) +
          ";const out=[];for(const payload of payloads){let attach=payload.attach_info;const pages=[];"
          "for(let i=0;i<maxPages;i++){const body=Object.assign({},payload,{attach_info:attach});"
          "const r=await fetch(endpoint,{method:'POST',headers:{'content-type':'application/json',"
          "'x-oidb':JSON.stringify({uint32_service_type:1})},body:JSON.stringify(body),"
          "credentials:'same-origin'});const text=await r.text();let data=null;try{data=JSON.parse(text)}catch(e){}"
          "const d=data&&data.data?data.data:{};pages.push({status:r.status,retcode:data&&data.retcode,"
          "error:data&&data.error,body:text,reply_count:(d.replies||[]).length,"
          "has_more:d.has_more,total_reply_count:d.total_reply_count,"
          "next_attach_info:d.attach_info||null});"
          "if(!data||data.retcode!==0||!d.has_more||!d.attach_info||d.attach_info===attach)break;"
          "attach=d.attach_info;}out.push({comment_id:payload.comment_id,pages});}return out;})()")
    task = {"url": payloads[0]["page_url"], "persist": False, "headless": False,
            "waitUntil": "domcontentloaded", "timeout": timeout * 1000,
            "actions": [{"type": "wait", "ms": 9000},
                        {"type": "evaluate", "label": "next_page_replies", "js": js}],
            "extract": {"text": False, "html": False, "title": False, "url": False}}
    return run_bridge(task, timeout)


def run(args: argparse.Namespace) -> int:
    if not POST_RE.match((args.url or "").strip()):
        raise SystemExit("a public pd.qq.com/<guild>/post/<id> URL is required")
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    out = Path(args.output_dir).resolve()
    marker = out / "qq-channel-replies-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    initial = capture_initial(args.url, args.proxy, args.timeout)
    roots, initial_receipt, hints = parse_initial(initial, out)
    if not roots:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "no_public_roots", "browser_error": initial.get("error")},
                         ensure_ascii=True))
        return 2
    guild_id = find_guild_id(initial.get("network") or [])
    channel_id = find_channel_id(args.url, initial.get("network") or [])
    feed_id = None
    for net in initial.get("network") or []:
        body = str(net.get("body") or "")
        if '"feedId"' in body:
            match = re.search(r'"feedId"\s*:\s*"([^"]+)"', body)
            if match:
                feed_id = match.group(1)
                break
    payloads: list[dict[str, Any]] = []
    for root in roots:
        reply_hint = root.get("replyCount") or 0
        embedded = len(root.get("vecReply") or [])
        if reply_hint <= embedded and not root.get("nextPageReply"):
            continue
        if not root.get("attachInfo"):
            continue
        sign: dict[str, str] = {}
        if guild_id:
            sign["guild_id"] = guild_id
        if channel_id:
            sign["channel_id"] = channel_id
        payloads.append({"page_url": args.url, "comment_id": root.get("id"),
                         "attach_info": root.get("attachInfo"), "feed_id": feed_id,
                         "page_size": args.page_size, "channelSign": sign})
    if payloads and (not guild_id or not feed_id):
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "missing_public_request_fields",
                          "roots": len(roots), "guild_id_found": bool(guild_id),
                          "feed_id_found": bool(feed_id), "payloads": len(payloads)},
                         ensure_ascii=True))
        return 2
    # A post whose replies are all embedded needs no next-page RPC. It still has
    # a valid anonymous corpus and must not be reported as a failure.
    evaluated = evaluate_next_pages(payloads, args.max_pages, args.timeout) if payloads else {}
    replies: dict[str, dict[str, Any]] = {}
    receipts: list[dict[str, Any]] = []
    if initial_receipt:
        receipts.append(initial_receipt)
    pages: list[dict[str, Any]] = []
    for row in (evaluated.get("results") or []):
        if row.get("label") != "next_page_replies":
            continue
        for item in row.get("value") or []:
            comment_id = item.get("comment_id")
            replies.setdefault(comment_id, {})
            for index, page in enumerate(item.get("pages") or []):
                body = str(page.get("body") or "")
                if not body:
                    continue
                path = out / f"reply-{comment_id}-{index + 1}.json"
                path.write_bytes(body.encode("utf-8", errors="replace"))
                raw = body.encode("utf-8")
                receipts.append({"comment_id": comment_id, "page": index + 1,
                                 "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                                 "raw_file": path.name, "source": "next_page_replies"})
                pages.append({"comment_id": comment_id, "page": index + 1,
                              "status": page.get("status"), "retcode": page.get("retcode"),
                              "error": page.get("error"), "reply_count": page.get("reply_count"),
                              "has_more": page.get("has_more"),
                              "total_reply_count": page.get("total_reply_count"),
                              "sha256": receipts[-1]["sha256"]})
                try:
                    data = json.loads(body).get("data") or {}
                except ValueError:
                    continue
                for reply in data.get("replies") or []:
                    if isinstance(reply, dict) and reply.get("id"):
                        replies[comment_id][str(reply["id"])] = {
                            "id": reply.get("id"), "author": author_of(reply),
                            "body": text_of(reply), "time": reply.get("createTime"),
                            "target_reply_id": reply.get("targetReplyID"),
                            "source": "next_page_replies"}
    comments = []
    for root in roots:
        row = project(root, "initial")
        extra = replies.get(str(root.get("id"))) or {}
        seen = {str(r["id"]) for r in row["replies"] if r.get("id")}
        for reply in extra.values():
            key = str(reply["id"])
            if key not in seen:
                row["replies"].append(reply)
                seen.add(key)
        comments.append(row)
    per_root = []
    for row in comments:
        hint = row.get("reply_count_hint")
        actual = len(row.get("replies") or [])
        per_root.append({"id": row.get("id"), "reply_count_hint": hint,
                         "replies_read": actual,
                         "matched": (hint == actual) if isinstance(hint, int) else None})
    hints_matched = bool(per_root) and all(r["matched"] for r in per_root)
    total_nodes = len(comments) + sum(len(c["replies"]) for c in comments)
    hint_total = hints.get("comment_count_hint")
    coverage_closed = bool(
        isinstance(hint_total, int) and hint_total == total_nodes
        and hints.get("is_finish") in (True, 1) and hints_matched)
    coverage_basis = ("totalNum equals roots plus all replies, isFinish=true, "
                      "and every root replyCount equals the number of replies read"
                      if coverage_closed else
                      "one or more public coverage checks did not close; treat as a bounded sample")
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "target_url": args.url,
        "authentication": "none", "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "automatic_retries": 0,
        "complete": coverage_closed,
        "complete_basis": "coverage_closed: every public count matches; scope is this post's anonymous window",
        "comment_count_hint": hints.get("comment_count_hint"),
        "is_finish": hints.get("is_finish"),
        "roots_read": len(comments),
        "roots_with_next_page": len(payloads),
        "replies_read": sum(len(c["replies"]) for c in comments),
        "reply_pages": pages, "comments": comments, "receipts": receipts,
        "per_root_reply_hints": per_root, "per_root_reply_hints_matched": hints_matched,
        "nodes_read": total_nodes, "coverage_closed": coverage_closed,
        "coverage_basis": coverage_basis,
        "request_shape": {"rpc": RPC, "service_type": 1, "page_size": args.page_size,
                          "guild_id_source": "same_page_public_network",
                          "channel_id_source": "url_subc_or_same_page_public_network"},
        "browser_error": initial.get("error") or evaluated.get("error"),
        "limitations": ["Service counters are hints; hidden or deleted roots are not proven.",
                        "Only public anonymous RPC fields are recorded; no header value, cookie, token or profile is read.",
                        "Reply pagination is bounded by max_pages and the site's own has_more/attach_info flags."],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "roots_read", "roots_with_next_page",
                                             "replies_read", "comment_count_hint", "is_finish",
                                             "coverage_closed", "complete")}, ensure_ascii=True))
    return 0 if comments else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=45)
    parser.add_argument("--page-size", type=int, default=5)
    parser.add_argument("--max-pages", type=int, default=20)
    args = parser.parse_args()
    if not 1 <= args.page_size <= 20:
        raise SystemExit("page_size must be between 1 and 20")
    if not 1 <= args.max_pages <= 50:
        raise SystemExit("max_pages must be between 1 and 50")
    run(args)


if __name__ == "__main__":
    main()
