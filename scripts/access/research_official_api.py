"""Official-API comment/post collectors that use the USER'S OWN keys (v2.0.0).

Routes (access_mode="official_api"; never counted as anonymous coverage):
  * YouTube Data API v3   commentThreads.list + comments.list(parentId)  [YOUTUBE_API_KEY]
  * Reddit Data API OAuth  /comments/<id> + /api/morechildren            [REDDIT_CLIENT_ID,
                           REDDIT_CLIENT_SECRET, REDDIT_USER_AGENT (+REDDIT_USERNAME/PASSWORD)]
  * X API v2 (pay-per-use) /2/tweets, /2/tweets/search/recent, /2/users   [X_BEARER_TOKEN]

Rules: stdlib only; plan-only unless --send; keys read from the environment only and
never printed or persisted (presence is logged, values are redacted from every file);
paid X calls require --max-usd and stop before the budget would be exceeded; 429 is
honoured with at most one bounded Retry-After wait; no identity/key rotation.
Outputs: D/comments.jsonl, D/raw/*.json (+ D/raw/manifest.json with sha256),
D/receipt.json and one JSON summary line on stdout.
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
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

SCHEMA = "research-official-api-v2.0"
ACCESS_MODE = "official_api"
OPENER = urllib.request.build_opener()  # tests monkeypatch this object
SLEEP: Callable[[float], None] = time.sleep
MAX_RETRY_WAIT = 60.0

YT_BASE = "https://www.googleapis.com/youtube/v3"
REDDIT_TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
REDDIT_OAUTH = "https://oauth.reddit.com"
X_BASE = "https://api.x.com"

# X pay-per-use list prices (USD, 2026 developer console); override with flags.
X_PRICE_POST_READ = 0.005
X_PRICE_USER_READ = 0.010
X_TWEET_FIELDS = ("id,text,author_id,conversation_id,created_at,in_reply_to_user_id,"
                  "referenced_tweets,public_metrics,lang")
X_USER_FIELDS = "id,name,username,protected,public_metrics,created_at"

ENV = {
    "youtube": {"required": ["YOUTUBE_API_KEY"], "optional": []},
    "reddit": {"required": ["REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "REDDIT_USER_AGENT"],
               "optional": ["REDDIT_USERNAME", "REDDIT_PASSWORD"]},
    "x": {"required": ["X_BEARER_TOKEN"], "optional": []},
}

BOUNDARIES = {
    "youtube": [
        "commentThreads.list/comments.list only return publicly visible comments; held-for-review, "
        "spam-filtered and deleted comments are counted by statistics.commentCount but never "
        "returned, so exact equality with commentCount is not expected.",
        "Default project quota is 10,000 units/day; each list call costs 1 unit.",
    ],
    "reddit": [
        "Reddit stopped accepting new public Data API applications on 2026-10-31 and announced a "
        "2027 phase-out: only already-issued user keys work. Without keys fall back to "
        "research_authorized_browser.py (user's own authorized session) or the Arctic Shift archive.",
        "Free OAuth tier: 100 queries/minute per client id; a descriptive User-Agent is mandatory.",
        "Removed/deleted comments without children are omitted by morechildren.",
    ],
    "x": [
        "search/recent only covers the last 7 days; full-archive search (/2/tweets/search/all) "
        "needs a higher access level and is not used here.",
        "Replies from protected accounts are not returned to app-only bearer tokens.",
        "users/:id/tweets returns at most the 3,200 most recent posts.",
        "Pay-per-use billing: ~$0.005 per post read, ~$0.010 per user read (list price); "
        "the X developer console is authoritative.",
    ],
}


# --------------------------------------------------------------------------- utils
def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def env_presence(platform: str) -> dict[str, bool]:
    names = ENV[platform]["required"] + ENV[platform]["optional"]
    return {name: bool((os.environ.get(name) or "").strip()) for name in names}


def missing_env(platform: str) -> list[str]:
    pres = env_presence(platform)
    return [name for name in ENV[platform]["required"] if not pres[name]]


class StopRun(Exception):
    def __init__(self, reason: str, detail: str = ""):
        super().__init__(reason)
        self.reason = reason
        self.detail = detail


class Session:
    """HTTP session with redaction, raw receipts, request counting and 429 handling."""

    def __init__(self, out_dir: Path, secrets: list[str], timeout: float = 30.0,
                 min_interval: float = 0.0, max_requests: int = 5000):
        self.out_dir = out_dir
        self.raw_dir = out_dir / "raw"
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.secrets = [s for s in secrets if s]
        self.timeout = timeout
        self.min_interval = min_interval
        self.max_requests = max_requests
        self.requests = 0
        self.manifest: list[dict[str, Any]] = []
        self._last = 0.0
        self.retry_waits = 0

    def add_secret(self, value: str | None) -> None:
        if value:
            self.secrets.append(value)

    def redact(self, text: str) -> str:
        for secret in sorted(self.secrets, key=len, reverse=True):
            text = text.replace(secret, "<redacted>")
            quoted = urllib.parse.quote(secret, safe="")
            if quoted != secret:
                text = text.replace(quoted, "<redacted>")
        return re.sub(r"(?i)([?&](?:key|access_token|token)=)[^&\s\"]+", r"\1<redacted>", text)

    def _throttle(self) -> None:
        if self.min_interval > 0 and self._last:
            gap = time.monotonic() - self._last
            if gap < self.min_interval:
                SLEEP(self.min_interval - gap)
        self._last = time.monotonic()

    def request(self, method: str, url: str, label: str, headers: dict[str, str] | None = None,
                data: bytes | None = None, save: bool = True) -> tuple[int, Any, dict[str, str]]:
        attempt = 0
        while True:
            if self.requests >= self.max_requests:
                raise StopRun("max_requests", f"request cap {self.max_requests} reached")
            self._throttle()
            self.requests += 1
            req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
            try:
                resp = OPENER.open(req, timeout=self.timeout)
                status = getattr(resp, "status", None) or resp.getcode()
                raw = resp.read()
                hdrs = {k.lower(): v for k, v in dict(resp.headers or {}).items()}
            except urllib.error.HTTPError as exc:
                status = exc.code
                raw = exc.read() if exc.fp is not None else b""
                hdrs = {k.lower(): v for k, v in dict(exc.headers or {}).items()}
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                self.manifest.append({"seq": self.requests, "label": label, "method": method,
                                      "url": self.redact(url), "status": "transport_error",
                                      "error": type(exc).__name__, "fetched_at": utc_now()})
                raise StopRun("transport_error", type(exc).__name__)
            if save:
                self._save(label, method, url, status, raw)
            if status == 429 and attempt == 0:
                attempt += 1
                wait = _retry_after(hdrs)
                self.retry_waits += 1
                SLEEP(wait)
                continue
            if status == 429:
                raise StopRun("rate_limited", "429 after one bounded Retry-After wait")
            try:
                payload = json.loads(raw.decode("utf-8")) if raw else None
            except (UnicodeDecodeError, json.JSONDecodeError):
                payload = None
            return status, payload, hdrs

    def _save(self, label: str, method: str, url: str, status: int, raw: bytes) -> None:
        text = raw.decode("utf-8", errors="replace")
        red = self.redact(text)
        body = red.encode("utf-8") if red != text else raw
        name = f"{self.requests:04d}-{re.sub(r'[^A-Za-z0-9_.-]+', '_', label)[:60]}.json"
        (self.raw_dir / name).write_bytes(body)
        self.manifest.append({"seq": self.requests, "file": f"raw/{name}", "label": label,
                              "method": method, "url": self.redact(url), "status": status,
                              "bytes": len(body), "sha256": sha256_bytes(body),
                              "redacted": red != text, "fetched_at": utc_now()})

    def write_manifest(self) -> None:
        (self.raw_dir / "manifest.json").write_text(
            self.redact(json.dumps(self.manifest, ensure_ascii=False, indent=2)) + "\n",
            encoding="utf-8")


def _retry_after(hdrs: dict[str, str]) -> float:
    value = hdrs.get("retry-after") or hdrs.get("x-ratelimit-reset") or ""
    try:
        wait = float(value)
    except ValueError:
        wait = 5.0
    if wait > 1e9:  # epoch reset (X uses x-rate-limit-reset epoch seconds)
        wait = wait - time.time()
    return max(1.0, min(MAX_RETRY_WAIT, wait))


def url_with(base: str, params: dict[str, Any]) -> str:
    clean = {k: v for k, v in params.items() if v is not None and v != ""}
    return base + ("?" + urllib.parse.urlencode(clean) if clean else "")


def record(platform: str, *, id: str, parent_id: str | None, root_id: str | None,
           author: str | None, author_id: str | None, text: str | None,
           created_at: str | None, like_count: Any, reply_count: Any, source: str) -> dict[str, Any]:
    return {"id": id, "parent_id": parent_id, "root_id": root_id, "platform": platform,
            "author": author, "author_id": author_id, "text": text, "created_at": created_at,
            "like_count": like_count, "reply_count": reply_count, "source": source,
            "access_mode": ACCESS_MODE}


def finish(out: Path, session: Session | None, platform: str, items: dict[str, dict[str, Any]],
           summary: dict[str, Any], extra: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    rows = list(items.values())
    roots = sum(1 for r in rows if not r.get("parent_id"))
    summary.update({"roots": roots, "replies": len(rows) - roots, "unique_items": len(rows)})
    redact = session.redact if session else (lambda s: s)
    with (out / "comments.jsonl").open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(redact(json.dumps(row, ensure_ascii=False)) + "\n")
    if session:
        session.write_manifest()
    receipt = {
        "schema": SCHEMA, "platform": platform, "access_mode": ACCESS_MODE,
        "anonymous_coverage": False, "command": args.cmd,
        "args": {k: v for k, v in vars(args).items() if k not in ("func",)},
        "env_presence": env_presence(platform), "finished_at": utc_now(),
        "summary": summary, "boundaries": BOUNDARIES[platform],
        "raw_manifest": "raw/manifest.json", "requests": session.manifest if session else [],
        "key_values_persisted": False, **extra,
    }
    (out / "receipt.json").write_text(redact(json.dumps(receipt, ensure_ascii=False, indent=2)) + "\n",
                                      encoding="utf-8")
    return summary


def base_summary(platform: str, sent: bool) -> dict[str, Any]:
    return {"ok": True, "platform": platform, "access_mode": ACCESS_MODE, "sent": sent,
            "requests": 0, "est_cost_usd": 0.0, "roots": 0, "replies": 0, "unique_items": 0,
            "hint_total": None, "complete": False, "complete_basis": "", "stop_reason": ""}


# --------------------------------------------------------------------------- targets
def youtube_video_id(value: str) -> str:
    value = value.strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", value):
        return value
    parsed = urllib.parse.urlparse(value)
    qs = urllib.parse.parse_qs(parsed.query)
    if qs.get("v"):
        return qs["v"][0]
    m = re.search(r"(?:youtu\.be/|/shorts/|/embed/|/live/|/v/)([A-Za-z0-9_-]{11})", value)
    if m:
        return m.group(1)
    raise SystemExit(f"cannot parse YouTube video id from {value!r}")


def reddit_post_id(value: str) -> str:
    value = value.strip()
    m = re.search(r"/comments/([a-z0-9]+)", value, re.I) or re.search(r"redd\.it/([a-z0-9]+)", value, re.I)
    if m:
        return m.group(1).lower()
    value = value.removeprefix("t3_")
    if re.fullmatch(r"[a-z0-9]{4,12}", value, re.I):
        return value.lower()
    raise SystemExit(f"cannot parse Reddit post id from {value!r}")


def x_tweet_id(value: str) -> str:
    m = re.search(r"/status(?:es)?/(\d+)", value)
    if m:
        return m.group(1)
    if re.fullmatch(r"\d{1,25}", value.strip()):
        return value.strip()
    raise SystemExit(f"cannot parse X post id from {value!r}")


# --------------------------------------------------------------------------- plan
def build_plan(platform: str, target: str, expected_items: int | None = None,
               command: str | None = None, max_usd: float | None = None) -> dict[str, Any]:
    pres = env_presence(platform)
    miss = missing_env(platform)
    plan: dict[str, Any] = {"schema": SCHEMA, "planned_at": utc_now(), "platform": platform,
                            "access_mode": ACCESS_MODE, "sent": False, "network": False,
                            "target": target, "env_required": ENV[platform]["required"],
                            "env_optional": ENV[platform]["optional"], "env_presence": pres,
                            "ready": not miss, "missing_env": miss,
                            "boundaries": BOUNDARIES[platform]}
    n = expected_items
    if platform == "youtube":
        vid = youtube_video_id(target) if target else None
        plan.update(target_id=vid, endpoints=[
            f"GET {YT_BASE}/videos?part=statistics,snippet&id=<id>&key=$YOUTUBE_API_KEY",
            f"GET {YT_BASE}/commentThreads?part=snippet,replies&videoId=<id>&maxResults=100&order=time&pageToken=...",
            f"GET {YT_BASE}/comments?part=snippet&parentId=<thread>&maxResults=100&pageToken=... "
            "(only for threads whose totalReplyCount > inline replies)"])
        if n:
            low = 1 + math.ceil(n / 100)
            plan["estimate"] = {"requests_min": low, "requests_max_rough": low + math.ceil(n / 10),
                                "quota_units_per_request": 1, "daily_quota_default": 10000,
                                "est_cost_usd": 0.0}
        else:
            plan["estimate"] = {"formula": "1 + ceil(threads/100) + sum(ceil(replies_t/100)) for threads "
                                "with hidden replies; 1 quota unit each", "est_cost_usd": 0.0}
    elif platform == "reddit":
        pid = reddit_post_id(target) if target else None
        grant = "password" if pres.get("REDDIT_USERNAME") and pres.get("REDDIT_PASSWORD") else "client_credentials"
        plan.update(target_id=pid, oauth_grant=grant, endpoints=[
            f"POST {REDDIT_TOKEN_URL} (grant_type={grant}, HTTP Basic client_id:secret)",
            f"GET {REDDIT_OAUTH}/comments/<id>?limit=500&depth=10&raw_json=1&showmore=true",
            f"GET {REDDIT_OAUTH}/api/morechildren?api_type=json&link_id=t3_<id>&children=<<=20 ids>",
            f"GET {REDDIT_OAUTH}/comments/<id>?comment=<parent>&depth=10 (continue-this-thread stubs)"],
            note="New Reddit API apps are no longer approved (since 2026-10-31); existing user keys only.")
        plan["estimate"] = ({"requests_rough": 2 + math.ceil(max(0, n - 200) / 20), "qpm_limit": 100,
                             "est_minutes_at_100qpm": round((2 + math.ceil(max(0, n - 200) / 20)) / 100, 2),
                             "est_cost_usd": 0.0} if n else
                            {"formula": "1 token + 1 tree + ceil(hidden_ids/20) morechildren + continue stubs",
                             "est_cost_usd": 0.0})
    else:
        cmd = command or "x-conversation"
        plan.update(command=cmd, endpoints={
            "x-conversation": [f"GET {X_BASE}/2/tweets/<id>?tweet.fields=...&expansions=author_id",
                               f"GET {X_BASE}/2/tweets/search/recent?query=conversation_id:<cid>&max_results=100&next_token=..."],
            "x-search": [f"GET {X_BASE}/2/tweets/search/recent?query=<q>&max_results=100&next_token=..."],
            "x-user-timeline": [f"GET {X_BASE}/2/users/by/username/<u>",
                                f"GET {X_BASE}/2/users/<id>/tweets?max_results=100&pagination_token=..."],
        }.get(cmd, []), prices_usd={"post_read": X_PRICE_POST_READ, "user_read": X_PRICE_USER_READ},
            requires_max_usd=True)
        if cmd == "x-conversation" and target:
            try:
                plan["target_id"] = x_tweet_id(target)
            except SystemExit:
                plan["target_id"] = None
                plan["target_note"] = "not a post URL/id; use --x-command x-search or x-user-timeline"
        if n:
            cost = n * (X_PRICE_POST_READ + X_PRICE_USER_READ)
            plan["estimate"] = {"requests": 1 + math.ceil(n / 100), "posts": n,
                                "est_cost_usd_worst_case": round(cost, 4),
                                "est_cost_usd_posts_only": round(n * X_PRICE_POST_READ, 4)}
        else:
            plan["estimate"] = {"formula": "posts*$0.005 + expanded users*$0.010; pass --expected-items N"}
        if max_usd is not None:
            plan["max_usd"] = max_usd
    return plan


# --------------------------------------------------------------------------- YouTube
def run_youtube(args: argparse.Namespace, out: Path) -> tuple[dict[str, Any], Session, dict, dict]:
    key = os.environ["YOUTUBE_API_KEY"].strip()
    s = Session(out, [key], timeout=args.timeout, max_requests=args.max_requests)
    vid = youtube_video_id(args.video)
    summary = base_summary("youtube", True)
    items: dict[str, dict[str, Any]] = {}
    extra: dict[str, Any] = {"video_id": vid}
    threads_exhausted = False
    reply_open: list[str] = []
    mismatch: list[dict[str, Any]] = []
    try:
        st, data, _ = s.request("GET", url_with(f"{YT_BASE}/videos", {"part": "statistics,snippet", "id": vid,
                                                                     "key": key}), "videos")
        _yt_check(st, data)
        vitems = (data or {}).get("items") or []
        if not vitems:
            raise StopRun("video_not_found")
        stats = vitems[0].get("statistics") or {}
        if stats.get("commentCount") is not None:
            summary["hint_total"] = int(stats["commentCount"])
        token, pages = None, 0
        while True:
            if args.max_pages and pages >= args.max_pages:
                raise StopRun("max_pages", f"thread pages capped at {args.max_pages}")
            st, data, _ = s.request("GET", url_with(f"{YT_BASE}/commentThreads", {
                "part": "snippet,replies", "videoId": vid, "maxResults": 100, "order": args.order,
                "textFormat": "plainText", "pageToken": token, "key": key}), f"commentThreads-p{pages + 1}")
            _yt_check(st, data)
            pages += 1
            for th in (data or {}).get("items") or []:
                tid = th.get("id")
                sn = th.get("snippet") or {}
                top = sn.get("topLevelComment") or {}
                total = int(sn.get("totalReplyCount") or 0)
                items[top.get("id") or tid] = _yt_row(top, None, top.get("id") or tid, total,
                                                      "youtube.commentThreads.list")
                inline = (th.get("replies") or {}).get("comments") or []
                for rep in inline:
                    items[rep["id"]] = _yt_row(rep, tid, tid, None, "youtube.commentThreads.list.inline")
                if total > len(inline):
                    reply_open.append(tid)
                    got = _yt_replies(s, key, tid, items)
                    reply_open.remove(tid)
                    if got < total:
                        mismatch.append({"thread": tid, "totalReplyCount": total, "enumerated": got})
            token = (data or {}).get("nextPageToken")
            if not token:
                threads_exhausted = True
                break
        summary["complete"] = threads_exhausted and not reply_open
        summary["complete_basis"] = ("commentThreads pages exhausted and comments.list(parentId) paged to end "
                                     "for every thread with hidden replies")
        summary["stop_reason"] = "exhausted"
    except StopRun as stop:
        summary["stop_reason"] = stop.reason
        summary["complete_basis"] = f"stopped: {stop.reason} {stop.detail}".strip()
        if stop.reason in ("http_error", "api_error"):
            summary["ok"] = False
    summary["requests"] = s.requests
    extra.update(quota_units_used=s.requests, reply_count_mismatch_threads=mismatch,
                 unfinished_reply_threads=reply_open)
    return summary, s, items, extra


def _yt_check(status: int, data: Any) -> None:
    if status == 200:
        return
    reason = ""
    try:
        reason = data["error"]["errors"][0]["reason"]
    except (KeyError, IndexError, TypeError):
        pass
    if reason in ("commentsDisabled",):
        raise StopRun("comments_disabled")
    if reason in ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded"):
        raise StopRun("quota_exceeded", reason)
    raise StopRun("api_error", f"HTTP {status} {reason}".strip())


def _yt_row(c: dict[str, Any], parent: str | None, root: str, reply_count: Any, source: str) -> dict[str, Any]:
    sn = c.get("snippet") or {}
    return record("youtube", id=c.get("id"), parent_id=parent,
                  root_id=root, author=sn.get("authorDisplayName"),
                  author_id=(sn.get("authorChannelId") or {}).get("value"),
                  text=sn.get("textOriginal") or sn.get("textDisplay"), created_at=sn.get("publishedAt"),
                  like_count=sn.get("likeCount"), reply_count=reply_count, source=source)


def _yt_replies(s: Session, key: str, tid: str, items: dict[str, dict[str, Any]]) -> int:
    token, seen, page = None, set(), 0
    for rid, row in items.items():
        if row.get("parent_id") == tid:
            seen.add(rid)
    while True:
        page += 1
        st, data, _ = s.request("GET", url_with(f"{YT_BASE}/comments", {
            "part": "snippet", "parentId": tid, "maxResults": 100, "textFormat": "plainText",
            "pageToken": token, "key": key}), f"comments-{tid[:20]}-p{page}")
        _yt_check(st, data)
        for rep in (data or {}).get("items") or []:
            items[rep["id"]] = _yt_row(rep, tid, tid, None, "youtube.comments.list")
            seen.add(rep["id"])
        token = (data or {}).get("nextPageToken")
        if not token:
            return len(seen)


# --------------------------------------------------------------------------- Reddit
def run_reddit(args: argparse.Namespace, out: Path) -> tuple[dict[str, Any], Session, dict, dict]:
    cid = os.environ["REDDIT_CLIENT_ID"].strip()
    secret = os.environ["REDDIT_CLIENT_SECRET"].strip()
    ua = os.environ["REDDIT_USER_AGENT"].strip()
    user = (os.environ.get("REDDIT_USERNAME") or "").strip()
    pwd = (os.environ.get("REDDIT_PASSWORD") or "").strip()
    s = Session(out, [cid, secret, pwd], timeout=args.timeout, min_interval=0.6,
                max_requests=args.max_requests)
    pid = reddit_post_id(args.url)
    summary = base_summary("reddit", True)
    items: dict[str, dict[str, Any]] = {}
    parents: dict[str, str | None] = {}
    extra: dict[str, Any] = {"post_id": pid}
    pending_more: list[dict[str, Any]] = []   # {"ids": [...], "parent": "t1_x"}
    pending_continue: list[str] = []          # comment short ids
    requested: set[str] = set()
    continued: set[str] = set()
    try:
        grant = {"grant_type": "password", "username": user, "password": pwd} if user and pwd else \
            {"grant_type": "client_credentials"}
        extra["oauth_grant"] = grant["grant_type"]
        basic = base64.b64encode(f"{cid}:{secret}".encode()).decode()
        s.add_secret(basic)
        st, tok, _ = s.request("POST", REDDIT_TOKEN_URL, "access_token",
                               headers={"Authorization": "Basic " + basic, "User-Agent": ua,
                                        "Content-Type": "application/x-www-form-urlencoded"},
                               data=urllib.parse.urlencode(grant).encode(), save=False)
        if st != 200 or not isinstance(tok, dict) or not tok.get("access_token"):
            raise StopRun("oauth_failed", f"HTTP {st}")
        token = tok["access_token"]
        s.add_secret(token)
        s.manifest.append({"seq": s.requests, "label": "access_token", "method": "POST",
                           "url": REDDIT_TOKEN_URL, "status": st, "saved": False,
                           "note": "token response not persisted", "scope": tok.get("scope"),
                           "expires_in": tok.get("expires_in")})
        hdr = {"Authorization": "bearer " + token, "User-Agent": ua}

        def get(url: str, label: str) -> Any:
            st2, data2, h = s.request("GET", url, label, headers=hdr)
            _reddit_ratelimit(h)
            if st2 != 200:
                raise StopRun("api_error", f"HTTP {st2} {label}")
            return data2

        def walk(thing: dict[str, Any], src: str) -> None:
            kind, d = thing.get("kind"), thing.get("data") or {}
            if kind == "t1":
                cid_ = d.get("id")
                par = d.get("parent_id") or ""
                parents[cid_] = par[3:] if par.startswith("t1_") else None
                items[cid_] = record("reddit", id=cid_, parent_id=parents[cid_], root_id=None,
                                     author=d.get("author"), author_id=d.get("author_fullname"),
                                     text=d.get("body"), created_at=_epoch(d.get("created_utc")),
                                     like_count=d.get("score"), reply_count=None, source=src)
                rep = d.get("replies")
                if isinstance(rep, dict):
                    for child in (rep.get("data") or {}).get("children") or []:
                        walk(child, src)
            elif kind == "more":
                ids = [i for i in d.get("children") or [] if i not in items]
                if ids:
                    pending_more.append({"ids": ids, "parent": d.get("parent_id")})
                elif d.get("id") == "_" or (not d.get("children") and d.get("parent_id")):
                    par = (d.get("parent_id") or "")
                    if par.startswith("t1_"):
                        pending_continue.append(par[3:])

        tree = get(url_with(f"{REDDIT_OAUTH}/comments/{pid}", {"limit": 500, "depth": args.depth,
                                                               "sort": args.sort, "raw_json": 1,
                                                               "showmore": "true"}), "comments-tree")
        if not isinstance(tree, list) or len(tree) < 2:
            raise StopRun("unexpected_shape", "comments listing")
        post = ((tree[0].get("data") or {}).get("children") or [{}])[0].get("data") or {}
        if post.get("num_comments") is not None:
            summary["hint_total"] = int(post["num_comments"])
        for child in (tree[1].get("data") or {}).get("children") or []:
            walk(child, "reddit.oauth.comments")
        mc_calls = cont_calls = 0
        while pending_more or pending_continue:
            if pending_more:
                ids: list[str] = []
                while pending_more and len(ids) < args.chunk:
                    stub = pending_more[0]
                    take = [i for i in stub["ids"] if i not in items and i not in requested]
                    room = args.chunk - len(ids)
                    ids.extend(take[:room])
                    stub["ids"] = take[room:]
                    if not stub["ids"]:
                        pending_more.pop(0)
                if not ids:
                    continue
                requested.update(ids)
                mc_calls += 1
                data = get(url_with(f"{REDDIT_OAUTH}/api/morechildren", {
                    "api_type": "json", "link_id": f"t3_{pid}", "children": ",".join(ids),
                    "limit_children": "false", "sort": args.sort, "raw_json": 1}), f"morechildren-{mc_calls}")
                things = (((data or {}).get("json") or {}).get("data") or {}).get("things") or []
                for th in things:
                    walk(th, "reddit.oauth.morechildren")
            else:
                cid_ = pending_continue.pop(0)
                if cid_ in continued:
                    continue
                continued.add(cid_)
                cont_calls += 1
                data = get(url_with(f"{REDDIT_OAUTH}/comments/{pid}", {
                    "comment": cid_, "depth": args.depth, "limit": 500, "sort": args.sort,
                    "raw_json": 1}), f"continue-{cid_}")
                if isinstance(data, list) and len(data) > 1:
                    for child in (data[1].get("data") or {}).get("children") or []:
                        walk(child, "reddit.oauth.continue_thread")
        not_returned = sorted(i for i in requested if i not in items and i not in parents)
        extra.update(morechildren_calls=mc_calls, continue_calls=cont_calls,
                     requested_not_returned=not_returned)
        summary["stop_reason"] = "exhausted"
        summary["complete"] = not pending_more and not pending_continue and not not_returned
        summary["complete_basis"] = ("no unresolved more/continue-thread stubs remain"
                                     + ("" if not not_returned else
                                        f"; but {len(not_returned)} requested ids were not returned "
                                        "(deleted/removed) so coverage is not proven"))
    except StopRun as stop:
        summary["stop_reason"] = stop.reason
        summary["complete_basis"] = f"stopped: {stop.reason} {stop.detail}".strip()
        if stop.reason in ("oauth_failed", "api_error"):
            summary["ok"] = False
    # root ids and direct reply counts
    child_counts: dict[str, int] = {}
    for cid_, row in items.items():
        if row["parent_id"]:
            child_counts[row["parent_id"]] = child_counts.get(row["parent_id"], 0) + 1
    for cid_, row in items.items():
        cur, hops = cid_, 0
        while parents.get(cur) and hops < 1000:
            cur, hops = parents[cur], hops + 1
        row["root_id"] = cur
        row["reply_count"] = child_counts.get(cid_, 0)
    extra["unresolved_more_ids"] = sum(len(x["ids"]) for x in pending_more)
    extra["unresolved_continue_stubs"] = len(pending_continue)
    summary["requests"] = s.requests
    return summary, s, items, extra


def _epoch(value: Any) -> str | None:
    try:
        return datetime.datetime.fromtimestamp(float(value), datetime.timezone.utc).isoformat()
    except (TypeError, ValueError):
        return None


def _reddit_ratelimit(h: dict[str, str]) -> None:
    try:
        remaining = float(h.get("x-ratelimit-remaining", "10"))
        reset = float(h.get("x-ratelimit-reset", "0"))
    except ValueError:
        return
    if remaining < 1 and reset > 0:
        SLEEP(min(MAX_RETRY_WAIT, reset))


# --------------------------------------------------------------------------- X
class XBudget:
    def __init__(self, max_usd: float, post_price: float, user_price: float):
        self.max_usd = max_usd
        self.post = post_price
        self.user = user_price
        self.spent = 0.0

    def page_size(self, minimum: int, maximum: int, with_users: bool = True) -> int:
        unit = self.post + (self.user if with_users else 0)
        n = int(math.floor((self.max_usd - self.spent) / unit + 1e-9)) if unit > 0 else maximum
        n = min(maximum, n)
        if n < minimum:
            raise StopRun("budget_exhausted", f"remaining ${self.max_usd - self.spent:.4f} < "
                                              f"one page of {minimum} posts")
        return n

    def charge(self, payload: Any) -> None:
        if not isinstance(payload, dict):
            return
        data = payload.get("data")
        posts = len(data) if isinstance(data, list) else (1 if isinstance(data, dict) else 0)
        inc = payload.get("includes") or {}
        posts += len(inc.get("tweets") or [])
        self.spent += posts * self.post + len(inc.get("users") or []) * self.user


def _x_get(s: Session, token: str, url: str, label: str) -> Any:
    st, data, _ = s.request("GET", url, label, headers={"Authorization": "Bearer " + token,
                                                         "User-Agent": "deep-research-loop/2.0"})
    if st in (401, 403):
        raise StopRun("unauthorized_or_forbidden", f"HTTP {st} {label}")
    if st == 402:
        raise StopRun("payment_required", label)
    if st != 200:
        raise StopRun("api_error", f"HTTP {st} {label}")
    return data


def _x_rows(payload: dict[str, Any], items: dict[str, dict[str, Any]], root_id: str | None,
            src: str) -> int:
    users = {u.get("id"): u for u in ((payload.get("includes") or {}).get("users") or [])}
    data = payload.get("data")
    rows = data if isinstance(data, list) else ([data] if isinstance(data, dict) else [])
    new = 0
    for t in rows:
        parent = None
        for ref in t.get("referenced_tweets") or []:
            if ref.get("type") == "replied_to":
                parent = ref.get("id")
        pm = t.get("public_metrics") or {}
        rid = root_id if root_id is not None else (t.get("conversation_id") or t.get("id"))
        if t.get("id") == rid:
            parent = None
        if t.get("id") not in items:
            new += 1
        items[t["id"]] = record("x", id=t["id"], parent_id=parent, root_id=rid,
                                author=(users.get(t.get("author_id")) or {}).get("username"),
                                author_id=t.get("author_id"), text=t.get("text"),
                                created_at=t.get("created_at"), like_count=pm.get("like_count"),
                                reply_count=pm.get("reply_count"), source=src)
    return new


def run_x(args: argparse.Namespace, out: Path) -> tuple[dict[str, Any], Session, dict, dict]:
    token = os.environ["X_BEARER_TOKEN"].strip()
    s = Session(out, [token], timeout=args.timeout, max_requests=args.max_requests)
    b = XBudget(args.max_usd, args.price_post, args.price_user)
    summary = base_summary("x", True)
    items: dict[str, dict[str, Any]] = {}
    extra: dict[str, Any] = {"max_usd": args.max_usd, "prices_usd": {"post_read": b.post, "user_read": b.user}}
    exhausted = False
    window_ok = True
    try:
        if args.cmd == "x-conversation":
            tid = x_tweet_id(args.tweet)
            b.page_size(1, 1)
            data = _x_get(s, token, url_with(f"{X_BASE}/2/tweets/{tid}", {
                "tweet.fields": X_TWEET_FIELDS, "expansions": "author_id", "user.fields": X_USER_FIELDS}),
                "tweet")
            b.charge(data)
            tw = (data or {}).get("data") or {}
            conv = tw.get("conversation_id") or tid
            extra["conversation_id"] = conv
            summary["hint_total"] = (tw.get("public_metrics") or {}).get("reply_count")
            created = _parse_iso(tw.get("created_at"))
            if created and (datetime.datetime.now(datetime.timezone.utc) - created).days >= 7:
                window_ok = False
                extra["boundary"] = "conversation older than 7 days: search/recent cannot see all replies"
            if conv != tid:
                extra["note"] = "target is itself a reply; collecting the whole conversation"
            _x_rows(data, items, conv, "x.v2.tweets")
            query, base_url, cursor_param = f"conversation_id:{conv}", f"{X_BASE}/2/tweets/search/recent", "next_token"
            minimum, src = 10, "x.v2.search.recent.conversation"
        elif args.cmd == "x-search":
            query, base_url, cursor_param = args.query, f"{X_BASE}/2/tweets/search/recent", "next_token"
            minimum, src, conv = 10, "x.v2.search.recent", None
        else:
            if b.max_usd - b.spent < b.user:
                raise StopRun("budget_exhausted", "cannot afford user lookup")
            data = _x_get(s, token, url_with(f"{X_BASE}/2/users/by/username/{args.username.lstrip('@')}", {
                "user.fields": X_USER_FIELDS}), "user")
            b.spent += b.user
            u = (data or {}).get("data") or {}
            if not u.get("id"):
                raise StopRun("user_not_found")
            if u.get("protected"):
                extra["boundary"] = "protected account: timeline requires the owner's authorization"
            summary["hint_total"] = (u.get("public_metrics") or {}).get("tweet_count")
            query, base_url, cursor_param = None, f"{X_BASE}/2/users/{u['id']}/tweets", "pagination_token"
            minimum, src, conv = 5, "x.v2.users.tweets", None
            extra["user_id"] = u["id"]
        cursor, pages = None, 0
        while True:
            if args.max_pages and pages >= args.max_pages:
                raise StopRun("max_pages", f"capped at {args.max_pages}")
            n = b.page_size(minimum, 100)
            params = {"max_results": n, "tweet.fields": X_TWEET_FIELDS, "expansions": "author_id",
                      "user.fields": X_USER_FIELDS, cursor_param: cursor}
            if query:
                params["query"] = query
            data = _x_get(s, token, url_with(base_url, params), f"{args.cmd}-p{pages + 1}")
            pages += 1
            b.charge(data)
            if b.spent > b.max_usd + 1e-9:
                extra["over_budget_by_usd"] = round(b.spent - b.max_usd, 6)
            _x_rows(data or {}, items, conv if args.cmd == "x-conversation" else None, src)
            cursor = ((data or {}).get("meta") or {}).get("next_token")
            if not cursor:
                exhausted = True
                break
        summary["stop_reason"] = "exhausted"
    except StopRun as stop:
        summary["stop_reason"] = stop.reason
        summary["complete_basis"] = f"stopped: {stop.reason} {stop.detail}".strip()
        if stop.reason in ("api_error", "unauthorized_or_forbidden", "payment_required"):
            summary["ok"] = False
    if exhausted:
        if args.cmd == "x-conversation":
            summary["complete"] = window_ok
            summary["complete_basis"] = ("search/recent conversation_id pages exhausted and root post is within "
                                         "the 7-day window" if window_ok else
                                         "pages exhausted but conversation is older than the 7-day recent-search window")
        elif args.cmd == "x-search":
            summary["complete"] = True
            summary["complete_basis"] = "query exhausted within the 7-day search/recent window only"
        else:
            hint = summary.get("hint_total")
            summary["complete"] = hint is not None and len(items) >= int(hint)
            summary["complete_basis"] = ("timeline pages exhausted and items >= tweet_count" if summary["complete"]
                                         else "timeline pages exhausted but endpoint caps at 3,200 recent posts "
                                              "or tweet_count gap remains")
    summary["requests"] = s.requests
    summary["est_cost_usd"] = round(b.spent, 6)
    return summary, s, items, extra


def _parse_iso(value: Any) -> datetime.datetime | None:
    if not value:
        return None
    try:
        return datetime.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


# --------------------------------------------------------------------------- CLI
def emit(obj: dict[str, Any]) -> None:
    print(json.dumps(obj, ensure_ascii=True))


def cmd_plan(args: argparse.Namespace) -> int:
    plan = build_plan(args.platform, args.target, args.expected_items, args.x_command, args.max_usd)
    if args.output_dir:
        out = Path(args.output_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / f"plan-{args.platform}.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n",
                                                        encoding="utf-8")
    emit(plan)
    return 0


def cmd_fetch(args: argparse.Namespace) -> int:
    platform = {"youtube-comments": "youtube", "reddit-thread": "reddit"}.get(args.cmd, "x")
    target = getattr(args, "video", None) or getattr(args, "url", None) or getattr(args, "tweet", None) \
        or getattr(args, "query", None) or getattr(args, "username", None) or ""
    if platform == "x" and (args.max_usd is None or args.max_usd <= 0):
        raise SystemExit("X API is pay-per-use: --max-usd <positive budget> is required")
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    plan = build_plan(platform, target if args.cmd != "x-search" and args.cmd != "x-user-timeline" else "",
                      getattr(args, "expected_items", None), args.cmd if platform == "x" else None,
                      getattr(args, "max_usd", None))
    plan["target"] = target
    (out / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not args.send:
        summary = base_summary(platform, False)
        summary.update(stop_reason="plan_only", complete_basis="no --send; no network call made",
                       ready=plan["ready"], missing_env=plan["missing_env"])
        emit(summary)
        return 0
    miss = missing_env(platform)
    if miss:
        summary = base_summary(platform, False)
        summary.update(ok=False, stop_reason="missing_env", missing_env=miss,
                       complete_basis="required environment variables absent; no request made")
        finish(out, None, platform, {}, summary, {}, args)
        emit(summary)
        return 2
    runner = {"youtube": run_youtube, "reddit": run_reddit, "x": run_x}[platform]
    summary, session, items, extra = runner(args, out)
    finish(out, session, platform, items, summary, extra, args)
    summary["output_dir"] = str(out)
    emit(summary)
    return 0 if summary["ok"] else 2


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p: argparse.ArgumentParser, out_required: bool = True) -> None:
        p.add_argument("--output-dir", required=out_required)
        p.add_argument("--send", action="store_true", help="actually make network calls")
        p.add_argument("--timeout", type=float, default=30.0)
        p.add_argument("--max-requests", type=int, default=5000)
        p.add_argument("--max-pages", type=int, default=0, help="0 = page to the end")
        p.add_argument("--expected-items", type=int, default=None, help="for plan estimates")
        p.set_defaults(func=cmd_fetch)

    p = sub.add_parser("plan", help="no-network plan: endpoints, env presence, estimates")
    p.add_argument("--platform", choices=["youtube", "reddit", "x"], required=True)
    p.add_argument("--target", default="")
    p.add_argument("--x-command", choices=["x-conversation", "x-search", "x-user-timeline"], default=None)
    p.add_argument("--expected-items", type=int, default=None)
    p.add_argument("--max-usd", type=float, default=None)
    p.add_argument("--output-dir", default=None)
    p.set_defaults(func=cmd_plan)

    p = sub.add_parser("youtube-comments")
    p.add_argument("--video", required=True)
    p.add_argument("--order", choices=["time", "relevance"], default="time")
    common(p)

    p = sub.add_parser("reddit-thread")
    p.add_argument("--url", required=True)
    p.add_argument("--sort", default="confidence",
                   choices=["confidence", "top", "new", "controversial", "old", "qa"])
    p.add_argument("--depth", type=int, default=10)
    p.add_argument("--chunk", type=int, default=20, help="morechildren ids per call")
    common(p)

    for name, arg in (("x-conversation", "--tweet"), ("x-search", "--query"), ("x-user-timeline", "--username")):
        p = sub.add_parser(name)
        p.add_argument(arg, required=True)
        p.add_argument("--max-usd", type=float, default=None, help="REQUIRED spending cap in USD")
        p.add_argument("--price-post", type=float, default=X_PRICE_POST_READ)
        p.add_argument("--price-user", type=float, default=X_PRICE_USER_READ)
        common(p, out_required=name == "x-conversation")
        if name != "x-conversation":
            p.set_defaults(output_dir=None)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd in ("x-search", "x-user-timeline") and not args.output_dir:
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        args.output_dir = str(Path.cwd() / f"official-x-{args.cmd}-{stamp}")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
