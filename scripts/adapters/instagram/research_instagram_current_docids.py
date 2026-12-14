"""Discover current public Instagram comment GraphQL doc ids from site bundles.

No login, cookie, token, browser profile, challenge solve, identity rotation or paid call.
Only static identifiers, bounded response metadata and SHA-256 hashes are retained.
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

import os
import argparse, datetime, hashlib, importlib.util, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VENDOR = _SKILL_ROOT / "assets" / "instagram-loggedout-1.6.154" / "instagram_scraper.py"
CDN_URL = re.compile(r'https[^\s"<>]+rsrc\.php[^\s"<>]+')
RELAY_OP = re.compile(r'__d\("([A-Za-z0-9_]+)_instagramRelayOperation",\[\],\(function\(t,n,r,o,a,i\)\{a\.exports="(\d+)"')


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def load_vendor():
    spec = importlib.util.spec_from_file_location("ig_docid_vendor", VENDOR)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def discover(ig, post: str, max_bundles: int):
    html = ig._send("GET", f"https://www.instagram.com/p/{post}/").text
    urls = []
    for match in CDN_URL.findall(html):
        url = match.replace("\\/", "/").replace("\\u0026", "&").replace("&amp;", "&")
        if ".js" in url and url not in urls:
            urls.append(url)
    operations, scanned = [], []
    for idx, url in enumerate(urls[:max_bundles]):
        try:
            raw = ig._send("GET", url).content
        except Exception as exc:
            scanned.append({"index": idx, "url": url[:200], "error": type(exc).__name__})
            continue
        text = raw.decode("utf-8", "replace")
        before = len(operations)
        for name, doc_id in RELAY_OP.findall(text):
            if re.search(r"comment", name, re.I):
                operations.append({"name": name, "doc_id": doc_id,
                                   "bundle_index": idx, "bundle_url": url[:300],
                                   "bundle_sha256": sha(raw)})
        if len(operations) != before:
            scanned.append({"index": idx, "url": url[:200], "bytes": len(raw),
                            "sha256": sha(raw), "new_operations": len(operations) - before})
    uniq = {}
    for row in operations:
        uniq.setdefault((row["name"], row["doc_id"]), row)
    return {"html_sha256": sha(html.encode("utf-8")), "html_bytes": len(html.encode("utf-8")),
            "bundle_urls": len(urls), "scanned_bundles": len(scanned), "scanned": scanned,
            "operations": sorted(uniq.values(), key=lambda r: (r["name"], r["doc_id"]))}


def execute(ig, media_id: str, post: str, operation: dict):
    name = operation["name"]
    friendly = name.replace("_instagramRelayOperation", "")
    if friendly == "PolarisLoggedOutDesktopWWWPostCommentsPaginationQuery":
        variables = {"after": None, "first": 24, "media_id": media_id}
        route = "comet.igweb.PolarisLoggedOutDesktopWWWPostRoute"
    elif friendly == "PolarisLOXMobileCommentsSheetQuery":
        variables = {"first": 24, "media_id": media_id, "show_topics": False}
        route = "comet.igweb.PolarisPostRoute"
    elif friendly == "PolarisPostCommentsContainerQuery":
        variables = {"media_id": media_id,
                     "__relay_internal__pv__PolarisIsMobileWebrelayprovider": False,
                     "__relay_internal__pv__PolarisLikedByAuthorBadgeEnabledrelayprovider": False,
                     "__relay_internal__pv__PolarisIsLoggedInrelayprovider": False,
                     "__relay_internal__pv__PolarisThreadsStyleCommentsEnabledrelayprovider": False,
                     "__relay_internal__pv__PolarisPinnedCommentsEnabledrelayprovider": False}
        route = "comet.igweb.PolarisPostRoute"
    elif friendly in ("PolarisFeedCommentsDialogQuery", "PolarisMobileAllCommentsPageQuery"):
        variables = {"media_id": media_id, "first": 24}
        route = "comet.igweb.PolarisPostRoute"
    else:
        return {"name": name, "doc_id": operation["doc_id"], "executed": False,
                "reason": "no_public_variable_mapping"}
    row = {"name": name, "doc_id": operation["doc_id"], "friendly_name": friendly,
           "variables_shape": {k: ("present" if v is not None else "null") for k, v in variables.items()},
           "executed": True}
    try:
        data = ig.graphql(operation["doc_id"], friendly, route, variables,
                          f"https://www.instagram.com/p/{post}/")
        conn = ((data.get("xig_polaris_media") or {}).get("comments_connection") or {})
        edges = conn.get("edges") or []
        nodes = [edge.get("node") or {} for edge in edges[:3]]
        node_keys = sorted(set(k for node in nodes for k in node.keys()))
        row.update({"ok": True, "response_top_keys": sorted(data.keys()), "edges": len(edges),
                    "has_next_page": bool((conn.get("page_info") or {}).get("has_next_page")),
                    "node_keys": node_keys,
                    "response_sha256": sha(json.dumps(data, ensure_ascii=False, sort_keys=True).encode("utf-8"))})
    except Exception as exc:
        detail = str(exc)[:300]
        row.update({"ok": False, "error": type(exc).__name__, "detail": detail,
                    "unauthorized_logged_out": "1675002" in detail or "Unauthorized logged out" in detail})
    return row


def probe_child_rest(ig, media_id: str, post: str, parent: str | None):
    if not parent:
        return {"attempted": False, "reason": "parent_comment_id_not_provided"}
    paths = [f"/api/v1/media/{media_id}/comments/{parent}/child_comments/",
             f"/api/v1/media/{media_id}/comments/{parent}/child_comments/?can_support_threading=true",
             f"/api/v1/media/{media_id}/comments/{parent}/child_comments/?is_chronological=true&paging_direction=view_more"]
    rows = []
    for path in paths:
        headers = ig._headers(f"https://www.instagram.com/p/{post}/")
        headers["Accept"] = "*/*"
        try:
            resp = ig.http.request("GET", "https://www.instagram.com" + path, headers=headers,
                                   timeout=30, allow_redirects=False)
            raw = resp.content
            rows.append({"path_shape": re.sub(r"/\d+/comments/\d+/", "/<media_id>/comments/<parent_id>/", path),
                         "status": resp.status_code,
                         "login_redirect": "/accounts/login" in (resp.headers.get("Location") or ""),
                         "bytes": len(raw), "body_sha256": sha(raw)})
        except Exception as exc:
            rows.append({"path_shape": path, "error": type(exc).__name__})
    return {"attempted": True, "probes": rows}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--post", default="DfajF1zvsbl")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--parent-comment-id", default=None)
    parser.add_argument("--max-bundles", type=int, default=700)
    args = parser.parse_args()
    out = Path(args.output_dir).resolve()
    marker = out / "instagram-current-docids-result.json"
    if marker.exists():
        print(json.dumps({"status": "failed", "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=False)
    vendor = load_vendor()
    ig = vendor.Instagram(proxy=args.proxy)
    discovery = discover(ig, args.post, args.max_bundles)
    media_id = vendor.media_id_of(args.post)
    executions = [execute(ig, media_id, args.post, op) for op in discovery["operations"]]
    child = probe_child_rest(ig, media_id, args.post, args.parent_comment_id)
    result = {
        "schema": "instagram-current-docids-v1",
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "ok" if any(row.get("ok") for row in executions) else "failed",
        "post": args.post,
        "media_id_digest": sha(media_id.encode("ascii")),
        "proxy": args.proxy,
        "authentication": "none",
        "cookies_read": False,
        "login_state_read": False,
        "browser_profile_read": False,
        "challenge_solved": False,
        "identity_rotated": False,
        "paid_calls": 0,
        "complete": False,
        "discovery": discovery,
        "executions": executions,
        "child_rest": child,
        "limitations": [
            "Relay doc ids are site-published static identifiers, not credentials.",
            "Both executed queries expose a bounded logged-out comment window; neither proves a complete tree.",
            "The site's child_comments REST route is recorded only as an anonymous boundary, never as a login workaround.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": result["schema"], "status": result["status"],
                      "operations": len(discovery["operations"]),
                      "executed_ok": sum(1 for row in executions if row.get("ok")),
                      "result_sha256": sha(marker.read_bytes())}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2

if __name__ == "__main__":
    raise SystemExit(main())
