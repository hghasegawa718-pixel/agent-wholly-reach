"""Read selected public consumer/community pages through the Jina reader.

This adapter turns a third-party reader's public markdown projection into
source-specific item lists for Douban group discovery, SMZDM search and Xianyu
listings. It sends no credentials and reads no browser profile or cookie. The
reader result is an untrusted visible-page projection; counts remain hints and
every result is marked complete=false.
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
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from research_public_reader import fetch, READER  # noqa: E402

SCHEMA = "research-public-source-reader-v1"
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
LINK = re.compile(r"\[((?:[^\[\]]|\[[^\]]*\]){2,1200})\]\((https?://[^)\s]+)\)")
BOILER = ("登录", "注册", "下载App", "回到顶部", "评论数")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def clean(value: str) -> str:
    return html.unescape(re.sub(r"!\[[^\]]*\]\([^)]*\)", "", value)).replace("\xa0", " ").strip()


def parse_douban(text: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for label, url in LINK.findall(text):
        if "/group/topic/" not in url or url in seen:
            continue
        seen.add(url)
        rows.append({"title": clean(label), "url": url.split("?")[0],
                     "source": "douban_group_topic"})
    return rows


def parse_smzdm(text: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for label, url in LINK.findall(text):
        clean_url = url.split("#")[0]
        kind = None
        if re.search(r"smzdm\.com/p/\d+", clean_url):
            kind = "product"
        elif re.search(r"post\.smzdm\.com/p/", clean_url):
            kind = "article"
        if not kind or clean_url in seen or any(word in clean(label) for word in BOILER):
            continue
        seen.add(clean_url)
        rows.append({"title": clean(label), "url": clean_url, "source": f"smzdm_{kind}"})
    comment_hints = []
    for label, url in LINK.findall(text):
        m = re.search(r"评论数\s*([\d.]+[kK万]?)", label)
        if m:
            comment_hints.append({"item_url": url.split("#")[0], "hint": m.group(1)})
    return [{"items": rows, "comment_hints": comment_hints}]


def parse_xianyu(text: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for label, url in LINK.findall(text):
        if "/item?id=" not in url or url in seen:
            continue
        seen.add(url)
        title = clean(label)
        price = re.search(r"¥\s*([\d.,]+)", title)
        want = re.search(r"([\d.]+)人想要", title)
        rows.append({"title": title, "url": url.split("&")[0],
                     "price_hint": price.group(1) if price else None,
                     "want_hint": want.group(1) if want else None,
                     "source": "xianyu_item"})
    return rows


PARSERS = {"douban_group": parse_douban, "smzdm_search": parse_smzdm,
           "xianyu_listing": parse_xianyu}


def run(args: argparse.Namespace) -> int:
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    if args.source == "smzdm_search":
        target = "https://search.smzdm.com/?" + urlencode({"s": args.query})
    elif args.source == "douban_group":
        target = "https://www.douban.com/group/explore"
    elif args.source == "xianyu_listing":
        target = args.query if args.query.startswith("http") else "https://www.goofish.com/"
    else:
        target = args.query
    out = Path(args.output_dir).resolve()
    marker = out / "public-source-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    response = fetch(target, args.proxy, args.timeout)
    text = response.get("text", "")
    (out / "reader.md").write_text(text, encoding="utf-8", errors="replace")
    parsed = PARSERS[args.source](text)
    items = parsed[0]["items"] if args.source == "smzdm_search" and parsed else parsed
    extras = parsed[0] if args.source == "smzdm_search" and parsed else {}
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "source": args.source,
        "target_url": target, "reader": response.get("reader") or READER,
        "reader_attempts": response.get("reader_attempts", []),
        "endpoint_failover_attempts": response.get("endpoint_failover_attempts", 0),
        "status": response["status"],
        "http_status": response["http_status"], "error": response["error"],
        "bytes": response["bytes"], "reader_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "items": items, "items_returned": len(items),
        "comment_hints": extras.get("comment_hints", []),
        "complete": False, "authentication": "none",
        "cookies_read": False, "credential_values_persisted": False,
        "automatic_retries": 0,
        "limitations": [
            "Jina reader is a third-party visible-page projection, not a platform API attestation.",
            "Only links exposed in the rendered page are retained; the result is a bounded sample.",
            "Counts and prices are hints from page text and do not prove structured platform fields.",
            "No login, cookie, token, browser profile or challenge-solving is performed.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "source", "items_returned", "reader_sha256")}, ensure_ascii=True))
    return 0 if result["status"] == "ok" and items else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, choices=tuple(PARSERS))
    parser.add_argument("--query", default="", help="SMZDM search query")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=45)
    args = parser.parse_args(argv)
    if args.source == "smzdm_search" and not args.query.strip():
        parser.error("smzdm_search requires --query")
    if not 10 <= args.timeout <= 120:
        parser.error("timeout_10_120_required")
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
