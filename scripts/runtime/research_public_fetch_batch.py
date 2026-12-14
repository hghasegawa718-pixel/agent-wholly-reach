"""Batch fetch public URLs into hashed receipts (stdlib only; no cookies/login)."""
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


import argparse, datetime, hashlib, json, re
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import build_opener, ProxyHandler, Request
from urllib.error import URLError, HTTPError

class TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.parts = []
    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.depth += 1
    def handle_endtag(self, tag):
        if tag in self.SKIP and self.depth:
            self.depth -= 1
    def handle_data(self, data):
        if not self.depth:
            self.parts.append(data)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", required=True, help="JSON list of {name,url,headers?}")
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--proxy", default="")
    ap.add_argument("--timeout", type=float, default=25)
    args = ap.parse_args()
    out = Path(args.outdir)
    out.mkdir(parents=True, exist_ok=True)
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    handlers = []
    if args.proxy:
        handlers.append(ProxyHandler({"http": args.proxy, "https": args.proxy}))
    opener = build_opener(*handlers)
    rows = []
    for item in cfg:
        name, url = item["name"], item["url"]
        rec = {"name": name, "url": url, "fetched_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
        try:
            headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/149.0 Safari/537.36",
                       "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8", "Accept-Encoding": "identity"}
            headers.update(item.get("headers", {}))
            with opener.open(Request(url, headers=headers), timeout=args.timeout) as response:
                raw = response.read()
                rec.update(status=response.status, final_url=response.geturl(),
                           content_type=response.headers.get("Content-Type", ""))
            (out / f"{name}.html").write_bytes(raw)
            rec["bytes"] = len(raw)
            rec["sha256"] = hashlib.sha256(raw).hexdigest()
            parser = TextExtractor()
            try:
                parser.feed(raw.decode("utf-8", errors="replace"))
                text = "\n".join(line.strip() for line in "\n".join(parser.parts).splitlines() if line.strip())
            except Exception:
                text = raw.decode("utf-8", errors="replace")
            (out / f"{name}.txt").write_text(text, encoding="utf-8")
            rec["text_chars"] = len(text)
        except (HTTPError, URLError, TimeoutError, OSError) as exc:
            rec.update(status="error", error=type(exc).__name__, detail=str(exc)[:300])
        rows.append(rec)
    (out / "index.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"count": len(rows), "ok": sum(1 for r in rows if r.get("status") == 200)}, ensure_ascii=False))

if __name__ == "__main__":
    main()
