"""Record the anonymous WBI pagination_str PN boundary on a Bilibili dynamic."""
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

import argparse, datetime, hashlib, importlib.util, json, time
from pathlib import Path

def load_wbi():
    path = Path(__file__).resolve().parent / "research_bilibili_wbi_typed_comments.py"
    spec = importlib.util.spec_from_file_location("bili_wbi_typed", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def run(args):
    wbi = load_wbi()
    if args.proxy:
        wbi.SESSION.proxies.update({"http": args.proxy, "https": args.proxy})
    mixin = wbi.mixin_key(args.timeout)
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    rows, ids = [], {}
    for mode in [int(x) for x in args.modes.split(",") if x.strip()]:
        for pn in [int(x) for x in args.pages.split(",") if x.strip()]:
            pagination = json.dumps({"type": 1, "direction": 1, "data": {"pn": pn}}, separators=(",", ":"))
            params = {"type": args.comment_type, "oid": args.oid, "mode": mode,
                      "ps": 20, "web_location": 1315875, "pagination_str": pagination}
            url = wbi.ROOT_API + "?" + wbi.signed(params, mixin)
            status, payload, raw = wbi.fetch(url, "https://www.bilibili.com/", args.timeout)
            name = f"bili-pn-m{mode}-p{pn}.json"
            (out / name).write_bytes(raw)
            replies = (payload.get("data") or {}).get("replies") or []
            current = [str(r.get("rpid_str") or r.get("rpid")) for r in replies]
            fresh = [x for x in current if x and x not in ids]
            for x in fresh: ids[x] = {"mode": mode, "pn": pn}
            rows.append({"mode": mode, "pn": pn, "file": name, "bytes": len(raw),
                         "sha256": hashlib.sha256(raw).hexdigest(), "http_status": status,
                         "code": payload.get("code"), "returned": len(replies),
                         "new_unique": len(fresh),
                         "is_end": (payload.get("data") or {}).get("cursor", {}).get("is_end")})
            time.sleep(0.12)
    result = {"schema": "research-bilibili-dynamic-pn-boundary-v1",
              "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "oid": args.oid, "comment_type": args.comment_type,
              "modes": args.modes, "pages": args.pages, "rows": rows,
              "unique_ids": len(ids), "request_count": len(rows),
              "authentication": "none", "cookies_read": False,
              "credential_values_persisted": False, "no_captcha_bypass": True,
              "automatic_retries": 0, "proxy_used": bool(args.proxy), "complete": False,
              "limitations": ["Public WBI PN pagination exposes only a bounded window in this run.",
                              "Hinted totals are service counters, not coverage.",
                              "The WBI mixin comes from public nav metadata; no login is used."]}
    (out / "bilibili-dynamic-pn-boundary-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": result["schema"], "oid": args.oid,
                      "unique_ids": result["unique_ids"], "request_count": len(rows),
                      "complete": False}, ensure_ascii=False))
    return 0

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oid", required=True)
    parser.add_argument("--comment-type", type=int, default=11)
    parser.add_argument("--modes", default="0,1,2,3")
    parser.add_argument("--pages", default="1,2,3,5,10")
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--output-dir", required=True)
    return run(parser.parse_args())

if __name__ == "__main__":
    main()
