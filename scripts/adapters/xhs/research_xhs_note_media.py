"""Read public Xiaohongshu note media (video/images) anonymously.

A public note URL with xsec_token is opened in an ephemeral browser (no profile,
no login, no cookie read). The page's own inline state exposes public CDN media
URLs and subtitles. A bounded media file is downloaded and passed to the
mandatory media reader, which extracts frames, contact sheet, audio, local ASR
and model-ready visual_review paths. Signed URLs are never stored; only their
host and SHA-256 are recorded. No captcha bypass or identity rotation is used.
Results stay complete=false.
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

import argparse, datetime, hashlib, json, os, subprocess, sys
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import research_xhs_browser as xb
import research_xhs_ssr_state as ssr
READER = _ROOT / "runtime" / "research_media_full_read.py"
SCHEMA = "research-xhs-note-media-v2"
def _resolve_browser_bridge() -> None:
    # Agent Wholly Reach depends on an installed deep-research-loop but does not
    # duplicate its ~877 MB browser/runtime assets. Reuse that installed bridge.
    if xb.PW_MJS.is_file():
        return
    env_drl = os.environ.get("DEEP_RESEARCH_LOOP_SKILL_DIR")
    for base in ([Path(env_drl)] if env_drl else []) + [HERE.parent.parent / "deep-research-loop", Path.home() / ".codex/skills/deep-research-loop", Path.home() / ".codex/plugins/deep-research-loop/skills/deep-research-loop"]:
        candidate = base / "assets" / "browser-bridge" / "pw.mjs"
        if candidate.is_file():
            xb.PW_MJS = candidate
            return


NOTE_JS = """(() => { const m = window.__INITIAL_STATE__ && window.__INITIAL_STATE__.note && window.__INITIAL_STATE__.note.noteDetailMap; const out = {}; for (const [k, v] of Object.entries(m || {})) { const n = v && v.note; if (!n) continue; out[k] = { title: n.title, desc: n.desc, type: n.type, imageList: JSON.parse(JSON.stringify(n.imageList || [])), video: JSON.parse(JSON.stringify(n.video || {})) }; } return JSON.stringify(out); })()"""


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def download(url: str, proxy: str, timeout: int, limit: int) -> tuple[bytes, str]:
    opener = build_opener(ProxyHandler({"http": proxy, "https": proxy})) if proxy else build_opener()
    request = Request(url, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.xiaohongshu.com/"})
    with opener.open(request, timeout=min(timeout, 90)) as response:
        return response.read(limit + 1)[:limit], response.headers.get("content-type", "")


def collect_media(note: dict) -> dict:
    out: dict = {"videos": [], "images": [], "subtitles": []}
    video = note.get("video") or {}
    stream = (video.get("media") or {}).get("stream") or {}
    for codec in ("h264", "av1", "h265", "h266"):
        for item in stream.get(codec) or []:
            if not isinstance(item, dict):
                continue
            url = item.get("masterUrl")
            if isinstance(url, str) and url.startswith("http"):
                out["videos"].append({"codec": codec, "width": item.get("width"), "height": item.get("height"),
                                      "duration_ms": item.get("duration"), "size_hint": item.get("size"),
                                      "url": url.split("?")[0], "full_url": url})
                break
        if out["videos"]:
            break
    subs = video.get("mediaV2") or {}
    if isinstance(subs, str):
        try:
            subs = json.loads(subs)
        except json.JSONDecodeError:
            subs = {}
    video_meta = subs.get("video") or {}
    opaque = video_meta.get("opaque1") or {}
    sub_map = subs.get("subtitles") or video_meta.get("subtitles") or opaque.get("subtitles") or {}
    for lang, rows in sub_map.items():
        for row in rows or []:
            url = row.get("url")
            if isinstance(url, str) and url.startswith("http"):
                out["subtitles"].append({"language": lang, "url": url.split("?")[0], "full_url": url})
    for i, item in enumerate(note.get("imageList") or []):
        if not isinstance(item, dict):
            continue
        candidates = [item.get("urlDefault"), item.get("url")]
        candidates += [x.get("url") for x in (item.get("infoList") or []) if isinstance(x, dict)]
        candidates.append(item.get("urlPre"))
        url = next((u for u in candidates if isinstance(u, str) and u.startswith("http")), None)
        if url:
            out["images"].append({"index": i, "url": url.split("?")[0]})
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", required=True, help="public note URL with xsec_token")
    p.add_argument("--output-dir", required=True)
    p.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    p.add_argument("--timeout", type=int, default=120)
    p.add_argument("--wait-ms", type=int, default=5000)
    p.add_argument("--max-video-mb", type=int, default=120)
    p.add_argument("--max-images", type=int, default=3)
    p.add_argument("--frame-count", type=int, default=6)
    p.add_argument("--asr-seconds", type=int, default=45)
    a = p.parse_args(argv)
    if "xsec_token" not in urlsplit(a.url).query or not ssr.NOTE_ID_RE.search(a.url):
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "public_note_url_required"}))
        return 2
    out = Path(a.output_dir).resolve()
    marker = out / "xhs-note-media-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    _resolve_browser_bridge()
    task = {"url": a.url, "persist": False, "headless": True, "waitUntil": "domcontentloaded",
            "timeout": a.timeout * 1000, "proxy": a.proxy, "executablePath": str(xb._cloak_exe()),
            "actions": [{"type": "wait", "ms": a.wait_ms},
                        {"type": "evaluate", "js": NOTE_JS, "label": "note_media"}],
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
    rows = [r for r in (browser.get("results") or []) if r.get("label") == "note_media"]
    if not rows or not rows[0].get("ok") or not isinstance(rows[0].get("value"), str):
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "browser_state_unavailable"}))
        return 2
    notes = json.loads(rows[0]["value"])
    note_id = ssr.NOTE_ID_RE.search(a.url).group(1)
    note = notes.get(note_id) or (next(iter(notes.values())) if notes else {})
    if not note:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "note_not_in_state"}))
        return 2
    state_path = out / "note-media-state.json"
    state_path.write_text(json.dumps(note, ensure_ascii=False, indent=2), encoding="utf-8")
    media = collect_media(note)
    items = []
    limit = a.max_video_mb * 1024 * 1024
    for video in media["videos"][:1]:
        vdir = out / "video"
        vdir.mkdir(exist_ok=True)
        try:
            raw, ct = download(video["full_url"], a.proxy, a.timeout, limit)
        except Exception as exc:
            items.append({"kind": "video", "status": "download_error", "error": type(exc).__name__,
                          "host": urlsplit(video["url"]).netloc, "url_sha256": hashlib.sha256(video["url"].encode()).hexdigest()})
            continue
        source = vdir / "source.bin"
        source.write_bytes(raw)
        synthetic = "https://local.invalid/media.mp4" if "mp4" in ct or video["codec"] == "h264" else "https://local.invalid/media.mkv"
        rdir = vdir / "read"
        cmd = [sys.executable, str(READER), "--url", synthetic, "--local-file", str(source),
               "--output-dir", str(rdir), "--proxy", a.proxy, "--timeout", str(a.timeout),
               "--frame-count", str(a.frame_count), "--asr-seconds", str(a.asr_seconds)]
        rproc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=a.timeout + 240)
        rpath = rdir / "media-full-read-result.json"
        row = {"kind": "video", "status": "ok" if rpath.is_file() else "media_read_error",
               "codec": video.get("codec"), "width": video.get("width"), "height": video.get("height"),
               "duration_ms": video.get("duration_ms"), "size_hint": video.get("size_hint"),
               "host": urlsplit(video["url"]).netloc, "url_sha256": hashlib.sha256(video["url"].encode()).hexdigest(),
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
    for sub in media["subtitles"][:2]:
        sdir = out / "subtitles"
        sdir.mkdir(exist_ok=True)
        name = (sub["language"] or "unknown").replace("/", "_") + ".srt"
        try:
            raw, ct = download(sub["full_url"], a.proxy, a.timeout, 2_000_000)
            (sdir / name).write_bytes(raw)
            items.append({"kind": "subtitle", "language": sub.get("language"), "status": "ok",
                          "host": urlsplit(sub["url"]).netloc, "url_sha256": hashlib.sha256(sub["url"].encode()).hexdigest(),
                          "bytes": len(raw), "sha256": sha(sdir / name), "file": str((sdir / name).relative_to(out))})
        except Exception as exc:
            items.append({"kind": "subtitle", "language": sub.get("language"), "status": "download_error",
                          "error": type(exc).__name__})
    for image in media["images"][:max(0, a.max_images)]:
        idir = out / f"image-{image['index']:02d}"
        idir.mkdir(exist_ok=True)
        try:
            raw, ct = download(image["url"], a.proxy, a.timeout, 20_000_000)
        except Exception as exc:
            items.append({"kind": "image", "status": "download_error", "error": type(exc).__name__,
                          "host": urlsplit(image["url"]).netloc})
            continue
        source = idir / "source.bin"
        source.write_bytes(raw)
        rdir = idir / "read"
        cmd = [sys.executable, str(READER), "--url", "https://local.invalid/media.jpg", "--local-file", str(source),
               "--output-dir", str(rdir), "--proxy", a.proxy, "--timeout", str(a.timeout)]
        rproc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=a.timeout + 180)
        rpath = rdir / "media-full-read-result.json"
        row = {"kind": "image", "index": image["index"], "status": "ok" if rpath.is_file() else "media_read_error",
               "host": urlsplit(image["url"]).netloc, "url_sha256": hashlib.sha256(image["url"].encode()).hexdigest(),
               "bytes": len(raw), "sha256": sha(source)}
        if rpath.is_file():
            rd = json.loads(rpath.read_text(encoding="utf-8"))
            row.update({"reader_receipt": str(rpath.relative_to(out)), "reader_receipt_sha256": sha(rpath),
                        "visual_review_paths": [x.get("absolute_path") for x in (rd.get("visual_review") or {}).get("images", [])]})
        else:
            row["stderr"] = rproc.stderr[-300:]
        items.append(row)
    result = {"schema": SCHEMA, "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "platform": "Xiaohongshu", "note_url_sha256": hashlib.sha256(a.url.encode()).hexdigest(),
              "note_id": note_id, "title": note.get("title"), "description": note.get("desc"),
              "state_receipt": "note-media-state.json", "state_sha256": sha(state_path),
              "browser_receipt_sha256": sha(out / "browser-bridge-stdout.json"),
              "media_found": {k: len(v) for k, v in media.items()}, "items": items,
              "comments": {"complete": False, "note": "Comment rows are not read by this media adapter."},
              "complete": False, "authentication": "none", "cookies_read": False, "tokens_read": False,
              "browser_profile_read": False, "challenge_solved": False, "identity_rotated": False,
              "automatic_retries": 0,
              "limitations": ["Media is a bounded sample from one public note; complete=false.",
                              "Signed media and subtitle URLs are never stored; only host and SHA-256 are retained.",
                              "The model must call view_image on every visual_review path before drawing conclusions."]}
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": "ok", "note_id": note_id,
                      "media_found": result["media_found"], "items": len(items),
                      "visual_review_paths": sum(len(x.get("visual_review_paths") or []) for x in items),
                      "complete": False}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
