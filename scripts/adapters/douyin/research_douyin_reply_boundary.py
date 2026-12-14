"""Record Douyin reply boundaries with a fresh root comment id.

The public a_bogus-signed comment list still returns root comments. This
adapter picks the root with the largest reply_comment_total from that same
anonymous response, then issues one signed request per reply-endpoint variant
in a fresh browser context. Empty HTTP 200 bodies are retained as interface
evidence; no child tree is invented. No login, cookie/token/profile read,
captcha bypass, identity rotation or exit change. complete=false always.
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
from urllib.parse import quote, urlencode

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from research_douyin_abogus import (  # noqa: E402
    BASE_PARAMS, PW_MJS, USER_AGENT, _load_signer, _node_exe,
    _node_modules, mint_anonymous_tokens,
)

SCHEMA = "research-douyin-reply-boundary-v1"
VIDEO_RE = re.compile(r"^\d{6,25}$")
PROXY_RE = re.compile(r"^https?://[^\s:/]+:\d+$")
ROOT_ENDPOINT = "https://www.douyin.com/aweme/v1/web/comment/list/"
REPLY_ENDPOINT = "https://www.douyin.com/aweme/v1/web/comment/list/reply/"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def signed_url(endpoint: str, extra: dict[str, str]) -> str:
    signer = _load_signer()
    params = dict(BASE_PARAMS)
    params.update(extra)
    params.update(mint_anonymous_tokens())
    query = urlencode(params)
    signature = signer(USER_AGENT).get_value(query)
    return endpoint + "?" + query + "&a_bogus=" + quote(signature, safe="")


def build_urls(video_id: str) -> tuple[str, dict[str, str]]:
    root = signed_url(ROOT_ENDPOINT, {
        "aweme_id": video_id, "cursor": "0", "count": "20", "item_type": "0"})
    common = {"cursor": "0", "count": "20", "item_type": "0"}
    variants = {
        "item_id": {"item_id": video_id, "comment_id": "__CID__", **common},
        "aweme_id": {"aweme_id": video_id, "comment_id": "__CID__", **common},
        "both_ids": {"item_id": video_id, "aweme_id": video_id,
                     "comment_id": "__CID__", **common},
        "root_comment_id": {"item_id": video_id, "comment_id": "__CID__",
                            "root_comment_id": "__CID__", **common},
        "count_50": {"item_id": video_id, "comment_id": "__CID__",
                     "cursor": "0", "count": "50", "item_type": "0"},
        "no_item_type": {"item_id": video_id, "comment_id": "__CID__",
                         "cursor": "0", "count": "20"},
    }
    return root, {name: signed_url(REPLY_ENDPOINT, params)
                  for name, params in variants.items()}


def fetch(video_id: str, root_url: str, variants: dict[str, str],
          proxy: str | None, timeout: int) -> dict[str, Any]:
    js = ("(async()=>{const R=" + json.dumps(root_url) + ",V=" + json.dumps(variants) +
          ";const call=async(u)=>{try{const r=await fetch(u,{credentials:'include'});"
          "const t=await r.text();let j=null;try{j=JSON.parse(t)}catch(e){}"
          "return {status:r.status,len:t.length,text:t,j:j};}"
          "catch(e){return {error:String(e)}}};"
          "const a=await call(R);const cs=(a.j&&a.j.comments)||[];"
          "const ranked=cs.map(c=>({cid:c.cid,n:c.reply_comment_total||0,"
          "text:(c.text||'').slice(0,80)})).sort((x,y)=>y.n-x.n);"
          "const pick=ranked[0]||null;const out={root:{status:a.status,len:a.len,"
          "total:a.j&&a.j.total,root_count:cs.length},ranked:ranked.slice(0,10),pick:pick,variants:{}};"
          "if(pick&&pick.n>0){for(const[k,u]of Object.entries(V)){"
          "const b=await call(u.replace('__CID__',encodeURIComponent(pick.cid)));"
          "out.variants[k]={status:b.status,len:b.len,status_code:b.j&&b.j.status_code,"
          "text:b.text?b.text.slice(0,400):'',comments:b.j&&b.j.comments?b.j.comments.length:0};}}"
          "return JSON.stringify(out);})()")
    task = {
        "url": f"https://www.douyin.com/video/{video_id}", "headless": True,
        "persist": False, "waitUntil": "domcontentloaded", "timeout": timeout * 1000,
        "proxy": proxy,
        "actions": [{"type": "wait", "ms": 7000},
                    {"type": "evaluate", "js": js, "label": "reply_boundary"}],
        "extract": {"title": False, "url": False, "text": False},
    }
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(_node_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    process = subprocess.run([_node_exe(), str(PW_MJS)],
                             input=json.dumps(task, ensure_ascii=False), text=True,
                             encoding="utf-8", errors="replace", capture_output=True,
                             timeout=timeout + 120, check=False, env=env)
    for line in reversed(process.stdout.splitlines()):
        if not line.strip().startswith("{"):
            continue
        try:
            value = json.loads(line)
        except ValueError:
            continue
        for row in value.get("results") or []:
            if row.get("label") == "reply_boundary" and isinstance(row.get("value"), str):
                return json.loads(row["value"])
    return {"error": "bridge_unparseable", "stderr": process.stderr[-800:]}


def run(args: argparse.Namespace) -> int:
    if not VIDEO_RE.fullmatch(args.video_id):
        raise SystemExit("numeric Douyin video id required")
    if args.proxy and not PROXY_RE.fullmatch(args.proxy):
        raise SystemExit("proxy must be http://host:port")
    out = Path(args.output_dir).resolve()
    marker = out / "douyin-reply-boundary-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    root_url, variants = build_urls(args.video_id)
    observed = fetch(args.video_id, root_url, variants, args.proxy, args.timeout)
    out.mkdir(parents=True, exist_ok=True)
    raw_path = out / "reply-variants.json"
    raw_bytes = json.dumps(observed, ensure_ascii=False, sort_keys=True).encode("utf-8")
    raw_path.write_bytes(raw_bytes)
    receipt = {
        "schema": SCHEMA, "collected_at": utc_now(), "video_id": args.video_id,
        "route": "fresh anonymous browser; local a_bogus signature; no login/cookie/token/profile",
        "root_status": (observed.get("root") or {}).get("status"),
        "root_total_hint": (observed.get("root") or {}).get("total"),
        "root_count": (observed.get("root") or {}).get("root_count"),
        "picked_root": observed.get("pick"),
        "ranked_reply_hints": observed.get("ranked"),
        "variants": observed.get("variants") or {},
        "raw_file": raw_path.name, "raw_bytes": len(raw_bytes),
        "raw_sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "error": observed.get("error"),
        "complete": False, "authentication": "none", "cookies_read": False,
        "credential_values_persisted": False, "automatic_retries": 0,
        "limitations": [
            "Signed root list and reply requests are made only in a fresh anonymous context.",
            "Zero-byte HTTP 200 reply bodies are retained as observed boundaries.",
            "reply_comment_total is a service hint, not proof of retrieved child comments.",
        ],
    }
    marker.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "root_status": receipt["root_status"],
                      "pick": receipt["picked_root"],
                      "variants": receipt["variants"]}, ensure_ascii=True)[:1200])
    return 0 if receipt["root_status"] == 200 else 3


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video-id", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=90)
    run(parser.parse_args(argv))


if __name__ == "__main__":
    main()
