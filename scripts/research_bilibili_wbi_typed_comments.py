"""Read public Bilibili typed comment trees via the site's WBI-signed endpoint.

Works for videos (type=1), image dynamics (type=11) and articles (type=12).
The mixin key comes from the public /x/web-interface/nav response; no login,
cookie value, token or browser profile is read. Exact public-hint equality
with clean raw responses closes the anonymously retrievable typed corpus.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import time
from pathlib import Path
from urllib.parse import urlencode

import requests

SCHEMA = "research-bilibili-wbi-typed-comments-v1"
MIXIN_TABLE = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43,
    5, 49, 33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13, 37, 48, 7, 16,
    24, 55, 40, 61, 26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59,
    6, 63, 57, 62, 11, 36, 20, 34, 44, 52,
]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"
ROOT_API = "https://api.bilibili.com/x/v2/reply/wbi/main"
CHILD_API = "https://api.bilibili.com/x/v2/reply/reply"
SESSION = requests.Session()


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def mixin_key(timeout):
    response = SESSION.get("https://api.bilibili.com/x/web-interface/nav",
                           headers={"User-Agent": UA}, timeout=timeout)
    images = (response.json().get("data") or {}).get("wbi_img") or {}
    img = images["img_url"].rsplit("/", 1)[-1].split(".", 1)[0]
    sub = images["sub_url"].rsplit("/", 1)[-1].split(".", 1)[0]
    if len(img) < 32 or len(sub) < 32:
        raise ValueError("wbi_key_unavailable")
    return "".join((img + sub)[i] for i in MIXIN_TABLE)[:32]


def signed(params, mixin):
    values = dict(params)
    values["wts"] = int(time.time())
    clean = {k: "".join(c for c in str(v) if c not in "!'()*") for k, v in values.items()}
    query = urlencode(sorted(clean.items()))
    values["w_rid"] = hashlib.md5((query + mixin).encode("utf-8")).hexdigest()
    return urlencode(values)


def fetch(url, referer, timeout):
    response = SESSION.get(url, timeout=timeout,
                           headers={"User-Agent": UA, "Referer": referer,
                                    "Accept": "application/json,text/plain,*/*"})
    raw = response.content[:6_000_001]
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        payload = {"code": "invalid_json"}
    return response.status_code, payload, raw


def save(out, name, raw):
    path = out / name
    path.write_bytes(raw)
    return {"file": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def run(args):
    oid = str(args.oid or args.aid or "").strip()
    if not oid.isdigit():
        raise ValueError("numeric_oid_required")
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-wbi-typed-result.json"
    if marker.exists():
        raise ValueError("output_directory_already_consumed")
    out.mkdir(parents=True, exist_ok=True)
    referer = {1: f"https://www.bilibili.com/video/av{oid}/",
               11: "https://www.bilibili.com/",
               12: f"https://www.bilibili.com/read/cv{oid}/"}[args.type]
    mixin = mixin_key(args.timeout)
    receipts, roots, mode_stats = [], {}, {}
    hint = None
    for mode in [int(x) for x in args.modes.split(",") if x.strip()]:
        offset, local = None, set()
        for page in range(1, args.max_pages + 1):
            params = {"type": args.type, "oid": oid, "mode": mode,
                      "ps": args.page_size, "web_location": 1315875}
            if offset:
                params["pagination_str"] = json.dumps({"offset": offset}, separators=(",", ":"))
            url = ROOT_API + "?" + signed(params, mixin)
            status, payload, raw = fetch(url, referer, args.timeout)
            receipt = save(out, f"roots-m{mode}-p{page}.json", raw)
            receipt.update({"kind": "roots", "mode": mode, "page": page,
                            "url": url.split("&w_rid=")[0] + "&w_rid=<redacted>",
                            "http_status": status, "code": payload.get("code")})
            receipts.append(receipt)
            if str(payload.get("code")) != "0":
                mode_stats[str(mode)] = {"pages": page, "unique_roots": len(local),
                                         "terminal_code": payload.get("code")}
                break
            data = payload.get("data") or {}
            cursor = data.get("cursor") or {}
            hint = (cursor.get("all_count") or hint)
            rows = root_container_rows(data)
            for row in rows:
                rid = str(row.get("rpid_str") or row.get("rpid") or "")
                if rid and rid not in local:
                    local.add(rid)
                    if rid not in roots:
                        roots[rid] = {"rpid": rid, "rcount": int(row.get("rcount") or 0),
                                      "mode_first_seen": mode,
                                      "text": ((row.get("content") or {}).get("message") or "")[:200]}
            if cursor.get("is_end") or not rows:
                break
            next_offset = (cursor.get("pagination_reply") or {}).get("next_offset")
            if not next_offset or next_offset == offset:
                break
            offset = next_offset
            time.sleep(0.2)
        mode_stats.setdefault(str(mode), {"pages": len([r for r in receipts if r.get("mode") == mode]),
                                          "unique_roots": len(local)})
    children, child_codes = {}, {}
    for rid, info in roots.items():
        if info["rcount"] <= 0:
            continue
        for page in range(1, args.child_pages + 1):
            params = {"type": args.type, "oid": oid, "root": rid, "ps": 20, "pn": page}
            url = CHILD_API + "?" + urlencode(params)
            status, payload, raw = fetch(url, referer, args.timeout)
            receipt = save(out, f"child-{rid}-p{page}.json", raw)
            code = str(payload.get("code"))
            child_codes[code] = child_codes.get(code, 0) + 1
            receipt.update({"kind": "children", "root": rid, "page": page, "url": url,
                            "http_status": status, "code": payload.get("code")})
            receipts.append(receipt)
            rows = ((payload.get("data") or {}).get("replies") or [])
            fresh = 0
            for row in rows:
                cid = str(row.get("rpid_str") or row.get("rpid") or "")
                if cid and cid not in children:
                    children[cid] = {"rpid": cid, "root": rid,
                                     "text": ((row.get("content") or {}).get("message") or "")[:200]}
                    fresh += 1
            if not rows or fresh == 0:
                break
            time.sleep(0.12)
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "oid": oid, "target_type": args.type,
        "status": "ok" if roots else "failed",
        "modes": [int(x) for x in args.modes.split(",") if x.strip()],
        "mode_stats": mode_stats, "roots_returned": len(roots),
        "children_returned": len(children), "nodes": len(roots) + len(children),
        "comment_total_hint": hint, "child_codes": child_codes,
        "receipts": receipts,
        "complete": bool(hint and len(roots) + len(children) >= hint
                         and all(r.get("http_status") == 200 and r.get("code", 0) == 0
                                 for r in receipts)),
        "complete_basis": "anonymous WBI typed comment nodes reach or exceed the public all_count hint with clean raw responses",
        "authentication": "none",
        "cookies_read": False, "captcha_solved": False,
        "source_basis": "https://github.com/Jk969/bilibili-API-collect/blob/HEAD/docs/comment/list.md",
        "limitations": [
            "Only configured public pages under two sort modes are read.",
            "Hidden/deleted comments and reply-to-reply chains are not proven.",
            "Hint equality closes the anonymously retrievable public corpus; hidden comments and deeper chains remain out of scope.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "status", "oid", "target_type",
                                            "roots_returned", "children_returned", "nodes",
                                            "comment_total_hint", "mode_stats")}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def root_container_rows(data):
    """Merge public root containers; pinned roots are not in replies pagination."""
    rows = []
    for key in ("replies", "top_replies", "top", "hots"):
        value = (data or {}).get(key) or []
        rows.extend(value if isinstance(value, list) else [value])
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oid", help="numeric comment oid")
    parser.add_argument("--aid", help="alias for --oid")
    parser.add_argument("--type", type=int, default=1, choices=(1, 11, 12))
    parser.add_argument("--modes", default="2,3")
    parser.add_argument("--max-pages", type=int, default=20)
    parser.add_argument("--page-size", type=int, default=20)
    parser.add_argument("--child-pages", type=int, default=20)
    parser.add_argument("--timeout", type=int, default=20)
    parser.add_argument("--output-dir", required=True)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
