#!/usr/bin/env python3
"""Audited FeedMCP hosted-API plan/call for WeChat Channels comments.

FeedMCP documents `GET /v1/wechat_channels/videos/comments/list` at $0.03/page,
authenticated with `FEEDMCP_API_KEY` (`Authorization: Bearer ...`).  This
adapter is a licensed fallback when the local WeChat PC client bridge is not
available: default mode only writes a plan; `--send` requires an explicit key.
The key is never printed, logged or written to disk.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import sys
import urllib.parse
import uuid
from pathlib import Path

SCHEMA = "research-feedmcp-licensed-v1"
BASE = "https://api.feedmcp.com"
GAPS = {
    "wechat_channels_comments": {
        "path": "/v1/wechat_channels/videos/comments/list",
        "max_price": "0.03",
        "required": ("id",),
        "note": "video id or feed id; optional cursor for pagination",
    },
}


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _parse_params(items: list[str]) -> dict[str, str]:
    out = {}
    for raw in items or []:
        if "=" in raw:
            k, v = raw.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def plan(gap: str, params: dict[str, str]) -> dict:
    spec = GAPS[gap]
    missing = [k for k in spec["required"] if not params.get(k)]
    url = BASE + spec["path"] + ("?" + urllib.parse.urlencode(params) if params else "")
    return {
        "schema": SCHEMA, "retrieved_at": _now(), "mode": "plan", "gap": gap,
        "method": "GET", "url": url, "path": spec["path"], "params": params,
        "required": list(spec["required"]), "missing_required": missing,
        "max_price_usd": spec["max_price"], "authentication": "Authorization: Bearer FEEDMCP_API_KEY",
        "key_present": bool(os.environ.get("FEEDMCP_API_KEY")),
        "planned_status": "ready" if not missing else "missing_params", "note": spec["note"],
        "paid_calls": 0, "send_status": None,
        "sources": ["https://feedmcp.com/apis/wechat_channels/",
                    "https://github.com/FeedMCP/feedmcp/blob/main/docs/guides/wechat-channels-api-python.md"],
    }


def send(gap: str, params: dict[str, str], timeout: int, out: Path) -> dict:
    import requests
    key = os.environ.get("FEEDMCP_API_KEY", "")
    if not key:
        return {"status": "NEEDS_API_KEY", "error": "FEEDMCP_API_KEY is not set; no request sent"}
    spec = GAPS[gap]
    headers = {"Authorization": "Bearer " + key, "X-Max-Price": spec["max_price"],
               "Idempotency-Key": str(uuid.uuid4()), "Accept": "application/json"}
    try:
        r = requests.get(BASE + spec["path"], params=params, headers=headers, timeout=timeout)
        raw = r.content
        (out / "feedmcp-response.json").write_bytes(raw)
        return {"status": "ok" if 200 <= r.status_code < 300 else "http_error",
                "http_status": r.status_code, "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(), "paid_calls": 1,
                "key_persisted": False}
    except Exception as exc:  # noqa: BLE001
        return {"status": "network_error", "error": f"{type(exc).__name__}: {exc}"[:300],
                "paid_calls": 0}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gap", choices=sorted(GAPS), default="wechat_channels_comments")
    ap.add_argument("--param", action="append", default=[], metavar="KEY=VALUE")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--send", action="store_true")
    ap.add_argument("--timeout", type=int, default=30)
    args = ap.parse_args(argv)
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    params = _parse_params(args.param)
    result = plan(args.gap, params)
    if args.send:
        if result["planned_status"] != "ready":
            result["send_status"] = {"status": "NEEDS_PARAMS", "missing": result["missing_required"], "paid_calls": 0}
        else:
            sent = send(args.gap, params, args.timeout, out)
            result["send_status"] = sent
            result["paid_calls"] = sent.get("paid_calls", 0)
            result["mode"] = "send"
            result["status"] = sent.get("status")
    else:
        result["status"] = result["planned_status"]
    (out / "feedmcp-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "mode", "status", "gap", "missing_required", "max_price_usd", "paid_calls")}, ensure_ascii=False))
    return 0 if result.get("status") in ("ready", "ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
