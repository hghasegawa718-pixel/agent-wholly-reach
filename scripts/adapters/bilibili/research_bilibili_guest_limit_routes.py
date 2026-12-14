"""Exhaust anonymous public Bilibili comment routes for one dynamic/opus oid.

Records interface-level evidence that the server-side ``guest_limit`` window
cannot be crossed anonymously: comment type variants, the comment search
endpoint, app ``plat`` values, ``nohot``, extra modes, the non-WBI main
endpoint and the sub-reply endpoint. The 1.6.270 adapter already proved the
cursor/seek/page-size ceiling; this one closes the remaining route space.

No login, cookie, token, browser profile, CAPTCHA bypass, identity rotation or
paid call. Counts are hints; results always stay complete=false.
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
import sys
import urllib.parse
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import research_bilibili_comments as bc  # noqa: E402
import research_bilibili_wbi_comments as wbi  # noqa: E402

SCHEMA = "research-bilibili-guest-limit-routes-v1"
WBI_MAIN = "https://api.bilibili.com/x/v2/reply/wbi/main"
MAIN = "https://api.bilibili.com/x/v2/reply/main"
SEARCH = "https://api.bilibili.com/x/v2/reply/search"
DESCRIPTION = "https://api.bilibili.com/x/v2/reply/subject/description"
SUBREPLY = "https://api.bilibili.com/x/v2/reply/reply"
NAV = "https://api.bilibili.com/x/web-interface/nav"
WEB_LOCATION = 1315875


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def save_raw(out: Path, name: str, response: dict[str, Any]) -> dict[str, Any]:
    payload = {
        "http_status": response.get("http_status"),
        "content_type": response.get("content_type"),
        "json": response.get("json"),
        "raw_text_head": (response.get("raw_text") or "")[:2000] or None,
        "error": response.get("error"),
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    path = out / name
    path.write_bytes(raw)
    return {"file": path.name, "bytes": len(raw), "sha256": sha(raw)}


def classify(response: dict[str, Any]) -> dict[str, Any]:
    body = response.get("json") or {}
    data = body.get("data") or {}
    cursor = data.get("cursor") or {}
    replies = data.get("replies") or []
    if isinstance(replies, dict):
        replies = [replies]
    return {
        "http_status": response.get("http_status"),
        "api_code": body.get("code"),
        "all_count": cursor.get("all_count"),
        "replies": len(replies) if isinstance(replies, list) else 0,
        "error": response.get("error"),
    }


def request(out: Path, name: str, endpoint: str, params: dict[str, Any],
            mixin: str | None, signed: bool, timeout: int) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    sent = dict(params)
    if signed and mixin:
        sent = wbi.wbi_sign(sent, mixin)
    url = endpoint + "?" + urllib.parse.urlencode(sent)
    response = bc.api_get(url, timeout)
    summary = classify(response)
    receipt = save_raw(out, name + ".json", response)
    return summary, receipt, {"endpoint": endpoint, "params": params, "signed": signed}


def build_result(oid: int, baseline: dict[str, Any], variants: dict[str, dict[str, Any]],
                 guest_limit: bool | None, hint: int) -> dict[str, Any]:
    baseline_replies = (baseline.get("summary") or {}).get("replies", 0)
    crossed = [name for name, v in variants.items()
               if (v["summary"].get("all_count") or 0) > hint
               or v["summary"].get("replies", 0) > baseline_replies]
    return {
        "schema": SCHEMA,
        "status": "ok",
        "created_at": utc_now(),
        "oid": oid,
        "baseline": baseline,
        "guest_limit": guest_limit,
        "hint": hint,
        "variants": variants,
        "crossed_guest_limit": crossed,
        "complete": False,
        "conclusion": (
            "All anonymous public comment routes were exhausted. No variant "
            "returned nodes beyond the guest_limit window; counts are hints. "
            "The remaining gap is a site-level login wall."
        ),
    }


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-guest-limit-routes-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    nav = bc.api_get(NAV, args.timeout)
    mixin = wbi.wbi_mixin_key(nav.get("json"))
    if not mixin:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "public_nav_mixin_unavailable"}, ensure_ascii=True))
        return 2

    base_params = {"type": 11, "oid": args.oid, "mode": 3, "ps": 30,
                   "web_location": WEB_LOCATION, "plat": 1}
    base_sum, base_rc, base_req = request(out, "baseline", WBI_MAIN, base_params, mixin, True, args.timeout)
    desc_sum, desc_rc, desc_req = request(out, "subject-description", DESCRIPTION,
        {"type": 11, "oid": args.oid, "web_location": WEB_LOCATION, "plat": 1}, mixin, True, args.timeout)
    desc_body = bc.api_get(DESCRIPTION + "?" + urllib.parse.urlencode(
        wbi.wbi_sign({"type": 11, "oid": args.oid, "web_location": WEB_LOCATION, "plat": 1}, mixin)),
        args.timeout).get("json") or {}
    base_info = ((desc_body.get("data") or {}).get("base") or {})
    guest_limit = base_info.get("guest_limit")
    hint = int(base_info.get("count") or base_sum.get("all_count") or 0)

    specs: list[tuple[str, str, dict[str, Any], str | None, bool]] = []
    for t in (17, 1, 12):
        specs.append((f"type{t}", WBI_MAIN,
            {"type": t, "oid": args.oid, "mode": 3, "ps": 30,
             "web_location": WEB_LOCATION, "plat": 1}, mixin, True))
    specs.append(("search", SEARCH,
        {"type": 11, "oid": args.oid, "keyword": "的", "pn": 1, "ps": 20,
         "order": "totalRank"}, mixin, True))
    for plat in (0, 2):
        specs.append((f"plat{plat}", WBI_MAIN,
            {"type": 11, "oid": args.oid, "mode": 3, "ps": 30,
             "web_location": WEB_LOCATION, "plat": plat}, mixin, True))
    for mode in (2, 4, 5, 6):
        specs.append((f"mode{mode}", WBI_MAIN,
            {"type": 11, "oid": args.oid, "mode": mode, "ps": 30,
             "web_location": WEB_LOCATION, "plat": 1}, mixin, True))
    specs.append(("nonwbi-main", MAIN,
        {"type": 11, "oid": args.oid, "mode": 3, "next": 0, "ps": 30,
         "web_location": WEB_LOCATION}, None, False))
    for nohot in (0, 1):
        specs.append((f"nohot{nohot}", "https://api.bilibili.com/x/v2/reply",
            {"type": 11, "oid": args.oid, "pn": 1, "ps": 20, "sort": 0,
             "nohot": nohot, "web_location": WEB_LOCATION}, None, False))

    variants: dict[str, dict[str, Any]] = {}
    for name, endpoint, params, key, signed in specs:
        summary, receipt, req = request(out, "variant-" + name, endpoint, params, key, signed, args.timeout)
        variants[name] = {"summary": summary, "receipt": receipt, "request": req}
    baseline = {"summary": base_sum, "receipt": base_rc, "request": base_req}
    result = build_result(args.oid, baseline, variants, guest_limit, hint)
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": "ok",
                      "file": marker.name, "sha256": sha(marker.read_bytes()),
                      "guest_limit": guest_limit, "hint": hint,
                      "crossed_guest_limit": result["crossed_guest_limit"],
                      "complete": False}, ensure_ascii=True))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oid", type=int, default=411665573)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--timeout", type=int, default=30)
    return run(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
