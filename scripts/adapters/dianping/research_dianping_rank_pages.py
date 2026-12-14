"""Read more public Dianping ranklist rows through anonymous start windows.

The ranklist SSR state exposes 158 shop ids but only 10 decoded rows. Public
request parameter start=10,20,... returns different bounded windows of 10 rows
from the same anonymous page. This adapter walks those windows, unions rows by
shop id and saves every raw HTML response with SHA-256. Shop detail and review
pages still redirect to verification or login; no login, cookie, token, browser
profile, CAPTCHA solving or identity rotation is used, and complete=false.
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
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from research_dianping_rank import decode_state, rank_type  # noqa: E402

SCHEMA = "research-dianping-rank-pages-v1"
UA = ("Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Mobile Safari/537.36")
STATE_RE = re.compile(r"window\.__INITIAL_STATE__\s*=\s*(\{.*?\})\s*</script>", re.S)


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def with_start(url: str, start: int) -> str:
    parts = urlsplit(url)
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k != "start"]
    query.append(("start", str(start)))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


def fetch(url: str, timeout: int, proxy: str | None) -> tuple[int, bytes]:
    request = Request(url, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"})
    if proxy:
        import urllib.request as ur
        opener = ur.build_opener(ur.ProxyHandler({"http": proxy, "https": proxy}))
        with opener.open(request, timeout=timeout) as response:
            return response.status, response.read(8_000_001)
    with urlopen(request, timeout=timeout) as response:
        return response.status, response.read(8_000_001)


def run(args: argparse.Namespace) -> int:
    if not 1 <= args.step <= 100 or not 0 <= args.max_start <= 2000:
        raise ValueError("step_1_100_max_start_0_2000_required")
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    marker = out / "dianping-rank-pages-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    rows: dict[Any, dict[str, Any]] = {}
    receipts: list[dict[str, Any]] = []
    hint: int | None = None
    all_ids: set[Any] = set()
    for start in range(0, args.max_start + 1, args.step):
        url = with_start(args.url, start)
        try:
            status, raw = fetch(url, args.timeout, args.proxy)
        except Exception as exc:
            receipts.append({"start": start, "url": url, "status": None,
                             "error": type(exc).__name__, "raw_file": None})
            continue
        name = f"rank-start-{start}.html"
        (out / name).write_bytes(raw)
        match = STATE_RE.search(raw.decode("utf-8", "replace"))
        receipt: dict[str, Any] = {"start": start, "url": url, "status": status,
                                   "bytes": len(raw), "sha256": sha256(raw),
                                   "raw_file": name}
        if not match or status != 200:
            receipt["error"] = "initial_state_not_found"
            receipts.append(receipt)
            continue
        state = json.loads(match.group(1))
        decoded = decode_state(state)
        shop = state.get("shopInfo") or {}
        ids = [v for v in (shop.get("shopIds") or []) if isinstance(v, (int, str))]
        all_ids.update(ids)
        if isinstance(decoded.get("shop_id_count"), int):
            hint = decoded["shop_id_count"]
        fresh = 0
        for row in decoded.get("shop_rows") or []:
            key = row.get("shop_id")
            if key is not None and key not in rows:
                rows[key] = dict(row)
                rows[key]["source_start"] = start
                fresh += 1
        receipt.update({"rows": len(decoded.get("shop_rows") or []), "fresh": fresh,
                        "state_start": shop.get("start"),
                        "shop_id_count": decoded.get("shop_id_count")})
        receipts.append(receipt)
    values = sorted(rows.values(), key=lambda row: str(row.get("shop_id")))
    for row in values:
        row.pop("sources", None)
    result = {
        "schema": SCHEMA, "created_at": utc_now(), "status": "ok" if values else "failed",
        "url": args.url, "rank": rank_type(args.url), "starts": len(receipts),
        "shop_id_hint": hint, "unique_ids_seen": len(all_ids),
        "unique_rows": len(values), "rows": values, "receipts": receipts,
        "authentication": "none", "cookies_read": False,
        "login_or_profile_read": False, "challenge_bypass": False,
        "complete": False,
        "limitations": [
            "Each start window is a bounded anonymous SSR sample; windows may overlap.",
            "Shop detail and review pages still require verification or login for anonymous clients.",
            "Platform shop-id counts are hints, not proof that all rows were read.",
            "No login, cookie, token, browser profile, CAPTCHA solving or identity rotation is used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "status", "starts",
                                             "shop_id_hint", "unique_ids_seen",
                                             "unique_rows", "complete")}, ensure_ascii=True))
    return 0 if values else 2


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", default="https://m.dianping.com/an/ranklist/musteat2023/page/index?cityid=1&ranktype=3")
    p.add_argument("--step", type=int, default=10)
    p.add_argument("--max-start", type=int, default=150)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--proxy")
    p.add_argument("--timeout", type=int, default=25)
    args = p.parse_args(argv)
    try:
        return run(args)
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": str(exc)[:200]}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
