"""Read bounded public Baidu Tieba search results or thread posts with aiotieba."""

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
import asyncio
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.parse


SCHEMA = "research-tieba-aiotieba-v1"
AIOTIEBA_VERSION = "4.8.4"
# 4.9.0 keeps the get_threads/search_in_forum/get_posts read-only API used here; accept both.
AIOTIEBA_COMPATIBLE_VERSIONS = ("4.8.4", "4.9.0")


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def iso_time(value):
    try:
        return datetime.datetime.fromtimestamp(
            int(value), datetime.timezone.utc
        ).isoformat()
    except (TypeError, ValueError, OSError, OverflowError):
        return None


def author_name(user):
    if user is None:
        return None
    for name in ("nick_name_new", "nick_name", "user_name"):
        value = getattr(user, name, None)
        if value:
            return str(value)
    return None


def user_id(user):
    if user is None:
        return None
    value = getattr(user, "user_id", None)
    return str(value) if value not in (None, "") else None


def classify_error(value):
    text = str(value or "")
    low = text.casefold()
    if any(marker in low for marker in ("验证码", "安全验证", "captcha")):
        code = "PLATFORM_BLOCKED"
    elif any(marker in low for marker in ("登录", "log in", "logged in", "login")):
        code = "NEED_LOGIN"
    elif any(marker in low for marker in ("429", "too many", "频繁", "限流")):
        code = "RATE_LIMITED"
    elif any(marker in low for marker in ("not found", "不存在", "已删除")):
        code = "NOT_FOUND"
    else:
        code = "UPSTREAM_ERROR"
    return {"code": code, "message": text[:4000] or None}


def comment_to_dict(value):
    return {
        "pid": str(getattr(value, "pid", "") or "") or None,
        "text": str(getattr(value, "text", "") or ""),
        "author": author_name(getattr(value, "user", None)),
        "author_id": user_id(getattr(value, "user", None)),
        "agree": getattr(value, "agree", None),
        "created_at": iso_time(getattr(value, "create_time", None)),
    }


def search_item(value):
    tid = getattr(value, "tid", None)
    return {
        "tid": str(tid) if tid is not None else None,
        "url": f"https://tieba.baidu.com/p/{tid}" if tid is not None else None,
        "forum_id": str(getattr(value, "forum_id", "") or "") or None,
        "forum_name": getattr(value, "forum_name", None),
        "title": str(getattr(value, "title", "") or ""),
        "text": str(getattr(value, "content", "") or getattr(value, "text", "") or ""),
        "author": author_name(getattr(value, "user", None)),
        "author_id": user_id(getattr(value, "user", None)),
        "created_at": iso_time(getattr(value, "create_time", None)),
        "reply_count": getattr(value, "post_num", None),
    }


def thread_item(value):
    """Serialize a forum thread-list row from aiotieba.Client.get_threads."""
    tid = getattr(value, "tid", None)
    return {
        "tid": str(tid) if tid is not None else None,
        "url": f"https://tieba.baidu.com/p/{tid}" if tid is not None else None,
        "title": str(getattr(value, "title", "") or ""),
        "text": str(getattr(value, "content", "") or getattr(value, "text", "") or ""),
        "author": author_name(getattr(value, "user", None)),
        "author_id": user_id(getattr(value, "user", None)),
        "reply_count": getattr(value, "reply_num", None),
        "created_at": iso_time(getattr(value, "create_time", None)),
        "last_reply_at": iso_time(getattr(value, "last_time", None)),
    }


def post_item(value):
    pid = getattr(value, "pid", None)
    tid = getattr(value, "tid", None)
    return {
        "tid": str(tid) if tid is not None else None,
        "pid": str(pid) if pid is not None else None,
        "url": (
            f"https://tieba.baidu.com/p/{tid}?pid={pid}"
            if tid is not None and pid is not None
            else None
        ),
        "floor": getattr(value, "floor", None),
        "forum_name": getattr(value, "fname", None),
        "text": str(getattr(value, "text", "") or ""),
        "author": author_name(getattr(value, "user", None)),
        "author_id": user_id(getattr(value, "user", None)),
        "is_thread_author": bool(getattr(value, "is_thread_author", False)),
        "agree": getattr(value, "agree", None),
        "disagree": getattr(value, "disagree", None),
        "reply_count": getattr(value, "reply_num", None),
        "created_at": iso_time(getattr(value, "create_time", None)),
        "comments": [
            comment_to_dict(comment) for comment in getattr(value, "comments", []) or []
        ],
    }


def response_error(value):
    error = getattr(value, "err", None)
    return classify_error(error) if error else None


async def acquire(args):
    import aiotieba

    if aiotieba.__version__ not in AIOTIEBA_COMPATIBLE_VERSIONS:
        return {
            "items": [],
            "error": {
                "code": "VERSION_MISMATCH",
                "message": f"expected one of {AIOTIEBA_COMPATIBLE_VERSIONS}, got {aiotieba.__version__}",
            },
        }
    async with aiotieba.Client() as client:
        if args.action == "threads":
            result = await client.get_threads(args.forum, pn=args.page, rn=args.limit)
            objs = getattr(result, "objs", []) or []
            return {
                "items": [thread_item(item) for item in objs],
                "error": response_error(result),
                "page": args.page,
                "has_more": len(objs) >= args.limit,
            }
        if args.action == "search":
            if args.forum:
                result = await client.search_in_forum(
                    args.forum, args.input, pn=args.page, rn=args.limit
                )
            else:
                result = await client.search_global(
                    args.input, pn=args.page, rn=args.limit
                )
            return {
                "items": [search_item(item) for item in getattr(result, "objs", [])],
                "error": response_error(result),
                "page": getattr(result, "current_page", args.page),
                "has_more": getattr(result, "has_more", None),
            }
        raw_tid = str(args.input or "").strip()
        if not raw_tid.isdigit():
            import re as _re
            m = _re.search(r"/p/(\d+)", raw_tid)
            if m:
                raw_tid = m.group(1)
        try:
            tid = int(raw_tid)
        except ValueError:
            return {
                "items": [],
                "error": {
                    "code": "BAD_INPUT",
                    "message": "thread action input must be a numeric tid",
                },
            }
        result = await client.get_posts(
            tid,
            pn=args.page,
            rn=args.limit,
            with_comments=args.comment_limit > 0,
            comment_rn=max(1, args.comment_limit),
        )
        return {
            "items": [post_item(item) for item in getattr(result, "objs", [])],
            "error": response_error(result),
            "page": getattr(result, "current_page", args.page),
            "has_more": getattr(result, "has_more", None),
        }


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def bundled_runtime_python():
    try:
        from research_agent_reach_setup import runtime_python

        candidate = runtime_python()
        return candidate if candidate.is_file() else None
    except (ImportError, OSError, ValueError):
        return None


def reexec_with_bundled_runtime(argv):
    if os.environ.get("DEEP_RESEARCH_TIEBA_REEXEC") == "1":
        return None
    candidate = bundled_runtime_python()
    if candidate is None or Path(sys.executable).resolve() == candidate.resolve():
        return None
    env = dict(os.environ)
    env["DEEP_RESEARCH_TIEBA_REEXEC"] = "1"
    return subprocess.run(
        [str(candidate), str(Path(__file__).resolve()), *argv],
        stdin=subprocess.DEVNULL,
        env=env,
        check=False,
    ).returncode


def main(argv=None):
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser()
    parser.add_argument("--action", choices=["search", "thread", "threads"], required=True)
    parser.add_argument("--input", default="")
    parser.add_argument("--forum")
    parser.add_argument("--page", type=int, default=1)
    parser.add_argument("--pages", type=int, default=10,
                        help="For thread action, follow has_more across this many pages")
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--comment-limit", type=int, default=200,
                        help="sub-comment window per floor; 200 returns the full visible window in aiotieba 4.8.4 despite its range warning")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--reuse-existing", action="store_true")
    args = parser.parse_args(raw_argv)

    try:
        import aiotieba  # noqa: F401
    except ImportError:
        code = reexec_with_bundled_runtime(raw_argv)
        if code is not None:
            return code
        print(json.dumps({
            "schema": SCHEMA,
            "status": "failed",
            "error": "bundled_runtime_not_installed",
            "next": "run research_agent_reach_setup.py --install",
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2
    if args.action == "threads" and not (args.forum or "").strip():
        parser.error("--forum is required for threads action")
    if args.action != "threads" and not args.input.strip():
        parser.error("--input must not be empty")
    if not 1 <= args.page <= 1000:
        parser.error("--page must be between 1 and 1000")
    if not 1 <= args.pages <= 200:
        parser.error("--pages must be between 1 and 200")
    maximum = 50 if args.action == "search" else 30
    if not 1 <= args.limit <= maximum:
        parser.error(f"--limit must be between 1 and {maximum}")
    if not 0 <= args.comment_limit <= 200:
        parser.error("--comment-limit must be between 0 and 200")
    if args.forum and args.action not in ("search", "threads"):
        parser.error("--forum is available only for search or threads")

    output = Path(args.output_dir).resolve()
    marker = output / "tieba-aiotieba-result.json"
    if marker.exists() and not args.reuse_existing:
        print(json.dumps({
            "schema": SCHEMA,
            "status": "failed",
            "error": "output_directory_already_consumed",
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2
    output.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    try:
        acquired = asyncio.run(acquire(args))
    except Exception as exc:  # aiotieba exposes several transport exception types.
        acquired = {
            "items": [],
            "error": classify_error(f"{type(exc).__name__}: {exc}"),
            "page": args.page,
            "has_more": None,
        }
    paging = {"requested_pages": getattr(args, "pages", 1) or 1,
              "pages_read": 1, "receipts": [], "errors": [],
              "duplicate_rows_skipped": 0}
    partial_stop = None
    if args.action == "thread" and paging["requested_pages"] > 1 and not acquired["error"]:
        page_receipt = output / f"tieba-aiotieba-envelope-page-{args.page}.json"
        page_receipt.write_text(json.dumps(acquired, ensure_ascii=False, indent=2) + "\n",
                                encoding="utf-8")
        paging["receipts"].append({"page": args.page, "items": len(acquired.get("items") or []),
                                   "has_more": acquired.get("has_more"),
                                   "relative_path": page_receipt.name})
        seen_keys = {str(item.get("url") or item.get("floor") or "")
                     for item in acquired.get("items") or [] if isinstance(item, dict)}
        for page_number in range(args.page + 1, args.page + paging["requested_pages"]):
            if not acquired.get("has_more"):
                break
            page_args = argparse.Namespace(**vars(args))
            page_args.page = page_number
            try:
                extra = asyncio.run(acquire(page_args))
            except Exception as exc:
                code = classify_error(f"{type(exc).__name__}: {exc}")
                paging["errors"].append({"page": page_number, "code": code})
                if partial_stop is None:
                    partial_stop = code
                break
            if extra.get("error"):
                paging["errors"].append({"page": page_number,
                                         "code": extra["error"]})
                if partial_stop is None:
                    partial_stop = extra["error"]
                break
            receipt_path = output / f"tieba-aiotieba-envelope-page-{page_number}.json"
            receipt_path.write_text(json.dumps(extra, ensure_ascii=False, indent=2) + "\n",
                                    encoding="utf-8")
            paging["receipts"].append({"page": page_number,
                                       "items": len(extra.get("items") or []),
                                       "has_more": extra.get("has_more"),
                                       "relative_path": receipt_path.name})
            for item in extra.get("items") or []:
                key = str(item.get("url") or item.get("floor") or "") if isinstance(item, dict) else ""
                if key and key in seen_keys:
                    paging["duplicate_rows_skipped"] += 1
                    continue
                if key:
                    seen_keys.add(key)
                acquired.setdefault("items", []).append(item)
            acquired["has_more"] = extra.get("has_more")
            paging["pages_read"] += 1
    if acquired.get("error"):
        status = "failed"
    elif partial_stop:
        status = "partial"
    else:
        status = "ok"
    terminal_error = acquired.get("error") or partial_stop
    stop_reason = terminal_error.get("code") if isinstance(terminal_error, dict) else None
    browser_fallback = None
    if acquired.get("error"):
        # aiotieba verification/login wall: render the public HTML in a real
        # headless browser (the existing browser renderer) and keep the saved
        # DOM for downstream extraction instead of stopping at the API error.
        inp = str(getattr(args, "input", "") or "")
        forum = str(getattr(args, "forum", "") or "")
        if getattr(args, "action", "") == "thread":
            target = inp if inp.startswith(("http://", "https://")) else f"https://tieba.baidu.com/p/{inp}"
        elif inp:
            target = "https://tieba.baidu.com/f/search/res?ie=utf-8&qw=" + urllib.parse.quote(inp)
        elif forum:
            target = "https://tieba.baidu.com/f?kw=" + urllib.parse.quote(forum)
        else:
            target = ""
        if target:
            save = output / "tieba-browser-fallback.html"
            try:
                proc = subprocess.run(
                    [sys.executable, str(_SKILL_ROOT / "scripts/runtime/research_browser_render.py"),
                     target, "--json", "--save", str(save), "--timeout", "30"],
                    capture_output=True, text=True, timeout=45)
                browser_fallback = {"route": "research_browser_render.py", "url": target,
                                    "returncode": proc.returncode,
                                    "rendered_file": save.name if save.exists() else None}
                try:
                    rendered = json.loads(proc.stdout)
                    browser_fallback["text_preview"] = str(rendered.get("text") or "")[:1200]
                except Exception:
                    browser_fallback["text_preview"] = (proc.stdout or "")[:1200]
            except Exception as exc:  # noqa: BLE001
                browser_fallback = {"route": "research_browser_render.py", "url": target,
                                    "returncode": None, "error": type(exc).__name__}
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": status,
        "action": args.action,
        "input": args.input,
        "forum": args.forum,
        "page": acquired.get("page", args.page),
        "has_more": acquired.get("has_more"),
        "paging": paging,
        "items": acquired.get("items", []),
        "error": acquired.get("error"),
        "stop_reason": stop_reason,
        "browser_fallback": browser_fallback,
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "tool": {
            "name": "aiotieba",
            "version": AIOTIEBA_VERSION,
            "read_only": True,
        },
        "automatic_retries": False,
        "limitations": [
            "Search results and thread-list rows are candidates; opening and checking a thread is separate.",
            "Thread pages and embedded comments are bounded samples, not a complete server-side discussion tree. threads action is the forum home listing through the aiotieba client API.",
            "Verification pages and login requirements are preserved as access failures.",
        ],
    }
    receipt = output / "tieba-aiotieba-envelope.json"
    receipt.write_text(
        json.dumps(acquired, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    result["files"] = [{
        "relative_path": receipt.name,
        "bytes": receipt.stat().st_size,
        "sha256": file_sha256(receipt),
    }]
    marker.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(result, ensure_ascii=True))
    return 0 if status in ("ok", "partial") else 2


if __name__ == "__main__":
    raise SystemExit(main())

