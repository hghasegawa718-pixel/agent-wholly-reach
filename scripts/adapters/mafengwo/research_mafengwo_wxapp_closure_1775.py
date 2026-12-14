"""Anonymous Mafengwo POI comment closure through the public wxapp window.

The pagelet route is capped at five pages. The public wxapp gonglve/poi
comment_list endpoint exposes disjoint tag windows with an explicit terminal
page.next=false. No login, cookie, token, browser profile, captcha bypass,
identity rotation or paid call is used.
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
import pathlib
import time
import urllib.parse
import urllib.request
from typing import Any

SCHEMA = "research-mafengwo-wxapp-closure-v1"
ENDPOINT = "https://wxapp.mafengwo.cn/gonglve/poi/"
DEFAULT_TAGS = tuple(range(11))
DEFAULT_TAG_COUNT = 30


def build_url(poi_id: str, tag: int, page: int, num: int = DEFAULT_TAG_COUNT) -> str:
    q = {
        "data_style": "comment_list",
        "filter_style": "comment",
        "filter": {"poiid": poi_id, "tag": tag},
        "page": {"no": page, "num": num},
    }
    return ENDPOINT + "?jsondata=" + json.dumps(q, separators=(",", ":"))


def make_opener(proxy: str | None):
    if proxy:
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    return urllib.request.build_opener()


def fetch(opener, url: str, timeout: int) -> tuple[dict[str, Any], bytes, int]:
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0",
        "Referer": "https://m.mafengwo.cn/",
        "Accept": "application/json, text/plain, */*",
    })
    with opener.open(req, timeout=timeout) as resp:
        raw = resp.read()
        status = resp.status
    return json.loads(raw.decode("utf-8", "replace")), raw, status


def project(item: dict[str, Any], tag: int, page: int) -> dict[str, Any]:
    user = item.get("user") or {}
    images = [u for u in (item.get("imgs") or []) if isinstance(u, str) and u.startswith("http")]
    return {
        "id": str(item.get("id")), "tag": tag, "page": page,
        "comment": item.get("comment"), "time": item.get("time"),
        "star": item.get("star"), "gold": item.get("is_gold"),
        "author": user.get("name"), "author_uid": user.get("uid"),
        "author_level": user.get("lv"), "image_urls": images,
        "image_count": len(images),
    }


def run(args: argparse.Namespace) -> int:
    if not args.poi_id.isdigit():
        raise SystemExit("--poi-id must be digits")
    out = pathlib.Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    opener = make_opener(args.proxy)
    comments: dict[str, dict[str, Any]] = {}
    windows: list[dict[str, Any]] = []
    for tag in args.tags:
        seen: set[str] = set()
        terminal = None
        for page in range(1, args.max_pages + 1):
            url = build_url(args.poi_id, tag, page)
            try:
                data, raw, status = fetch(opener, url, args.timeout)
            except Exception as exc:
                terminal = "error:" + type(exc).__name__
                break
            (out / f"tag{tag:02d}-p{page:03d}.json").write_bytes(raw)
            payload = data.get("data") or {}
            rows = payload.get("list") or []
            for item in rows:
                key = str(item.get("id"))
                if key not in comments:
                    comments[key] = project(item, tag, page)
                seen.add(key)
            next_flag = (payload.get("page") or {}).get("next")
            if data.get("errno") not in (0, None):
                terminal = "errno:" + str(data.get("errno"))
                break
            if not rows:
                terminal = "empty"
                break
            if next_flag is False:
                terminal = "next_false"
                break
            time.sleep(args.pace)
        windows.append({"tag": tag, "pages": len(list(out.glob(f"tag{tag:02d}-p*.json"))),
                        "unique": len(seen), "terminal": terminal})
        print(json.dumps(windows[-1], ensure_ascii=False), flush=True)
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "endpoint": ENDPOINT, "poi_id": args.poi_id, "tags": list(args.tags),
        "windows": windows, "unique_comments": len(comments),
        "comments": list(comments.values()),
        "unique_image_urls": sorted({u for c in comments.values() for u in c["image_urls"]}),
        "authentication": "none", "cookies_read": False,
        "credential_values_persisted": False, "captcha_bypass": False,
        "identity_rotation": False, "automatic_retries": 0,
        "complete": bool(windows) and all(w["terminal"] == "next_false" for w in windows),
        "completeness_scope": "Terminal next=false windows of the requested public tags, not any service hinted counter",
        "limitations": [
            "Reply trees are not returned by this endpoint; pagelet embedded replies are a bounded subset.",
            "Service counters from other endpoints must not be treated as coverage counts.",
        ],
    }
    (out / "wxapp-closure-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"unique_comments": len(comments), "complete": result["complete"]}, ensure_ascii=False))
    return 0 if comments else 2


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--poi-id", required=True)
    p.add_argument("--tags", default=",".join(str(t) for t in DEFAULT_TAGS))
    p.add_argument("--max-pages", type=int, default=80)
    p.add_argument("--pace", type=float, default=0.06)
    p.add_argument("--timeout", type=int, default=20)
    p.add_argument("--proxy")
    p.add_argument("--output-dir", required=True)
    args = p.parse_args(argv)
    args.tags = tuple(int(x) for x in args.tags.split(",") if x)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
