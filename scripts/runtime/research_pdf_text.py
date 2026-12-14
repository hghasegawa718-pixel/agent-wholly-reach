#!/usr/bin/env python3
"""Extract text from CID-font PDFs using only the standard library.

Why this exists: financial reports and policy PDFs from cninfo / 巨潮 set
`/Encoding /Identity-H` with a `/ToUnicode` CMap, and store text as **hex** strings
(`<0401>Tj`), not `(literal) Tj`. Two consequences bit us in practice:

* a naive `(literal) Tj` regex finds zero text and reports "unreadable PDF" -- which is
  what happened first, and the wrong conclusion was "tool-ecosystem limitation";
* pypdf returns an empty string on these files, so `research_deep_doc` silently produced
  a 0-character document.

Both are fixable: Identity-H means each glyph is a 2-byte big-endian CID, and the CMap in
`/ToUnicode` maps CID -> UTF-16BE. This module does exactly that.

Usage:
    python research_pdf_text.py --input <url-or-path> [--max-bytes N] [--json]

Output envelope: {ok, source, pages, chars, text, fonts, cmap_entries, extractor}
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
import json
import re
import ssl
import sys
import urllib.request
import zlib
from pathlib import Path

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
OBJ_RE = re.compile(rb"(\d+)\s+0\s+obj(.*?)endobj", re.S)
STREAM_RE = re.compile(rb"stream\r?\n(.*?)\r?\nendstream", re.S)
TOUNICODE_REF_RE = re.compile(rb"/ToUnicode\s+(\d+)\s+0\s+R")
FONT_RE = re.compile(rb"/BaseFont\s*/([#\w+\-.]+)")
BFCHAR_RE = re.compile(rb"beginbfchar(.*?)endbfchar", re.S)
BFRANGE_RE = re.compile(rb"beginbfrange(.*?)endbfrange", re.S)
PAIR_RE = re.compile(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>")
RANGE_RE = re.compile(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>")
# Hex text-showing operators: <0401>Tj  and  [<0401> -20 <3883>] TJ
HEX_TJ_RE = re.compile(rb"<([0-9A-Fa-f]{2,})>\s*Tj")
HEX_ARRAY_TJ_RE = re.compile(rb"\[([^\]]{1,4000})\]\s*TJ")
# Two text-showing forms matter: hex CID (`<0401>Tj`, Identity-H fonts, typical of CJK
# financial PDFs) and literal strings (`(Hello) Tj`, standard Latin fonts, typical of arXiv
# and policy documents). Handling only the hex form made English papers extract to nothing
# but their arXiv watermark.
HEX_OR_LITERAL_TJ = rb"(?:<[0-9A-Fa-f]{2,}>\s*Tj|\((?:\\.|[^\\()])*\)\s*Tj|\[[^\]]{1,4000}\]\s*TJ)"
TEXT_OP_RE = re.compile(HEX_OR_LITERAL_TJ)

PDF_ESCAPES = {
    b"n": "\n", b"r": "\r", b"t": "\t", b"b": "\b", b"f": "\f",
    b"(": "(", b")": ")", b"\\": "\\",
}


def decode_literal(raw: bytes) -> str:
    """Decode a PDF literal string: `(...)` with backslash escapes and octal codes."""
    out = bytearray()
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i:i + 1]
        if ch != b"\\":
            out += ch
            i += 1
            continue
        i += 1
        if i >= n:
            break
        nxt = raw[i:i + 1]
        if nxt in PDF_ESCAPES:
            out += PDF_ESCAPES[nxt].encode()
            i += 1
            continue
        # Octal escape: up to three digits.
        octal = b""
        while i < n and len(octal) < 3 and raw[i:i + 1].isdigit():
            octal += raw[i:i + 1]
            i += 1
        if octal:
            try:
                out.append(int(octal, 8) & 0xFF)
            except ValueError:
                pass
            continue
        out += nxt
        i += 1
    return out.decode("latin-1", "replace")


def literal_texts(token: bytes) -> list[str]:
    """Literal strings inside one Tj / TJ operator."""
    if token.rstrip().endswith(b"TJ"):
        inner = LITERAL_ARRAY_RE.search(token)
        if not inner:
            return []
        found = []
        for lit in LITERAL_IN_ARRAY_RE.findall(inner.group(1)):
            found.append(decode_literal(lit[1:-1]))
        return found
    lit = LITERAL_TJ_RE.search(token)
    return [decode_literal(lit.group(0)[1:lit.group(0).rfind(b")")])] if lit else []

LITERAL_TJ_RE = re.compile(rb"\((?:\\.|[^\\()])*\)\s*Tj")
LITERAL_ARRAY_RE = re.compile(rb"\[([^\]]{1,4000})\]\s*TJ")
LITERAL_IN_ARRAY_RE = re.compile(rb"\((?:\\.|[^\\()])*\)")


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass


def load_source(source: str, max_bytes: int) -> bytes:
    if re.match(r"^https?://", source, re.I):
        opener = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=ssl.create_default_context()))
        with opener.open(urllib.request.Request(source, headers={
                "User-Agent": UA, "Accept": "application/pdf,*/*"}), timeout=60) as resp:
            return resp.read(max_bytes)
    return Path(source).read_bytes()[:max_bytes]


def inflate(chunk: bytes) -> bytes | None:
    try:
        return zlib.decompress(chunk)
    except zlib.error:
        try:
            return zlib.decompressobj().decompress(chunk)
        except zlib.error:
            return None


def parse_cmap(data: bytes) -> dict[int, str]:
    """CID -> text from beginbfchar / beginbfrange blocks."""
    mapping: dict[int, str] = {}

    def decode_utf16(hex_bytes: bytes) -> str:
        try:
            return bytes.fromhex(hex_bytes.decode()).decode("utf-16-be")
        except (ValueError, UnicodeDecodeError):
            return ""

    for block in BFCHAR_RE.findall(data):
        for src, dst in PAIR_RE.findall(block):
            try:
                cid = int(src, 16)
            except ValueError:
                continue
            text = decode_utf16(dst)
            if text:
                mapping[cid] = text

    for block in BFRANGE_RE.findall(data):
        for start, end, dst in RANGE_RE.findall(block):
            try:
                lo, hi = int(start, 16), int(end, 16)
                base = int(dst, 16)
            except ValueError:
                continue
            if hi < lo or hi - lo > 65535:
                continue
            for offset in range(hi - lo + 1):
                try:
                    mapping[lo + offset] = chr(base + offset)
                except (ValueError, OverflowError):
                    break
    return mapping


def extract(source: str, *, max_bytes: int = 12_000_000) -> dict:
    raw = load_source(source, max_bytes)
    if raw[:5] != b"%PDF-":
        return {"ok": False, "source": source, "error": "not_a_pdf",
                "head": raw[:40].decode("latin-1", "replace")}

    objects = {int(n): body for n, body in OBJ_RE.findall(raw)}
    fonts: dict[str, str] = {}
    cmap: dict[int, str] = {}
    cmap_objects: list[int] = []

    for num, body in objects.items():
        font = FONT_RE.search(body)
        ref = TOUNICODE_REF_RE.search(body)
        if not ref:
            continue
        if font:
            fonts[font.group(1).decode("latin-1", "replace")] = f"obj{num}"
        target = int(ref.group(1))
        cmap_objects.append(target)
        cmap_body = objects.get(target, b"")
        stream = STREAM_RE.search(cmap_body)
        if not stream:
            continue
        data = inflate(stream.group(1)) or stream.group(1)
        cmap.update(parse_cmap(data))

    # Walk every stream that contains text operators.
    page_texts: list[str] = []
    ops_seen = 0
    for num, body in objects.items():
        stream = STREAM_RE.search(body)
        if not stream:
            continue
        data = inflate(stream.group(1))
        if not data or not TEXT_OP_RE.search(data):
            continue
        ops_seen += len(TEXT_OP_RE.findall(data))
        pieces: list[str] = []
        # Preserve order by walking the operators as they appear.
        for match in TEXT_OP_RE.finditer(data):
            token = match.group(0)
            if token.endswith(b"Tj"):
                hexes = HEX_TJ_RE.findall(token)
            else:
                inner = HEX_ARRAY_TJ_RE.search(token)
                hexes = re.findall(rb"<([0-9A-Fa-f]{2,})>", inner.group(1)) if inner else []
            if not hexes:
                # No hex CID here: the operator carries literal strings (Latin fonts).
                for lit in literal_texts(token):
                    if lit:
                        pieces.append(lit)
                continue
            for hex_bytes in hexes:
                try:
                    cid_bytes = bytes.fromhex(hex_bytes.decode())
                except ValueError:
                    continue
                # Identity-H: 2 bytes per glyph, big endian.
                for i in range(0, len(cid_bytes) - 1, 2):
                    cid = (cid_bytes[i] << 8) | cid_bytes[i + 1]
                    piece = cmap.get(cid)
                    if piece:
                        pieces.append(piece)
        text = "".join(pieces).strip()
        if text:
            page_texts.append(text)

    text = "\n".join(page_texts)
    return {
        "ok": bool(text),
        "source": source,
        "pages": len(page_texts),
        "chars": len(text),
        "text": text[:400_000],
        "fonts": sorted(fonts),
        "cmap_entries": len(cmap),
        "cmap_objects": cmap_objects[:8],
        "text_operators": ops_seen,
        "extractor": "stdlib-identity-h",
        "bytes": len(raw),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", required=True, help="PDF URL or local path")
    parser.add_argument("--max-bytes", type=int, default=12_000_000)
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_stdio()
    args = build_parser().parse_args(argv)
    result = extract(args.input, max_bytes=args.max_bytes)
    print(json.dumps(result, ensure_ascii=False, indent=2 if args.json else None))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())


def extract_from_bytes(raw: bytes, *, source: str = "<bytes>", max_bytes: int = 12_000_000) -> dict:
    """Same as extract() but for bytes already in hand (used by the fetch ladder)."""
    if raw[:5] != b"%PDF-":
        return {"ok": False, "source": source, "error": "not_a_pdf"}
    objects = {int(n): body for n, body in OBJ_RE.findall(raw)}
    fonts: dict[str, str] = {}
    cmap: dict[int, str] = {}
    cmap_objects: list[int] = []
    for num, body in objects.items():
        font = FONT_RE.search(body)
        ref = TOUNICODE_REF_RE.search(body)
        if not ref:
            continue
        if font:
            fonts[font.group(1).decode("latin-1", "replace")] = f"obj{num}"
        target = int(ref.group(1))
        cmap_objects.append(target)
        stream = STREAM_RE.search(objects.get(target, b""))
        if not stream:
            continue
        data = inflate(stream.group(1)) or stream.group(1)
        cmap.update(parse_cmap(data))
    page_texts: list[str] = []
    ops_seen = 0
    for num, body in objects.items():
        stream = STREAM_RE.search(body)
        if not stream:
            continue
        data = inflate(stream.group(1))
        if not data or not TEXT_OP_RE.search(data):
            continue
        ops_seen += len(TEXT_OP_RE.findall(data))
        pieces: list[str] = []
        for match in TEXT_OP_RE.finditer(data):
            token = match.group(0)
            if token.endswith(b"Tj"):
                hexes = HEX_TJ_RE.findall(token)
            else:
                inner = HEX_ARRAY_TJ_RE.search(token)
                hexes = re.findall(rb"<([0-9A-Fa-f]{2,})>", inner.group(1)) if inner else []
            if not hexes:
                # No hex CID here: the operator carries literal strings (Latin fonts).
                for lit in literal_texts(token):
                    if lit:
                        pieces.append(lit)
                continue
            for hex_bytes in hexes:
                try:
                    cid_bytes = bytes.fromhex(hex_bytes.decode())
                except ValueError:
                    continue
                for i in range(0, len(cid_bytes) - 1, 2):
                    cid = (cid_bytes[i] << 8) | cid_bytes[i + 1]
                    piece = cmap.get(cid)
                    if piece:
                        pieces.append(piece)
        text = "".join(pieces).strip()
        if text:
            page_texts.append(text)
    text = "\n".join(page_texts)
    return {"ok": bool(text), "source": source, "pages": len(page_texts),
            "chars": len(text), "text": text[:400_000], "fonts": sorted(fonts),
            "cmap_entries": len(cmap), "cmap_objects": cmap_objects[:8],
            "text_operators": ops_seen, "extractor": "stdlib-identity-h",
            "bytes": len(raw)}
