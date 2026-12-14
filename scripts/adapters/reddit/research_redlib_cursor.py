"""Crawl one public Redlib instance's bounded comment cursors, anonymously."""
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

import argparse, datetime, hashlib, json, re, time
from pathlib import Path
from typing import Any
from urllib.parse import urljoin
from urllib.request import Request, ProxyHandler, HTTPSHandler, build_opener
from bs4 import BeautifulSoup

SCHEMA = "research-redlib-cursor-v1"

def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

def comment_ids(html: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    ids = [e.get("id") for e in soup.select("[id]")
           if "comment" in (e.get("class") or [])
           and re.fullmatch(r"[a-z0-9]{4,20}", e.get("id") or "")]
    return list(dict.fromkeys(ids))

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--instance", default="https://redlib.zanity.net")
    ap.add_argument("--post-url", required=True)
    ap.add_argument("--prior-union", help="existing receipt with a comments or nodes list")
    ap.add_argument("--max-pages", type=int, default=20)
    ap.add_argument("--proxy", help="anonymous proxy URL; no credentials in the URL")
    ap.add_argument("--timeout", type=int, default=30)
    args = ap.parse_args(argv)
    if not 1 <= args.max_pages <= 80:
        ap.error("--max-pages must be between 1 and 80")
    out = Path(args.output_dir).resolve()
    if out.exists() and any(out.iterdir()):
        ap.error("--output-dir must be empty")
    out.mkdir(parents=True, exist_ok=True)
    handlers: list[Any] = [HTTPSHandler()]
    if args.proxy:
        handlers.append(ProxyHandler({"http": args.proxy, "https": args.proxy}))
    op = build_opener(*handlers)
    prior: set[str] = set()
    prior_sha = None
    if args.prior_union:
        raw = Path(args.prior_union).read_bytes()
        prior_sha = sha256(raw)
        payload = json.loads(raw)
        rows = payload.get("comments") or payload.get("nodes") or []
        prior = {str(x.get("id")) for x in rows if isinstance(x, dict) and x.get("id") is not None}
    seen: set[str] = set()
    all_ids: set[str] = set()
    page_rows: list[dict[str, Any]] = []
    queue = [args.post_url]
    pages = 0
    while queue and pages < args.max_pages:
        url = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        try:
            req = Request(url, headers={"User-Agent": "deep-research-loop-redlib/1.0"})
            with op.open(req, timeout=args.timeout) as resp:
                raw = resp.read(4_000_001)
                status = resp.status
        except Exception as exc:
            page_rows.append({"url": url[:240], "error": type(exc).__name__})
            continue
        if status != 200:
            page_rows.append({"url": url[:240], "status": status})
            continue
        html = raw.decode("utf-8", "replace")
        ids = comment_ids(html)
        new = [x for x in ids if x not in prior]
        all_ids.update(ids)
        pages += 1
        soup = BeautifulSoup(html, "html.parser")
        cursors = [urljoin(url, a.get("href")) for a in soup.select('a[href*="cursor="]')]
        cursors = [c for c in cursors if c not in seen][:3]
        queue.extend(cursors)
        page_rows.append({"page": pages, "url": url[:240], "status": 200,
                          "bytes": len(raw), "sha256": sha256(raw),
                          "nodes": len(ids), "new_vs_prior": len(new), "cursors": len(cursors)})
        time.sleep(0.25)
    result = {"schema": SCHEMA, "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "status": "ok", "instance": args.instance, "post_url": args.post_url,
              "pages": pages, "prior_receipt_sha256": prior_sha, "prior_nodes": len(prior),
              "page_rows": page_rows, "redlib_unique": len(all_ids),
              "new_ids": sorted(all_ids - prior), "combined_unique": len(prior | all_ids),
              "complete": False, "no_login": True, "no_cookies_read": True,
              "captcha_solved": False, "identity_rotated": False,
              "limitations": ["Bounded public cursor pages; a missing node is not proof of deletion.",
                              "Redlib is a third-party front end and may change or disappear."]}
    p = out / "redlib-cursor-result.json"
    p.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"result": str(p), "sha256": sha256(p.read_bytes()), "pages": pages,
                      "nodes": len(all_ids), "new": len(all_ids - prior), "complete": False}, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())