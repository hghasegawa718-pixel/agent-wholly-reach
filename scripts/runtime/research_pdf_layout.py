"""Rebuild PDF text layout from Tm/TD positions -- for **line-oriented** PDFs only.

The flat extraction (research_pdf_text) turns a financial table into
    营业收入2198293528.16061805022.4
because the numbers are positioned by coordinates, not separated by whitespace. This module
tracks the text matrix (Tm sets it, TD shifts it) and emits rows: same y => same line, and
an x-gap larger than a threshold inside a line becomes a separator.

**Measured boundary (cninfo Q3 report, 2026-11-13)**: it does NOT work on dense financial
tables. That PDF places every table cell independently and interleaves decorative glyphs, so
grouping by y mixes columns and the output is unusable:

    111111134/////////1211111561111////1111 01234566666666666666
    中 董 芯 事 国 会 际 集 成 电 路 制 造 有 限 公 司

Use this for prose-shaped PDFs (reports, notices, policies). For dense tables keep the flat
extractor and rely on its long-digit tolerance, and do not cite short percentages that sit
flush against the next column.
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


import json
import re
import ssl
import sys
import urllib.request
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import research_pdf_text as base  # noqa: E402

UA = base.UA
TOKEN_RE = re.compile(
    rb"(?P<tm>[-\d.]+\s+[-\d.]+\s+[-\d.]+\s+[-\d.]+\s+(?P<x>[-\d.]+)\s+(?P<y>[-\d.]+)\s+Tm)"
    rb"|(?P<td>(?P<tdx>[-\d.]+)\s+(?P<tdy>[-\d.]+)\s+TD)"
    rb"|(?P<tl>[-\d.]+\s+TL)"
    rb"|(?P<tstar>T\*)"
    rb"|(?P<tj><(?P<hex>[0-9A-Fa-f]{2,})>\s*Tj)"
    rb"|(?P<bt>BT)"
    rb"|(?P<et>ET)",
)
GAP_THRESHOLD = 8.0     # points of horizontal gap that read as a column break
LINE_TOLERANCE = 2.0    # y distance within which two runs share a line


def load_bytes(source: str, max_bytes: int = 12_000_000) -> bytes:
    if re.match(r"^https?://", source, re.I):
        opener = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=ssl.create_default_context()))
        with opener.open(urllib.request.Request(source, headers={
                "User-Agent": UA, "Accept": "application/pdf,*/*"}), timeout=60) as resp:
            return resp.read(max_bytes)
    return Path(source).read_bytes()[:max_bytes]


def cmap_for(raw: bytes) -> dict[int, str]:
    objects = {int(n): body for n, body in base.OBJ_RE.findall(raw)}
    cmap: dict[int, str] = {}
    for _num, body in objects.items():
        ref = base.TOUNICODE_REF_RE.search(body)
        if not ref:
            continue
        stream = base.STREAM_RE.search(objects.get(int(ref.group(1)), b""))
        if not stream:
            continue
        data = base.inflate(stream.group(1)) or stream.group(1)
        cmap.update(base.parse_cmap(data))
    return cmap


def decode_hex(hex_bytes: bytes, cmap: dict[int, str]) -> str:
    try:
        cid_bytes = bytes.fromhex(hex_bytes.decode())
    except ValueError:
        return ""
    out = []
    for i in range(0, len(cid_bytes) - 1, 2):
        cid = (cid_bytes[i] << 8) | cid_bytes[i + 1]
        piece = cmap.get(cid)
        if piece:
            out.append(piece)
    return "".join(out)


def extract_layout(source: str, *, max_bytes: int = 12_000_000) -> dict:
    raw = load_bytes(source, max_bytes)
    if raw[:5] != b"%PDF-":
        return {"ok": False, "source": source, "error": "not_a_pdf"}
    cmap = cmap_for(raw)
    objects = {int(n): body for n, body in base.OBJ_RE.findall(raw)}

    runs: list[tuple[float, float, str]] = []   # (y, x, text)
    for _num, body in objects.items():
        stream = base.STREAM_RE.search(body)
        if not stream:
            continue
        data = base.inflate(stream.group(1))
        if not data or b"Tj" not in data:
            continue
        x = y = 0.0
        leading = 0.0
        current_line_y = None
        for match in TOKEN_RE.finditer(data):
            kind = match.lastgroup
            if match.group("tm"):
                x = float(match.group("x"))
                y = float(match.group("y"))
                current_line_y = y
            elif match.group("td"):
                x += float(match.group("tdx"))
                y -= float(match.group("tdy"))
            elif match.group("tl"):
                leading = float(match.group(0).split()[0])
            elif match.group("tstar"):
                y -= leading or 12.0
            elif match.group("tj"):
                text = decode_hex(match.group("hex"), cmap)
                if text:
                    runs.append((round(y, 1), x, text))
                    # advance x by an estimated width so same-line runs keep order
                    x += len(text) * 6.0

    if not runs:
        return {"ok": False, "source": source, "error": "no_text_runs",
                "cmap_entries": len(cmap)}

    # Group by line (y), then order by x and join with separators on wide gaps.
    runs.sort(key=lambda r: (-r[0], r[1]))
    lines: list[list[tuple[float, float, str]]] = []
    for y, x, text in runs:
        if lines and abs(lines[-1][0][0] - y) <= LINE_TOLERANCE:
            lines[-1].append((y, x, text))
        else:
            lines.append([(y, x, text)])

    rendered: list[str] = []
    for line in lines:
        line.sort(key=lambda r: r[1])
        parts: list[str] = []
        prev_end = None
        for _y, x, text in line:
            if prev_end is not None and x - prev_end > GAP_THRESHOLD:
                parts.append(" ")
            parts.append(text)
            prev_end = x + len(text) * 6.0
        rendered.append("".join(parts).strip())

    text = "\n".join(r for r in rendered if r)
    return {
        "ok": bool(text), "source": source, "lines": len([r for r in rendered if r]),
        "chars": len(text), "text": text[:400_000],
        "cmap_entries": len(cmap), "runs": len(runs),
        "extractor": "stdlib-identity-h-layout",
    }


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass
    import argparse
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = extract_layout(args.input)
    print(json.dumps(result, ensure_ascii=False, indent=2 if args.json else None))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
