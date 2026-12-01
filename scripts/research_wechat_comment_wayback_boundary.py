"""Certify the anonymous WeChat article-comment boundary.

The current mp.weixin.qq.com comment endpoint answers a verification page for
every anonymous action variant. Wayback indexes historical anonymous
getcomment URLs, but the snapshots themselves are not retrievable (HTTP 404).
Common Crawl and other archives fail closed. This is a boundary record, never
a claim that archived or current comment bodies were read.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

SCHEMA = "research-wechat-comment-wayback-boundary-v1"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def certify(manifest: dict[str, Any]) -> dict[str, Any]:
    f = manifest.get("findings") or {}
    checks = {
        "endpoint_verification_page": bool(f.get("comment_endpoint_all_return_verification_page")),
        "verification_sha256_present": bool(f.get("verification_body_sha256")),
        "wayback_index_has_anon_urls": bool(f.get("wayback_cdx_status") == 200
                                            and f.get("wayback_anon_getcomment_urls_indexed")),
        "wayback_snapshots_unretrievable": bool(f.get("wayback_snapshot_fetch_status") == 404
                                                 and not f.get("wayback_snapshot_payload_available")),
        "commoncrawl_failed_closed": bool(f.get("commoncrawl_index_status") == 504),
        "third_party_requires_credentials": bool(f.get("third_party_search")),
    }
    confirmed = bool(manifest.get("boundary_confirmed")) and all(checks.values())
    return {
        "schema": SCHEMA,
        "boundary_confirmed": confirmed,
        "complete": False,
        "checks": checks,
        "note": ("Anonymous current endpoint requires the WeChat client; archived "
                 "comment snapshots are indexed but not retrievable. Article body "
                 "and search-index routes remain covered by other adapters."),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--output")
    a = ap.parse_args()
    m = json.loads(Path(a.manifest).read_text(encoding="utf-8"))
    if m.get("schema") != SCHEMA:
        raise SystemExit("unexpected manifest schema")
    report = certify(m)
    out = Path(a.output) if a.output else Path("wechat-comment-boundary-certification.json")
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
