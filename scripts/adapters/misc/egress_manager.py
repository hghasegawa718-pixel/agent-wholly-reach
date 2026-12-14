# -*- coding: utf-8 -*-
"""Egress self-healing manager for agent-wholly-reach / deep-research-loop.

Free proxy endpoints expire; a hardcoded GDELT-specific egress silently rots and
the target starts returning HTTP 429 again.  This tool keeps a verified-clean
egress in the AWR proxy pool and can wrap any plugin command so it runs through
a currently-working egress.

Commands:
  refresh   Find a proxy whose egress returns GDELT 200 (not 429), write it to
            the pool under the GDELT region, and remember it in a cache file.
  status    Show the cached egress and re-verify it right now.
  wrap CMD  Run CMD (any argv) with HTTP(S)_PROXY set to a verified egress.
            If the cached one is dead, refresh first.  Falls back to no proxy.

Design notes:
  - Verification is by ACTUAL GDELT response (len>500 + no 429), not by IP alone:
    we measured that some egress IPs are 429'd while others return 200.
  - Explicit HTTP(S)_PROXY wins over the plugin's rotation, so `wrap` is
    deterministic and does not pollute the general rotation pool.
  - No credentials, no writes outside the user's own proxy pool / cache.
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

import argparse, json, os, subprocess, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

GDELT_PROBE = ("https://api.gdeltproject.org/api/v2/doc/doc"
               "?query=artificial%20intelligence&mode=artlist&maxrecords=5&format=json")
IPAPI = "http://ip-api.com/json/?fields=status,countryCode,query,isp"
PROXY_API = ("https://api.proxyscrape.com/v4/free-proxy-list/get"
             "?request=display_proxies&proxy_format=protocolipport&format=json&limit=100")
# Multiple independent free-list sources (gh-proxy research 2026-12-01).  A
# single exhausted source was the root cause of GDELT_OK_PROXIES=0; a union of
# sources + dedup yields more candidates to probe.  Each source is tried
# independently and failures are ignored.  All are attribution-free public lists.
PROXY_APIS = [
    PROXY_API,
    "https://proxifly.dev/api/proxies?format=json&limit=100",
    "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/all/data.json",
]
CACHE_NAME = "gdelt_egress.json"
REGION = "GDELT"

def cache_path() -> Path:
    ov = os.environ.get("AWR_PROXY_FILE")
    base = Path(ov).expanduser().parent if ov else (Path(os.environ.get("APPDATA", str(Path.home()))))
    return base / "agent-wholly-reach" / CACHE_NAME

def _fetch(url: str, proxy: str = "", timeout: int = 18) -> bytes:
    if proxy:
        handler = urllib.request.ProxyHandler({"http": proxy, "https": proxy})
    else:
        handler = urllib.request.ProxyHandler({})
    op = urllib.request.build_opener(handler)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return op.open(req, timeout=timeout).read()

def verify(proxy: str) -> dict | None:
    """Return {url,ip,cc,isp} only if this proxy's egress gets GDELT 200."""
    try:
        info = json.loads(_fetch(IPAPI, proxy, 10).decode("utf-8", "replace"))
        if info.get("status") != "success" or not info.get("query"):
            return None
        body = _fetch(GDELT_PROBE, proxy, 15)
        if len(body) <= 500:
            return None
        return {"url": proxy, "ip": info["query"], "cc": info.get("countryCode", ""),
                "isp": str(info.get("isp", ""))[:40], "verified_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    except urllib.error.HTTPError as e:
        return None  # 429 or other -> not usable
    except Exception:
        return None

def _candidates() -> list[str]:
    """Aggregate proxy URLs from all free-list sources, deduped and validated."""
    raw_items: list[str] = []
    for api in PROXY_APIS:
        try:
            text = _fetch(api, timeout=20).decode("utf-8", "replace")
            data = json.loads(text)
        except Exception:
            continue
        # proxyscrape uses {"proxies":[{"proxy":..,"protocol":..}]}; proxifly
        # uses a flat list of {"ip","port","protocols":[...]} or {"proxy":..}.
        entries = data.get("proxies", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
        for p in entries:
            if not isinstance(p, dict):
                if isinstance(p, str) and "://" in p:
                    raw_items.append(p)
                continue
            u = p.get("proxy") or p.get("url") or ""
            if u:
                if "://" not in u:
                    u = f"{p.get('protocol', p.get('protocols', ['http'])[0] if isinstance(p.get('protocols'), list) and p.get('protocols') else 'http')}://{u}"
                raw_items.append(u)
            elif p.get("ip") and p.get("port"):
                proto = "http"
                pl = p.get("protocols")
                if isinstance(pl, list) and pl:
                    proto = pl[0]
                raw_items.append(f"{proto}://{p['ip']}:{p['port']}")
    # validate + dedup (preserve order)
    seen: set[str] = set()
    out: list[str] = []
    for u in raw_items:
        u = u.strip()
        if u in seen:
            continue
        seen.add(u)
        try:
            from urllib.parse import urlparse
            pa = urlparse(u)
            if pa.scheme in ("http", "https", "socks5", "socks5h", "socks4", "socks4a") and pa.hostname and pa.port:
                out.append(u)
        except Exception:
            continue
    # Cap probing to a bounded, source-interleaved sample: an all-source union
    # can be 10k+ endpoints; probing every one is wasteful and abusive.  Round-
    # robin across schemes (http vs socks) keeps diversity.  Override via env.
    try:
        cap = max(50, int(os.environ.get("AWR_EGRESS_PROBE_CAP", "800")))
    except ValueError:
        cap = 800
    if len(out) > cap:
        http = [u for u in out if u.startswith("http")]
        other = [u for u in out if not u.startswith("http")]
        picked: list[str] = []
        hi = oi = 0
        while len(picked) < cap and (hi < len(http) or oi < len(other)):
            if hi < len(http):
                picked.append(http[hi]); hi += 1
            if oi < len(other) and len(picked) < cap:
                picked.append(other[oi]); oi += 1
        out = picked
    return out

def _write_pool(proxy_url: str) -> bool:
    """Mirror the verified egress into the AWR proxy pool (region GDELT)."""
    try:
        sys.path.insert(0, str(_SKILL_ROOT))
        from agent_wholly_reach import proxy as P
        for name in ("gdelt-auto", "gdelt-se"):
            P.remove(name)
        P.add("gdelt-auto", proxy_url, REGION)
        # mark verified
        data = P._read()
        for item in data.get("proxies", []):
            if item.get("name") == "gdelt-auto":
                item["verified"] = True
        P._write(data)
        return True
    except Exception as exc:
        print(f"[egress] pool update failed: {exc}", file=sys.stderr)
        return False

def cmd_refresh(args) -> int:
    cached = None
    if args.proxy:
        cached = verify(args.proxy)
    if not cached:
        pool = _candidates()
        print(f"[egress] probing {len(pool)} candidates for a GDELT-clean egress...", file=sys.stderr)
        with ThreadPoolExecutor(max_workers=20) as ex:
            for r in ex.map(verify, pool):
                if r:
                    cached = r
                    break
    if not cached:
        print(json.dumps({"ok": False, "error": "NO_CLEAN_EGRESS"}, ensure_ascii=False))
        return 2
    cp = cache_path(); cp.parent.mkdir(parents=True, exist_ok=True)
    cp.write_text(json.dumps(cached, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    pool_ok = _write_pool(cached["url"])
    print(json.dumps({"ok": True, "egress": cached, "pool_updated": pool_ok}, ensure_ascii=False))
    return 0

def cached_egress() -> dict | None:
    cp = cache_path()
    if not cp.is_file(): return None
    try: return json.loads(cp.read_text(encoding="utf-8"))
    except Exception: return None

def cmd_status(args) -> int:
    e = cached_egress()
    if not e:
        print(json.dumps({"ok": False, "error": "NO_CACHE"}, ensure_ascii=False)); return 2
    alive = verify(e.get("url", ""))
    out = {"ok": bool(alive), "cached": e, "alive_now": alive}
    print(json.dumps(out, ensure_ascii=False))
    return 0 if alive else 1

def cmd_wrap(args) -> int:
    e = cached_egress()
    usable = verify(e["url"]) if e else None
    if not usable:
        # try to refresh once
        with ThreadPoolExecutor(max_workers=20) as ex:
            for r in ex.map(verify, _candidates()):
                if r:
                    usable = r
                    cp = cache_path(); cp.parent.mkdir(parents=True, exist_ok=True)
                    cp.write_text(json.dumps(usable, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                    _write_pool(usable["url"])
                    break
    env = dict(os.environ)
    if usable:
        for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
            env[k] = usable["url"]
        env.setdefault("NO_PROXY", "127.0.0.1,localhost,::1")
        print(f"[egress] using {usable['cc']} {usable['url']}", file=sys.stderr)
    else:
        for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
            env.pop(k, None)
        print("[egress] no clean egress; running direct", file=sys.stderr)
    return subprocess.run(args.cmd, env=env).returncode

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("refresh"); pr.add_argument("--proxy", default=""); pr.set_defaults(fn=cmd_refresh)
    st = sub.add_parser("status"); st.set_defaults(fn=cmd_status)
    wr = sub.add_parser("wrap"); wr.add_argument("cmd", nargs="+"); wr.set_defaults(fn=cmd_wrap)
    args = ap.parse_args(argv)
    return args.fn(args)

if __name__ == "__main__":
    raise SystemExit(main())
