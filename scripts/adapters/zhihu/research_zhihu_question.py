"""Read a Zhihu question's title, detail and answers anonymously, via stealth Chromium.

Measured facts (2026-12-12):

    plain urllib       -> 200 on the homepage but no d_c0 (JS-generated); api/v4 -> 403
    question document   -> HTTP 403, BUT the browser hydrates 414 KB with .RichText answers
    __zse_ck           -> appears only after scrolling plus ~30 s, not at 5/10/20 s

So: drive a stealth browser, scroll until the answer count stops growing, then read
.QuestionHeader-title / .QuestionRichText / .AnswerItem .RichText directly.
Success is judged by extracted text, never by the HTTP status.

Usage:
    python research_zhihu_question.py --url https://www.zhihu.com/question/<id> --output-dir DIR
    python research_zhihu_question.py --question-id <id> --max-answers 20 --output-dir DIR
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
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SCHEMA = "research-zhihu-question-v1"
QID_RE = re.compile(r"/question/(\d{6,})")

RUNNER = r'''
import json, sys, time
from cloakbrowser import launch

qid = sys.argv[1]
max_answers = int(sys.argv[2]) if len(sys.argv) > 2 else 20
max_scrolls = int(sys.argv[3]) if len(sys.argv) > 3 else 12
idle_rounds = int(sys.argv[4]) if len(sys.argv) > 4 else 3

browser = launch(headless=True)
out = {"answers": [], "question": {}, "status": None, "scrolls": 0,
       "counts_by_scroll": [], "stopped_reason": None}
try:
    ctx = browser.new_context(viewport={"width": 1440, "height": 900},
                              locale="zh-CN", timezone_id="Asia/Shanghai")
    page = ctx.new_page()
    resp = page.goto("https://www.zhihu.com/question/" + qid,
                     wait_until="domcontentloaded", timeout=60000)
    out["status"] = resp.status if resp else None

    # Wait for the first answer container instead of a blind sleep.
    try:
        page.wait_for_selector(".AnswerItem", timeout=25000)
    except Exception:
        out["stopped_reason"] = "no_answer_container"

    # Scroll until the answer count stops growing (or we hit the ceiling).
    last = -1
    idle = 0
    for i in range(max_scrolls):
        count = page.evaluate("() => document.querySelectorAll('.AnswerItem').length")
        out["counts_by_scroll"].append(count)
        if count >= max_answers:
            out["stopped_reason"] = "max_answers"
            break
        if count == last:
            idle += 1
            if idle >= idle_rounds:
                out["stopped_reason"] = "no_growth"
                break
        else:
            idle = 0
        last = count
        page.evaluate("() => window.scrollBy(0, window.innerHeight * 1.5)")
        out["scrolls"] = i + 1
        time.sleep(1.6)

    if out["stopped_reason"] is None:
        out["stopped_reason"] = "max_scrolls"

    out["question"] = page.evaluate("""() => {
        const t = document.querySelector('.QuestionHeader-title');
        const d = document.querySelector('.QuestionRichText');
        return {title: t ? t.textContent.trim() : null,
                detail: d ? d.textContent.trim() : null};
    }""")

    out["answers"] = page.evaluate("""(limit) => {
        const seen = new Set();
        const rows = [];
        for (const node of document.querySelectorAll('.AnswerItem')) {
            if (rows.length >= limit) break;
            const body = node.querySelector('.RichText');
            const author = node.querySelector('.AuthorInfo-name');
            const vote = node.querySelector('.VoteButton--up');
            const text = body ? body.textContent.trim() : "";
            if (!text) continue;
            const key = text.slice(0, 80);
            if (seen.has(key)) continue;      // the list re-renders on scroll
            seen.add(key);
            rows.push({author: author ? author.textContent.trim() : null,
                       vote: vote ? vote.textContent.trim() : null,
                       text: text});
        }
        return rows;
    }""", max_answers)

    out["total_in_dom"] = page.evaluate(
        "() => document.querySelectorAll('.AnswerItem').length")
    out["cookies_has_zse"] = any(c["name"] == "__zse_ck" for c in ctx.cookies())
finally:
    browser.close()

print(json.dumps(out))
'''


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


VENDOR = _SKILL_ROOT / "vendor"


def find_cloak_python() -> str:
    """Locate a python that can `from cloakbrowser import launch`.

    Order: explicit env var -> vendored runtime -> agent-reach's own install. Vendored comes
    before agent-reach so the skill works on a machine without agent-reach.
    """
    explicit = os.environ.get("CLOAKBROWSER_PYTHON", "").strip()
    if explicit and Path(explicit).is_file():
        return explicit

    candidates = [
        VENDOR / "cloakbrowser-runtime" / "Scripts" / "python.exe",
        VENDOR / "cloakbrowser-runtime" / "bin" / "python",
    ]
    home = Path.home()
    candidates += [
        home / ".agent-reach" / "tools" / "cloakbrowser" / "venv" / "Scripts" / "python.exe",
        home / ".agent-reach" / "tools" / "cloakbrowser" / "venv" / "bin" / "python",
    ]
    for cand in candidates:
        if cand.is_file():
            return str(cand)
    return ""


def find_cloak_chromium() -> str:
    """Directory holding the stealth Chromium build (cloakbrowser reads CLOAKBROWSER_CACHE_DIR)."""
    explicit = os.environ.get("CLOAKBROWSER_CACHE_DIR", "").strip()
    if explicit and Path(explicit).is_dir():
        return explicit
    vendored = VENDOR / "cloakbrowser-chromium"
    if vendored.is_dir():
        return str(vendored)
    home = Path.home() / ".cloakbrowser"
    return str(home) if home.is_dir() else ""


def run(args) -> int:
    out_dir = Path(args.output_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    qid = args.question_id or ""
    if not qid:
        m = QID_RE.search(args.url or "")
        qid = m.group(1) if m else ""

    envelope: dict[str, Any] = {
        "ok": False, "schema": SCHEMA, "platform": "zhihu", "question_id": qid,
        "retrieved_at": utc_now(), "access_mode": "anonymous_stealth_browser",
        "items": [], "rows_returned": 0, "complete": False,
        "note": ("HTTP 403 is expected on the document request; the browser still hydrates the "
                 "answers. Success is judged by extracted text, not by status code."),
        "limitations": [
            "Needs the cloakbrowser venv (Playwright + stealth Chromium).",
            "Captures what the infinite list has rendered; a question with hundreds of answers "
            "still needs paging beyond the scroll ceiling.",
            "Collapsed long answers stay truncated by the site until expanded.",
        ],
    }
    if not qid:
        envelope["error"] = {"code": "BAD_INPUT", "hint": "pass --url or --question-id"}
        _emit(envelope, out_dir, 2)
        return 2

    py = find_cloak_python()
    if not py:
        envelope["error"] = {"code": "ADAPTER_MISSING",
                             "hint": ("cloakbrowser venv not found; set CLOAKBROWSER_PYTHON to a "
                                      "python that can `from cloakbrowser import launch`")}
        _emit(envelope, out_dir, 2)
        return 2

    tmp = Path(tempfile.mkdtemp(prefix="zhihu-q-"))
    runner = tmp / "runner.py"
    runner.write_text(RUNNER, encoding="utf-8")
    try:
        _env = os.environ.copy()
        _chromium = find_cloak_chromium()
        if _chromium:
            # cloakbrowser/config.py reads this; without it, it looks in ~/.cloakbrowser only.
            _env["CLOAKBROWSER_CACHE_DIR"] = _chromium
        proc = subprocess.run(
            [py, "-X", "utf8", str(runner), qid, str(args.max_answers),
             str(args.max_scrolls), str(args.idle_rounds)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=max(150, args.timeout * 3), env=_env)
    except subprocess.TimeoutExpired:
        envelope["error"] = {"code": "TIMEOUT", "hint": "raise --timeout"}
        _emit(envelope, out_dir, 2)
        return 2

    raw = (proc.stdout or "").strip()
    if not raw.startswith("{"):
        envelope["error"] = {"code": "ADAPTER_MISSING",
                             "hint": f"runner produced no JSON: {(proc.stderr or '')[-200:]}"}
        _emit(envelope, out_dir, 2)
        return 2

    data = json.loads(raw)
    question = data.get("question") or {}
    answers = data.get("answers") or []
    envelope["http_status"] = data.get("status")
    envelope["runtime_python"] = py
    envelope["chromium_dir"] = find_cloak_chromium() or None
    envelope["cookies_has_zse_ck"] = data.get("cookies_has_zse")
    envelope["scrolls"] = data.get("scrolls")
    envelope["counts_by_scroll"] = data.get("counts_by_scroll")
    envelope["total_in_dom"] = data.get("total_in_dom")
    envelope["stopped_reason"] = data.get("stopped_reason")

    items: list[dict] = []
    if question.get("title"):
        items.append({
            "id": f"q:{qid}", "kind": "document", "title": question["title"],
            "url": f"https://www.zhihu.com/question/{qid}",
            "text": "\n\n".join(filter(None, [question.get("title"),
                                              question.get("detail")]))[:80_000],
        })
    for idx, row in enumerate(answers):
        text = str(row.get("text") or "").strip()
        if not text:
            continue
        items.append({
            "id": f"a:{qid}:{idx}", "kind": "answer",
            "title": (row.get("author") or f"answer {idx + 1}")[:120],
            "url": f"https://www.zhihu.com/question/{qid}",
            "text": text[:120_000],
            "author": row.get("author"), "vote": row.get("vote"),
        })

    envelope["items"] = items
    envelope["rows_returned"] = len(items)
    envelope["ok"] = bool(items)
    # complete only when the list stopped growing AND we did not hit the scroll ceiling.
    envelope["complete"] = bool(items) and data.get("stopped_reason") in {"no_growth",
                                                                        "max_answers"}
    envelope["stop_reason"] = "OK" if items else "EMPTY"
    _emit(envelope, out_dir, 0 if items else 2)
    return 0 if items else 2


def _emit(envelope: dict, out_dir: Path, code: int) -> None:
    for name in ("result.json", "run-summary.json"):
        try:
            (out_dir / name).write_text(json.dumps(envelope, ensure_ascii=False, indent=1),
                                        encoding="utf-8")
        except OSError:
            pass
    print(json.dumps({k: envelope.get(k) for k in
                      ("schema", "ok", "rows_returned", "complete", "stop_reason",
                       "question_id", "http_status", "scrolls", "stopped_reason")},
                     ensure_ascii=True))
    raise SystemExit(code)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="")
    ap.add_argument("--question-id", default="")
    ap.add_argument("--max-answers", type=int, default=20)
    ap.add_argument("--max-scrolls", type=int, default=12)
    ap.add_argument("--idle-rounds", type=int, default=3,
                    help="stop after this many scrolls with no new answer")
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--output-dir", required=True)
    return ap


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass
    return run(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
