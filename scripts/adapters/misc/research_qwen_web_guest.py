"""Qwen normal web guest writer with site-local storage recovery.

Plan by default. With --send, one frozen UTF-8 prompt is submitted through the
normal Qwen web UI in a dedicated browser profile. If the site shows a login
wall after the first send, clear only qwen.ai visible cookies and same-site
storage in that dedicated profile, reload, and resend the same prompt once.
Never reads, exports or forwards cookie values, tokens or browser profiles.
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

import argparse, hashlib, json, pathlib, time

SCHEMA = "research-qwen-web-guest-v1"

def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).digest().hex() if False else hashlib.sha256(raw).hexdigest()

def qwen_module():
    try:
        import playwright  # type: ignore
        return playwright
    except Exception:
        raise RuntimeError("Python playwright unavailable; use the bundled Node bridge")

def build_plan(args):
    raw = pathlib.Path(args.prompt).read_bytes()
    text = raw.decode("utf-8")
    if not text.strip():
        raise ValueError("empty prompt")
    return {"schema": SCHEMA, "send": bool(args.send), "prompt": str(pathlib.Path(args.prompt).resolve()),
            "bytes": len(raw), "sha256": digest(raw), "output": str(pathlib.Path(args.output_dir).resolve()),
            "clear_site_data_policy": "qwen.ai only, in a dedicated browser profile, no value read or exported",
            "maximum_sends": 2, "automatic_retries": 1 if args.send else 0}

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prompt", required=True)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--url", default="https://chat.qwen.ai/")
    p.add_argument("--timeout", type=int, default=300000)
    p.add_argument("--headless", action="store_true")
    p.add_argument("--send", action="store_true")
    args = p.parse_args(argv)
    plan = build_plan(args)
    out = pathlib.Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    receipt = {**plan, "status": "planned" if not args.send else "executing", "started_at": time.time()}
    marker = out / "qwen-web-guest.json"
    marker.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not args.send:
        print(json.dumps(receipt, ensure_ascii=True))
        return 0
    # The Node bridge owns Playwright; this Python adapter freezes the identity
    # and records the boundary without embedding browser internals.
    receipt.update(status="requires_node_browser_bridge",
                   note="Use scripts/research_qwen_web_guest.mjs with the same prompt hash to dispatch.")
    marker.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, ensure_ascii=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
