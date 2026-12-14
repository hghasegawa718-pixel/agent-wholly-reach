"""Test whether site-minted anonymous Weibo visitor cookies unlock deep comments.

The adapter generates a fresh visitor session through Weibo's public passport
endpoints, keeps its cookie values only in memory, and probes first-page plus
continuation calls on both m.weibo.cn hotflow and weibo.com PC AJAX. Cookie
names are recorded; values are never written. No user login, user cookie,
browser profile, captcha bypass, identity rotation or automatic retry.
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
import hashlib
import json
import random
import re
from pathlib import Path
from typing import Any

from curl_cffi import requests as creq

HERE = Path(__file__).resolve().parent
SCHEMA = "research-weibo-visitor-boundary-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def mint_visitor(session: Any, proxies: dict[str, str]) -> dict[str, Any]:
    headers = {"User-Agent": UA, "Referer": "https://weibo.com/"}
    fingerprint = json.dumps({
        "os": "1", "browser": "Chrome140,0,0,0", "fonts": "undefined",
        "screenInfo": "1920*1080*24", "plugins": "",
    }, separators=(",", ":"))
    first = session.post("https://passport.weibo.com/visitor/genvisitor",
                         data={"cb": "gen_callback", "fp": fingerprint},
                         headers=headers, timeout=30, proxies=proxies)
    match = re.search(r"gen_callback\((.*)\);?", first.text, re.S)
    if not match:
        raise ValueError("genvisitor_jsonp_missing")
    data = json.loads(match.group(1)).get("data") or {}
    params = {
        "a": "incarnate", "t": data["tid"],
        "w": 3 if data.get("new_tid") else 2,
        "c": f"{int(data.get('confidence') or 100):03d}",
        "gc": "", "cb": "cross_domain", "from": "weibo",
        "_rand": str(random.random()),
    }
    second = session.get("https://passport.weibo.com/visitor/visitor",
                         params=params, headers=headers, timeout=30, proxies=proxies)
    return {
        "gen_status": first.status_code, "gen_bytes": len(first.content),
        "gen_sha256": sha(first.content),
        "visitor_status": second.status_code, "visitor_bytes": len(second.content),
        "visitor_sha256": sha(second.content),
        "cookie_names": sorted(session.cookies.keys()),
    }


def fetch_json(session: Any, url: str, params: dict[str, Any],
               referer: str, proxies: dict[str, str], out: Path,
               name: str) -> tuple[dict[str, Any], dict[str, Any]]:
    headers = {"User-Agent": UA, "Referer": referer,
               "Accept": "application/json,text/plain,*/*",
               "X-Requested-With": "XMLHttpRequest"}
    response = session.get(url, params=params, headers=headers,
                           timeout=30, proxies=proxies)
    path = out / name
    path.write_bytes(response.content)
    receipt = {"file": name, "status": response.status_code,
               "bytes": len(response.content), "sha256": sha(response.content)}
    try:
        payload = json.loads(response.text)
    except ValueError:
        payload = {}
        receipt["error"] = "invalid_json"
    return payload, receipt


def rows_of(payload: dict[str, Any]) -> list[Any]:
    data = payload.get("data") or {}
    if isinstance(data, dict):
        rows = data.get("data") or []
        return rows if isinstance(rows, list) else []
    return []


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "weibo-visitor-boundary-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=False)
    proxies = {"http": args.proxy, "https": args.proxy}
    session = creq.Session(impersonate="chrome")
    visitor = mint_visitor(session, proxies)

    post = args.post_id
    mobile_url = "https://m.weibo.cn/comments/hotflow"
    mobile_ref = f"https://m.weibo.cn/detail/{post}"
    pc_url = "https://weibo.com/ajax/statuses/buildComments"
    pc_ref = f"https://weibo.com/{post}"

    first, first_receipt = fetch_json(
        session, mobile_url, {"id": post, "mid": post, "max_id_type": 0},
        mobile_ref, proxies, out, "hotflow-p1.json")
    first_rows = rows_of(first)
    max_id = ((first.get("data") or {}).get("max_id")
              if isinstance(first.get("data"), dict) else None)
    continuations: list[dict[str, Any]] = []
    receipts = {"hotflow_p1": first_receipt}
    for index, max_id_type in enumerate((0, 1), 1):
        payload, receipt = fetch_json(
            session, mobile_url,
            {"id": post, "mid": post, "max_id": max_id,
             "max_id_type": max_id_type},
            mobile_ref, proxies, out, f"hotflow-p2-type-{max_id_type}.json")
        continuations.append({
            "route": "hotflow", "max_id_type": max_id_type,
            "ok": payload.get("ok"), "rows": len(rows_of(payload)),
            "receipt": receipt,
        })
    pc_first, pc_first_receipt = fetch_json(
        session, pc_url,
        {"id": post, "flow": 1, "is_reload": 1, "count": 20, "max_id": 0,
         "max_id_type": 0}, pc_ref, proxies, out, "pc-ajax-p1.json")
    receipts["pc_ajax_p1"] = pc_first_receipt
    pc_max = ((pc_first.get("data") or {}).get("max_id")
              if isinstance(pc_first.get("data"), dict) else None)
    pc_second, pc_second_receipt = fetch_json(
        session, pc_url,
        {"id": post, "flow": 1, "is_reload": 0, "count": 20,
         "max_id": pc_max, "max_id_type": 0}, pc_ref, proxies, out,
        "pc-ajax-p2.json")
    continuations.append({
        "route": "pc_ajax", "max_id_type": 0,
        "ok": pc_second.get("ok"), "rows": len(rows_of(pc_second)),
        "receipt": pc_second_receipt,
    })

    confirmed = bool(first_rows and max_id and
                     all(row["rows"] == 0 for row in continuations))
    result = {
        "schema": SCHEMA, "status": "ok" if confirmed else "unresolved",
        "anonymous_visitor_boundary_confirmed": confirmed,
        "retrieved_at": utc_now(), "post_id": post,
        "visitor": visitor,
        "first_page": {"ok": first.get("ok"), "rows": len(first_rows),
                       "max_id_present": bool(max_id),
                       "total_hint": ((first.get("data") or {}).get("total")
                                      if isinstance(first.get("data"), dict) else None)},
        "continuations": continuations,
        "receipts": receipts,
        "complete": False, "authentication": "none",
        "cookies_read_from_user": False, "cookie_values_persisted": False,
        "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "automatic_retries": 0,
        "limitations": [
            "A site-minted visitor session is not a user login; only cookie names are recorded.",
            "First-page success plus empty continuations documents a boundary, not absence of comments.",
            "No login, user cookie, browser profile, captcha bypass, identity rotation or automatic retry is used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"],
                      "first_rows": len(first_rows),
                      "continuations": [(x["route"], x["max_id_type"], x["rows"])
                                        for x in continuations],
                      "complete": False}, ensure_ascii=True))
    return 0 if confirmed else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--post-id", default="5352434046339577")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    args = parser.parse_args()
    raise SystemExit(run(args))


if __name__ == "__main__":
    main()
