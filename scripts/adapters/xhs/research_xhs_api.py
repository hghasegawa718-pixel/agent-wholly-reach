"""Read Xiaohongshu note comments/sub-comments via the bundled xiaohongshu-cli guest runtime.

Uses only a locally generated anonymous a1/webId and the site's own anonymous
login/activate handshake; it never reads user cookies, tokens or browser profiles.
When the platform answers 461/471 captcha or 300012 IP-risk, the attempted page
count and boundary are recorded without fabricating comments.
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
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
SKILL_ROOT = _SKILL_ROOT
sys.path.insert(0, str(HERE))

SCHEMA = "research-xhs-api-v1"
NOTE_ID_RE = re.compile(r"[0-9a-f]{24}")
XSEC_RE = re.compile(r"[A-Za-z0-9_-]{20,}={0,2}")


def _runtime_paths():
    """Prefer the bundled runtime then the plugin wheel目录 for import."""
    roots = []
    try:
        from research_agent_reach_setup import runtime_root, runtime_python
        roots.append(str(runtime_root() / "venv" / "Lib" / "site-packages"))
    except Exception:
        pass
    roots.append(str(SKILL_ROOT / "assets" / "agent-reach" / "wheels"))
    return roots


def _load_clients():
    errors = []
    for root in _runtime_paths():
        if root not in sys.path:
            sys.path.insert(0, root)
    try:
        from xhshow import Xhshow
        from xhs_cli.client import XhsClient
        return Xhshow, XhsClient, None
    except Exception as exc:
        errors.append(f"import:{type(exc).__name__}:{str(exc)[:160]}")
    # Extract bundled wheels once per wheel identity into a stable cache dir;
    # native .pyd files cannot be imported from inside a wheel zip. A fresh
    # mkdtemp on every call previously left hundreds of MiB behind.
    import tempfile, zipfile
    wheel_dir = SKILL_ROOT / "assets" / "agent-reach" / "wheels"
    named = [wheel_dir / n for n in ("xhshow-0.2.0-py3-none-any.whl",
                                     "xiaohongshu_cli-0.6.4-py3-none-any.whl")
             if (wheel_dir / n).is_file()]
    import hashlib as _hashlib
    key = _hashlib.sha256(b"|".join(
        w.name.encode() + w.read_bytes() for w in named)).hexdigest()[:12]
    site = Path(tempfile.gettempdir()) / f"dr-xhs-runtime-cache-{key}"
    if not (site / "xhshow" / "__init__.py").is_file():
        from _safe_extract import safe_extract_zip
        site.mkdir(parents=True, exist_ok=True)
        for wheel in sorted(wheel_dir.glob("*.whl")):
            try:
                safe_extract_zip(wheel, site)
            except Exception:
                continue
    sys.path.insert(0, str(site))
    try:
        from xhshow import Xhshow
        from xhs_cli.client import XhsClient
        return Xhshow, XhsClient, None
    except Exception as exc:
        errors.append(f"wheel_import:{type(exc).__name__}:{str(exc)[:160]}")
    return None, None, errors


def classify_error(exc):
    name = type(exc).__name__
    msg = str(exc)
    code = getattr(exc, "code", None)
    if "Captcha" in name or "NeedVerify" in name or "461" in msg or "471" in msg:
        return "captcha_required", "platform_captcha_boundary"
    if "IpBlocked" in name or "300012" in msg or code == 300012:
        return "ip_risk", "platform_ip_boundary"
    if "Signature" in name or "300015" in msg or code == 300015:
        return "signature_rejected", "signing_boundary"
    if "-101" in msg or "无登录信息" in msg:
        return "session_required", "platform_login_boundary"
    return "api_error", name


def finalize(result, out):
    digest = hashlib.sha256(json.dumps(result, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    result["result_sha256"] = digest
    (out / "xhs-api-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    return digest


def run(args):
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    Xhshow, XhsClient, errors = _load_clients()
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "note_url": args.url,
        "mode": args.mode,
        "status": "failed",
        "boundary": None,
        "failure_category": None,
        "cookies_generated": [],
        "comments": [],
        "sub_comments": [],
        "totals": {},
        "import_errors": errors or [],
        "limitations": [
            "Only a locally generated anonymous a1/webId is used; no user cookies, tokens or browser profile are read.",
            "Captcha, IP-risk or signature rejection is a platform boundary; no comments are fabricated.",
        ],
    }
    if Xhshow is None or XhsClient is None:
        result["failure_category"] = "runtime_unavailable"
        finalize(result, out)
        print(json.dumps(result, ensure_ascii=True))
        return 2

    note_match = NOTE_ID_RE.search(args.url or "")
    token_match = XSEC_RE.search(args.url or "")
    if not note_match:
        result["failure_category"] = "note_id_missing"
        finalize(result, out)
        print(json.dumps(result, ensure_ascii=True))
        return 2
    note_id = note_match.group(0)
    token = token_match.group(0) if token_match else args.xsec_token
    xsec_source = "pc_feed" if "xsec_source=pc_feed" in (args.url or "") else "pc_search"

    generator = Xhshow()
    a1 = generator.generate_a1()
    web_id = generator.generate_web_id(a1)
    cookies = {"a1": a1, "webId": web_id}
    result["cookies_generated"] = ["a1", "webId"]
    client = XhsClient(cookies, timeout=args.timeout, request_delay=args.delay, max_retries=1)
    if args.proxy:
        import httpx
        client._http = httpx.Client(timeout=args.timeout, follow_redirects=True, proxy=args.proxy)
    try:
        activated = client.login_activate()
        result["anonymous_activation"] = {
            "user_id": activated.get("user_id"),
            "session_present": bool(activated.get("session")),
        }
        result["cookies_generated"].extend(sorted(set(client.cookies) - set(cookies)))
        if args.mode in ("comments", "tree"):
            data = client.get_all_comments(note_id, xsec_token=token, xsec_source=xsec_source)
            all_comments = data.get("comments") or []
            result["comments"] = all_comments
            result["totals"] = {
                "root_comments": len(all_comments),
                "pages_fetched": data.get("pages_fetched"),
                "total_fetched": data.get("total_fetched"),
            }
            result["status"] = "comments"
            if args.mode == "tree":
                roots = [c for c in all_comments if (c.get("sub_comment_count") or 0) > 0][: args.max_roots]
                for root in roots:
                    rid = root.get("id") or root.get("comment_id")
                    if not rid:
                        continue
                    try:
                        subs = client.get_sub_comments(note_id, str(rid), num=args.sub_num)
                        result["sub_comments"].append({"root_comment_id": str(rid), "data": subs})
                    except Exception as sub_exc:
                        cat, boundary = classify_error(sub_exc)
                        result["sub_comments"].append({"root_comment_id": str(rid), "error": cat})
                        result["boundary"] = boundary
        elif args.mode == "detail":
            # Use the API-only method: get_note_detail can silently fall back to
            # server-rendered HTML, whose noteDetailMap is empty for guest pages.
            data = client.get_note_by_id(note_id, xsec_token=token, xsec_source=xsec_source)
            result["detail_items"] = data.get("items") or []
            result["status"] = "detail"
    except Exception as exc:
        cat, boundary = classify_error(exc)
        result["failure_category"] = cat
        result["boundary"] = boundary
        result["error_type"] = type(exc).__name__
        result["error_code"] = getattr(exc, "code", None)
        result["error_detail"] = str(exc)[:300]
    finally:
        try:
            client.close()
        except Exception:
            pass

    finalize(result, out)
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result["status"] in ("comments", "detail") else 2


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", required=True)
    p.add_argument("--xsec-token", default="")
    p.add_argument("--mode", choices=("detail", "comments", "tree"), default="tree")
    p.add_argument("--output-dir", required=True)
    p.add_argument("--proxy", default="")
    p.add_argument("--timeout", type=float, default=20.0)
    p.add_argument("--delay", type=float, default=0.5)
    p.add_argument("--max-roots", type=int, default=10)
    p.add_argument("--sub-num", type=int, default=30)
    args = p.parse_args()
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
