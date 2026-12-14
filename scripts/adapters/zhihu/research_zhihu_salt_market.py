"""Anonymous Zhihu Salt Market catalog, section and free media reader.

Uses only public api.zhihu.com endpoints that were observed to answer without
any authentication. Never reads cookies, tokens, browser profiles or logged-in
sessions, never solves a challenge and never rotates identity. Paid sections
are listed as metadata only; only explicitly free tracks are downloaded.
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

import argparse, hashlib, json, os, shutil, subprocess
from datetime import datetime, timezone
from pathlib import Path

import requests

SCHEMA = "research-zhihu-salt-market-v1"
API = "https://api.zhihu.com"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
      "Accept": "application/json, text/plain, */*"}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def session(proxy: str | None) -> requests.Session:
    s = requests.Session()
    s.trust_env = False
    if proxy:
        s.proxies.update({"http": proxy, "https": proxy})
    s.headers.update(UA)
    return s


def fetch_json(sess: requests.Session, url: str, raw_dir: Path, tag: str) -> tuple[dict, dict]:
    response = sess.get(url, timeout=40)
    raw = response.content
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / (tag + ".txt")).write_bytes(raw)
    meta = {"url": url, "http_status": response.status_code,
            "bytes": len(raw), "sha256": digest(raw)}
    if response.status_code != 200:
        raise RuntimeError("http_" + str(response.status_code) + " tag=" + tag)
    return json.loads(raw.decode("utf-8")), meta


def redact_media_url(url: str) -> str:
    from urllib.parse import urlsplit
    parts = urlsplit(url)
    return parts.scheme + "://" + parts.netloc + parts.path


def read_media(path: Path) -> dict:
    info = {"file": path.name, "bytes": path.stat().st_size,
            "sha256": digest(path.read_bytes())}
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        completed = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries",
             "format=duration,format_name,size:stream=codec_name,codec_type,sample_rate,channels,width,height",
             "-of", "json", str(path)], capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=60)
        if completed.returncode == 0:
            try:
                info["ffprobe"] = json.loads(completed.stdout)
            except ValueError:
                info["ffprobe_unreadable"] = True
    return info


def run_catalog(sess: requests.Session, out: Path, limit: int, types: list[str]) -> dict:
    items: dict[str, dict] = {}
    pages = []
    hinted = {}
    for kind in types:
        offset = 0
        for page_index in range(30):
            url = f"{API}/market/rank_list?type={kind}&sku_type=salt_all&limit={limit}&offset={offset}"
            data, meta = fetch_json(sess, url, out / "raw", f"rank_{kind}_{offset}")
            paging = data.get("paging", {})
            hinted[kind] = paging.get("total")
            rows = data.get("data", [])
            for row in rows:
                sku = str(row.get("sku_id") or "")
                if sku and sku not in items:
                    items[sku] = {
                        "sku_id": sku, "business_id": str(row.get("business_id") or ""),
                        "title": row.get("title"), "description": row.get("description"),
                        "author": row.get("author"), "chapter": row.get("chapter"),
                        "price": row.get("price"), "url": row.get("url"),
                        "image_urls": row.get("image") or [],
                        "online_time": row.get("online_time"), "source_type": kind,
                    }
            pages.append({"type": kind, "offset": offset, "items": len(rows),
                          "paging": paging, **meta})
            if paging.get("is_end") or not rows:
                break
            offset = paging.get("offset", offset) + paging.get("limit", limit)
    report = {"schema": SCHEMA, "mode": "catalog", "retrieved_at": now(),
              "pages": pages, "hinted_total_by_type": hinted,
              "unique_sku_count": len(items), "items": list(items.values()),
              "complete": False,
              "coverage_reason": "Anonymous rank_list pagination returns a bounded public window; hinted totals are not coverage.",
              "authentication": "none", "cookies_read": False, "tokens_read": False,
              "browser_profile_read": False, "challenge_solved": False,
              "identity_rotated": False, "automatic_retries": 0}
    (out / "catalog.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"mode": "catalog", "unique_sku_count": len(items), "pages": len(pages), "complete": False}


def run_sections(sess: requests.Session, out: Path, business_id: str) -> dict:
    url = f"{API}/remix/well/{business_id}/catalog?offset=0&limit=100&order_by=global_idx"
    data, meta = fetch_json(sess, url, out / "raw", f"sections_{business_id}")
    paging = data.get("paging", {})
    sections = []
    for row in data.get("data", []):
        cell = row.get("section_cell") or {}
        sections.append({
            "id": str(row.get("id") or ""), "title": row.get("title"),
            "index": row.get("index"), "chapter": row.get("chapter"),
            "is_free": bool(row.get("is_free")), "is_locked": bool(row.get("is_locked")),
            "ownership": row.get("section_ownership_type"),
            "meta": row.get("meta"), "meta_v3": row.get("meta_v3"),
            "like_count": row.get("like_count"), "published_at": row.get("published_at"),
            "cell_type": cell.get("type"), "manuscript_url": cell.get("url"),
        })
    section_list_complete = not paging.get("has_next") and len(sections) == paging.get("totals", -1)
    report = {"schema": SCHEMA, "mode": "sections", "retrieved_at": now(),
              "business_id": business_id, "paging": paging, "source": meta,
              "section_count": len(sections), "sections": sections,
              "section_list_complete": section_list_complete,
              "content_complete": False,
              "complete": False,
              "coverage_reason": "Chapter list may be complete, but free/try/locked body text is not anonymously readable; manuscript route returned 404 in live probes.",
              "authentication": "none", "cookies_read": False, "tokens_read": False,
              "browser_profile_read": False, "challenge_solved": False,
              "identity_rotated": False, "automatic_retries": 0}
    (out / "sections.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"mode": "sections", "section_count": len(sections),
            "section_list_complete": section_list_complete, "complete": False}


def run_album(sess: requests.Session, out: Path, album_id: str, max_free: int) -> dict:
    url = f"{API}/remix/albums/{album_id}"
    data, meta = fetch_json(sess, url, out / "raw", f"album_{album_id}")
    tracks = []
    raw_tracks = data.get("tracks") or []
    for row in raw_tracks:
        audio = row.get("audio") or {}
        media_url = audio.get("url") or ""
        tracks.append({
            "id": str(row.get("id") or ""), "title": row.get("title"),
            "index": row.get("index"), "is_free": bool(row.get("is_free")),
            "comment_count": row.get("comment_count"),
            "duration_ms": audio.get("duration"), "size_text": audio.get("size"),
            "audio_host": redact_media_url(media_url).rsplit("/", 1)[0] if media_url else "",
            "audio_url_redacted": redact_media_url(media_url) if media_url else "",
        })
    media = []
    media_dir = out / "media"
    for row in raw_tracks:
        if not row.get("is_free") or len(media) >= max_free:
            continue
        audio = row.get("audio") or {}
        media_url = audio.get("url")
        if not media_url:
            continue
        response = sess.get(media_url, timeout=90)
        if response.status_code != 200 or not response.content:
            media.append({"track_id": str(row.get("id")), "download_status": response.status_code,
                          "complete": False})
            continue
        suffix = ".mp3" if "audio/mpeg" in (response.headers.get("content-type") or "") else ".bin"
        path = media_dir / ("track_" + str(row.get("id")) + suffix)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(response.content)
        item = read_media(path)
        item.update({"track_id": str(row.get("id")), "title": row.get("title"),
                     "download_status": response.status_code, "complete": False})
        media.append(item)
    report = {"schema": SCHEMA, "mode": "album", "retrieved_at": now(),
              "album_id": album_id, "title": data.get("title"),
              "description_html": (data.get("description") or {}).get("content"),
              "synopsis": data.get("synopsis"), "track_count": data.get("track_count"),
              "public": data.get("is_public"), "source": meta,
              "tracks": tracks, "downloaded_free_media": media,
              "paid_tracks_metadata_only": True, "complete": False,
              "coverage_reason": "Only explicitly free tracks are downloaded; paid tracks remain metadata-only.",
              "authentication": "none", "cookies_read": False, "tokens_read": False,
              "browser_profile_read": False, "challenge_solved": False,
              "identity_rotated": False, "automatic_retries": 0}
    (out / "album.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"mode": "album", "track_count": len(tracks),
            "downloaded_free_media": len(media), "complete": False}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mode", required=True, choices=["catalog", "sections", "album"])
    p.add_argument("--output-dir", required=True)
    p.add_argument("--proxy", help="optional explicit proxy URL; environment proxies are ignored")
    p.add_argument("--limit", type=int, default=100)
    p.add_argument("--types", default="hottest,newest")
    p.add_argument("--business-id")
    p.add_argument("--album-id")
    p.add_argument("--max-free-tracks", type=int, default=2)
    args = p.parse_args(argv)
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    sess = session(args.proxy)
    try:
        if args.mode == "catalog":
            summary = run_catalog(sess, out, args.limit, [x for x in args.types.split(",") if x])
        elif args.mode == "sections":
            if not args.business_id:
                raise SystemExit("--business-id required for sections")
            summary = run_sections(sess, out, args.business_id)
        else:
            if not args.album_id:
                raise SystemExit("--album-id required for album")
            summary = run_album(sess, out, args.album_id, args.max_free_tracks)
    except Exception as exc:
        print(json.dumps({"schema": SCHEMA, "ok": False, "error": type(exc).__name__,
                          "detail": str(exc)[:300]}, ensure_ascii=False))
        return 2
    print(json.dumps({"schema": SCHEMA, "ok": True, **summary}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
