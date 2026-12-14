"""Build a B站 danmaku corpus from saved anonymous layer receipts.

No network and no login material are used. The script reads already retained
XML/protobuf/browser receipts, deduplicates by normalized text and by layer
identity where available, and writes a corpus plus a bounded JSON receipt.
Counts from the video view endpoint are hints, never coverage.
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
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import research_bilibili_danmaku_xml as xmlsrc  # noqa: E402
import research_bilibili_danmaku_direct_segments as ds  # noqa: E402

SCHEMA = "research-bilibili-danmaku-corpus-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def norm(value: Any) -> str:
    return " ".join(str(value or "").split())


def parse_xml(path: Path) -> tuple[list[dict[str, str]], dict[str, Any]]:
    raw = path.read_bytes()
    rows = xmlsrc.parse_danmaku(raw)
    out: list[dict[str, str]] = []
    dmid_set: set[str] = set()
    for row in rows:
        text = norm(row.get("text"))
        if not text:
            continue
        parts = str(row.get("time") or "").split(",")
        dmid = parts[7] if len(parts) > 7 else ""
        if dmid:
            dmid_set.add(dmid)
        out.append({"dmid": dmid, "text": text})
    receipt = {
        "file": path.name, "bytes": len(raw), "sha256": sha(raw),
        "rows": len(rows), "unique_dmids": len(dmid_set),
        "unique_texts": len({row["text"] for row in out}),
    }
    return out, receipt


def parse_wbi_app(directory: Path) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    out: list[dict[str, str]] = []
    files: list[dict[str, Any]] = []
    for path in sorted(directory.glob("*.bin")):
        raw = path.read_bytes()
        if len(raw) < 100:
            continue
        messages = ds.messages(raw)
        files.append({
            "file": path.name, "bytes": len(raw), "sha256": sha(raw),
            "messages": len(messages),
        })
        for message in messages:
            text = norm(message.get("text"))
            if text:
                out.append({"id": "bytes:" + message["bytes_sha256"], "text": text})
    return out, files


def parse_browser(path: Path) -> tuple[list[str], dict[str, Any]]:
    raw = path.read_bytes()
    body = json.loads(raw.decode("utf-8"))
    texts: list[str] = []
    for value in body.get("texts") or []:
        text = value
        if isinstance(value, str) and value.startswith("["):
            try:
                decoded = json.loads(value)
                if isinstance(decoded, list) and len(decoded) > 4:
                    text = decoded[4]
            except ValueError:
                pass
        cleaned = norm(text)
        if cleaned:
            texts.append(cleaned)
    receipt = {
        "file": path.name, "bytes": len(raw), "sha256": sha(raw),
        "texts": len(texts), "unique_texts": len(set(texts)),
        "segments_read": len(body.get("segments") or []),
        "error": body.get("error"),
    }
    return texts, receipt


def run(args: argparse.Namespace) -> int:
    all_dir = Path(args.all_layers_dir).resolve()
    wbi_dir = Path(args.wbi_app_dir).resolve()
    out = Path(args.output_dir).resolve()
    marker = out / "danmaku-corpus-result.json"
    if marker.exists() and not args.overwrite:
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_already_consumed"}, ensure_ascii=True))
        return 2
    xml_path = all_dir / "danmaku.xml"
    browser_path = all_dir / "segments-browser.json"
    layers_path = all_dir / "bilibili-danmaku-union-result.json"
    for required in (xml_path, browser_path, layers_path):
        if not required.exists():
            print(json.dumps({"schema": SCHEMA, "ok": False,
                              "error": "required_receipt_missing", "file": required.name},
                             ensure_ascii=True))
            return 2
    out.mkdir(parents=True, exist_ok=True)

    layers = json.loads(layers_path.read_text(encoding="utf-8"))
    xml_rows, xml_receipt = parse_xml(xml_path)
    wbi_rows, wbi_files = parse_wbi_app(wbi_dir)
    browser_rows, browser_receipt = parse_browser(browser_path)

    interactive = [norm(row.get("title")) for row in layers.get("interactive_commands") or []
                   if norm(row.get("title"))]
    expressions: list[str] = []
    for item in layers.get("expressions") or []:
        expressions.extend(norm(value) for value in item.get("texts") or [] if norm(value))

    all_texts = [row["text"] for row in xml_rows]
    all_texts.extend(row["text"] for row in wbi_rows)
    all_texts.extend(browser_rows)
    all_texts.extend(interactive)
    all_texts.extend(expressions)
    union = sorted(set(all_texts))
    corpus_path = out / "danmaku-corpus.txt"
    corpus_path.write_text("\n".join(union) + "\n", encoding="utf-8")

    identities = {row["dmid"] for row in xml_rows if row["dmid"]}
    identities.update(row["id"] for row in wbi_rows if row.get("id"))
    result = {
        "schema": SCHEMA, "generated_at": utc_now(),
        "bvid": layers.get("bvid"), "oid": layers.get("oid"),
        "sources": {
            "all_layers_result": {"file": layers_path.name,
                                  "sha256": sha(layers_path.read_bytes())},
            "xml": xml_receipt, "wbi_app": {"files": wbi_files,
                                            "messages": len(wbi_rows),
                                            "unique_identities": len({row.get("id") for row in wbi_rows if row.get("id")}),
                                            "unique_texts": len({row["text"] for row in wbi_rows})},
            "browser_segments": browser_receipt,
        },
        "counts": {
            "raw_observations": len(all_texts),
            "union_unique_texts": len(union),
            "union_unique_identities": len(identities),
            "interactive_commands": len(interactive),
            "expressions": len(set(expressions)),
            "hinted_count": (layers.get("meta") or {}).get("count_hint"),
            "view_hint": (layers.get("receipts") or {}).get("view", {}).get("api_code"),
            "complete": False,
        },
        "corpus": {"file": corpus_path.name, "bytes": corpus_path.stat().st_size,
                   "sha256": sha(corpus_path.read_bytes())},
        "authentication": "none",
        "cookies_read": False, "tokens_read": False, "browser_profile_read": False,
        "challenge_solved": False, "identity_rotated": False,
        "automatic_retries": 0, "complete": False,
        "limitations": [
            "Sources are bounded anonymous public windows; the union is not a complete danmaku tree.",
            "Count hints from view/meta endpoints include duplicates and hidden layers and are never coverage.",
            "XML dmid identities and protobuf byte identities are counted separately from normalized text.",
            "No login, Cookie value, token, browser profile, CAPTCHA bypass or identity rotation is used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "bvid": result["bvid"], "oid": result["oid"],
                      "raw_observations": result["counts"]["raw_observations"],
                      "union_unique_texts": result["counts"]["union_unique_texts"],
                      "union_unique_identities": result["counts"]["union_unique_identities"],
                      "hinted": result["counts"]["hinted_count"], "complete": False},
                     ensure_ascii=True))
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all-layers-dir", required=True)
    parser.add_argument("--wbi-app-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--overwrite", action="store_true")
    raise SystemExit(run(parser.parse_args()))


if __name__ == "__main__":
    main()
