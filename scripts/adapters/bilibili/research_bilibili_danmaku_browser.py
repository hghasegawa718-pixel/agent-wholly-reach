"""Capture B站 anonymous WBI danmaku segment responses from a public video.

The public video page signs danmaku segment requests in a fresh anonymous
browser. The browser bridge returns a decoded string projection of the binary
protobuf body, so this adapter preserves only the response metadata and visible
text samples. It does not claim a parsed or complete danmaku set.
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
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from research_tumblr_notes import bridge_path, node_executable, playwright_modules  # noqa: E402

SCHEMA = "research-bilibili-danmaku-browser-v1"
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
SECRET_QUERY = re.compile(r"(w_rid|wts|dm_img_list|dm_img_str|dm_cover_img_str|dm_img_inter|x-bili-device-req-json|x-bili-locale-json)=[^&]*")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sanitize(url: str) -> str:
    return SECRET_QUERY.sub(r"\1=<redacted>", url or "")


def visible_samples(text: str, limit: int = 40) -> list[str]:
    parts = re.findall(r"[\u4e00-\u9fffA-Za-z0-9，。！？,.!? ]{4,80}", text)
    out: list[str] = []
    seen: set[str] = set()
    for part in parts:
        value = part.strip()
        if len(value) >= 4 and value not in seen:
            seen.add(value); out.append(value)
        if len(out) >= limit:
            break
    return out


def capture(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    task = {
        "url": url, "persist": False, "headless": True,
        "waitUntil": "domcontentloaded", "timeout": timeout * 1000,
        "captureNetwork": {"requests": True,
                           "urlIncludes": ["/x/v2/dm/wbi/web/seg.so", "/x/v2/dm/web/seg.so"],
                           "maxEntries": 30, "maxBodyBytes": 1_000_000},
        "actions": [{"type": "wait", "ms": 9000}, {"type": "scroll", "y": 1000},
                    {"type": "wait", "ms": 3000}],
    }
    if proxy:
        task["proxy"] = proxy
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(playwright_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    process = subprocess.run([node_executable(), str(bridge_path())],
                             input=json.dumps(task, ensure_ascii=False), text=True,
                             encoding="utf-8", errors="replace", capture_output=True,
                             timeout=timeout + 90, check=False, env=env)
    for line in reversed(process.stdout.splitlines()):
        if line.strip().startswith("{"):
            try:
                value = json.loads(line)
            except ValueError:
                continue
            if "network" in value:
                return value
    return {"error": "bridge_unparseable", "stderr": process.stderr[-2000:]}


def run(args: argparse.Namespace) -> int:
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-danmaku-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    browser = capture(args.url, args.proxy, args.timeout)
    receipts: list[dict[str, Any]] = []
    samples: list[str] = []
    seen: set[str] = set()
    for index, net in enumerate(browser.get("network") or []):
        if net.get("status") != 200 or "seg.so" not in net.get("url", ""):
            continue
        text = str(net.get("body") or "")
        fresh = [s for s in visible_samples(text) if s not in seen]
        for s in fresh:
            seen.add(s)
        samples.extend(fresh)
        raw_path = out / f"danmaku-segment-{index + 1}.txt"
        raw_path.write_text(text, encoding="utf-8", errors="replace")
        receipts.append({"segment": index + 1, "url": sanitize(net.get("url", "")),
                         "http_status": net.get("status"), "projection_chars": len(text),
                         "projection_sha256": hashlib.sha256(text.encode()).hexdigest(),
                         "visible_samples": len(fresh), "file": raw_path.name})
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": "ok" if receipts else "failed",
        "source_url": args.url, "segments": receipts, "segments_returned": len(receipts),
        "visible_samples": samples, "visible_sample_count": len(samples),
        "complete": False, "authentication": "anonymous_browser",
        "cookies_read": False, "credential_values_persisted": False, "automatic_retries": 0,
        "limitations": [
            "The browser bridge decodes protobuf danmaku to a lossy string projection.",
            "Visible text samples are heuristic and do not reconstruct the full binary danmaku stream.",
            "Transient WBI, device and locale parameters are redacted from saved URLs.",
            "No user login, cookie, token, browser profile or challenge-solving is performed.",
        ],
    }
    if browser.get("error"):
        result["error"] = browser["error"]
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "segments_returned", "visible_sample_count")}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args(argv)
    if not 30 <= args.timeout <= 300:
        parser.error("timeout_30_300_required")
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
