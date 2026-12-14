"""Read anonymous public X search results through a Nitter search RSS route.

One GET per public query shape at a fixed egress, with no login, cookie,
token, browser profile, captcha bypass, identity rotation or retry. Raw XML
is saved with SHA-256 and parsed status ids are de-duplicated; the result is
always complete=false because a public mirror exposes a bounded window.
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
import json
import re
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import research_nitter_public as nip  # noqa: E402

SCHEMA = "research-nitter-search-rss-v1"
DEFAULT_INSTANCE = "nitter.kareem.one"
DEFAULT_QUERIES = ("from:OpenAI", "openai lang:en", "from:elonmusk")
MAX_QUERIES = 8
PAUSE = re.compile(r"^(?:[0-9]|[0-9]\.[0-9]|10(?:\.0)?)$")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def parse_queries(value: str | None) -> list[str]:
    if value in (None, "", "auto"):
        return list(DEFAULT_QUERIES)
    rows = [q.strip() for q in value.split("|") if q.strip()]
    if not rows or len(rows) > MAX_QUERIES:
        raise ValueError(f"query_count_must_be_1_to_{MAX_QUERIES}")
    if any(len(q) > 160 for q in rows):
        raise ValueError("query_too_long")
    return rows


def run(args: argparse.Namespace) -> int:
    if args.instance != "auto" and not nip.INSTANCE.fullmatch(args.instance):
        raise ValueError("instance_must_be_a_bare_hostname_or_auto")
    proxy = nip.parse_proxy(args.proxy)
    pause = float(args.pause_seconds)
    queries = parse_queries(args.queries)
    ua_family = args.ua_family
    if ua_family == "auto":
        ua_family = "reader"
    out = Path(args.output_dir).resolve()
    marker = out / "nitter-search-rss-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    discovery_result = None
    if args.instance == "auto":
        import research_nitter_readiness as nr
        selected, selected_ua, discovery_result = nr.pick_instance(
            "search", None, proxy, args.insecure_tls, args.timeout,
            out / "instance-discovery", query=queries[0],
            ua_family=ua_family, response_format="rss",
        )
        if not selected:
            raise ValueError("no_search_capable_public_nitter_instance")
        args.instance = selected
        if args.ua_family == "auto":
            ua_family = selected_ua
    opener = nip.make_opener(proxy, args.insecure_tls)
    rows: list[dict[str, Any]] = []
    unique: dict[str, dict[str, Any]] = {}
    for index, query in enumerate(queries, 1):
        if index > 1 and pause:
            time.sleep(pause)
        url = f"https://{args.instance}/search/rss?f=tweets&q={quote(query)}"
        fetched = nip.fetch(
            url, opener, args.timeout,
            ua_family=ua_family, response_format="rss",
        )
        text = fetched["raw"].decode("utf-8", "replace")
        classification = nip.classify_error(fetched, text)
        items: list[dict[str, Any]] = []
        if classification is None and fetched.get("status") == 200:
            try:
                items = nip.parse_rss(fetched["raw"])
            except Exception:
                classification = "PARSE_ERROR"
        raw_name = f"search-{index:02d}.xml"
        (out / raw_name).write_bytes(fetched["raw"])
        status_ids = [item["id"] for item in items]
        for item in items:
            unique.setdefault(item["id"], {
                "id": item["id"], "query": query, "author": item.get("author"),
                "text": (item.get("text") or "")[:1200], "created_at": item.get("created_at"),
                "x_url": item.get("x_url"), "nitter_url": item.get("nitter_url"),
            })
        rows.append({
            "query": query, "url": url, "http_status": fetched.get("status"),
            "content_type": fetched.get("content_type"), "raw_file": raw_name,
            "raw_bytes": len(fetched["raw"]), "raw_sha256": nip.sha256(fetched["raw"]),
            "classification": classification, "items_found": len(items),
            "status_ids": status_ids[:20], "usable": bool(items) and classification is None,
        })
    result = {
        "schema": SCHEMA, "ok": any(row["usable"] for row in rows),
        "retrieved_at": utc_now(), "instance": args.instance, "proxy": args.proxy,
        "user_agent_family": ua_family,
        "instance_selected_automatically": discovery_result is not None,
        "instance_discovery_receipt": (
            "instance-discovery/result.json" if discovery_result is not None else None
        ),
        "queries": queries, "query_rows": rows, "unique_status_count": len(unique),
        "unique_status_ids": sorted(unique, reverse=True),
        "statuses": [unique[key] for key in sorted(unique, reverse=True)],
        "complete": False,
        "authentication": "none", "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "automatic_retries": 0,
        "limitations": [
            "One GET per query shape; 429, bot checks and 404 are retained as boundaries and never retried.",
            "A third-party mirror exposes a bounded, unstable window; no hidden, deleted or protected status is claimed.",
            "No cookie, token, browser profile, login state, CAPTCHA solution or identity rotation is used.",
            "Only guid/link status ids from parsed RSS items are counted; quoted ids in descriptions are not coverage.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "schema": SCHEMA, "ok": result["ok"], "instance": args.instance,
        "queries": rows, "unique_status_count": result["unique_status_count"],
        "complete": False,
    }, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--instance", default=DEFAULT_INSTANCE)
    parser.add_argument("--queries", help="query shapes separated by |; default is three audited shapes")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--timeout", type=int, default=20)
    parser.add_argument("--pause-seconds", default="2.0")
    parser.add_argument("--insecure-tls", action="store_true")
    parser.add_argument("--ua-family", default="auto", choices=("auto", "reader", "browser"))
    args = parser.parse_args(argv)
    if not PAUSE.fullmatch(args.pause_seconds):
        raise ValueError("pause_seconds_must_be_0_to_10")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())