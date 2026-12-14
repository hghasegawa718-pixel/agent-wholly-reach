"""Union the bundled ToolzerHub logged-out Instagram comment window with an existing receipt."""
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

import argparse, datetime, hashlib, json, subprocess, sys
from pathlib import Path

SCHEMA = "research-instagram-toolzer-union-v1"

def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--shortcode", help="public Instagram shortcode; used for a fresh bundled scrape")
    ap.add_argument("--limit", type=int, default=5000)
    ap.add_argument("--proxy", help="anonymous HTTP(S) proxy URL; no credentials stored")
    ap.add_argument("--scraper", help="path to bundled instagram_scraper.py when scraping")
    ap.add_argument("--comments", help="existing ToolzerHub comments JSON to reuse")
    ap.add_argument("--prior-union", required=True, help="existing Instagram union receipt JSON")
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args(argv)
    if not 1 <= args.limit <= 20000:
        ap.error("--limit must be between 1 and 20000")
    if not args.comments and not (args.shortcode and args.scraper):
        ap.error("provide --comments or both --shortcode and --scraper")
    out = Path(args.output_dir)
    if out.exists() and any(out.iterdir()):
        ap.error("--output-dir must be empty")
    out.mkdir(parents=True, exist_ok=True)
    if args.comments:
        comments_path = Path(args.comments)
        comments_raw = comments_path.read_bytes()
    else:
        comments_path = out / "comments.json"
        cmd = [sys.executable, str(Path(args.scraper).resolve()), "comments", args.shortcode,
               "--limit", str(args.limit), "-o", str(comments_path)]
        if args.proxy:
            cmd += ["--proxy", args.proxy]
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=1800)
        if proc.returncode != 0:
            (out / "scraper-error.txt").write_text(proc.stderr[-8000:], encoding="utf-8")
            print(json.dumps({"status": "scraper_error", "exit_code": proc.returncode}, ensure_ascii=False))
            return 1
        comments_raw = comments_path.read_bytes()
    tool = json.loads(comments_raw)
    if not isinstance(tool, list):
        raise SystemExit("comments JSON must be a list")
    tool_by_id = {str(row["id"]): row for row in tool if row.get("id") is not None}
    prior_path = Path(args.prior_union)
    prior_raw = prior_path.read_bytes()
    prior = json.loads(prior_raw)
    prior_by_id = {str(node["id"]): node for node in prior.get("nodes", []) if node.get("id") is not None}
    added_ids = sorted(set(tool_by_id) - set(prior_by_id))
    new_nodes = []
    for cid in added_ids:
        row = tool_by_id[cid]
        new_nodes.append({"id": cid, "kind": "root", "text": row.get("text"),
                          "author": row.get("username"), "created_at": row.get("created_at"),
                          "reply_count_hint": row.get("reply_count", 0),
                          "like_count": row.get("like_count")})
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "ok",
        "shortcode": args.shortcode or prior.get("shortcode"),
        "toolzer_unique": len(tool_by_id),
        "prior_unique": len(prior_by_id),
        "overlap": len(set(tool_by_id) & set(prior_by_id)),
        "toolzer_only": len(added_ids),
        "union_nodes": len(set(tool_by_id) | set(prior_by_id)),
        "comment_count_hint": max(int(prior.get("comment_count_hint") or 0), 0),
        "new_nodes": new_nodes,
        "sources": [
            {"name": "toolzerhub_loggedout_comments", "sha256": sha(comments_raw), "bytes": len(comments_raw),
             "stop_reason": "cursor_exhausted_or_limit"},
            {"name": "prior_instagram_union", "sha256": sha(prior_raw), "bytes": len(prior_raw)},
        ],
        "complete": False,
        "no_login": True,
        "credential_values_persisted": False,
        "limitations": [
            "Both sources expose bounded logged-out root-comment windows; the union is not a full tree.",
            "Child replies are not retrieved by this route; reply_count_hint is a hint only.",
            "No cookies, tokens, browser profiles or CAPTCHA bypass are used.",
        ],
    }
    p = out / "instagram-toolzer-union-result.json"
    p.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"result": str(p), "sha256": sha(p.read_bytes()), "toolzer": result["toolzer_unique"],
                      "prior": result["prior_unique"], "new": result["toolzer_only"],
                      "union": result["union_nodes"], "complete": False}, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())