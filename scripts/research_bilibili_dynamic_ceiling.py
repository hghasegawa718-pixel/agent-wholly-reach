"""Reproducible anonymous-ceiling probe for one Bilibili dynamic comment tree.

It keeps the server-issued next_offset cursor opaque (hashed on disk), walks a
bounded window, and records first-page probes for sorting/page-size/type and
legacy endpoints. No login, cookie, token, browser profile, CAPTCHA bypass,
identity rotation or automatic retry. Hinted all_count is never coverage.
"""
from __future__ import annotations
import argparse, base64, datetime, hashlib, json, sys, time, urllib.parse
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import research_bilibili_comments as bc  # noqa: E402
import research_bilibili_wbi_comments as wbi  # noqa: E402

SCHEMA = "research-bilibili-dynamic-ceiling-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(value: bytes | str) -> str:
    raw = value.encode("utf-8") if isinstance(value, str) else value
    return hashlib.sha256(raw).hexdigest()


def varint(number: int) -> bytes:
    out = bytearray()
    while True:
        byte = number & 127
        number >>= 7
        out.append(byte | (128 if number else 0))
        if not number:
            return bytes(out)


def read_varint(raw: bytes, start: int) -> tuple[int, int]:
    value = 0
    shift = 0
    index = start
    while True:
        byte = raw[index]
        index += 1
        value |= (byte & 127) << shift
        shift += 7
        if not byte & 128:
            return value, index


def parse_fields(raw: bytes) -> list[tuple[int, int | bytes]]:
    fields: list[tuple[int, int | bytes]] = []
    index = 0
    while index < len(raw):
        tag, index = read_varint(raw, index)
        number, wire = tag >> 3, tag & 7
        if wire == 0:
            value, index = read_varint(raw, index)
            fields.append((number, value))
        elif wire == 2:
            length, index = read_varint(raw, index)
            fields.append((number, raw[index:index + length]))
            index += length
        else:
            break
    return fields


def encode_fields(fields: list[tuple[int, int | bytes]]) -> bytes:
    out = bytearray()
    for number, value in fields:
        if isinstance(value, int):
            out += varint(number << 3) + varint(value)
        else:
            out += varint((number << 3) | 2) + varint(len(value)) + value
    return bytes(out)


def mutated_cursor(offset: str, page: int) -> str | None:
    """Rebuild a public cursor with a different page field; may be rejected."""
    try:
        fields = parse_fields(base64.b64decode(offset))
        return base64.b64encode(encode_fields(
            [(number, value) for number, value in fields if number != 4]
            + [(4, varint(page))])).decode("ascii")
    except Exception:
        return None


def signed_url(params: dict[str, Any], mixin: str) -> str:
    return "https://api.bilibili.com/x/v2/reply/wbi/main?" + urllib.parse.urlencode(
        wbi.wbi_sign(params, mixin))


def ids_of(data: dict[str, Any]) -> set[str]:
    result: set[str] = set()
    for key in ("replies", "top", "top_replies", "hots"):
        value = data.get(key) or []
        if isinstance(value, dict):
            value = [value]
        for row in value:
            if isinstance(row, dict) and row.get("rpid"):
                result.add(str(row["rpid"]))
    return result


def save_raw(out: Path, name: str, response: dict[str, Any]) -> tuple[str, int]:
    raw = json.dumps(response.get("json") or {}, ensure_ascii=False, sort_keys=True).encode("utf-8")
    (out / name).write_bytes(raw)
    return sha(raw), len(raw)


def first_probes(args: argparse.Namespace, mixin: str, out: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    combos: list[tuple[str, dict[str, Any], str]] = []
    for mode in (2, 3):
        for ps in (20, 30, 50):
            combos.append((f"wbi-m{mode}-p{ps}", {
                "type": args.reply_type, "oid": args.oid, "mode": mode,
                "ps": ps, "web_location": 1315875, "plat": 1,
            }, "signed"))
    for reply_type, oid in ((17, args.oid), (11, args.dynamic_id), (17, args.dynamic_id)):
        combos.append((f"wbi-t{reply_type}-oid{oid}", {
            "type": reply_type, "oid": oid, "mode": 3,
            "ps": 20, "web_location": 1315875, "plat": 1,
        }, "signed"))
    combos.append(("legacy-reply", {
        "type": args.reply_type, "oid": args.oid, "pn": 1, "ps": 20, "sort": 2,
    }, "https://api.bilibili.com/x/v2/reply?"))
    combos.append(("legacy-main", {
        "type": args.reply_type, "oid": args.oid, "mode": 3, "next": 0, "ps": 20,
    }, "https://api.bilibili.com/x/v2/reply/main?"))
    combos.append(("reply-search", {
        "type": args.reply_type, "oid": args.oid, "keyword": "a", "pn": 1, "ps": 20,
    }, "https://api.bilibili.com/x/v2/reply/search?"))
    for name, params, target in combos:
        url = signed_url(params, mixin) if target == "signed" else target + urllib.parse.urlencode(params)
        response = bc.api_get(url, args.timeout)
        digest, size = save_raw(out, "probe-" + name + ".json", response)
        body = response.get("json") or {}
        data = body.get("data") or {}
        cursor = data.get("cursor") or {}
        rows.append({
            "probe": name, "http_status": response.get("http_status"),
            "api_code": body.get("code"), "api_message_hash": sha(str(body.get("message")))[:16],
            "reply_count": len(data.get("replies") or []),
            "unique_ids": len(ids_of(data)),
            "hinted_count": cursor.get("all_count") or (data.get("page") or {}).get("count"),
            "is_end": cursor.get("is_end"), "raw_sha256": digest, "raw_bytes": size,
        })
    return rows


def walk(args: argparse.Namespace, mixin: str, out: Path) -> tuple[dict[str, Any], str | None]:
    offset: str | None = None
    seen: set[str] = set()
    found: set[str] = set()
    pages: list[dict[str, Any]] = []
    stop = "max_pages"
    last_offset: str | None = None
    for index in range(1, args.pages + 1):
        if index > 1 and args.pause_seconds:
            time.sleep(args.pause_seconds)
        params: dict[str, Any] = {
            "type": args.reply_type, "oid": args.oid, "mode": args.mode,
            "ps": args.ps, "web_location": 1315875, "plat": 1,
        }
        if offset:
            params["pagination_str"] = json.dumps({"offset": offset}, separators=(",", ":"))
        response = bc.api_get(signed_url(params, mixin), args.timeout)
        digest, size = save_raw(out, f"page-{index:04d}.json", response)
        body = response.get("json") or {}
        data = body.get("data") or {}
        cursor = data.get("cursor") or {}
        found |= ids_of(data)
        next_offset = (cursor.get("pagination_reply") or {}).get("next_offset")
        if next_offset:
            last_offset = next_offset
        pages.append({
            "page": index, "http_status": response.get("http_status"),
            "api_code": body.get("code"), "raw_sha256": digest, "raw_bytes": size,
            "reply_count": len(data.get("replies") or []), "unique_so_far": len(found),
            "is_end": cursor.get("is_end"),
            "cursor_sha256": sha(next_offset) if next_offset else None,
        })
        if body.get("code") not in (0, None) or not next_offset or cursor.get("is_end") is True:
            stop = "api_error" if body.get("code") not in (0, None) else (
                "no_next_offset" if not next_offset else "is_end")
            break
        if next_offset in seen:
            stop = "repeated_cursor"
            break
        seen.add(next_offset)
        offset = next_offset
    return {"pages_read": len(pages), "stop_reason": stop,
            "unique_id_count": len(found), "pages": pages}, last_offset


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "dynamic-ceiling-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    nav = bc.api_get("https://api.bilibili.com/x/web-interface/nav", args.timeout)
    mixin = wbi.wbi_mixin_key(nav.get("json"))
    if not mixin:
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "public_nav_mixin_unavailable"}))
        return 2
    probes = first_probes(args, mixin, out)
    walked, last_offset = walk(args, mixin, out)
    mutation: dict[str, Any] = {"attempted": False}
    if last_offset:
        changed = mutated_cursor(last_offset, 108)
        mutation["attempted"] = changed is not None
        if changed:
            params = {
                "type": args.reply_type, "oid": args.oid, "mode": args.mode,
                "ps": args.ps, "web_location": 1315875, "plat": 1,
                "pagination_str": json.dumps({"offset": changed}, separators=(",", ":")),
            }
            response = bc.api_get(signed_url(params, mixin), args.timeout)
            digest, size = save_raw(out, "probe-mutated-cursor.json", response)
            body = response.get("json") or {}
            cursor = (body.get("data") or {}).get("cursor") or {}
            mutation.update({
                "http_status": response.get("http_status"), "api_code": body.get("code"),
                "reply_count": len((body.get("data") or {}).get("replies") or []),
                "server_next": cursor.get("next"), "is_end": cursor.get("is_end"),
                "raw_sha256": digest, "raw_bytes": size,
            })
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "oid": args.oid,
        "dynamic_id": args.dynamic_id, "reply_type": args.reply_type,
        "mode": args.mode, "page_size": args.ps, "walk": walked,
        "first_page_probes": probes, "mutated_cursor": mutation,
        "complete": False, "authentication": "none", "cookies_read": False,
        "tokens_read": False, "browser_profile_read": False,
        "challenge_solved": False, "identity_rotated": False,
        "automatic_retries": 0,
        "limitations": [
            "A hinted all_count is a server claim, not evidence of coverage.",
            "The next_offset cursor is server issued and hashed before disk; manual mutation is recorded but not treated as valid pagination.",
            "One bounded anonymous window on one dynamic; no full tree is claimed.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "unique_id_count": walked["unique_id_count"],
                      "pages_read": walked["pages_read"], "stop_reason": walked["stop_reason"],
                      "probe_count": len(probes), "complete": False}, ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oid", type=int, default=411665573)
    parser.add_argument("--dynamic-id", type=int, default=1256741885056122905)
    parser.add_argument("--reply-type", type=int, default=11)
    parser.add_argument("--mode", type=int, default=3, choices=(2, 3))
    parser.add_argument("--ps", type=int, default=20)
    parser.add_argument("--pages", type=int, default=120)
    parser.add_argument("--timeout", type=int, default=15)
    parser.add_argument("--pause-seconds", type=float, default=0.1)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args(argv)
    if not 1 <= args.pages <= 300 or not 0 <= args.pause_seconds <= 5:
        raise ValueError("invalid_pages_or_pause")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
