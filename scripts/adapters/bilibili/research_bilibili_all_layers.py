"""Read all publicly exposed B站 danmaku layers for one video.

Joins the anonymous XML window, in-page segmented protobuf window, published
BAS/command packages discovered from DmWebViewReply metadata, and interactive
command danmaku (#VOTE#, #UP#, etc.) into one receipt with per-source hashes.
No login, cookie value, token, browser profile, CAPTCHA bypass or paid call.
Every result stays complete=false; counts are hints, not full-stream proof.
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
import urllib.parse
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import research_bilibili_comments as bc  # noqa: E402
import research_bilibili_danmaku_meta as meta  # noqa: E402
import research_bilibili_bas_package as bas  # noqa: E402
import research_bilibili_danmaku_xml as xmlsrc  # noqa: E402
import research_bilibili_danmaku_segments as seg  # noqa: E402

SCHEMA = "research-bilibili-all-layers-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def save(out: Path, name: str, raw: bytes) -> dict[str, Any]:
    path = out / name
    path.write_bytes(raw)
    return {"file": name, "bytes": len(raw), "sha256": sha(raw)}


def resolve_video(value: str, timeout: int) -> tuple[str | None, str | None, dict[str, Any]]:
    text = (value or "").strip()
    parsed = None
    if not text.isdigit():
        try:
            parsed = bc.parse_video_id(text)
        except ValueError:
            parsed = None
    key = None
    if parsed:
        key = parsed["kind"] + "=" + parsed["value"]
    elif text.isdigit():
        key = "cid=" + text
    if not key:
        return None, None, {}
    response = bc.api_get("https://api.bilibili.com/x/web-interface/view?" +
                          urllib.parse.urlencode([tuple(key.split("=", 1))]), timeout)
    body = response.get("json") or {}
    data = body.get("data") or {}
    receipt = {
        "api_code": body.get("code"), "http_status": response.get("http_status"),
        "raw_sha256": sha(json.dumps(body, ensure_ascii=False, sort_keys=True).encode("utf-8")),
    }
    cid = str(data.get("cid") or (text if text.isdigit() else ""))
    return (data.get("bvid") or None), (cid or None), receipt


def normalize_text(value: str) -> str:
    return " ".join(str(value or "").split())


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-danmaku-union-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)

    bvid, cid, view_receipt = resolve_video(args.input, args.timeout)
    if not cid:
        marker.write_text(json.dumps({"schema": SCHEMA, "status": "failed",
                                      "error": "video_or_cid_unresolved"}, ensure_ascii=False,
                                     indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "video_or_cid_unresolved"}, ensure_ascii=True))
        return 2

    receipts: dict[str, Any] = {"view": view_receipt}
    texts: dict[str, set[str]] = {"xml": set(), "segments": set(), "bas": set(),
                                  "interactive": set(), "expressions": set()}
    report: dict[str, Any] = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "input": args.input,
        "bvid": bvid, "oid": cid, "authentication": "none",
        "cookies_read": False, "tokens_read": False, "browser_profile_read": False,
        "challenge_solved": False, "identity_rotated": False, "automatic_retries": 0,
        "complete": False,
        "budget": {"max_nodes": args.max_nodes},
    }

    got = meta.fetch(cid, args.proxy, args.timeout)
    meta_receipt = save(out, "dm-web-view.bin", got["raw"])
    meta_receipt.update({"http_status": got["http_status"],
                         "final_url": meta.redact_url(got["final_url"])})
    receipts["meta"] = meta_receipt
    parsed = meta.parse(got["raw"])
    report["meta"] = {
        "count_hint": parsed.get("count_hint"),
        "segment_config": parsed.get("segment_config"),
        "special_danmaku_url_count": len(parsed.get("special_danmaku_urls") or []),
        "interactive_command_count": len(parsed.get("command_danmaku") or []),
        "expression_count": len(parsed.get("expressions") or []),
    }

    packages: list[dict[str, Any]] = []
    for index, url in enumerate(parsed.get("special_danmaku_urls") or [], 1):
        if not isinstance(url, str) or not url.startswith("http"):
            continue
        safe_url = url.replace("http://", "https://", 1)
        try:
            raw = bas.fetch(safe_url, args.proxy, args.timeout)
            row = save(out, f"bas-package-{index}.bin", raw)
            decoded = bas.parse(raw)
            decoded_receipt = save(
                out, f"bas-package-{index}.decoded.json",
                json.dumps(decoded, ensure_ascii=False, sort_keys=True).encode("utf-8"),
            )
            contents = [c for c in (item.get("bas_content") for item in decoded.get("commands") or [])
                        if isinstance(c, str) and c.strip()]
            texts["bas"].update(normalize_text(c) for c in contents if normalize_text(c))
            row.update({"url_redacted": bas.redact_url(safe_url),
                        "entries": decoded.get("entries"),
                        "command_count": len(decoded.get("commands") or []),
                        "contents_retained": len(contents),
                        "contents_sample": contents[:20],
                        "decoded_receipt": decoded_receipt})
        except Exception as exc:
            row = {"url_redacted": bas.redact_url(safe_url), "error": type(exc).__name__}
        packages.append(row)
    report["bas_packages"] = packages

    commands: list[dict[str, Any]] = []
    for command in parsed.get("command_danmaku") or []:
        if not isinstance(command, dict):
            continue
        title = command.get("title") or command.get("field_5")
        if title:
            texts["interactive"].add(normalize_text(title))
        commands.append({
            "command_type": command.get("command_type"),
            "title": title, "position_ms": command.get("position_ms"),
            "payload": command.get("payload"),
            "payload_parse_error": command.get("payload_parse_error"),
        })
    report["interactive_commands"] = commands

    expressions: list[dict[str, Any]] = []
    expression_icons: dict[str, dict[str, Any]] = {}
    for item in parsed.get("expressions") or []:
        if not isinstance(item, dict):
            continue
        variants = item.get("variants") or []
        icon = item.get("icon")
        icon_receipt = None
        if isinstance(icon, str) and icon.startswith("http") and icon not in expression_icons:
            try:
                icon_raw = bas.fetch(icon.replace("http://", "https://", 1),
                                     args.proxy, args.timeout)
                icon_receipt = save(out, f"expression-icon-{len(expression_icons) + 1}.png",
                                    icon_raw)
                icon_receipt["url_redacted"] = bas.redact_url(icon)
            except Exception as exc:
                icon_receipt = {"url_redacted": bas.redact_url(icon),
                                "error": type(exc).__name__}
            expression_icons[icon] = icon_receipt
        else:
            icon_receipt = expression_icons.get(icon) if isinstance(icon, str) else None
        expressions.append({
            "texts": item.get("texts") or [],
            "icon": icon,
            "icon_receipt": icon_receipt,
            "variants": variants[:10],
        })
        for value in item.get("texts") or []:
            if normalize_text(value):
                texts["expressions"].add(normalize_text(value))
    report["expressions"] = expressions

    endpoint = f"https://comment.bilibili.com/{cid}.xml"
    got_xml = xmlsrc.get(endpoint, args.proxy, args.timeout)
    xml_raw = xmlsrc.decode_body(got_xml["raw"], got_xml.get("encoding"))
    xml_rows_all = xmlsrc.parse_danmaku(xml_raw)
    xml_rows = xml_rows_all[:args.max_nodes]
    xml_receipt = save(out, "danmaku.xml", xml_raw)
    xml_receipt.update({
        "endpoint": endpoint, "http_status": got_xml.get("status"),
        "content_encoding": got_xml.get("encoding"),
        "compressed_bytes": len(got_xml["raw"]),
        "compressed_sha256": sha(got_xml["raw"]),
    })
    receipts["xml"] = xml_receipt
    texts["xml"].update(normalize_text(row["text"]) for row in xml_rows if normalize_text(row["text"]))
    report["xml"] = {
        "rows": len(xml_rows), "rows_available": len(xml_rows_all),
        "truncated_by_max_nodes": len(xml_rows_all) > len(xml_rows),
        "raw_sha256": xml_receipt["sha256"],
    }

    if getattr(args, "proxy", None):
        segment_raw = seg.run_browser(bvid or "", cid, args.timeout, args.proxy)
    else:
        segment_raw = seg.run_browser(bvid or "", cid, args.timeout)
    seg_receipt = save(out, "segments-browser.json",
                       json.dumps(segment_raw, ensure_ascii=False, sort_keys=True).encode("utf-8"))
    receipts["segments"] = seg_receipt
    seg_rows: list[dict[str, Any]] = []
    for value in segment_raw.get("texts") or []:
        text = value
        if isinstance(value, str) and value.startswith("["):
            try:
                decoded = json.loads(value)
                if isinstance(decoded, list) and len(decoded) > 4:
                    text = decoded[4]
            except ValueError:
                pass
        cleaned = normalize_text(text)
        if cleaned:
            seg_rows.append({"text": cleaned})
    texts["segments"].update(row["text"] for row in seg_rows)
    report["segments"] = {
        "error": segment_raw.get("error"),
        "segments_read": len(segment_raw.get("segments") or []),
        "messages_returned": segment_raw.get("total_messages"),
        "texts_returned": segment_raw.get("text_count"),
        "unique_texts_reported": segment_raw.get("unique_texts"),
        "danmaku_returned": len(seg_rows),
    }

    union: set[str] = set()
    for values in texts.values():
        union |= values
    all_ordered = sorted(values for values in union if values)
    ordered = all_ordered[:args.max_nodes]
    (out / "danmaku-union.txt").write_text("\n".join(ordered) + "\n", encoding="utf-8")
    (out / "danmaku-union-full.txt").write_text("\n".join(all_ordered) + "\n", encoding="utf-8")
    union_receipt = save(out, "danmaku-union.txt", (out / "danmaku-union.txt").read_bytes())
    full_union_receipt = save(out, "danmaku-union-full.txt",
                              (out / "danmaku-union-full.txt").read_bytes())
    report["union"] = {
        "unique_text_count": len(union),
        "returned_text_count": len(ordered),
        "truncated_by_max_nodes": len(all_ordered) > len(ordered),
        "by_source": {key: len(values) for key, values in texts.items()},
        "receipt": union_receipt,
        "full_receipt": full_union_receipt,
    }
    report["receipts"] = receipts
    report["limitations"] = [
        "Each source exposes a bounded anonymous window; unique text union is not a complete danmaku stream.",
        "BAS scripts are preserved as script text and bas_content; rendering effects are not reconstructed.",
        "Interactive commands carry site-provided payloads; no vote/submission action is performed.",
        "No login, cookie value, token, browser profile, CAPTCHA bypass or identity rotation is used.",
    ]
    marker.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "schema": SCHEMA, "bvid": bvid, "oid": cid,
        "count_hint": report["meta"]["count_hint"],
        "unique_text_count": report["union"]["unique_text_count"],
        "bas_packages": len(packages),
        "interactive_commands": len(commands),
        "xml_rows": len(xml_rows), "segment_texts": len(seg_rows),
        "complete": False,
    }, ensure_ascii=True))
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="BV/av/URL or numeric cid")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--max-nodes", type=int, default=50000)
    parser.add_argument("--proxy")
    args = parser.parse_args()
    raise SystemExit(run(args))


if __name__ == "__main__":
    main()
