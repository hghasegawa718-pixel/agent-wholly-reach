"""Read a public Reddit post with a documented fallback chain.

Try Reddit's own credential-free JSON endpoint first. Separately read the
public Arctic Shift archive for the nested comment tree. If the direct JSON is
challenged, use Agent Reach's read-only public web reader for the post body.
Each route keeps its own receipt; no result is ever labelled complete.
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
from pathlib import Path
import subprocess
import sys

from research_reddit_archive import post_id

SCHEMA = "research-reddit-read-v1"


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def invoke(script, args, output):
    command = [sys.executable, str(script), *args]
    completed = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True, encoding="utf-8",
                               errors="replace", check=False)
    return {"command": command, "returncode": completed.returncode,
            "stdout": completed.stdout[-12000:], "stderr": completed.stderr[-12000:],
            "output_dir": str(output)}


def load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def run(args):
    base = Path(args.output_dir).resolve()
    base.mkdir(parents=True, exist_ok=True)
    scripts = Path(__file__).resolve().parent

    direct_dir = base / "direct-json"
    direct_dir.mkdir(exist_ok=True)
    direct = invoke(scripts / "research_reddit_public.py",
                    ["--url", args.url, "--output-dir", str(direct_dir)], direct_dir)
    direct_result = load(direct_dir / "reddit-public-result.json")
    attempts = [{"stage": "reddit_public_json", "returncode": direct["returncode"],
                 "result": direct_result}]
    selected = None
    if direct["returncode"] == 0 and direct_result and direct_result.get("status") in {"ok", "read"}:
        selected = {"route": "reddit_public_json", "result": direct_result}

    archive_result = None
    archive_meta = {"stage": "arctic_shift_archive", "returncode": None, "status": "skipped"}
    try:
        identifier = post_id(args.url)
    except ValueError:
        identifier = None
    if identifier:
        archive_dir = base / "arctic-shift-archive"
        archive_dir.mkdir(exist_ok=True)
        archive = invoke(scripts / "research_reddit_archive.py",
                         ["--url", identifier, "--output-dir", str(archive_dir),
                          "--timeout", str(min(max(args.timeout, 30), 300))], archive_dir)
        archive_result = load(archive_dir / "reddit-archive-result.json")
        archive_meta = {
            "stage": "arctic_shift_archive", "returncode": archive["returncode"],
            "status": (archive_result or {}).get("status"),
            "post_id": identifier,
            "roots": (archive_result or {}).get("roots_returned"),
            "comments": (archive_result or {}).get("comments_returned"),
        }
    attempts.append(archive_meta)
    if selected and archive_result and archive_result.get("status") == "ok":
        selected["archive_comments"] = {
            "roots": archive_result.get("roots_returned"),
            "comments_returned": archive_result.get("comments_returned"),
            "max_depth": archive_result.get("max_depth"),
            "complete": False,
        }

    if direct["returncode"] != 0 or not direct_result or direct_result.get("status") not in {"ok", "read"}:
        fallback_dir = base / "agent-reach-web-read"
        fallback_dir.mkdir(exist_ok=True)
        fallback = invoke(scripts / "research_agent_reach.py",
                          ["--platform", "web", "--action", "read", "--input", args.url,
                           "--timeout", str(args.timeout), "--output-dir", str(fallback_dir)],
                          fallback_dir)
        fallback_result = load(fallback_dir / "agent-reach-result.json")
        attempts.append({"stage": "agent_reach_web_read", "returncode": fallback["returncode"],
                         "result_status": (fallback_result or {}).get("status")})
        items = [row for row in ((fallback_result or {}).get("items") or [])
                 if isinstance(row, dict) and row.get("text")]
        if items:
            selected = {"route": "agent_reach_public_web_read",
                        "items": [{"url": row.get("url"), "text": row.get("text")} for row in items],
                        "backend": (fallback_result or {}).get("backend")}
            if archive_result and archive_result.get("status") == "ok":
                selected["archive_comments"] = {
                    "roots": archive_result.get("roots_returned"),
                    "comments_returned": archive_result.get("comments_returned"),
                    "max_depth": archive_result.get("max_depth"),
                    "complete": False,
                }
        elif archive_result and archive_result.get("status") == "ok" and not selected:
            selected = {"route": "arctic_shift_archive",
                        "roots": archive_result.get("roots_returned"),
                        "comments": archive_result.get("comments"),
                        "comments_returned": archive_result.get("comments_returned"),
                        "max_depth": archive_result.get("max_depth")}

    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "url": args.url,
        "status": "ok" if selected else "failed",
        "selected": selected, "attempts": attempts,
        "complete": False,
        "limitations": [
            "Public reader results and archive snapshots are bounded; a reported comment count is not proof of full-tree coverage.",
            "Archive ingestion may lag live Reddit; a comment tree is a snapshot, not a live state.",
            "No cookies, login state, tokens or browser profiles are read.",
        ],
    }
    marker = base / "reddit-read-result.json"
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"],
                      "route": (selected or {}).get("route")}, ensure_ascii=True))
    return 0 if selected else 2


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args(argv)
    if not 10 <= args.timeout <= 600:
        parser.error("timeout 10-600 required")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
