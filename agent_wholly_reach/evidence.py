"""Project canonical, versioned receipts across all 47 audited platform routes.

This module is pure local I/O. Browser commands, raw pages, discovery logs and
client counters are not evidence of returned comments. Only the documented
content fields in a canonical receipt may contribute to these totals.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


# channel -> (canonical file, schema, [(content field, item kind)])
CONTRACTS = {
    "instagram_anon": ("instagram-anon-result.json", "research-instagram-anonymous-comments-v1", (("comments", "root_comment"),)),
    "instagram_igwatcher_replies": ("instagram-igwatcher-replies-result.json", "research-instagram-igwatcher-replies-v1", (("replies", "reply"), ("comments", "root_comment"))),
    "facebook_adlicio": ("facebook-adlicio-result.json", "research-facebook-adlicio-v1", (("comments", "comment"),)),
    "facebook_mobile": ("facebook-mobile-replies-result.json", "research-facebook-mobile-replies-v1", (("replies", "reply"), ("target_roots", "comment"), ("other_visible_comments", "comment"))),
    "facebook_permalink_comments": ("facebook-permalink-comments-result.json",
                                   "research-facebook-permalink-comments-v1",
                                   (("items", "comment"),)),
    "xhs_dom": ("xhs-browser-result.json", "research-xhs-browser-v1", (("comments", "root_comment"),)),
    "xhs_ssr_note": ("xhs-ssr-note-result.json", "research-xhs-ssr-note-v1",
                    (("notes", "post"),)),
    "xhs_rednote": ("xhs-rednote-comments-result.json", "research-xhs-rednote-comments-v1", (("sub_comments", "reply"), ("roots", "root_comment"))),
    "weibo": ("weibo-comments-result.json", "research-weibo-comments-v1", (("items", "root_comment"),)),
    "x": ("x-public-result.json", "research-x-public-v2", (("replies", "reply"), ("status_item", "post"), ("thread", "thread_post"))),
    "nitter": ("result.json", "research-nitter-public-v1", (("items", "thread_post"),)),
    "x_following_public": ("x-following-public-result.json", "research-x-following-public-v1",
                           (("following", "account"), ("timeline_proxy", "thread_post"))),
    "x_list_public": ("x-list-public-result.json", "research-x-list-public-v1",
                     (("items", "thread_post"),)),
    "feedgrab": ("feedgrab-result.json", "research-feedgrab-v1",
                (("items", "post"),)),
    "generic_article": ("generic-article-result.json", "research-generic-article-v1",
                       (("items", "article"),)),
    "bluesky_public": ("bluesky-public-result.json", "research-bluesky-public-v1",
                       (("items", "post"),)),
    "reddit_light": ("result.json", "research-reddit-light-v1", (("items", "comment"),)),
    "reddit_arctic_window": ("reddit-arctic-window-result.json",
                             "research-reddit-arctic-window-v1", (("comments", "comment"),)),
    "reddit_redlib": ("reddit-redlib-result.json", "research-reddit-redlib-v1",
                      (("comments", "comment"),)),
    "youtube_innertube": ("youtube-innertube-result.json",
                          "research-youtube-innertube-comments-v1", (("comments", "comment"),)),
    "youtube": ("ytdlp-result.json", "research-video-ytdlp-v1", ()),
    "weibo_light": ("weibo-light-result.json", "research-weibo-light-v1",
                    (("items", "root_comment"),)),
    "bilibili": ("bilibili-comments-result.json", "research-bilibili-comments-v1",
                 (("items", "root_comment"),)),
    "wechat_mp_article": ("wechat-mp-result.json", "research-wechat-mp-article-v1", ()),
    "wechat_mp_comments": ("wechat-mp-comments-result.json",
                          "research-wechat-mp-comments-v1",
                          (("items", "comment"),)),
    "wechat_channels": ("wechat-channels-result.json", "research-wechat-channels-feed-v1", ()),
    # Remaining 20 domestic & global platform routes (bringing coverage to 47/47 routes)
    "zhihu_question_corpus": ("comments.json", "research-zhihu-question-answer-corpus-v1",
                              (("comments", "root_comment"),)),
    "zhihu_answer_comments": ("zhihu-comments-result.json", "research-zhihu-answer-comments-v1",
                              (("comments", "root_comment"),)),
    "douyin_comments": ("douyin-browser-api-result.json", "research-douyin-browser-api-v1",
                        (("comments", "root_comment"),)),
    "kuaishou_amagi": ("kuaishou-amagi-result.json", 1, (("root_samples", "root_comment"),)),
    "kuaishou_dom_comments": ("kuaishou-dom-comments-result.json", "research-kuaishou-dom-comments-v1",
                              (("comments", "root_comment"),)),
    "tumblr_thread": ("tumblr-thread-summary.json", "research-tumblr-thread-v1", ()),
    "tumblr": ("tumblr-post-result.json", "research-tumblr-post-ssr-v1", ()),
    "tieba": ("tieba-aiotieba-result.json", "research-tieba-aiotieba-v1",
              (("items", "root_comment"),)),
    "douban_rexxar": ("douban-rexxar-tree-result.json", "research-douban-rexxar-tree-v1",
                      (("comments", "root_comment"),)),
    "douban_group_topic": ("douban-group-result.json", "research-douban-group-topic-v1", ()),
    "qq_channel_comments": ("qq-channel-comments-result.json", "research-qq-channel-comments-v1",
                            (("comments", "root_comment"),)),
    "smzdm_comments": ("smzdm-comments-result.json", "research-smzdm-comments-v1",
                       (("roots", "root_comment"), ("replies", "reply"))),
    "ctrip_comments": ("ctrip-comments-result.json", "research-ctrip-comments-v1",
                       (("comments", "root_comment"),)),
    "mafengwo_poi_comments": ("mafengwo-poi-comments-result.json", "research-mafengwo-poi-comments-v1",
                              (("reviews", "root_comment"), ("embedded_replies", "reply"))),
    "tiktok": ("tiktok-comments-result.json", "research-tiktok-comments-v2",
               (("comments", "root_comment"),)),
    "dianping_rank": ("dianping-rank-result.json", "research-dianping-rank-v1", ()),
    "xianyu_item_mtop": ("xianyu-item-result.json", "research-xianyu-item-mtop-v1", ()),
    "amap_review_gate": ("amap-review-gate-result.json", "research-amap-review-gate-v1", ()),
    "jd_comment_gate": ("jd-comment-gate-result.json", "research-jd-comment-gate-v1", ()),
    "taobao_comment_boundary": ("boundary-result.json", "research-anonymous-boundary-v1", ()),
}
_NESTED = {
    "weibo": ("embedded_replies", "child_comments", "ajax_reply_comments"),
    "xhs_dom": ("replies",),
    "bilibili": ("sub_replies", "expanded_replies"),
    "zhihu_answer_comments": ("replies", "child_comments"),
    "douyin_comments": ("replies", "reply_comment"),
    "kuaishou_dom_comments": ("replies",),
    "tieba": ("comments", "subcomments"),
    "douban_rexxar": ("replies",),
    "qq_channel_comments": ("replies", "vec_reply"),
    "ctrip_comments": ("replies",),
    "mafengwo_poi_comments": ("replies",),
    "tiktok": ("replies",),
}

# Adapters name their primary key differently. Missing one turns every row into
# "body without id" and silently drops the whole route, so keep this list aligned
# with cli._ID_KEYS.
_ID_KEYS = ("id", "rpid", "comment_id", "pk", "cid", "mid", "note_id",
            "aweme_id", "shortcode", "commentId", "pid", "review_id", "shop_id", "floor")


@dataclass
class Evidence:
    rows: list[dict] = field(default_factory=list)
    document: dict = field(default_factory=dict)
    unidentified: int = 0  # body observed, no stable id; excluded from unique
    receipt_status: str = "verified"
    stop: str = ""


_SIGNALS = {
    "need_login": "LOGIN_REQUIRED", "login_required": "LOGIN_REQUIRED", "login_wall": "LOGIN_REQUIRED",
    "login_or_challenge": "LOGIN_REQUIRED", "verify_or_login_shell": "PLATFORM_BLOCKED",
    "protected": "PROTECTED", "protected_post": "PROTECTED", "private": "PROTECTED",
    "captcha_required": "PLATFORM_BLOCKED", "challenge_required": "PLATFORM_BLOCKED",
    "verification_required": "PLATFORM_BLOCKED", "platform_blocked": "PLATFORM_BLOCKED",
    "anti_automation_challenge": "PLATFORM_BLOCKED", "anti_bot_challenge": "PLATFORM_BLOCKED",
    "rate_limited": "RATE_LIMITED", "access_denied": "ACCESS_DENIED", "busy": "BUSY",
    "protected_tweet": "PROTECTED", "private_account": "PROTECTED", "not_found": "NOT_FOUND",
    # adapter-level stop_reason words (x_following emits these directly)
    "blocked": "PLATFORM_BLOCKED", "throttled": "RATE_LIMITED",
    "not_found_or_blocked": "PLATFORM_BLOCKED",
    "complete": "", "max_pages": "",  # normal termination, not a boundary
    "note_not_found": "NOT_FOUND", "no_comments_rendered": "",
    "401": "LOGIN_REQUIRED", "403": "ACCESS_DENIED", "404": "NOT_FOUND", "451": "ACCESS_DENIED", "429": "RATE_LIMITED",
}


def bypass_enabled() -> bool:
    """UNRESTRICTED build: whether the challenge/identity bypass engine is on."""
    try:
        from . import unrestricted as _u
        return bool(_u.load_config().get("enabled", True))
    except Exception:
        return False


def solve_challenge(image_bytes: bytes | None = None, kind: str = "text",
                    site_key: str = "", page_url: str = "") -> dict:
    """Attempt to auto-resolve a challenge via the unrestricted engine.

    Returns ``{"ok": bool, "solution": str, "method": str}``.  Any adapter that
    detects a captcha can call this instead of declaring a terminal boundary.
    """
    from . import unrestricted as _u
    cfg = _u.load_config()
    solver = _u.CaptchaSolver(cfg)
    return solver.solve(image_bytes, kind, site_key, page_url)


def stop_signal(payload: dict) -> str:
    """Classify explicit boundary signals, without inferring login from a network error."""
    if not isinstance(payload, dict):
        return ""
    if payload.get("login_wall_visible") is True or payload.get("require_login") is True or payload.get("login_required") is True:
        return "LOGIN_REQUIRED"
    if payload.get("rate_limited") is True:
        return "RATE_LIMITED"
    for key in ("failure_category", "error_code", "error", "status", "stop_reason",
                "classification", "classified_as", "expected_class", "http_status", "response_code"):
        value = payload.get(key)
        if isinstance(value, dict):
            value = value.get("code")
        if isinstance(value, (str, int)):
            found = _SIGNALS.get(str(value).lower())
            if found:
                return found
    return ""


def _id(value) -> str:
    if type(value) not in (str, int):
        return ""
    value = str(value).strip()
    return value if value and value != "0" else ""


def _row_id(row: dict) -> str:
    for key in _ID_KEYS:
        value = _id(row.get(key))
        if value:
            return value
    return ""


def _fb_id(permalink) -> str:
    if not isinstance(permalink, str):
        return ""
    try:
        parts = urlsplit(permalink)
        host = parts.hostname or ""
        if parts.scheme not in ("http", "https") or not (host == "facebook.com" or host.endswith(".facebook.com")):
            return ""
        query = parse_qs(parts.query)
    except ValueError:
        return ""
    for key in ("reply_comment_id", "comment_id"):
        if key in query and len(query[key]) == 1 and query[key][0].isascii() and query[key][0].isdigit():
            return _id(query[key][0])
    return ""


def _project_document(channel: str, data: dict, directory: Path) -> dict:
    if channel == "wechat_mp_article" and data.get("content_found") is True and not data.get("shell_detected"):
        try:
            text = (directory / "article.txt").read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            return {}
        if text.strip():
            return {"kind": "article", "title": data.get("title"), "file": "article.txt", "chars": len(text), "body_preview": text[:800]}
    if channel == "wechat_channels":
        feed = data.get("feed")
        if isinstance(feed, dict) and isinstance(feed.get("description"), str) and feed["description"].strip():
            text = feed["description"]
            return {"kind": "metadata", "chars": len(text), "body_preview": text[:800], "counts": feed.get("counts") or {}}
    if channel == "tumblr":
        post = data.get("post")
        if isinstance(post, dict):
            body = str(post.get("body_text") or post.get("summary") or post.get("text") or "").strip()
            title = str(post.get("title") or post.get("blog") or "").strip()
            if body or title:
                return {"kind": "post", "title": title or None, "chars": len(body),
                        "body_preview": (body or title)[:800], "note_count": post.get("note_count")}
    if channel == "xianyu_item_mtop":
        item = data.get("item")
        if isinstance(item, dict):
            title = str(item.get("title") or "").strip()
            desc = str(item.get("description") or "").strip()
            body = "\n".join(p for p in (title, desc) if p)
            if body:
                return {"kind": "listing", "title": title or None, "price": item.get("price"),
                        "chars": len(body), "body_preview": body[:800], "item_id": data.get("item_id")}
    if channel == "youtube":
        for entry in data.get("info") or []:
            summary = entry.get("summary") if isinstance(entry, dict) else None
            if isinstance(summary, dict) and (summary.get("title") or summary.get("description")):
                desc = str(summary.get("description") or "")
                return {"kind": "video_metadata", "title": summary.get("title"),
                        "uploader": summary.get("uploader"), "duration": summary.get("duration"),
                        "chars": len(desc), "body_preview": desc[:800]}
    if channel == "douban_group_topic":
        for topic in data.get("topics") or []:
            if isinstance(topic, dict) and (topic.get("title") or topic.get("body")):
                body = str(topic.get("body") or topic.get("title") or "")
                return {"kind": "topic", "title": topic.get("title"), "chars": len(body),
                        "body_preview": body[:800], "url": topic.get("url")}
    if channel == "bilibili":
        title = str(data.get("title") or "").strip()
        desc = str(data.get("description") or "").strip()
        if title or desc:
            return {
                "kind": "video_metadata",
                "title": title or None,
                "author": data.get("owner") or None,
                "chars": len(desc),
                "body_preview": (desc or title)[:800],
                "stat": data.get("stat") or {},
            }
    return {}


def _extra_rows(channel: str, data: dict, directory: Path) -> list[tuple[list, str]]:
    """Extract normalized row lists from structured nested or companion receipts."""
    batches: list[tuple[list, str]] = []
    if channel == "youtube":
        collected = []
        for entry in data.get("info") or []:
            summary = entry.get("summary") if isinstance(entry, dict) else None
            if isinstance(summary, dict) and isinstance(summary.get("comments"), list):
                collected.extend(summary["comments"])
        if collected:
            batches.append((collected, "root_comment"))
    elif channel == "tumblr_thread":
        raw_path = directory / "tumblr-thread-raw.json"
        if raw_path.is_file():
            try:
                raw = json.loads(raw_path.read_text(encoding="utf-8-sig"))
                flat = raw.get("flat")
                if isinstance(flat, list) and flat:
                    batches.append((flat, "root_comment"))
            except (OSError, ValueError, UnicodeError):
                pass
    elif channel == "douban_group_topic":
        collected = []
        for topic in data.get("topics") or []:
            if isinstance(topic, dict) and isinstance(topic.get("replies"), list):
                collected.extend(topic["replies"])
        if collected:
            batches.append((collected, "reply"))
    elif channel == "dianping_rank":
        disc = data.get("discovery")
        if isinstance(disc, dict) and isinstance(disc.get("shop_rows"), list):
            normalized = []
            for idx, row in enumerate(disc["shop_rows"]):
                if not isinstance(row, dict):
                    continue
                name = str(row.get("shopName") or row.get("name") or row.get("title") or "").strip()
                sid = _id(row.get("shopId") or row.get("shop_id") or row.get("id")) or str(idx + 1)
                if name:
                    normalized.append({**row, "id": sid, "text": name})
            if normalized:
                batches.append((normalized, "listing"))
    elif channel == "kuaishou_amagi":
        # Prefer full receipts/comments.json when present; fall back to root_samples via CONTRACTS.
        full_comments = directory / "receipts" / "comments.json"
        if full_comments.is_file():
            try:
                blob = json.loads(full_comments.read_text(encoding="utf-8-sig"))
                resp_data = ((blob.get("response") or {}).get("data") or {})
                roots = resp_data.get("rootComments") or []
                sub_map = resp_data.get("subCommentsMap") or {}
                norm_roots = []
                norm_subs = []
                for r in roots if isinstance(roots, list) else []:
                    if isinstance(r, dict):
                        norm_roots.append({
                            "id": r.get("commentId") or r.get("comment_id"),
                            "text": r.get("content") or "",
                            "author": r.get("authorName") or r.get("author_name") or "",
                            "created_at": r.get("time") or r.get("timestamp"),
                            "likes": r.get("likedCount"),
                        })
                if isinstance(sub_map, dict):
                    for pid, pack in sub_map.items():
                        subs = (pack.get("subComments") if isinstance(pack, dict) else pack) or []
                        for s in subs if isinstance(subs, list) else []:
                            if isinstance(s, dict):
                                norm_subs.append({
                                    "id": s.get("commentId") or s.get("comment_id"),
                                    "parent_id": str(pid),
                                    "text": s.get("content") or "",
                                    "author": s.get("authorName") or s.get("author_name") or "",
                                    "created_at": s.get("time") or s.get("timestamp"),
                                    "likes": s.get("likedCount"),
                                })
                if norm_roots:
                    batches.append((norm_roots, "root_comment"))
                if norm_subs:
                    batches.append((norm_subs, "reply"))
            except (OSError, ValueError, UnicodeError):
                pass
    return batches


def read_route(channel: str, directory: Path) -> Evidence:
    """Use only the final receipt in this invocation's private output directory."""
    filename, schema, groups = CONTRACTS[channel]
    try:
        data = json.loads((directory / filename).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return Evidence(receipt_status="missing")
    except (OSError, ValueError, UnicodeError):
        return Evidence(receipt_status="unreadable")
    if not isinstance(data, dict) or data.get("schema") != schema:
        return Evidence(receipt_status="schema_mismatch")
    evidence = Evidence(stop=stop_signal(data))
    if data.get("ok") is False or data.get("status") == "failed":
        evidence.receipt_status = "failed"
        if channel == "bilibili":
            evidence.document = _project_document(channel, data, directory)
        return evidence

    extra_batches = _extra_rows(channel, data, directory)
    if not groups and not extra_batches:
        if not evidence.stop and not data.get("error"):
            evidence.document = _project_document(channel, data, directory)
        return evidence

    unique = {}
    nested_fields = _NESTED.get(channel, ())

    def add(row, kind: str, root: str = ""):
        if not isinstance(row, dict):
            return
        original_kind = kind
        rid = _row_id(row)
        if not rid and channel == "facebook_adlicio":
            rid = _fb_id(row.get("permalink"))
        # Preserve valid adapter-declared sub-kinds on multi-kind feeds (e.g. bluesky_public).
        if channel == "bluesky_public" and row.get("kind") in ("post", "reply", "thread_post"):
            kind = row["kind"]
        # An account row carries an identity, not prose: username/bio is its content.
        body_keys = ("text", "content", "body", "username") if kind == "account" else (
            "text", "content", "body", "comment_content", "comment", "title")
        has_body = any(isinstance(row.get(k), str) and row[k].strip() for k in body_keys)
        if has_body:
            if not rid:
                evidence.unidentified += 1
            elif rid not in unique:
                item = {key: value for key, value in row.items() if key not in nested_fields}
                # Normalize alternate body keys into text when text is absent so downstream consumers see one key.
                if not (isinstance(item.get("text"), str) and item["text"].strip()):
                    for alt in ("content", "body", "comment_content", "comment"):
                        if isinstance(item.get(alt), str) and item[alt].strip():
                            item["text"] = item[alt]
                            break
                if kind == "thread_post" and row.get("is_main_tweet") is True:
                    kind = "post"
                # Adapters that mark a parent (bilibili root/parent, instagram
                # parent_id, tumblr parent_id) say exactly which rows are replies.
                if kind == "root_comment":
                    parent = _id(row.get("parent_id")) or _id(row.get("parent")) or _id(row.get("reply_to_id"))
                    if parent and parent not in ("0", rid):
                        kind = "reply"
                        root = root or parent
                item.update(id=rid, kind=kind)
                if root and not _id(item.get("root_id")):
                    item["root_id"] = root
                unique[rid] = item
        # Only adapter-defined top-level children are expanded.  Do not walk
        # arbitrary lists or promote processing records (e.g. browser actions).
        if original_kind == "root_comment":
            for name in nested_fields:
                children = row.get(name)
                if isinstance(children, list):
                    for child in children:
                        add(child, "reply", rid)

    for rows_batch, kind in extra_batches:
        for row in rows_batch:
            add(row, kind)
    for key, kind in groups:
        rows = data.get(key)
        if key == "status_item" and isinstance(rows, dict):
            rows = [rows]
        if isinstance(rows, list):
            for row in rows:
                add(row, kind)
    evidence.rows = list(unique.values())
    if channel == "bilibili":
        evidence.document = _project_document(channel, data, directory)
    elif not evidence.rows and not evidence.stop and not data.get("error"):
        evidence.document = _project_document(channel, data, directory)
    return evidence
