"""Read public Reddit posts and comments through the Android app's anonymous GraphQL.

This adapter uses an application-only token issued to the official Reddit Android
client and the public persisted GraphQL operations SearchPosts / PostComments.
No account, user cookie, login state, browser profile or paid key is used.
Access tokens, loid and session headers stay in memory and are never written.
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
import heapq
import json
import re
import uuid
from collections import deque
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-reddit-gql-v1"
TOKEN_URL = "https://www.reddit.com/auth/v2/oauth/access-token/loid"
GQL_URL = "https://gql-fed.reddit.com/"
CLIENT_ID = "ohXpoqrZYub1kg"
USER_AGENT = "Reddit/Version 2024.22.1/Build 1652272/Android 12"
OPERATIONS = {
    "comments": "314f29c2494fd78c7844ef2c6b09acb4bef5b37ab50b4ddc01691d6d5c8433f8",
    "search": "8610e33521c90caa8d12576800c18b708ce0d19df3dfac8e2aad55d9860e4bf9",
}
SORTS = ("CONFIDENCE", "NEW", "TOP", "QA", "CONTROVERSIAL", "OLD", "LIVE")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def post_id(value: str) -> str:
    text = (value or "").strip()
    if text.startswith("t3_"):
        text = text[3:]
    if re.fullmatch(r"[a-z0-9]{4,12}", text):
        return text
    match = re.search(r"/comments/([a-z0-9]+)", text)
    if match:
        return match.group(1)
    match = re.search(r"[?&/]t3_([a-z0-9]{4,12})(?:$|[/?&#])", text)
    if match:
        return match.group(1)
    raise ValueError("reddit_post_id_or_url_required")


class RedditGqlError(RuntimeError):
    pass


class RedditGqlClient:
    """In-memory anonymous client. Headers containing credentials never leave this object."""

    def __init__(self, proxy: str | None = None, timeout: int = 30, opener: Any = None):
        if not 5 <= timeout <= 180:
            raise ValueError("timeout_5_180_required")
        if opener is None:
            handlers = []
            if proxy is not None:
                handlers.append(ProxyHandler({"http": proxy, "https": proxy}))
            opener = build_opener(*handlers)
        self.opener = opener
        self.timeout = timeout
        device = str(uuid.uuid4())
        self.device_headers = {
            "User-Agent": USER_AGENT,
            "x-reddit-retry": "algo=no-retries",
            "x-reddit-compression": "1",
            "x-reddit-qos": "12.345",
            "x-reddit-media-codecs": "available-codecs=video/avc, video/hevc",
            "Content-Type": "application/json; charset=UTF-8",
            "client-vendor-id": device,
            "X-Reddit-Device-Id": device,
        }
        self.headers: dict[str, str] = {}
        self.auth_refreshes = 0
        self._authenticate()

    def _http(self, url: str, headers: dict[str, str], body: str) -> tuple[int | None, dict[str, str], str]:
        request = Request(url, data=body.encode("utf-8"), headers=headers, method="POST")
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                return response.status, dict(response.headers), response.read().decode("utf-8", "replace")
        except HTTPError as exc:
            return exc.code, dict(exc.headers), exc.read(4096).decode("utf-8", "replace")
        except (URLError, TimeoutError, OSError, http.client.HTTPException):
            return None, {}, ""

    def _authenticate(self) -> None:
        basic = "Basic " + base64.b64encode((CLIENT_ID + ":").encode("utf-8")).decode("ascii")
        body = json.dumps({"scopes": ["*", "email", "pii"]})
        status, headers, text = self._http(TOKEN_URL, {**self.device_headers, "Authorization": basic}, body)
        if status != 200:
            raise RedditGqlError(f"token_http_{status}")
        try:
            token = json.loads(text)["access_token"]
        except (ValueError, KeyError, TypeError):
            raise RedditGqlError("token_invalid_body") from None
        fresh = {**self.device_headers, "Authorization": "Bearer " + token, "Accept": "application/json"}
        for key in ("x-reddit-loid", "x-reddit-session"):
            value = headers.get(key)
            if value:
                fresh[key] = value
        self.headers = fresh

    def query(self, operation: str, variables: dict[str, Any], name: str) -> tuple[dict[str, Any], str]:
        body = json.dumps({
            "operationName": name,
            "variables": variables,
            "extensions": {"persistedQuery": {"version": 1, "sha256Hash": OPERATIONS[operation]}},
        })
        for attempt in range(2):
            status, _headers, text = self._http(GQL_URL, self.headers, body)
            if status == 401 and attempt == 0:
                self._authenticate()
                self.auth_refreshes += 1
                continue
            if status != 200:
                raise RedditGqlError(f"gql_{name}_http_{status}")
            try:
                payload = json.loads(text)
            except ValueError:
                raise RedditGqlError("gql_invalid_json") from None
            if payload.get("errors"):
                raise RedditGqlError(f"gql_{name}_errors")
            data = payload.get("data")
            if not isinstance(data, dict):
                raise RedditGqlError("gql_missing_data")
            return data, digest(text)
        raise RedditGqlError("gql_auth_refresh_failed")

    def search_page(self, query: str, limit: int = 25, after: str | None = None, sort: str = "TOP") -> tuple[list[dict[str, Any]], dict[str, Any], str]:
        variables: dict[str, Any] = {
            "pageSize": limit, "productSurface": "", "filters": [], "sort": sort, "query": query,
        }
        if after:
            variables["afterCursor"] = after
        data, raw_digest = self.query("search", variables, "SearchPosts")
        collection = ((data.get("search") or {}).get("general") or {}).get("posts") or {}
        posts = [(edge or {}).get("node") or {} for edge in (collection.get("edges") or []) if edge]
        return posts, collection.get("pageInfo") or {}, raw_digest

    def comments_page(self, identifier: str, count: int = 200, depth: int = 10, after: str | None = None, sort: str = "CONFIDENCE") -> tuple[dict[str, Any], str]:
        variables: dict[str, Any] = {
            "id": identifier if identifier.startswith("t3_") else "t3_" + identifier,
            "sortType": sort,
            "count": count,
            "maxDepth": depth,
            "includeConsistencyToken": False,
            "includePremiumAvatarTreatment": False,
        }
        if after:
            variables["after"] = after
        data, raw_digest = self.query("comments", variables, "PostComments")
        info = data.get("postInfoById")
        if not isinstance(info, dict):
            raise RedditGqlError("missing_post_info")
        return info, raw_digest


def normalize_comment(tree: dict[str, Any], identifier: str) -> dict[str, Any] | None:
    node = tree.get("node") or {}
    if not isinstance(node, dict) or node.get("__typename") != "Comment":
        return None
    key = node.get("id") or node.get("name")
    if not key:
        return None
    author = node.get("authorInfo") or {}
    content = node.get("content") or {}
    return {
        "id": key,
        "parent_id": tree.get("parentId") or node.get("parentId"),
        "post_id": "t3_" + identifier,
        "depth": tree.get("depth"),
        "child_count": tree.get("childCount"),
        "author": author.get("name") if isinstance(author, dict) else None,
        "body": (content.get("markdown") or "")[:12000] if isinstance(content, dict) else "",
        "score": node.get("score"),
        "created_at": node.get("createdAt"),
        "permalink": node.get("permalink"),
    }


def normalize_post(node: dict[str, Any]) -> dict[str, Any]:
    subreddit = node.get("subreddit") or {}
    return {
        "id": node.get("id"),
        "title": node.get("title"),
        "author": (node.get("authorInfo") or {}).get("name"),
        "subreddit": subreddit.get("name") if isinstance(subreddit, dict) else None,
        "score": node.get("score"),
        "comment_count": node.get("commentCount"),
        "created_at": node.get("createdAt"),
        "permalink": node.get("permalink"),
    }


def crawl_comments(client: RedditGqlClient, identifier: str, pages: int, max_nodes: int,
                   count: int = 200, depth: int = 10, sort: str = "CONFIDENCE") -> dict[str, Any]:
    queue: deque[str | None] = deque([None])
    sentinel_queue: deque[str] = deque()
    branch_queue: list[tuple[int, int, str]] = []
    branch_seq = 0
    seen: set[str] = set()
    discovered_sentinel: set[str] = set()
    discovered_branch: set[str] = set()
    nodes: dict[str, dict[str, Any]] = {}
    page_rows: list[dict[str, Any]] = []
    meta: dict[str, Any] = {}
    while (queue or sentinel_queue or branch_queue) and len(page_rows) < pages and len(nodes) < max_nodes:
        if queue:
            cursor = queue.popleft()
            cursor_kind = "initial"
        elif sentinel_queue:
            cursor = sentinel_queue.popleft()
            cursor_kind = "sentinel"
        else:
            cursor = heapq.heappop(branch_queue)[2]
            cursor_kind = "branch"
        if cursor and cursor in seen:
            continue
        if cursor:
            seen.add(cursor)
        try:
            info, raw_digest = client.comments_page(identifier, count=count, depth=depth, after=cursor, sort=sort)
        except RedditGqlError as exc:
            page_rows.append({"page": len(page_rows) + 1, "cursor_kind": cursor_kind,
                              "cursor_sha256": digest(cursor) if cursor else None,
                              "error": str(exc), "raw_sha256": None})
            continue
        if not meta:
            meta = {"comment_count_hint": info.get("commentCount"), "title": info.get("title"),
                    "subreddit": ((info.get("subreddit") or {}).get("name") if isinstance(info.get("subreddit"), dict) else None)}
        trees = ((info.get("commentForest") or {}).get("trees") or [])
        fresh_comments = 0
        fresh_cursors = 0
        for tree in trees:
            if not isinstance(tree, dict):
                continue
            row = normalize_comment(tree, identifier)
            if row and row["id"] not in nodes:
                nodes[row["id"]] = row
                fresh_comments += 1
            more = tree.get("more")
            next_cursor = more.get("cursor") if isinstance(more, dict) else None
            if next_cursor:
                is_sentinel = tree.get("depth") in (0, None) and not tree.get("parentId")
                bucket = discovered_sentinel if is_sentinel else discovered_branch
                if next_cursor not in seen and next_cursor not in bucket:
                    bucket.add(next_cursor)
                    if is_sentinel:
                        sentinel_queue.append(next_cursor)
                    else:
                        hinted = more.get("count") if isinstance(more, dict) else None
                        priority = -int(hinted) if isinstance(hinted, int) else 0
                        branch_seq += 1
                        heapq.heappush(branch_queue, (priority, branch_seq, next_cursor))
                    fresh_cursors += 1
        page_rows.append({
            "page": len(page_rows) + 1,
            "cursor_kind": cursor_kind,
            "cursor_sha256": digest(cursor) if cursor else None,
            "trees": len(trees),
            "comments": len([tree for tree in trees if isinstance(tree, dict) and normalize_comment(tree, identifier)]),
            "new_unique_comments": fresh_comments,
            "new_cursors": fresh_cursors,
            "raw_sha256": raw_digest,
        })
    values = list(nodes.values())
    by_id = {row["id"]: row for row in values}
    linked = 0
    for row in values:
        parent = str(row.get("parent_id") or "")
        key = parent.replace("t1_", "")
        if key and (parent in by_id or key in by_id or "t1_" + key in by_id):
            linked += 1
    return {
        **meta,
        "post_id": identifier,
        "sort": sort,
        "pages": len(page_rows),
        "page_rows": page_rows,
        "unique_comments": len(values),
        "cursor_strategy": "sentinel_first_branch_count_priority",
        "cursors_discovered": len(discovered_sentinel) + len(discovered_branch),
        "cursors_pending": len([cursor for cursor in discovered_sentinel | discovered_branch if cursor not in seen]),
        "sentinel_cursors_discovered": len(discovered_sentinel),
        "branch_cursors_discovered": len(discovered_branch),
        "sentinel_pages": len([row for row in page_rows if row.get("cursor_kind") == "sentinel"]),
        "branch_pages": len([row for row in page_rows if row.get("cursor_kind") == "branch"]),
        "parent_links_resolved": linked,
        "comments": values,
        "complete": False,
    }


def parse_sorts(value: str | None, fallback: str) -> list[str]:
    raw = fallback if value is None else value
    parts = [part.strip().upper() for part in str(raw).split(",") if part.strip()]
    if not parts or any(part not in SORTS for part in parts) or len(set(parts)) != len(parts):
        raise ValueError("sort_or_sorts_invalid")
    return parts


def run(args: argparse.Namespace, client: RedditGqlClient | None = None) -> int:
    if not 1 <= args.pages <= 500 or not 1 <= args.max_nodes <= 50000:
        raise ValueError("pages_1_500_max_nodes_1_50000_required")
    sorts = parse_sorts(getattr(args, "sorts", None), args.sort)
    output = Path(args.output_dir).resolve()
    marker = output / "reddit-gql-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}))
        return 2
    output.mkdir(parents=True, exist_ok=True)
    client = client or RedditGqlClient(proxy=args.proxy, timeout=args.timeout)
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "mode": args.mode,
        "proxy_requested": bool(args.proxy),
        "cookies_read": False,
        "credentials_persisted": False,
        "complete": False,
    }
    if args.mode == "comments":
        identifier = post_id(args.url or args.post_id or "")
        if len(sorts) == 1:
            result.update(crawl_comments(client, identifier, args.pages, args.max_nodes,
                                         count=args.count, depth=args.depth, sort=sorts[0]))
        else:
            comments: dict[str, dict[str, Any]] = {}
            page_rows: list[dict[str, Any]] = []
            sort_runs: list[dict[str, Any]] = []
            for sort_name in sorts:
                partial = crawl_comments(client, identifier, args.pages, args.max_nodes,
                                         count=args.count, depth=args.depth, sort=sort_name)
                fresh = 0
                for row in partial["comments"]:
                    if row["id"] not in comments:
                        comments[row["id"]] = row
                        fresh += 1
                for page_row in partial["page_rows"]:
                    page_rows.append({"sort": sort_name, **page_row})
                for key in ("comment_count_hint", "title", "subreddit"):
                    if key not in result and key in partial:
                        result[key] = partial[key]
                sort_runs.append({
                    "sort": sort_name,
                    "pages": partial["pages"],
                    "unique_comments_in_sort": partial["unique_comments"],
                    "new_unique_comments_to_union": fresh,
                    "cursors_pending": partial["cursors_pending"],
                    "sentinel_cursors_discovered": partial["sentinel_cursors_discovered"],
                    "branch_cursors_discovered": partial["branch_cursors_discovered"],
                })
            values = list(comments.values())
            by_id = {row["id"]: row for row in values}
            linked = 0
            for row in values:
                parent = str(row.get("parent_id") or "")
                key = parent.replace("t1_", "")
                if key and (parent in by_id or key in by_id or "t1_" + key in by_id):
                    linked += 1
            result.update({
                "sorts": sorts,
                "sort": "+".join(sorts),
                "sort_runs": sort_runs,
                "pages": len(page_rows),
                "page_rows": page_rows,
                "unique_comments": len(values),
                "cursor_strategy": "multi_sort_sentinel_first_branch_count_priority",
                "cursors_discovered": sum(run["sentinel_cursors_discovered"] + run["branch_cursors_discovered"] for run in sort_runs),
                "cursors_pending": sum(run["cursors_pending"] for run in sort_runs),
                "sentinel_cursors_discovered": sum(run["sentinel_cursors_discovered"] for run in sort_runs),
                "branch_cursors_discovered": sum(run["branch_cursors_discovered"] for run in sort_runs),
                "sentinel_pages": len([row for row in page_rows if row.get("cursor_kind") == "sentinel"]),
                "branch_pages": len([row for row in page_rows if row.get("cursor_kind") == "branch"]),
                "parent_links_resolved": linked,
                "comments": values,
                "complete": False,
            })
    elif args.mode == "search":
        search_sort = "TOP" if sorts[0] == "CONFIDENCE" else sorts[0]
        posts: dict[str, dict[str, Any]] = {}
        after: str | None = None
        rows: list[dict[str, Any]] = []
        for page in range(args.pages):
            try:
                batch, info, raw_digest = client.search_page(args.query, limit=min(args.count, 100), after=after, sort=search_sort)
            except RedditGqlError as exc:
                rows.append({"page": page + 1, "error": str(exc), "raw_sha256": None})
                break
            fresh = 0
            for node in batch:
                row = normalize_post(node)
                key = row.get("id")
                if key and key not in posts:
                    posts[key] = row
                    fresh += 1
            cursor = info.get("endCursor") or info.get("after") or info.get("nextCursor")
            rows.append({"page": page + 1, "posts": len(batch), "new_unique_posts": fresh,
                         "cursor_sha256": digest(cursor) if cursor else None, "raw_sha256": raw_digest})
            if not cursor or cursor == after or len(posts) >= args.max_nodes:
                break
            after = cursor
        result.update({"query": args.query, "sort": search_sort, "sorts": [search_sort], "pages": len(rows), "page_rows": rows,
                       "unique_posts": len(posts), "posts": list(posts.values())})
    else:
        raise ValueError("mode_comments_or_search_required")
    result["status"] = "ok" if (
        result.get("unique_comments", result.get("unique_posts", 0)) > 0
    ) else "failed"
    result["tool"] = {"name": "reddit_anonymous_graphql", "read_only": True,
                      "auth_refreshes": getattr(client, "auth_refreshes", 0)}
    result["limitations"] = [
        "The application-only token is anonymous and is not a user account.",
        "PostComments exposes a bounded anonymous window; pending 'more' cursors remain unread.",
        "Sentinel cursors are followed before branch cursors to preserve top-level depth-first coverage within the page budget.",
        "Platform commentCount is a hint, never proof that the same number of comments was read.",
        "Access tokens, loid and session headers exist only in memory and are not persisted.",
        "No login, cookie, browser profile, paid key or challenge-solving is performed.",
    ]
    if args.mode == "comments" and len(sorts) > 1:
        result["limitations"].append(
            "Multiple public comment sorts are unioned by comment id; each sort is a separate bounded anonymous window and the union is still complete=false."
        )
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = {key: result[key] for key in ("schema", "status", "mode", "pages")}
    for key in ("post_id", "query", "comment_count_hint", "unique_comments", "unique_posts", "cursors_pending",
                "sentinel_cursors_discovered", "branch_cursors_discovered"):
        if key in result:
            summary[key] = result[key]
    print(json.dumps(summary, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("comments", "search"), default="comments")
    parser.add_argument("--url", help="Reddit post URL")
    parser.add_argument("--post-id", help="Reddit post id")
    parser.add_argument("--query", help="search query")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None, help="optional http(s) proxy; environment proxies are used when omitted")
    parser.add_argument("--pages", type=int, default=350)
    parser.add_argument("--max-nodes", type=int, default=40000)
    parser.add_argument("--count", type=int, default=200)
    parser.add_argument("--depth", type=int, default=10)
    parser.add_argument("--sort", default="CONFIDENCE", help="CONFIDENCE/NEW/TOP/QA/CONTROVERSIAL/OLD/LIVE")
    parser.add_argument("--sorts", default=None, help="comma-separated ordered public sorts; each sort receives the --pages budget")
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    try:
        return run(args)
    except (ValueError, RedditGqlError) as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
