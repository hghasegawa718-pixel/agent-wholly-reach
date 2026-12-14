"""Read public X timelines through X's anonymous guest GraphQL route.

No account, user cookie, saved browser profile or paid API key is used. A
site-minted guest token and the public web bearer are kept in memory only and
never written to evidence. This route is for public profile timelines; X keeps
SearchTimeline and the logged-in following feed behind login.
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
from pathlib import Path
from typing import Any, Iterator
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-x-guest-gql-v1"
GUEST_URL = "https://api.x.com/1.1/guest/activate.json"
GQL_BASE = "https://x.com/i/api/graphql/"
PUBLIC_BEARER = "AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA"
USER_HASHES = ("IGgvgiOx4QZndDHuD3x9TQ", "1VOOyvKkiI3FMmkeDNxM9A")
TWEETS_HASHES = ("q6xj5bs0hapm9309hexA_g", "PNd0vlufvrcIwrAnBYKE9g")
TWEET_RESULT_HASHES = ("mBvBWlQTokiFzvsbpVLiKQ", "T9pF_JQAreIoqn0HjHrUjg")
RELAY_INTERNAL = {
    "__relay_internal__pv__xclientsfeaturesappviewerisloggedinrelayprovider": False,
    "__relay_internal__pv__replydownvoteenabledrelayprovider": False,
    "__relay_internal__pv__xclientsfeaturestranslationgroktranslatedpostenabledrelayprovider": False,
    "__relay_internal__pv__postctafetchenabledrelayprovider": False,
    "__relay_internal__pv__xclientsfeaturestweetcomponentsgrokanalyzepostrelayprovider": False,
    "__relay_internal__pv__xclientsfeaturestranslationnoteautotranslationenabledrelayprovider": False,
    "__relay_internal__pv__liveeventpostcontextenabledrelayprovider": False,
    "__relay_internal__pv__sportspostcontextenabledrelayprovider": False,
    "__relay_internal__pv__timelineuserbioautotranslationrelayprovider": False,
}
HANDLE = re.compile(r"^[A-Za-z0-9_]{1,15}$")
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
FEATURES = {
    "responsive_web_graphql_exclude_directive_enabled": True,
    "verified_phone_label_enabled": False,
    "responsive_web_graphql_timeline_navigation_enabled": True,
    "tweetypie_unmention_optimization_enabled": True,
    "responsive_web_edit_tweet_api_enabled": True,
    "view_counts_everywhere_api_enabled": True,
    "responsive_web_enhance_cards_enabled": False,
    "tweet_results_by_rest_id_enabled": True,
    "longform_notetweets_consumption_enabled": True,
}


class XGuestError(RuntimeError):
    pass


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def clean_handle(value: str) -> str:
    handle = (value or "").lstrip("@").strip()
    if not HANDLE.fullmatch(handle):
        raise ValueError("x_handle_required")
    return handle


class XGuestClient:
    """In-memory anonymous X web client; no cookies or persistent state."""

    def __init__(self, proxy: str | None = None, timeout: int = 30, opener: Any = None):
        if not 5 <= timeout <= 120:
            raise ValueError("timeout_5_120_required")
        if opener is None:
            handlers = []
            if proxy:
                handlers.append(ProxyHandler({"http": proxy, "https": proxy}))
            opener = build_opener(*handlers)
        self.opener = opener
        self.timeout = timeout
        self.guest_token: str | None = None
        self.guest_refreshes = 0
        self.user_hash_used: str | None = None
        self.tweets_hash_used: str | None = None
        self.tweet_result_hash_used: str | None = None
        self._activate()

    def _headers(self) -> dict[str, str]:
        headers = {
            "Authorization": "Bearer " + PUBLIC_BEARER,
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
            "x-twitter-active-user": "yes",
            "x-twitter-client-language": "en",
            "Origin": "https://x.com",
            "Referer": "https://x.com/",
        }
        if self.guest_token:
            headers["x-guest-token"] = self.guest_token
        return headers

    def _http(self, url: str, data: bytes | None = None, method: str = "GET") -> tuple[int | None, bytes]:
        request = Request(url, data=data, headers=self._headers(), method=method)
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                return response.status, response.read(8 * 1024 * 1024 + 1)
        except HTTPError as exc:
            return exc.code, exc.read(8192)
        except (URLError, TimeoutError, OSError):
            return None, b""

    def _activate(self) -> None:
        status, raw = self._http(GUEST_URL, data=b"", method="POST")
        if status != 200:
            raise XGuestError(f"guest_activate_http_{status}")
        try:
            token = json.loads(raw.decode("utf-8"))["guest_token"]
        except (ValueError, KeyError, UnicodeDecodeError, TypeError):
            raise XGuestError("guest_activate_invalid_body") from None
        self.guest_token = str(token)

    def query(self, operation: str, hashes: tuple[str, ...], variables: dict[str, Any],
              extra_variables: dict[str, Any] | None = None,
              field_toggles: dict[str, Any] | None = None) -> tuple[dict[str, Any], str]:
        full_variables = {**variables, **(extra_variables or {})}
        params = {
            "variables": json.dumps(full_variables, separators=(",", ":")),
            "features": json.dumps(FEATURES, separators=(",", ":")),
        }
        if field_toggles:
            params["fieldToggles"] = json.dumps(field_toggles, separators=(",", ":"))
        last_status: int | None = None
        for hash_value in hashes:
            url = GQL_BASE + hash_value + "/" + operation + "?" + urlencode(params)
            for attempt in range(2):
                status, raw = self._http(url)
                last_status = status
                if status in (399, 401, 403) and attempt == 0:
                    self._activate()
                    self.guest_refreshes += 1
                    continue
                if status != 200:
                    break
                try:
                    payload = json.loads(raw.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    raise XGuestError("gql_invalid_json") from None
                if payload.get("errors"):
                    break
                data = payload.get("data")
                if not isinstance(data, dict):
                    raise XGuestError("gql_missing_data")
                if operation == "UserByScreenName":
                    self.user_hash_used = hash_value
                elif operation == "UserTweets":
                    self.tweets_hash_used = hash_value
                elif operation == "TweetResultByRestId":
                    self.tweet_result_hash_used = hash_value
                return data, digest(raw)
        raise XGuestError(f"gql_{operation}_http_{last_status}")

    def user_by_screen_name(self, handle: str) -> tuple[dict[str, Any], str]:
        data, raw_digest = self.query("UserByScreenName", USER_HASHES, {
            "screen_name": handle,
            "withSafetyModeUserFields": True,
        })
        result = (((data.get("user") or {}).get("result")) or {})
        if result.get("__typename") != "User" or not result.get("rest_id"):
            raise XGuestError("user_not_found_or_unavailable")
        return result, raw_digest

    def tweet_result(self, post_id: str) -> tuple[dict[str, Any], str]:
        if not post_id.isdigit() or not 1 <= len(post_id) <= 25:
            raise ValueError("post_id_digits_required")
        data, raw_digest = self.query(
            "TweetResultByRestId", TWEET_RESULT_HASHES,
            {"restId": post_id, "withFocalTweet": True, "withArticleRichContentState": False},
            extra_variables=RELAY_INTERNAL,
        )
        result = (((data.get("tweet_result_by_rest_id") or {}).get("result")) or {})
        if not result.get("rest_id"):
            raise XGuestError("tweet_result_missing")
        return result, raw_digest

    def user_tweets(self, user_id: str, count: int = 20, cursor: str | None = None) -> tuple[dict[str, Any], str]:
        variables: dict[str, Any] = {
            "userId": user_id,
            "count": count,
            "includePromotedContent": False,
            "withQuickPromoteEligibilityTweetFields": False,
            "withVoice": True,
        }
        if cursor:
            variables["cursor"] = cursor
        data, raw_digest = self.query("UserTweets", TWEETS_HASHES, variables)
        result = (((data.get("user") or {}).get("result")) or {})
        timeline = (((result.get("timeline") or {}).get("timeline")) or {})
        if not timeline:
            raise XGuestError("timeline_missing")
        return timeline, raw_digest


def walk(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from walk(value)


def cursor_from_timeline(timeline: dict[str, Any]) -> str | None:
    for instruction in timeline.get("instructions") or []:
        if not isinstance(instruction, dict):
            continue
        for entry in instruction.get("entries") or []:
            content = (entry or {}).get("content") or {}
            if not isinstance(content, dict) or content.get("__typename") != "TimelineTimelineCursor":
                continue
            if content.get("cursorType") in ("Next", "Bottom") and content.get("value"):
                return str(content["value"])
    return None


def normalize_tweet(result: dict[str, Any]) -> dict[str, Any] | None:
    if not isinstance(result, dict):
        return None
    if result.get("__typename") == "TweetWithVisibilityResults":
        result = result.get("tweet") or {}
    if result.get("__typename") != "Tweet" or not result.get("rest_id"):
        return None
    legacy = result.get("legacy") or {}
    details = result.get("details") or {}
    counts = result.get("counts") or {}
    views = result.get("views") or {}
    note = (((result.get("note_tweet") or {}).get("note_tweet_results") or {}).get("result")) or {}
    author_result = (((result.get("core") or {}).get("user_results") or {}).get("result")) or {}
    author_core = author_result.get("core") or {}
    screen_name = author_core.get("screen_name")
    identifier = result["rest_id"]
    created_at = legacy.get("created_at")
    if not created_at and details.get("created_at_ms"):
        try:
            created_at = datetime.datetime.fromtimestamp(
                int(details["created_at_ms"]) / 1000, datetime.timezone.utc
            ).isoformat()
        except (TypeError, ValueError, OverflowError, OSError):
            created_at = None

    def metric(current: str, legacy_name: str) -> Any:
        value = counts.get(current)
        return value if value is not None else legacy.get(legacy_name)

    return {
        "id": identifier,
        "text": details.get("full_text") or legacy.get("full_text") or note.get("text") or "",
        "created_at": created_at,
        "author": screen_name,
        "url": f"https://x.com/{screen_name}/status/{identifier}" if screen_name else None,
        "metrics": {
            "replies": metric("reply_count", "reply_count"),
            "reposts": metric("retweet_count", "retweet_count"),
            "likes": metric("favorite_count", "favorite_count"),
            "views": views.get("count") if views.get("count") is not None else legacy.get("view_count"),
        },
    }


def read_tweet(client: XGuestClient, post_id: str) -> dict[str, Any]:
    result, raw_digest = client.tweet_result(post_id)
    tweet = normalize_tweet(result)
    if not tweet or tweet["id"] != post_id:
        raise XGuestError("tweet_normalization_failed")
    return {
        "post_id": post_id,
        "tweet": tweet,
        "raw_sha256": raw_digest,
        "complete": False,
    }


def crawl_timeline(client: XGuestClient, handle: str, pages: int, count: int) -> dict[str, Any]:
    user, user_digest = client.user_by_screen_name(handle)
    tweets: dict[str, dict[str, Any]] = {}
    page_rows: list[dict[str, Any]] = []
    cursor: str | None = None
    seen_cursors: set[str] = set()
    for page in range(pages):
        timeline, raw_digest = client.user_tweets(str(user["rest_id"]), count=count, cursor=cursor)
        fresh = 0
        for node in walk(timeline):
            tweet_results = node.get("tweet_results") if isinstance(node.get("tweet_results"), dict) else None
            tweet = normalize_tweet(tweet_results.get("result") if tweet_results else None)
            if tweet and tweet["id"] not in tweets:
                tweets[tweet["id"]] = tweet
                fresh += 1
        next_cursor = cursor_from_timeline(timeline)
        page_rows.append({
            "page": page + 1,
            "new_unique_tweets": fresh,
            "next_cursor_sha256": digest(next_cursor.encode("utf-8")) if next_cursor else None,
            "user_raw_sha256": user_digest if page == 0 else None,
            "raw_sha256": raw_digest,
        })
        if not next_cursor or next_cursor in seen_cursors:
            break
        seen_cursors.add(next_cursor)
        cursor = next_cursor
    legacy = user.get("legacy") or {}
    return {
        "handle": clean_handle(handle),
        "user": {
            "id": str(user.get("rest_id") or ""),
            "screen_name": (user.get("core") or {}).get("screen_name"),
            "name": (user.get("core") or {}).get("name"),
            "followers": legacy.get("followers_count"),
            "statuses": legacy.get("statuses_count"),
            "protected": legacy.get("protected"),
        },
        "pages": len(page_rows),
        "page_rows": page_rows,
        "tweets": list(tweets.values()),
        "unique_tweets": len(tweets),
        "complete": False,
    }


def run(args: argparse.Namespace, client: XGuestClient | None = None) -> int:
    if args.mode not in ("timeline", "tweet"):
        raise ValueError("mode_timeline_or_tweet_required")
    if args.mode == "timeline" and not 1 <= args.pages <= 100:
        raise ValueError("pages_1_100_required")
    if args.mode == "timeline" and not 1 <= args.count <= 100:
        raise ValueError("count_1_100_required")
    output = Path(args.output_dir).resolve()
    marker = output / "x-guest-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    output.mkdir(parents=True, exist_ok=True)
    client = client or XGuestClient(proxy=args.proxy, timeout=args.timeout)
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "mode": args.mode,
        "proxy_requested": bool(args.proxy),
        "cookies_read": False,
        "credentials_persisted": False,
        "complete": False,
    }
    if args.mode == "tweet":
        post_id = str(getattr(args, "post_id", "") or "").strip()
        if not post_id.isdigit() or not 1 <= len(post_id) <= 25:
            raise ValueError("post_id_digits_required")
        result.update(read_tweet(client, post_id))
        result["status"] = "ok" if result["tweet"]["text"] else "failed"
        result["tool"] = {
            "name": "x_anonymous_guest_graphql",
            "read_only": True,
            "guest_refreshes": getattr(client, "guest_refreshes", 0),
            "tweet_result_hash_used": getattr(client, "tweet_result_hash_used", None),
        }
        result["limitations"] = [
            "The guest token and public web bearer exist only in memory and are never persisted.",
            "TweetResultByRestId reads one public post; TweetDetail, SearchTimeline, the following feed and protected posts remain login-walled.",
            "This is a single-object observation and is never marked complete.",
            "No login, user cookie, browser profile, paid key, CAPTCHA solving or identity rotation is performed.",
        ]
        summary = {key: result[key] for key in ("schema", "status", "mode", "post_id")}
        summary["tweet_id"] = result["tweet"]["id"]
    else:
        handle = clean_handle(args.handle)
        result.update(crawl_timeline(client, handle, args.pages, args.count))
        result["status"] = "ok" if result["unique_tweets"] > 0 else "failed"
        result["tool"] = {
            "name": "x_anonymous_guest_graphql",
            "read_only": True,
            "guest_refreshes": getattr(client, "guest_refreshes", 0),
            "user_hash_used": getattr(client, "user_hash_used", None),
            "tweets_hash_used": getattr(client, "tweets_hash_used", None),
        }
        result["limitations"] = [
            "The guest token and public web bearer exist only in memory and are never persisted.",
            "X SearchTimeline, TweetDetail and the following feed remain login-walled; this adapter reads public profile timelines only.",
            "The timeline cursor window is bounded and platform counts are hints, never proof of completeness.",
            "No login, user cookie, browser profile, paid key, CAPTCHA solving or identity rotation is performed.",
        ]
        summary = {key: result[key] for key in ("schema", "status", "mode", "handle", "pages", "unique_tweets", "user")}
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("timeline", "tweet"), default="timeline")
    parser.add_argument("--handle", default=None, help="public X handle for timeline mode")
    parser.add_argument("--post-id", default=None, help="numeric public post id for tweet mode")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--pages", type=int, default=20)
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    try:
        return run(args)
    except (ValueError, XGuestError) as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
