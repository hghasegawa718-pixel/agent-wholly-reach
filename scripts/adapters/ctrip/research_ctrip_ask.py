"""Read public Ctrip Q&A and attraction reviews through the public reader.

The adapter accepts an ask list URL, an ask detail URL, or a sight/review URL.
It saves the raw reader markdown and a SHA-256 receipt, extracts ask IDs,
question text, visible answers, and visible review samples. No login, cookie,
token or browser profile is used; samples are bounded and complete=false.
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
import re
import urllib.request
from pathlib import Path
from typing import Any

from research_jina_reader import (  # noqa: E402
    READER, build_opener, fetch_reader,
)

SCHEMA = "research-ctrip-ask-v1"
ASK_ID_RE = re.compile(r"askId=(\d+)")
ANSWER_HINT_RE = re.compile(r"全部回答\s*\((\d+)\)")
REVIEW_HINT_RE = re.compile(r"用户点评\s*\((\d+)\)")
FOOD_HINT_RE = re.compile(r"游友点评\s*\((\d+)\s*条点评\)")
META_PREFIX = ("title:", "url source:", "final url:", "published time:",
               "markdown content:", "warning:")
BOILERPLATE_START = ("携程旅行网", "登录", "注册", "我的订单", "联系客服")


def build_opener(proxy: str | None):
    if proxy:
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    return urllib.request.build_opener()


def fetch(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    got = fetch_reader(url, proxy, timeout, opener_factory=build_opener)
    return {"http_status": got["http_status"], "final_url": got["final_url"],
            "raw": got["raw"], "error": got["error"],
            "reader": got["reader"], "reader_attempts": got["reader_attempts"],
            "endpoint_failover_attempts": got["endpoint_failover_attempts"],
            "truncated": got["truncated"]}


def parse_mode(url: str) -> str:
    if "askId=" in url:
        return "ask"
    if "/asks/" in url or "/asks?" in url:
        return "list"
    if "/food/" in url:
        return "food"
    if "/sight/" in url or "-dianping" in url:
        return "sight"
    return "unknown"


def clean_lines(markdown: str) -> list[str]:
    values = []
    for line in markdown.splitlines():
        value = line.strip()
        if not value or len(value) > 800:
            continue
        if value.lower().startswith(META_PREFIX) or value.startswith(("![", "[!")):
            continue
        values.append(value)
    return values


def parse_ask(markdown: str) -> dict[str, Any]:
    lines = clean_lines(markdown)
    question = next((x.lstrip("# ").strip() for x in lines if x.startswith("# #")), "")
    hint = ANSWER_HINT_RE.search(markdown)
    answers = []
    for index, line in enumerate(lines):
        if "发布于" not in line or index + 1 >= len(lines):
            continue
        nxt = lines[index + 1]
        if not nxt.startswith("###"):
            continue
        author = lines[index - 1] if index and not lines[index - 1].startswith(("![", "#")) else ""
        answers.append({"author": author[:100], "meta": line[:160],
                        "text": nxt.lstrip("# ").strip()[:1000]})
    related = sorted(set(ASK_ID_RE.findall(markdown)))
    return {"question": question[:500], "answer_hint": int(hint.group(1)) if hint else None,
            "answers": answers[:100], "answer_count": len(answers),
            "related_ask_ids": related[:100]}


def parse_sight(markdown: str) -> dict[str, Any]:
    lines = clean_lines(markdown)
    hint = REVIEW_HINT_RE.search(markdown)
    title = next((x.split(":", 1)[1].strip() for x in markdown.splitlines()
                  if x.lower().startswith("title:")), "")
    reviews = []
    for index, line in enumerate(lines):
        if not re.match(r"^\d+(?:\.\d+)?分", line) or index + 1 >= len(lines):
            continue
        body = lines[index + 1]
        if not body or body.startswith(("上一页", "下一页", "写点评")):
            continue
        reviews.append({"score_line": line[:80], "text": body[:1200]})
    qa = []
    for index, line in enumerate(lines):
        if "用户问答" not in line:
            continue
        for pos in range(index + 1, min(index + 30, len(lines))):
            match = re.match(r"^(.+?)[（(](\d+)个回答[）)]$", lines[pos])
            if match:
                qa.append({"question": match.group(1)[:300],
                           "answer_hint": int(match.group(2))})
                continue
            if pos + 1 < len(lines):
                match2 = re.match(r"^[（(](\d+)个回答[）)]$", lines[pos + 1])
                if match2 and len(lines[pos]) >= 2:
                    qa.append({"question": lines[pos][:300],
                               "answer_hint": int(match2.group(1))})
    return {"title": title[:300], "review_hint": int(hint.group(1)) if hint else None,
            "reviews": reviews[:100], "review_count": len(reviews),
            "user_questions": qa[:30]}



def parse_food(markdown: str) -> dict[str, Any]:
    lines = markdown.splitlines()
    title = next((x.split(":", 1)[1].strip() for x in lines
                  if x.lower().startswith("title:")), "")
    hint = FOOD_HINT_RE.search(markdown)
    start = next((i for i, x in enumerate(lines) if "游友点评(" in x), -1)
    reviews = []
    skip = ("口味：", "人均消费：", "4.", "全部", "好评", "智能排序", "◆", "!", "![", "(", "（")
    if start >= 0:
        i = start + 1
        while i < len(lines) and len(reviews) < 100:
            if "口味：" not in lines[i] and "人均消费：" not in lines[i]:
                i += 1
                continue
            author_index = i - 1
            while author_index > start and (
                not lines[author_index].strip()
                or lines[author_index].strip().startswith(skip)
                or lines[author_index].strip().endswith("条点评")
            ):
                author_index -= 1
            author = lines[author_index].strip() if author_index > start else ""
            k = i
            while k < len(lines) and "发布点评" not in lines[k]:
                k += 1
            if k >= len(lines):
                break
            meta = [lines[x].strip() for x in range(author_index + 1, i + 1)
                    if lines[x].strip()]
            body = " ".join(lines[x].strip() for x in range(i + 1, k)
                            if lines[x].strip() and not lines[x].strip().startswith("!["))
            if author and body:
                reviews.append({"author": author[:100], "meta": meta[:3],
                                "text": body[:1500], "date_line": lines[k].strip()[:80]})
            i = k + 1
    return {"title": title[:300], "review_hint": int(hint.group(1)) if hint else None,
            "reviews": reviews, "review_count": len(reviews)}

def parse_list(markdown: str) -> dict[str, Any]:
    ids = sorted(set(ASK_ID_RE.findall(markdown)))
    return {"ask_ids": ids[:200], "ask_id_count": len(ids)}


def run(args: argparse.Namespace) -> int:
    mode = parse_mode(args.url)
    if mode == "unknown":
        raise SystemExit("public Ctrip ask list/detail or sight URL required")
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    got = fetch(args.url, args.proxy, args.timeout)
    text = got["raw"].decode("utf-8", "replace")
    (out / "reader.md").write_text(text, encoding="utf-8", errors="replace")
    parsed = {"list": parse_list, "ask": parse_ask, "sight": parse_sight, "food": parse_food}[mode](text)
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "target_url": args.url,
        "reader": got.get("reader") or READER,
        "reader_attempts": got.get("reader_attempts", []),
        "endpoint_failover_attempts": got.get("endpoint_failover_attempts", 0),
        "mode": mode,
        "proxy_used": bool(args.proxy),
        "http_status": got["http_status"],
        "final_url": got["final_url"],
        "error": got["error"],
        "bytes": len(got["raw"]),
        "sha256": hashlib.sha256(got["raw"]).hexdigest(),
        "authentication": "none",
        "cookies_read": False,
        "automatic_retries": 0,
        "complete": False,
        "extracted": parsed,
        "limitations": [
            "A third-party reader projection is not a first-party Ctrip API attestation.",
            "Only currently rendered answers/reviews are collected; page parameters did not change the sample in live tests.",
            "Counts are hints; no complete question, answer or review tree is claimed.",
        ],
    }
    (out / "ctrip-ask-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "mode": mode,
                      "status": "ok" if got["error"] is None else "failed",
                      "bytes": len(got["raw"]), "complete": False}))
    return 0 if got["error"] is None else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", help="Optional explicit http(s) proxy URL")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 120:
        parser.error("timeout 5-120 required")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
