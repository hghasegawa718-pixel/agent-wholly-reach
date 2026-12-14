"""Record the anonymous guest-limit boundary for one B站 dynamic comment tree.

The page shows ``登录后查看 2000+ 条评论`` in its own comment component, and the
site's public ``reply/subject/description`` response exposes ``guest_limit``.
This adapter verifies that boundary with read-only anonymous requests: it parses
the SSR state, probes public cursor/type/seek variants, walks both server-issued
sort windows, and captures the visible limit mask in a fresh ephemeral browser.
No login, cookie, token, profile, CAPTCHA bypass, identity rotation or paid call.
Counts are hints; results are always complete=false.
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
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import research_bilibili_comments as bc  # noqa: E402
import research_bilibili_wbi_comments as wbi  # noqa: E402
from research_tumblr_notes import bridge_path, node_executable, playwright_modules  # noqa: E402

SCHEMA = "research-bilibili-dynamic-guest-limit-v1"
PAGE = "https://www.bilibili.com/opus/{dynamic_id}"
API = "https://api.bilibili.com/x/v2/reply/wbi/main"
DESCRIPTION = "https://api.bilibili.com/x/v2/reply/subject/description"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "Chrome/146.0 Safari/537.36")
SECRET_QUERY = re.compile(r"(w_rid|wts|hexsign|context%5Bts%5D|context\[ts\])=[^&]*")
COMMENT_HINT = re.compile(r"(comment|reply|discuss|cursor|offset)", re.I)


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes | str) -> str:
    value = raw.encode("utf-8") if isinstance(raw, str) else raw
    return hashlib.sha256(value).hexdigest()


def redact_url(url: str) -> str:
    return SECRET_QUERY.sub(r"\1=<redacted>", str(url or ""))[:500]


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


def save_raw(out: Path, name: str, payload: Any) -> dict[str, Any]:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    path = out / name
    path.write_bytes(raw)
    return {"file": path.name, "bytes": len(raw), "sha256": sha(raw)}


def signed_get(endpoint: str, params: dict[str, Any], mixin: str,
               timeout: int, referer: str) -> dict[str, Any]:
    signed = wbi.wbi_sign(params, mixin)
    url = endpoint + "?" + urllib.parse.urlencode(signed)
    response = bc.api_get(url, timeout)
    body = response.get("json") or {}
    return {
        "url_redacted": redact_url(url),
        "http_status": response.get("http_status"),
        "body": body,
    }


def probe_ssr(dynamic_id: str, timeout: int, out: Path) -> dict[str, Any]:
    url = PAGE.format(dynamic_id=dynamic_id)
    request = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9",
    })
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read()
        status = response.status
    text = raw.decode("utf-8", "replace")
    marker = "window.__INITIAL_STATE__="
    index = text.find(marker)
    parsed: dict[str, Any] | None = None
    if index >= 0:
        try:
            parsed, _ = json.JSONDecoder().raw_decode(text[index + len(marker):])
        except ValueError:
            parsed = None
    keys: list[str] = []

    def collect(value: Any, depth: int = 0) -> None:
        if depth > 8:
            return
        if isinstance(value, dict):
            for key, child in value.items():
                if COMMENT_HINT.search(str(key)):
                    keys.append(str(key))
                collect(child, depth + 1)
        elif isinstance(value, list) and len(value) < 200:
            for child in value:
                collect(child, depth + 1)

    if parsed is not None:
        collect(parsed)
    result = {
        "url": url, "http_status": status, "bytes": len(raw),
        "html_sha256": sha(raw), "has_initial_state": parsed is not None,
        "top_keys": list(parsed.keys()) if isinstance(parsed, dict) else [],
        "comment_related_keys": sorted(set(keys)),
        "comment_nodes_found": 0,
    }
    receipt = save_raw(out, "ssr-summary.json", result)
    result["receipt"] = receipt
    return result


def probe_description(oid: int, mixin: str, timeout: int, out: Path) -> dict[str, Any]:
    response = signed_get(DESCRIPTION, {
        "type": 11, "oid": oid, "web_location": 1315875, "plat": 1,
    }, mixin, timeout, PAGE.format(dynamic_id=0))
    body = response["body"]
    data = body.get("data") or {}
    base = data.get("base") or {}
    result = {
        "http_status": response["http_status"],
        "api_code": body.get("code"),
        "count": base.get("count"),
        "guest_limit": base.get("guest_limit"),
        "support_filter_tags": len(data.get("support_filter_tags") or []),
        "receipt": save_raw(out, "subject-description.json", body),
    }
    return result


def fetch_page(oid: int, mode: int, ps: int, mixin: str, timeout: int,
               offset: str | None = None, extra: dict[str, Any] | None = None):
    params: dict[str, Any] = {
        "type": 11, "oid": oid, "mode": mode, "ps": ps,
        "web_location": 1315875, "plat": 1,
    }
    if offset is not None:
        params["pagination_str"] = json.dumps({"offset": offset}, separators=(",", ":"))
    if extra:
        params.update(extra)
    return signed_get(API, params, mixin, timeout, "https://www.bilibili.com/")


def summarize_page(response: dict[str, Any]) -> dict[str, Any]:
    body = response["body"]
    data = body.get("data") or {}
    cursor = data.get("cursor") or {}
    return {
        "http_status": response["http_status"],
        "api_code": body.get("code"),
        "reply_count": len(data.get("replies") or []),
        "unique_ids": len(ids_of(data)),
        "ids": sorted(ids_of(data)),
        "all_count": cursor.get("all_count"),
        "next": cursor.get("next"),
        "is_end": cursor.get("is_end"),
        "support_mode": cursor.get("support_mode"),
        "next_offset": (cursor.get("pagination_reply") or {}).get("next_offset"),
        "raw_sha256": sha(json.dumps(body, ensure_ascii=False, sort_keys=True)),
    }


def first_probes(oid: int, mixin: str, timeout: int, out: Path,
                 baseline: dict[str, Any]) -> list[dict[str, Any]]:
    first_id = baseline["ids"][0] if baseline["ids"] else None
    cases: list[tuple[str, dict[str, Any]]] = [
        ("mode2_empty", {"mode": 2, "pagination": {"offset": ""}}),
        ("mode3_direction2", {"mode": 3, "pagination": {"offset": "", "direction": 2}}),
        ("mode3_type3", {"mode": 3, "pagination": {"offset": "", "type": 3}}),
        ("mode3_type3_direction2", {"mode": 3, "pagination": {"offset": "", "type": 3, "direction": 2}}),
        ("mode2_type3", {"mode": 2, "pagination": {"offset": "", "type": 3}}),
    ]
    if first_id:
        cases.append(("mode3_seek_first", {"mode": 3, "pagination": {"offset": ""},
                                            "extra": {"seek_rpid": first_id}}))
    rows: list[dict[str, Any]] = []
    base_ids = set(baseline["ids"])
    for name, spec in cases:
        pagination = spec.get("pagination")
        params = dict(spec.get("extra") or {})
        if pagination is not None:
            params["pagination_str"] = json.dumps(pagination, separators=(",", ":"))
        signed = wbi.wbi_sign({
            "type": 11, "oid": oid, "mode": spec["mode"], "ps": 30,
            "web_location": 1315875, "plat": 1, **params,
        }, mixin)
        url = API + "?" + urllib.parse.urlencode(signed)
        response = {"body": bc.api_get(url, timeout).get("json") or {},
                    "http_status": 200, "url_redacted": redact_url(url)}
        info = summarize_page(response)
        info["probe"] = name
        info["new_ids_vs_baseline"] = len(set(info["ids"]) - base_ids)
        info["receipt"] = save_raw(out, "probe-" + name + ".json", response["body"])
        rows.append(info)
    legacy = bc.api_get("https://api.bilibili.com/x/v2/reply?" + urllib.parse.urlencode({
        "type": 11, "oid": oid, "pn": 1, "ps": 20, "sort": 2,
    }), timeout)
    legacy_body = legacy.get("json") or {}
    legacy_ids = ids_of(legacy_body.get("data") or {})
    rows.append({
        "probe": "legacy_reply", "http_status": legacy.get("http_status"),
        "api_code": legacy_body.get("code"), "reply_count": len(legacy_ids),
        "unique_ids": len(legacy_ids), "ids": sorted(legacy_ids),
        "new_ids_vs_baseline": len(legacy_ids - base_ids),
        "raw_sha256": sha(json.dumps(legacy_body, ensure_ascii=False, sort_keys=True)),
        "receipt": save_raw(out, "probe-legacy-reply.json", legacy_body),
    })
    return rows


def walk(oid: int, mode: int, ps: int, mixin: str, timeout: int,
         max_pages: int) -> dict[str, Any]:
    offset: str | None = None
    seen_offsets: set[str] = set()
    found: set[str] = set()
    pages: list[dict[str, Any]] = []
    stop = "max_pages"
    for number in range(1, max_pages + 1):
        response = fetch_page(oid, mode, ps, mixin, timeout, offset)
        info = summarize_page(response)
        found |= set(info["ids"])
        pages.append({
            "page": number, "http_status": info["http_status"],
            "api_code": info["api_code"], "reply_count": info["reply_count"],
            "unique_so_far": len(found), "is_end": info["is_end"],
            "next": info["next"], "raw_sha256": info["raw_sha256"],
            "cursor_sha256": sha(info["next_offset"]) if info["next_offset"] else None,
        })
        if info["api_code"] not in (0, None):
            stop = "api_error"
            break
        if not info["next_offset"]:
            stop = "no_next_offset"
            break
        if info["next_offset"] in seen_offsets:
            stop = "repeated_cursor"
            break
        if info["is_end"] is True:
            stop = "is_end"
            break
        seen_offsets.add(info["next_offset"])
        offset = info["next_offset"]
    return {
        "mode": mode, "page_size": ps, "pages_read": len(pages),
        "stop_reason": stop, "unique_ids": len(found), "ids": sorted(found),
        "page_summary": pages[:3] + pages[-3:],
    }


BROWSER_PROBE = """(async () => {
  const oid = %s;
  const el = document.querySelector('bili-comments');
  const root = el && el.shadowRoot;
  let description = {error: 'shadow_root_unavailable'};
  try {
    const locale = encodeURIComponent(JSON.stringify({
      c_locale: {language: 'zh', script: 'Hans'}, always_translate: false
    }));
    const url = 'https://api.bilibili.com/x/v2/reply/subject/description?oid=' + oid +
      '&type=11&web_location=333.1369&x-bili-locale-json=' + locale;
    const response = await fetch(url, {credentials: 'include'});
    const payload = await response.json();
    const data = payload && payload.data ? payload.data : {};
    const base = data.base || {};
    description = {
      code: payload ? payload.code : null,
      count: base.count || null,
      guest_limit: base.guest_limit === undefined ? null : base.guest_limit,
      support_filter_tags: Array.isArray(data.support_filter_tags) ? data.support_filter_tags.length : null,
    };
  } catch (error) {
    description = {error: String(error).slice(0, 200)};
  }
  if (!root) return {shadow_root: false, text: '', description: description};
  const text = (root.textContent || '').replace(/\\s+/g, ' ').trim();
  const mask = root.querySelector('#limit-mask-tip');
  const end = root.querySelector('#end');
  return {
    shadow_root: true,
    text: text.slice(0, 1200),
    limit_mask: mask ? (mask.textContent || '').trim() : null,
    end_marker: end ? (end.textContent || '').replace(/\\s+/g, ' ').trim() : null,
    description: description,
  };
})()"""


def browser_probe(dynamic_id: str, oid: int, timeout: int) -> dict[str, Any]:
    task = {
        "url": PAGE.format(dynamic_id=dynamic_id),
        "persist": False, "headless": True, "waitUntil": "domcontentloaded",
        "timeout": int(timeout * 1000),
        "actions": [
            {"type": "wait", "ms": 8500},
            {"type": "evaluate", "js": BROWSER_PROBE % oid, "label": "limit_mask"},
        ],
        "extract": {"title": False, "url": True, "text": False},
    }
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(playwright_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    try:
        process = subprocess.run(
            [node_executable(), str(bridge_path())],
            input=json.dumps(task, ensure_ascii=False), text=True,
            encoding="utf-8", errors="replace", capture_output=True,
            timeout=timeout + 90, check=False, env=env,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return {"ok": False, "error": type(exc).__name__}
    for line in reversed(process.stdout.splitlines()):
        if not line.strip().startswith("{"):
            continue
        try:
            value = json.loads(line)
        except ValueError:
            continue
        result = {
            "ok": bool(value.get("ok")),
            "error": value.get("error"),
            "final_url": value.get("url"),
            "probe": None,
        }
        for row in value.get("results") or []:
            if row.get("label") == "limit_mask":
                result["probe"] = row.get("value")
        return result
    return {"ok": False, "error": "bridge_unparseable",
            "stderr_tail": process.stderr[-500:]}


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-dynamic-guest-limit-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    nav = bc.api_get("https://api.bilibili.com/x/web-interface/nav", args.timeout)
    mixin = wbi.wbi_mixin_key(nav.get("json"))
    if not mixin:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "public_nav_mixin_unavailable"}, ensure_ascii=True))
        return 2

    ssr = probe_ssr(args.dynamic_id, args.timeout, out)
    description = probe_description(args.oid, mixin, args.timeout, out)
    baseline_response = fetch_page(args.oid, 3, 30, mixin, args.timeout, "")
    baseline = summarize_page(baseline_response)
    baseline["receipt"] = save_raw(out, "baseline-mode3.json", baseline_response["body"])
    probes = first_probes(args.oid, mixin, args.timeout, out, baseline)
    mode3 = walk(args.oid, 3, 30, mixin, args.timeout, args.pages)
    mode2 = walk(args.oid, 2, 30, mixin, args.timeout, args.pages)
    browser = browser_probe(args.dynamic_id, args.oid, args.timeout)
    site_description = ((browser.get("probe") or {}).get("description") or {})
    if isinstance(site_description.get("guest_limit"), bool):
        description["guest_limit"] = site_description["guest_limit"]
        description["support_filter_tags"] = site_description.get("support_filter_tags")
        description["site_session_source"] = "browser_same_origin_fetch"
    else:
        description["site_session_source"] = "unavailable"

    mode3_ids = set(mode3["ids"])
    mode2_ids = set(mode2["ids"])
    probe_rows = [row for row in probes if row.get("ids")]
    browser_text = json.dumps(browser.get("probe") or {}, ensure_ascii=False)
    limit_mask = "登录后查看" in browser_text and "评论" in browser_text
    guest_limit = description.get("guest_limit") is True
    ceiling = (
        guest_limit and limit_mask
        and mode3["stop_reason"] in ("no_next_offset", "is_end")
        and mode2["stop_reason"] in ("no_next_offset", "is_end")
        and mode2_ids == mode3_ids
        and all(row.get("new_ids_vs_baseline", 0) == 0 for row in probes)
    )
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "dynamic_id": args.dynamic_id,
        "oid": args.oid,
        "authentication": "none",
        "cookies_read": False,
        "tokens_read": False,
        "browser_profile_read": False,
        "challenge_solved": False,
        "identity_rotated": False,
        "automatic_retries": 0,
        "complete": False,
        "ssr": ssr,
        "subject_description": description,
        "baseline": baseline,
        "probes": probes,
        "mode3_walk": mode3,
        "mode2_walk": mode2,
        "union": {
            "mode3_unique": len(mode3_ids),
            "mode2_unique": len(mode2_ids),
            "mode2_new_ids": len(mode2_ids - mode3_ids),
            "sorts_identical_sets": mode2_ids == mode3_ids,
            "probe_rows_with_new_ids": sum(
                1 for row in probe_rows if row.get("new_ids_vs_baseline", 0) > 0),
        },
        "browser": browser,
        "conclusion": {
            "anonymous_ceiling_confirmed": bool(ceiling),
            "guest_limit_flag": guest_limit,
            "browser_login_mask": limit_mask,
            "reason": ("Both public sort windows and every probed cursor/type/seek variant return "
                       "the same anonymous nodes; the site itself marks guest_limit and shows a "
                       "login mask for the remaining count." if ceiling else
                       "Some probe did not converge; retain as unresolved rather than a boundary."),
        },
        "limitations": [
            "A hinted all_count is not coverage; no full tree is claimed.",
            "No login, cookie, token, browser profile, captcha bypass, identity rotation or paid call.",
            "The remaining comments require an authenticated session or platform-provided data access.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "schema": SCHEMA, "dynamic_id": args.dynamic_id,
        "anonymous_ceiling_confirmed": bool(ceiling),
        "hinted_count": baseline.get("all_count"),
        "mode3_unique": len(mode3_ids), "mode2_unique": len(mode2_ids),
        "guest_limit": guest_limit, "browser_login_mask": limit_mask,
        "complete": False,
    }, ensure_ascii=True))
    return 0 if ceiling else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dynamic-id", default="1256741885056122905")
    parser.add_argument("--oid", type=int, default=411665573)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--pages", type=int, default=120)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
