"""Per-platform readability matrix: which sources can actually be read right now.

`drl.py platforms` answers the question the old docs answered with a static list:
*for this machine, at this moment, which platforms resolve, which are walled, and which
route would serve them*. Reachability is measured with the same classifier the transport
layer uses (`research_egress_probe`), so a "platform blocked" verdict here means the same
thing it means during a real fetch.

    python scripts/research_platform_matrix.py                 # reachability only (fast)
    python scripts/research_platform_matrix.py --deep          # + one site: search per platform
    python scripts/research_platform_matrix.py --only weibo,zhihu --deep
    python scripts/research_platform_matrix.py --no-cache

Stdlib only. Anonymous: no cookies, no credentials.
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
import concurrent.futures
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

import research_egress_probe as egress  # noqa: E402
import research_platform_search as platform_search  # noqa: E402

SCHEMA = "drl-platform-matrix-v1"
CACHE_TTL = 3600


def cache_path() -> Path:
    base = Path.home() / "AppData" / "Local" / "deep-research-loop"
    if not base.parent.is_dir():
        base = Path.home() / ".cache" / "deep-research-loop"
    return base / "platform-matrix.json"


def platform_domains() -> dict[str, str]:
    """platform -> primary https URL for a reachability probe."""
    out: dict[str, str] = {}
    for name, domain in platform_search.ALL_DOMAINS.items():
        scheme = "https"
        out[name] = f"{scheme}://{domain}/"
    return out


def probe_platform(name: str, url: str, timeout: float) -> dict[str, Any]:
    result = egress.probe_one(url, timeout=timeout)
    bucket = ("reachable" if result["reachable"] else
              "unreachable_from_here" if result["unreachable_from_here"] else
              "blocked_by_platform")
    return {
        "platform": name,
        "url": url,
        "bucket": bucket,
        "http_status": result.get("http_status"),
        "visible_chars": result.get("visible_chars"),
        "walls": result.get("walls") or [],
        "reason": result.get("reason"),
        "fake_ip_dns": bool(result.get("fake_ip_dns")),
        "ms": result.get("ms"),
    }


def deep_probe(name: str, query: str, timeout: float) -> dict[str, Any]:
    """One site: scoped search through the multi-backend pool (never a single provider)."""
    try:
        result = platform_search._multi_backend_fallback(
            platform_search.ALL_DOMAINS[name], [platform_search.ALL_DOMAINS[name]],
            query, int(timeout), None)
    except Exception as exc:  # noqa: BLE001 - a matrix run must not die on one platform
        return {"platform": name, "search_status": "error", "search_error": type(exc).__name__}
    items = result.get("items") or []
    return {
        "platform": name,
        "search_status": result.get("status"),
        "search_route": result.get("route"),
        "search_result_count": len(items),
        "search_sample": [i.get("url") for i in items[:2]],
        "search_attempts": result.get("fallback_attempts"),
    }


def build_matrix(*, deep: bool = False, only: list[str] | None = None,
                 query: str = "AI", timeout: float = 8.0, workers: int = 8) -> dict[str, Any]:
    domains = platform_domains()
    if only:
        keep = {n.strip() for n in only if n.strip()}
        unknown = keep - set(domains)
        if unknown:
            raise ValueError(f"unknown platform(s): {sorted(unknown)}; known: {sorted(domains)}")
        domains = {k: v for k, v in domains.items() if k in keep}

    started = time.time()
    rows: dict[str, dict[str, Any]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(probe_platform, name, url, timeout): name
                   for name, url in domains.items()}
        for future in concurrent.futures.as_completed(futures):
            row = future.result()
            rows[row["platform"]] = row

    if deep:
        # Sequential-ish: search providers throttle per host, so keep concurrency small.
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            futures = {pool.submit(deep_probe, name, query, timeout): name for name in rows}
            for future in concurrent.futures.as_completed(futures):
                row = future.result()
                rows[row["platform"]].update(row)

    buckets: dict[str, list[str]] = {"reachable": [], "blocked_by_platform": [],
                                     "unreachable_from_here": []}
    for name, row in rows.items():
        buckets[row["bucket"]].append(name)

    readable = [n for n, r in rows.items() if r["bucket"] == "reachable"]
    if deep:
        readable_with_results = [n for n, r in rows.items()
                                 if r.get("search_result_count", 0) > 0]
    else:
        readable_with_results = []

    return {
        "schema": SCHEMA,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "anonymous": True,
        "cookies_read": False,
        "deep": deep,
        "query": query if deep else None,
        "platforms": len(rows),
        "buckets": buckets,
        "readable": sorted(readable),
        "readable_with_results": sorted(readable_with_results),
        "elapsed_ms": int((time.time() - started) * 1000),
        "rows": {k: rows[k] for k in sorted(rows)},
        "interpretation": {
            "reachable": "域名可达且有实质正文——可读性问题在解析/登录态，不在网络",
            "blocked_by_platform": "网络通但被挡（验证码/安全检测/登录墙/区域）——走镜像或浏览器级",
            "unreachable_from_here": "本机到不了（DNS/TCP/TLS/超时）——换出口，换平台没意义",
            "readable_with_results": "deep 模式下真的搜到了该站的结果——这才是'能读'的证据",
        },
    }


def load_cache(max_age: float = CACHE_TTL) -> dict[str, Any] | None:
    path = cache_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    stamped = data.get("checked_at")
    if not stamped:
        return None
    try:
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(stamped)).total_seconds()
    except ValueError:
        return None
    return data if age < max_age else None


def save_cache(matrix: dict[str, Any]) -> None:
    path = cache_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(matrix, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass


def render_table(matrix: dict[str, Any]) -> str:
    lines = [f"platform matrix — {matrix['checked_at']}  (deep={matrix['deep']})",
             f"{'platform':18s} {'bucket':22s} status  chars  walls"]
    for name, row in matrix["rows"].items():
        walls = ",".join(w.split(":")[0] for w in (row.get("walls") or [])) or "-"
        lines.append(f"{name:18s} {row['bucket']:22s} {str(row.get('http_status') or '-'):6s} "
                     f"{str(row.get('visible_chars') or 0):6s} {walls}")
        if matrix["deep"]:
            lines.append(f"{'':18s} search={row.get('search_status')} "
                         f"hits={row.get('search_result_count')} via={row.get('search_route')}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--deep", action="store_true", help="also run one site: search per platform")
    parser.add_argument("--only", default=None, help="comma separated platform names")
    parser.add_argument("--query", default="AI")
    parser.add_argument("--timeout", type=float, default=8.0)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument("--format", choices=("json", "table"), default="json")
    parser.add_argument("--output", default=None)
    args = parser.parse_args(argv)

    only = [p for p in (args.only or "").split(",") if p.strip()] or None
    if not args.no_cache and not only and not args.deep:
        cached = load_cache()
        if cached:
            cached["cache_hit"] = True
            print(render_table(cached) if args.format == "table"
                  else json.dumps(cached, ensure_ascii=False, indent=1))
            return 0

    try:
        matrix = build_matrix(deep=args.deep, only=only, query=args.query,
                              timeout=args.timeout, workers=args.workers)
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 2
    if not only and not args.deep:
        save_cache(matrix)
    if args.output:
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(matrix, ensure_ascii=False, indent=1), encoding="utf-8")
        matrix["output"] = str(path)
    print(render_table(matrix) if args.format == "table"
          else json.dumps(matrix, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
