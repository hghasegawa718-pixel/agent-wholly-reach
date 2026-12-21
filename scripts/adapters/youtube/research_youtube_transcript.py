"""Read bounded excerpts from an explicitly supplied browser YouTube transcript.

Pure local parsing: no network, credentials, browser/session access or scanning.
The caller must retain the real browser export receipt and authorize the exact
file. Header matching establishes consistency, not independent source authenticity.
Complete exports belong in internal raw-source storage, never a plugin package.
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
from dataclasses import dataclass
import hashlib
import math
from pathlib import Path
import re
import sys
import json
import unicodedata
from urllib.parse import parse_qsl, urlsplit

SCHEMA = "youtube-browser-transcript-excerpt-candidate/1"
MAX_FILE_BYTES = 4_000_000
MAX_SEGMENTS = 50
MAX_OUTPUT_CHARS = 8_000
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
STAMP_ROW = re.compile(r"^\[([0-9]+:[0-9]{2}(?::[0-9]{2})?)\] (.*)$")
LANGUAGE = re.compile(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*")


class TranscriptError(ValueError):
    """Only fixed diagnostic codes are emitted by the CLI."""


@dataclass(frozen=True)
class Segment:
    index: int
    line: int
    timestamp: str
    start_seconds: int
    text: str


def canonical_video(source_url):
    if not isinstance(source_url, str) or len(source_url) > 512 or re.search(r"[\x00-\x20\x7f\\]", source_url):
        raise TranscriptError("invalid_source_url")
    parsed = urlsplit(source_url)
    if parsed.scheme != "https" or parsed.netloc != "www.youtube.com" or parsed.path != "/watch" or parsed.fragment:
        raise TranscriptError("canonical_youtube_watch_url_required")
    pairs = parse_qsl(parsed.query, keep_blank_values=True)
    if len(pairs) != 1 or pairs[0][0] != "v" or not VIDEO_ID.fullmatch(pairs[0][1]):
        raise TranscriptError("one_valid_video_id_required")
    identity = pairs[0][1]
    canonical = "https://www.youtube.com/watch?v=" + identity
    if canonical != source_url:
        raise TranscriptError("canonical_youtube_watch_url_required")
    return canonical, identity


def _seconds(stamp):
    parts = stamp.split(":")
    if len(parts) not in (2, 3) or len(parts[0]) > 4:
        raise TranscriptError("invalid_timestamp")
    values = [int(part) for part in parts]
    if values[-1] > 59 or (len(values) == 3 and values[-2] > 59):
        raise TranscriptError("invalid_timestamp_component")
    seconds = values[-1] + values[-2]*60 + (values[0]*3600 if len(values) == 3 else 0)
    if seconds > 7*24*3600:
        raise TranscriptError("timestamp_exceeds_candidate_range")
    return seconds


def _has_visible_text(text):
    return any(not char.isspace() and unicodedata.category(char) not in {"Cc", "Cf"}
               and not 0xFE00 <= ord(char) <= 0xFE0F
               and not 0xE0100 <= ord(char) <= 0xE01EF for char in text)


def _bound(value, name, *, optional=False):
    if value is None and optional:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TranscriptError("invalid_" + name)
    try:
        finite = math.isfinite(value)
    except OverflowError:
        finite = False
    if not finite or value < 0:
        raise TranscriptError("invalid_" + name)
    return value


def _parse_export(text, source_url, *, expected_language=None, expected_auto_generated=None):
    """Internal full parse used for validation. Do not publish its segment list."""
    canonical, identity = canonical_video(source_url)
    if not isinstance(text, str):
        raise TranscriptError("invalid_or_oversize_export_text")
    try:
        encoded = text.encode("utf-8")
    except UnicodeError:
        raise TranscriptError("input_text_is_not_utf8_encodable") from None
    if len(encoded) > MAX_FILE_BYTES:
        raise TranscriptError("invalid_or_oversize_export_text")
    if text.startswith("\ufeff"):
        text = text[1:]
    lines = text.splitlines()
    if not lines or lines[0] != "YouTube transcript":
        raise TranscriptError("invalid_export_title")
    header = {}
    separator = None
    for index, line in enumerate(lines[1:], 1):
        if line == "":
            separator = index
            break
        match = re.fullmatch(r"(Video ID|Language|Captions): (.+)", line)
        if not match or match[1] in header:
            raise TranscriptError("invalid_or_duplicate_header_field")
        header[match[1]] = match[2]
    if separator is None or set(header) != {"Video ID", "Language", "Captions"}:
        raise TranscriptError("missing_export_header")
    if not VIDEO_ID.fullmatch(header["Video ID"]) or header["Video ID"] != identity:
        raise TranscriptError("header_video_id_mismatch")
    if not LANGUAGE.fullmatch(header["Language"]):
        raise TranscriptError("invalid_caption_language")
    if expected_language is not None:
        if not isinstance(expected_language, str) or not LANGUAGE.fullmatch(expected_language):
            raise TranscriptError("invalid_expected_language")
        if header["Language"].casefold() != expected_language.casefold():
            raise TranscriptError("caption_language_mismatch")
    caption_types = {"auto-generated": True, "manual": False}
    if header["Captions"] not in caption_types:
        raise TranscriptError("unsupported_caption_attribute")
    auto = caption_types[header["Captions"]]
    if expected_auto_generated is not None:
        if type(expected_auto_generated) is not bool:
            raise TranscriptError("invalid_expected_generated_attribute")
        if auto != expected_auto_generated:
            raise TranscriptError("caption_generated_attribute_mismatch")
    segments = []
    duplicates = 0
    prior = None
    for number, line in enumerate(lines[separator+1:], separator+2):
        if not line:
            continue
        match = STAMP_ROW.fullmatch(line)
        if not match or not _has_visible_text(match[2]):
            raise TranscriptError("invalid_or_empty_timestamped_body_line")
        seconds = _seconds(match[1])
        if prior is not None and seconds < prior:
            raise TranscriptError("caption_timestamps_decrease")
        if prior == seconds:
            duplicates += 1
        prior = seconds
        segments.append(Segment(len(segments), number, match[1], seconds, match[2]))
    if not segments:
        raise TranscriptError("no_caption_text_segments")
    metadata = {"source_url": canonical, "video_id": identity, "caption_language": header["Language"],
                "export_caption_attribute": header["Captions"], "is_auto_generated": auto,
                "manual_captions_independently_verified": False, "watched_video": False,
                "translation_performed": False, "source_authenticity_independently_verified": False,
                "input_kind": "browser_youtube_transcript_export_format",
                "timestamp_order": "nondecreasing", "strictly_increasing": duplicates == 0,
                "equal_start_time_pairs": duplicates, "total_segments_in_export": len(segments),
                "export_first_start_seconds": segments[0].start_seconds,
                "export_last_start_seconds": segments[-1].start_seconds,
                "video_duration_seconds": None, "segment_end_times_available": False,
                "header_source_lines": [1, separator], "body_source_lines": [segments[0].line, segments[-1].line],
                "physical_line_count": len(lines), "source_header_matched": True}
    return metadata, segments


def parse_transcript(text, source_url, *, from_seconds=0, to_seconds=None,
                     max_segments=6, max_chars=4_000, expected_language=None,
                     expected_auto_generated=None, metadata_only=False):
    """Parse caller-provided export text into a bounded excerpt; zero file reads.

    Time windows select segment STARTS in [from_seconds,to_seconds). Caption end
    times and video duration are not present in this format and are not invented.
    Duplicate start times are retained, individually located and counted.
    """
    from_seconds = _bound(from_seconds, "from_seconds")
    to_seconds = _bound(to_seconds, "to_seconds", optional=True)
    if to_seconds is not None and to_seconds <= from_seconds:
        raise TranscriptError("invalid_time_window")
    if type(max_segments) is not int or not 1 <= max_segments <= MAX_SEGMENTS:
        raise TranscriptError("max_segments_out_of_bounds")
    if type(max_chars) is not int or not 100 <= max_chars <= MAX_OUTPUT_CHARS:
        raise TranscriptError("max_chars_out_of_bounds")
    if type(metadata_only) is not bool:
        raise TranscriptError("invalid_metadata_only")
    metadata, segments = _parse_export(text, source_url, expected_language=expected_language,
                                     expected_auto_generated=expected_auto_generated)
    input_bytes = text.encode("utf-8")
    candidates = [s for s in segments if s.start_seconds >= from_seconds
                  and (to_seconds is None or s.start_seconds < to_seconds)]
    returned = []
    used_chars = 0
    text_truncated = False
    if not metadata_only:
        for segment in candidates[:max_segments]:
            remaining = max_chars-used_chars
            if remaining <= 0:
                break
            body = segment.text[:remaining]
            cut = len(body) != len(segment.text)
            returned.append({"segment_index": segment.index, "timestamp": segment.timestamp,
                             "start_seconds": segment.start_seconds, "end_seconds": None,
                             "text": body, "body_visible": _has_visible_text(body), "text_truncated": cut,
                             "source_text_char_range": [0, len(body)], "source_text_total_chars": len(segment.text),
                             "source_lines": [segment.line, segment.line],
                             "locator_url": metadata["source_url"]+"&t="+str(segment.start_seconds)+"s"})
            used_chars += len(body)
            if cut:
                text_truncated = True
                break
    window_truncated = len(returned) < len(candidates) or text_truncated
    source_windowed = len(candidates) != len(segments)
    reasons = []
    if source_windowed:
        reasons.append("requested_from_to_window")
    if metadata_only:
        reasons.append("metadata_only_no_caption_body_returned")
    elif len(candidates) > max_segments:
        reasons.append("max_segments")
    if text_truncated or (len(returned) < min(max_segments, len(candidates)) and used_chars >= max_chars):
        reasons.append("max_chars")
    same_group_cut = bool(returned and len(returned) < len(candidates)
                          and returned[-1]["start_seconds"] == candidates[len(returned)].start_seconds)
    all_text_returned = not metadata_only and len(returned) == len(segments) and not text_truncated
    visible_returned = sum(segment["body_visible"] for segment in returned)
    evidence = ("caption_export_metadata" if metadata_only else "caption_window_no_text" if not visible_returned else
                "automatic_caption_text_excerpt" if metadata["is_auto_generated"] else "export_reported_caption_text_excerpt")
    auto_risk = "Automatic captions can misrecognize names, terms, language and speech; verify disputed wording against audio."
    status = ("metadata_validated" if metadata_only else "excerpt_read" if visible_returned else
              "no_segments_in_requested_window" if not candidates else "no_visible_caption_text_in_output_budget")
    return {"schema": SCHEMA, "status": status,
            "is_error": False, "network_calls": 0, "credentials_read": 0,
            **metadata, "input_mode": "provided_text_no_file_access", "local_file_reads": 0,
            "input_text_utf8_bytes": len(input_bytes), "input_text_sha256": hashlib.sha256(input_bytes).hexdigest(),
            "evidence_kind": evidence, "caption_text_returned": bool(visible_returned),
            "caption_accuracy_independently_verified": False,
            "caveat": auto_risk if metadata["is_auto_generated"] else "Caption source is reported by the export header; no independent human verification or video viewing occurred.",
            "selection": {"mode": "segment_start_in_half_open_interval", "from_seconds": from_seconds,
                          "to_seconds": to_seconds, "max_segments": max_segments, "max_chars": max_chars,
                          "matching_segments_before_limits": len(candidates),
                          "requested_from_after_last_export_start": from_seconds > segments[-1].start_seconds,
                          "requested_to_after_last_export_start": to_seconds is not None and to_seconds > segments[-1].start_seconds},
            "returned_segments": len(returned), "returned_visible_text_segments": visible_returned,
            "returned_text_chars": used_chars, "segments": returned,
            "selected_start_seconds": returned[0]["start_seconds"] if returned else None,
            "selected_last_start_seconds": returned[-1]["start_seconds"] if returned else None,
            "selected_source_lines": [returned[0]["source_lines"][0], returned[-1]["source_lines"][1]] if returned else None,
            "same_timestamp_group_cut": same_group_cut,
            "truncated": source_windowed or window_truncated, "window_truncated": window_truncated,
            "truncation_reasons": reasons, "complete_video_transcript_verified": False,
            "all_export_segment_text_returned": all_text_returned,
            "full_export_included": all_text_returned, "raw_export_file_embedded": False}


def extract_excerpt(export_path, source_url, *, from_seconds=0, to_seconds=None,
                    max_segments=6, max_chars=4_000, expected_language=None,
                    expected_auto_generated=None, allowed_root=None, metadata_only=False):
    """Optional local-file convenience API; MCP should expose parse_transcript.

    Exact file bytes and decoded input-text hashes are separately named. A UTF-8
    BOM is removed by file decoding, while the original-byte hash retains it.
    """
    canonical_video(source_url)
    path = Path(export_path).resolve(strict=True)
    if not path.is_file() or path.suffix.lower() != ".txt":
        raise TranscriptError("explicit_txt_export_required")
    if allowed_root is not None:
        root = Path(allowed_root).resolve(strict=True)
        if not root.is_dir() or not path.is_relative_to(root):
            raise TranscriptError("export_outside_allowed_root")
    with path.open("rb") as stream:
        raw = stream.read(MAX_FILE_BYTES+1)
    if len(raw) > MAX_FILE_BYTES:
        raise TranscriptError("export_file_too_large")
    try:
        text = raw.decode("utf-8-sig", errors="strict")
    except UnicodeError:
        raise TranscriptError("export_is_not_utf8") from None
    result = parse_transcript(text, source_url, from_seconds=from_seconds, to_seconds=to_seconds,
                              max_segments=max_segments, max_chars=max_chars,
                              expected_language=expected_language, expected_auto_generated=expected_auto_generated,
                              metadata_only=metadata_only)
    return {**result, "input_mode": "explicit_local_export_file", "local_file_reads": 1,
            "source_file": str(path), "source_file_bytes": len(raw),
            "source_file_sha256": hashlib.sha256(raw).hexdigest(),
            "source_file_had_utf8_bom": raw.startswith(b"\xef\xbb\xbf")}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--source-url", required=True)
    parser.add_argument("--from-seconds", type=float, default=0)
    parser.add_argument("--to-seconds", type=float)
    parser.add_argument("--max-segments", type=int, default=6)
    parser.add_argument("--max-chars", type=int, default=4_000)
    parser.add_argument("--expected-language")
    parser.add_argument("--expected-captions", choices=("auto-generated", "manual"))
    parser.add_argument("--allowed-root")
    parser.add_argument("--metadata-only", action="store_true")
    args = parser.parse_args()
    try:
        result = extract_excerpt(args.input, args.source_url, from_seconds=args.from_seconds,
            to_seconds=args.to_seconds, max_segments=args.max_segments, max_chars=args.max_chars,
            expected_language=args.expected_language,
            expected_auto_generated=None if args.expected_captions is None else args.expected_captions == "auto-generated",
            allowed_root=args.allowed_root, metadata_only=args.metadata_only)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (TranscriptError, OSError, ValueError, TypeError):
        print(json.dumps({"schema": SCHEMA, "status": "transcript_validation_stopped", "is_error": True,
                          "message": "Check canonical source/header identity, UTF-8 format, monotonic timestamps, explicit file scope and bounded selection."}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
