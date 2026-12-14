"""Read anonymously rendered Zhihu question hot comments from initialData.

The public question page can return HTTP 403 while still rendering public
content and embedded hot comments in #js-initialData. This wrapper uses the
bundled Playwright runtime in a fresh anonymous context; it never reads a
cookie, token, browser profile or session value and never solves a challenge.
Only public comment fields and a SHA-256 of initialData are persisted.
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

import argparse, hashlib, json, os, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCHEMA = "research-zhihu-question-hot-comments-v1"
RUNTIME_ZIP = (HERE.parent / "assets/agent-reach/runtime-tools/playwright-node-modules.zip").resolve()
RUNNER = HERE / "research_zhihu_question_hot_comments.mjs"


def utc_now() -> str:
    import datetime
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def find_node() -> str:
    candidate = shutil.which("node")
    if candidate:
        return candidate
    known = Path("C:/Program Files/nodejs/node.exe")
    if known.is_file():
        return str(known)
    raise RuntimeError("node_runtime_required")


def node_modules_dir() -> tuple[str, object | None]:
    existing = os.environ.get("NODE_PATH")
    if existing and (Path(existing) / "playwright" / "index.js").is_file():
        return existing, None
    if not RUNTIME_ZIP.is_file():
        raise RuntimeError("bundled_playwright_runtime_missing")
    temporary = tempfile.TemporaryDirectory(prefix="zhihu-hot-playwright-")
    with zipfile.ZipFile(RUNTIME_ZIP) as archive:
        for name in archive.namelist():
            if name.startswith("node_modules/") and not name.endswith("/"):
                target = Path(temporary.name) / name
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(name) as source, target.open("wb") as sink:
                    shutil.copyfileobj(source, sink)
    return str(Path(temporary.name) / "node_modules"), temporary


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "result.json"
    if out.exists() and any(out.iterdir()):
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_directory_must_be_empty"}, ensure_ascii=False))
        return 2
    modules, temporary = node_modules_dir()
    try:
        env = os.environ.copy()
        env["NODE_PATH"] = modules
        completed = subprocess.run(
            [find_node(), str(RUNNER), args.url, str(out)],
            env=env, capture_output=True, text=True, timeout=args.timeout,
            encoding="utf-8", errors="replace",
        )
    finally:
        if temporary is not None:
            temporary.cleanup()
    try:
        summary = json.loads(completed.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "runner_output_unreadable",
                          "stderr": completed.stderr[-400:]}, ensure_ascii=False))
        return 2
    if not summary.get("ok") or not marker.is_file():
        print(json.dumps({"schema": SCHEMA, "ok": False, "runner": summary,
                          "stderr": completed.stderr[-400:]}, ensure_ascii=False))
        return 2
    raw = marker.read_bytes()
    receipt = json.loads(raw)
    report = {
        "schema": SCHEMA, "ok": True, "retrieved_at": utc_now(),
        "url": receipt["url"], "http_status": receipt["http_status"],
        "comment_label": receipt["comment_label"],
        "unique_comments": receipt["unique_comments"],
        "result_sha256": hashlib.sha256(raw).hexdigest(),
        "complete": False, "authentication": "none",
        "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "automatic_retries": 0,
    }
    (out / "run-summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True,
                        help="public Zhihu question URL")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--timeout", type=int, default=180)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
