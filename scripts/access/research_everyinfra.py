"""Plan and optionally make one audited EveryInfra licensed social-data call.

Default mode is free and offline: it reads the bundled official catalog and
prepares an exact POST /api/v1/social body. Only --send uses the user-provided
EVERYINFRA_API_KEY from the environment. The key is never printed, persisted,
packaged or placed in a URL. No identity, login state or profile is read.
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
import uuid
from pathlib import Path
from typing import Any

import requests

SCHEMA = "research-everyinfra-licensed-v1"
BASE_URL = "https://api.everyinfra.com"
SOCIAL_PATH = "/api/v1/social"
KEY_ENV = "EVERYINFRA_API_KEY"
ASSET_DIR = (_SKILL_ROOT / "assets" /
             "everyinfra-contract-1.6.124")
CATALOG_PATH = ASSET_DIR / "social-catalog.json"

# Named gaps from the research obstacle table. These are licensed fallbacks:
# a user-owned key and per-call payment are required for --send.
GAPS: dict[str, tuple[str, str] | None] = {
    "wechat_mp_article_search": ("wechat_oa", "article_search"),
    "wechat_mp_article": ("wechat_oa", "article_detail"),
    "wechat_mp_comments": ("wechat_oa", "article_comments"),
    "wechat_mp_comment_replies": ("wechat_oa", "comment_replies"),
    "wechat_channels_search": ("wechat_channels", "search"),
    "wechat_channels_comments": ("wechat_channels", "comments"),
    "kuaishou_comments": ("kuaishou", "comments"),
    "douyin_comment_replies": ("douyin", "comment_replies"),
    "douyin_video": ("douyin", "video"),
    "xiaohongshu_comments": ("xiaohongshu", "comments"),
    "xiaohongshu_sub_comments": ("xiaohongshu", "sub_comments"),
    "zhihu_content_comments": ("zhihu", "content_comments"),
    "zhihu_comment_replies": ("zhihu", "comment_replies"),
    "zhihu_salt_search": ("zhihu", "salt_search"),
    "douban_group_topic": ("douban", "group_topic"),
    "taobao_questions": ("taobao", "questions"),
    "taobao_reviews": ("taobao", "reviews"),
    "jd_reviews": ("jd", "reviews"),
    "xianyu_item_detail": ("xianyu", "item_detail"),
    "instagram_comments": ("instagram", "comments"),
    "instagram_comment_replies": ("instagram", "comment_replies"),
    "facebook_comments": ("facebook", "comments"),
    "reddit_comments": ("reddit", "comments"),
    "reddit_comments_lookup": ("reddit", "comments_lookup"),
    "tiktok_comment_replies": ("tiktok", "comment_replies"),
    "youtube_comments": ("youtube", "comments"),
    "bilibili_comments": ("bilibili", "comments"),
    "bilibili_danmaku": ("bilibili", "danmaku"),
    "weibo_comment_replies": ("weibo", "comment_replies"),
    "x_comments": ("twitter", "comments"),
    "x_thread": ("twitter", "thread"),
    # The catalog has twitter/following_list but no authenticated following
    # timeline action, so this gap intentionally stays unmapped.
    "x_following_timeline": None,
}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def load_catalog(path: Path | None = None) -> tuple[dict[str, Any], str, str]:
    target = path or CATALOG_PATH
    raw = target.read_bytes()
    return json.loads(raw.decode("utf-8")), sha256_bytes(raw), str(target)


def find_capability(catalog: dict[str, Any], platform: str, action: str
                    ) -> dict[str, Any] | None:
    for row in catalog.get("capabilities", []):
        if (isinstance(row, dict) and row.get("platform") == platform and
                row.get("action") == action):
            return row
    return None


def parse_params(items: list[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for item in items:
        if "=" not in item:
            raise ValueError("--param must be KEY=VALUE: " + item)
        key, value = item.split("=", 1)
        if not key:
            raise ValueError("--param key must not be empty")
        result[key] = value
    return result


def redact(text: str, key: str | None) -> str:
    return text.replace(key, "<redacted-key>") if key else text


def build_plan(catalog: dict[str, Any], platform: str, action: str,
               params: dict[str, Any], gap: str | None,
               max_price_usd: float | None, catalog_path: str,
               catalog_sha: str) -> dict[str, Any]:
    row = find_capability(catalog, platform, action)
    if row is None:
        return {"schema": SCHEMA, "status": "unknown_capability",
                "platform": platform, "action": action, "gap": gap}
    required = [str(x) for x in (row.get("required_params") or [])]
    optional = [str(x) for x in (row.get("optional_params") or [])]
    allowed = set(required) | set(optional) | {"limit", "page_token"}
    missing = [name for name in required if name not in params]
    unknown = sorted(name for name in params if name not in allowed)
    price = row.get("price_usd")
    ceiling = float(price) if isinstance(price, (int, float)) else None
    if ceiling is not None and max_price_usd is not None:
        ceiling = min(ceiling, max_price_usd)
    array_targets = {
        name: len(value) for name, value in params.items()
        if isinstance(value, list)
    }
    status = "planned" if not missing and not unknown else "incomplete"
    return {
        "schema": SCHEMA,
        "planned_at": utc_now(),
        "status": status,
        "gap": gap,
        "provider": "everyinfra",
        "endpoint": "POST " + BASE_URL + SOCIAL_PATH,
        "method": "POST",
        "url": BASE_URL + SOCIAL_PATH,
        "platform": platform,
        "action": action,
        "params": params,
        "mode": "sync",
        "required_params": required,
        "optional_params": optional,
        "missing_required": missing,
        "unknown_params": unknown,
        "catalog_price_usd": price,
        "x_max_price_usd": ceiling,
        "billed_targets": array_targets,
        "catalog_source": catalog_path,
        "catalog_sha256": catalog_sha,
        "response_fields": row.get("response_fields") or [],
        "idempotency_key": "ei-" + uuid.uuid4().hex,
        "authentication": "user_provided_api_key",
        "credential_environment_variable": KEY_ENV,
        "credential_in_package": False,
        "cookies_read": False,
        "platform_login": "none",
        "challenge_bypass": False,
        "automatic_retries": 0,
        "licensed_route": True,
        "anonymous": False,
        "complete": False,
        "source_attribution": "Data source: EveryInfra, to be fetched at time of a successful paid call",
        "limitations": [
            "Planning reads the bundled catalog only and makes no network call.",
            "Only explicit --send calls the licensed provider with the user's own key.",
            "Multi-target array params are billed per target by the provider.",
            "Provider snapshots and bounded samples do not prove a complete reply tree.",
            "The catalog snapshot is official public metadata; availability and price can change.",
        ],
    }


def send_plan(plan: dict[str, Any], proxy: str | None, timeout: int,
              output_dir: Path) -> dict[str, Any]:
    if plan.get("status") != "planned":
        return {"status": "failed", "attempted": False, "error": "plan_not_sendable",
                "plan_status": plan.get("status"),
                "missing_required": plan.get("missing_required", []),
                "unknown_params": plan.get("unknown_params", [])}
    key = os.environ.get(KEY_ENV, "").strip()
    if not key:
        return {"status": "failed", "attempted": False,
                "error": KEY_ENV + "_not_configured",
                "note": "Set the key in the environment; no paid call was made."}
    headers = {
        "Accept": "application/json",
        "Authorization": "Bearer " + key,
        "Idempotency-Key": str(plan.get("idempotency_key") or ""),
    }
    body = {
        "platform": plan["platform"],
        "action": plan["action"],
        "params": plan["params"],
        "mode": "sync",
    }
    proxies = {"http": proxy, "https": proxy} if proxy else None
    try:
        response = requests.post(BASE_URL + SOCIAL_PATH, json=body,
                                 headers=headers, proxies=proxies, timeout=timeout)
    except requests.RequestException as exc:
        return {"status": "unknown", "attempted": True, "error": "transport_error",
                "error_class": type(exc).__name__,
                "note": "No automatic retry; request acceptance is unknown."}
    redacted = redact(response.text, key)
    if not output_dir.exists():
        output_dir.mkdir(parents=True, exist_ok=True)
    out = output_dir / "everyinfra-response.json"
    out.write_text(redacted + "\n", encoding="utf-8")
    result: dict[str, Any] = {
        "status": "ok" if response.status_code in (200, 202) else "failed",
        "attempted": True,
        "http_status": response.status_code,
        "sent_at": utc_now(),
        "response_file": out.name,
        "response_bytes": len(redacted.encode("utf-8")),
        "response_sha256": sha256_bytes(redacted.encode("utf-8")),
        "complete": False,
        "automatic_retries": 0,
        "error": None if response.status_code in (200, 202) else "http_" + str(response.status_code),
    }
    try:
        payload = json.loads(redacted)
        if isinstance(payload, dict):
            for name in ("request_id", "job_id", "billing"):
                if name in payload:
                    result[name] = payload[name]
    except ValueError:
        result["error"] = result["error"] or "invalid_json"
        result["status"] = "failed"
    return result


def run(args: argparse.Namespace) -> int:
    catalog, catalog_sha, catalog_path = load_catalog(
        Path(args.catalog).resolve() if args.catalog else None)
    if args.gap:
        target = GAPS[args.gap]
        if target is None:
            raise ValueError("gap_has_no_licensed_endpoint:" + args.gap)
        platform, action = target
        gap = args.gap
    elif args.platform and args.action:
        platform, action, gap = args.platform, args.action, None
    else:
        raise ValueError("gap_or_platform_action_required")
    params = parse_params(args.param)
    plan = build_plan(catalog, platform, action, params, gap,
                      args.max_price_usd, catalog_path, catalog_sha)
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / "plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    result = {"schema": SCHEMA, "mode": "send" if args.send else "plan",
              "plan_file": "plan.json", "plan_status": plan["status"],
              "gap": gap, "platform": platform, "action": action,
              "send": None, "credential_present": bool(os.environ.get(KEY_ENV, "").strip())}
    if args.send:
        result["send"] = send_plan(plan, args.proxy, args.timeout, out)
    (out / "result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "mode": result["mode"],
                      "plan_status": plan["status"],
                      "send_status": result["send"]["status"] if result["send"] else None,
                      "gap": gap, "platform": platform, "action": action},
                     ensure_ascii=True))
    return 0 if plan["status"] == "planned" and (
        not args.send or (result["send"] and result["send"]["status"] == "ok")) else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gap", choices=sorted(GAPS))
    parser.add_argument("--platform")
    parser.add_argument("--action")
    parser.add_argument("--param", action="append", default=[])
    parser.add_argument("--catalog")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--send", action="store_true")
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=45)
    parser.add_argument("--max-price-usd", type=float)
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 180:
        parser.error("timeout must be 5-180 seconds")
    try:
        return run(args)
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": str(exc)[:200]}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
