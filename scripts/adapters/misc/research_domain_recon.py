"""Domain reconnaissance: subdomains, host/IP pairs and mail records, without an API key.

Design note — why this does not use theHarvester.
  theHarvester (laramies/theHarvester) is GPL-2.0-only, so its code cannot enter this MIT
  bundle. But the sources it aggregates are independent public services. Talking to those
  directly gives the same data with no licence entanglement — and no key.

Measured 2026-11-29 for github.com:
    crt.sh         200  1,238 certificates -> 120 unique subdomains
    hackertarget   200  51 host,ip pairs
    certspotter    200  65 issuances -> 45 unique subdomains
    dns.google     200  MX -> github-com.mail.protection.outlook.com
    alienvault OTX     connection error in this environment (excluded)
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
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

SCHEMA = "research-domain-recon-v1"
UA = "Mozilla/5.0 (compatible; agent-wholly-reach/0.3)"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def get(url: str, timeout: int = 40, accept: str = "application/json") -> tuple[int | None, str]:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(2_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read(600).decode("utf-8", "replace")
    except Exception as e:
        return None, type(e).__name__


def crtsh(domain: str, timeout: int = 40) -> dict[str, Any]:
    # crt.sh can be slow; honour the caller's bounded timeout so it never hangs the run.
    st, body = get(f"https://crt.sh/?q=%25.{urllib.parse.quote(domain)}&output=json",
                   timeout=timeout)
    if st != 200:
        return {"source": "crt.sh", "error": st or "conn", "names": []}
    try:
        data = json.loads(body)
    except ValueError:
        return {"source": "crt.sh", "error": "parse", "names": []}
    names: set[str] = set()
    for row in data:
        for n in (row.get("name_value") or "").split("\n"):
            n = n.strip().lower()
            if n and "*" not in n and n.endswith(domain):
                names.add(n)
    return {"source": "crt.sh", "certs": len(data), "names": sorted(names)}


def hackertarget(domain: str, timeout: int = 40) -> dict[str, Any]:
    st, body = get(f"https://api.hackertarget.com/hostsearch/?q={urllib.parse.quote(domain)}",
                   timeout=timeout, accept="text/plain")
    if st != 200:
        return {"source": "hackertarget", "error": st or "conn", "pairs": []}
    pairs = []
    for line in body.splitlines():
        if "," in line:
            host, ip = line.split(",", 1)
            pairs.append({"host": host.strip().lower(), "ip": ip.strip()})
    return {"source": "hackertarget", "pairs": pairs}


def certspotter(domain: str, timeout: int = 40) -> dict[str, Any]:
    st, body = get(f"https://api.certspotter.com/v1/issuances?domain={urllib.parse.quote(domain)}"
                   "&include_subdomains=true&expand=dns_names", timeout=timeout)
    if st != 200:
        return {"source": "certspotter", "error": st or "conn", "names": []}
    try:
        data = json.loads(body)
    except ValueError:
        return {"source": "certspotter", "error": "parse", "names": []}
    if not isinstance(data, list):
        return {"source": "certspotter", "error": "unexpected", "names": []}
    names: set[str] = set()
    for iss in data:
        for n in (iss.get("dns_names") or []):
            n = str(n).lower()
            if "*" not in n and n.endswith(domain):
                names.add(n)
    return {"source": "certspotter", "issuances": len(data), "names": sorted(names)}


def doh(domain: str, timeout: int = 40) -> dict[str, Any]:
    out: dict[str, Any] = {"source": "dns.google", "mx": [], "a": [], "txt": []}
    for rtype in ("MX", "A", "TXT"):
        st, body = get(f"https://dns.google/resolve?name={urllib.parse.quote(domain)}&type={rtype}",
                       timeout=timeout)
        if st != 200:
            continue
        try:
            answers = json.loads(body).get("Answer") or []
        except ValueError:
            continue
        key = rtype.lower()
        for a in answers:
            data = str(a.get("data") or "")
            if data:
                out[key].append(data)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--domain", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--sources", default="crtsh,hackertarget,certspotter,doh")
    ap.add_argument("--timeout", type=int, default=40)
    ap.add_argument("--budget", type=int, default=180)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)

    if getattr(args, "check", False):
        import shutil as _sh
        tool = "domain_recon"
        found = _sh.which(tool) or _sh.which(tool + ".exe")
        print(f"{tool}: {'OK' if found else 'NEED_SETUP'} {found or ''}")
        return 0

    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    wanted = {s.strip() for s in args.sources.split(",") if s.strip()}
    fns = {"crtsh": crtsh, "hackertarget": hackertarget,
           "certspotter": certspotter, "doh": doh}
    results: dict[str, Any] = {}
    started = datetime.datetime.now(datetime.timezone.utc)
    per_source_timeout = max(5, min(args.timeout, max(5, args.budget - 2)))
    pool = ThreadPoolExecutor(max_workers=4)
    futures = {pool.submit(fn, args.domain, per_source_timeout): name
               for name, fn in fns.items() if name in wanted}
    try:
        for fut in as_completed(futures, timeout=max(5, args.budget)):
            name = futures[fut]
            try:
                results[name] = fut.result()
            except Exception as exc:
                results[name] = {"source": name, "error": type(exc).__name__}
    except TimeoutError:
        pass
    finally:
        for fut, name in futures.items():
            if name not in results:
                results[name] = {"source": name, "error": "timeout"}
        pool.shutdown(wait=False, cancel_futures=True)
    elapsed = (datetime.datetime.now(datetime.timezone.utc) - started).total_seconds()

    # merge subdomains from the two CT logs
    subs: set[str] = set()
    for key in ("crtsh", "certspotter"):
        for n in (results.get(key) or {}).get("names") or []:
            subs.add(n)
    pairs = (results.get("hackertarget") or {}).get("pairs") or []
    for p in pairs:
        if p.get("host"):
            subs.add(p["host"])
    sub_list = sorted(subs)

    rows: list[dict[str, Any]] = []
    for s in sub_list:
        rows.append({"id": f"sub:{s}", "kind": "subdomain", "host": s,
                     "url": f"https://{s}"})
    for p in pairs:
        rows.append({"id": f"ip:{p.get('host')}", "kind": "host_ip",
                     "host": p.get("host"), "ip": p.get("ip"),
                     "url": f"https://{p.get('host')}"})
    for mx in (results.get("doh") or {}).get("mx") or []:
        rows.append({"id": f"mx:{mx}", "kind": "mx", "text": mx})

    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if rows else "empty",
        "domain": args.domain,
        "sources_tried": {k: ("error" if v.get("error") else "ok")
                          for k, v in results.items()},
        "subdomains": len(sub_list),
        "host_ip_pairs": len(pairs),
        "mail_records": len((results.get("doh") or {}).get("mx") or []),
        "items": rows,
        "rows_returned": len(rows),
        "stop_reason": "OK" if rows else "EMPTY",
        "elapsed_seconds": round(elapsed, 1),
        "authentication": "none: certificate transparency and DoH are public",
        "cookies_read": False,
        "licence_note": ("Sources are independent public services; theHarvester (GPL-2.0) "
                         "is not used and none of its code is included"),
        "limitations": [
            "Certificate transparency only reveals hosts that were ever issued a certificate.",
            "No port scanning or HTTP probing happens here; hosts are names, not confirmed services.",
            "alienvault OTX failed to connect in this environment and is excluded.",
        ],
    }
    (out / "domain-recon-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                "subdomains", "host_ip_pairs",
                                                "mail_records", "elapsed_seconds")},
                     ensure_ascii=True))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
