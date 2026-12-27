"""Plan (and optionally make) one audited DataXAPI call for a research gap.

Default mode is free: it reads the bundled key-less catalog snapshot and writes
a request plan with exact path, parameters, price ceiling and source attribution.
A paid call happens only with --send and DATAXAPI_API_KEY in the environment.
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

SCHEMA = "research-dataxapi-licensed-v1"
BASE_URL = "https://api.dataxapi.com"
CATALOG = (_SKILL_ROOT / "assets" /
           "dataxapi-catalog-1.6.108" / "capabilities.json")

# Named gaps from the platform obstacle table. These are licensed fallbacks,
# not anonymous routes: a user-supplied key and per-call payment are required.
GAP_ENDPOINTS: dict[str, tuple[str, ...]] = {
    "wechat_mp_comments": ("wechat_mp.articles.comments.list", "wechat_mp.comments.replies.list"),
    "wechat_channels_comments": ("wechat_channels.videos.comments.list", "wechat_channels.comments.replies.list"),
    "kuaishou_replies": ("kuaishou.comments.replies.list", "kuaishou.videos.comments.list"),
    "douyin_replies": ("douyin.comments.replies.list", "douyin.videos.comments.list"),
    "zhihu_comments": ("zhihu.answers.comments.list", "zhihu.comments.replies.list"),
    "xiaohongshu_comments": ("xiaohongshu.notes.comments.list", "xiaohongshu.comments.replies.list"),
    "weibo_comments": ("weibo.posts.comments.list", "weibo.comments.replies.list"),
    "tiktok_comments": ("tiktok.videos.comments.list", "tiktok.comments.replies.list"),
    "instagram_comments": ("instagram.posts.comments.list", "instagram.comments.replies.list"),
    "instagram_about": ("instagram.users.history.get",),
    "facebook_comments": ("facebook.posts.comments.list",),
    "reddit_comments": ("reddit.posts.comments.list",),
    "youtube_replies": ("youtube.videos.comments.list", "youtube.comments.replies.list"),
    "bilibili_comments": ("bilibili.videos.comments.list", "bilibili.comments.replies.list"),
    "x_public_posts": ("x.posts.search", "x.users.posts.list", "x.posts.replies.list"),
    "x_following_timeline": (),
    "wechat_mp_article": ("wechat_mp.articles.get", "wechat_mp.articles.metrics"),
    "wechat_channels_search": ("wechat_channels.videos.search", "wechat_channels.videos.get",
                               "wechat_channels.backup.videos.search"),
    "kuaishou_comments": ("kuaishou.videos.comments.list", "kuaishou.comments.replies.list"),
    "linkedin_posts": ("linkedin.posts.search", "linkedin.posts.get"),
}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def load_contracts(catalog_dir: Path) -> dict[str, Any]:
    target = catalog_dir / "contracts.json"
    if not target.is_file():
        return {}
    return json.loads(target.read_text(encoding="utf-8"))


def load_catalog(path: Path | None = None) -> tuple[dict[str, Any], str, str]:
    target = path or CATALOG
    raw = target.read_bytes()
    return json.loads(raw.decode("utf-8")), sha256_bytes(raw), str(target)


def capabilities(catalog: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {row["id"]: row for row in catalog.get("data", {}).get("capabilities", [])
            if isinstance(row, dict) and row.get("id")}


def local_search(catalog: dict[str, Any], query: str, limit: int) -> list[dict[str, Any]]:
    tokens = [token for token in query.strip().casefold().split() if token]
    rows = []
    for row in catalog.get("data", {}).get("capabilities", []):
        haystack = " ".join(str(row.get(key, "")) for key in ("id", "summary", "name")).casefold()
        hits = sum(1 for token in tokens if token in haystack)
        if tokens and (hits == len(tokens) or (len(tokens) >= 3 and hits >= len(tokens) - 1)):
            rows.append({"id": row.get("id"), "name": row.get("name"),
                         "path": row.get("path"), "pricing": row.get("pricing")})
    return rows[:limit]


def free_search(query: str, proxy: str | None, timeout: int) -> tuple[int, bytes]:
    proxies = {"http": proxy, "https": proxy} if proxy else None
    response = requests.get(BASE_URL + "/v1/catalog/search",
                            params={"query": query}, proxies=proxies, timeout=timeout,
                            headers={"Accept": "application/json"})
    return response.status_code, response.content


def parse_params(items: list[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for item in items:
        if "=" not in item:
            raise SystemExit(f"--param must be KEY=VALUE: {item}")
        key, value = item.split("=", 1)
        result[key] = value
    return result


def build_plan(row: dict[str, Any], params: dict[str, str], max_price: float | None,
               catalog_path: str, catalog_sha: str, gap: str | None) -> dict[str, Any]:
    required = list(row.get("required") or [])
    if not required:
        return {"schema": SCHEMA, "planned_at": utc_now(), "status": "needs_contract",
                "gap": gap, "endpoint_id": row.get("id"), "missing_required": [],
                "note": "Free capabilities metadata has no required-parameter contract; run --query online-free for one before --send."}
    missing = [name for name in required if name not in params]
    path = row.get("path") or ("/v1/" + row["id"].replace(".", "/"))
    method = "POST" if any(name in params or name in required for name in ("ids", "keywords")) else "GET"
    pricing = row.get("pricing") or {}
    ceiling = float(pricing.get("max_charge") or pricing.get("price") or 0)
    if max_price is not None:
        ceiling = min(ceiling, max_price)
    return {
        "schema": SCHEMA, "planned_at": utc_now(), "status": "planned" if not missing else "incomplete",
        "gap": gap, "endpoint_id": row["id"], "method": method, "path": path,
        "params": params, "missing_required": missing,
        "pricing": pricing, "x_max_price_usd": ceiling,
        "idempotency_key": "dx-" + uuid.uuid4().hex,
        "catalog_source": catalog_path, "catalog_sha256": catalog_sha,
        "licensed_route": True, "anonymous": False, "cookies_read": False,
        "login_or_profile_read": False, "challenge_bypass": False,
        "complete": False,
        "source_attribution": "Data source: DataXAPI, fetched at <time of a successful paid call>",
        "limitations": [
            "A user-supplied DATAXAPI_API_KEY and per-call payment are required for --send.",
            "One call returns one page; paging is a new charged call and is not performed automatically.",
            "The catalog snapshot is public metadata and does not prove endpoint availability at call time.",
            "No full-tree or full-corpus claim is made from a licensed page sample.",
        ],
    }


def redact(text: str, key: str | None) -> str:
    if key:
        text = text.replace(key, "<redacted-key>")
    return text


def send_plan(plan: dict[str, Any], proxy: str | None, timeout: int,
              output_dir: Path) -> dict[str, Any]:
    if plan.get("status") != "planned":
        return {"status": "failed", "attempted": False, "error": "plan_not_sendable",
                "plan_status": plan.get("status")}
    key = os.environ.get("DATAXAPI_API_KEY")
    if not key or not key.strip():
        return {"status": "failed", "attempted": False, "error": "DATAXAPI_API_KEY_not_configured",
                "note": "Set the key in the environment; no paid call was made."}
    if plan.get("missing_required"):
        return {"status": "failed", "attempted": False, "error": "missing_required_parameters",
                "missing": plan["missing_required"]}
    headers = {"Accept": "application/json", "Authorization": "Bearer " + key,
               "X-Max-Price": f"{plan['x_max_price_usd']:.6f}",
               "Idempotency-Key": plan["idempotency_key"]}
    proxies = {"http": proxy, "https": proxy} if proxy else None
    url = BASE_URL + plan["path"]
    try:
        if plan["method"] == "POST":
            response = requests.post(url, json=plan["params"], headers=headers,
                                     proxies=proxies, timeout=timeout)
        else:
            response = requests.get(url, params=plan["params"], headers=headers,
                                    proxies=proxies, timeout=timeout)
    except requests.RequestException as exc:
        return {"status": "unknown", "attempted": True, "error": "transport_error",
                "error_class": type(exc).__name__,
                "note": "No retry. Check /v1/calls with the request_id if one was issued."}
    body = redact(response.text, key)
    out = output_dir / "dataxapi-response.json"
    out.write_text(body + "\n", encoding="utf-8")
    result: dict[str, Any] = {
        "status": "ok" if response.status_code == 200 else "failed", "attempted": True,
        "http_status": response.status_code,
        "response_file": out.name, "response_sha256": sha256_bytes(body.encode("utf-8")),
        "sent_at": utc_now(), "billing": None, "next_cursor": None,
        "request_id": None, "complete": False,
        "source_attribution": f"Data source: DataXAPI, fetched at {utc_now()}",
    }
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        result["error"] = "non_json_response"
        return result
    data = payload.get("data") if isinstance(payload, dict) else None
    meta = data.get("meta") if isinstance(data, dict) else None
    page = data.get("page") if isinstance(data, dict) else None
    if isinstance(meta, dict):
        result["billing"] = meta.get("billing")
        result["request_id"] = meta.get("request_id")
    if isinstance(page, dict):
        result["next_cursor_present"] = bool(page.get("next_cursor"))
    if response.status_code == 402:
        result["status"] = "stopped"
        result["error"] = "insufficient_balance"
        result["top_up_url"] = payload.get("top_up_url") or (data or {}).get("top_up_url")
        result["note"] = "Stop. Do not retry until the user tops up."
    if isinstance(meta, dict) and meta.get("charged") is None and result["request_id"]:
        result["note"] = ("Charged status unknown; check /v1/calls/" +
                          str(result["request_id"]) + " before any further call.")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", help="free local catalog search terms")
    parser.add_argument("--gap", choices=sorted(GAP_ENDPOINTS), help="named obstacle-table gap")
    parser.add_argument("--endpoint", help="exact capability id")
    parser.add_argument("--param", action="append", default=[], metavar="KEY=VALUE")
    parser.add_argument("--catalog", help="alternate catalog JSON snapshot")
    parser.add_argument("--catalog-dir", help="fetch the free key-less catalog into this directory")
    parser.add_argument("--online-free", action="store_true", help="use the free HTTP search endpoint")
    parser.add_argument("--send", action="store_true", help="make one paid call (needs DATAXAPI_API_KEY)")
    parser.add_argument("--max-price", type=float, default=None)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if args.catalog_dir:
        catalog_dir = Path(args.catalog_dir).resolve()
        catalog_dir.mkdir(parents=True, exist_ok=True)
        status, raw = free_search("catalog", args.proxy, args.timeout)
        report = {"schema": "research-dataxapi-free-catalog-v1", "status": "ok" if status == 200 else "failed",
                  "http_status": status, "bytes": len(raw), "sha256": sha256_bytes(raw),
                  "key_used": False, "paid_calls": 0, "retrieved_at": utc_now()}
        (catalog_dir / "search-catalog.json").write_bytes(raw)
        (catalog_dir / "free-catalog-report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, ensure_ascii=True))
        return 0 if status == 200 else 2
    catalog, catalog_sha, catalog_path = load_catalog(Path(args.catalog) if args.catalog else None)
    cap = capabilities(catalog)
    report: dict[str, Any] = {"schema": SCHEMA, "planned_at": utc_now(),
                              "catalog_sha256": catalog_sha, "key_used": False, "paid_calls": 0}
    if args.query:
        if args.online_free:
            status, raw = free_search(args.query, args.proxy, args.timeout)
            matches = json.loads(raw.decode("utf-8")).get("data", {}).get("matches", [])
            (out / "free-search-response.json").write_bytes(raw)
            report["online_search_sha256"] = sha256_bytes(raw)
        else:
            matches = local_search(catalog, args.query, args.limit)
        report["query"] = args.query
        report["matches"] = matches
        (out / "dataxapi-search-result.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "query": args.query, "matches": len(matches)}, ensure_ascii=True))
        return 0
    endpoint = args.endpoint
    if args.gap:
        options = GAP_ENDPOINTS[args.gap]
        if not options:
            report.update({"status": "no_licensed_endpoint", "gap": args.gap,
                           "note": "No DataXAPI endpoint covers this authenticated surface."})
            (out / "dataxapi-plan.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps({"schema": SCHEMA, "gap": args.gap,
                              "status": "no_licensed_endpoint"}, ensure_ascii=True))
            return 0
        endpoint = endpoint or options[0]
        if endpoint not in options:
            raise SystemExit(f"endpoint {endpoint} is not a mapped fallback for {args.gap}")
    if not endpoint or endpoint not in cap:
        raise SystemExit("choose --endpoint from the catalog or use --gap/--query first")
    contracts = load_contracts(Path(catalog_path).parent)
    row = dict(cap[endpoint])
    if endpoint in contracts:
        row.update(contracts[endpoint])
    params = parse_params(args.param)
    plan = build_plan(row, params, args.max_price, catalog_path, catalog_sha, args.gap)
    (out / "dataxapi-plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report["plan"] = plan
    if args.send:
        report["send_result"] = send_plan(plan, args.proxy, args.timeout, out)
        report["paid_calls"] = 1 if report["send_result"].get("attempted") else 0
        report["key_used"] = bool(report["paid_calls"])
        report["send_result"]["complete"] = False
    (out / "dataxapi-result.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = {"schema": SCHEMA, "endpoint": endpoint, "status": plan["status"],
               "x_max_price_usd": plan["x_max_price_usd"], "paid_calls": report["paid_calls"]}
    if args.send:
        summary["send_status"] = report["send_result"]["status"]
    print(json.dumps(summary, ensure_ascii=True))
    return 0 if plan["status"] == "planned" else 2


if __name__ == "__main__":
    raise SystemExit(main())

