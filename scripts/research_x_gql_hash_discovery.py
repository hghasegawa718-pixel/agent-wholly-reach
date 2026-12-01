"""Discover X's current logged-out SearchByRawQuery GraphQL hash and test guest access.

No account, user cookie, saved browser profile, challenge solve, identity
rotation or paid call. A guest token is minted in memory and never written.
"""
from __future__ import annotations
import os
import argparse, datetime, hashlib, importlib.util, json, re, sys
from pathlib import Path
from curl_cffi import requests as creq

HERE = Path(__file__).resolve().parent
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"
BASE = "https://abs.twimg.com/x-web/x-web/"
ENTRY = re.compile(r"https://abs\.twimg\.com/x-web/x-web/entry-client-logged-out-[A-Za-z0-9_-]+\.js")
ASSETS = re.compile(r"assets/[A-Za-z0-9_-]+\.js")
QUERIES = {
    name: re.compile(r"params:\{id:`([A-Za-z0-9_-]+)`,metadata:\{\},name:`" + name + r"`")
    for name in ("SearchByRawQuery", "UserTweets", "TweetResultByRestId", "UserByScreenName")
}


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def load_guest_module():
    path = HERE / "research_x_guest_gql.py"
    spec = importlib.util.spec_from_file_location("x_guest_probe", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    ap.add_argument("--max-bundles", type=int, default=600)
    ap.add_argument("--query", default="test")
    args = ap.parse_args()
    out = Path(args.output_dir).resolve()
    marker = out / "x-gql-hash-result.json"
    if marker.exists():
        print(json.dumps({"status": "failed", "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=False)
    proxy = {"http": args.proxy, "https": args.proxy}
    html = creq.get("https://x.com/", timeout=45, headers={"User-Agent": UA, "Accept": "text/html"},
                    impersonate="chrome", proxies=proxy).text
    entry_match = ENTRY.search(html)
    if not entry_match:
        raise SystemExit("entry_client_not_found")
    entry_url = entry_match.group(0)
    entry_raw = creq.get(entry_url, timeout=60, headers={"User-Agent": UA}, impersonate="chrome", proxies=proxy).content
    (out / "entry.js").write_bytes(entry_raw)
    entry_text = entry_raw.decode("utf-8", "replace")
    queue = sorted(set(ASSETS.findall(entry_text)))
    seen, found = set(), []
    fetched = 0
    while queue and fetched < args.max_bundles:
        asset = queue.pop(0)
        if asset in seen:
            continue
        seen.add(asset)
        try:
            raw = creq.get(BASE + asset, timeout=30, headers={"User-Agent": UA},
                           impersonate="chrome", proxies=proxy).content
        except Exception as exc:
            continue
        fetched += 1
        text = raw.decode("utf-8", "replace")
        for operation, pattern in QUERIES.items():
            match = pattern.search(text)
            if match:
                if operation == "SearchByRawQuery":
                    (out / "search-query-bundle.js").write_bytes(raw)
                found.append({"operation": operation, "asset": asset, "hash": match.group(1),
                              "bundle_sha256": sha(raw), "bundle_bytes": len(raw)})
        for nxt in ASSETS.findall(text):
            if nxt not in seen:
                queue.append(nxt)
    uniq = {}
    for row in found:
        uniq.setdefault((row["operation"], row["hash"]), row)
    app_version = re.search(r'data-app-version="([^"]+)"', html)
    guest_mod = load_guest_module()
    guest = guest_mod.XGuestClient(proxy=args.proxy, timeout=45)
    guest_result = {"activated": False}
    try:
        guest._activate()
        guest_result["activated"] = True
        data, digest = guest.query("UserByScreenName", guest_mod.USER_HASHES,
                                   {"screen_name": "X", "withSafetyModeUserFields": True})
        guest_result["control_ok"] = bool((((data.get("user") or {}).get("result")) or {}).get("rest_id"))
        guest_result["control_response_sha256"] = digest
    except Exception as exc:
        guest_result["error"] = type(exc).__name__ + ": " + str(exc)[:250]
    search_probes = []
    search_rows = [row for row in uniq.values() if row["operation"] == "SearchByRawQuery"]
    if guest_result["activated"] and search_rows:
        for row in search_rows:
            op_hash = row["hash"]
            for product in ("Top", "Latest"):
                variables = {"rawQuery": args.query, "product": product,
                             "querySource": "typed_query", "count": 20,
                             "cursor": None, "withMediaGridTweet": False}
                probe = {"hash": op_hash, "product": product,
                         "variables_shape": {k: ("null" if v is None else "present") for k, v in variables.items()}}
                try:
                    data, digest = guest.query("SearchByRawQuery", (op_hash,), variables,
                                               extra_variables=guest_mod.RELAY_INTERNAL)
                    entries = ((((data.get("search_by_raw_query") or {}).get("search_timeline") or {})
                                .get("timeline") or {}).get("entries") or [])
                    probe.update({"ok": True, "response_sha256": digest, "entries": len(entries)})
                except Exception as exc:
                    probe.update({"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:250]})
                search_probes.append(probe)
    result = {
        "schema": "x-gql-hash-discovery-v1",
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "ok" if search_rows and guest_result.get("control_ok") else "failed",
        "app_version": app_version.group(1) if app_version else None,
        "entry_url": entry_url,
        "entry_sha256": sha(entry_raw),
        "proxy": args.proxy,
        "authentication": "site_minted_guest_token_in_memory_only",
        "user_cookie_read": False,
        "login_state_read": False,
        "browser_profile_read": False,
        "challenge_solved": False,
        "identity_rotated": False,
        "paid_calls": 0,
        "complete": False,
        "bundles_seen": len(seen), "bundles_fetched": fetched,
        "query_operations": sorted(uniq.values(), key=lambda r: (r["operation"], r["hash"])),
        "operation_hashes": {name: sorted({row["hash"] for row in uniq.values() if row["operation"] == name})
                             for name in QUERIES},
        "guest_control": guest_result,
        "search_probes": search_probes,
        "limitations": ["Guest token access to SearchByRawQuery is a separate server decision; a discovered hash does not grant search access."],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "operations": len(uniq),
                      "guest_control": guest_result.get("control_ok"), "probes": len(search_probes),
                      "result_sha256": sha(marker.read_bytes())}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2

if __name__ == "__main__":
    raise SystemExit(main())
