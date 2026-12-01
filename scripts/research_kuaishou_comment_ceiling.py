"""Re-run and summarize the current anonymous Kuaishou comment ceiling.

Runs the bundled tesla GraphQL tree and amagi H5 signed reader once each, then
merges their public rows with the existing union adapter. No login, cookie,
token, browser profile, captcha bypass or identity rotation. Service counts are
hints; results remain complete=false.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SCHEMA = "research-kuaishou-comment-ceiling-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tool(script: str, args: list[str], timeout: int) -> dict[str, Any]:
    process = subprocess.run([sys.executable, str(HERE / script), *args],
                             text=True, encoding="utf-8", errors="replace",
                             capture_output=True, timeout=timeout, check=False)
    last = None
    for line in reversed(process.stdout.splitlines()):
        if line.strip().startswith("{"):
            try:
                last = json.loads(line)
            except ValueError:
                continue
            break
    return {"returncode": process.returncode, "stdout": last,
            "stderr_tail": process.stderr[-300:]}


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "kuaishou-comment-ceiling-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=False)
    tesla_dir = out / "tesla"
    amagi_dir = out / "amagi"
    union_dir = out / "union"

    tesla = tool("research_kuaishou_tesla_tree.py",
                 ["--photo-id", args.photo_id, "--output-dir", str(tesla_dir),
                  "--max-pages", "20", "--sub-pages", "10",
                  "--timeout", str(args.timeout)], args.timeout + 120)
    amagi = tool("research_kuaishou_amagi_comments.py",
                 ["--photo-id", args.photo_id, "--number", "500",
                  "--output-dir", str(amagi_dir), "--timeout", str(max(args.timeout, 180))],
                 max(args.timeout, 180) + 60)
    tesla_result = tesla_dir / "kuaishou-tesla-tree-result.json"
    amagi_result = amagi_dir / "kuaishou-amagi-result.json"
    if not tesla_result.is_file() or not amagi_result.is_file():
        marker.write_text(json.dumps({"schema": SCHEMA, "status": "failed",
                                      "error": "source_receipt_missing", "tesla": tesla,
                                      "amagi": amagi}, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "source_receipt_missing"}, ensure_ascii=True))
        return 2
    union = tool("research_kuaishou_comment_union.py",
                 ["--tesla", str(tesla_result), "--amagi", str(amagi_result),
                  "--output-dir", str(union_dir)], args.timeout + 60)
    union_path = union_dir / "kuaishou-comment-union-result.json"
    if not union_path.is_file():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "union_receipt_missing"}, ensure_ascii=True))
        return 2
    merged = json.loads(union_path.read_text(encoding="utf-8"))
    amagi_data = json.loads(amagi_result.read_text(encoding="utf-8"))
    hint = merged.get("hint", {}).get("amagi_root_total") or amagi_data.get("comment_count_hint")
    receipts: dict[str, Any] = {}
    for label, directory in (("tesla", tesla_dir), ("amagi", amagi_dir), ("union", union_dir)):
        for path in sorted(directory.rglob("*")):
            if path.is_file():
                receipts[label + "/" + path.relative_to(directory).as_posix()] = sha(path)
    confirmed = bool(merged.get("union_nodes") and hint and
                     merged.get("union_roots", 0) < int(hint) and
                     amagi_data.get("requested_comments") == 500)
    result = {
        "schema": SCHEMA, "status": "ok" if confirmed else "unresolved",
        "anonymous_ceiling_confirmed": confirmed,
        "retrieved_at": utc_now(), "photo_id": args.photo_id,
        "root_hint": int(hint) if hint else None,
        "union_nodes": merged.get("union_nodes"),
        "union_roots": merged.get("union_roots"),
        "union_children": merged.get("union_children"),
        "route_counts": merged.get("route_counts"),
        "amagi_requested_comments": amagi_data.get("requested_comments"),
        "complete": False, "authentication": "none", "cookies_read": False,
        "tokens_read": False, "browser_profile_read": False,
        "challenge_solved": False, "identity_rotated": False,
        "automatic_retries": 0,
        "tools": {"tesla": tesla, "amagi": amagi, "union": union},
        "receipts": receipts,
        "limitations": [
            "A service hint is not coverage; union roots below the hint document an anonymous window.",
            "Captcha-gated legacy endpoints are not retried or bypassed.",
            "No login, cookie, token, browser profile or identity rotation is used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "status", "root_hint", "union_nodes",
                                             "union_roots", "union_children", "complete")},
                     ensure_ascii=True))
    return 0 if confirmed else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--photo-id", default="3x939pzdn2kawvw")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()
    raise SystemExit(run(args))


if __name__ == "__main__":
    main()
