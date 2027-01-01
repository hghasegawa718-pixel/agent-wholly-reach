"""Bounded anonymous 快手 comments through the bundled amagi H5 signer.

No login, cookie, browser profile, token or CAPTCHA handling. The site-signed
parameters are produced inside the bundled Node runtime and never written to a
receipt. Every response is saved verbatim with its SHA-256; results stay
complete=false because the service hint is not proof of a full tree.
"""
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
from _browser_runtime import native_path, node_exe


import argparse
import datetime
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = _SKILL_ROOT
RUNTIME = SKILL_DIR / "assets" / "kuaishou-amagi-runtime" / "run.mjs"
URL_PATTERNS = (
    re.compile(r"kuaishou\.com/short-video/([A-Za-z0-9_-]+)"),
    re.compile(r"kuaishou\.com/profile/[^/]+/([A-Za-z0-9_-]+)"),
    re.compile(r"v\.kuaishou\.com/short-video/([A-Za-z0-9_-]+)"),
)


def photo_id_from_url(value):
    text = str(value or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]+", text):
        return text
    for pattern in URL_PATTERNS:
        match = pattern.search(text)
        if match:
            return match.group(1)
    raise ValueError("kuaishou_photo_id_required")


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def collect_nodes(comments):
    data = (comments or {}).get("response", {}).get("data", {}) or {}
    roots = {}
    children = {}
    for row in data.get("rootComments") or []:
        key = str(row.get("comment_id") or "")
        if key:
            roots[key] = row
    for root_id, group in (data.get("subCommentsMap") or {}).items():
        for row in (group or {}).get("subComments") or []:
            key = str(row.get("comment_id") or "")
            if key:
                children[key] = row
    return roots, children


def run(args):
    photo_id = photo_id_from_url(args.url or args.photo_id)
    if not RUNTIME.is_file():
        raise FileNotFoundError("bundled amagi runtime missing")
    node = node_exe() if not args.node or args.node == "node" else native_path(shutil.which(args.node) or "")
    if not node:
        raise RuntimeError("node_executable_missing")

    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    if (output_dir / "kuaishou-amagi-result.json").exists():
        raise FileExistsError("result_exists")

    with tempfile.TemporaryDirectory(prefix="drl-kuaishou-amagi-") as tmp:
        tmp_dir = Path(tmp)
        proc = subprocess.run(
            [node, str(RUNTIME), "--photo-id", photo_id, "--number", str(args.number), "--out", str(tmp_dir)],
            cwd=str(RUNTIME.parent), capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=args.timeout, check=False,
        )
        manifest_path = tmp_dir / "manifest.json"
        if not manifest_path.is_file():
            raise RuntimeError("amagi_manifest_missing: " + proc.stderr[:500])
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        receipt_dir = output_dir / "receipts"
        receipt_dir.mkdir(exist_ok=True)
        receipts = []
        blobs = {}
        for row in manifest.get("receipts") or []:
            name = str(row.get("file") or "")
            if not name or Path(name).name != name:
                raise ValueError("unsafe_receipt_name")
            source = tmp_dir / name
            actual = digest(source)
            if actual != row.get("sha256"):
                raise ValueError("receipt_hash_mismatch:" + name)
            target = receipt_dir / name
            if target.exists():
                raise FileExistsError("receipt_exists:" + name)
            raw = source.read_bytes()
            target.write_bytes(raw)
            blobs[name] = json.loads(raw.decode("utf-8"))
            receipts.append({
                "kind": row.get("kind"),
                "method": row.get("method"),
                "file": "receipts/" + name,
                "bytes": row.get("bytes"),
                "sha256": actual,
            })

        comments = blobs.get("comments.json") or {}
        roots, children = collect_nodes(comments)
        response = comments.get("response") or {}
        data = response.get("data") or {}
        meta = response.get("meta") or {}
        incomplete = meta.get("incomplete") or {}
        if incomplete.get("kind") == "rate_limit":
            stop_reason = "rate_limited"
        elif not roots:
            stop_reason = "no_roots"
        else:
            stop_reason = "bounded_request"
        result = {
            "schema": 1,
            "platform": "kuaishou",
            "route": "bundled amagi H5 signed comments",
            "photo_id": photo_id,
            "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "status": "ok" if response.get("success") and roots else "unavailable",
            "stop_reason": stop_reason,
            "requested_comments": args.number,
            "roots_returned": len(roots),
            "children_returned": len(children),
            "nodes": len(roots) + len(children),
            "comment_count_hint": data.get("commentCount"),
            "next_pcursor": data.get("pcursor"),
            "incomplete": incomplete or None,
            "complete": False,
            "cookies_read": False,
            "captcha_solved": False,
            "login_required": False,
            "runtime_stdout": proc.stdout.strip()[:1000],
            "runtime_stderr": proc.stderr.strip()[:1000],
            "runtime_exit_code": proc.returncode,
            "root_samples": [{"id": str(row.get("comment_id")), "text": row.get("content"), "author": row.get("author_name"), "time": row.get("time")} for row in list(roots.values())[:5]],
            "receipts": receipts,
        }
        (output_dir / "kuaishou-amagi-result.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps({k: result[k] for k in ("status", "roots_returned", "children_returned", "nodes", "comment_count_hint", "stop_reason", "complete")}, ensure_ascii=False))
        return 0 if result["status"] == "ok" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="公开快手作品 URL")
    parser.add_argument("--photo-id", help="作品 ID")
    parser.add_argument("--number", type=int, default=50, help="amagi 目标条数，1..500")
    parser.add_argument("--node", default="node", help="node 可执行文件")
    parser.add_argument("--timeout", type=int, default=180, help="子进程秒数上限")
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    if not (args.url or args.photo_id):
        parser.error("one of --url or --photo-id is required")
    try:
        return run(args)
    except Exception as exc:
        print(json.dumps({"status": "error", "error_type": type(exc).__name__, "error": str(exc)[:500]}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
