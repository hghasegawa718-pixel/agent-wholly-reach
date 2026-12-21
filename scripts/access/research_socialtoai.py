"""Plan (and optionally make) one audited SocialToAI call for a research gap.

Default mode is free: it reads the bundled key-less capabilities snapshot and
writes a request plan with exact path, body, credits ceiling and provenance.
A paid call happens only with --send and SOCIALTOAI_API_KEY in the environment.
The key is never printed, logged, written to a file, or placed in a URL.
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

import argparse, datetime, hashlib, json, os, uuid
from pathlib import Path
from typing import Any
import requests

SCHEMA = "research-socialtoai-licensed-v1"
BASE_URL = "https://api.socialtoai.com/v1"
CATALOG = (_SKILL_ROOT / "assets" /
           "socialtoai-catalog-1.6.114" / "capabilities.json")

# Named gaps from the platform obstacle table. Licensed fallbacks, not anonymous
# routes: a user-supplied key per call is required. Prices are credits from the
# live key-free catalog snapshot.
GAP_ENDPOINTS: dict[str, tuple[tuple[str, str], ...]] = {
    "wechat_channels_comments": (("wechat_channels", "comments"), ("wechat_channels", "comments:replies")),
    "wechat_comments": (("wechat", "comments"),),
    "xiaohongshu_comments": (("xiaohongshu", "comments"), ("xiaohongshu", "comments:replies")),
    "douyin_comments": (("douyin", "comments"), ("douyin", "comments:replies")),
    "zhihu_comments": (("zhihu", "comments"),),
    "kuaishou_comments": (("kuaishou", "comments"),),
    "x_comments": (("x", "comments"),),
    "instagram_comments": (("instagram", "comments"),),
    "facebook_comments": (("facebook", "comments"),),
    "tiktok_comments": (("tiktok", "comments"),),
    "youtube_comments": (("youtube", "comments"),),
    "reddit_comments": (("reddit", "comments"),),
    "bilibili_comments": (("bilibili", "comments"),),
    "weibo_comments": (("weibo", "comments"),),
    "wechat_search": (("wechat", "search"), ("wechat", "search:user")),
    "wechat_channels_search": (("wechat_channels", "search"), ("wechat_channels", "search:user")),
    "wechat_articles": (("wechat", "user_posts"), ("wechat", "detail")),
    "x_user_posts": (("x", "user_posts"),),
    "zhihu_search": (("zhihu", "search"), ("zhihu", "search:user")),
    "zhihu_user_answers": (("zhihu", "user_posts:answers"), ("zhihu", "user_posts")),
    "weibo_search": (("weibo", "search"),),
    "douyin_search": (("douyin", "search"), ("douyin", "search:user")),
    "xiaohongshu_search": (("xiaohongshu", "search"),),
    "tiktok_search": (("tiktok", "search"),),
    "youtube_search": (("youtube", "search"),),
    "reddit_search": (("reddit", "search"),),
    "bilibili_search": (("bilibili", "search"),),
    "zhihu_question_answers": (("zhihu", "call:zhihu.question_answers"),),
    "x_thread": (("x", "call:x.thread"),),
    "x_article": (("x", "call:x.article"),),
    "x_following_timeline": (),
    "wechat_channels_live_replays": (("wechat_channels", "call:wechat_channels.live_replays"),),
    "tiktok_product_reviews": (("tiktok", "call:tiktok.product_reviews"),),
    "xiaohongshu_product_reviews": (("xiaohongshu", "call:xiaohongshu.product_reviews"),),
    "weibo_likers": (("weibo", "call:weibo.likers"),),
}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def load_catalog(path: Path | None = None) -> tuple[dict[str, Any], str, str]:
    target = path or CATALOG
    raw = target.read_bytes()
    return json.loads(raw.decode("utf-8")), sha256_bytes(raw), str(target)


def capabilities(catalog: dict[str, Any]) -> list[dict[str, Any]]:
    return [row for row in catalog.get("capabilities", []) if isinstance(row, dict)]


def match_capability(rows: list[dict[str, Any]], platform: str, action: str) -> dict[str, Any] | None:
    # Platform-specific call ops have action=call and a unique price_key.
    if action.startswith("call:"):
        price_key = action.split(":", 1)[1]
        for row in rows:
            if row.get("price_key") == price_key and row.get("platform") == platform:
                return row
        return None
    # Replies variants share action=comments but carry a distinct price_key suffix.
    if ":" in action:
        base, suffix = action.split(":", 1)
        for row in rows:
            if row.get("platform") == platform and row.get("action") == base and \
               str(row.get("price_key", "")).endswith(":" + suffix):
                return row
    exact = [r for r in rows if r.get("platform") == platform and r.get("action") == action]
    return exact[0] if exact else None


def parse_params(items: list[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for item in items:
        if "=" not in item:
            raise SystemExit(f"--param must be KEY=VALUE: {item}")
        k, v = item.split("=", 1)
        result[k] = v
    return result


def build_plan(row: dict[str, Any], params: dict[str, str], max_credits: int | None,
               catalog_path: str, catalog_sha: str, gap: str | None,
               force_replies: bool = False) -> dict[str, Any]:
    required = [p["name"] for p in (row.get("params") or []) if isinstance(p, dict) and p.get("required")]
    missing = [name for name in required if name not in params]
    example = row.get("example_call") or {}
    body = dict(example.get("body") or {})
    body.update(params)
    if force_replies:
        body["reply_of"] = body.get("reply_of") or params.get("reply_of", "")
        body.setdefault("platform", row.get("platform"))
    credits = int(row.get("credits") or 0)
    ceiling = min(credits, max_credits) if max_credits is not None else credits
    status = "planned" if not missing and (not force_replies or body.get("reply_of")) else "incomplete"
    return {
        "schema": SCHEMA, "planned_at": utc_now(), "status": status,
        "gap": gap, "platform": row.get("platform"), "action": row.get("action"),
        "price_key": row.get("price_key"), "method": example.get("method", "POST"),
        "path": example.get("path", "/v1/call"), "body": body,
        "missing_required": missing, "credits": credits, "max_cost_credits": ceiling,
        "idempotency_key": "stai-" + uuid.uuid4().hex,
        "catalog_source": catalog_path, "catalog_sha256": catalog_sha,
        "licensed_route": True, "anonymous": False, "cookies_read": False,
        "login_or_profile_read": False, "challenge_bypass": False, "complete": False,
        "source_attribution": "Data source: SocialToAI, fetched at <time of a successful paid call>",
        "limitations": [
            "A user-supplied SOCIALTOAI_API_KEY and credit balance are required for --send.",
            "One call returns one page; paging is a new charged call and is not performed automatically.",
            "Failed calls are not charged by the service; a successful empty result may still be charged.",
            "No full-tree or full-corpus claim is made from a licensed page sample.",
        ],
    }


def redact(text: str, key: str | None) -> str:
    return text.replace(key, "<redacted-key>") if key else text


def send_plan(plan: dict[str, Any], proxy: str | None, timeout: int, output_dir: Path) -> dict[str, Any]:
    if plan.get("status") != "planned":
        return {"status": "failed", "attempted": False, "error": "plan_not_sendable",
                "plan_status": plan.get("status")}
    key = os.environ.get("SOCIALTOAI_API_KEY")
    if not key or not key.strip():
        return {"status": "failed", "attempted": False, "error": "SOCIALTOAI_API_KEY_not_configured",
                "note": "Set the key in the environment; no paid call was made."}
    headers = {"Accept": "application/json", "Authorization": "Bearer " + key,
               "X-Max-Cost-Credits": str(plan["max_cost_credits"]),
               "Idempotency-Key": plan["idempotency_key"], "Content-Type": "application/json"}
    proxies = {"http": proxy, "https": proxy} if proxy else None
    try:
        response = requests.post(BASE_URL + plan["path"], json=plan["body"], headers=headers,
                                 proxies=proxies, timeout=timeout)
    except requests.RequestException as exc:
        return {"status": "unknown", "attempted": True, "error": "transport_error",
                "error_class": type(exc).__name__,
                "note": "No retry. Check the request_id in the service console before any further call."}
    body = redact(response.text, key)
    output_dir.mkdir(parents=True, exist_ok=True)
    out = output_dir / "socialtoai-response.json"
    out.write_text(body + "\n", encoding="utf-8")
    result: dict[str, Any] = {"status": "ok" if response.status_code == 200 else "failed",
        "attempted": True, "http_status": response.status_code,
        "response_file": out.name, "response_sha256": sha256_bytes(body.encode("utf-8")),
        "sent_at": utc_now(), "request_id": None, "complete": False}
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        result["error"] = "non_json_response"
        return result
    result["request_id"] = payload.get("request_id")
    if response.status_code == 402:
        result.update({"status": "stopped", "error": "insufficient_balance_or_max_cost",
                       "note": "Stop. Do not retry until credits are available or the ceiling is revised."})
    if isinstance(payload.get("error"), dict):
        result["service_error_code"] = payload["error"].get("code")
    return result


def free_find(query: str, proxy: str | None, timeout: int) -> tuple[int, bytes]:
    proxies = {"http": proxy, "https": proxy} if proxy else None
    response = requests.post(BASE_URL + "/find", json={"query": query},
                             proxies=proxies, timeout=timeout,
                             headers={"Accept": "application/json", "Content-Type": "application/json"})
    return response.status_code, response.content


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--find", help="free key-less POST /v1/find query for platform-specific interfaces")
    parser.add_argument("--query", help="free local search terms")
    parser.add_argument("--gap", choices=sorted(GAP_ENDPOINTS))
    parser.add_argument("--platform", help="exact SocialToAI platform id")
    parser.add_argument("--action", help="exact SocialToAI action id")
    parser.add_argument("--call", help="platform-specific price_key from the call catalog (e.g. zhihu.question_answers)")
    parser.add_argument("--replies", action="store_true", help="force reply_of variant for a comments endpoint")
    parser.add_argument("--param", action="append", default=[], metavar="KEY=VALUE")
    parser.add_argument("--catalog", help="alternate capabilities JSON snapshot")
    parser.add_argument("--send", action="store_true", help="make one paid call (needs SOCIALTOAI_API_KEY)")
    parser.add_argument("--max-credits", type=int, default=None)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    catalog, catalog_sha, catalog_path = load_catalog(Path(args.catalog) if args.catalog else None)
    rows = capabilities(catalog)
    report: dict[str, Any] = {"schema": SCHEMA, "planned_at": utc_now(),
                              "catalog_sha256": catalog_sha, "key_used": False, "paid_calls": 0}
    if args.call:
        row = next((r for r in rows if r.get("price_key") == args.call), None)
        if not row:
            raise SystemExit(f"call price_key {args.call} not found in catalog")
        params = parse_params(args.param)
        plan = build_plan(row, params, args.max_credits, catalog_path, catalog_sha, None)
        (out / "socialtoai-plan.json").write_text(
            json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        report["plan"] = plan
        if args.send:
            report["send_result"] = send_plan(plan, args.proxy, args.timeout, out)
            report["paid_calls"] = 1 if report["send_result"].get("attempted") else 0
            report["key_used"] = bool(report["paid_calls"])
            report["send_result"]["complete"] = False
        (out / "socialtoai-result.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "call": args.call, "status": plan["status"],
                          "credits": plan["credits"], "paid_calls": report["paid_calls"]}, ensure_ascii=True))
        return 0 if plan["status"] == "planned" else 2
    if args.find:
        status, raw = free_find(args.find, args.proxy, args.timeout)
        (out / "socialtoai-find-response.json").write_bytes(raw)
        report.update({"find_query": args.find, "http_status": status,
                       "bytes": len(raw), "sha256": sha256_bytes(raw)})
        if status == 200:
            payload = json.loads(raw.decode("utf-8"))
            report["results"] = [
                {"platform": r.get("platform"), "action": r.get("action"),
                 "price_key": r.get("price_key"), "credits": r.get("credits"),
                 "status": r.get("status")}
                for r in payload.get("results", [])]
        (out / "socialtoai-find-result.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "find": args.find, "status": status,
                          "results": len(report.get("results", []))}, ensure_ascii=True))
        return 0 if status == 200 else 2
    if args.query:
        tokens = [t.casefold() for t in args.query.split()]
        matches = [r for r in rows if all(t in json.dumps(r, ensure_ascii=False).casefold() for t in tokens)]
        report.update({"query": args.query, "matches": [
            {"platform": r.get("platform"), "action": r.get("action"), "price_key": r.get("price_key"),
             "credits": r.get("credits"), "status": r.get("status")} for r in matches[:args.limit]]})
        (out / "socialtoai-search-result.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "matches": len(matches)}, ensure_ascii=True))
        return 0
    platform = args.platform
    action = args.action
    force_replies = args.replies
    if args.gap:
        options = GAP_ENDPOINTS[args.gap]
        if not options:
            report.update({"status": "no_licensed_endpoint", "gap": args.gap,
                           "note": "No SocialToAI endpoint covers this authenticated surface."})
            (out / "socialtoai-plan.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps({"schema": SCHEMA, "gap": args.gap,
                              "status": "no_licensed_endpoint"}, ensure_ascii=True))
            return 0
        selected = next((opt for opt in options if opt[1].endswith(":replies") and not opt[1].startswith("call:")), options[0]) \
            if force_replies else options[0]
        platform, action = selected
        force_replies = force_replies or action.endswith(":replies")
    if not platform or not action:
        raise SystemExit("choose --gap, --query, or both --platform and --action")
    row = match_capability(rows, platform, action)
    if not row:
        raise SystemExit(f"capability {platform}/{action} not found in the bundled catalog")
    params = parse_params(args.param)
    plan = build_plan(row, params, args.max_credits, catalog_path, catalog_sha, args.gap, force_replies)
    (out / "socialtoai-plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report["plan"] = plan
    if args.send:
        report["send_result"] = send_plan(plan, args.proxy, args.timeout, out)
        report["paid_calls"] = 1 if report["send_result"].get("attempted") else 0
        report["key_used"] = bool(report["paid_calls"])
        report["send_result"]["complete"] = False
    (out / "socialtoai-result.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "platform": platform, "action": action,
                      "status": plan["status"], "credits": plan["credits"],
                      "paid_calls": report["paid_calls"]}, ensure_ascii=True))
    return 0 if plan["status"] == "planned" else 2


if __name__ == "__main__":
    raise SystemExit(main())
