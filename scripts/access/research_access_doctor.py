"""Access doctor: which NON-anonymous routes are usable on this machine right now (v2.0).

Reports env key presence (never values), probes the user's local wx_channels_download
service (short timeout, localhost only), checks the authorized-browser profile directory and,
if research_authorized_browser.py exists, its `status` subcommand (60 s timeout, failures
tolerated). Emits one JSON report with a per-boundary matrix:
  boundary -> {anonymous_status, authorized_routes:[{route, access_mode, ready, needs}]}
No network call leaves localhost; no key, cookie or token is read beyond presence checks.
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
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

SCHEMA = "research-access-doctor-v2.0"
ENV_KEYS = ["YOUTUBE_API_KEY", "REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "REDDIT_USER_AGENT",
            "REDDIT_USERNAME", "REDDIT_PASSWORD", "X_BEARER_TOKEN", "APIFY_TOKEN", "DATAXAPI_API_KEY",
            "EVERYINFRA_API_KEY", "CRAWLORA_API_KEY", "OPENROUTER_API_KEY"]

ANON = {
    "wechat_channels_comments": "blocked: native comment CGI needs WeixinJSBridge/h5AuthToken (401 / Cannot POST)",
    "wechat_mp_comments": "blocked: appmsg_comment needs client key/pass_ticket from WeChat client",
    "x_timeline": "bounded: login wall; only mirror samples",
    "x_protected": "impossible: protected posts need the owner's approval",
    "xiaohongshu_full_comments": "bounded: first page only without login",
    "instagram_child_replies": "bounded: child replies require login",
    "weibo_deep_comments": "bounded: deep pagination requires login",
    "facebook_reply_tree": "bounded: reply tree requires login",
    "tiktok_region": "bounded: region-gated content",
    "reddit_realtime_tree": "bounded: .json 403; archive snapshots only",
    "youtube_full_tree": "bounded: Innertube comment windows",
    "bilibili_guest_limit": "bounded: guest reply pagination capped",
    "zhihu_comments": "bounded: anti-bot signature; partial windows",
}


def env_presence() -> dict[str, bool]:
    return {k: bool((os.environ.get(k) or "").strip()) for k in ENV_KEYS}


def probe_wxdl(timeout: float) -> dict[str, Any]:
    try:
        import research_wechat_channels_wxdl as wx
        results = [wx.probe_base(b, timeout) for b in wx.DEFAULT_BASES]
        up = [r for r in results if r["up"]]
        return {"service_up": bool(up), "ready": any(r.get("channels_available") for r in up),
                "results": results}
    except Exception as exc:  # pragma: no cover - defensive
        return {"service_up": False, "ready": False, "error": type(exc).__name__}


def auth_profile() -> dict[str, Any]:
    custom = os.environ.get("DRL_AUTH_PROFILE")
    path = Path(custom) if custom else Path(os.environ.get("USERPROFILE") or Path.home()) / \
        ".deep-research-loop" / "authorized-profile"
    return {"path": str(path), "exists": path.is_dir(), "source": "DRL_AUTH_PROFILE" if custom else "default"}


def auth_browser_status(timeout: float = 60.0) -> dict[str, Any]:
    script = SCRIPTS / "research_authorized_browser.py"
    if not script.is_file():
        return {"script_present": False}
    try:
        proc = subprocess.run([sys.executable, str(script), "status"], capture_output=True, text=True,
                              timeout=timeout, encoding="utf-8", errors="replace")
    except (subprocess.TimeoutExpired, OSError) as exc:
        return {"script_present": True, "ran": False, "error": type(exc).__name__}
    parsed = None
    for line in reversed((proc.stdout or "").strip().splitlines()):
        try:
            parsed = json.loads(line)
            break
        except json.JSONDecodeError:
            continue
    return {"script_present": True, "ran": True, "returncode": proc.returncode, "status": parsed,
            "stderr_tail": (proc.stderr or "")[-300:] if proc.returncode else ""}


def _sites_ready(status: dict[str, Any]) -> set[str]:
    """Best-effort: which sites the authorized browser reports as logged in / ready."""
    st = status.get("status") if isinstance(status, dict) else None
    ready: set[str] = set()
    if not isinstance(st, dict):
        return ready
    for key in ("sites", "logged_in", "sessions", "platforms"):
        val = st.get(key)
        if isinstance(val, dict):
            for site, v in val.items():
                ok = v if isinstance(v, bool) else (isinstance(v, dict) and bool(
                    v.get("logged_in") or v.get("ready") or v.get("ok")))
                if ok:
                    ready.add(str(site).lower())
        elif isinstance(val, list):
            for v in val:
                if isinstance(v, str):
                    ready.add(v.lower())
                elif isinstance(v, dict) and (v.get("logged_in") or v.get("ready")):
                    ready.add(str(v.get("site") or v.get("name") or "").lower())
    return ready


def build_matrix(env: dict[str, bool], wx: dict[str, Any], prof: dict[str, Any],
                 ab: dict[str, Any]) -> dict[str, Any]:
    ab_present = bool(ab.get("script_present"))
    sites = _sites_ready(ab)
    ab_ok = ab_present and ab.get("ran") and ab.get("returncode") == 0

    def browser(site: str) -> dict[str, Any]:
        ready = bool(ab_ok and prof["exists"] and site in sites)
        needs = []
        if not ab_present:
            needs.append("research_authorized_browser.py (not installed yet)")
        if not prof["exists"]:
            needs.append(f"user-authorized profile dir {prof['path']}")
        if ab_present and site not in sites:
            needs.append(f"user logs in to {site} in the authorized profile")
        return {"route": f"authorized_browser:{site}", "access_mode": "authorized_session",
                "ready": ready, "needs": needs}

    def key(route: str, names: list[str], extra: str = "") -> dict[str, Any]:
        miss = [n for n in names if not env.get(n)]
        needs = [f"env {n}" for n in miss] + ([extra] if extra else [])
        return {"route": route, "access_mode": "official_api" if route.startswith("official") else "licensed_service",
                "ready": not miss, "needs": needs}

    reddit_keys = ["REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "REDDIT_USER_AGENT"]
    wx_route = {"route": "wx_channels_download_local_api", "access_mode": "user_client_bridge",
                "ready": bool(wx.get("ready")),
                "needs": [] if wx.get("ready") else (
                    ["open a 视频号 video in WeChat PC so the page connects"] if wx.get("service_up") else
                    ["user installs & starts wx_channels_download (installs its own cert/proxy)",
                     "WeChat PC logged in"])}
    m: dict[str, list[dict[str, Any]]] = {
        "wechat_channels_comments": [wx_route, key("dataxapi:wechat_channels", ["DATAXAPI_API_KEY"])],
        "wechat_mp_comments": [
            {"route": "wechat_pc_client_manual", "access_mode": "user_client_bridge", "ready": False,
             "needs": ["no open-source local API found that exposes 公众号 comment lists (wx_channels_download "
                       "/api/mp/* has no comment endpoint); user must read in WeChat client"]},
            key("dataxapi:wechat_mp", ["DATAXAPI_API_KEY"])],
        "x_timeline": [key("official_api:x-user-timeline", ["X_BEARER_TOKEN"], "--max-usd budget"),
                       browser("x"), key("apify:x", ["APIFY_TOKEN"])],
        "x_protected": [browser("x") | {"needs": browser("x")["needs"] + [
            "user's account must already follow/be approved by the protected account"]}],
        "xiaohongshu_full_comments": [browser("xiaohongshu"), key("dataxapi:xiaohongshu", ["DATAXAPI_API_KEY"])],
        "instagram_child_replies": [browser("instagram"), key("apify:instagram", ["APIFY_TOKEN"])],
        "weibo_deep_comments": [browser("weibo"), key("dataxapi:weibo", ["DATAXAPI_API_KEY"])],
        "facebook_reply_tree": [browser("facebook"), key("apify:facebook", ["APIFY_TOKEN"])],
        "tiktok_region": [browser("tiktok"), key("apify:tiktok", ["APIFY_TOKEN"])],
        "reddit_realtime_tree": [key("official_api:reddit-thread", reddit_keys,
                                     "existing Reddit app only (new apps closed 2026-10-31)"),
                                 browser("reddit")],
        "youtube_full_tree": [key("official_api:youtube-comments", ["YOUTUBE_API_KEY"])],
        "bilibili_guest_limit": [browser("bilibili")],
        "zhihu_comments": [browser("zhihu"), key("dataxapi:zhihu", ["DATAXAPI_API_KEY"])],
    }
    return {b: {"anonymous_status": ANON[b], "authorized_routes": m[b],
                "any_ready": any(r["ready"] for r in m[b])} for b in ANON}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--output-dir", default=None)
    ap.add_argument("--wxdl-timeout", type=float, default=1.5)
    ap.add_argument("--skip-browser-status", action="store_true")
    ap.add_argument("--probe-egress", action="store_true",
                    help="also probe DNS/TCP/TLS/HTTP per platform, separating "
                         "unreachable_from_here from blocked_by_platform")
    ap.add_argument("--egress-timeout", type=float, default=8.0)
    ap.add_argument("--egress-only", default=None,
                    help="comma separated subset for --probe-egress, e.g. weibo,zhihu,36kr")
    args = ap.parse_args(argv)
    env = env_presence()
    wx = probe_wxdl(args.wxdl_timeout)
    prof = auth_profile()
    ab = {"skipped": True} if args.skip_browser_status else auth_browser_status()
    matrix = build_matrix(env, wx, prof, ab)
    report = {"schema": SCHEMA, "checked_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "env_presence": env, "key_values_read": False, "wx_channels_download": wx,
              "authorized_profile": prof, "authorized_browser": ab, "matrix": matrix,
              "ready_boundaries": [b for b, v in matrix.items() if v["any_ready"]],
              "note": "Non-anonymous routes; results must be labeled with their access_mode and are never "
                      "counted as anonymous coverage."}
    if args.probe_egress:
        targets = None
        if args.egress_only:
            import research_egress_probe as egress_probe

            keep = {n.strip() for n in args.egress_only.split(",") if n.strip()}
            targets = {k: v for k, v in egress_probe.DEFAULT_TARGETS.items() if k in keep}
        import research_egress_probe as egress_probe

        report["egress"] = egress_probe.probe_all(targets, timeout=args.egress_timeout)
        report["note"] += (" Egress buckets separate 'unreachable_from_here' (your network/proxy) from "
                           "'blocked_by_platform' (captcha/WAF/login/quota).")
    if args.output_dir:
        out = Path(args.output_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "access-doctor.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
