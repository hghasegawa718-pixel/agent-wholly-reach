"""Expand one public Zhihu question into answer comments read anonymously.

The question page SSR exposes hot comments whose embedded path names the
answer they belong to. Those answer ids are then used with the public answer
comment API, including child replies. Only anonymous public data is used: a
fresh browser page for SSR, then credential-free HTTP requests. No login,
Cookie, token, browser profile, CAPTCHA bypass or identity rotation. Sensitive
site-issued fields are discarded; raw bytes are hashed but never written.
Results stay complete=false because hinted totals are not coverage.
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


import argparse, datetime, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from research_zhihu_question_hot_comments import node_modules_dir  # noqa: E402
from research_zhihu_answer_comments import fetch  # noqa: E402

PAUSE_SECONDS = 0.0
SCHEMA = "research-zhihu-question-answer-corpus-v1"
HOT_RUNNER = HERE / "research_zhihu_question_hot_comments.py"
ANSWER_IN_PATH = re.compile(r"entities\.answers\.(\d+)\.hotComment")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes | str) -> str:
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def question_id(value: str) -> str:
    match = re.search(r"(?:question/|question_)(\d+)", value)
    candidate = match.group(1) if match else value.strip()
    if not candidate.isdigit():
        raise ValueError("question_id_or_url_required")
    return candidate


def read_hot(question_url: str, hot_dir: Path, timeout: int) -> dict[str, Any]:
    if hot_dir.exists() and any(hot_dir.iterdir()):
        raise ValueError("hot_output_dir_must_be_empty")
    modules, temporary = node_modules_dir()
    try:
        env = os.environ.copy()
        env["NODE_PATH"] = modules
        completed = subprocess.run(
            [sys.executable, str(HOT_RUNNER), "--url", question_url,
             "--output-dir", str(hot_dir), "--timeout", str(timeout)],
            env=env, capture_output=True, text=True, timeout=timeout + 60,
            encoding="utf-8", errors="replace",
        )
    finally:
        if temporary is not None:
            temporary.cleanup()
    marker = hot_dir / "result.json"
    if not marker.is_file():
        raise RuntimeError("hot_runner_no_result:" + completed.stderr[-2000:])
    raw = marker.read_bytes()
    result = json.loads(raw.decode("utf-8"))
    result["receipt_sha256"] = sha(raw)
    return result


def answer_ids(hot: dict[str, Any], limit: int) -> list[str]:
    ids: list[str] = []
    for row in hot.get("comments") or []:
        match = ANSWER_IN_PATH.search(str(row.get("embedded_at") or ""))
        if match and match.group(1) not in ids:
            ids.append(match.group(1))
        if len(ids) >= limit:
            break
    return ids


def project(node: dict[str, Any], parent: str | None, answer: str, kind: str) -> dict[str, Any]:
    author = node.get("author") or {}
    return {
        "id": str(node.get("id")),
        "answer_id": answer,
        "kind": kind,
        "parent_id": str(parent) if parent else None,
        "text": node.get("content", ""),
        "author_name": author.get("name"),
        "created_time": node.get("created_time"),
        "like_count": node.get("like_count", node.get("vote_count")),
        "child_comment_count": node.get("child_comment_count"),
    }


def paged(url: str, referer: str, proxy: str | None, timeout: int,
          max_pages: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = []
    log: list[dict[str, Any]] = []
    for page in range(max_pages):
        result = fetch(url, referer, timeout, proxy)
        log.append({"page": page, "url_sha256": sha(url),
                    "http_status": result.get("http_status"),
                    "raw_bytes": result.get("raw_bytes"),
                    "raw_sha256": result.get("raw_sha256"),
                    "error": result.get("error")})
        payload = result.get("payload")
        if not isinstance(payload, dict):
            break
        batch = payload.get("data") or []
        if not isinstance(batch, list):
            break
        rows.extend(batch)
        paging = payload.get("paging") or {}
        nxt = paging.get("next")
        if paging.get("is_end") or not isinstance(nxt, str) or not nxt.startswith("https://www.zhihu.com/api/v4/"):
            break
        url = nxt
        if PAUSE_SECONDS > 0:
            time.sleep(PAUSE_SECONDS)
    return rows, log


def collect(args: argparse.Namespace) -> dict[str, Any]:
    out = Path(args.output_dir).resolve()
    marker = out / "result.json"
    if marker.exists():
        raise ValueError("output_directory_already_consumed")
    out.mkdir(parents=True, exist_ok=True)
    qid = question_id(args.url)
    question_url = f"https://www.zhihu.com/question/{qid}"
    hot = read_hot(question_url, out / "hot", args.timeout)
    ids = answer_ids(hot, args.max_answers)
    proxy = args.proxy or None
    global PAUSE_SECONDS
    PAUSE_SECONDS = float(getattr(args, "pause_seconds", 0.0) or 0.0)
    comments: list[dict[str, Any]] = []
    seen: set[str] = set()
    hints: dict[str, dict[str, Any]] = {}
    requests_log: list[dict[str, Any]] = []
    for aid in ids:
        referer = f"{question_url}/answer/{aid}"
        roots: list[str] = []
        per_call: dict[str, Any] = {"score": 0, "normal": 0, "children": 0}
        for order in ("score", "normal"):
            url = (f"https://www.zhihu.com/api/v4/answers/{aid}/comments"
                   f"?offset=0&limit=20&order_by={order}" if order == "score" else
                   f"https://www.zhihu.com/api/v4/answers/{aid}/comments"
                   "?offset=0&limit=20&order=normal&status=open")
            nodes, log = paged(url, referer, proxy, args.timeout, args.max_root_pages)
            requests_log.extend({"answer_id": aid, "kind": "root_" + order, **row} for row in log)
            per_call[order] = len(nodes)
            for node in nodes:
                key = str(node.get("id"))
                if not key or key in seen:
                    continue
                seen.add(key)
                roots.append(key)
                comments.append(project(node, None, aid, "root"))
        child_hint = 0
        for rid in roots[:args.max_child_roots]:
            url = (f"https://www.zhihu.com/api/v4/comment_v5/comment/{rid}"
                   "/child_comment?order_by=ts&limit=20&offset=0")
            nodes, log = paged(url, referer, proxy, args.timeout, args.max_child_pages)
            requests_log.extend({"answer_id": aid, "kind": "child", "root_id": rid, **row} for row in log)
            for node in nodes:
                child_hint += 1
                key = str(node.get("id"))
                if not key or key in seen:
                    continue
                seen.add(key)
                per_call["children"] += 1
                comments.append(project(node, rid, aid, "child"))
        hints[aid] = {"root_hint": None, "child_rows_seen": child_hint,
                      "score_rows": per_call["score"], "normal_rows": per_call["normal"],
                      "unique_comments": len([c for c in comments if c["answer_id"] == aid])}
    if not comments and isinstance(hot.get("comments"), list):
        for hrow in hot.get("comments") or []:
            if not isinstance(hrow, dict):
                continue
            hid = str(hrow.get("id") or hrow.get("comment_id") or "")
            htext = str(hrow.get("content") or hrow.get("text") or "").strip()
            if not htext:
                continue
            key = hid or sha(htext)[:16]
            if key in seen:
                continue
            seen.add(key)
            comments.append({
                "id": key,
                "answer_id": None,
                "kind": "root",
                "parent_id": None,
                "text": htext,
                "author_name": hrow.get("author_name") or (hrow.get("author") or {}).get("name") if isinstance(hrow.get("author"), dict) else hrow.get("author"),
                "created_time": hrow.get("created_time"),
                "like_count": hrow.get("like_count", hrow.get("vote_count")),
                "child_comment_count": hrow.get("child_comment_count"),
            })
    hot_http_status = hot.get("http_status")
    stop_reason = None
    if not comments and hot_http_status in (401, 403):
        stop_reason = "PLATFORM_BLOCKED"
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "question_url": question_url,
        "hot_receipt_sha256": hot.get("receipt_sha256"),
        "hot_http_status": hot_http_status,
        "hot_comment_label": hot.get("comment_label"),
        "hot_unique_comments": hot.get("unique_comments"),
        "stop_reason": stop_reason,
        "answer_ids": ids, "answer_count": len(ids),
        "comments_total": len(comments), "roots": len([c for c in comments if c["kind"] == "root"]),
        "children": len([c for c in comments if c["kind"] == "child"]),
        "answer_hints": hints, "requests": len(requests_log), "pause_seconds": PAUSE_SECONDS,
        "available": bool(comments), "complete": False,
        "authentication": "none", "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "automatic_retries": 0,
        "limitations": [
            "Answer ids come only from hot comments embedded in the public question SSR; questions without embedded hot comments expose no answer ids through this anonymous route.",
            "Hinted counts are server-side totals and never coverage; hidden, deleted and review-pending comments are outside the anonymous window.",
            "Site-issued fields, cursor URLs and raw response bodies are hashed but never persisted.",
        ],
    }
    (out / "comments.json").write_text(
        json.dumps({"schema": SCHEMA, "comments": comments}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    (out / "requests.json").write_text(
        json.dumps({"schema": SCHEMA, "rows": requests_log}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", required=True, help="public Zhihu question URL or id")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    ap.add_argument("--timeout", type=int, default=25)
    ap.add_argument("--max-answers", type=int, default=8)
    ap.add_argument("--max-root-pages", type=int, default=20)
    ap.add_argument("--max-child-pages", type=int, default=5)
    ap.add_argument("--max-child-roots", type=int, default=40)
    ap.add_argument("--pause-seconds", type=float, default=0.0)
    args = ap.parse_args(argv)
    try:
        result = collect(args)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": type(exc).__name__, "detail": str(exc)[:300]}))
        return 2
    print(json.dumps({"ok": True, "schema": SCHEMA, "available": result["available"],
                      "answer_count": result["answer_count"], "comments_total": result["comments_total"],
                      "stop_reason": result.get("stop_reason"),
                      "complete": False, "output_dir": args.output_dir}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
