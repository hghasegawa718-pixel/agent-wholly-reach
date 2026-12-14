"""Per-capability anonymous Nitter readiness probe.

A Nitter host that serves a fresh public timeline is not necessarily a usable
search or status host: search routes commonly return Gandalf/Anubis/Cloudflare
challenges while the same host's RSS timeline remains fresh. This adapter
probes capabilities independently with a public feed-reader User-Agent for RSS
and the existing browser UA for HTML, treats challenge bodies as BOT_CHECK
rather than a parse error, and requires a freshness canary before selecting an
instance. It reads only public routes, never cookies, tokens, browser profiles
or logged-in pages, and saves raw bytes plus SHA-256 for every one-shot probe.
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
import email.utils
import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import research_nitter_public as nip  # noqa: E402


SCHEMA = "research-nitter-readiness-v1"
CANARY_HANDLE = "Reuters"
CANARY_QUERY = "OpenAI"
CANARY_POST_ID = None
DEFAULT_MAX_AGE_HOURS = 24
MAX_INSTANCES = 12
CANDIDATES = (
    "nitter.meowing.monster",
    "nitter.mizuki.st",
    "nitter.mie.foundation",
    "shitter.thepixora.com",
    "nitter.netbub.com",
    "nitter.jaydenha.uk",
    "nitter.kareem.one",
)
CAPABILITIES = ("timeline", "search", "status")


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


def parse_capabilities(value: str | None) -> list[str]:
    if value in (None, "", "auto"):
        return list(CAPABILITIES)
    rows = [part.strip() for part in value.split(",") if part.strip()]
    if not rows or len(rows) > len(CAPABILITIES):
        raise ValueError("too_many_capabilities")
    for row in rows:
        if row not in CAPABILITIES:
            raise ValueError("unknown_capability")
    if len(set(rows)) != len(rows):
        raise ValueError("duplicate_capability")
    return rows


def age_hours(published: str | None) -> float | None:
    if not published:
        return None
    try:
        parsed = email.utils.parsedate_to_datetime(published)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=datetime.timezone.utc)
        return round(
            (datetime.datetime.now(datetime.timezone.utc) - parsed).total_seconds() / 3600,
            2,
        )
    except (TypeError, ValueError):
        return None


def route_for(
    capability: str, handle: str | None, query: str | None,
    post_id: str | None, response_format: str,
) -> str:
    if capability == "timeline":
        if not handle or not nip.HANDLE.fullmatch(handle):
            raise ValueError("timeline_capability_requires_public_handle")
        path = f"/{quote(handle)}"
        return path + ("/rss" if response_format == "rss" else "")
    if capability == "search":
        if not query or not query.strip():
            raise ValueError("search_capability_requires_query")
        route = "/search/rss" if response_format == "rss" else "/search"
        return f"{route}?f=tweets&q={quote(query)}"
    if capability == "status":
        if not handle or not nip.HANDLE.fullmatch(handle):
            raise ValueError("status_capability_requires_public_handle")
        if not post_id or not nip.POST_ID.fullmatch(post_id):
            raise ValueError("status_capability_requires_numeric_post_id")
        return f"/{quote(handle)}/status/{post_id}"
    raise ValueError("unknown_capability")


def probe_one(
    capability: str, host: str, opener: Any, timeout: int,
    output_dir: Path, handle: str | None, query: str | None,
    post_id: str | None, ua_family: str, response_format: str,
    canary: bool, max_age_hours: float, index: int,
) -> dict[str, Any]:
    route = route_for(capability, handle, query, post_id, response_format)
    url = f"https://{host}{route}"
    fetched = nip.fetch(
        url, opener, timeout,
        ua_family=ua_family, response_format=response_format,
    )
    text = fetched["raw"].decode("utf-8", "replace")
    classification = nip.classify_error(fetched, text)
    if (
        classification is None
        and response_format == "rss"
        and "html" in (fetched.get("content_type") or "").lower()
    ):
        classification = "UNEXPECTED_CONTENT_TYPE"
    items: list[dict[str, Any]] = []
    if classification is None and fetched.get("status") == 200:
        try:
            if response_format == "rss":
                items = nip.parse_rss(fetched["raw"])
            else:
                items = nip.parse_html(text, include_main=(capability == "status"))
        except Exception:
            classification = "PARSE_ERROR"
    newest_pub = None
    newest_age = None
    if response_format == "rss" and items:
        pubs = [(item.get("created_at") or "").strip() for item in items]
        pubs = [pub for pub in pubs if pub]
        if pubs:
            newest_pub = pubs[0]
            newest_age = age_hours(newest_pub)
    healthy = (
        classification is None
        and fetched.get("status") == 200
        and bool(items)
        and (
            not canary
            or capability == "status"
            or (newest_age is not None and newest_age <= max_age_hours)
        )
    )
    raw_name = f"{capability}-{index:02d}.{'xml' if response_format == 'rss' else 'html'}"
    receipt_name = f"{capability}-{index:02d}.json"
    (output_dir / raw_name).write_bytes(fetched["raw"])
    row = {
        "capability": capability,
        "instance": host,
        "url": url,
        "user_agent_family": ua_family,
        "fetched_at": utc_now(),
        "http_status": fetched.get("status"),
        "content_type": fetched.get("content_type"),
        "raw_file": raw_name,
        "raw_sha256": nip.sha256(fetched["raw"]),
        "raw_bytes": len(fetched["raw"]),
        "items_found": len(items),
        "newest_pub": newest_pub,
        "newest_age_hours": newest_age,
        "classification": classification,
        "healthy": healthy,
    }
    if fetched.get("error"):
        row["error"] = fetched["error"]
    (output_dir / receipt_name).write_text(
        json.dumps(row, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return row


def probe_all(
    capabilities: list[str], instances: list[str],
    handles: dict[str, str], queries: dict[str, str], post_id: str | None,
    proxy: str | None, insecure_tls: bool, timeout: int, output_dir: Path,
    ua_family: str, response_format: str, canary: bool,
    max_age_hours: float,
) -> dict[str, Any]:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError("output_dir_must_be_absent_or_empty_to_avoid_replay")
    output_dir.mkdir(parents=True, exist_ok=True)
    opener = nip.make_opener(proxy, insecure_tls)
    rows: list[dict[str, Any]] = []
    for capability in capabilities:
        for index, host in enumerate(instances, 1):
            rows.append(probe_one(
                capability, host, opener, timeout, output_dir,
                handles.get(capability), queries.get(capability), post_id,
                ua_family, response_format, canary, max_age_hours, index,
            ))
    healthy_by_capability = {
        capability: [
            row["instance"] for row in rows
            if row["capability"] == capability and row["healthy"]
        ]
        for capability in capabilities
    }
    result = {
        "schema": SCHEMA,
        "ok": True,
        "generated_at": utc_now(),
        "capabilities": capabilities,
        "instances": instances,
        "user_agent_family": ua_family,
        "response_format": response_format,
        "canary": canary,
        "canary_handle": CANARY_HANDLE,
        "canary_query": CANARY_QUERY,
        "max_age_hours": max_age_hours,
        "proxy_used": proxy,
        "proxy_tls_verification_disabled": bool(insecure_tls),
        "healthy_by_capability": healthy_by_capability,
        "rows": rows,
        "complete": False,
        "limitations": [
            "One public canary window cannot prove every future query or status is available.",
            "Challenge responses are recorded as BOT_CHECK and are never bypassed.",
            "No cookies, tokens, browser profiles, logged-in pages or CAPTCHA solvers are used.",
        ],
    }
    (output_dir / "result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return result


def pick_instance(
    capability: str, handle: str | None, proxy: str | None,
    insecure_tls: bool, timeout: int, output_dir: Path,
    query: str | None = None, post_id: str | None = None,
    ua_family: str = "auto", response_format: str = "rss",
) -> tuple[str | None, str, dict[str, Any] | None]:
    if ua_family == "auto":
        ua_family = "reader" if response_format == "rss" else "browser"
    handles = {capability: handle or CANARY_HANDLE}
    queries = {capability: query or CANARY_QUERY}
    if capability == "status" and not post_id:
        post_id = CANARY_POST_ID
    result = probe_all(
        [capability], list(CANDIDATES), handles, queries, post_id,
        proxy, insecure_tls, timeout, output_dir, ua_family,
        response_format, canary=True, max_age_hours=DEFAULT_MAX_AGE_HOURS,
    )
    healthy = result["healthy_by_capability"].get(capability, [])
    if not healthy:
        return None, ua_family, result
    return healthy[0], ua_family, {
        "kind": "capability-readiness",
        "receipt": "instance-discovery/result.json",
        "selected_instance": healthy[0],
        "capability": capability,
        "healthy_instances": healthy,
        "schema": SCHEMA,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--capabilities", default="timeline,search")
    parser.add_argument("--instances", default="auto")
    parser.add_argument("--handle", default=CANARY_HANDLE)
    parser.add_argument("--query", default=CANARY_QUERY)
    parser.add_argument("--post-id")
    parser.add_argument("--ua-family", default="auto", choices=("auto", "reader", "browser"))
    parser.add_argument("--response-format", default="rss", choices=("rss", "html"))
    parser.add_argument("--no-canary", action="store_true")
    parser.add_argument("--max-age-hours", type=float, default=DEFAULT_MAX_AGE_HOURS)
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--proxy", help="optional local http(s) host:port, no credentials")
    parser.add_argument("--insecure-tls", action="store_true")
    args = parser.parse_args(argv)
    try:
        capabilities = parse_capabilities(args.capabilities)
        instances = parse_instances(args.instances)
        proxy = nip.parse_proxy(args.proxy)
        if args.ua_family == "auto":
            ua_family = "reader" if args.response_format == "rss" else "browser"
        else:
            ua_family = args.ua_family
        handles = {cap: args.handle for cap in capabilities}
        queries = {cap: args.query for cap in capabilities}
        result = probe_all(
            capabilities, instances, handles, queries, args.post_id,
            proxy, args.insecure_tls, args.timeout, Path(args.output_dir),
            ua_family, args.response_format, not args.no_canary,
            args.max_age_hours,
        )
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": {"code": "INVALID_ARGUMENT", "detail": str(exc)}}))
        return 2
    print(json.dumps({
        "ok": True, "schema": SCHEMA,
        "healthy_by_capability": result["healthy_by_capability"],
        "output_dir": args.output_dir,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
