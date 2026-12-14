"""One-shot anonymous interface boundaries refreshed in turn 1213.

A public API directory and documentation page for the WeChat Channels parser
are checked for any anonymous comment endpoint. Legacy Taobao and JD review
endpoints are checked for their current anonymous interface state. Raw bytes
and SHA-256 are preserved. No login, cookie, token, browser profile, captcha
bypass, identity rotation or retry is used; every case stays complete=false.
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

import os

import argparse
import datetime
import hashlib
import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

SCHEMA = "research-anonymous-boundary-refresh-1213-v1"
PROXY = (os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or "")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"

DIRECTORY_URL = "https://api.bugpk.com/extend/ajaxApi.php?act=batch_home"
DOC_URL = "https://api.bugpk.com/doc-wxsph.html"
TAOBAO_FEED = ("https://rate.taobao.com/feedRateList.htm?auctionNumId=676823348915"
               "&currentPageNum=1&pageSize=20")
TAOBAO_DETAIL = "https://rate.taobao.com/detailRateList.htm?auctionNumId=676823348915&currentPageNum=1"
JD_CLASSIC = ("https://club.jd.com/comment/productPageComments.action?productId=100012043978"
              "&score=0&sortType=5&page=0&pageSize=10&isShadowSku=0&fold=1")
JD_MOBILE = ("https://api.m.jd.com/client.action?functionId=getCommentList&body="
             "%7B%22productId%22%3A%22100012043978%22%2C%22page%22%3A0%2C%22pageSize%22%3A10%7D"
             "&appid=item-v3")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def get(url: str, proxy: str, timeout: int) -> dict[str, Any]:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy})) if proxy else urllib.request.build_opener()
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with opener.open(request, timeout=timeout) as response:
            return {"status": response.status, "raw": response.read(2_000_001)[:2_000_000], "error": None}
    except urllib.error.HTTPError as exc:
        return {"status": exc.code, "raw": exc.read(2_000_001)[:2_000_000], "error": None}
    except Exception as exc:
        return {"status": None, "raw": b"", "error": type(exc).__name__}


def classify_directory(raw: bytes, status: int | None = None) -> dict[str, Any]:
    document = json.loads(raw.decode("utf-8"))
    rows = document.get("data", {}).get("list") or []
    terms = ("comment", "评论", "reply", "回复")
    hits = [r.get("name", "") for r in rows
            if any(t in (r.get("name", "") + r.get("desc", "") + r.get("uri", "")).lower() for t in terms)
            and r.get("name", "") != "随机评论"]
    kind = "NO_COMMENT_ENDPOINT" if rows and not hits else "UNCLASSIFIED"
    return {"classification": kind, "endpoint_count": len(rows),
            "has_wxsph_parser": any(r.get("uri") == "doc-wxsph.html" for r in rows),
            "comment_named_endpoints": hits, "matched_expected": kind == "NO_COMMENT_ENDPOINT" and any(r.get("uri") == "doc-wxsph.html" for r in rows)}


def classify_wxsph_doc(raw: bytes, status: int | None = None) -> dict[str, Any]:
    text = raw.decode("utf-8", "replace")
    paths = sorted(set(__import__("re").findall(r"https://api\.bugpk\.com/api/[A-Za-z0-9_/.-]+", text)))
    kind = "VIDEO_PARSER_ONLY" if paths == ["https://api.bugpk.com/api/wxsph"] else "UNCLASSIFIED"
    return {"classification": kind, "documented_api_paths": paths,
            "comment_count_mentioned": "comment_count" in text,
            "comment_list_endpoint_documented": any("comment" in p for p in paths),
            "matched_expected": kind == "VIDEO_PARSER_ONLY" and "comment_count" in text}


def classify_taobao(raw: bytes, status: int | None = None) -> dict[str, Any]:
    text = raw.decode("utf-8", "replace")
    shell = "x5referer" in text and "login_jump" in text
    return {"classification": "ANTI_AUTOMATION_SHELL" if shell else "UNCLASSIFIED",
            "matched_expected": shell}


def classify_jd(status: int | None, raw: bytes, expect_status: int, marker: str) -> dict[str, Any]:
    text = raw.decode("utf-8", "replace")
    ok = status == expect_status and marker in text
    return {"classification": f"HTTP_{status}_{'MARKER' if marker in text else 'NO_MARKER'}",
            "matched_expected": ok}


def jd_classic(raw: bytes, status: int | None) -> dict[str, Any]:
    return classify_jd(status, raw, 444, "The Request Forbidden")


def jd_mobile(raw: bytes, status: int | None) -> dict[str, Any]:
    return classify_jd(status, raw, 200, "no access")


CASES: list[tuple[str, str, Callable[..., dict[str, Any]]]] = [
    ("bugpk_api_directory", DIRECTORY_URL, classify_directory),
    ("bugpk_wxsph_doc", DOC_URL, classify_wxsph_doc),
    ("taobao_feed_legacy", TAOBAO_FEED, classify_taobao),
    ("taobao_detail_legacy", TAOBAO_DETAIL, classify_taobao),
    ("jd_comment_classic", JD_CLASSIC, jd_classic),
    ("jd_comment_mobile", JD_MOBILE, jd_mobile),
]


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "anonymous-boundary-refresh-1213-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "ok": False, "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for key, url, classify in CASES:
        got = get(url, args.proxy, args.timeout)
        raw_name = key + ".bin"
        (out / raw_name).write_bytes(got["raw"])
        detail = classify(got["raw"], got["status"])
        rows.append({"key": key, "url_endpoint": url.split("?")[0], "http_status": got["status"],
                     "transport_error": got["error"], "raw_file": raw_name,
                     "raw_bytes": len(got["raw"]), "raw_sha256": sha(got["raw"]), **detail})
    result = {"schema": SCHEMA, "retrieved_at": utc_now(), "proxy": args.proxy,
              "receipts": rows, "all_expected": all(r["matched_expected"] for r in rows),
              "complete": False, "cookies_read": False, "tokens_read": False,
              "browser_profile_read": False, "challenge_solved": False,
              "identity_rotated": False, "automatic_retries": 0,
              "limitations": ["One bounded anonymous observation per endpoint; an interface state is not proof that content does not exist.",
                              "The public parser directory exposes only a video parser for WeChat Channels, so comments have no anonymous list endpoint here.",
                              "Taobao and JD legacy review endpoints return anti-automation or access-denied states; no login or captcha bypass is attempted.",
                              "No login, cookie, token, browser profile, captcha bypass or identity rotation is used."]}
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "all_expected": result["all_expected"],
                      "rows": [{k: r[k] for k in ("key", "classification", "http_status")} for r in rows],
                      "complete": False}, ensure_ascii=False, indent=2))
    return 0 if result["all_expected"] else 2


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--proxy", default=PROXY)
    p.add_argument("--timeout", type=int, default=30)
    p.add_argument("--output-dir", required=True)
    return run(p.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
