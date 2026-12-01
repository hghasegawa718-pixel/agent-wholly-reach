"""Union anonymous X search across several freshly verified Nitter RSS mirrors.

The existing recovery adapter uses one healthy mirror. This adapter runs the
same public query shapes through up to --max-instances currently healthy
search mirrors, deduplicates statuses by id, and retains every raw RSS file
with SHA-256. No login, cookie, token, browser profile, CAPTCHA bypass,
identity rotation or automatic retry. Every result is complete=false.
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

SCHEMA = "research-x-nitter-search-union-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fail(out: Path, error: str, extra: dict[str, Any] | None = None) -> int:
    marker = out / "x-nitter-search-union-result.json"
    body = {"schema": SCHEMA, "status": "failed", "error": error}
    if extra:
        body.update(extra)
    marker.write_text(json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(body, ensure_ascii=True))
    return 2


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "x-nitter-search-union-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=False)

    instances = readiness.parse_instances(args.instances)
    probe = readiness.probe_all(
        ["search"], instances, {}, {"search": args.canary_query}, None,
        args.proxy, False, args.timeout, out / "instance-discovery",
        "reader", "rss", True, args.max_age_hours,
    )
    healthy = probe.get("healthy_by_capability", {}).get("search") or []
    if not healthy:
        return fail(out, "no_search_capable_public_instance", {
            "readiness_sha256": sha(out / "instance-discovery/result.json")})
    chosen = healthy[: args.max_instances]

    per_instance: list[dict[str, Any]] = []
    statuses: dict[str, dict[str, Any]] = {}
    raw_receipts: list[dict[str, Any]] = []
    for index, instance in enumerate(chosen, 1):
        sub = out / f"instance-{index:02d}"
        sub.mkdir(parents=True, exist_ok=True)
        search_args = argparse.Namespace(
            instance=instance, queries=args.queries, output_dir=str(sub),
            proxy=args.proxy, timeout=args.timeout, pause_seconds=args.pause_seconds,
            insecure_tls=False, ua_family="reader",
        )
        nsearch.run(search_args)
        search_path = sub / "nitter-search-rss-result.json"
        if not search_path.is_file():
            per_instance.append({"instance": instance, "ok": False,
                                 "error": "no_search_result_receipt"})
            continue
        search = json.loads(search_path.read_text(encoding="utf-8"))
        ids = list(search.get("unique_status_ids") or [])
        rows_by_id = {row.get("id"): row for row in search.get("statuses") or []}
        added = 0
        for sid in ids:
            if sid in statuses:
                statuses[sid].setdefault("seen_in", []).append(instance)
                continue
            row = dict(rows_by_id.get(sid) or {})
            row["id"] = sid
            row["seen_in"] = [instance]
            statuses[sid] = row
            added += 1
        per_instance.append({
            "instance": instance,
            "ok": bool(search.get("ok")),
            "unique_status_count": len(ids),
            "new_to_union": added,
            "search_result_sha256": sha(search_path),
            "query_rows": search.get("queries") or [],
        })
        for row in search.get("query_rows") or []:
            raw = sub / row.get("raw_file", "")
            if raw.is_file():
                raw_receipts.append({
                    "instance": instance, "query": row.get("query"),
                    "url": row.get("url"), "http_status": row.get("http_status"),
                    "items_found": row.get("items_found"),
                    "file": f"instance-{index:02d}/{raw.name}",
                    "bytes": raw.stat().st_size, "sha256": sha(raw),
                })

    ordered = sorted(statuses, reverse=True)
    result = {
        "schema": SCHEMA, "status": "ok" if statuses else "failed",
        "retrieved_at": utc_now(), "queries": nsearch.parse_queries(args.queries),
        "healthy_search_instances": healthy, "selected_instances": chosen,
        "max_instances": args.max_instances,
        "per_instance": per_instance,
        "unique_status_count": len(ordered),
        "unique_status_ids": ordered,
        "statuses": [statuses[key] for key in ordered],
        "receipts": {
            "readiness": {"file": "instance-discovery/result.json",
                          "sha256": sha(out / "instance-discovery/result.json")},
            "raw_rss": raw_receipts,
        },
        "complete": False,
        "authentication": "none", "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "automatic_retries": 0,
        "limitations": [
            "Each mirror exposes a bounded, unstable subset; union is not the X full index.",
            "A status seen on several mirrors is one status; repeats are never counted as coverage.",
            "Readiness and this RSS window do not prove future availability of any mirror.",
            "No login, cookie, token, browser profile, captcha bypass or identity rotation is used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "schema": SCHEMA, "status": result["status"],
        "instances": len(chosen), "per_instance": [
            {"instance": row.get("instance"), "unique": row.get("unique_status_count"),
             "new": row.get("new_to_union")} for row in per_instance],
        "union_unique": len(ordered), "complete": False,
    }, ensure_ascii=True))
    return 0 if statuses else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queries", required=True, help="query shapes separated by |")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--instances", default="auto")
    parser.add_argument("--max-instances", type=int, default=4)
    parser.add_argument("--canary-query", default=readiness.CANARY_QUERY)
    parser.add_argument("--max-age-hours", type=float, default=24)
    parser.add_argument("--pause-seconds", default="2.0")
    parser.add_argument("--timeout", type=int, default=25)
    args = parser.parse_args()
    if not 2 <= args.max_instances <= 8:
        raise SystemExit("max_instances_must_be_2_to_8")
    raise SystemExit(run(args))


if __name__ == "__main__":
    main()
