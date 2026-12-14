"""YouTube subtitle adapter — captions via Invidious, no API key, no login.

AWR had four youtube adapters (comments, invidious tree/union, piped tree) and none of them
read subtitles. agent-reach has `youtube subtitle`, but its channel can be rate-limited for an
hour at a time. This adapter talks to Invidious directly:

    GET /api/v1/captions/<videoId>                  -> [{label, language_code, url}]
    GET /api/v1/captions/<videoId>?label=<label>    -> WebVTT text

Invidious instances come from the same pool research_youtube_invidious_union already probes, so
a dead instance is skipped rather than fatal.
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
import json
import re
import shutil
import ssl
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-youtube-subtitle-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

#: Public Invidious instances, tried in order. The union adapter probes the same kind of pool.
INSTANCES = (
    "https://inv.nadeko.net",
    "https://invidious.nerdvpn.de",
    "https://yewtu.be",
    "https://invidious.f5.si",
    "https://iv.melmac.space",
    "https://invidious.privacyredirect.com",
)
VIDEO_RE = re.compile(r"(?:v=|/shorts/|youtu\.be/|/embed/)([A-Za-z0-9_-]{11})")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def video_id(target: str) -> str:
    m = VIDEO_RE.search(target or "")
    if m:
        return m.group(1)
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", target or ""):
        return target
    return ""


def _opener(proxy: str = ""):
    handlers = [urllib.request.HTTPSHandler(context=ssl.create_default_context())]
    if proxy:
        handlers.insert(0, urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    return urllib.request.build_opener(*handlers)


_CHALLENGE_MARKERS = ("Verifying your browser", "Just a moment", "__cf_chl",
                      "cf-challenge", "enable JavaScript")


def _looks_like_challenge(body: str) -> bool:
    head = body[:4000]
    return any(marker in head for marker in _CHALLENGE_MARKERS)


def get(url: str, timeout: float, proxy: str = "") -> tuple[int | None, str, str | None]:
    """Direct first; on a challenge page or transport error, fall through to the ladder.

    A bare urllib call to any public Invidious instance returns a 200 whose body is a
    "Verifying your browser..." challenge, not captions. The ladder's anti-bot rungs
    (cloakbrowser / scrapling / browser_render) exist for exactly that.
    """
    opener = _opener(proxy)
    body = ""
    status: int | None = None
    err: str | None = None
    try:
        with opener.open(urllib.request.Request(
                url, headers={"User-Agent": UA, "Accept": "*/*"}), timeout=timeout) as resp:
            status = resp.status
            body = resp.read(3_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        status, err = exc.code, f"http_{exc.code}"
    except urllib.error.URLError as exc:
        err = f"URLError: {str(exc.reason)[:80]}"
    except (ValueError, OSError) as exc:
        err = f"{type(exc).__name__}"

    if body and not _looks_like_challenge(body):
        return status, body, err

    # Challenge page or transport failure: ask the ladder.
    try:
        import research_fetch_fallback as ff
        result = ff.fetch(url, timeout=timeout, want="text")
        if result.get("ok"):
            text = str(result.get("text") or "")
            if text and not _looks_like_challenge(text):
                return 200, text, None
            return None, "", f"challenge_via_ladder:{result.get('via')}"
    except Exception as exc:  # noqa: BLE001
        return None, "", f"ladder:{type(exc).__name__}"

    return status, body, err or "challenge_page"


def vtt_to_text(vtt: str) -> str:
    """Strip WebVTT timing/cue markup and collapse repeated auto-caption lines."""
    lines: list[str] = []
    for raw in vtt.splitlines():
        line = raw.strip()
        if not line or line.isdigit() or "-->" in line or line.startswith(("WEBVTT", "Kind:",
                                                                          "Language:", "NOTE")):
            continue
        line = re.sub(r"<[^>]+>", "", line)
        line = re.sub(r"&amp;", "&", line)
        if line and (not lines or lines[-1] != line):
            lines.append(line)
    # Auto-captions repeat rolling windows; drop lines already contained in the tail.
    out: list[str] = []
    for line in lines:
        if out and out[-1].endswith(line):
            continue
        out.append(line)
    return " ".join(out)


def via_ytdlp(vid: str, lang: str, timeout: float, out_dir: Path,
              cookies_browser: str = "", cookies_file: str = "") -> tuple[str, str, list]:
    """Download captions with yt-dlp into out_dir. Returns (text, note, tracks)."""
    exe = shutil.which("yt-dlp") or shutil.which("yt-dlp.exe")
    if not exe:
        return "", "yt_dlp_not_found", []
    tmpl = str(out_dir / "%(id)s.%(ext)s")
    cmd = [exe, "--skip-download", "--write-subs", "--write-auto-subs",
           "--sub-format", "vtt", "--sub-langs", (lang or "zh-Hans,zh,en,en-orig"),
           "-o", tmpl]
    if cookies_browser:
        cmd += ["--cookies-from-browser", cookies_browser]
    if cookies_file:
        cmd += ["--cookies", cookies_file]
    cmd.append(f"https://www.youtube.com/watch?v={vid}")
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=max(timeout * 2, 90))
    except subprocess.TimeoutExpired:
        return "", "yt_dlp_timeout", []
    except Exception as exc:  # noqa: BLE001
        return "", f"yt_dlp:{type(exc).__name__}", []

    tracks = []
    texts = []
    for path in sorted(out_dir.glob("*.vtt")):
        tracks.append(path.name)
        try:
            texts.append(vtt_to_text(path.read_text(encoding="utf-8", errors="replace")))
        except OSError:
            continue
    merged = " ".join(t for t in texts if t)
    if merged:
        return merged, "", tracks
    tail = (proc.stderr or "").strip().splitlines()
    return "", (tail[-1][:160] if tail else "yt_dlp_no_caption_files"), tracks


def via_transcript_api(vid: str, langs: str) -> tuple[str, str]:
    """Return (text, note) using youtube_transcript_api, which rotates innertube clients."""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
    except Exception as exc:  # noqa: BLE001
        return "", f"import:{type(exc).__name__}"

    wanted = [c.strip() for c in (langs or "en,zh-Hans,zh").split(",") if c.strip()]
    try:
        api = YouTubeTranscriptApi()
        fetched = api.fetch(vid, languages=wanted)
        text = " ".join(getattr(s, "text", "") for s in fetched).strip()
        return (text, "" if text else "empty_transcript")
    except Exception as first:  # noqa: BLE001
        # Older signature (module-level get_transcript) as a second attempt.
        try:
            rows = YouTubeTranscriptApi.get_transcript(vid, languages=wanted)
            text = " ".join(str(r.get("text") or "") for r in rows).strip()
            return (text, "" if text else "empty_transcript")
        except Exception:  # noqa: BLE001
            return "", f"{type(first).__name__}: {str(first)[:120]}"


def run(args) -> int:
    out = Path(args.output_dir).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    vid = args.video_id or video_id(args.url)
    attempts: list[dict] = []
    envelope: dict[str, Any] = {
        "ok": False, "schema": SCHEMA, "platform": "youtube", "video_id": vid,
        "retrieved_at": utc_now(), "access_mode": "anonymous", "items": [],
        "rows_returned": 0, "attempts": attempts,
        "limitations": [
            "Reads captions through public Invidious mirrors; an instance may lag or die.",
            "Videos with no caption track at all return NO_CAPTIONS, not an error.",
            "Auto-generated captions are noisy; punctuation is not restored.",
        ],
    }
    if not vid:
        envelope["error"] = {"code": "BAD_INPUT", "hint": "pass --url or --video-id"}
        _emit(envelope, out, 2)
        return 2

    # youtube_transcript_api FIRST: it rotates innertube clients internally and is the only
    # path measured to succeed against YouTube's bot gate on this machine.
    ta_text, ta_note = via_transcript_api(vid, args.lang)
    attempts.append({"backend": "youtube_transcript_api", "note": ta_note or "ok"})
    if ta_text:
        envelope["items"] = [{
            "id": f"youtube-subtitle:{vid}", "kind": "document",
            "title": f"{vid} subtitles", "url": f"https://www.youtube.com/watch?v={vid}",
            "text": ta_text[:200_000],
        }]
        envelope["rows_returned"] = 1
        envelope["ok"] = True
        envelope["stop_reason"] = "OK"
        envelope["backend"] = "youtube_transcript_api"
        _emit(envelope, out, 0)
        return 0

    # yt-dlp next: cookie-aware, but YouTube gates it as a bot without a cookie file.
    dl_text, dl_note, dl_tracks = via_ytdlp(vid, args.lang, args.timeout, out,
                                            getattr(args, "cookies_from_browser", ""),
                                            getattr(args, "cookies_file", ""))
    attempts.append({"backend": "yt-dlp", "note": dl_note or "ok", "tracks": dl_tracks[:6]})
    if dl_text:
        envelope["items"] = [{
            "id": f"youtube-subtitle:{vid}", "kind": "document",
            "title": f"{vid} subtitles", "url": f"https://www.youtube.com/watch?v={vid}",
            "text": dl_text[:200_000],
        }]
        envelope["rows_returned"] = 1
        envelope["ok"] = True
        envelope["stop_reason"] = "OK"
        envelope["backend"] = "yt-dlp"
        envelope["tracks_available"] = dl_tracks[:10]
        _emit(envelope, out, 0)
        return 0

    track_list: list[dict] = []
    used_instance = ""
    for base in (args.instance and [args.instance] or list(INSTANCES)):
        status, body, err = get(f"{base}/api/v1/captions/{vid}", args.timeout, args.proxy)
        attempts.append({"instance": base, "status": status, "error": err})
        if status == 200 and body.strip().startswith(("{", "[")):
            try:
                data = json.loads(body)
            except ValueError:
                continue
            rows = data.get("captions") if isinstance(data, dict) else data
            if isinstance(rows, list) and rows:
                track_list = rows
                used_instance = base
                break

    if not track_list:
        envelope["stop_reason"] = "NO_CAPTIONS_OR_NO_INSTANCE"
        _emit(envelope, out, 2)
        return 2

    # Pick the requested language, else the first track.
    want = (args.lang or "").lower()
    chosen = None
    for row in track_list:
        code = str(row.get("language_code") or "").lower()
        label = str(row.get("label") or "").lower()
        if want and (want in code or want in label):
            chosen = row
            break
    chosen = chosen or track_list[0]

    vtt = ""
    last_err = ""
    for base in (used_instance, *(b for b in INSTANCES if b != used_instance)):
        q = urllib.parse.urlencode({"label": chosen.get("label") or ""})
        status, body, err = get(f"{base}/api/v1/captions/{vid}?{q}", args.timeout, args.proxy)
        if status == 200 and body.strip():
            vtt = body
            break
        last_err = err or f"http_{status}"

    text = vtt_to_text(vtt)
    if text:
        envelope["items"] = [{
            "id": f"youtube-subtitle:{vid}", "kind": "document",
            "title": f"{vid} subtitles ({chosen.get('label')})",
            "url": f"https://www.youtube.com/watch?v={vid}",
            "text": text[:200_000],
            "language_code": chosen.get("language_code"), "label": chosen.get("label"),
        }]
        envelope["rows_returned"] = 1
        envelope["ok"] = True
        envelope["stop_reason"] = "OK"
        envelope["instance"] = used_instance
        envelope["tracks_available"] = [
            {"label": r.get("label"), "language_code": r.get("language_code")}
            for r in track_list[:10]
        ]
    else:
        envelope["stop_reason"] = last_err or "EMPTY_CAPTION_BODY"

    _emit(envelope, out, 0 if envelope["ok"] else 2)
    return 0 if envelope["ok"] else 2


def _emit(envelope: dict, out_dir: Path, code: int) -> None:
    for name in ("result.json", "run-summary.json"):
        try:
            (out_dir / name).write_text(json.dumps(envelope, ensure_ascii=False, indent=1),
                                        encoding="utf-8")
        except OSError:
            pass
    print(json.dumps({k: envelope.get(k) for k in ("schema", "ok", "rows_returned",
                                                   "stop_reason", "video_id")},
                     ensure_ascii=True))
    raise SystemExit(code)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="")
    ap.add_argument("--video-id", default="")
    ap.add_argument("--lang", default="", help="preferred language code or label substring")
    ap.add_argument("--instance", default="", help="force one Invidious base URL")
    ap.add_argument("--cookies-from-browser", default="",
                    help="pass to yt-dlp: chrome/edge/firefox (YouTube gates yt-dlp as a bot)")
    ap.add_argument("--cookies-file", default="", help="Netscape cookie file for yt-dlp")
    ap.add_argument("--proxy", default="")
    ap.add_argument("--timeout", type=float, default=25.0)
    ap.add_argument("--output-dir", required=True)
    return ap


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass
    return run(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
