"""Diagnostic probe v2 for public JD comment endpoints (manual CLI only; verified TLS)."""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import urllib.parse
import urllib.request
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sku", default="100012043978")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--proxy", default=os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or "")
    ap.add_argument("--timeout", type=int, default=15)
    args = ap.parse_args(argv)

    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    sku = args.sku
    handlers = [urllib.request.ProxyHandler({"http": args.proxy, "https": args.proxy})] if args.proxy else []
    opener = urllib.request.build_opener(*handlers)
    variants = [
        ("appid_item_v3", {
            "appid": "item-v3", "functionId": "getCommentList", "client": "pc", "clientVersion": "1.0.0",
            "body": json.dumps({"sku": sku, "page": 0, "pageSize": 10, "score": 0, "sortType": 5},
                               separators=(",", ":")),
        }),
        ("appid_item_v3_source", {
            "appid": "item-v3", "functionId": "getCommentList", "client": "pc", "clientVersion": "1.0.0",
            "source": "pc",
            "body": json.dumps({"sku": sku, "page": 0, "pageSize": 10, "score": 0, "sortType": 5},
                               separators=(",", ":")),
        }),
        ("lego_nosign", {
            "appid": "item-v3", "functionId": "getLegoWareDetailComment", "client": "pc", "clientVersion": "1.0.0",
            "body": json.dumps({"shopType": "0", "sku": int(sku), "commentNum": 5, "source": "pc"},
                               separators=(",", ":")),
        }),
    ]
    rows = []
    for name, params in variants:
        url = "https://api.m.jd.com/?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
            "Accept": "*/*", "Referer": f"https://item.jd.com/{sku}.html",
        })
        rec = {"name": name, "url": url, "fetched_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
        try:
            with opener.open(req, timeout=args.timeout) as r:
                raw = r.read(2_000_000)
                rec["http_status"] = r.status
                rec["content_type"] = r.headers.get("Content-Type")
        except Exception as exc:
            raw = b""
            rec["error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
        rec["bytes"] = len(raw)
        rec["sha256"] = hashlib.sha256(raw).hexdigest()
        (out / f"{name}.bin").write_bytes(raw)
        rec["head"] = raw.decode("utf-8", "replace")[:400]
        rec["has_comments_marker"] = ("comments" in rec["head"] or "commentList" in rec["head"])
        rows.append(rec)
    (out / "result.json").write_text(
        json.dumps({"schema": "jd-alt-probe2-v1", "rows": rows, "complete": False},
                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps([{k: r.get(k) for k in ("name", "http_status", "bytes", "head", "error")}
                      for r in rows], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
