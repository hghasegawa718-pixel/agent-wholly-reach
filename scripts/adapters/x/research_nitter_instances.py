"""Discover a usable anonymous Nitter instance from a small public candidate set.

The probe performs one credential-free GET per candidate and saves the raw
response plus a SHA-256 receipt. It never reads Cookie, token, browser profile
or logged-in content. A candidate is usable only when its public RSS route
returns HTTP 200 with at least one parseable public status. 403, 429, bot
checks, empty feeds and transport failures are recorded as boundary evidence
and are never bypassed or retried.

This module also provides pick_instance() so research_nitter_public.py can
use --instance auto as a bounded fallback.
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
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import research_nitter_public as nip  # noqa: E402


SCHEMA = "research-nitter-instances-v1"
CANDIDATES = (
    "nitter.mie.foundation",
    "nitter.jaydenha.uk",
    "nitter.meowing.monster",
    "nitter.kareem.one",
)
MAX_INSTANCES = 12


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def parse_instances(value: str | None) -> list[str]:
    if value in (None, "", "auto"):
        return list(CANDIDATES)
    rows = [part.strip() for part in value.split(",") if part.strip()]
    if not rows or len(rows) > MAX_INSTANCES:
        raise ValueError("instance_count_must_be_between_1_and_12")
    for host in rows:
        if not nip.INSTANCE.fullmatch(host):
            raise ValueError("instance_must_be_a_bare_hostname")
    if len(set(rows)) != len(rows):
        raise ValueError("duplicate_instance")
    return rows


def probe_instances(
    instances: list[str],
    handle: str | None,
    opener: Any,
    timeout: int,
    output_dir: Path,
    query: str | None = None,
) -> dict[str, Any]:
    if query is not None:
        if not query.strip():
            raise ValueError("query_must_not_be_empty")
        route = f"/search/rss?f=tweets&q={quote(query)}"
        selector = {"query": query}
    else:
        if not handle or not nip.HANDLE.fullmatch(handle):
            raise ValueError("handle_must_be_a_public_x_username")
        route = f"/{handle}/rss"
        selector = {"handle": handle}
    output_dir.mkdir(parents=True, exist_ok=True)
    if any(output_dir.iterdir()):
        raise ValueError("discovery_output_dir_must_be_absent_or_empty")
    rows: list[dict[str, Any]] = []
    for index, instance in enumerate(instances, 1):
        url = f"https://{instance}{route}"
        fetched = nip.fetch(
            url, opener, timeout, ua_family="reader", response_format="rss"
        )
        text = fetched["raw"].decode("utf-8", "replace")
        classification = nip.classify_error(fetched, text)
        items: list[dict[str, Any]] = []
        if classification is None and fetched.get("status") == 200:
            try:
                items = nip.parse_rss(fetched["raw"])
            except Exception:
                classification = "PARSE_ERROR"
        raw_name = f"instance-{index:02d}.xml"
        (output_dir / raw_name).write_bytes(fetched["raw"])
        row = {
            "instance": instance,
            "url": url,
            "http_status": fetched.get("status"),
            "content_type": fetched.get("content_type"),
            "raw_file": raw_name,
            "raw_sha256": nip.sha256(fetched["raw"]),
            "raw_bytes": len(fetched["raw"]),
            "items_found": len(items),
            "status_ids": [item["id"] for item in items[:20]],
            "classification": classification,
            "usable": bool(items) and classification is None,
        }
        if fetched.get("error"):
            row["error"] = fetched["error"]
        (output_dir / f"instance-{index:02d}.json").write_text(
            json.dumps(row, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        rows.append(row)
    usable = [row["instance"] for row in rows if row["usable"]]
    result = {
        "schema": SCHEMA,
        "ok": True,
        "generated_at": utc_now(),
        "selector": selector,
        "candidates": instances,
        "probed": len(rows),
        "usable_instances": usable,
        "selected_instance": usable[0] if usable else None,
        "complete": False,
        "instances": rows,
        "limitations": [
            "One RSS GET per candidate; instance health can change after this probe.",
            "A public mirror cannot prove hidden, deleted or rate-limited statuses are absent.",
            "No cookies, tokens, browser profiles, logged-in pages or captcha bypasses are used.",
        ],
    }
    (output_dir / "result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return result


def pick_instance(
    handle: str | None,
    proxy: str | None,
    insecure_tls: bool,
    timeout: int,
    output_dir: Path,
    instances: list[str] | None = None,
    query: str | None = None,
) -> tuple[str | None, dict[str, Any]]:
    opener = nip.make_opener(proxy, insecure_tls)
    result = probe_instances(
        instances or list(CANDIDATES), handle, opener, timeout, output_dir, query
    )
    return result["selected_instance"], result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--handle")
    parser.add_argument("--query")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--instances", help="comma-separated bare hostnames; default is the audited candidate set")
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--proxy", help="optional local http(s) host:port, no credentials")
    parser.add_argument("--insecure-tls", action="store_true")
    args = parser.parse_args(argv)
    try:
        instances = parse_instances(args.instances)
        proxy = nip.parse_proxy(args.proxy)
        if bool(args.handle) == bool(args.query):
            raise ValueError("provide_exactly_one_of_handle_or_query")
        result = pick_instance(
            args.handle, proxy, args.insecure_tls, args.timeout,
            Path(args.output_dir), instances, args.query,
        )[1]
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": {"code": "INVALID_ARGUMENT", "detail": str(exc)}}))
        return 2
    print(json.dumps({
        "ok": True, "schema": SCHEMA, "probed": result["probed"],
        "usable_instances": result["usable_instances"],
        "selected_instance": result["selected_instance"],
        "complete": False, "output_dir": args.output_dir,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
