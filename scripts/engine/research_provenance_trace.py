#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Internet-detective / lost-media provenance toolkit (stdlib-first).

Distilled from the investigative workflow of Bilibili UP 主「黑八即幽默」合集
《互联网大冒险》.  Four repeatable moves that recur in every episode:

  inspect  : 现场固定 —— hash, magic, embedded metadata, encoder tags, GIF frames,
             dominant palette, archive listing, strings.  One artifact, one receipt.
  compare  : 母本比对 —— dHash/aHash + RGB histogram intersection answers
             "这是同一张图的压缩版，还是另一张图？"
  wayback  : 档案考古 —— Internet Archive CDX query (plain URL or prefix crawl),
             timestamp/digest clustering so "何时首次出现、换过几次内容" is evidence.
  add/report: 案卷 —— append evidence cards to JSONL and render a dossier with
             timeline, confidence tiers, refutations and unresolved gaps.
  sources  : 资源地图 —— every platform/site/dataset actually used in the seven
             episodes (verified on-screen): what it was used for and how to get it.

Output is a single JSON envelope (UTF-8) unless a Markdown report is written.
Network access happens only in `wayback`; every other command is local-only.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

VERSION = "1.0.0"
SCHEMA = "provenance-trace-v1"
UA = "DeepResearchLoop-provenance/1.0 (local forensic toolkit)"

CONFIDENCE_TIERS = ("confirmed", "high", "medium", "low", "refuted", "negative")
CARD_KINDS = ("artifact", "archive", "search", "interview", "negative", "hypothesis", "gap", "observation")


# --------------------------------------------------------------------------- utils
def _now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).astimezone().isoformat(timespec="seconds")


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass


def _emit(payload: dict[str, Any]) -> int:
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if payload.get("ok") else 2


# --------------------------------------------------------------------------- hashing
def hash_file(path: str | os.PathLike) -> dict[str, Any]:
    """MD5 + SHA1 + SHA256 in one pass (streamed, bounded by the file itself)."""
    md5, sha1, sha256 = hashlib.md5(), hashlib.sha1(), hashlib.sha256()
    size = 0
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(1 << 20)
            if not chunk:
                break
            size += len(chunk)
            md5.update(chunk)
            sha1.update(chunk)
            sha256.update(chunk)
    return {"size": size, "md5": md5.hexdigest(), "sha1": sha1.hexdigest(), "sha256": sha256.hexdigest()}


# --------------------------------------------------------------------------- magic
_MAGIC_TABLE: list[tuple[bytes, str, str, str]] = [
    (b"\x89PNG\r\n\x1a\n", "png", "image/png", ".png"),
    (b"\xff\xd8\xff", "jpeg", "image/jpeg", ".jpg"),
    (b"GIF87a", "gif", "image/gif", ".gif"),
    (b"GIF89a", "gif", "image/gif", ".gif"),
    (b"\x1f\x8b\x08", "gzip", "application/gzip", ".gz"),
    (b"FLV\x01", "flv", "video/x-flv", ".flv"),
    (b"fLaC", "flac", "audio/flac", ".flac"),
    (b"OggS", "ogg", "audio/ogg", ".ogg"),
    (b"ID3", "mp3", "audio/mpeg", ".mp3"),
    (b"%PDF-", "pdf", "application/pdf", ".pdf"),
    (b"PK\x03\x04", "zip", "application/zip", ".zip"),
    (b"Rar!\x1a\x07", "rar", "application/vnd.rar", ".rar"),
    (b"7z\xbc\xaf\x27\x1c", "7z", "application/x-7z-compressed", ".7z"),
    (b"\x7fELF", "elf", "application/x-elf", ""),
    (b"BM", "bmp", "image/bmp", ".bmp"),
    (b"II*\x00", "tiff", "image/tiff", ".tif"),
    (b"MM\x00*", "tiff", "image/tiff", ".tif"),
    (b"FWS", "swf", "application/x-shockwave-flash", ".swf"),
    (b"CWS", "swf", "application/x-shockwave-flash", ".swf"),
    (b"ZWS", "swf", "application/x-shockwave-flash", ".swz"),
    (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", "ole2", "application/vnd.ms-office", ".doc/.xls/.ppt"),
]


def sniff_magic(head: bytes) -> dict[str, Any]:
    """Identify a container from its first bytes; never trusts the extension."""
    fmt, mime, ext = "unknown", "application/octet-stream", ""
    for sig, f, m, e in _MAGIC_TABLE:
        if head.startswith(sig):
            fmt, mime, ext = f, m, e
            break
    if fmt == "unknown" and len(head) >= 12 and head[4:8] == b"ftyp":
        fmt, mime, ext = "mp4", "video/mp4", ".mp4"
    if fmt == "unknown" and len(head) >= 12 and head[:4] == b"RIFF":
        sub = head[8:12]
        if sub == b"WEBP":
            fmt, mime, ext = "webp", "image/webp", ".webp"
        elif sub == b"WAVE":
            fmt, mime, ext = "wav", "audio/wav", ".wav"
        elif sub == b"AVI ":
            fmt, mime, ext = "avi", "video/x-msvideo", ".avi"
    if fmt == "unknown" and head[:2] == b"MZ":
        fmt, mime, ext = "pe", "application/vnd.microsoft.portable-executable", ".exe/.dll"
    if fmt == "unknown" and len(head) > 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0:
        fmt, mime, ext = "mp3", "audio/mpeg", ".mp3"
    if fmt == "unknown":
        text = head[:512].lstrip().lower()
        if text.startswith((b"<!doctype html", b"<html")):
            fmt, mime, ext = "html", "text/html", ".html"
        elif text.startswith(b"<?xml"):
            fmt, mime, ext = "xml", "application/xml", ".xml"
        elif text.startswith((b"{", b"[")):
            fmt, mime, ext = "json", "application/json", ".json"
    return {"format": fmt, "mime": mime, "extension": ext}


# --------------------------------------------------------------------------- strings
_URL_RE = re.compile(rb"https?://[\x21-\x7e]{4,200}")
_SW_RE = re.compile(
    rb"(?:Lavf|Lavc|libav|LAME|Xing|Info|Adobe|Photoshop|ImageMagick|TiMidity|FFmpeg|ffmpeg|Microsoft|"
    rb"Macintosh|Windows Media|Sony|Canon|Nikon|Apple|GNU|Paint\.NET|GIMP|Snipaste|WeChat)[\x20-\x7e]{0,40}"
)
_EXT_RE = re.compile(rb"[\x20-\x7e]{1,80}\.(?:gif|png|jpg|jpeg|bmp|swf|wav|mp3|ogg|mid|midi|fla|apk|dat|dll|exe|sav|bin|psd|txt|htm|html)\b", re.I)


def extract_signals(data: bytes, max_items: int = 60) -> dict[str, list[str]]:
    """Pull human-meaningful strings out of raw bytes: URLs, software/encoder tags, filenames."""
    out: dict[str, list[str]] = {"urls": [], "software_tags": [], "file_like": []}

    def add(bucket: str, value: bytes) -> None:
        try:
            text = value.decode("utf-8", "replace").strip("\x00 \t\r\n")
        except Exception:  # noqa: BLE001
            return
        if text and text not in out[bucket] and len(out[bucket]) < max_items:
            out[bucket].append(text[:300])

    for m in _URL_RE.finditer(data):
        add("urls", m.group(0))
    for m in _SW_RE.finditer(data):
        add("software_tags", m.group(0))
    for m in _EXT_RE.finditer(data):
        add("file_like", m.group(0))
    return out


# --------------------------------------------------------------------------- images
def _pillow():
    try:
        from PIL import Image  # type: ignore

        return Image
    except Exception:  # noqa: BLE001
        return None


def image_profile(path: str | os.PathLike, max_gif_frames: int = 300) -> dict[str, Any] | None:
    """Dimensions, animation timing, embedded text fields and dominant palette (needs Pillow)."""
    Image = _pillow()
    if Image is None:
        return None
    try:
        with Image.open(path) as im:
            prof: dict[str, Any] = {
                "format": im.format,
                "width": im.width,
                "height": im.height,
                "mode": im.mode,
                "frames": int(getattr(im, "n_frames", 1) or 1),
                "animated": bool(getattr(im, "is_animated", False)),
            }
            info_keys = ("loop", "duration", "transparency", "version", "background", "gamma", "dpi", "interlace")
            info = {k: (im.info.get(k) if not isinstance(im.info.get(k), bytes) else im.info.get(k)[:160].decode("latin-1", "replace")) for k in info_keys if k in im.info}
            prof["info"] = info
            # GIF frame timing: a lost-media clue (what encoder wrote the delays?)
            if prof["frames"] > 1:
                durations: list[int | None] = []
                n = min(prof["frames"], max_gif_frames)
                for idx in range(n):
                    try:
                        im.seek(idx)
                        durations.append(im.info.get("duration"))
                    except EOFError:
                        break
                prof["frame_durations_ms"] = {
                    "sampled": len(durations),
                    "unique": sorted({d for d in durations if d is not None}),
                    "total_sampled_ms": sum(d or 0 for d in durations),
                }
            # EXIF / text chunks
            text_fields: dict[str, str] = {}
            try:
                for k, v in (im.info or {}).items():
                    if isinstance(v, (str, bytes)) and k.lower() in (
                        "comment", "description", "software", "title", "author", "artist", "copyright",
                        "parameters", "source", "warning", "adobe", "xmp", "xml:com.adobe.xmp", "comment\x00",
                    ):
                        text_fields[str(k)] = v.decode("utf-8", "replace")[:500] if isinstance(v, bytes) else str(v)[:500]
            except Exception:  # noqa: BLE001
                pass
            try:
                exif = im.getexif()
                wanted = {
                    270: "ImageDescription", 271: "Make", 272: "Model", 305: "Software", 306: "DateTime",
                    315: "Artist", 316: "HostComputer", 33432: "Copyright", 37510: "UserComment",
                    36867: "DateTimeOriginal", 36868: "DateTimeDigitized",
                }
                for tag, name in wanted.items():
                    if tag in exif:
                        val = exif.get(tag)
                        if isinstance(val, bytes):
                            val = val.decode("utf-8", "replace")
                        text_fields["EXIF:" + name] = str(val)[:500]
                # GIF Application Extension is irrelevant; keep only textual evidence.
            except Exception:  # noqa: BLE001
                pass
            prof["text_fields"] = text_fields
            # Dominant palette (colour forensics for compressed vs master copies)
            try:
                rgb = im.convert("RGB")
                if rgb.width > 1024 or rgb.height > 1024:
                    rgb.thumbnail((1024, 1024))
                small = rgb.resize((64, 64))
                q = small.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
                total = 64 * 64
                entries = []
                for count, idx in sorted(q.getcolors() or [], reverse=True):
                    pal = q.getpalette() or []
                    r, g, b = (pal[idx * 3: idx * 3 + 3] + [0, 0, 0])[:3]
                    entries.append({"hex": "#%02x%02x%02x" % (r, g, b), "pct": round(100.0 * count / total, 2)})
                prof["dominant_palette"] = entries
                prof["_rgb64"] = small
            except Exception:  # noqa: BLE001
                pass
            return prof
    except Exception as exc:  # noqa: BLE001
        return {"error": type(exc).__name__ + ": " + str(exc)[:200]}


def _pixels(im) -> list:
    """Pillow >=12 renamed getdata(); stay compatible with both."""
    fn = getattr(im, "get_flattened_data", None)
    return list(fn()) if callable(fn) else list(im.getdata())


def _bits_to_hex(bits: list[int]) -> str:
    value = 0
    for bit in bits:
        value = (value << 1) | (1 if bit else 0)
    return "%016x" % value


def image_fingerprints(small_rgb, Image) -> dict[str, str]:
    """dHash (gradient) + aHash (mean). Hamming distance <~5 means near-duplicate."""
    g = small_rgb.convert("L")
    w, h = g.size
    # dHash on the original (aspect can matter) at 9x8
    d = _pixels(g.resize((9, 8), Image.Resampling.LANCZOS))
    dbits: list[int] = []
    for y in range(8):
        row = d[y * 9: y * 9 + 9]
        for x in range(8):
            dbits.append(row[x] < row[x + 1])
    a = _pixels(g.resize((8, 8), Image.Resampling.LANCZOS))
    mean = sum(a) / len(a)
    abits = [v >= mean for v in a]
    return {"dhash": _bits_to_hex(dbits), "ahash": _bits_to_hex(abits)}


def _hist64(small_rgb) -> list[float]:
    hist = [0.0] * 64
    px = _pixels(small_rgb)
    for r, g, b in px:
        hist[((r >> 6) << 4) | ((g >> 6) << 2) | (b >> 6)] += 1.0
    total = len(px) or 1
    return [v / total for v in hist]


def compare_images(path_a: str, path_b: str) -> dict[str, Any]:
    Image = _pillow()
    if Image is None:
        return {"ok": False, "error": "Pillow not available; cannot compare images"}
    out: dict[str, Any] = {"ok": True, "a": path_a, "b": path_b}
    byte_identical = hash_file(path_a)["sha256"] == hash_file(path_b)["sha256"]
    out["byte_identical"] = byte_identical
    with Image.open(path_a) as ia, Image.open(path_b) as ib:
        out["a_dimensions"] = [ia.width, ia.height]
        out["b_dimensions"] = [ib.width, ib.height]
        ra = ia.convert("RGB"); rb = ib.convert("RGB")
        if max(ra.size) > 1024:
            ra.thumbnail((1024, 1024))
        if max(rb.size) > 1024:
            rb.thumbnail((1024, 1024))
        fa, fb = image_fingerprints(ra, Image), image_fingerprints(rb, Image)
        out["a_fingerprint"], out["b_fingerprint"] = fa, fb
        dh = (int(fa["dhash"], 16) ^ int(fb["dhash"], 16)).bit_count()
        ah = (int(fa["ahash"], 16) ^ int(fb["ahash"], 16)).bit_count()
        ha, hb = _hist64(ra.resize((64, 64))), _hist64(rb.resize((64, 64)))
        inter = sum(min(x, y) for x, y in zip(ha, hb))
        pa = _pixels(ra.convert("RGB").resize((32, 32), Image.Resampling.BOX))
        pb = _pixels(rb.convert("RGB").resize((32, 32), Image.Resampling.BOX))
        mad = sum(abs(x - y) for p1, p2 in zip(pa, pb) for x, y in zip(p1, p2)) / (len(pa) * 3)
        out["dhash_distance"] = dh
        out["ahash_distance"] = ah
        out["histogram_intersection"] = round(inter, 4)
        out["mean_abs_diff_32x32"] = round(mad, 2)
        if byte_identical:
            verdict = "identical"
        elif dh <= 4 and ah <= 4 and mad <= 6:
            verdict = "near_duplicate"
        elif dh <= 6 or ah <= 6 or mad <= 6:
            verdict = "near_duplicate"
        elif dh <= 12 or mad <= 14 or (inter >= 0.8 and ah <= 14):
            verdict = "related_candidate"
        else:
            verdict = "different"
        out["verdict"] = verdict
        out["caveat"] = "perceptual similarity is a lead, not authorship; confirm with source, metadata and independent records"
    return out


# --------------------------------------------------------------------------- ffprobe / zip
def ffprobe_summary(path: str | os.PathLike) -> dict[str, Any] | None:
    exe = shutil.which("ffprobe")
    if not exe:
        return None
    try:
        proc = subprocess.run(
            [exe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
            capture_output=True, timeout=40,
        )
        raw = proc.stdout.decode("utf-8", "replace")
        if not raw.strip():
            return {"error": "ffprobe returned no output"}
        j = json.loads(raw)
        fmt = j.get("format") or {}
        summary: dict[str, Any] = {
            "format_name": fmt.get("format_name"), "duration": fmt.get("duration"),
            "bit_rate": fmt.get("bit_rate"), "size": fmt.get("size"), "tags": fmt.get("tags") or {},
            "streams": [],
        }
        for s in (j.get("streams") or [])[:12]:
            summary["streams"].append({
                k: s.get(k) for k in ("index", "codec_type", "codec_name", "codec_tag_string", "width", "height",
                                      "sample_rate", "channels", "bit_rate", "duration", "r_frame_rate", "nb_frames")
                if s.get(k) is not None
            } | ({"tags": s.get("tags")} if s.get("tags") else {}))
        return summary
    except Exception as exc:  # noqa: BLE001
        return {"error": type(exc).__name__ + ": " + str(exc)[:160]}


def zip_listing(path: str | os.PathLike, limit: int = 60) -> dict[str, Any] | None:
    try:
        if not zipfile.is_zipfile(path):
            return None
        with zipfile.ZipFile(path) as zf:
            infos = zf.infolist()
            return {
                "entries": len(infos),
                "entries_shown": min(len(infos), limit),
                "sample": [{"name": i.filename, "size": i.file_size, "date": "%04d-%02d-%02d %02d:%02d:%02d" % i.date_time} for i in infos[:limit]],
            }
    except Exception:  # noqa: BLE001
        return None


# --------------------------------------------------------------------------- inspect
def inspect_artifact(path: str | os.PathLike, strings_bytes: int = 4 << 20) -> dict[str, Any]:
    p = Path(path).expanduser().resolve()
    if not p.is_file():
        return {"ok": False, "error": "NOT_A_FILE", "path": str(p)}
    hashes = hash_file(p)
    with open(p, "rb") as fh:
        head = fh.read(65536)
        fh.seek(0)
        data = fh.read(min(strings_bytes, hashes["size"]))
    magic = sniff_magic(head)
    art: dict[str, Any] = {
        "path": str(p), "name": p.name, "extension": p.suffix.lower(),
        "mtime_utc": _dt.datetime.fromtimestamp(p.stat().st_mtime, _dt.timezone.utc).isoformat(timespec="seconds"),
        "mtime_note": "filesystem mtime reflects last write/copy, not creation time",
        "hashes": hashes, "magic": magic,
    }
    warnings: list[str] = []
    img = image_profile(p)
    if img is not None:
        img.pop("_rgb64", None)
        if "error" in img:
            warnings.append("image_profile: " + img["error"])
        art["image"] = img
    probe = ffprobe_summary(p)
    if probe is not None:
        art["media"] = probe
    zl = zip_listing(p)
    if zl is not None:
        art["zip"] = zl
    signals = extract_signals(data)
    art["signals"] = signals
    if len(data) < hashes["size"]:
        warnings.append("strings scanned only first %d of %d bytes" % (len(data), hashes["size"]))
    art["warnings"] = warnings
    return {"ok": True, "schema": SCHEMA, "command": "inspect", "artifact": art}


# --------------------------------------------------------------------------- wayback
def _parse_ts(ts: str) -> str:
    ts = (ts or "").strip()
    if len(ts) >= 14 and ts[:14].isdigit():
        return "%s-%s-%sT%s:%s:%sZ" % (ts[0:4], ts[4:6], ts[6:8], ts[8:10], ts[10:12], ts[12:14])
    return ts


def parse_cdx_json(body: str) -> list[dict[str, str]]:
    """CDX JSON is a list of rows with a header row first."""
    raw = json.loads(body or "[]")
    if not isinstance(raw, list) or not raw:
        return []
    header = [str(x).lower() for x in raw[0]]
    rows = []
    for r in raw[1:]:
        if isinstance(r, list) and len(r) == len(header):
            rows.append(dict(zip(header, [str(x) for x in r])))
    return rows


def summarize_cdx(rows: list[dict[str, str]]) -> dict[str, Any]:
    rows = sorted(rows, key=lambda r: r.get("timestamp", ""))
    if not rows:
        return {"captures": 0, "note": "no captures in this window"}
    status: dict[str, int] = {}
    mimes: dict[str, int] = {}
    clusters: dict[tuple[str, str], dict[str, Any]] = {}
    for r in rows:
        status[r.get("statuscode", "?")] = status.get(r.get("statuscode", "?"), 0) + 1
        mimes[r.get("mimetype", "?")] = mimes.get(r.get("mimetype", "?"), 0) + 1
        key = (r.get("digest", ""), r.get("original", ""))
        c = clusters.get(key)
        if c is None:
            clusters[key] = {
                "digest": (r.get("digest") or "")[:16], "original": r.get("original", ""),
                "first_ts": r.get("timestamp", ""), "last_ts": r.get("timestamp", ""),
                "count": 1, "status": r.get("statuscode", ""), "mimetype": r.get("mimetype", ""),
                "length": r.get("length", ""),
            }
        else:
            c["count"] += 1
            c["last_ts"] = r.get("timestamp", "")
    ordered = sorted(clusters.values(), key=lambda c: c["first_ts"])
    for c in ordered:
        c["first_iso"], c["last_iso"] = _parse_ts(c["first_ts"]), _parse_ts(c["last_ts"])
    return {
        "captures": len(rows),
        "first": _parse_ts(rows[0].get("timestamp", "")),
        "last": _parse_ts(rows[-1].get("timestamp", "")),
        "status_codes": status,
        "mimetypes": mimes,
        "unique_digests": len({r.get("digest", "") for r in rows}),
        "unique_urls": len({r.get("original", "") for r in rows}),
        "digest_clusters": ordered[:120],
        "digest_clusters_total": len(ordered),
    }


def wayback_query(url: str, prefix: bool = False, from_ts: str = "", to_ts: str = "", limit: int = 500,
                  include_all: bool = False, timeout: int = 45) -> dict[str, Any]:
    if not re.match(r"^https?://", url or ""):
        return {"ok": False, "error": "BAD_URL", "hint": "pass an http(s) URL"}
    limit = max(1, min(int(limit), 5000))
    params: dict[str, str] = {
        "url": url, "output": "json", "fl": "timestamp,original,statuscode,mimetype,digest,length",
        "limit": str(limit),
    }
    if prefix:
        params["matchType"] = "prefix"
    if from_ts:
        params["from"] = re.sub(r"[^0-9]", "", from_ts)[:14]
    if to_ts:
        params["to"] = re.sub(r"[^0-9]", "", to_ts)[:14]
    endpoint = "https://web.archive.org/cdx/search/cdx?" + urllib.parse.urlencode(params)
    # CDX is flaky under load: live probes on 2026-12-20 hit HTTP 503 ("Temporarily Offline")
    # and read timeouts on large regex-filtered/domain-wide queries.  Retry transient
    # failures with backoff; callers should narrow the window (from/to) or use an exact URL.
    body = None
    last_error = ""
    attempts = 0
    for attempt in range(3):
        attempts = attempt + 1
        req = urllib.request.Request(endpoint, headers={"User-Agent": UA, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read().decode("utf-8", "replace")
            break
        except urllib.error.HTTPError as exc:
            last_error = "WAYBACK_HTTP_%s" % exc.code
            if exc.code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(2.0 * (attempt + 1))
                continue
            return {"ok": False, "error": last_error, "endpoint": endpoint, "attempts": attempts}
        except Exception as exc:  # noqa: BLE001
            last_error = "WAYBACK_UNREACHABLE"
            last_detail = type(exc).__name__ + ": " + str(exc)[:160]
            if attempt < 2:
                time.sleep(2.0 * (attempt + 1))
                continue
            return {"ok": False, "error": last_error, "detail": last_detail, "endpoint": endpoint, "attempts": attempts}
    if body is None:
        return {"ok": False, "error": last_error or "WAYBACK_UNREACHABLE", "endpoint": endpoint, "attempts": attempts}
    try:
        rows = parse_cdx_json(body)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "WAYBACK_BAD_JSON", "detail": str(exc)[:160], "preview": body[:200]}
    summary = summarize_cdx(rows)
    out: dict[str, Any] = {
        "ok": True, "schema": SCHEMA, "command": "wayback", "query": url, "match": "prefix" if prefix else "exact",
        "window": {"from": from_ts or None, "to": to_ts or None}, "limit": limit,
        "truncated_at_limit": len(rows) >= limit,
        "endpoint": endpoint, "summary": summary, "attempts": attempts,
    }
    if include_all:
        out["captures"] = [{**r, "iso": _parse_ts(r.get("timestamp", ""))} for r in rows]
    else:
        out["captures"] = []
    return out


# --------------------------------------------------------------------------- case ledger
def _load_cards(path: str | os.PathLike) -> list[dict[str, Any]]:
    p = Path(path).expanduser()
    files: list[Path]
    if p.is_dir():
        files = sorted(list(p.glob("*.jsonl")) + list(p.glob("*.json")))
    else:
        files = [p]
    cards: list[dict[str, Any]] = []
    for f in files:
        if not f.is_file():
            continue
        if f.suffix.lower() == ".json":
            try:
                j = json.loads(f.read_text(encoding="utf-8"))
                if isinstance(j, list):
                    cards.extend(x for x in j if isinstance(x, dict))
                elif isinstance(j, dict):
                    cards.append(j)
            except Exception:  # noqa: BLE001
                continue
            continue
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except Exception:  # noqa: BLE001
                continue
            if isinstance(obj, dict):
                cards.append(obj)
    return cards


def add_card(evidence_path: str | os.PathLike, card: dict[str, Any]) -> dict[str, Any]:
    p = Path(evidence_path).expanduser()
    if p.is_dir() or p.suffix.lower() != ".jsonl":
        p = p / "evidence.jsonl" if p.is_dir() else p
    p.parent.mkdir(parents=True, exist_ok=True)
    existing = _load_cards(p) if p.is_file() else []
    claim = (card.get("claim") or "").strip()
    if not claim:
        return {"ok": False, "error": "CLAIM_REQUIRED", "hint": "an evidence card must state a falsifiable claim"}
    ids = {str(c.get("id")) for c in existing if c.get("id")}
    cid = str(card.get("id") or "").strip()
    if not cid:
        n = 1
        while ("E%03d" % n) in ids:
            n += 1
        cid = "E%03d" % n
    elif cid in ids:
        return {"ok": False, "error": "DUPLICATE_ID", "id": cid}
    record = {
        "id": cid, "kind": card.get("kind") or "artifact", "claim": claim,
        "source": card.get("source") or "", "observed_at": card.get("observed_at") or _now_iso(),
        "method": card.get("method") or "", "confidence": card.get("confidence") or "low",
        "supports": card.get("supports") or [], "refutes": card.get("refutes") or [],
        "quote": card.get("quote") or "", "notes": card.get("notes") or "",
    }
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    return {"ok": True, "schema": SCHEMA, "command": "add", "evidence_file": str(p), "card": record, "total_cards": len(existing) + 1}


def _fmt_card_full(c: dict[str, Any]) -> str:
    lines = ["### %s · %s · %s" % (c.get("id", "?"), c.get("kind", "artifact"), c.get("confidence", "?"))]
    lines.append("- **断言**：" + str(c.get("claim", "")))
    if c.get("source"):
        lines.append("- **来源**：" + str(c["source"]))
    if c.get("method"):
        lines.append("- **方法/工具**：" + str(c["method"]))
    if c.get("observed_at"):
        lines.append("- **记录时间**：" + str(c["observed_at"]))
    if c.get("quote"):
        lines.append("- **原文摘录**：" + "> " + str(c["quote"]).replace("\n", " ")[:600])
    if c.get("supports"):
        lines.append("- **支持假说**：" + ", ".join(map(str, c["supports"])))
    if c.get("refutes"):
        lines.append("- **反驳假说**：" + ", ".join(map(str, c["refutes"])))
    if c.get("notes"):
        lines.append("- **备注**：" + str(c["notes"]))
    return "\n".join(lines)


def render_report(cards: list[dict[str, Any]], title: str = "互联网侦探案卷") -> str:
    cards = sorted(cards, key=lambda c: (str(c.get("observed_at") or ""), str(c.get("id") or "")))
    counts: dict[str, int] = {}
    for c in cards:
        k = str(c.get("confidence") or "unverified")
        counts[k] = counts.get(k, 0) + 1
    out: list[str] = ["# 互联网侦探案卷：%s" % title, "", "> 生成时间：%s ｜ 证据卡 %d 张 ｜ 工具：research_provenance_trace.py" % (_now_iso(), len(cards)), ""]
    out += ["## 一、证据统计", "", "| 置信层 | 张数 |", "|---|---|"]
    for tier in CONFIDENCE_TIERS:
        if counts.get(tier):
            out.append("| %s | %d |" % (tier, counts[tier]))
    for tier, n in sorted(counts.items()):
        if tier not in CONFIDENCE_TIERS:
            out.append("| %s | %d |" % (tier, n))
    out += ["", "置信刻度：`confirmed` 一手实物/原文直接证明；`high` ≥2 个相互独立的可靠来源一致；"
            "`medium` 单一可靠来源或强间接证据；`low` 线索/待复核；`refuted` 已被证伪；`negative` 查过但未命中。", ""]

    groups = [
        ("二、已确认与高置信结论", ("confirmed", "high")),
        ("三、线索与待证观察", ("medium", "low", "observation", "unverified")),
        ("四、反证、证伪与负面证据", ("refuted", "negative")),
    ]
    used: set[int] = set()
    for heading, tiers in groups:
        out += ["## " + heading, ""]
        sel = [c for c in cards if (str(c.get("confidence") or "unverified") in tiers or (heading.startswith("三") and str(c.get("kind")) in ("hypothesis", "gap")))]
        if not sel:
            out.append("（暂无）")
            out.append("")
            continue
        for c in sel:
            out.append(_fmt_card_full(c))
            out.append("")
            used.add(id(c))
    rest = [c for c in cards if id(c) not in used]
    if rest:
        out += ["## 五、其他记录", ""]
        for c in rest:
            out.append(_fmt_card_full(c)); out.append("")

    out += ["## 时间线", "", "| 记录时间 | 编号 | 类型 | 置信 | 断言 |", "|---|---|---|---|---|"]
    if not cards:
        out.append("| — | — | — | — | 暂无证据卡 |")
    for c in cards:
        out.append("| %s | %s | %s | %s | %s |" % (
            str(c.get("observed_at") or "")[:19], c.get("id", ""), c.get("kind", ""), c.get("confidence", ""),
            str(c.get("claim", "")).replace("|", "\\|").replace("\n", " ")[:160]))
    out += ["", "## 未解问题与下一步", ""]
    gaps = [c for c in cards if str(c.get("kind")) in ("gap", "hypothesis") and str(c.get("confidence")) not in ("refuted", "confirmed")]
    if gaps:
        for c in gaps:
            out.append("- **%s** %s%s" % (c.get("id", ""), c.get("claim", ""), (" → 下一步：" + str(c.get("notes"))) if c.get("notes") else ""))
    else:
        out.append("- 暂无登记；请把「查过但没找到」也写成 `negative` 卡片，避免下次重复烧预算。")
    out += ["", "---", "判读纪律：单一工具命中只是线索；标签与编码器信息只能证明「由什么软件写出」，不能直接证明「何时创作/谁创作」；"
            "查无结果不等于不存在。每个高置信结论都应能被独立来源或一手实物复现。", ""]
    return "\n".join(out)


# --------------------------------------------------------------------------- resource map
# Verified against on-screen evidence (screen recordings, OCR of burned-in captions and
# site UIs) of all seven episodes, 2026-12-20.  ASR-only names that were wrong are noted.
RESOURCE_MAP: list[dict[str, Any]] = [
    # --- music platforms / encyclopedias / Q&A / communities -------------------------
    {"id": "qq_music", "name": "QQ音乐", "category": "music_platform", "use": "查看歌手页、单曲/专辑、发行信息；百度百科词条引用的参考资料也来自QQ音乐", "access": "公开网页；已实测搜索建议 API：GET https://c.y.qq.com/splcloud/fcgi-bin/smartbox_new.fcg?key=SCARSONG&format=json（Referer https://y.qq.com/）返回 200 与 SCARSONG/flash8；旧 client_search_cp 返回 500 不可靠", "cases": ["SCARSONG"], "caveat": "歌手/歌曲资料可由上传者或编辑写入：'Flash8'其实是闪吧的站名；《Suspense Opening》是2019年改名重传"},
    {"id": "netease_music", "name": "网易云音乐", "category": "music_platform", "use": "查同一首歌的歌手主页/词条是否存在（视频里对比QQ音乐）", "access": "公开网页/App；已实测 GET https://music.163.com/api/search/get/web?s=SCARSONG&type=1&limit=10（Referer music.163.com）返回 200；评论区亦可翻", "cases": ["SCARSONG", "三大禁曲"], "caveat": "没有歌手主页≠没有来源，只说明平台元数据缺失"},
    {"id": "baike", "name": "百度百科", "category": "encyclopedia_qa", "use": "查词条目录、专辑/人物/影视条目与参考资料；错误信息常最早堆在这里", "access": "直连数据中心 403；用 AWR get（generic_article 路线实测返回《世界三大禁曲》23,233 字）或 r.jinaai.cn 读有效词条（《世界三大禁曲》27KB、崔成国 70KB）。已删/改名词条（如 Suspense opening/20263962）reader 会 404，但 AWR get 实测能取到 2022-01-24 的 Wayback 快照（《Suspense opening_百度百科》）；也可用搜索快照/视频截图", "cases": ["SCARSONG", "三大禁曲"], "caveat": "可被改名重传者、营销号、AI批量词条污染：虚构专辑《敖家梦魇》、2016年'马克凯文/何亚东'、不存在的网剧都被写成词条；引用源存在也不等于内容真实"},
    {"id": "baidu_zhidao", "name": "百度知道", "category": "encyclopedia_qa", "use": "找最早提问/回答、网友求助帖：2007年'三大禁曲'帖、2012-06-21找黑人表情、2014-04-04求3D鬼打墙世界卡、2016-04-16台词回答", "access": "直连搜索页返回空/防爬（实测 0B）；改用 AWR get 抓具体问题页：实测 https://zhidao.baidu.com/question/475446301.html → ok=true，article 3,769 字（标题《一张搞笑的3个学生盯着电脑看表情夸张的图片_百度知道》）；或 r.jinaai.cn / 搜索引擎快照（DRL websearch 可用）；记住提问/回答日期与答主（如 Fireflylalala 2016-04-16）", "cases": ["三大禁曲", "熊猫头", "3D鬼打墙"], "caveat": "2007年的'三巨头'帖本身已是二手转抄，且被后来者不断'售后加戏'；回答是网友创作不是权威"},
    {"id": "tieba", "name": "百度贴吧", "category": "forum_community", "use": "找最早帖、老吧友回忆、置顶科普、吧友ID（2011-05-03三男生帖；暗黑破坏神吧刚子/毕须博须A；魔兽世界吧/李毅吧传播金馆长）", "access": "直连 tieba.baidu.com 403；AWR get 实测可取到贴吧页面：暗黑破坏神吧 6,597 字；老帖 https://tieba.baidu.com/p/1066922189 → ok=true，root_comment 50 条；再用 DRL websearch 找具体帖；UP 另用自写脚本回捞老吧友旧帖（半个月 200+ 帖，需限速）", "cases": ["三男生表情包", "熊猫头", "木屋女鬼"], "caveat": "帖可删可沉；吧友记忆会错（如'2009年钢子梗'被2010年广告首播证伪）；评论区是线索不是证据"},
    {"id": "douban", "name": "豆瓣", "category": "forum_community", "use": "2008-03-01豆友乐评小诗被拿来指认《夜之记忆》；吴虹飞长文疑似豆瓣/博客发帖", "access": "站内搜索/网页搜索留档", "cases": ["三大禁曲"], "caveat": "乐评是二次联想，不是作品出处"},
    {"id": "weibo", "name": "微博", "category": "forum_community", "use": "当事人现身（被传'诅咒失踪'的陈珂后来在微博冒泡：'我这不还活着呢吗'）；原作者辟谣", "access": "s.weibo.com 返回 200 但搜索页通常要登录/内容为空（实测缺关键词）；优先搜索引擎快照或原帖截图", "cases": ["三大禁曲"], "caveat": "核账号身份与时间；截图留存"},
    {"id": "xiaohongshu", "name": "小红书", "category": "forum_community", "use": "2023年宠物博主把自家猫P到各种野生动物身上→熊喵喵/刺喵等素材源头", "access": "站内搜索/以图搜图；r.jinaai.cn 打开小红书搜索结果页实测返回 200（“熊喵喵 - 小红书搜索” 7.7KB），但内容仍受限于登录/展示", "cases": ["熊猫头"], "caveat": "2025–26被豆包、即梦等AI工具二次放大后才爆火"},
    {"id": "bilibili", "name": "哔哩哔哩（B站）", "category": "forum_community", "use": "UP主视频本体、章节、字幕、评论区高赞与UP回复、观众私信；早期二次创作（妄想症系列用'忏悔曲'英文名）", "access": "公开视频页/评论API（本skill用awr get）；私信需观众自愿提供并截图", "cases": ["全部", "木屋女鬼后记"], "caveat": "评论区神论与神线索并存；私信线索要标来源与时间"},
    {"id": "youtube", "name": "YouTube", "category": "video_platform", "use": "2010-05-18上传的熊猫奶酪广告原片《Never Say No to Panda》", "access": "公开网页/视频；实测 `yt-dlp --skip-download --flat-playlist --print \"%(id)s | %(title)s | %(channel)s\" \"ytsearch3:Never Say No to Panda Arab Dairy\"` 返回 3 条结果", "cases": ["熊猫头"], "caveat": "核对上传日、电视首播日、获奖日和全球爆红日不是同一天"},
    {"id": "douyin_tencent", "name": "抖音 / 腾讯视频", "category": "video_platform", "use": "仅作为传说扩散的观察样本：'吓死8000个日本人''贴吧最恐怖一张图'的转述", "access": "搜索页结果截图", "cases": ["木屋女鬼"], "caveat": "转述不是证据，只能说明传说在2026年仍在流传"},
    {"id": "mtime_1905", "name": "时光网Mtime / 1905电影网", "category": "encyclopedia_qa", "use": "百度百科词条的参考资料源（何亚东/Mark T. Kevin词条引用）", "access": "词条参考资料链接", "cases": ["SCARSONG"], "caveat": "被引用≠真实；要和原始数据库/平台交叉核"},
    # --- archives / old internet ------------------------------------------------------
    {"id": "wayback", "name": "Internet Archive Wayback Machine", "category": "archive", "use": "旧网页快照：Flash8分类页/下载页(2005)、4399页(2013-12-31抓取)、Kongregate的The Maze页与评论页(2013-07-15)、Egloos原帖(2023-06-15)、公园旧官网废页、海外MIDI老站", "access": "网页版直接按URL/日期查；存档原文用 web.archive.org/web/<timestamp>id_/<原URL>（可 view-source）；批量用 CDX API。2026-12-20 实测：4399/Kongregate/Egloos 快照与 CDX 小查询 200；大范围/带正则 filter 的 CDX 会 503 或超时，detective wayback 已加重试退避；Flash8 条目页 www7.flash8.net/fx/2/43942.shtml 当前 CDX 空、availability 空，改走 DiscMaster", "cases": ["SCARSONG", "三男生表情包", "3D鬼打墙", "木屋女鬼", "广告小曲"], "caveat": "存档有遗漏：MOP网页>95%配图已404；别把'没存档'当成'没发生'"},
    {"id": "archive_org", "name": "Internet Archive 数字馆藏（archive.org items）", "category": "archive", "use": "老光盘/老软件/老音源/ISO：Celebration Sounds（ISO约484MB，Item added 2023-04-19，RetroCDROMISO，Scanner IA Python library 3.3.0）；400多套老式SF2音源；Archive ISOs与MIDI存档", "access": "metadata API：GET https://archive.org/metadata/CelebrationSounds 实测 200（13 个文件；ISO 475,590,656 B，MD5 8fecca263b25c0200308fd9f9c82f1de；date 1998；collection cdromsoftware/cd-roms/vintagesoftware）；details 页/advancedsearch 也可用；再 Download Options 取 ISO IMAGE", "cases": ["SCARSONG", "广告小曲"], "caveat": "Addeddate是上传日，不等于1998发行年；看Item/Topics/Publisher元数据还要以光盘内文件、版权页为准"},
    {"id": "discmaster", "name": "DiscMaster（复古光盘/软盘镜像文件检索）", "category": "retro_database", "use": "按文件名、精确大小、时长在复古ISO里搜：'Celebration Sounds'光盘、Scary Song/5281KB指纹、Archive ISOs里的MIDI", "access": "网页搜索 GET https://discmaster.textfiles.com/search?q=Celebration+Sounds 实测 200；命中 /browse/27595/Celebration%20Sounds.iso，逐级 /pc → /pc/sounds/aiff → /pc/sounds/aiff/hallowen 实测 200，列出 scarsong.aif（2m2s、5.2 MiB、1998-05-07）等 25 个 AIFF；也列出 1998-05-05 readme.txt 与 demos/program 目录", "cases": ["SCARSONG", "广告小曲"], "caveat": "索引的是别人上传的镜像；光盘内文件创建时间+内部文本表+版权页才是硬证据"},
    {"id": "flash8", "name": "闪吧 Flash8.net", "category": "retro_database", "use": "2005年前后中文Flash素材站音效库：'片头音乐类-恐怖惊险'子类，编号43927–43942一批16个文件，SCARSONG页显示MP3下载2876Kb、电信/网通镜像、时长2:02", "access": "站点已改版/下架；视频地址栏为 http://www7.flash8.net/fx/2/43942.shtml（Wayback 工具栏显示 2007 年 4 次抓取），但 2026-12-20 CDX/availability 查询为空、/web/20070425/ 返回 404 → 不能只靠这条旧链。可复现实的替代：DiscMaster 搜索 Celebration Sounds → .../pc/sounds/aiff/hallowen，或 Internet Archive item CelebrationSounds（ISO）", "cases": ["SCARSONG"], "caveat": "'Flash8'被音乐平台当成歌手名；素材站是搬运者，不是作曲者；文件名被8.3规则截断"},
    {"id": "egloos", "name": "Egloos（이글루스，韩国第一代博客）", "category": "archive", "use": "原帖 madmonkey.egloos.com/604459，2004-07-01 23:10，含原图与上传记录（文字先发、图12分钟后补）", "access": "平台 2023-06-16 关停清空；实测 CDX（url=madmonkey.egloos.com/604459）返回 1 条，https://web.archive.org/web/20230615id_/http://madmonkey.egloos.com/604459 返回 200/29,882 B 原帖（含 604459）", "cases": ["木屋女鬼"], "caveat": "抢救性存档；博主ID MadMonkey；别把帖主的鬼故事当真实经历"},
    {"id": "kongregate", "name": "Kongregate", "category": "archive", "use": "The Maze 全球首发页（games/doopop/the-maze，Presented by Doopop）与2013-07评论区（raffidebest5 2013-07-11 'I think the fool is you and the world is the labyrinth.'）", "access": "Wayback快照+view-source：实测 https://web.archive.org/web/20130715045654id_/http://www.kongregate.com/games/doopop/the-maze/comments/ 返回 200/232,287 B，读到 raffidebest5 的 2013-07-11 评论 ; 首页 https://web.archive.org/web/20130715000000id_/http://www.kongregate.com/games/doopop/the-maze 200/141,332 B（Doopop/The Maze）", "cases": ["3D鬼打墙"], "caveat": "评论是灵感源头，不是代码事实；真正的证明来自解包/源码"},
    {"id": "4399", "name": "4399小游戏", "category": "archive", "use": "游戏页 www.4399.com/flash/119884.htm（2013-07-15上架，大小9983K，英文名The Maze）；服务器路径保留2013-07-13编辑工作稿/路径中的20130715目录", "access": "页面已下线→Wayback快照（web/20131231173435id_/http://www.4399.com/flash/119884.htm）；服务器资产比对", "cases": ["3D鬼打墙"], "caveat": "4399版与海外原版字节数/哈希一致→未被修改；不要只信编辑写的宣传语；实测 Wayback https://web.archive.org/web/20131231173435id_/http://www.4399.com/flash/119884.htm 返回 200/25,852 B（标题 3D鬼打墙、日期 2013-07-15、大小 9983K、英文名 The Maze）"},
    {"id": "mop", "name": "猫扑MOP / 里屋论坛", "category": "forum_community", "use": "老贴吧/论坛回忆源头（2006年猫扑见过）；里屋Wiki记录2014年全部历史数据丢失；MOP 2021年停止发帖", "access": "Wayback（MOP网页>95%配图404）、里屋Wiki页面本身、老用户硬盘收藏", "cases": ["三男生表情包"], "caveat": "里屋服务器消失原因有欠费/ISP倒闭/老旧宕机等多种说法，客观结果是2014年前数据全丢；'服务器没了'≠没存在过"},
    {"id": "bahamut", "name": "巴哈姆特（台湾电玩社区）", "category": "forum_community", "use": "2012-08-20 文章/回文里出现“宿舍三男惊讶图片”（320×240、23578 字节母本；同秒四张恶搞图带大陆论坛水印）；Lost Media CN Wiki 给的链接是 https://forum.gamer.com.tw/G2.php?bsn=12259&sn=4306", "access": "直连 forum.gamer.com.tw TLS UNEXPECTED_EOF、http 被断连、Wayback availability 空；实测 r.jinaai.cn 可读单帖，但必须把内层参数 &sn=4306 的 & 编码成 %26：GET https://r.jinaai.cn/https://forum.gamer.com.tw/G2.php?bsn=12259%26sn=4306 → 200/5,936B，Title「【心得】我...我只是想證明一轉也能打贏二轉。」Published Time 2012-08-20T11:57:01+08:00；www.gamer.com.tw 首页经 Jina 仍是 Cloudflare CAPTCHA", "cases": ["三男生表情包"], "caveat": "论坛帖子文本未必包含“三人惊讶”字样，图片本身要另行下载/比对；直接网站 TLS 不通，需 Jina 正确编码或人工浏览器/代理；论坛图床保真让母本多活十几年；水印提示图包混收两岸论坛"},
    {"id": "old_video_sites", "name": "老视频站：优酷旧版播单/土豆/酷六/六间房", "category": "archive", "use": "优酷旧版播单（2008年创建'看完两女一杯以后的反应'等）恢复127支远古宿舍自拍；土豆/酷六/六间房已清空", "access": "旧版播单页/转码存档；站内搜索。2026-12-20 实测：so.youku.com/search_video/q_… 只返回 1,901B JS 跳转壳；www.youku.com 200/236,246B；但搜索引擎找到的优酷播单 https://list.youku.com/albumlist/show/id_5009756.html 返回 200/24,485B，页面确有《2 girls 1 cup (两女一杯）观后反应2》（v.youku.com/v_show/id_XNDYyODAwODg=.html）等反应视频——这是可读的同类播单，不是视频里 2008 年创建的 127 支原播单（原播单 ID 本轮没定位到）。另实测旧优酷开放 API demo：GET https://openapi.youku.com/v2/searches/video/by_keyword.json?client_id=eab6c5f589febec2&keyword=scary → HTTP 200 但 {\"error\":{\"code\":1005,\"type\":\"SystemException\",\"description\":\"Client id invalid\"}}；公开示例 client_id 已失效，正式云 API（cloud.youku.com/docs?id=150 等）要自己申请应用 Key。另：Douban 讨论提到的 list.youku.com/albumlist/show/id_51438644.html 实测 200/25,491B，标题是《人虫小人物》，与两女一杯无关；360doc.cn/article/1732153_109371889.html 是搜索到的反应视频合集页但 requests SSL 连接失败，未取正文。另搜索 youku mobile/search API：出现 aisa.one `/apis/v1/youku/search-video-v1`、Apify Youku scraper、聚合数据 gpt.juhe.cn、okdata `api.okdata.online/v1/youku/videos/search` 等第三方付费/需key接口（价格示例 $0.029/次、约30条/页），未申请 key/未调用；官方云 API cloud.youku.com 仍要自申请 client_id。无凭证实测：GET https://api.aisa.one/apis/v1/youku/search-video-v1?keyword=两女一杯 → 401/171B JSON code=missing_api_key（要 Authorization: Bearer <AISA_API_KEY> 或 x-api-key）；GET https://api.okdata.online/v1/youku/videos/search?query=两女一杯 → 401/804B JSON code=unauthorized, charged=false（要 Authorization Bearer OKDATA_API_KEY；新账号有试用额度但需注册）", "cases": ["三男生表情包"], "caveat": "找到同类宿舍/反应视频但都不是这三人→负面证据入账；优酷搜索页需 JS，靠搜索引擎找播单；原 127 支播单仍未复现；旧 openapi demo client_id eab6c5f589febec2 返回 1005 Client id invalid，旧 API 不能直接当免费搜索用；id_51438644 经核实不是本线播放列表，别混入；360doc SSL 失败未验证；第三方 Youku 搜索 API 均需注册/付费 key，未实测；不能当成免费直连"},
    {"id": "old_imagehosts", "name": "韩国早期图床/社区（听写：SayClub、Yahoo Korea等）", "category": "archive", "use": "2003–04年韩国网民传图的几个最大站点，后来倒闭/清空，导致文件指纹公网扫描0命中", "access": "已不可达→只能依赖转存到Egloos的母本", "cases": ["木屋女鬼"], "caveat": "原站名ASR听写不确定；结论是路径已灭绝"},
    {"id": "hk_forums", "name": "高登讨论区 / hkfreezone.com / bbs.kyohk.net", "category": "forum_community", "use": "张学友脸2007年在高登小范围流传；木屋图在2008-02的香港论坛上传记录（.gif 640×480、476.5KB、thread/viewthread日期）", "access": "网页搜索/搜图结果 + Wayback。2026-12-20 实测：`archive.org/wayback/available?url=hkfreezone.com/thread-908155-1-1.html` 有 2008-10-11 快照；CDX 有 2007-11-30 等多次抓取；`https://web.archive.org/web/20071130175829id_/http://www.hkfreezone.com/thread-908155-1-1.html` → 200/33,208B，标题「1分中搵到美女,強人! - 趣味圖庫 - 寫意論壇」，正文含 `http://www.fcee.cn/bbs/attachments/month_0707/20070717_2c2a457103d789681491VE1zyb9Q47Lw.gif`（与视频 OCR 文件名一致）；2008-10-11 快照 13,934B 已无该图。bbs.kyohk.net 的 Wayback CDX 本次 503；改走 Common Crawl：`index.commoncrawl.org/CC-MAIN-2008-2009-index?url=bbs.kyohk.net/archiver*&output=json&filter=status:200` 曾返回 200 行；`data.commoncrawl.org/` 对应 WARC Range 请求（offset/length）取 gzip 记录，`archiver/` 首页 decode 43,286B；再枚举 `archiver/tid*` 得到 49 个有效 thread 页（首 tid-10032，末 tid-226729），逐页下载并搜索 `20071118/b57363/三男/驚訝` 均 0 命中；大批分页查询多次 504，未穷尽，因此目标帖仍未定位", "cases": ["熊猫头", "木屋女鬼"], "caveat": "搜索结果里的文件名/尺寸/日期可当旁证；原帖/附件可能失效，Wayback 抓取日期不同内容不同（要选有图那版）；图片外链已迁到 fcee.cn，不等于原上传者"},
    {"id": "korea_registry", "name": "韩国国家遗产厅（文化财厅）名录", "category": "geo_registry", "use": "列出南部'竹林+茅草屋'古村（康津永郎生家、宝城江谷村等）逐一在Google Maps比对", "access": "官方名录网页+地图", "cases": ["木屋女鬼"], "caveat": "只覆盖列入保护的古村；未列入的老屋不在册→名录查不到≠不存在"},
    {"id": "park_old_site_news", "name": "公园旧官网废页 / 韩国报纸旧报库 / KBS剧集资料 / 韩国旅游博客新闻", "category": "archive", "use": "1998年拍摄现场照（屋顶蓝头影视灯、围观村民）；2003-10-23旅行作家李惠淑（听写）同屋照片与报道原话；KBS《传说故乡》1998-07-21《竹鬼》；公园=담양군 금성면 대나무골 테마공원（潭阳郡金城面竹谷主题公园）——OhmyNews 文 A0002004847 说《전설의 고향》‘죽귀’在此拍摄、竹林中至今留有当时作布景的废屋；Farmstay 介绍也称30年竹林是 KBS-TV 전설의 고향 ‘죽귀’ 外景地", "access": "Wayback旧官网废页、报纸数字档案/旧报库、剧集资料。已实测：釜山日报 1998-07-21 报道 https://www.busan.com/view/busan/view.php?code=19980721000944 200/195,733B；OhmyNews https://m.ohmynews.com/NWS_Web/Mobile/at_pg.aspx?CNTN_CD=A0002004847 200/126,223B（죽귀/대밭/흉가 命中）；Farmstay https://www.farmstay.co.kr/index.php/village/A40780/places/2351 200/287,760B（죽귀/대나무/전설 命中）；sweetit.co.kr/11037707 只返回2.5KB JS 壳无内容；每日新闻 2007-04-04「30년간 가꿨더니 손님맞을 만큼 우거져」대나무골 신복진 씨 https://www.imaeil.com/page/view/2007040407162961237 200/102,393B，description 明确「대나무골 테마공원은 드라마 '전설의 고향-죽귀' … 등을 촬영한 곳이다」；일요신문 https://www.ilyo.co.kr/?ac=article_view&entry_id=28777 → 200/79,662B，作者 이혜숙 여행작가，正文「<청풍명월> <전설의 고향(죽귀)> <여름향기> <흑수선> 등 많은 영화와 드라마가 여기서 촬영되었다」，meta article:published_time=2003-11-23T00:20:03+09:00（不是听写的 10-23）；ko.wikipedia API action=parse page=전설의 고향 - 1998년 prop=wikitext → 200，제6화 죽귀(竹晷) 방영일 1998년 7월 21일、극본 김성중、연출 강일수、줄거리 在大竹林中冤死的 연이 小姐", "cases": ["木屋女鬼"], "caveat": "报纸照片比游客快门晚/早的天数可精确计算（此处为早19天）；报道文字是文艺描述，需与物证区分；旅游页为二手介绍，公园名/地址以当地地图为准；sweetit 被 JS 壳挡住。老官网 `www.bamboopark.co.kr` 现已不可达（http 超时/https SSL 失败），但 Wayback availability 有 2012-04-23 快照，CDX 最早 2002-09-26，`web/20020926021207id_/http://www.bamboopark.co.kr/` → 200/7,473B，title『대나무골 테마공원』并提到 2002-04 YTN《여행 스케치》在此拍摄；2012-04-23 快照仅 394B frameset；潭阳郡官网旅游页 www2.damyang.go.kr 200（列地址 담양군 금성면 비내동길 148、홈페이지 http://www.bamboopark.co.kr）"},
    {"id": "google_maps", "name": "Google Maps / 图寻（GeoGuessr类）", "category": "geo_registry", "use": "图寻玩法；锁坐标35.33631,127.04806（35°20'10.7\"N 127°02'53.0\"E，Plus Code 82PX+G6F，潭阳郡Bongseo-ri一带）；街景/游客照/周边地图", "access": "Google Maps 网页/App 搜坐标：https://www.google.com/maps/search/35.33631,127.04806 实测 200；或 Plus Code 82PX+G6F；图寻社区经验（致谢'不听摇滚的kiki'）；OSM Nominatim reverse 也返回 200 可作交叉校验", "cases": ["木屋女鬼"], "caveat": "2001年相机无GPS→坐标靠逻辑推断后再地图验证；地图照片会更新、地点可能整修"},
    {"id": "korean_blog_news", "name": "韩国本地博客与新闻图库", "category": "search_engine", "use": "放弃失效的整图反搜→按'大竹林+折角型草屋'结构特征搜到2017年游客照（新茅草顶+黑石矮墙），对比左翼厨房/折角/主屋", "access": "搜索引擎+本地博客/新闻图库关键词搜图", "cases": ["木屋女鬼"], "caveat": "屋顶翻新会改变颜色轮廓，使传统以图搜图失效"},
    # --- code hosts / datasets / audio recognition ------------------------------------
    {"id": "github", "name": "GitHub", "category": "code_dataset", "use": "FFmpeg/FFmpeg提交历史（commit bc35df2，Matthew Heaney，2013-06-25，docs/APIchanges记录lavf 55.10.100）；MIDI仓库批量扫描：ComMU-code(pozalabs/)、lucasnfe/adl-piano-midi、shiehn/chord-melody-dataset、MIDI Repos Batch1+2", "access": "网页看repo/commit历史/README；git clone或下载zip；代码搜索。实测 GET https://api.github.com/repos/FFmpeg/FFmpeg/commits/bc35df2 返回 200 且含 lavf/55.10.100/2013；repos/lucasnfe/adl-piano-midi、repos/pozalabs/ComMU-code、repos/shiehn/chord-melody-dataset 均 200（注意 ComMU 正确 owner 是 pozalabs，没有尾连字符）", "cases": ["SCARSONG", "广告小曲"], "caveat": "commit日期是版本活跃窗；数据集数量（14,625 / 50,785等）要自己跑脚本统计"},
    {"id": "ffmpeg_org", "name": "FFmpeg官网 / libavformat版本记录", "category": "code_dataset", "use": "查Lavf/Lavc版本号对应的提交与日期窗；确认Lavf55.10.100只活在2013-06-24~25约28小时", "access": "官网下载/文档+GitHub commits", "cases": ["广告小曲"], "caveat": "只证明'由哪个版本编码'，不能严格证明'创作时间'"},
    {"id": "huggingface", "name": "Hugging Face Datasets", "category": "code_dataset", "use": "公开MIDI数据集：asigalov61/Pub-Piano-MIDI-Dataset（97.2MB，CC-BY-NC-SA 4.0）；MidiCaps（428MB全量扫描168,385 tracks）；ComMU数据集", "access": "网页 dataset card→Files/Download；或 API/脚本批量下载。实测 https://huggingface.co/datasets/asigalov61/Pub-Piano-MIDI-Dataset 返回 200（Pub-Piano/Piano 关键词命中）；MidiCaps 待同样核验", "cases": ["广告小曲"], "caveat": "下载体积大、许可各异；0命中需写下扫描口径与阈值（hits>=0.80:0）"},
    {"id": "soundfonts", "name": "老式音源库（SF2/SF3等，Internet Archive 400+套）", "category": "audio_library", "use": "把还原音频的谐波/频谱与400多套老音源比对，锁定EAWpats.sf2的acpiano（Eric A. Welsh制作；RMSE 1.24dB，r=0.9798）；发现2002年更新把第7采样区音域上提半音", "access": "Internet Archive搜soundfont/sf2收藏批量下载；解包APK内置SF2", "cases": ["广告小曲"], "caveat": "音色库匹配只说明'用了这个音源'，不等于证明作者；同音源可被无数人使用"},
    {"id": "acoustid", "name": "AcoustID + Chromaprint fpcalc", "category": "audio_id_api", "use": "开源音频指纹识别服务：页脚/API文档，注册应用申请API key；用fpcalc.exe提取指纹，API v2 lookup返回status ok、results空", "access": "① 下载 fpcalc：GitHub API `repos/acoustid/chromaprint/releases/latest` 实测 200，release v1.6.2 的 `chromaprint-fpcalc-1.6.2-windows-x86_64.zip`(1,817,825B) 可下；解压运行 `fpcalc.exe -json audio.mp3` 实测 ok（当前 CDN 音频 duration 17.00s，返回 fingerprint）。② 识别 API：`https://acoustid.org/` 注册应用申请 key（免费/非商业）；实测无 key 调 `api.acoustid.org/v2/lookup?duration=17&fingerprint=...` 返回 HTTP 400，错误 code 2：missing required parameter client → 真正 lookup 必须带 client key", "cases": ["广告小曲"], "caveat": "本地指纹与 lookup 均实测通：acoustid.org/webservice 页面给出的官方试用 client key `FvN0FgjKhAc`（仅试用、短期有效，正式应用须自己注册）带 fpcalc 指纹 duration=17 调 API v2 lookup → HTTP 200（status=ok、results=[]；当前音频库无收录）；正式 key 仍需注册；数据库未收录→无结果"},
    {"id": "audiotag", "name": "AudioTag.info", "category": "audio_id_api", "use": "上传audio_material.mp3→人机验证→识别18秒区间→No results found", "access": "网页上传，需人机验证（未实际上传）；替代方案实测：AudD Music Recognition API `POST https://api.audd.io/`（multipart file 或 url，api_token=test 每天 10 次/无卡）→ 用其示例 URL 返回 status=success（Tears For Fears - Everybody Wants To Rule The World，timecode 00:57）；用当前 CDN 的 audio_material.mp3 及裁剪 10s WAV 上传则 200 但 status=error、code 300（creating audio fingerprint failed）；官方 AudioTag API v1.0 文档：POST https://audiotag.info/api （无尾斜杠）action=identify + 文件 + apikey；注册 https://user.audiotag.info 后到 API keys 取 active key（免费 API 每月约3小时音频）。实测无 key POST → 200 JSON success=false、error=api key invalid or empty；带尾斜杠 /api/ → 404 空体", "cases": ["广告小曲"], "caveat": "上传到第三方服务前注意样本敏感性；无结果≠不存在；AudD test token 已实测可用，但对当前广告音频未能建档/识别；AudioTag 人机验证仍未过；AudioTag API 需要注册所得 active key（本轮无账号，未取得）；不能把无 key 的 200 success=false 当识别成功；替代 ShazamIO 已通"},
    {"id": "shazamio", "name": "ShazamIO（Shazam 音频识别 Python 客户端，无账号替代 AudioTag）", "category": "audio_id_api", "use": "AudioTag 网页上传要人机验证时的可用替代：直接识别 MP3/WAV，返回 matches 与 track 元数据；当前广告音频无匹配，但正控能识别已知歌曲", "access": "独立 Python 3.12 venv `bili-detective/repro/venv_shazam`：`pip install shazamio`；`from shazamio import Shazam`，`await Shazam().recognize(path)`。实测 audio_material_current.mp3 → matches=[]；audd_example.mp3 → matches=7、track.title=Everybody Wants To Rule The World (Alternative Single Version)、subtitle=Tears for Fears；识别结束 `await sh.close()` 避免 aiohttp Unclosed client 警告", "cases": ["广告小曲"], "caveat": "venv 是本工作区 fixture 依赖；matches=[] 只说明 Shazam 库无匹配，当前广告音频无结果；Shazam 替代路线（上传→识别）本身已通；不是 AudioTag 本身"},
    {"id": "midishow", "name": "MidiShow（及公开MIDI曲库）", "category": "audio_id_api", "use": "按旋律/音色搜MIDI，作为MIDI曲库扫描的一部分（无命中）", "access": "直连 https://www.midishow.com/ 与 /search/result?q=scary 实测 403；r.jinaai.cn 返回 Cloudflare CAPTCHA；**CloakBrowser 实测通过**：`python scripts/runtime/research_cloakbrowser.py --url https://www.midishow.com/search/result?q=scary --output-dir DIR --wait-ms 30000 --timeout 150` → 30s 后 title「# scary 搜索结果 :: MidiShow」、text_chars 4,245、html_len 890,684（root 页也成功：title「MidiShow - 领先的MIDI音乐交流与下载网站」3,542 字）；wait-ms 10000 时仍「请稍候…」65 字 → 必须等足约 30 秒。Scrapling fast/stealth+solve 未过；DRL websearch 也能返回具体页摘要", "cases": ["广告小曲"], "caveat": "公开MIDI库覆盖有限；16万首0命中只说明公开曲库没有；CloakBrowser 等待短会读成挑战页 → 必须检查 title/text_chars 是否为真内容；Scrapling fast→Just a moment 16 字；stealth+solve→仍“请稍候…安全验证”296–308 字，不能把 status=ok 当通过"},
    # --- ad SDK / APK / local forensic scripts ----------------------------------------
    {"id": "pangle", "name": "Pangle / 字节跳动穿山甲广告平台", "category": "ad_sdk_apk", "use": "官网（Pangle - Ad Network of TikTok for Business）+ 渲染器JS renderer_v1.js (ad-pattern v1)/fallback.js/row_index.js 的getMockDefaultMaterial()：缺背景音乐时读固定CDN地址；audio_material.mp3（size 289,965；Last-Modified 2022-08-08 11:33:55 GMT；ETag；x-kfc-cachekey指向ad-pattern/static/audio_material.mp3）", "access": "官网 https://www.pangleglobal.com/ 实测 200（pangle.io SSL 失败，避免）；APK/SDK/网页资源里找 renderer JS；`curl -sI` HEAD 实测 CDN URL 200。2026-12-20 当前头：Content-Length 272,970、Last-Modified Fri, 18 Dec 2026 09:56:39 GMT、ETag \"0fcea3ff01ef9760c6434c6616766d1d\"、content-type audio/mpeg", "cases": ["广告小曲"], "caveat": "CDN 可变：视频录制时的 2022-08-08 11:33:55 GMT / 289,965 B 已不是当前值（文件 2 天前刚改，ETag 变了）→ 复现旧音频要取旧 APK/SDK 或存档，不可把当次 HEAD 当永久指纹；内网元数据外部拿不到"},
    {"id": "apk_apps", "name": "10款主流编曲App的APK安装包", "category": "ad_sdk_apk", "use": "和弦派、随身乐队WalkBand、完美钢琴PerfectPiano、Piano Companion、Suggester(Lite)、Chordbot Lite、EasyBand、Chord Tracker、BandLab、Music Studio Lite等；解包提取SF2/DMSF音色库与样本，频谱比对全MISMATCH（视频示例：PianoPreview.dmsf 44.1kHz stereo 3 splits、WalkBand_0-0 sf2 B4 RMSE 15.06dB）", "access": "2026-12-20 实测从 APKPure 直链下载并解包 10 款：① Perfect Piano com.gamestar.perfectpiano 70,467,755B，3402 项，6 个 assets/soundbank/instrument-*.sf2（0-0 17,056,606B、0-1 19,058,198B、0-10、0-19、0-38、0-39）；② Chordbot Lite com.chordbot.demo.gui 12,388,056B，96 项，assets/instruments.eas/chordbot.db/chordbot.swf，无 sf2/dmsf；③ WalkBand com.gamestar.pianoperfect 76,705,283B，3061 项，17 个 SF2（0-0 17,056,606B、0-1 19,058,198B、0-10/19/24/25/27/32/34/36/38/39、128-0…128-4）；④ Piano Companion com.binitex.pianochords 29,632,475B，1711 项，1 个 res/raw/instruments.sf2 11,449,072B；⑤ Music Studio Lite com.xewton.musicstudiolite 6,286,468B，300 项，无 sf2/dmsf；⑥ EasyBand com.easyband 71,927,475B，1246 项，无 sf2/dmsf；⑦ Chord Tracker jp.co.yamaha.emi.chordtracker 94,729,100B，3469 项，无 sf2/dmsf；⑧ ChordMate 和弦派 com.zhanyin.chordmate 105,791,241B，2618 项，2 个 DMSF：assets/flutter_assets/assets/dmsf/PianoPreview.dmsf 3,263,642B、Metronome.dmsf 24,092B；⑨ BandLab XAPK com.bandlab.bandlab 95,598,865B：内含 com.bandlab.bandlab.apk 67,099,373B（1993 项，仅 res/raw/media_buffer_ms.mp3，无 sf2/dmsf）+3 个 config APK + manifest/icon；⑩ Suggester Lite com.mathieurouthier.suggester.lite 50,232,861B，955 项，6 个 assets/sf2/*.sf2（piano.sf2 32,827,554B、rhodes.sf2 12,860,054B、strings.sf2 12,717,822B、b3.sf2 5,696,534B、fulltines-lite.sf2 5,569,366B、guitar.sf2 985,406B）。均落盘 bili-detective/repro/apks/，只解包不安装", "cases": ["广告小曲"], "caveat": "现代App曲目在2023年后上线→时间线本身排除；安装包大（几MB至185MB）；第三方 APK 可能重打包，只解包读资产不安装；Music Studio 解的是 Lite、Suggester 解的是 Lite（full 包 com.mathieurouthier.suggester.full 直链 403）；10 款只是资产清单，尚未重跑视频的 400+ SF2 / 16 万曲目全量频谱扫描"},
    {"id": "apkpure_direct", "name": "APKPure 直链下载 d.apkpure.com（绕开页面 Cloudflare）", "category": "ad_sdk_apk", "use": "APK 页面 apkpure.com 直连/经 Jina 都是 Cloudflare 403/CAPTCHA，但直链端点可用：GET https://d.apkpure.com/b/APK/<package>?version=latest（浏览器 UA + Referer apkpure.com）→ 302 到 data.winudf.com/...；XAPK 也返回 PK zip；curl -L 可稳定下载数十 MB 文件", "access": "requests.Session headers: Chrome UA + Referer https://apkpure.com/；GET https://d.apkpure.com/b/APK/<package>?version=latest；curl -L --fail --max-time 150 -A Chrome -e https://apkpure.com/ -o file；zipfile 列 entries、找 assets/soundbank/*.sf2 或 res/raw/instruments.sf2；落盘 bili-detective/repro/apks/。实测可下 10 款见 apk_apps 条目", "cases": ["广告小曲"], "caveat": "必须浏览器 UA+Referer（否则可能 403 HTML）；第三方镜像不是官方签名源，不安装运行；不同包版本/大小会变；已实测 PerfectPiano、Chordbot Lite、WalkBand、Piano Companion、Music Studio Lite、EasyBand、Chord Tracker、ChordMate、BandLab XAPK、Suggester Lite；com.mathieurouthier.suggester.full 403；APKPure 页面等 30s 仍挑战（60 字）；Scrapling/CloakBrowser 对页面层无效，直链有效"},
    {"id": "scrapling_tier", "name": "Scrapling 隐身/Cloudflare 求解层（插件自带 vendor/runtime/scrapling 0.5.1）", "category": "fallback_reader", "use": "直连/requests/Jina 遇 Cloudflare 挑战时的浏览器层：`research_scrapling.py --mode stealth --solve-cloudflare` 用 patchright 隐身浏览器解 Turnstile；fast 模式只是 TLS 指纹 curl，不懂 JS 挑战", "access": "在 DRL 目录运行：`python scripts/runtime/research_scrapling.py --url <URL> --output-dir <目录> --mode stealth --solve-cloudflare --timeout 180`；自动用 vendor/runtime/scrapling；结果在 scrapling-result.json（务必看 text_chars/标题，不能只看 status=ok）。AWR 同脚本在 scripts/runtime/", "cases": ["三男生表情包", "广告小曲", "熊猫头"], "caveat": "2026-12-20 实测：MidiShow fast→Just a moment 16 字；stealth+solve→仍“请稍候…安全验证”296 字；APKPure stealth 超时；APKCombo 错误 URL 页曾通过 CF 但返回 Page not found，搜索页仍挑战。能否过取决于站点策略/出口，失败要如实记为 CAPTCHA，不偽装成功"},
    {"id": "cloakbrowser_tier", "name": "CloakBrowser 隐身 Chromium（插件自带，最强浏览器层）", "category": "fallback_reader", "use": "Cloudflare/JS/指纹挑战页的最后一档匿名浏览器：CloakBrowser v0.6.3 隐身 Chromium 带源码级指纹补丁；实测通过 MidiShow Cloudflare 挑战", "access": "在 DRL 目录运行：`python scripts/runtime/research_cloakbrowser.py --url <URL> --output-dir <目录> --wait-ms 30000 --timeout 150`；自动发现 `~/.agent-reach/tools/cloakbrowser/venv/Scripts/python.exe` 或 `$env:CLOAKBROWSER_PYTHON`（也可指向 AWR `vendor/cloakbrowser-runtime/Scripts/python.exe`）；输出 `cloakbrowser-result.json`（title/text_chars/html_len/items[].text）", "cases": ["广告小曲", "熊猫头"], "caveat": "2026-12-20 实测：MidiShow root 与 /search/result?q=scary 在 `--wait-ms 30000` 下通过挑战（title 真、text 3,542/4,245 字）；wait-ms 10000 只有「请稍候…」65 字；APKPure 页面等 30s 仍挑战（60 字），APKCombo 该 URL 为 404；Youku 搜索页滑块：CloakBrowser humanize=True + Playwright 手工拖拽 `#nc_1_n1z` 从 x≈513 拖到 x≈767 后返回 `验证失败，点击框体重试(error:zfqzRk)`（headless）；安装 cloakbrowser-human 0.1.0 后用 `from cloakbrowser_human import launch; launch(headless=False, human_preset='careful')` 再拖（x≈337→591.5）仍返回 `验证失败，点击框体重试(error:WCPNk)` → 仍需人工滑块/更强行为层；等待时间/出口/IP/行为决定成败，失败按 CAPTCHA 边界记录，不能只看 status=ok；进一步检索到 ghost-driver 的说明：CDP mousePressed 虽触发滑块的 CSS :active，但在第一次 mousemove 后就翻为 false（约98%的CDP拖拽如此），真人鼠标约96%保持 true；腾讯云文章同样指出 CDP Input.dispatchMouseEvent 的 isTrusted/原生鼠标差异。→ 解释了本回 humanize/cloakbrowser-human 拖拽仍失败；下一档需 OS 级真实鼠标/人工，而不是再换 JS 抖动。"},
    {"id": "common_crawl", "name": "Common Crawl Index + WARC range 取记录（Wayback CDX 挂掉时的替代存档）", "category": "archive", "use": "Wayback CDX 503/timeout 时绕过：CC-MAIN-2008-2009-index 查旧网页，拿 filename/offset/length，对 data.commoncrawl.org 发 Range 请求取 gzip WARC 记录；已实测 bbs.kyohk.net/archiver* 与 archiver/tid* 有 2008 年快照", "access": "① `GET https://index.commoncrawl.org/CC-MAIN-2008-2009-index?url=<pattern>&output=json&filter=status:200`（可能 504，需重试）；② `GET https://data.commoncrawl.org/<filename>` headers `Range: bytes=<offset>-<offset+length-1>` → 206 gzip；`gzip.decompress` 后是 WARC 文本（含 original URL/status/date + HTML）；③ 例子：archiver/ 记录 `crawl-001/2008/06/27/9/1214583045441_9.arc.gz` offset 82372374 len 9948 解出 43,286B。索引分页 showNumPages 可用但大页多次 504。后期 Wayback CDX 恢复：showNumPages=true 得到 numpages=15；GET cdx/search/cdx?url=bbs.kyohk.net/archiver/&matchType=prefix&output=json&filter=statuscode:200&collapse=urlkey&fl=timestamp,original,statuscode,digest,length&limit=10000 → 200/1,208,740B，保存 repro/commoncrawl/kyohk_wayback_archiver.json，10,000 行中 tid 页 6,238、fid 页 3,729、forum 页 32、root 1；首 20061218195951，末 20080905233617。异步抓取 tid 页时 Wayback 大量 SSL/限流，10 workers 跑 500 条仅 26 成功/474 失败、无命中；单条重试 SSL 失败 → 未穷尽。另发现 Wayback CDX 有主论坛 viewthread.php：prefix url=bbs.kyohk.net/viewthread.php（filter statuscode:200、collapse urlkey）showNumPages=true → numpages=55；fl=timestamp,original,statuscode,digest,length&limit=10000 → 200/1,366,743B，保存 repro/commoncrawl/kyohk_viewthread_cdx.json（9,999 行，时间 2005-05 至 2010+；URL 例 viewthread.php?tid=539666&extra=page%3D1&）。这些是完整帖子页（不同于 archiver 纯文字版），更适合找 <img> 引用；已扫：① 200801–200803 的 10 个快照（单线程 2.5s）→ OK 10/10、命中 0；② tid 95000–105000 的 47 个快照（单线程 2.5s、3 次重试）→ OK 38、失败 9、命中 0；结果存 kyohk_viewthread_scan_early.json / kyohk_viewthread_scan_tidrange.json", "cases": ["木屋女鬼"], "caveat": "索引不等于全站；CC-MAIN-2008-2009 的 bbs.kyohk archiver/tid* 本次只能拿 49 行有效数据（分页 504 未穷尽），扫 49 页无目标图文件名；不把‘扫过部分页无命中’当不存在；Wayback CDX 快照表本身可读（10k 行），但取正文受 Wayback 不稳/SSL 失败限制，别把部分无命中当不存在；后续降并发到 3、2 并重试，再跑两批：① 200711–200803 的 109 个 tid 快照 → 完成 109、失败 48、命中 0；② tid 95000–105000 的 78 个快照 → 完成 78、失败 44、命中 0；仍不到全量 6,238，不能结论无此图；另实测 Wayback CDX 正则过滤：`bbs.kyohk.net/attachments/*` 与 `bbs.kyohk.net/*` 加 `filter=original:.*(20071118|b57363).*` 均返回 200 `[]`（没有直接抓到该 GIF 的 URL 记录）；`filter=original:.*\\.gif` 返回若干 attachments/day_070619/… 等旧图；对 kyohk.net 全域做同过滤部分请求 45s 超时、一次返回 200 [] → 该图可能是外链或未被单独存档，不能据此说原帖无图；按搜索到的建议改为单线程+每请求 sleep 3s（遇 429 尊重 Retry-After/退避）补扫 tid 90000–110000 中未覆盖的 51 个快照：OK 41、失败 10、命中 0（repro/commoncrawl/kyohk_tidrange2_scan.json）；串行限速成功率明显高于并发，但全量 6238 个 tid 页仍未扫完；viewthread CDX 清单 10,000 行/实际 numpages 55 也远未扫完；主帖页与 archiver 页都可能含图，仍不能结论无目标图；viewthread 200711 批次尝试单线程每请求 1.2s：前 40 条 OK 26/失败 14/命中 0 时因速度太慢（约 5 分钟）中止，未落完整结果文件，只记日志；后续建议分批夜间/更久运行"},
    {"id": "maze_of_darkness_official", "name": "Maze of Darkness / Doopop（The Maze 官方原名与 iOS 官方 IPA）", "category": "archive", "use": "3D鬼打墙的海外原名是 Maze of Darkness，不是安卓商店的 The Maze：Doopop Co., Ltd. 的 iOS 游戏（AppDB: 最新 1.1，Published 2013-08-15，27.61 MB，app #671666006；Soft112 描述 Presented by Doopop）；Kongregate 2013-07-05 的 Unity 页 URL /games/doopop/the-maze 仍用 The Maze；Android com.doopop.themaze 只出现在 9k9k/gamedog 等第三方站", "access": "已实测下载官方 iOS IPA：iklassika.ru/app.php?id=42360 → 200/56,921B，页面 handleDownload 指向 https://archive.org/download/random-ipa-collection/random-ipa-collection/com.doopop.darkrun_1.1_ios-4.3_maze_ee25c589.ipa ；curl 下载 → 21,377,935B（=20.39 MiB），MD5 1f916737c0158d73721f7f0d92085cee，ZIP 152 项。iTunesMetadata.plist: itemName=Maze of Darkness、bundleVersion=1.1、artistName=doopop、itemId=671666006；Payload/darkrun.app/Info.plist: CFBundleIdentifier=com.doopop.darkrun、CFBundleName=darkrun、CFBundleVersion=1.1、MinimumOSVersion=4.3、CFBundleExecutable=darkrun；含 Data/Managed/UnityEngine.dll + Assembly-CSharp.dll 与 Data/Raw/01…22.png，确为 Unity iOS 包。落盘 bili-detective/repro/apks/maze_of_darkness_1.1.ipa。辅证：4pda 帖 200/237,373B、appdb.ru 200/24,245B、soft112 200/144,292B", "cases": ["3D鬼打墙"], "caveat": "官方原作是 iOS/Unity 的 Maze of Darkness（bundle id com.doopop.darkrun，seller doopop），不是 Android com.doopop.themaze（第三方移植/改包）；只解包读取，未在 iOS 安装；官方 PC/安卓原包未另找到；Kongregate 的网页版 The Maze 仍以 Wayback 为准"},
    {"id": "ia_soundfonts_500", "name": "Internet Archive 500 Soundfonts Collection（Full GM Sets, SF2 Pack）", "category": "soundfont", "use": "视频 400+ SF2 全量扫描的候选集合：archive.org metadata item 500-soundfonts-full-gm-sets 描述为 500 个 GM-compatible SF2；整包为单个 500_Soundfonts_Full_GM_Sets.zip（39,422,208,513B，约 39.4GB），但可经 zipviewer 列出并单取 500 个 SF2", "access": "GET https://archive.org/metadata/500-soundfonts-full-gm-sets → 200 JSON（files 10 项）；GET https://archive.org/download/500-soundfonts-full-gm-sets/500_Soundfonts_Full_GM_Sets.zip/ → 302 到 ia800401.us.archive.org/view_archive.php?... ，页面 200/242,600B，解析出 **500 个 .sf2 链接**（已存 repro/sf2/ia_500_sf2_listing.tsv，含文件名/字节/链接）；单文件 GET 该链接 → 200/application-octet-stream，最小 Bass_aCoUsTiCbAsS.sf2 26,034B，头 b'RIFF….sfbk' 有效，MD5 14aac07092d04543d8e719bd5a34c8d7，存 repro/sf2/Bass_aCoUsTiCbAsS.sf2；另外 2MBGMGSMT.sf2 2,090,170B 等", "cases": ["广告小曲"], "caveat": "本次只实下最小 1 个 SF2 并枚举 500 个文件名，未下载 39.4GB 整包或全量扫描；单文件链接可能跳 zipviewer 下载页；SF2 有效性用 RIFF/sfbk 头与字节数验证；全量 400+/16 万曲目频谱仍未跑；另见 free-soundfonts-sf2-2019-04、sf2soundfonts"},
    {"id": "eawpats_archive", "name": "EAWpats / eawpats.zip（Eric A. Welsh Gravis 音色补丁集）", "category": "soundfont", "use": "视频点名的 EAWpats.sf2/acpiano 来源：Eric A. Welsh 的 Gravis Ultrasound 音色补丁集；datajake SoundfontFiles 目录的 eawpats.zip 可直接下载并含 acpiano.pat（348 个 .pat 之一，非 SF2）", "access": "实测 https://datajake.braillescreen.net/SoundfontFiles/ → 200/1,953B，目录列 eawpats.zip；curl 下载 eawpats.zip → 32,032,699B，ZIP 382 项 / 348 个 .pat（含 acpiano.pat、acbass.pat、acguitar.pat 等）+ 配置/说明；落盘 bili-detective/repro/sf2/eawpats.zip。搜索还见 musical-artifacts.com 的 EAWpats.sf2（32.7MB，jamisson tavares 上传，将 eawpats 转 SF2），该站搜索请求实测 403，未下载", "cases": ["广告小曲"], "caveat": "eawpats.zip 是原始 GUS patch（.pat）不是 SF2；musical-artifacts 的 EAWpats.sf2 是第三方再打包，未核实音色一致性；尚未做全量 SF2 频谱比对；样本仅作源码级参考"},
    {"id": "midicaps", "name": "MidiCaps（Hugging Face amaai-lab/MidiCaps，16 万级 MIDI 曲库）", "category": "midi_dataset", "use": "视频 16 万曲目扫描对应的公开大库之一：README 称 168,385 个 MIDI 音乐文件及描述文本/特征；另有 Lakh MIDI 176,581、ADL Piano 11,086 可作参考", "access": "实测 GET https://huggingface.co/api/datasets/amaai-lab/MidiCaps → 200/1,493B：id=amaai-lab/MidiCaps、downloads=1027、license=cc-by-sa-4.0、size_categories=100K<n<1M、modality text/tabular；GET /api/datasets/amaai-lab/MidiCaps/tree/main → 200/794B：README.md 3,943B、midicaps.tar.gz **1,622,239,748B（约1.62GB）**、train.json **428,237,966B**；2026-12-20 再实测 datasets-server：GET https://datasets-server.huggingface.co/splits?dataset=amaai-lab/MidiCaps → 200 {splits:[{config:default, split:train}]}；/size?dataset=amaai-lab/MidiCaps → 200：dataset num_rows=168385、num_columns=19、num_bytes_original_files=428237966、num_bytes_parquet_files=76734232、num_bytes_memory=306929208，partial=false；/first-rows?dataset=amaai-lab/MidiCaps&config=default&split=train → 200/197,253B，features 列含 location、caption、genre、genre_prob、mood、mood_prob、key、time_signature、tempo 等 19 列；2026-12-20 已下载 parquet 实际校验：GET https://datasets-server.huggingface.co/parquet?dataset=amaai-lab/MidiCaps → 200/289B，单文件 0000.parquet 76,734,232B；curl 下载到 repro/midicaps/0000.parquet（76,734,232B）；pyarrow.parquet.ParquetFile 读 metadata：num_rows=168385、num_columns=19、num_row_groups=204；schema 19 列：location、caption、genre、genre_prob、mood、mood_prob、key、time_signature、tempo、tempo_word、duration、duration_word、chord_summary、chord_summary_occurence、instrument_summary、instrument_numbers_sorted、all_chords、all_chords_timestamps、test_set；前 3 行 location 为 lmd_full/1/…，caption 为音乐描述文本", "cases": ["广告小曲"], "caveat": "只验证元数据/文件清单，未下载 1.62GB tar 或全量扫描；MidiCaps 以 MIDI+caption 为主，做音频/音色比对还需自行渲染或特征；Lakh/ADL 数量来自检索摘要；viewer 只证明行数/字段/样例可取（parquet 约76.7MB），并未下载 MIDI tar 或做音频比对；已下的是 76.7MB parquet 表（captions/特征，不含 MIDI 二进制），1.62GB midicaps.tar.gz 仍未下载；全量 16 万曲目渲染/音频比对仍未跑"},
    {"id": "local_forensics", "name": "本地取证脚本与工具", "category": "local_tools", "use": "PowerShell/Python/Node脚本：verify_early_dates.js、audit_10_mobile_apps.js、inspect_mp3_hex.py（十六进制看Lavf55.10.100/Xing/LAME3.9）、compare_00_and_21_textures.py（SHA-256/逐像素差/暗部均值）、fpcalc.exe；EXIF/相机型号/DCR-PC115核对；PDF/光盘EULA文本", "access": "自己写脚本，保留命令与输出截图；本skill的`detective inspect/compare/wayback`即对应封装", "cases": ["全部"], "caveat": "算法输出要留参数；像素差0/哈希一致是硬证据，编码器时间窗是概率推论"},
    # --- people / crowdsourced tips -----------------------------------------------------
    {"id": "people_leads", "name": "人：原作者/亲历者/观众/社区", "category": "people", "use": "吴虹飞2009-08发帖辟谣《嫁衣》；《妹妹背着洋娃娃》改词者2010承认是恶搞生日贺词；陈珂微博冒泡；熊猫头暗黑吧科普文（毕须博须A/毕老师P图、刚子is watching you）；观众2026-12-03私信提供更简单搜图法；图寻致谢不听摇滚的kiki；广告小曲结尾公开征集原作者/穿山甲曲库经手人", "access": "微博/贴吧/评论/私信/公开征集；留下截图与时间", "cases": ["三大禁曲", "熊猫头", "木屋女鬼后记", "广告小曲"], "caveat": "一手认领与公开纠错最有力；匿名爆料（如'穿山甲内部亲戚'评论）仍是low置信线索"},
    # --- 2026-12-20 live reproduction additions (verified endpoints / fallbacks) --------
    {"id": "musicbrainz", "name": "MusicBrainz 开放音乐数据库", "category": "music_database", "use": "核对真实存在的作品/录音与发行：查 Gloomy Sunday（存在）与 Deliver Me（存在，1996 年单曲线索）；用于拆穿'忏悔曲/黑色星期五'等伪造条目", "access": "公开 WS/2 JSON API，无需 key：GET https://musicbrainz.org/ws/2/recording/?query=recording%3A%22Gloomy%20Sunday%22&fmt=json&limit=5（自定义 User-Agent，限速 1 req/s）；实测 200 并返回 Gloomy Sunday；Deliver Me 实测 200", "cases": ["三大禁曲"], "caveat": "能证明某录音存在，不能直接证明中文网络别名/故事；'查无'只说明该库未收录"},
    {"id": "wikipedia", "name": "Wikipedia API（中文/英文）", "category": "encyclopedia_qa", "use": "核对作品/人物基础事实：金馆长对金馆长对金馆长、旺角卡门、崔成国等；用 list=search 找正确条目标题（繁简差异）", "access": "GET https://zh.wikipedia.org/w/api.php?action=query&list=search&srsearch=金馆长对金馆长对金馆长&format=json 实测 200 并命中；再按 title 取 extracts；英文/韩文同名 API", "cases": ["熊猫头"], "caveat": "社区百科可被编辑；与官方资料/原始作品交叉验证；繁简标题不同，先 search 再取页"},
    {"id": "jina_reader", "name": "r.jinaai.cn（Jina Reader 国内镜像）", "category": "fallback_reader", "use": "直连被 403/防爬时的通用阅读回退：百度百科有效词条（《世界三大禁曲》27KB、崔成国 70KB）、小红书搜索页（熊喵喵 7.7KB）、巴哈姆特单帖（forum.gamer.com.tw/G2.php?...%26sn=4306 → 5,936B）实测可读；普通网页（example.com）200", "access": "GET https://r.jinaai.cn/<完整原URL>，返回 Title/URL Source/Markdown Content；原URL 自带 & 参数时要把内层 & 编码为 %26（否则会被 r.jinaai.cn 当成自己的参数）；百度百科词条号需正确（无效/删除条目仍 404）；AWR `get` 内部也走同类 jina/wayback 链", "cases": ["SCARSONG", "三大禁曲", "熊猫头", "三男生表情包"], "caveat": "不是万能：已删/改名词条 404；www.gamer.com.tw 首页、MidiShow 返回 Cloudflare 'Just a moment...' CAPTCHA（但 forum.gamer.com.tw/G2.php 单帖按上面编码可读）；对登录/JS 重页面无效；要记录回退结果"},
    {"id": "drl_websearch", "name": "DRL websearch 多后端搜索（直连失败回退）", "category": "search_engine", "use": "当平台 403/不可达时，用搜索引擎找镜像、快照、线索或确认条目标题；也能搜到视频/贴吧/百科的二手转述", "access": "python scripts/drl.py websearch \"QUERY\" --limit 5 --save out.json；2026-12-20 实测返回 ok=true/provider=bing_cn/5 条（provider_health 记录 CAPTCHA 状态）；AWR `find` 可跨 B站/知乎等", "cases": ["全部"], "caveat": "中文长句会被分词切碎，查询缩到 2–4 个关键词；结果只是线索，回原页/原物证核验"},
    {"id": "openstreetmap", "name": "OpenStreetMap Nominatim（地理交叉校验）", "category": "geo_registry", "use": "对 Google Maps 坐标做反向地理编码交叉校验（35.33631,127.04806）", "access": "GET https://nominatim.openstreetmap.org/reverse?lat=35.33631&lon=127.04806&format=json，需描述性 User-Agent；实测 200", "cases": ["木屋女鬼"], "caveat": "行政区译名可能与 Google Maps 不同；以当地地图/原报告为准"},
    {"id": "qq_qpic", "name": "QQ云图床 gchat.qpic.cn（MD5 寻址）", "category": "archive", "use": "用图片 MD5 直接访问 QQ 聊天图片：实测 Lost Media CN Wiki 给的 https://gchat.qpic.cn/gchatpic_new/0/100000-0-1B9AE1047C6A49AA88359917097D6097/0 返回 200 image/jpeg、11,657 字节，下载字节的 MD5 正好等于 URL 中 32 位 ID；Last-Modified Tue, 20 Oct 2026 20:15:30 GMT、server ImgHttp3.0.0、x-info real data，与视频里 QQ 云图床 HTTP 头完全对上", "access": "GET https://gchat.qpic.cn/gchatpic_new/0/100000-0-<32位大写MD5>/0（必须 GET；实测 HEAD 返回 400）；需要先拿到目标图 MD5（本地文件算/老帖图片缓存）", "cases": ["三男生表情包"], "caveat": "只能证明该字节文件在 QQ 图床存在与 Last-Modified，不直接证明最早来源/上传者；老图可能被清理；MD5 路径可能随服务改版"},
    {"id": "kbs_busan_1998", "name": "釜山日报 1998-07-21《KBS2 传说故乡 '죽귀'》报道", "category": "archive", "use": "核对 KBS2《전설의 고향》〈죽귀〉1998-07-21 播出史实与剧组/取景线索；是木屋女鬼=《传说故乡·竹鬼》布景的报纸一手旁证", "access": "GET https://www.busan.com/view/busan/view.php?code=19980721000944 实测 200/195,733B，页面标题含 [방송] KBS2 전설의 고향 `죽귀`，关键词 죽귀/전설 命中；网页为韩文 UTF-8", "cases": ["木屋女鬼"], "caveat": "韩文报纸数字档案；需翻译后再引用，别把剧照当实景"},
    {"id": "apk_mirror_9k9k", "name": "9k9k 手游网 The Maze 页面（第三方 APK 线索）", "category": "ad_sdk_apk", "use": "The Maze / 3D鬼打墙安卓版信息：页面标题「The Maze迷宫游戏-The Maze3d鬼打墙迷宫游戏手机版下载安装2026-9k9k手游网」；websearch 摘要显示包名 com.doopop.themaze、大小约 34–36MB", "access": "直连返回 4,321B JS 反爬挑战页；经 r.jinaai.cn/https://m.9k9k.com/game/381871.html 实测 200/21,039B，命中 The Maze/doopop；gamedog 经 Jina 返回 Verification/CAPTCHA 未过", "cases": ["3D鬼打墙"], "caveat": "第三方 APK 站不是官方源，可能改包/夹带；仅作存在性与包名线索，不执行未核验 APK；官方 Internet Archive 包本次未找到；另实测 apkpure.com / apkcombo.com 直连 Cloudflare 403、apkcube.com 200 但为 CF 挑战页无 APK 链接，Chordbot/PerfectPiano 的 APK 下载本次未复现"},
    {"id": "cr173_eip", "name": "西西软件园 cr173.com 老QQ表情/EIP镜像", "category": "archive", "use": "视频中“200多兆远古EIP离线表情包”的 zip 来源（截图文件名 cr173_<id>_*.zip）：实测 /soft/46055.html=搞笑QQ群动态表情、/soft/35356.html=猥琐男张富贵qq表情全集；/down.asp?id=46055 → cz.197942.com/dx/soft3/qqdtgifbq.zip（1,579,946B，MD5 b9b17f59afa89b6629441a521f5431e8，与视频画面指纹一致；ZIP 40 项，35 个 GIF）；/down.asp?id=35356 → cz.197942.com/dx/soft2/wsnzfgqqbq.zip（3,396,379B，MD5 a6bd0c2e36e8ca53ced92a71c03863d8，与画面一致；ZIP 98 项，94 个 GIF）", "access": "页面 https://www.cr173.com/soft/<id>.html（GB2312 编码）；下载 GET https://www.cr173.com/down.asp?id=<id>（带 Referer 软件页）会跳到 cz.197942.com 的 zip；解压取 GIF/JPG，算 MD5 与视频指纹比对；本 skill reproduce 脚本/报告里有验证示例", "cases": ["三男生表情包"], "caveat": "老站点旧页仍可访问但下载在第三方 CDN；zip 内含 .url 快捷方式（不要点），只解出图片做哈希/像素比对；视频列出多批 id，本回仅实下 2 批核对 MD5，其余未逐一下载；别把找到表情包当找到作者"},    {"id": "lostmedia_wiki", "name": "失传媒体中文维基（lostmedia.wikidot.com）", "category": "forum_community", "use": "社区维护的失传媒体案例页，例：/sushesannanjingyatupian「宿舍三男惊讶图片」汇总了 QQ 图床/2012-08-20 巴哈姆特 320×240/23578B 等线索；可作为起点和旁证索引", "access": "GET https://lostmedia.wikidot.com/sushesannanjingyatupian 实测 200/133,114B（命中 宿舍三男/惊讶）；站内搜索或 DRL websearch 找 case 页", "cases": ["三男生表情包"], "caveat": "社区整理是二手线索，可能滞后/有误；必须回到原帖/原图/原始快照核实"},
    {"id": "mnbvc_wiki", "name": "MNBVC Wiki（mnbvc.org，中文语料社区）", "category": "forum_community", "use": "老论坛史料：/wiki/doku.php/liwu:2014_server_dispear 记录 2014 年里屋服务器消失与数据全丢，可对照猫扑里屋史", "access": "GET https://mnbvc.org/wiki/doku.php/liwu:2014_server_dispear 实测 200/19,582B（命中 里屋/2014）", "cases": ["三男生表情包"], "caveat": "社区 wiki 汇总多种传闻（欠费/ISP/老旧）；客观事实是数据丢失，原因表述要谨慎"},
]


def query_sources(category: str = "", query: str = "") -> list[dict[str, Any]]:
    items = list(RESOURCE_MAP)
    if category:
        items = [x for x in items if x.get("category") == category]
    if query:
        q = query.lower()
        items = [x for x in items if q in json.dumps(x, ensure_ascii=False).lower()]
    return items


# --------------------------------------------------------------------------- CLI
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="research_provenance_trace.py",
                                     description="Internet-detective toolkit: inspect / compare / wayback / add / report")
    sub = parser.add_subparsers(dest="command")

    p_ins = sub.add_parser("inspect", help="Artifact autopsy: hashes, magic, metadata, encoder tags, palette, signals")
    p_ins.add_argument("file", nargs="+")
    p_ins.add_argument("--strings-bytes", type=int, default=4 << 20)

    p_cmp = sub.add_parser("compare", help="Perceptual + palette comparison of two images")
    p_cmp.add_argument("a"); p_cmp.add_argument("b")
    p_cmp.add_argument("--out", default="")

    p_wb = sub.add_parser("wayback", help="Internet Archive CDX archaeology (URL or prefix)")
    p_wb.add_argument("url")
    p_wb.add_argument("--prefix", action="store_true", help="matchType=prefix: enumerate every archived URL under this prefix")
    p_wb.add_argument("--from", dest="from_ts", default=""); p_wb.add_argument("--to", dest="to_ts", default="")
    p_wb.add_argument("--limit", type=int, default=500); p_wb.add_argument("--all", action="store_true", help="include every capture row")
    p_wb.add_argument("--timeout", type=int, default=45)
    p_wb.add_argument("--out", default="")

    p_add = sub.add_parser("add", help="Append one evidence card to a case JSONL")
    p_add.add_argument("--evidence", required=True, help="evidence.jsonl path or case directory")
    p_add.add_argument("--card", default="", help="card as JSON string (or @file.json)")
    p_add.add_argument("--id", default=""); p_add.add_argument("--kind", default="artifact")
    p_add.add_argument("--claim", default=""); p_add.add_argument("--source", default="")
    p_add.add_argument("--observed-at", default=""); p_add.add_argument("--method", default="")
    p_add.add_argument("--confidence", default="low"); p_add.add_argument("--notes", default="")
    p_add.add_argument("--quote", default="")

    p_rep = sub.add_parser("report", help="Render case JSONL into a Markdown dossier")
    p_rep.add_argument("--evidence", required=True)
    p_rep.add_argument("--out", default=""); p_rep.add_argument("--title", default="互联网侦探案卷")

    p_src = sub.add_parser("sources", help="Platform/resource map: what to check and how to obtain it (verified on-screen from the seven episodes)")
    p_src.add_argument("--category", default="", help="music_platform|music_database|encyclopedia_qa|forum_community|video_platform|archive|retro_database|code_dataset|audio_library|audio_id_api|ad_sdk_apk|local_tools|geo_registry|search_engine|fallback_reader|people")
    p_src.add_argument("--query", default="", help="free-text filter, e.g. 贴吧 / wayback / 音源 / 图寻")

    sub.add_parser("version", help="print version")
    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "version" or args.command is None:
        return _emit({"ok": True, "version": VERSION, "schema": SCHEMA})
    try:
        if args.command == "sources":
            items = query_sources(args.category, args.query)
            return _emit({"ok": True, "schema": SCHEMA, "command": "sources", "count": len(items),
                          "total": len(RESOURCE_MAP), "items": items})
        if args.command == "inspect":
            results = [inspect_artifact(f, strings_bytes=args.strings_bytes) for f in args.file]
            if len(results) == 1:
                return _emit(results[0])
            return _emit({"ok": all(r.get("ok") for r in results), "schema": SCHEMA, "command": "inspect", "count": len(results), "results": results})
        if args.command == "compare":
            res = compare_images(args.a, args.b)
            if res.get("ok") and args.out:
                Path(args.out).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
                res["out"] = args.out
            return _emit(res)
        if args.command == "wayback":
            res = wayback_query(args.url, prefix=args.prefix, from_ts=args.from_ts, to_ts=args.to_ts,
                                limit=args.limit, include_all=args.all, timeout=args.timeout)
            if res.get("ok") and args.out:
                Path(args.out).parent.mkdir(parents=True, exist_ok=True)
                Path(args.out).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
                res["out"] = args.out
            return _emit(res)
        if args.command == "add":
            if args.card:
                raw = args.card
                if raw.startswith("@"):
                    raw = Path(raw[1:]).read_text(encoding="utf-8")
                card = json.loads(raw)
            else:
                card = {"id": args.id, "kind": args.kind, "claim": args.claim, "source": args.source,
                        "observed_at": args.observed_at, "method": args.method, "confidence": args.confidence,
                        "notes": args.notes, "quote": args.quote}
            return _emit(add_card(args.evidence, card))
        if args.command == "report":
            cards = _load_cards(args.evidence)
            md = render_report(cards, title=args.title)
            out = args.out or str(Path(args.evidence).expanduser().with_name("detective-report.md") if not Path(args.evidence).expanduser().is_dir() else Path(args.evidence).expanduser() / "detective-report.md")
            Path(out).parent.mkdir(parents=True, exist_ok=True)
            Path(out).write_text(md, encoding="utf-8")
            return _emit({"ok": True, "schema": SCHEMA, "command": "report", "out": str(out), "cards": len(cards), "chars": len(md)})
        parser.print_help()
        return 2
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return _emit({"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:300]})


if __name__ == "__main__":
    raise SystemExit(main())
