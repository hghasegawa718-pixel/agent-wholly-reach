"""Read public Zhihu answer/article text from the official Tardis SSR mirror.

This adapter uses only the anonymous public mirror page and never reads a
cookie, token, login state or browser profile. The mirror covers a subset of
content; missed IDs are preserved as typed boundaries. Every result is a
bounded visible sample and is marked complete=false.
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
import html
import json
import re
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

SCHEMA = "research-zhihu-tardis-v1"
ID_RE = re.compile(r"^\d{5,32}$")
PROPS_RE = re.compile(r"window\.g_initialProps\s*=\s*(?=\{)")
ANSWER_PATH = re.compile(r"^(?:question/\d+/answer/|tardis/(?:zm|landing/zm)/ans/)(\d+)")
ARTICLE_PATH = re.compile(r"^(?:p/|tardis/(?:zm|landing/zm)/art/)(\d+)")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


class _Text(HTMLParser):
    IGNORE = {"script", "style", "noscript", "template", "svg"}
    BREAK = {"p", "div", "br", "li", "h1", "h2", "h3", "blockquote", "figure"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._depth = 0

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        tag = tag.lower()
        if tag in self.IGNORE:
            self._depth += 1
        elif not self._depth and tag in self.BREAK:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in self.IGNORE and self._depth:
            self._depth -= 1

    def handle_data(self, data: str) -> None:
        if not self._depth:
            self.parts.append(data)


def html_to_text(value: str) -> str:
    parser = _Text()
    parser.feed(value or "")
    lines = [re.sub(r"[ \t\u3000]+", " ", line).strip() for line in "".join(parser.parts).splitlines()]
    return "\n".join(line for line in lines if line)


def parse_target(url: str) -> tuple[str, str] | None:
    value = (url or "").strip()
    if "zhihu.com" not in value:
        return None
    path = re.sub(r"^https?://[^/]+/", "", value).split("?", 1)[0].strip("/")
    for kind, pattern in (("answer", ANSWER_PATH), ("article", ARTICLE_PATH)):
        match = pattern.match(path)
        if match and ID_RE.fullmatch(match.group(1)):
            return kind, match.group(1)
    return None


def endpoint(kind: str, item_id: str) -> str:
    return f"https://www.zhihu.com/tardis/zm/{('ans' if kind == 'answer' else 'art')}/{item_id}"


def parse_props(page: str) -> dict[str, Any]:
    text = page or ""
    match = PROPS_RE.search(text)
    if not match:
        return {}
    start = text.find("{", match.end())
    if start < 0:
        return {}
    try:
        # Decode by JSON syntax, not a non-greedy regex: a literal "};" inside a
        # title/body string must not terminate the props object early.
        value, _end = json.JSONDecoder().raw_decode(text, start)
    except (ValueError, RecursionError):
        return {}
    return value if isinstance(value, dict) else {}


def normalize(kind: str, item_id: str, props: dict[str, Any]) -> dict[str, Any] | None:
    render = props.get("renderHtml")
    if not isinstance(render, dict) or render.get("type") not in ("ans", "art"):
        return None
    content = str(render.get("content") or "")
    text = html_to_text(content)
    if not text:
        return None
    author = render.get("author") if isinstance(render.get("author"), dict) else {}
    return {
        "kind": kind,
        "item_id": item_id,
        "title": str(render.get("title") or ""),
        "question_id": str(render.get("question_token") or ""),
        "question_description": html_to_text(str(render.get("desc") or "")),
        "author": str(author.get("name") or ""),
        "text": text,
        "text_chars": len(text),
        "stats": {
            "upvoted_count": render.get("upvoted_count"),
            "comment_count": render.get("comment_count"),
            "favorite_count": render.get("favorites"),
            "question_answer_count": render.get("answer_count"),
        },
        "prev_answer_url": render.get("prev_answer"),
        "next_answer_url": render.get("next_answer"),
        "canonical": (
            f"https://www.zhihu.com/question/{render.get('question_token')}/answer/{item_id}"
            if kind == "answer" else f"https://zhuanlan.zhihu.com/p/{item_id}"
        ),
    }


def fetch(endpoint_url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    opener = (urllib.request.build_opener(urllib.request.ProxyHandler(
        {"http": proxy, "https": proxy})) if proxy else urllib.request.build_opener())
    request = urllib.request.Request(endpoint_url, headers={
        "User-Agent": UA, "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"})
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(4_000_001)
            return {"http_status": response.status, "final_url": response.geturl(),
                    "raw": raw[:4_000_000], "error": None}
    except Exception as exc:
        return {"http_status": getattr(exc, "code", None), "final_url": None,
                "raw": b"", "error": type(exc).__name__}


def run(args: argparse.Namespace) -> int:
    target = parse_target(args.url)
    if not target:
        raise SystemExit("public Zhihu answer/article URL required")
    kind, item_id = target
    out = Path(args.output_dir).resolve()
    raw_dir = out / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    queue: list[tuple[str, str]] = [(kind, item_id)]
    seen: set[str] = set()
    items: list[dict[str, Any]] = []
    boundaries: list[dict[str, Any]] = []
    while queue and len(seen) < max(1, args.max_items):
        current_kind, current_id = queue.pop(0)
        if current_id in seen:
            continue
        seen.add(current_id)
        url = endpoint(current_kind, current_id)
        got = fetch(url, args.proxy, args.timeout)
        page = got["raw"].decode("utf-8", "replace")
        digest = hashlib.sha256(got["raw"]).hexdigest()
        (raw_dir / f"{current_id}.html").write_text(page, encoding="utf-8", errors="replace")
        receipt = {"item_id": current_id, "endpoint": url, "http_status": got["http_status"],
                   "final_url": html.unescape(got["final_url"] or ""), "bytes": len(got["raw"]),
                   "sha256": digest, "error": got["error"]}
        props = parse_props(page)
        item = normalize(current_kind, current_id, props)
        if item is None:
            boundaries.append({**receipt, "reason": "tardis_miss_or_no_ssr_data"})
        else:
            items.append({**item, "receipt": receipt})
            if current_kind == "answer" and len(seen) < max(1, args.max_items):
                for field in ("prev_answer_url", "next_answer_url"):
                    nxt = parse_target(str(item.get(field) or ""))
                    if nxt and nxt[1] not in seen:
                        queue.append(nxt)
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "target_url": args.url,
        "proxy_used": bool(args.proxy),
        "authentication": "none",
        "cookies_read": False,
        "automatic_retries": 0,
        "route": "official public Tardis SSR mirror; covers a mirrored subset only",
        "complete": False,
        "items": items,
        "item_count": len(items),
        "boundaries": boundaries,
        "limitations": [
            "Tardis mirrors only a subset of Zhihu content; unmirrored IDs return an error page.",
            "Comment counts are hints from SSR metadata; comment and reply trees are not read.",
            "No user cookie, login state, token or browser profile is used.",
        ],
    }
    (out / "zhihu-tardis-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "item_count": len(items),
                      "boundary_count": len(boundaries), "complete": False}, ensure_ascii=True))
    return 0 if items else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Public Zhihu answer/article URL")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", help="Optional explicit http(s) proxy URL")
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--max-items", type=int, default=1)
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 120 or not 1 <= args.max_items <= 30:
        parser.error("timeout 5-120 and max-items 1-30 required")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
