"""Read public Reddit comment trees via official Redlib instances over Jina Reader.

Reddit's own .json/.rss endpoints are blocked on some networks. Public Redlib
frontends mirror the same anonymous pages, and the official instance list is
published at redlib-org/redlib-instances. This adapter fetches that list, then
reads a post page through the official Jina Reader mirror. Comment nesting is
expressed by Markdown blockquote depth, so a parent/child edge is derived from
the nearest shallower comment. No login, cookie, token, browser profile or
identity rotation. All samples are bounded and stay complete=false.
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
from pathlib import Path
from typing import Any
from urllib.parse import quote

from research_jina_reader import fetch_reader

SCHEMA = "research-reddit-redlib-jina-v1"
INSTANCES_URL = ("https://raw.githubusercontent.com/redlib-org/"
                 "redlib-instances/main/instances.json")
MIRROR = "https://r.jinaai.cn/"

COMMENT_LINK = re.compile(
    r"\[u/([^\]]+)\]")
COMMENT_ID = re.compile(r"/([a-z0-9]{6,})/\?context=3")
HINT = re.compile(r"(\d[\d,]*)\s+comments?\s+sorted by", re.I)


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def parse_body(body: str) -> dict[str, Any]:
    lines = body.splitlines()
    nodes: list[dict[str, Any]] = []
    stack: list[tuple[int, str]] = []  # (depth, id)
    for index, line in enumerate(lines):
        match = COMMENT_LINK.search(line)
        id_match = COMMENT_ID.search(line)
        if not match or not id_match:
            continue
        depth = len(line) - len(line.lstrip("> "))
        prefix = len(line) - len(line.lstrip(">"))
        depth = line.count(">")
        comment_id = id_match.group(1)
        while stack and stack[-1][0] >= depth:
            stack.pop()
        parent = stack[-1][1] if stack else None
        # body text is the first non-empty markdown line after the header
        text = ""
        for follow in lines[index + 1:index + 8]:
            stripped = follow.strip().lstrip(">").strip()
            if stripped and not stripped.startswith("[u/") and not stripped.startswith("["):
                text = stripped
                break
        nodes.append({
            "id": comment_id,
            "parent_id": parent,
            "depth": depth,
            "author": match.group(1),
            "text": text,
            "line": index,
        })
        stack.append((depth, comment_id))
    hint_match = HINT.search(body)
    hint = int(hint_match.group(1).replace(",", "")) if hint_match else None
    return {
        "nodes": nodes,
        "unique_ids": len({node["id"] for node in nodes}),
        "parent_child_edges": sum(1 for node in nodes if node["parent_id"]),
        "comment_count_hint": hint,
        "max_depth": max((node["depth"] for node in nodes), default=0),
    }


def fetch_instances(proxy: str | None, timeout: int) -> dict[str, Any]:
    got = fetch_reader(INSTANCES_URL, proxy, timeout)
    if got["status"] != "ok":
        return {"status": "failed", "transport": got}
    text = got["text"]
    marker = "Markdown Content:\n"
    body = text.split(marker, 1)[1] if marker in text else text
    start = body.find("{")
    data = json.loads(body[start:])
    hosts = [row["url"].rstrip("/") for row in data.get("instances", [])
             if isinstance(row.get("url"), str) and row["url"].startswith("https://")]
    return {"status": "ok", "updated": data.get("updated"), "instances": hosts,
            "sha256": hashlib.sha256(got["raw"]).hexdigest()}


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "reddit-redlib-jina-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    ilist = fetch_instances(args.proxy, args.timeout)
    if ilist["status"] != "ok":
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "instance_list_unavailable"}))
        return 2
    path = args.path
    if not path.startswith("/r/") or "/comments/" not in path:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "reddit_post_path_required"}))
        return 2
    results: list[dict[str, Any]] = []
    best: dict[str, Any] | None = None
    for base in ilist["instances"][:args.max_instances]:
        target = base + path
        got = fetch_reader(target, args.proxy, args.timeout)
        rec: dict[str, Any] = {
            "instance": base, "status": got["status"],
            "reader": got.get("reader"), "http_status": got.get("http_status"),
            "bytes": got.get("bytes"),
            "sha256": hashlib.sha256(got["raw"]).hexdigest() if got["raw"] else None,
        }
        if got["status"] == "ok":
            body = got["text"].split("Markdown Content:\n", 1)[-1]
            parsed = parse_body(body)
            rec.update(parsed)
            text = got["text"][:600]
            rec["challenge"] = bool(re.search(
                r"Just a moment|Verify You're Human|not a bot|Reddit blocked this request|Bad Request|EOF while parsing",
                text, re.I))
            name = base.split("//", 1)[-1].replace(".", "_")
            (out / f"reader-{name}.txt").write_bytes(got["raw"])
            if parsed["nodes"] and not rec["challenge"] and (best is None or
                                         len(parsed["nodes"]) > best["nodes_count"]):
                best = dict(rec)
                best["nodes_count"] = len(parsed["nodes"])
                best["body"] = body
        results.append(rec)
    if best is None:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "no_readable_instance", "instances_tried": len(results)}))
        return 2
    (out / "reddit-redlib-jina-result.json").write_text(
        json.dumps({
            "schema": SCHEMA, "retrieved_at": utc_now(), "status": "ok",
            "post_path": path, "instance_list_updated": ilist.get("updated"),
            "instance_list_sha256": ilist.get("sha256"),
            "selected_instance": best["instance"],
            "comment_count_hint": best.get("comment_count_hint"),
            "nodes": best["nodes"],
            "unique_ids": best["unique_ids"],
            "parent_child_edges": best["parent_child_edges"],
            "max_depth": best["max_depth"],
            "instances": results,
            "authentication": "none", "cookies_read": False,
            "automatic_retries": 0, "complete": False,
            "limitations": [
                "Public Redlib instances are community operated and may change availability.",
                "Markdown blockquote depth is a display projection of nesting, not a server parent id.",
                "Platform comment counts are hints, not proof of equal coverage.",
                "No login, cookie, browser profile, token or identity rotation is used.",
            ],
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": "ok",
                      "instance": best["instance"],
                      "comment_count_hint": best.get("comment_count_hint"),
                      "nodes": best["unique_ids"],
                      "parent_child_edges": best["parent_child_edges"],
                      "max_depth": best["max_depth"], "complete": False},
                     ensure_ascii=True))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--path", required=True,
                   help="/r/<sub>/comments/<id>/... Reddit post path")
    p.add_argument("--max-instances", type=int, default=12)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--proxy")
    p.add_argument("--timeout", type=int, default=30)
    args = p.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
