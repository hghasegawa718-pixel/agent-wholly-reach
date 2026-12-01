"""Recover anonymous X search through a freshly verified public Nitter RSS instance.

Runs the per-capability readiness probe first, selects a current search-capable
public mirror, then reads the caller's query shapes through that mirror's RSS
search route. Raw RSS XML and both receipts are retained with SHA-256. No
login, cookie, token, browser profile, CAPTCHA bypass, identity rotation or
automatic retry. This is a bounded third-party mirror window, complete=false.
"""
from __future__ import annotations
import os

import argparse
import datetime
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import research_nitter_readiness as readiness  # noqa: E402
import research_nitter_search_rss_1180 as nsearch  # noqa: E402

SCHEMA = "research-x-nitter-search-recovery-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "x-nitter-search-recovery-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=False)

    instances = readiness.parse_instances(args.instances)
    probe_result = readiness.probe_all(
        ["search"], instances, {}, {"search": args.canary_query}, None,
        args.proxy, False, args.timeout, out / "instance-discovery",
        "reader", "rss", True, args.max_age_hours,
    )
    healthy = probe_result.get("healthy_by_capability", {}).get("search") or []
    if not healthy:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "no_search_capable_public_instance"}, ensure_ascii=True))
        marker.write_text(json.dumps({"schema": SCHEMA, "status": "failed",
                                      "error": "no_search_capable_public_instance",
                                      "readiness_sha256": sha(out / "instance-discovery/result.json")},
                                     ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 2
    selected = healthy[0]
    if args.instance != "auto":
        if args.instance not in healthy:
            print(json.dumps({"schema": SCHEMA, "status": "failed",
                              "error": "requested_instance_not_healthy"}, ensure_ascii=True))
            return 2
        selected = args.instance

    search_args = argparse.Namespace(
        instance=selected, queries=args.queries, output_dir=str(out / "search"),
        proxy=args.proxy, timeout=args.timeout, pause_seconds=args.pause_seconds,
        insecure_tls=False, ua_family="reader",
    )
    nsearch.run(search_args)
    search_path = out / "search/nitter-search-rss-result.json"
    search_result = json.loads(search_path.read_text(encoding="utf-8"))
    probe_path = out / "instance-discovery/result.json"

    raw_receipts = []
    for row in search_result.get("query_rows") or []:
        raw = out / "search" / row.get("raw_file", "")
        if raw.is_file():
            raw_receipts.append({
                "query": row.get("query"), "url": row.get("url"),
                "http_status": row.get("http_status"),
                "items_found": row.get("items_found"),
                "file": "search/" + raw.name, "bytes": raw.stat().st_size,
                "sha256": sha(raw),
            })

    result = {
        "schema": SCHEMA, "status": "ok" if search_result.get("ok") else "failed",
        "retrieved_at": utc_now(), "selected_instance": selected,
        "healthy_search_instances": healthy,
        "canary_query": args.canary_query,
        "queries": search_result.get("queries") or [],
        "unique_status_count": search_result.get("unique_status_count") or 0,
        "unique_status_ids": search_result.get("unique_status_ids") or [],
        "statuses": search_result.get("statuses") or [],
        "receipts": {
            "readiness": {"file": "instance-discovery/result.json",
                          "sha256": sha(probe_path)},
            "search": {"file": "search/nitter-search-rss-result.json",
                       "sha256": sha(search_path)},
            "raw_rss": raw_receipts,
        },
        "complete": False,
        "authentication": "none", "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "automatic_retries": 0,
        "limitations": [
            "A readiness canary and this RSS window do not prove every future query is available.",
            "A third-party mirror exposes a bounded, unstable subset; protected statuses are not claimed.",
            "No login, cookie, token, browser profile, captcha bypass or identity rotation is used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "schema": SCHEMA, "status": result["status"],
        "selected_instance": selected, "healthy_instances": len(healthy),
        "queries": len(result["queries"]),
        "unique_status_count": result["unique_status_count"],
        "complete": False,
    }, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queries", required=True, help="query shapes separated by |")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--instances", default="auto")
    parser.add_argument("--instance", default="auto")
    parser.add_argument("--canary-query", default=readiness.CANARY_QUERY)
    parser.add_argument("--max-age-hours", type=float, default=24)
    parser.add_argument("--pause-seconds", default="2.0")
    parser.add_argument("--timeout", type=int, default=25)
    args = parser.parse_args()
    raise SystemExit(run(args))


if __name__ == "__main__":
    main()
