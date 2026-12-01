"""Bounded anonymous parameter probe for Weibo deep comments.

Uses a Weibo site-minted visitor session in memory only; no user cookie,
token, browser profile, captcha bypass, identity rotation or auto retry.
Records raw response hashes and never treats a hinted count as coverage.
"""
from __future__ import annotations
import os
import argparse, datetime, hashlib, json, sys
from pathlib import Path
from typing import Any
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from curl_cffi import requests as creq  # noqa: E402
import research_weibo_visitor_boundary as vb  # noqa: E402
SCHEMA = "research-weibo-new-param-probe-v1"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--post-id", default="5352434046339577")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    args = parser.parse_args(argv)
    out = Path(args.output_dir).resolve()
    marker = out / "new-param-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True)
    proxies = {"http": args.proxy, "https": args.proxy}
    session = creq.Session(impersonate="chrome")
    visitor = vb.mint_visitor(session, proxies)
    post = args.post_id
    mobile = "https://m.weibo.cn/comments/hotflow"
    mobile_ref = f"https://m.weibo.cn/detail/{post}"
    pc = "https://weibo.com/ajax/statuses/buildComments"
    pc_ref = f"https://weibo.com/{post}"
    probes: list[dict[str, Any]] = []

    def probe(label: str, url: str, params: dict[str, Any], referer: str) -> None:
        payload, receipt = vb.fetch_json(session, url, params, referer,
                                         proxies, out, "probe-" + label + ".json")
        rows = vb.rows_of(payload)
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        ids = [str(row.get("id") or row.get("idstr") or "") for row in rows
               if isinstance(row, dict)]
        probes.append({
            "probe": label, "ok": payload.get("ok"),
            "rows": len(rows), "unique_ids": len(set(ids)),
            "first_ids": ids[:3], "max_id_present": bool(data.get("max_id")),
            "total_hint": data.get("total"), "receipt": receipt,
        })

    base = {"id": post, "mid": post, "max_id_type": 0}
    for label, extra in (
        ("hotflow-base", {}),
        ("hotflow-count200", {"count": 200}),
        ("hotflow-child100", {"count": 200, "child_comment_count": 100}),
        ("hotflow-page2", {"page": 2, "count": 50}),
        ("hotflow-lack1", {"lack": 1, "count": 200}),
        ("hotflow-encoded", {"is_encoded": 1, "count": 200}),
    ):
        probe(label, mobile, dict(base, **extra), mobile_ref)

    first = out / "probe-hotflow-base.json"
    payload = json.loads(first.read_text(encoding="utf-8"))
    max_id = ((payload.get("data") or {}).get("max_id")
              if isinstance(payload.get("data"), dict) else None)
    if max_id:
        for max_type in (0, 1, 2, 3):
            probe(f"hotflow-next-type{max_type}", mobile,
                  dict(base, max_id=max_id, max_id_type=max_type,
                       count=200, child_comment_count=100), mobile_ref)

    for label, params in (
        ("pc-flow0", {"id": post, "flow": 0, "count": 200, "max_id": 0, "max_id_type": 0}),
        ("pc-flow1", {"id": post, "flow": 1, "count": 200, "max_id": 0, "max_id_type": 0}),
        ("pc-flow2", {"id": post, "flow": 2, "count": 200, "max_id": 0, "max_id_type": 0}),
        ("pc-flow3", {"id": post, "flow": 3, "count": 200, "max_id": 0, "max_id_type": 0}),
        ("pc-lazy", {"id": post, "flow": 0, "count": 200, "is_loader_lazyload": 1,
                     "is_repost": 1, "max_id": 0, "max_id_type": 0}),
    ):
        probe(label, pc, params, pc_ref)

    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "post_id": post, "visitor_cookie_names": visitor.get("cookie_names"),
        "visitor_status": [visitor.get("gen_status"), visitor.get("visitor_status")],
        "probes": probes, "complete": False,
        "authentication": "site_minted_anonymous_visitor",
        "cookies_read_from_user": False, "cookie_values_persisted": False,
        "tokens_read": False, "browser_profile_read": False,
        "challenge_solved": False, "identity_rotated": False,
        "automatic_retries": 0,
        "note": "Public parameter variants only. Hinted totals are clues, never coverage.",
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "probes": len(probes),
                      "max_rows": max((p["rows"] for p in probes), default=0),
                      "max_unique": max((p["unique_ids"] for p in probes), default=0),
                      "complete": False}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
