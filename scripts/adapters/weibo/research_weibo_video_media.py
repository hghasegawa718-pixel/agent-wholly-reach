"""Read a public Weibo video anonymously and perform full media extraction.

An ephemeral cloak browser opens the public Weibo page, lets the site perform
its ordinary anonymous visitor flow, and reads the public /ajax/statuses/show
response from page context. No cookies, tokens, login state or browser profile
are read. The selected public mp4 is downloaded and passed to the mandatory
media reader for frames, contact sheet, audio, local ASR and metadata. Signed
URLs are never stored in the result; only host and SHA-256 are retained.
Results remain complete=false because one video sample is not a full tree.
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

import argparse, datetime, hashlib, json, os, re, subprocess, sys
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import research_xhs_browser as xb
READER = _ROOT / "runtime" / "research_media_full_read.py"
SCHEMA = "research-weibo-video-media-v1"
ID_PATTERNS = [
    re.compile(r"m\.weibo\.cn/(?:detail|status)/(\d+)"),
    re.compile(r"weibo\.com/tv/show/\d+:(\d+)"),
    re.compile(r"weibo\.com/\d+/(\d+)"),
    re.compile(r"[?&]id=(\d+)"),
]


def _resolve_browser_bridge() -> None:
    if xb.PW_MJS.is_file():
        return
    env_drl = os.environ.get("DEEP_RESEARCH_LOOP_SKILL_DIR")
    for base in ([Path(env_drl)] if env_drl else []) + [HERE.parent.parent / "deep-research-loop", Path.home() / ".codex/skills/deep-research-loop", Path.home() / ".codex/plugins/deep-research-loop/skills/deep-research-loop"]:
        candidate = base / "assets" / "browser-bridge" / "pw.mjs"
        if candidate.is_file():
            xb.PW_MJS = candidate
            return


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def extract_id(url: str) -> str | None:
    for pattern in ID_PATTERNS:
        m = pattern.search(url)
        if m:
            return m.group(1)
    return None


def probe_js(status_id: str) -> str:
    return """(async () => {
      const out = {url: location.href, title: document.title};
      out.resources = performance.getEntriesByType('resource').map(x => x.name)
        .filter(x => /mp4|m3u8|video|component|statuses\\/show|visitor|incarnate/i.test(x)).slice(0, 100);
      try {
        const r = await fetch('/ajax/statuses/show?id=""" + status_id + """', {credentials: 'same-origin'});
        const t = await r.text();
        out.api = {status: r.status, type: r.headers.get('content-type'), length: t.length, body: t};
      } catch (e) { out.api = {error: String(e)}; }
      return JSON.stringify(out);
    })()"""


def download(url: str, proxy: str, timeout: int, limit: int) -> tuple[bytes, str]:
    opener = build_opener(ProxyHandler({"http": proxy, "https": proxy})) if proxy else build_opener()
    req = Request(url, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://weibo.com/"})
    with opener.open(req, timeout=min(timeout, 120)) as response:
        return response.read(limit + 1)[:limit], response.headers.get("content-type", "")


def choose_video(media_info: dict, max_bytes: int) -> tuple[dict, str] | tuple[None, str]:
    candidates = []
    for row in media_info.get("playback_list") or []:
        info = row.get("play_info") or {}
        url = info.get("url")
        if not isinstance(url, str) or not url.startswith("http"):
            continue
        if "video" not in (info.get("mime") or "") and not url.split("?")[0].lower().endswith(".mp4"):
            continue
        try:
            size = int(info.get("size") or 0)
        except (TypeError, ValueError):
            size = 0
        candidates.append({"url": url, "label": info.get("label"), "width": info.get("width"),
                           "height": info.get("height"), "size": size,
                           "duration": info.get("duration"), "video_codecs": info.get("video_codecs"),
                           "audio_codecs": info.get("audio_codecs"), "fps": info.get("fps")})
    for key in ("mp4_720p_mp4", "mp4_hd_url", "stream_url_hd", "stream_url"):
        url = media_info.get(key)
        if isinstance(url, str) and url.startswith("http"):
            candidates.append({"url": url, "label": key, "width": None, "height": None,
                               "size": 0, "duration": media_info.get("duration")})
            break
    fitting = [x for x in candidates if x["size"] <= max_bytes]
    if fitting:
        return max(fitting, key=lambda x: (x["size"], x["width"] or 0)), "playback_list"
    if candidates:
        return None, "budget_limited"
    return None, "no_public_mp4"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", required=True)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    p.add_argument("--timeout", type=int, default=120)
    p.add_argument("--wait-ms", type=int, default=5000)
    p.add_argument("--max-video-mb", type=int, default=120)
    p.add_argument("--frame-count", type=int, default=6)
    p.add_argument("--asr-seconds", type=int, default=45)
    a = p.parse_args(argv)
    status_id = extract_id(a.url)
    if not status_id:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "weibo_status_id_required"}))
        return 2
    out = Path(a.output_dir).resolve()
    marker = out / "weibo-video-media-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    _resolve_browser_bridge()
    task = {"url": f"https://weibo.com/tv/show/1034:{status_id}", "persist": False,
            "headless": True, "waitUntil": "domcontentloaded", "timeout": a.timeout * 1000,
            "proxy": a.proxy, "executablePath": str(xb._cloak_exe()),
            "actions": [{"type": "wait", "ms": a.wait_ms},
                        {"type": "evaluate", "js": probe_js(status_id), "label": "weibo_video"}],
            "extract": {"title": True, "url": True, "text": False}}
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(xb._node_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    proc = subprocess.run([xb._node_exe(), str(xb.PW_MJS)], input=json.dumps(task, ensure_ascii=False),
                          text=True, encoding="utf-8", errors="replace", capture_output=True,
                          timeout=a.timeout + 90, env=env)
    (out / "browser-bridge-stdout.json").write_text(proc.stdout, encoding="utf-8", errors="replace")
    (out / "browser-bridge-stderr.txt").write_text(proc.stderr, encoding="utf-8", errors="replace")
    try:
        browser = json.loads(proc.stdout) if proc.stdout.strip() else {}
    except json.JSONDecodeError:
        browser = {}
    rows = [r for r in (browser.get("results") or []) if r.get("label") == "weibo_video"]
    if not rows or not rows[0].get("ok") or not isinstance(rows[0].get("value"), str):
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "browser_probe_unavailable"}))
        return 2
    probe = json.loads(rows[0]["value"])
    api = probe.get("api") or {}
    if not api.get("status") or int(api["status"]) != 200 or not api.get("body"):
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "status_show_not_public",
                          "observed_status": api.get("status")}))
        return 2
    raw_path = out / "weibo-status-show.json"
    raw_path.write_text(api["body"], encoding="utf-8", errors="replace")
    status = json.loads(api["body"])
    if int(status.get("ok") or 0) != 1:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "status_show_not_ok",
                          "ok": status.get("ok")}))
        return 2
    page_info = status.get("page_info") or {}
    media_info = page_info.get("media_info") or {}
    video, selection = choose_video(media_info, a.max_video_mb * 1024 * 1024)
    items = []
    if video:
        vdir = out / "video"
        vdir.mkdir(exist_ok=True)
        try:
            raw, ct = download(video["url"], a.proxy, a.timeout, a.max_video_mb * 1024 * 1024)
        except Exception as exc:
            items.append({"kind": "video", "status": "download_error", "error": type(exc).__name__,
                          "host": urlsplit(video["url"]).netloc,
                          "url_sha256": hashlib.sha256(video["url"].encode()).hexdigest()})
        else:
            source = vdir / "source.mp4"
            source.write_bytes(raw)
            rdir = vdir / "read"
            cmd = [sys.executable, str(READER), "--url", "https://local.invalid/media.mp4",
                   "--local-file", str(source), "--output-dir", str(rdir), "--proxy", a.proxy,
                   "--timeout", str(a.timeout), "--frame-count", str(a.frame_count),
                   "--asr-seconds", str(a.asr_seconds)]
            rproc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                                   errors="replace", timeout=a.timeout + 300)
            rpath = rdir / "media-full-read-result.json"
            row = {"kind": "video", "status": "ok" if rpath.is_file() else "media_read_error",
                   "label": video.get("label"), "width": video.get("width"), "height": video.get("height"),
                   "size_hint": video.get("size"), "duration": video.get("duration"),
                   "video_codecs": video.get("video_codecs"), "audio_codecs": video.get("audio_codecs"),
                   "fps": video.get("fps"), "host": urlsplit(video["url"]).netloc,
                   "url_sha256": hashlib.sha256(video["url"].encode()).hexdigest(),
                   "content_type": ct, "bytes": len(raw), "sha256": sha(source)}
            if rpath.is_file():
                rd = json.loads(rpath.read_text(encoding="utf-8"))
                row.update({"reader_receipt": str(rpath.relative_to(out)), "reader_receipt_sha256": sha(rpath),
                            "frames": len(rd.get("frames") or []),
                            "audio_sha256": (rd.get("audio") or {}).get("sha256"),
                            "transcript_sha256": (rd.get("audio") or {}).get("transcript_sha256"),
                            "visual_review_paths": [x.get("absolute_path") for x in (rd.get("visual_review") or {}).get("images", [])]})
            else:
                row["stderr"] = rproc.stderr[-300:]
            items.append(row)
    result = {"schema": SCHEMA, "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "platform": "Weibo", "status_id": status_id, "url_sha256": hashlib.sha256(a.url.encode()).hexdigest(),
              "browser_url": browser.get("url"), "browser_title": browser.get("title"),
              "api_receipt": "weibo-status-show.json", "api_sha256": sha(raw_path),
              "browser_receipt_sha256": sha(out / "browser-bridge-stdout.json"),
              "post": {"text": status.get("text"), "text_raw": status.get("text_raw"),
                       "title": status.get("title"), "created_at": status.get("created_at"),
                       "author": (status.get("user") or {}).get("screen_name"),
                       "comments_count": status.get("comments_count"),
                       "reposts_count": status.get("reposts_count"),
                       "attitudes_count": status.get("attitudes_count"),
                       "reads_count": status.get("reads_count")},
              "media": {"name": media_info.get("name"), "video_title": media_info.get("video_title"),
                        "duration": media_info.get("duration"), "media_id": media_info.get("media_id"),
                        "author_name": media_info.get("author_name"),
                        "selection": selection, "candidates": len(media_info.get("playback_list") or [])},
              "items": items, "comments": {"complete": False, "note": "Comment rows are not read by this media adapter."},
              "complete": False, "authentication": "none", "cookies_read": False, "tokens_read": False,
              "browser_profile_read": False, "challenge_solved": False, "identity_rotated": False,
              "automatic_retries": 0,
              "limitations": ["Anonymous visitor flow is handled by the browser; no credential is read.",
                              "Signed URLs are replaced by host and SHA-256 in this result.",
                              "The model must call view_image on every visual_review path before drawing conclusions."]}
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": "ok", "status_id": status_id,
                      "selection": selection, "items": len(items),
                      "visual_review_paths": sum(len(x.get("visual_review_paths") or []) for x in items),
                      "complete": False}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
