"""Plan and optionally run one licensed Apify actor request.

Planning is the default and makes no network call. --send uses only a
user-provided token from the environment. No token is bundled, printed or
written to any output file, and there are no automatic retries.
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
import re
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

SCHEMA = "research-apify-actor-v1"
BASE = "https://api.apify.com/v2/acts"
DEFAULT_TOKEN_ENV = "APIFY_TOKEN"
ACTOR_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*[/~][A-Za-z0-9][A-Za-z0-9_.-]*$")


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def build_url(actor: str, timeout: int) -> str:
    if not ACTOR_RE.fullmatch(actor):
        raise ValueError("invalid_actor_name")
    return f"{BASE}/{quote(actor, safe='/~')}/run-sync-get-dataset-items?" + urlencode({"timeout": timeout})


def post(url: str, payload: bytes, token: str, timeout: int) -> dict[str, Any]:
    request = Request(url, data=payload, method="POST", headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "deep-research-loop-apify-adapter/1.0",
    })
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read(4_000_001)
            return {"http_status": response.status, "raw": raw[:4_000_000], "error": None}
    except HTTPError as exc:
        return {"http_status": exc.code, "raw": exc.read(4096), "error": f"http_{exc.code}"}
    except (URLError, TimeoutError, OSError) as exc:
        return {"http_status": None, "raw": b"", "error": type(exc).__name__}


def run(args: argparse.Namespace) -> int:
    try:
        payload = json.loads(args.payload_json)
    except json.JSONDecodeError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": f"invalid_payload:{exc.msg}"}))
        return 2
    if not isinstance(payload, dict):
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "payload_must_be_object"}))
        return 2
    token = os.environ.get(args.token_env, "")
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    raw_payload = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    try:
        url = build_url(args.actor, args.timeout)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}))
        return 2
    result: dict[str, Any] = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "mode": "send" if args.send else "plan",
        "provider": "apify", "actor": args.actor, "endpoint": url,
        "payload_sha256": sha256(raw_payload), "payload_bytes": len(raw_payload),
        "authentication": "user_provided_api_token", "token_environment_variable": args.token_env,
        "token_present": bool(token), "token_in_package": False,
        "cookies_read": False, "platform_login": "none", "automatic_retries": 0,
        "response": None, "error": None,
        "limitations": [
            "Planning makes no network call and does not require a token.",
            "Only explicit --send calls the user's licensed Apify actor; no token is logged or saved.",
            "Apify actor input schemas, price and free-tier policy are controlled by the actor author.",
            "A dataset response is a provider result, not proof of a complete platform tree.",
        ],
    }
    (out / "apify-plan.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.send:
        if not token:
            result["error"] = "api_token_missing"
        else:
            response = post(url, raw_payload, token, args.timeout)
            (out / "apify-response.json").write_bytes(response["raw"][:4_000_000])
            result["response"] = {
                "http_status": response["http_status"], "error": response["error"],
                "bytes": len(response["raw"]), "sha256": sha256(response["raw"]),
                "file": "apify-response.json",
            }
            if response["error"]:
                result["error"] = response["error"]
    result["status"] = ("planned" if not args.send else
                        ("ok" if result["response"] and not result["error"] else "failed"))
    (out / "apify-actor-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"], "actor": args.actor,
                      "mode": result["mode"], "error": result["error"]}, ensure_ascii=True))
    return 0 if result["status"] in {"planned", "ok"} else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--actor", required=True, help="Apify actor, e.g. owner/name")
    parser.add_argument("--payload-json", required=True, help="JSON object passed to the actor")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--token-env", default=DEFAULT_TOKEN_ENV)
    parser.add_argument("--send", action="store_true")
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args(argv)
    if not 30 <= args.timeout <= 900:
        parser.error("timeout must be 30-900")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
