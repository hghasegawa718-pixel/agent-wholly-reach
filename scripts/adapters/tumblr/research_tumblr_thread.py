"""Read public Tumblr reply threads through the site's anonymous in-page API.

Follows the newer /v2/blog/<blog>/post/<id>/replies endpoint and its
/replies/<replyId> child endpoint with the site's own apiFetch client. Uses a
fresh, non-persistent browser context; no user cookie, token, profile or login.
Service counts are hints and the result is always a bounded sample.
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

import argparse, json, sys
from pathlib import Path
from typing import Any
sys.path.insert(0, str(Path(__file__).resolve().parent))
from research_tumblr_notes import parse_post, run_browser, utc_now, file_sha256  # noqa: E402

SCHEMA = "research-tumblr-thread-v1"


def evaluate_js(blog: str, post_id: str, pages: int, max_depth: int, max_nodes: int) -> str:
    return """
(async () => {
  const blog=%s, postId=%s, maxPages=%d, maxDepth=%d, maxNodes=%d;
  if (!window.tumblr || typeof window.tumblr.apiFetch !== 'function') return {error:'tumblr_api_unavailable'};
  const flat=[], receipts=[], seen=new Set(); let counts={};
  const norm=(e,parent)=>({id:e.id||e.replyId||null,reply_id:e.replyId||null,parent_id:parent||null,
    author:e.blog?.name||null,timestamp:e.timestamp??null,
    text:(e.content||[]).map(c=>c.text||'').join(''),reply_url:e.replyUrl||null,
    reply_count:e.replyCount??0,type:e.type||null});
  async function readHref(href,parent,depth,label){
    let page=0;
    while(href && page<maxPages && flat.length<maxNodes){
      let p; try{p=await window.tumblr.apiFetch(href);}catch(e){receipts.push({label,depth,parent,href,error:String(e)});return;}
      page++;
      const r=p.response||{}; const els=r.timeline?.elements||[];
      counts={totalNotes:r.totalNotes??null,totalReplies:r.totalReplies??null,totalLikes:r.totalLikes??null,totalReblogs:r.totalReblogs??null};
      for(const e of els){const n=norm(e,parent);const key=n.reply_id||n.id||JSON.stringify(n);
        if(seen.has(key))continue;seen.add(key);flat.push({...n,depth});
        if(n.reply_count>0 && depth<maxDepth && flat.length<maxNodes)
          await readHref(`/v2/blog/${blog}/post/${postId}/replies/${n.reply_id}?mode=replies`,n.reply_id,depth+1,'child');
      }
      receipts.push({label,depth,parent,href,rows:els.length,status:p.meta?.status||null});
      href=r.links?.next?.href||null;
      if(!els.length)break;
    }
  }
  await readHref(`/v2/blog/${blog}/post/${postId}/replies?mode=replies&sort=best`,null,0,'root');
  return {flat,receipts,counts,truncated:flat.length>=maxNodes};
})()
""" % (json.dumps(blog), json.dumps(post_id), int(pages), int(max_depth), int(max_nodes))


def run(args: argparse.Namespace) -> dict[str, Any]:
    blog, post_id = parse_post(args.post)
    out = Path(args.output_dir).resolve()
    marker = out / "tumblr-thread-result.json"
    if marker.exists():
        return {"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}
    raw = run_browser(f"https://www.tumblr.com/{blog}/{post_id}",
                      evaluate_js(blog, post_id, args.pages, args.max_depth, args.max_nodes),
                      args.timeout, getattr(args, "proxy", None))
    out.mkdir(parents=True, exist_ok=True)
    raw_file = out / "tumblr-thread-raw.json"
    raw_file.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if raw.get("error"):
        result = {"schema": SCHEMA, "status": "failed", "error": raw["error"]}
    else:
        rows = raw.get("flat") or []
        roots = [r for r in rows if not r.get("parent_id")]
        children = [r for r in rows if r.get("parent_id")]
        result = {
            "schema": SCHEMA, "retrieved_at": utc_now(),
            "status": "ok" if rows else "failed",
            "post": args.post, "blog": blog, "post_id": post_id,
            "page_url": f"https://www.tumblr.com/{blog}/{post_id}",
            "replies_returned": len(rows), "roots": len(roots), "children": len(children),
            "reply_count_hint": (raw.get("counts") or {}).get("totalReplies"),
            "count_hints": raw.get("counts") or {},
            "truncated_by_budget": bool(raw.get("truncated")),
            "complete": False,
            "cookies_read": False, "cookie_values_persisted": False,
            "automatic_retries": 0,
            "tool": {"name": "tumblr-anonymous-thread", "read_only": True},
            "files": [{"relative_path": raw_file.name, "bytes": raw_file.stat().st_size,
                       "sha256": file_sha256(raw_file)}],
            "limitations": ["Site-issued anonymous in-page session only; no user login or Cookie.",
                            "Counts are service hints; nested tree beyond the depth/node budget is unread.",
                            "API availability and reply visibility can change without notice."],
        }
    (out / "tumblr-thread-summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--post", required=True)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--pages", type=int, default=5)
    p.add_argument("--max-depth", type=int, default=3)
    p.add_argument("--max-nodes", type=int, default=300)
    p.add_argument("--timeout", type=int, default=90)
    p.add_argument("--proxy", help="Optional http(s)://host:port proxy for the fresh browser")
    a = p.parse_args()
    r = run(a)
    print(json.dumps({k: r.get(k) for k in ("schema", "status", "blog", "post_id", "replies_returned",
                                            "roots", "children", "reply_count_hint", "error")}, ensure_ascii=True))
    return 0 if r.get("status") == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
