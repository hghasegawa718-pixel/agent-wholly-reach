"""V2EX adapter — anonymous read of hot topics, nodes, topics, and replies.

V2EX exposes a small public JSON API with no key:
    /api/topics/hot.json
    /api/topics/show.json?id=<id> | ?node_name=<node> | ?username=<user>
    /api/replies/show.json?topic_id=<id>

Requests go through the shared fetch ladder for the same reason research_github does: direct
TLS is unreliable on this machine.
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
import json
import sys
from pathlib import Path
from typing import Any

SCHEMA = "research-v2ex-v1"
BASE = "https://www.v2ex.com"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def get_json(path: str, timeout: float) -> tuple[Any, str]:
    url = path if path.startswith("http") else f"{BASE}{path}"
    try:
        import research_fetch_fallback as ff
        result = ff.fetch(url, timeout=timeout, want="text")
    except Exception as exc:  # noqa: BLE001
        return None, f"{type(exc).__name__}: {str(exc)[:100]}"
    body = str(result.get("text") or "")
    if not result.get("ok") or not body.strip():
        return None, f"ladder_failed:{result.get('via')}"
    start = min((i for i in (body.find("["), body.find("{")) if i >= 0), default=-1)
    payload = body[start:] if start >= 0 else body
    try:
        return json.loads(payload), ""
    except ValueError:
        return None, "not_json"


def topic_item(row: dict) -> dict:
    content = str(row.get("content") or "")
    return {
        "id": str(row.get("id")),
        "kind": "topic",
        "title": str(row.get("title") or ""),
        "url": str(row.get("url") or ""),
        "text": "\n".join(filter(None, [
            str(row.get("title") or ""),
            content,
            f"node={row.get('node', {}).get('name') if isinstance(row.get('node'), dict) else ''} "
            f"replies={row.get('replies')}",
        ])),
        "author": (row.get("member") or {}).get("username") if isinstance(row.get("member"), dict) else "",
        "created": row.get("created"),
    }


def run(args) -> int:
    out = Path(args.output_dir).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    items: list[dict] = []
    note = ""

    if args.node:
        data, note = get_json(f"/api/topics/show.json?node_name={args.node}", args.timeout)
    elif args.topic_id:
        data, note = get_json(f"/api/topics/show.json?id={args.topic_id}", args.timeout)
    elif args.username:
        data, note = get_json(f"/api/topics/show.json?username={args.username}", args.timeout)
    elif args.replies_of:
        data, note = get_json(f"/api/replies/show.json?topic_id={args.replies_of}", args.timeout)
        if isinstance(data, list):
            for row in data[: args.limit]:
                items.append({
                    "id": f"reply:{row.get('id')}", "kind": "comment",
                    "title": f"reply in {args.replies_of}",
                    "text": str(row.get("content") or "")[:8000],
                    "author": (row.get("member") or {}).get("username")
                    if isinstance(row.get("member"), dict) else "",
                })
        data = None
    else:
        data, note = get_json("/api/topics/hot.json", args.timeout)

    if isinstance(data, list):
        for row in data[: args.limit]:
            items.append(topic_item(row))

    envelope: dict[str, Any] = {
        "ok": bool(items), "schema": SCHEMA, "platform": "v2ex", "retrieved_at": utc_now(),
        "access_mode": "anonymous", "items": items, "rows_returned": len(items),
        "stop_reason": "OK" if items else (note or "EMPTY"),
        "complete": bool(items) and not note,
        "query": {"node": args.node, "topic_id": args.topic_id, "username": args.username,
                  "replies_of": args.replies_of},
        "limitations": [
            "V2EX public API returns the first page only; deep paging needs the HTML pages.",
            "No authentication: private nodes and member-only content stay out of scope.",
        ],
    }
    if note:
        envelope["note"] = note
    for name in ("result.json", "run-summary.json"):
        try:
            (out / name).write_text(json.dumps(envelope, ensure_ascii=False, indent=1),
                                    encoding="utf-8")
        except OSError:
            pass
    print(json.dumps({k: envelope.get(k) for k in ("schema", "ok", "rows_returned",
                                                   "stop_reason")}, ensure_ascii=True))
    return 0 if items else 2


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="", help="v2ex topic url (id is extracted)")
    ap.add_argument("--node", default="")
    ap.add_argument("--topic-id", default="")
    ap.add_argument("--username", default="")
    ap.add_argument("--replies-of", default="", help="topic id whose replies to read")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--output-dir", required=True)
    return ap


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass
    args = build_parser().parse_args(argv)
    if args.url and not (args.node or args.topic_id or args.replies_of):
        import re
        m = re.search(r"v2ex\.com/t/(\d+)", args.url)
        if m:
            args.topic_id = m.group(1)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
