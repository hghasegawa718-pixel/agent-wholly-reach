"""Diagnostic probe for public JD comment endpoints (manual CLI only; verified TLS)."""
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
    queries = [
        ("club_jd", "https://club.jd.com/comment/productPageComments.action",
         dict(productId=sku, score="0", sortType="5", page="0", pageSize="10",
              isShadowSku="0", fold="1", callback="fetchJSON_comment98")),
        ("sclub_jd", "https://sclub.jd.com/comment/page.service.CommentService/getCommentListPage.action",
         dict(productId=sku, score="0", sortType="5", page="0", pageSize="10", isShadowSku="0", fold="1")),
        ("api_m_jd", "https://api.m.jd.com/client.action",
         dict(functionId="getCommentList",
              body=json.dumps({"sku": sku, "page": 0, "pageSize": 10, "score": 0, "sortType": 5},
                              separators=(",", ":")))),
    ]
    rows = []
    for name, base, params in queries:
        url = base + "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "*/*", "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": f"https://item.jd.com/{sku}.html",
        })
        rec = {"name": name, "url": url, "fetched_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
        try:
            with opener.open(req, timeout=args.timeout) as r:
                raw = r.read(2_000_000)
                rec["http_status"] = r.status
                rec["content_type"] = r.headers.get("Content-Type")
        except Exception as exc:
            raw = b""
            rec["error"] = f"{type(exc).__name__}: {str(exc)[:300]}"
        rec["bytes"] = len(raw)
        rec["sha256"] = hashlib.sha256(raw).hexdigest()
        (out / f"{name}.bin").write_bytes(raw)
        text = raw.decode("utf-8", "replace")
        rec["head"] = text[:300]
        rec["has_comments_marker"] = ("comments" in text or "commentList" in text)
        rows.append(rec)
    result = {
        "schema": "jd-alt-probe-v1", "sku": sku, "rows": rows,
        "complete": False, "authentication": "none", "cookies_read": False, "challenge_solved": False,
    }
    (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps([{k: r.get(k) for k in ("name", "http_status", "bytes", "has_comments_marker", "error")}
                      for r in rows], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
