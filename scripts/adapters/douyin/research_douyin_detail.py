#!/usr/bin/env python3
"""Read public Douyin video/note detail text via CloakBrowser (anonymous).

Douyin's search API is login-gated, but an individual /video/<id> or /note/<id>
page renders publicly in a stealth browser: description, author, author stats
(fans / total likes received) and publish time are visible.  Full comments
remain behind "登录后查看更多评论" and are not claimed here.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "research-douyin-detail-v1"
RUNTIME = Path(__file__).resolve().parents[2] / "runtime" / "research_cloakbrowser.py"
MOBILE_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
             "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")


def parse_share_router(html: str, video_id: str) -> dict[str, Any] | None:
    """Parse iesdouyin share page window._ROUTER_DATA structured item_list."""
    m = re.search(r"window\._ROUTER_DATA\s*=\s*", html or "")
    if not m:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(html[m.end():])
    except Exception:  # noqa: BLE001
        return None
    loader = obj.get("loaderData") if isinstance(obj, dict) else None
    if not isinstance(loader, dict):
        return None
    found = None
    for key, val in loader.items():
        if not isinstance(val, dict):
            continue
        vir = val.get("videoInfoRes")
        if not isinstance(vir, dict):
            continue
        for item in vir.get("item_list") or []:
            if isinstance(item, dict) and str(item.get("aweme_id") or "") == str(video_id):
                found = item; break
        if found:
            break
    if not found:
        return None
    author = found.get("author") if isinstance(found.get("author"), dict) else {}
    stats = found.get("statistics") if isinstance(found.get("statistics"), dict) else {}
    desc = found.get("desc") or ""
    ct = found.get("create_time")
    publish = None
    if isinstance(ct, (int, float)) and ct > 0:
        publish = datetime.datetime.fromtimestamp(ct, datetime.timezone(datetime.timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")
    kind = "note" if (found.get("aweme_type") in (68, 150) or found.get("images")) else "video"
    comments = found.get("comment_list") if isinstance(found.get("comment_list"), list) else []
    return {
        "id": str(found.get("aweme_id") or video_id), "kind": kind,
        "source": "iesdouyin_share_router", "final_url": f"https://www.iesdouyin.com/share/video/{video_id}/",
        "title": (desc.splitlines()[0] if desc else "")[:220] or None, "description": desc or None,
        "author": author.get("nickname"), "author_unique_id": author.get("unique_id"),
        "author_sec_uid": author.get("sec_uid"), "author_signature": author.get("signature"),
        "publish_time": publish,
        "statistics": {k: stats.get(k) for k in ("digg_count", "comment_count", "collect_count", "share_count", "play_count")},
        "embedded_comments_count": len(comments), "comments_available": False,
        "comments_note": "share item_list comment_list is usually empty; full comments remain login-gated",
    }


def fetch_share(video_id: str, timeout: int) -> tuple[dict[str, Any] | None, str | None]:
    import requests
    url = f"https://www.iesdouyin.com/share/video/{video_id}/"
    try:
        r = requests.get(url, headers={"User-Agent": MOBILE_UA, "Accept-Language": "zh-CN,zh;q=0.9"}, timeout=timeout)
        parsed = parse_share_router(r.text, video_id)
        return (parsed, None) if parsed else (None, f"share_router_no_item:{r.status_code}")
    except Exception as exc:  # noqa: BLE001
        return None, f"share_error:{type(exc).__name__}:{exc}"[:200]


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def parse_detail_text(text: str, title: str, final_url: str) -> dict[str, Any]:
    lines = [x.strip() for x in (text or "").splitlines() if x.strip()]
    author = stats_text = desc = publish_time = None
    for i, line in enumerate(lines):
        if "粉丝" in line and "获赞" in line:
            stats_text = line
            if i > 0:
                author = lines[i - 1]
        if line.startswith("发布时间"):
            m = re.search(r"发布时间[:：]\s*([0-9\-/: ]+)", line)
            if m:
                publish_time = m.group(1).strip()
            if i > 0:
                desc = lines[i - 1]
    fans = likes_text = None
    if stats_text:
        mf = re.search(r"粉丝\s*([^\s获]+)", stats_text)
        ml = re.search(r"获赞\s*([^\s]+)", stats_text)
        fans = mf.group(1) if mf else None
        likes_text = ml.group(1) if ml else None
    comment_visible = None
    mc = re.search(r"评论\s*[（(]\s*(\d+)\s*[）)]", text or "")
    if mc:
        comment_visible = int(mc.group(1))
    page_title = re.sub(r"\s*[-–—]\s*抖音\s*$", "", title or "").strip() or None
    kind = "note" if "/note/" in (final_url or "") else ("video" if "/video/" in (final_url or "") else "unknown")
    m_id = re.search(r"/(?:video|note)/(\d+)", final_url or "") or re.search(r"/(?:video|note)/(\d+)", title or "")
    return {
        "id": m_id.group(1) if m_id else None, "kind": kind, "final_url": final_url,
        "title": page_title, "description": desc, "author": author,
        "author_stats_text": stats_text, "fans_text": fans, "total_likes_received_text": likes_text,
        "publish_time": publish_time, "comment_count_visible": comment_visible,
        "comments_available": False, "comments_note": "full comments require login (登录后查看更多评论); only public detail text is returned",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", default="")
    ap.add_argument("--id", default="")
    ap.add_argument("--kind", choices=["video", "note"], default="video")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--wait-ms", type=int, default=13000)
    ap.add_argument("--timeout", type=int, default=90)
    ap.add_argument("--no-share", action="store_true")
    args = ap.parse_args(argv)
    if args.url:
        url = args.url
    elif args.id:
        url = f"https://www.douyin.com/{args.kind}/{args.id}"
    else:
        raise SystemExit("--url or --id required")
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    m = re.search(r"/(?:video|note|shipin)/(\d+)", url) or re.search(r"(\d{10,})", args.id or "")
    video_id = m.group(1) if m else ""
    share_err = None
    share = None
    if video_id and not args.no_share:
        share, share_err = fetch_share(video_id, min(args.timeout, 25))
    if share:
        detail = share; ok = True
        result = {"schema": SCHEMA, "retrieved_at": _now(), "input_url": url, "status": "ok",
                  "detail": share, "raw_text_chars": 0, "error": None, "method": "iesdouyin_share_router",
                  "raw_receipt": None, "share_fallback_error": share_err, "complete": False,
                  "authentication": "none: public iesdouyin share page _ROUTER_DATA",
                  "limitations": ["Share-page structured item_list only; comment_list usually empty; full comments require login.",
                                  "Some videos/regions return an empty share item_list; CloakBrowser page fallback is then used."]}
    else:
        runtime_out = out / "cloakbrowser"
        runtime_out.mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, "-X", "utf8", str(RUNTIME), "--url", url, "--output-dir", str(runtime_out),
               "--wait-ms", str(args.wait_ms), "--timeout", str(args.timeout)]
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=args.timeout + 30)
        raw: dict[str, Any] = {}
        try:
            raw = json.loads((runtime_out / "cloakbrowser-result.json").read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            raw = {}
        items = raw.get("items") or []
        text = str((items[0] if items else {}).get("text") or "")
        detail = parse_detail_text(text, str(raw.get("title") or ""), str(raw.get("final_url") or raw.get("target") or url))
        ok = bool(raw.get("status") == "ok" and (detail.get("description") or detail.get("author") or detail.get("publish_time")))
        result = {"schema": SCHEMA, "retrieved_at": _now(), "input_url": url, "status": "ok" if ok else "failed",
                  "detail": detail if ok else None, "raw_text_chars": len(text), "method": "cloakbrowser_page",
                  "share_fallback_error": share_err,
                  "error": None if ok else (raw.get("note") or proc.stderr[-200:] or "detail_parse_failed"),
                  "raw_receipt": str(runtime_out / "cloakbrowser-result.json"), "complete": False,
                  "authentication": "none: public Douyin detail page via CloakBrowser",
                  "limitations": ["Public page text only; full comments require login; page layout/localization can vary."]}
    (out / "douyin-detail-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"], "method": result.get("method"),
                      "id": detail.get("id"), "author": detail.get("author"),
                      "publish_time": detail.get("publish_time")}, ensure_ascii=False))
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
