"""Read public YouTube comments through the site's anonymous Innertube next API.

The adapter extracts the public web client key and anonymous visitor id from a
normal watch page, then follows the comment-section continuation tokens. It
never reads a user cookie, login state, browser profile or paid key. Comment
counts are platform hints; exact hint equality with no failed page closes the
anonymous public corpus and sets complete=true. Hidden comments and login-only
trees remain out of scope.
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
import base64
import datetime
import hashlib
import http.client
import json
import re
from collections import deque
from pathlib import Path
from typing import Any, Iterator
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-youtube-innertube-comments-v1"
NEXT_URL = "https://www.youtube.com/youtubei/v1/next?prettyPrint=false"
WATCH_URL = "https://www.youtube.com/watch?v="
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
DEFAULT_VERSION = "2.20250312.04.00"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def video_id(value: str) -> str:
    text = (value or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", text):
        return text
    for pattern in (r"[?&]v=([A-Za-z0-9_-]{11})", r"youtu\.be/([A-Za-z0-9_-]{11})",
                    r"/shorts/([A-Za-z0-9_-]{11})", r"/embed/([A-Za-z0-9_-]{11})"):
        match = re.search(pattern, text)
        if match:
            return match.group(1)
    raise ValueError("youtube_video_id_or_url_required")


def initial_token(identifier: str) -> str:
    payload = f"\x12\r\x12\x0b{identifier}\x18\x062'\"\x11\"\x0b{identifier}0\x00x\x020\x00B\x10comments-section"
    return base64.b64encode(payload.encode("utf-8")).decode("ascii")


def text_of(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        runs = value.get("runs")
        if isinstance(runs, list):
            return "".join(str(run.get("text") or "") for run in runs if isinstance(run, dict))
        if "simpleText" in value:
            return str(value["simpleText"])
    return ""


def continuation_tokens(value: Any) -> Iterator[str]:
    if isinstance(value, list):
        for item in value:
            yield from continuation_tokens(item)
    elif isinstance(value, dict):
        renderer = value.get("continuationItemRenderer")
        if isinstance(renderer, dict):
            endpoint = renderer.get("continuationEndpoint") or {}
            command = endpoint.get("continuationCommand") or {}
            token = command.get("token")
            if isinstance(token, str) and token:
                yield token
        for item in value.values():
            yield from continuation_tokens(item)


class InnertubeClient:
    def __init__(self, proxy: str | None = None, timeout: int = 45, retries: int = 2, opener: Any = None):
        if not 10 <= timeout <= 180 or not 0 <= retries <= 5:
            raise ValueError("timeout_10_180_retries_0_5_required")
        if opener is None:
            handlers = []
            if proxy is not None:
                handlers.append(ProxyHandler({"http": proxy, "https": proxy}))
            opener = build_opener(*handlers)
        self.opener = opener
        self.timeout = timeout
        self.retries = retries
        self.retry_count = 0
        self.headers = {"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"}

    def _open(self, request: Request) -> str:
        last_error: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                with self.opener.open(request, timeout=self.timeout) as response:
                    return response.read().decode("utf-8", "replace")
            except (URLError, TimeoutError, OSError, HTTPError, http.client.HTTPException) as exc:
                last_error = exc
                if attempt < self.retries:
                    self.retry_count += 1
        raise RuntimeError(f"transport_error_{type(last_error).__name__ if last_error else 'unknown'}")

    def watch_config(self, identifier: str) -> dict[str, Any]:
        html = self._open(Request(WATCH_URL + identifier, headers=self.headers))
        def field(name: str) -> str | None:
            match = re.search('"' + name + r'":"([^"]+)"', html)
            return match.group(1) if match else None
        key = field("INNERTUBE_API_KEY")
        if not key:
            raise RuntimeError("watch_page_api_key_missing")
        return {"api_key": key, "visitor_data": field("VISITOR_DATA"),
                "client_version": field("INNERTUBE_CLIENT_VERSION") or DEFAULT_VERSION}

    def next(self, config: dict[str, Any], token: str) -> dict[str, Any]:
        client: dict[str, Any] = {
            "clientName": "WEB",
            "clientVersion": config.get("client_version") or DEFAULT_VERSION,
            "hl": "en", "gl": "US",
        }
        if config.get("visitor_data"):
            client["visitorData"] = config["visitor_data"]
        body = json.dumps({"context": {"client": client}, "continuation": token})
        url = NEXT_URL + "&key=" + str(config["api_key"])
        headers = {**self.headers, "Content-Type": "application/json",
                   "X-Youtube-Client-Name": "1",
                   "X-Youtube-Client-Version": str(config.get("client_version") or DEFAULT_VERSION)}
        if config.get("visitor_data"):
            headers["X-Goog-Visitor-Id"] = str(config["visitor_data"])
        raw = self._open(Request(url, data=body.encode("utf-8"), headers=headers, method="POST"))
        try:
            payload = json.loads(raw)
        except ValueError:
            raise RuntimeError("next_invalid_json") from None
        if not isinstance(payload, dict):
            raise RuntimeError("next_missing_object")
        return payload


def response_items(response: dict[str, Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for endpoint in response.get("onResponseReceivedEndpoints") or []:
        if not isinstance(endpoint, dict):
            continue
        for command in ("reloadContinuationItemsCommand", "appendContinuationItemsAction"):
            block = endpoint.get(command) or {}
            if isinstance(block, dict) and isinstance(block.get("continuationItems"), list):
                items.extend(row for row in block["continuationItems"] if isinstance(row, dict))
    return items


def entity_map(response: dict[str, Any]) -> dict[str, dict[str, Any]]:
    mutations = (((response.get("frameworkUpdates") or {}).get("entityBatchUpdate") or {}).get("mutations") or [])
    result: dict[str, dict[str, Any]] = {}
    for mutation in mutations:
        if not isinstance(mutation, dict):
            continue
        payload = mutation.get("payload") or {}
        entity = payload.get("commentEntityPayload")
        if not isinstance(entity, dict):
            continue
        key = entity.get("key") or mutation.get("entityKey")
        properties = entity.get("properties") or {}
        comment_id = properties.get("commentId")
        if isinstance(key, str):
            result[key] = entity
        if isinstance(comment_id, str):
            result[comment_id] = entity
    return result


def normalize_comment(entity: dict[str, Any] | None, comment_id: str, parent: str | None,
                      depth: int, identifier: str) -> dict[str, Any] | None:
    if not isinstance(entity, dict):
        return None
    properties = entity.get("properties") or {}
    resolved_id = properties.get("commentId") or comment_id
    if not resolved_id:
        return None
    content = properties.get("content") or {}
    author = entity.get("author") or {}
    toolbar = entity.get("toolbar") or {}
    return {
        "id": resolved_id,
        "parent_id": parent,
        "depth": depth,
        "video_id": identifier,
        "text": text_of(content.get("content") if isinstance(content, dict) else content)[:20000],
        "author": author.get("displayName") if isinstance(author, dict) else None,
        "author_id": author.get("channelId") if isinstance(author, dict) else None,
        "published": properties.get("publishedTime"),
        "like_count": toolbar.get("likeCountNotliked") if isinstance(toolbar, dict) else None,
        "reply_count_hint": toolbar.get("replyCount") if isinstance(toolbar, dict) else None,
        "permalink": f"https://www.youtube.com/watch?v={identifier}&lc={resolved_id}",
    }


def parse_page(response: dict[str, Any], identifier: str, parent: str | None,
               depth: int) -> tuple[list[dict[str, Any]], list[tuple[str, str, int]], dict[str, Any]]:
    items = response_items(response)
    entities = entity_map(response)
    comments: list[dict[str, Any]] = []
    reply_jobs: list[tuple[str, str, int]] = []
    header: dict[str, Any] = {}
    for item in items:
        header_renderer = item.get("commentsHeaderRenderer")
        if isinstance(header_renderer, dict) and not header:
            count = text_of(header_renderer.get("countText"))
            match = re.search(r"\d[\d,]*", count)
            header["comment_count_hint"] = int(match.group(0).replace(",", "")) if match else None
            menu = (((header_renderer.get("sortMenu") or {}).get("sortFilterSubMenuRenderer") or {}).get("subMenuItems") or [])
            for sort_item in menu:
                if not isinstance(sort_item, dict):
                    continue
                title = str(sort_item.get("title") or "").casefold()
                token = ((((sort_item.get("serviceEndpoint") or {}).get("continuationCommand") or {}).get("token")))
                if title.startswith("top"):
                    header["top_token"] = token
                elif title.startswith("new"):
                    header["new_token"] = token
        thread = item.get("commentThreadRenderer")
        if not isinstance(thread, dict) and isinstance(item.get("commentViewModel"), dict):
            thread = {"commentViewModel": {"commentViewModel": item["commentViewModel"]},
                      "replies": item.get("replies") or {}}
        if not isinstance(thread, dict):
            continue
        view_model = ((thread.get("commentViewModel") or {}).get("commentViewModel") or {})
        key = view_model.get("commentKey") or view_model.get("toolbarStateKey")
        comment_id = view_model.get("commentId") or thread.get("commentId")
        entity = entities.get(key) or entities.get(comment_id)
        row = normalize_comment(entity, comment_id, parent, depth, identifier)
        if row:
            comments.append(row)
        replies = (thread.get("replies") or {}).get("commentRepliesRenderer") or {}
        if isinstance(replies, dict):
            for token in continuation_tokens(replies.get("contents") or []):
                reply_jobs.append((token, row["id"] if row else str(parent or ""), depth + 1))
    top_tokens: list[str] = []
    for item in items:
        renderer = item.get("continuationItemRenderer")
        if isinstance(renderer, dict):
            top_tokens.extend(continuation_tokens({"continuationItemRenderer": renderer}))
    return comments, reply_jobs, {"header": header, "next_token": top_tokens[0] if top_tokens else None,
                                  "items": len(items), "entities": len(entities)}


class CommentCrawler:
    def __init__(self, client: InnertubeClient, config: dict[str, Any], identifier: str):
        self.client = client
        self.config = config
        self.identifier = identifier
        self.nodes: dict[str, dict[str, Any]] = {}
        self.pages: list[dict[str, Any]] = []
        self.tokens: set[str] = set()
        self.hint: int | None = None
        self.sort_tokens: dict[str, str] = {}
        self.errors: list[dict[str, Any]] = []

    def fetch(self, token: str, parent: str | None, depth: int, label: str) -> dict[str, Any] | None:
        if token in self.tokens:
            return None
        self.tokens.add(token)
        try:
            response = self.client.next(self.config, token)
        except RuntimeError as exc:
            self.errors.append({"label": label, "token_sha256": digest(token), "error": str(exc)})
            return None
        comments, reply_jobs, meta = parse_page(response, self.identifier, parent, depth)
        fresh = 0
        for row in comments:
            if row["id"] not in self.nodes:
                self.nodes[row["id"]] = row
                fresh += 1
        header = meta["header"]
        if header.get("comment_count_hint") is not None and self.hint is None:
            self.hint = header["comment_count_hint"]
        for name in ("top_token", "new_token"):
            if header.get(name):
                self.sort_tokens[name] = header[name]
        self.pages.append({
            "label": label, "parent_id": parent, "depth": depth,
            "token_sha256": digest(token), "items": meta["items"],
            "entities": meta["entities"], "comments": len(comments),
            "new_unique_comments": fresh, "reply_continuations": len(reply_jobs),
            "next_token": bool(meta["next_token"]),
        })
        return {"reply_jobs": reply_jobs, "next_token": meta["next_token"]}

    def crawl(self, sort: str, pages: int, max_comments: int, max_reply_threads: int,
              reply_pages: int) -> dict[str, Any]:
        # `self.pages` accumulates across sorts, so the budget must be measured from
        # this call's starting offset. Using the absolute length made the second sort
        # exit immediately whenever pages // len(sorts) was reached by the first.
        pages_at_start = len(self.pages)
        first = self.fetch(initial_token(self.identifier), None, 0, "initial")
        reply_queue: deque[tuple[str, str | None, int]] = deque()
        top_queue: deque[tuple[str, str | None, int]] = deque()
        if first:
            for token, parent, depth in first["reply_jobs"][:max_reply_threads]:
                reply_queue.append((token, parent, depth))
            if first["next_token"]:
                selected = self.sort_tokens.get("new_token" if sort == "new" else "top_token")
                top_queue.append((selected or first["next_token"], None, 0))
        elif self.sort_tokens:
            selected = self.sort_tokens.get("new_token" if sort == "new" else "top_token")
            if selected:
                top_queue.append((selected, None, 0))
        replying = 0
        reply_pages_by_parent: dict[str, int] = {}
        top_pages = 0
        while ((reply_queue or top_queue)
               and (len(self.pages) - pages_at_start) < pages
               and len(self.nodes) < max_comments):
            if reply_queue and replying < max_reply_threads:
                token, parent, depth = reply_queue.popleft()
                label = "replies"
                parent_key = str(parent or "")
                used = reply_pages_by_parent.get(parent_key, 0)
                if depth > 8 or used >= reply_pages:
                    continue
                reply_pages_by_parent[parent_key] = used + 1
                replying += 1
            elif top_queue:
                token, parent, depth = top_queue.popleft()
                label = "top"
                top_pages += 1
                if top_pages > pages:
                    continue
            else:
                break
            result = self.fetch(token, parent, depth, label)
            if not result:
                continue
            if label == "replies":
                for child in result["reply_jobs"][:max_reply_threads]:
                    reply_queue.append(child)
            else:
                for child in result["reply_jobs"][:max_reply_threads]:
                    reply_queue.append(child)
                if result["next_token"]:
                    top_queue.append((result["next_token"], None, 0))
        values = list(self.nodes.values())
        if len(values) >= max_comments:
            reason = "MAX_COMMENTS"
        elif (len(self.pages) - pages_at_start) >= pages:
            reason = "MAX_PAGES"
        elif not (reply_queue or top_queue):
            reason = "CURSOR_EXHAUSTED"
        else:
            reason = "TRANSPORT_STOP"
        return {"sort": sort, "pages": len(self.pages), "unique_comments": len(values),
                "comment_count_hint": self.hint, "comment": values,
                "comments": values, "stop_reason": reason}


def coverage_closed(hint: int | None, unique: int, errors: list[dict[str, Any]]) -> bool:
    """Exact public-hint equality with a clean crawl closes the anonymous corpus."""
    return bool(hint and unique >= hint and not errors)


def run(args: argparse.Namespace, client: InnertubeClient | None = None) -> int:
    identifier = video_id(args.url or args.video_id or "")
    if not 1 <= args.pages <= 400 or not 1 <= args.max_comments <= 50000:
        raise ValueError("pages_1_400_max_comments_1_50000_required")
    output = Path(args.output_dir).resolve()
    marker = output / "youtube-innertube-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}))
        return 2
    output.mkdir(parents=True, exist_ok=True)
    client = client or InnertubeClient(proxy=args.proxy, timeout=args.timeout, retries=args.retries)
    config = client.watch_config(identifier)
    crawler = CommentCrawler(client, config, identifier)
    sorts = ("top", "new") if args.sort == "both" else (args.sort,)
    sort_results: list[dict[str, Any]] = []
    stop_reason = 'MAX_PAGES'
    per_sort_pages = args.pages if len(sorts) == 1 else max(1, args.pages // len(sorts))
    for sort in sorts:
        outcome = crawler.crawl(sort, per_sort_pages, args.max_comments,
                                args.max_reply_threads, args.reply_pages)
        sort_results.append(outcome)
        # the weakest reason across sorts is the honest one to report
        reason = outcome.get("stop_reason") or "MAX_PAGES"
        if reason != "CURSOR_EXHAUSTED":
            stop_reason = reason
    values = list(crawler.nodes.values())
    by_parent = sum(1 for row in values if row.get("parent_id"))
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": "ok" if values else "failed",
        "video_id": identifier, "sorts": list(sorts), "comment_count_hint": crawler.hint,
        "unique_comments": len(values), "root_comments": len(values) - by_parent,
        "reply_comments": by_parent, "pages": len(crawler.pages), "page_rows": crawler.pages,
        "failed_pages": crawler.errors, "pending_token_count": len([t for t in crawler.tokens if t]),
        "comments": values,
        "stop_reason": stop_reason,
        "complete": coverage_closed(crawler.hint, len(values), crawler.errors),
        "complete_basis": "anonymous Innertube continuations reach or exceed the public comment_count_hint with no failed page",
        "proxy_requested": bool(args.proxy),
        "transport_retries": client.retry_count,
        "cookies_read": False, "credentials_persisted": False,
        "tool": {"name": "youtube_anonymous_innertube", "read_only": True},
        "limitations": [
            "Watch-page API key and visitor data are public anonymous web-client values held only in memory.",
            "Hint equality closes the anonymously retrievable public corpus only; hidden or deleted comments and login-only trees remain out of scope.",
            "Reply continuations are expanded for a bounded number of root comments.",
            "No user cookie, login state, browser profile, paid key or challenge-solving is performed.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result.get(key) for key in (
        "schema", "status", "stop_reason", "video_id", "comment_count_hint",
        "unique_comments", "root_comments", "reply_comments", "pages",
        "transport_retries", "complete")}, ensure_ascii=True))
    return 0 if values else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="YouTube watch/shorts/embed URL")
    parser.add_argument("--video-id", help="11-character YouTube video id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--sort", choices=("top", "new", "both"), default="both")
    parser.add_argument("--pages", type=int, default=400)
    parser.add_argument("--max-comments", type=int, default=20000)
    parser.add_argument("--max-reply-threads", type=int, default=5000)
    parser.add_argument("--reply-pages", type=int, default=40)
    parser.add_argument("--timeout", type=int, default=45)
    parser.add_argument("--retries", type=int, default=2)
    args = parser.parse_args(argv)
    try:
        return run(args)
    except (ValueError, RuntimeError) as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
