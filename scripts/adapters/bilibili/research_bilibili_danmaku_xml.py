"""Read public Bilibili danmaku XML in one anonymous request.

The legacy comment endpoint returns a raw-deflate XML body with a bounded
window of danmaku. The adapter resolves an optional BV id through the public
view API, decompresses raw deflate, parses every <d> node and keeps a SHA-256
receipt. No login, cookie, WBI signature or browser profile is used.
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
import html
import json
import re
import urllib.request
import zlib
from pathlib import Path
from typing import Any

SCHEMA = "research-bilibili-danmaku-xml-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
BV_RE = re.compile(r"(BV[0-9A-Za-z]{10})")
D_RE = re.compile(r'<d\s+([^>]*)>(.*?)</d>', re.S)


def resolve_oid(url: str, proxy: str | None, timeout: int) -> str | None:
    match = BV_RE.search(url)
    if not match:
        return None
    endpoint = "https://api.bilibili.com/x/web-interface/view?bvid=" + match.group(1)
    got = get(endpoint, proxy, timeout, referer=url)
    try:
        payload = json.loads(got["raw"].decode("utf-8", "replace"))
        oid = payload.get("data", {}).get("cid")
        return str(oid) if oid else None
    except Exception:
        return None


def get(url: str, proxy: str | None, timeout: int, referer: str = "https://www.bilibili.com/") -> dict[str, Any]:
    request = urllib.request.Request(url, headers={
        "User-Agent": UA, "Referer": referer,
        "Accept-Language": "zh-CN,zh;q=0.9"})
    opener = (urllib.request.build_opener(urllib.request.ProxyHandler(
        {"http": proxy, "https": proxy})) if proxy else urllib.request.build_opener())
    try:
        with opener.open(request, timeout=timeout) as response:
            return {"raw": response.read(20_000_001), "status": response.status,
                    "encoding": response.headers.get("Content-Encoding")}
    except Exception as exc:
        return {"raw": b"", "status": getattr(exc, "code", None),
                "encoding": None, "error": type(exc).__name__}


def decode_body(raw: bytes, encoding: str | None) -> bytes:
    if encoding == "deflate":
        try:
            return zlib.decompress(raw, -15)
        except zlib.error:
            return zlib.decompress(raw)
    if encoding == "gzip":
        return zlib.decompress(raw, 16 + zlib.MAX_WBITS)
    return raw


def parse_danmaku(xml: bytes) -> list[dict[str, Any]]:
    text = xml.decode("utf-8", "replace")
    rows: list[dict[str, Any]] = []
    for attrs, body in D_RE.findall(text):
        fields = dict(re.findall(r'(\w+)="([^"]*)"', attrs))
        value = html.unescape(re.sub(r"<[^>]+>", "", body)).strip()
        if value:
            rows.append({"text": value, "time": fields.get("p", ""),
                         "attribs": fields})
    return rows


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    oid = args.oid or resolve_oid(args.url or "", args.proxy, args.timeout)
    if not oid:
        raise SystemExit("provide --oid or a public BV video URL")
    endpoint = f"https://comment.bilibili.com/{oid}.xml"
    got = get(endpoint, args.proxy, args.timeout)
    xml = decode_body(got["raw"], got.get("encoding"))
    rows = parse_danmaku(xml)[:args.max_nodes]
    (out / "danmaku.txt").write_text("\n".join(row["text"] for row in rows), encoding="utf-8")
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "oid": oid,
        "source_url": args.url,
        "endpoint": endpoint,
        "http_status": got["status"],
        "content_encoding": got.get("encoding"),
        "compressed_bytes": len(got["raw"]),
        "compressed_sha256": hashlib.sha256(got["raw"]).hexdigest(),
        "xml_bytes": len(xml),
        "xml_sha256": hashlib.sha256(xml).hexdigest(),
        "error": got.get("error"),
        "authentication": "none",
        "cookies_read": False,
        "automatic_retries": 0,
        "complete": False,
        "danmaku_returned": len(rows),
        "danmaku": rows,
        "limitations": [
            "The legacy XML endpoint exposes a bounded anonymous window, not the whole stream.",
            "No WBI signature, login state or browser profile is used.",
        ],
    }
    (out / "bilibili-danmaku-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "danmaku.xml").write_bytes(xml)
    print(json.dumps({"schema": SCHEMA, "oid": oid, "status": "ok" if rows else "empty",
                      "count": len(rows), "xml_sha256": result["xml_sha256"],
                      "complete": False}))
    return 0 if rows else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=None, help="public BV video URL")
    parser.add_argument("--oid", default=None, help="numeric danmaku oid / cid")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--max-nodes", type=int, default=5000)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
