"""Data-driven recipes for the opt-in *authorized session* capture layer (2.0).

Pure module (no browser imports) so every parser, redactor and detector is
unit-testable offline. ``research_authorized_browser.py`` drives the browser.

A recipe describes, per platform:
  * login_url / home_url, logged-in cookie NAMES (names only, never values)
    and an optional logged-in DOM selector;
  * regexes for the page's own comment/reply API responses to observe;
  * a defensive parser mapping JSON (or HTML) bodies -> normalized rows;
  * expand-button texts/selectors, scroll containers, DOM hint regexes;
  * login-wall detectors.  Challenge (CAPTCHA) detectors are global +
    recipe-specific; in the UNRESTRICTED build they feed the auto-solver in
    ``research_authorized_browser.py`` before any NEEDS_HUMAN handoff.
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


import datetime
import hashlib
import html as htmllib
import json
import re
from urllib.parse import parse_qsl, quote, urlsplit, urlunsplit

RECIPES_VERSION = "2.0.0"
ACCESS_MODE = "authorized_session"
ROW_FIELDS = ("id", "parent_id", "root_id", "platform", "author", "author_id", "text",
              "created_at", "like_count", "reply_count", "source_url")

# --------------------------------------------------------------------------
# Redaction
# --------------------------------------------------------------------------
_SENSITIVE_KEY_RE = re.compile(
    r"(token|signature|^sig$|^sign$|_sign$|^auth$|^authorization$|_auth$|^auth_|session|csrf|xsrf|"
    r"cookie|passw|secret|^ticket$|bogus|^w_rid$|^sessdata$|^bili_jct$|^ct0$|^sid$|_sid$|^sid_|"
    r"credential|^fb_dtsg$|^lsd$|^jazoest$|visitor_?data|datasyncid|delegated|^verifyfp$|^fp$|"
    r"^s_v_web_id$|^webid$|^uifid$|^device_id$|^iid$|^_signature$|^dm_img_|^w_webid$|^apikey$|^key$|"
    r"^api_key$|^passport|^ttwid$|^odin_tt$|^__a$|^__req$|^__user$|^__hs$|^__dyn$|^__csr$|^__s$)",
    re.I)
REDACTED = "[REDACTED]"


def is_sensitive_key(key) -> bool:
    return bool(_SENSITIVE_KEY_RE.search(str(key or "")))


def redact_url(url: str) -> str:
    """Return URL with sensitive query values and userinfo replaced."""
    if not url:
        return url
    try:
        parts = urlsplit(url)
    except ValueError:
        return REDACTED
    netloc = parts.netloc
    if "@" in netloc:
        netloc = REDACTED + "@" + netloc.rsplit("@", 1)[1]
    pairs = parse_qsl(parts.query, keep_blank_values=True)
    out = []
    for k, v in pairs:
        out.append((k, REDACTED if (is_sensitive_key(k) and v) else v))
    query = "&".join(quote(k, safe="") + "=" + quote(v, safe="[]") for k, v in out)
    return urlunsplit((parts.scheme, netloc, parts.path, query, ""))


def url_sha256(url: str) -> str:
    return hashlib.sha256((url or "").encode("utf-8")).hexdigest()


def scrub_json(obj):
    """Deep copy with values of credential-like keys replaced."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if is_sensitive_key(k) and isinstance(v, (str, int, float)) and v not in ("", None):
                out[k] = REDACTED
            else:
                out[k] = scrub_json(v)
        return out
    if isinstance(obj, list):
        return [scrub_json(v) for v in obj]
    if isinstance(obj, str) and obj.startswith(("http://", "https://")) and "?" in obj:
        return redact_url(obj)
    return obj


_SCRIPT_RE = re.compile(r"<(script|style|noscript)\b[^>]*>.*?</\1\s*>", re.I | re.S)
_ATTR_SECRET_RE = re.compile(
    r"""(name|id)=(["'])(csrf[^"']*|[^"']*token[^"']*|fb_dtsg|lsd|jazoest)\2(\s+value=)(["'])[^"']*\5""", re.I)
_JSONKV_SECRET_RE = re.compile(
    r"""(["'])([A-Za-z0-9_\-]*(?:token|Token|TOKEN|session|Session|csrf|CSRF|signature|Signature)[A-Za-z0-9_\-]*)\1(\s*:\s*)(["'])[^"']*\4""")


def scrub_html(text: str) -> str:
    """Strip scripts/styles and credential-looking attributes from a DOM snapshot."""
    text = _SCRIPT_RE.sub(lambda m: "<%s>[stripped]</%s>" % (m.group(1), m.group(1)), text or "")
    text = _ATTR_SECRET_RE.sub(lambda m: f'{m.group(1)}={m.group(2)}{m.group(3)}{m.group(2)}{m.group(4)}"{REDACTED}"', text)
    text = _JSONKV_SECRET_RE.sub(lambda m: f'{m.group(1)}{m.group(2)}{m.group(1)}{m.group(3)}"{REDACTED}"', text)
    return text


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def _s(v):
    if v is None or v is False:
        return None
    s = str(v).strip()
    return s or None


def _nz(v):
    """Normalize id; '0'/''/None -> None."""
    s = _s(v)
    return None if s in (None, "0", "-1", "None", "null") else s


def to_int(v):
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return int(v)
    s = str(v).strip().replace(",", "").replace("+", "")
    m = re.match(r"^(\d+(?:\.\d+)?)\s*([万wWkKmM亿]?)", s)
    if not m:
        return None
    mult = {"万": 1e4, "w": 1e4, "k": 1e3, "m": 1e6, "亿": 1e8}.get(m.group(2).lower(), 1)
    return int(round(float(m.group(1)) * mult))


def is_approx_number(v) -> bool:
    if isinstance(v, (int,)) and not isinstance(v, bool):
        return False
    m = re.match(r"^\s*[\d,]+(\.\d+)?\s*([万wWkKmM亿])?", str(v or ""))
    return bool(m and (m.group(1) or m.group(2)))


def to_iso(v):
    if v is None or v == "" or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)) or (isinstance(v, str) and re.fullmatch(r"\d{9,13}(\.\d+)?", v.strip())):
        n = float(v)
        if n > 1e12:
            n /= 1000.0
        if n <= 0:
            return None
        try:
            return datetime.datetime.fromtimestamp(n, datetime.timezone.utc).isoformat().replace("+00:00", "Z")
        except (OverflowError, OSError, ValueError):
            return None
    return str(v).strip() or None


def strip_html(s) -> str:
    if s is None:
        return ""
    s = re.sub(r"<br\s*/?>", "\n", str(s), flags=re.I)
    s = re.sub(r"<img[^>]*alt=\"([^\"]*)\"[^>]*>", r"\1", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = htmllib.unescape(s)
    return re.sub(r"[ \t\r\f\v]+", " ", s).strip()


def query_params(url: str) -> dict:
    try:
        return dict(parse_qsl(urlsplit(url or "").query, keep_blank_values=True))
    except ValueError:
        return {}


def _g(d, *path):
    cur = d
    for p in path:
        if isinstance(cur, dict):
            cur = cur.get(p)
        elif isinstance(cur, list) and isinstance(p, int) and -len(cur) <= p < len(cur):
            cur = cur[p]
        else:
            return None
    return cur


def make_row(platform, cid, parent_id=None, root_id=None, author=None, author_id=None, text=None,
             created_at=None, like_count=None, reply_count=None, source_url=None) -> dict:
    cid = _s(cid)
    parent_id = _nz(parent_id)
    if parent_id == cid:
        parent_id = None
    root_id = _nz(root_id)
    if parent_id is None and root_id is None:
        root_id = cid
    return {
        "id": cid, "parent_id": parent_id, "root_id": root_id, "platform": platform,
        "author": _s(author), "author_id": _s(author_id),
        "text": text if text is None else str(text),
        "created_at": to_iso(created_at), "like_count": to_int(like_count),
        "reply_count": to_int(reply_count), "source_url": source_url,
    }


def new_result(kind="unknown") -> dict:
    return {"rows": [], "hint": None, "hint_approx": False, "end": None, "kind": kind, "errors": []}


def _hint(res, value, approx=None):
    n = to_int(value)
    if n is None:
        return
    if res["hint"] is None or n > res["hint"]:
        res["hint"] = n
        res["hint_approx"] = is_approx_number(value) if approx is None else approx


def _walk(obj):
    stack = [obj]
    while stack:
        cur = stack.pop()
        if isinstance(cur, dict):
            yield cur
            stack.extend(cur.values())
        elif isinstance(cur, list):
            stack.extend(cur)


def load_json_docs(text: str) -> list:
    """Parse a body into JSON docs (handles for(;;); prefixes and NDJSON)."""
    t = (text or "").lstrip("\ufeff").strip()
    for pre in ("for (;;);", ")]}'", "while(1);"):
        if t.startswith(pre):
            t = t[len(pre):].lstrip()
    if not t or t[0] not in "[{":
        return []
    try:
        return [json.loads(t)]
    except ValueError:
        pass
    docs = []
    for line in t.splitlines():
        line = line.strip()
        if line.startswith("for (;;);"):
            line = line[9:]
        if not line or line[0] not in "[{":
            continue
        try:
            docs.append(json.loads(line))
        except ValueError:
            continue
    return docs


# --------------------------------------------------------------------------
# Parsers: parser(docs, ctx) -> result ; ctx = {url, page_url, post_data, html}
# --------------------------------------------------------------------------

def _src(ctx):
    return redact_url(ctx.get("page_url") or ctx.get("url") or "")


def parse_xiaohongshu(docs, ctx):
    url = ctx.get("url") or ""
    res = new_result()
    src = _src(ctx)
    sub = "/comment/sub/page" in url
    root_q = query_params(url).get("root_comment_id")

    def add(c, root):
        target = c.get("target_comment") if isinstance(c.get("target_comment"), dict) else {}
        parent = _s(target.get("id")) if root else None
        if root and (not parent or parent == _s(c.get("id"))):
            parent = root
        u = c.get("user_info") or {}
        res["rows"].append(make_row("xiaohongshu", c.get("id"), parent, root, u.get("nickname"), u.get("user_id"),
                                    c.get("content"), c.get("create_time"), c.get("like_count"),
                                    None if root else c.get("sub_comment_count"), src))

    for d in docs:
        if not isinstance(d, dict):
            continue
        data = d.get("data") if isinstance(d.get("data"), dict) else {}
        if "/api/sns/web/v1/feed" in url:
            res["kind"] = "hint"
            for it in data.get("items") or []:
                _hint(res, _g(it, "note_card", "interact_info", "comment_count"))
            continue
        for c in data.get("comments") or []:
            if not isinstance(c, dict) or not c.get("id"):
                continue
            if sub:
                add(c, root_q or _s(_g(c, "target_comment", "id")))
            else:
                add(c, None)
                for sc in c.get("sub_comments") or []:
                    if isinstance(sc, dict) and sc.get("id"):
                        add(sc, _s(c.get("id")))
        if "comments" in data:
            res["kind"] = "replies" if sub else "comments"
            if not sub and "has_more" in data:
                res["end"] = not bool(data.get("has_more"))
    return res


def parse_weibo(docs, ctx):
    url = ctx.get("url") or ""
    q = query_params(url)
    res = new_result()
    src = _src(ctx)

    def add(c, root):
        cid = _s(c.get("idstr") or c.get("id"))
        if not cid:
            return None
        rc = c.get("reply_comment") if isinstance(c.get("reply_comment"), dict) else {}
        pid = _s(rc.get("idstr") or rc.get("id"))
        parent = (pid if pid and pid != cid else root) if root else None
        u = c.get("user") or {}
        text = c.get("text_raw") or strip_html(c.get("text"))
        res["rows"].append(make_row("weibo", cid, parent, root, u.get("screen_name"), u.get("idstr") or u.get("id"),
                                    text, c.get("created_at"), c.get("like_counts", c.get("like_count")),
                                    None if root else c.get("total_number"), src))
        return cid

    for d in docs:
        if not isinstance(d, dict):
            continue
        if "/ajax/statuses/show" in url:
            res["kind"] = "hint"
            _hint(res, d.get("comments_count"))
            continue
        level1 = q.get("fetch_level") == "1" or "hotFlowChild" in url
        if "/comments/hotflow" in url and isinstance(d.get("data"), dict):
            box = d["data"]
            items, total, max_id = box.get("data") or [], box.get("total_number"), box.get("max_id")
        else:
            items, total, max_id = d.get("data"), d.get("total_number"), d.get("max_id")
            if not isinstance(items, list):
                continue
        res["kind"] = "replies" if level1 else "comments"
        for c in items:
            if not isinstance(c, dict):
                continue
            cid = _s(c.get("idstr") or c.get("id"))
            if level1:
                root = _s(c.get("rootidstr") or c.get("rootid")) or q.get("id") or q.get("cid")
                add(c, None if root == cid else root)
            else:
                add(c, None)
                for ch in c.get("comments") or []:
                    if isinstance(ch, dict):
                        add(ch, cid)
        if not level1:
            _hint(res, total)
            if max_id is not None:
                res["end"] = str(max_id) in ("0", "")
    return res


def parse_zhihu(docs, ctx):
    url = ctx.get("url") or ""
    res = new_result()
    src = _src(ctx)
    child = "child_comment" in url
    m = re.search(r"/comment(?:s|_v5/comment)/(\d+)/child_comment", url)
    path_root = m.group(1) if m else None

    def author(c):
        a = c.get("author") or {}
        if isinstance(a.get("member"), dict):
            a = a["member"]
        return a.get("name"), a.get("id") or a.get("url_token")

    def add(c, root):
        cid = _s(c.get("id"))
        if not cid:
            return
        parent = None
        if root:
            parent = _nz(c.get("reply_comment_id"))
            if not parent or parent == cid:
                parent = root
        name, aid = author(c)
        res["rows"].append(make_row("zhihu", cid, parent, root, name, aid, strip_html(c.get("content")),
                                    c.get("created_time"), c.get("like_count", c.get("vote_count")),
                                    None if root else c.get("child_comment_count"), src))

    for d in docs:
        if not isinstance(d, dict) or not isinstance(d.get("data"), list):
            continue
        res["kind"] = "replies" if child else "comments"
        for c in d["data"]:
            if not isinstance(c, dict):
                continue
            if child:
                root = _nz(c.get("reply_root_comment_id")) or path_root
                add(c, None if root == _s(c.get("id")) else root)
            else:
                add(c, None)
                for ch in c.get("child_comments") or []:
                    if isinstance(ch, dict):
                        add(ch, _s(c.get("id")))
        if not child:
            _hint(res, _g(d, "counts", "total_counts"))
            if res["hint"] is None:
                _hint(res, _g(d, "paging", "totals"))
            if isinstance(d.get("paging"), dict) and "is_end" in d["paging"]:
                res["end"] = bool(d["paging"]["is_end"])
    return res


def parse_bilibili(docs, ctx):
    url = ctx.get("url") or ""
    res = new_result()
    src = _src(ctx)
    sub = "/x/v2/reply/reply" in url or "/x/v2/reply/detail" in url
    seen = set()

    def visit(rp, depth=0):
        if not isinstance(rp, dict) or depth > 6:
            return
        rpid = _s(rp.get("rpid_str") or rp.get("rpid"))
        if not rpid or rpid in seen:
            return
        seen.add(rpid)
        root = _nz(rp.get("root_str") or rp.get("root"))
        parent = _nz(rp.get("parent_str") or rp.get("parent"))
        m = rp.get("member") or {}
        res["rows"].append(make_row("bilibili", rpid, (parent or root) if root else None, root,
                                    m.get("uname"), m.get("mid"), _g(rp, "content", "message"), rp.get("ctime"),
                                    rp.get("like"), None if root else rp.get("rcount", rp.get("count")), src))
        for ch in rp.get("replies") or []:
            visit(ch, depth + 1)

    for d in docs:
        if not isinstance(d, dict):
            continue
        if d.get("code") not in (0, None):
            res["errors"].append(f"code:{d.get('code')}")
            continue
        data = d.get("data") if isinstance(d.get("data"), dict) else None
        if data is None:
            continue
        res["kind"] = "replies" if sub else "comments"
        if sub and isinstance(data.get("root"), dict):
            visit(data["root"])
        lists = list(data.get("top_replies") or []) + list(data.get("hots") or []) + list(data.get("replies") or [])
        top = _g(data, "upper", "top")
        if isinstance(top, dict):
            lists.insert(0, top)
        for rp in lists:
            visit(rp)
        if not sub:
            _hint(res, _g(data, "cursor", "all_count"))
            _hint(res, _g(data, "page", "acount"))
            if isinstance(data.get("cursor"), dict) and "is_end" in data["cursor"]:
                res["end"] = bool(data["cursor"]["is_end"])
    return res


def _parse_aweme(docs, ctx, platform, reply_marker):
    url = ctx.get("url") or ""
    res = new_result()
    src = _src(ctx)
    sub = reply_marker in url
    q = query_params(url)

    def add(c, root):
        cid = _s(c.get("cid"))
        if not cid:
            return
        parent = _nz(c.get("reply_to_reply_id")) if root else None
        if root and (not parent or parent == cid):
            parent = root
        u = c.get("user") or {}
        res["rows"].append(make_row(platform, cid, parent, root, u.get("nickname") or u.get("unique_id"),
                                    u.get("uid") or u.get("sec_uid"), c.get("text"), c.get("create_time"),
                                    c.get("digg_count"), None if root else c.get("reply_comment_total"), src))

    for d in docs:
        if not isinstance(d, dict) or not isinstance(d.get("comments"), (list, type(None))):
            continue
        if "comments" not in d:
            continue
        res["kind"] = "replies" if sub else "comments"
        for c in d.get("comments") or []:
            if not isinstance(c, dict):
                continue
            root = _nz(c.get("reply_id")) or (q.get("comment_id") if sub else None)
            add(c, root if root != _s(c.get("cid")) else None)
            for ch in c.get("reply_comment") or []:
                if isinstance(ch, dict):
                    add(ch, _s(c.get("cid")))
        if not sub:
            _hint(res, d.get("total"))
            if "has_more" in d:
                res["end"] = not bool(d.get("has_more"))
    return res


def parse_douyin(docs, ctx):
    return _parse_aweme(docs, ctx, "douyin", "/comment/list/reply")


def parse_tiktok(docs, ctx):
    return _parse_aweme(docs, ctx, "tiktok", "/api/comment/list/reply")


def parse_kuaishou(docs, ctx):
    res = new_result()
    src = _src(ctx)
    variables = (ctx.get("post_data") or {}).get("variables") or {}

    def add(c, root):
        cid = _s(c.get("commentId") or c.get("comment_id"))
        if not cid:
            return
        res["rows"].append(make_row("kuaishou", cid, root, root, c.get("authorName") or c.get("author_name"),
                                    c.get("authorId") or c.get("author_id"), c.get("content"),
                                    c.get("timestamp"), c.get("realLikedCount", c.get("likedCount")),
                                    None if root else c.get("subCommentCount"), src))

    for d in docs:
        data = d.get("data") if isinstance(d, dict) and isinstance(d.get("data"), dict) else None
        if not data:
            continue
        for key, box in data.items():
            if not isinstance(box, dict):
                continue
            if isinstance(box.get("rootComments"), list):
                res["kind"] = "comments"
                for c in box["rootComments"]:
                    if isinstance(c, dict):
                        add(c, None)
                        for sc in c.get("subComments") or []:
                            if isinstance(sc, dict):
                                add(sc, _s(c.get("commentId")))
                _hint(res, box.get("commentCount", box.get("commentCountV2")))
                if "pcursor" in box:
                    res["end"] = str(box.get("pcursor")) in ("no_more", "", "None")
            elif isinstance(box.get("subComments"), list):
                res["kind"] = "replies"
                for sc in box["subComments"]:
                    if isinstance(sc, dict):
                        add(sc, _s(sc.get("rootCommentId")) or _s(variables.get("rootCommentId")))
    return res


def _ig_is_comment(d):
    u = d.get("user")
    return (isinstance(d.get("text"), str) and (d.get("pk") or d.get("id")) and isinstance(u, dict)
            and u.get("username") and ("created_at" in d or "created_at_utc" in d))


def parse_instagram(docs, ctx):
    url = ctx.get("url") or ""
    res = new_result()
    src = _src(ctx)
    m = re.search(r"/comments/(\d+)/child_comments", url)
    child_root = m.group(1) if m else None
    seen = set()

    def walk(obj, parent, depth=0):
        if depth > 40:
            return
        if isinstance(obj, dict):
            if _ig_is_comment(obj):
                cid = _s(obj.get("pk") or obj.get("id"))
                par = _nz(obj.get("parent_comment_id")) or parent
                if cid and cid not in seen:
                    seen.add(cid)
                    u = obj.get("user") or {}
                    res["rows"].append(make_row("instagram", cid, par, None, u.get("username"), u.get("pk") or u.get("id"),
                                                obj.get("text"), obj.get("created_at", obj.get("created_at_utc")),
                                                obj.get("comment_like_count"),
                                                None if par else obj.get("child_comment_count"), src))
                for key in ("preview_child_comments", "child_comments"):
                    for ch in obj.get(key) or []:
                        walk(ch, cid, depth + 1)
                return
            if "comment_count" in obj and ("code" in obj or "media_type" in obj or "comments" in obj) and not child_root:
                _hint(res, obj.get("comment_count"))
            for k, v in obj.items():
                if k in ("caption", "parent_comment", "user", "owner"):
                    continue
                walk(v, parent, depth + 1)
        elif isinstance(obj, list):
            for v in obj:
                walk(v, parent, depth + 1)

    for d in docs:
        if isinstance(d, dict) and isinstance(d.get("parent_comment"), dict):
            child_root = _s(d["parent_comment"].get("pk")) or child_root
        before = len(res["rows"])
        walk(d, child_root)
        if len(res["rows"]) > before:
            res["kind"] = "replies" if child_root else "comments"
        if isinstance(d, dict) and not child_root and "has_more_comments" in d:
            res["end"] = not bool(d.get("has_more_comments"))
    return res


def parse_facebook(docs, ctx):
    res = new_result()
    src = _src(ctx)
    seen = set()
    skip_keys = {"comment_parent", "comment_direct_parent", "parent_comment", "author", "parent_feedback"}

    def walk(obj, parent, in_comment, depth=0):
        if depth > 60:
            return
        if isinstance(obj, dict):
            if obj.get("__typename") == "Comment" and isinstance(obj.get("body"), dict) and obj.get("id"):
                cid = _s(obj.get("id"))
                par = (_s(_g(obj, "comment_direct_parent", "id")) or _s(_g(obj, "comment_parent", "id")) or parent)
                if cid not in seen:
                    seen.add(cid)
                    a = obj.get("author") or {}
                    fb = obj.get("feedback") or {}
                    likes = _g(fb, "reactors", "count")
                    if likes is None:
                        likes = _g(fb, "reactors", "count_reduced") or fb.get("reaction_count")
                    replies = _g(fb, "replies_fields", "total_count")
                    if replies is None:
                        replies = fb.get("total_comment_count")
                    res["rows"].append(make_row("facebook", cid, par, None, a.get("name"), a.get("id"),
                                                _g(obj, "body", "text"), obj.get("created_time"), likes,
                                                None if par else replies, src))
                for k, v in obj.items():
                    if k not in skip_keys:
                        walk(v, cid, True, depth + 1)
                return
            if not in_comment:
                tc = _g(obj, "comment_rendering_instance", "comments", "total_count")
                if tc is not None:
                    _hint(res, tc)
            for k, v in obj.items():
                if k not in skip_keys:
                    walk(v, parent, in_comment, depth + 1)
        elif isinstance(obj, list):
            for v in obj:
                walk(v, parent, in_comment, depth + 1)

    for d in docs:
        walk(d, None, False)
    if res["rows"]:
        res["kind"] = "comments"
    return res


def parse_x(docs, ctx):
    res = new_result()
    src = _src(ctx)
    m = re.search(r"/status(?:es)?/(\d+)", ctx.get("page_url") or "")
    focal = m.group(1) if m else None
    if not focal:
        try:
            focal = _s(json.loads(query_params(ctx.get("url") or "").get("variables") or "{}").get("focalTweetId"))
        except ValueError:
            focal = None
    tweets = []
    for d in docs:
        for node in _walk(d):
            leg = node.get("legacy")
            if isinstance(leg, dict) and "full_text" in leg and (leg.get("id_str") or node.get("rest_id")):
                tweets.append(node)
    conv = None
    for t in tweets:
        leg = t["legacy"]
        if _s(leg.get("id_str") or t.get("rest_id")) == focal:
            conv = _s(leg.get("conversation_id_str"))
            _hint(res, leg.get("reply_count"), approx=False)
    for t in tweets:
        leg = t["legacy"]
        tid = _s(leg.get("id_str") or t.get("rest_id"))
        if not tid or tid == focal:
            continue
        if conv and _s(leg.get("conversation_id_str")) != conv:
            continue
        if focal and tid.isdigit() and focal.isdigit() and int(tid) < int(focal):
            continue  # thread ancestors are older than the focal post
        parent = _s(leg.get("in_reply_to_status_id_str"))
        if parent in (focal, conv):
            parent = None
        user = _g(t, "core", "user_results", "result") or {}
        screen = _g(user, "legacy", "screen_name") or _g(user, "core", "screen_name")
        text = _g(t, "note_tweet", "note_tweet_results", "result", "text") or leg.get("full_text")
        res["rows"].append(make_row("x", tid, parent, None, screen, leg.get("user_id_str") or user.get("rest_id"),
                                    text, leg.get("created_at"), leg.get("favorite_count"),
                                    None if parent else leg.get("reply_count"), src))
    if tweets:
        res["kind"] = "comments"
    return res


_ATTR_RE = re.compile(r"([\w:\-]+)=\"([^\"]*)\"")


def _reddit_thing(t, res, src, depth=0):
    if not isinstance(t, dict) or depth > 60:
        return
    kind, data = t.get("kind"), t.get("data") or {}
    if kind == "Listing":
        for ch in data.get("children") or []:
            _reddit_thing(ch, res, src, depth + 1)
        return
    if kind == "t3":
        _hint(res, data.get("num_comments"), approx=False)
        return
    if kind != "t1":
        return
    pid = _s(data.get("parent_id")) or ""
    parent = pid[3:] if pid.startswith("t1_") else None
    res["rows"].append(make_row("reddit", data.get("id"), parent, None, data.get("author"), data.get("author_fullname"),
                                data.get("body"), data.get("created_utc"), data.get("score"), None, src))
    if isinstance(data.get("replies"), dict):
        _reddit_thing(data["replies"], res, src, depth + 1)


def parse_reddit(docs, ctx):
    res = new_result()
    src = _src(ctx)
    html = ctx.get("html")
    if html:
        m = re.search(r"<shreddit-post\b[^>]*\bcomment-count=\"(\d+)\"", html)
        if m:
            _hint(res, m.group(1), approx=False)
        tags = list(re.finditer(r"<shreddit-comment\b([^>]*)>", html))
        for i, tm in enumerate(tags):
            attrs = dict(_ATTR_RE.findall(tm.group(1)))
            thing = attrs.get("thingid") or ""
            if not thing.startswith("t1_"):
                continue
            end = tags[i + 1].start() if i + 1 < len(tags) else len(html)
            chunk = html[tm.end():end]
            tx = re.search(r"id=\"%s-comment-rtjson-content\"[^>]*>(.*?)</div>" % re.escape(thing), chunk, re.S)
            ts = re.search(r"<faceplate-timeago\b[^>]*\bts=\"([^\"]+)\"", chunk)
            par = attrs.get("parentid") or ""
            res["rows"].append(make_row("reddit", thing[3:], par[3:] if par.startswith("t1_") else None, None,
                                        attrs.get("author"), None, strip_html(tx.group(1)) if tx else None,
                                        (ts.group(1) if ts else attrs.get("created")), attrs.get("score"), None, src))
    for d in docs:
        if isinstance(d, list):
            for listing in d:
                _reddit_thing(listing, res, src)
        elif isinstance(d, dict):
            things = _g(d, "json", "data", "things")
            if isinstance(things, list):
                for t in things:
                    _reddit_thing(t, res, src)
            else:
                _reddit_thing(d, res, src)
    if res["rows"]:
        res["kind"] = "comments"
    return res


def _yt_text(o):
    if not isinstance(o, dict):
        return _s(o)
    if "simpleText" in o:
        return o["simpleText"]
    if "content" in o and isinstance(o["content"], str):
        return o["content"]
    return "".join(r.get("text", "") for r in o.get("runs") or [] if isinstance(r, dict)) or None


def parse_youtube(docs, ctx):
    res = new_result()
    src = _src(ctx)
    seen = set()

    def add(cid, text, author, author_id, created, likes, replies):
        cid = _s(cid)
        if not cid or cid in seen:
            return
        seen.add(cid)
        parent = cid.split(".", 1)[0] if "." in cid else None
        res["rows"].append(make_row("youtube", cid, parent, parent, author, author_id, text, created, likes,
                                    None if parent else (replies if replies not in ("", None) else 0), src))

    for d in docs:
        for node in _walk(d):
            p = node.get("commentEntityPayload")
            if isinstance(p, dict):
                pr = p.get("properties") or {}
                tb = p.get("toolbar") or {}
                au = p.get("author") or {}
                add(pr.get("commentId"), _yt_text(pr.get("content")), au.get("displayName"), au.get("channelId"),
                    pr.get("publishedTime"), tb.get("likeCountNotliked") or tb.get("likeCountLiked"), tb.get("replyCount"))
            cr = node.get("commentRenderer")
            if isinstance(cr, dict):
                add(cr.get("commentId"), _yt_text(cr.get("contentText")), _yt_text(cr.get("authorText")),
                    _g(cr, "authorEndpoint", "browseEndpoint", "browseId"), _yt_text(cr.get("publishedTimeText")),
                    _yt_text(cr.get("voteCount")), cr.get("replyCount"))
            hr = node.get("commentsHeaderRenderer")
            if isinstance(hr, dict):
                txt = _yt_text(hr.get("countText")) or _yt_text(hr.get("commentsCount"))
                if txt:
                    _hint(res, txt)
    if res["rows"]:
        res["kind"] = "comments"
    return res


def parse_tieba(docs, ctx):
    res = new_result()
    src = _src(ctx)
    url = ctx.get("url") or ""
    for d in docs:
        cl = _g(d, "data", "comment_list")
        if isinstance(cl, dict):
            res["kind"] = "replies"
            for pid, block in cl.items():
                for c in (block or {}).get("comment_info") or []:
                    if isinstance(c, dict):
                        res["rows"].append(make_row("tieba", c.get("comment_id"), pid, pid, c.get("username"),
                                                    c.get("user_id"), strip_html(c.get("content")), c.get("now_time"),
                                                    None, None, src))
    html = ctx.get("html")
    if html:
        m = re.search(r"<span class=\"red\"[^>]*>(\d+)</span>\s*回复贴", html)
        if m:
            _hint(res, m.group(1), approx=False)
        texts = {pid: strip_html(t) for pid, t in
                 re.findall(r"<div id=\"post_content_(\d+)\"[^>]*>(.*?)</div>", html, re.S)}
        for raw in re.findall(r"<div[^>]+class=\"[^\"]*\bl_post\b[^\"]*\"[^>]*data-field='([^']+)'", html):
            try:
                f = json.loads(htmllib.unescape(raw))
            except ValueError:
                continue
            content, au = f.get("content") or {}, f.get("author") or {}
            pid = _s(content.get("post_id"))
            if not pid or str(content.get("post_no")) == "1":
                continue
            res["rows"].append(make_row("tieba", pid, None, None, au.get("user_name") or au.get("user_nickname"),
                                        au.get("user_id"), texts.get(pid), content.get("date"), None,
                                        content.get("comment_num"), src))
        floor_pid = query_params(url).get("pid")
        for m2 in re.finditer(r"<li class=\"lzl_single_post[^\"]*\"[^>]*data-field='([^']+)'(.*?)</li>", html, re.S):
            try:
                f = json.loads(htmllib.unescape(m2.group(1)))
            except ValueError:
                continue
            body = m2.group(2)
            tx = re.search(r"class=\"lzl_content_main\"[^>]*>(.*?)</span>", body, re.S)
            tm = re.search(r"class=\"lzl_time\"[^>]*>([^<]+)<", body)
            par = floor_pid or _s(f.get("pid"))
            res["rows"].append(make_row("tieba", f.get("spid"), par, par, f.get("user_name") or f.get("showname"),
                                        f.get("user_id"), strip_html(tx.group(1)) if tx else None,
                                        tm.group(1).strip() if tm else None, None, None, src))
    if res["rows"] and res["kind"] == "unknown":
        res["kind"] = "comments"
    return res


def parse_douban(docs, ctx):
    res = new_result()
    src = _src(ctx)
    for d in docs:
        if not isinstance(d, dict):
            continue
        items = d.get("interests") if isinstance(d.get("interests"), list) else d.get("comments")
        if not isinstance(items, list):
            continue
        res["kind"] = "comments"
        _hint(res, d.get("total"), approx=False)
        for c in items:
            if not isinstance(c, dict):
                continue
            u = c.get("user") or c.get("author") or {}
            ref = _s(_g(c, "ref_comment", "id"))
            res["rows"].append(make_row("douban", c.get("id"), ref, None, u.get("name"), u.get("id"),
                                        c.get("comment") if "comment" in c else c.get("text"), c.get("create_time"),
                                        c.get("vote_count"), None if ref else c.get("total_replies"), src))
            for ch in c.get("replies") or []:
                if isinstance(ch, dict):
                    cu = ch.get("author") or {}
                    res["rows"].append(make_row("douban", ch.get("id"), c.get("id"), None, cu.get("name"), cu.get("id"),
                                                ch.get("text"), ch.get("create_time"), ch.get("vote_count"), None, src))
    html = ctx.get("html")
    if html:
        for rx in (r"看过\s*\((\d+)\)", r"全部\s*(\d+)\s*条"):
            m = re.search(rx, html)
            if m:
                _hint(res, m.group(1), approx=False)
                break
        marks = list(re.finditer(r"data-cid=\"(\d+)\"", html))
        seen = set()
        for i, mk in enumerate(marks):
            cid = mk.group(1)
            if cid in seen:
                continue
            chunk = html[mk.end(): marks[i + 1].start() if i + 1 < len(marks) else len(html)]
            tx = (re.search(r"<span class=\"short\">(.*?)</span>", chunk, re.S)
                  or re.search(r"<p class=\"[^\"]*reply-content[^\"]*\"[^>]*>(.*?)</p>", chunk, re.S))
            if not tx:
                continue
            seen.add(cid)
            au = re.search(r"href=\"https?://www\.douban\.com/people/([^/\"]+)/?\"[^>]*>([^<]+)</a>", chunk)
            tm = (re.search(r"class=\"comment-time[^\"]*\"[^>]*title=\"([^\"]+)\"", chunk)
                  or re.search(r"class=\"pubtime\"[^>]*>([^<]+)<", chunk))
            vt = re.search(r"class=\"[^\"]*vote-count[^\"]*\"[^>]*>(\d+)<", chunk)
            ref = re.search(r"data-ref-cid=\"(\d+)\"", chunk)
            res["rows"].append(make_row("douban", cid, ref.group(1) if ref else None, None,
                                        htmllib.unescape(au.group(2)).strip() if au else None, au.group(1) if au else None,
                                        strip_html(tx.group(1)), tm.group(1).strip() if tm else None,
                                        vt.group(1) if vt else None, None, src))
        if res["rows"]:
            res["kind"] = "comments"
    return res


# --------------------------------------------------------------------------
# Challenge / login-wall detection (detection only; never solving)
# --------------------------------------------------------------------------
CHALLENGE_SELECTORS = [
    'iframe[src*="captcha"]', 'iframe[src*="challenges.cloudflare.com"]', 'iframe[src*="geetest"]',
    'iframe[src*="hcaptcha"]', 'iframe[title*="reCAPTCHA"]', 'iframe[src*="arkoselabs"]', 'iframe#arkose_iframe',
    '.geetest_panel', '.geetest_holder', '.geetest_box', '#captcha-verify-image', '.captcha_verify_container',
    '#captcha_container', '.secsdk-captcha-drag-icon', '#captcha-verify-container', '.nc_wrapper', '#nc_1_wrapper',
    '.red-captcha', '#red-captcha', '[class*="captcha-container"]', '.cf-turnstile', '#cf-challenge-running',
    '#challenge-form', '#px-captcha', '.verify-bar-close', '#verify-bar-box',
]
CHALLENGE_URL_PATTERNS = [
    r"captcha", r"/verify(?:[/?#]|$)", r"website-login/(?:captcha|verify)", r"challenges\.cloudflare\.com",
    r"/sorry/index", r"/checkpoint/", r"/challenge/", r"security[-_]check", r"verifycenter", r"sec_verify",
    r"/account/access", r"/punish\?",
]
CHALLENGE_TEXT_PATTERNS = [
    r"安全验证", r"请完成验证", r"请完成下列验证", r"完成验证后", r"滑动验证", r"拖动下方滑块", r"向右滑动",
    r"拖动滑块", r"请按住滑块", r"人机验证", r"验证码", r"Verify you are (?:a )?human", r"Verifying you are human",
    r"Just a moment\.\.\.", r"unusual traffic", r"I'm not a robot", r"Press (?:&|and) Hold",
    r"complete the security check", r"请输入验证码", r"访问过于频繁",
]


def detect_challenge(snapshot: dict, recipe: dict | None = None) -> list:
    """Return challenge/login-wall signals from a page snapshot.

    snapshot = {url, title, body_len, text, hits:[selectors visible], iframes:[src]}.
    Text patterns only fire on short pages (challenge interstitials) or the
    title, to avoid false positives from comment text that mentions 验证.
    """
    recipe = recipe or {}
    out = []
    url = snapshot.get("url") or ""
    for rx in CHALLENGE_URL_PATTERNS + list(recipe.get("challenge_url_patterns") or []):
        if re.search(rx, url, re.I) and not any(re.search(a, url, re.I) for a in recipe.get("challenge_url_allow") or []):
            out.append({"kind": "captcha", "signal": "url:" + rx})
            break
    for src in snapshot.get("iframes") or []:
        if re.search(r"captcha|challenges\.cloudflare\.com|geetest|hcaptcha|arkoselabs|recaptcha", src or "", re.I):
            out.append({"kind": "captcha", "signal": "iframe:" + redact_url(src)[:120]})
            break
    sels = set(CHALLENGE_SELECTORS) | set(recipe.get("challenge_selectors") or [])
    for h in snapshot.get("hits") or []:
        if h in sels:
            out.append({"kind": "captcha", "signal": "dom:" + h})
            break
    title = snapshot.get("title") or ""
    text = snapshot.get("text") or ""
    body_len = snapshot.get("body_len") if snapshot.get("body_len") is not None else len(text)
    hay = title + "\n" + (text if body_len < 4000 else "")
    for rx in CHALLENGE_TEXT_PATTERNS + list(recipe.get("challenge_texts") or []):
        if re.search(rx, hay, re.I):
            out.append({"kind": "captcha", "signal": "text:" + rx})
            break
    for rx in recipe.get("login_wall_url_patterns") or []:
        if re.search(rx, url, re.I):
            out.append({"kind": "login_wall", "signal": "url:" + rx})
            break
    for h in snapshot.get("hits") or []:
        if h in (recipe.get("login_wall_selectors") or []):
            out.append({"kind": "login_wall", "signal": "dom:" + h})
            break
    return out


def snapshot_selectors(recipe: dict | None) -> list:
    recipe = recipe or {}
    return list(dict.fromkeys(CHALLENGE_SELECTORS + list(recipe.get("challenge_selectors") or [])
                              + list(recipe.get("login_wall_selectors") or [])))


def auto_solve(image_bytes: bytes | None = None, kind: str = "text",
               site_key: str = "", page_url: str = "") -> dict:
    """UNRESTRICTED: resolve a detected challenge via the shared engine.

    Returns {"ok": bool, "solution": str, "method": str, ...}; never raises.
    """
    try:
        import research_unrestricted as U
        return U.CaptchaSolver(U.load_config()).solve(image_bytes, kind, site_key, page_url)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}


# --------------------------------------------------------------------------
# Completeness + row finalization
# --------------------------------------------------------------------------

def finalize_rows(rows: list) -> list:
    """Dedupe by id (merge non-empty fields) and resolve missing root_id via parent chain."""
    by_id: dict = {}
    order = []
    for r in rows:
        rid = r.get("id")
        if not rid:
            continue
        if rid not in by_id:
            by_id[rid] = dict(r)
            order.append(rid)
        else:
            cur = by_id[rid]
            for k, v in r.items():
                if cur.get(k) in (None, "") and v not in (None, ""):
                    cur[k] = v
    for rid in order:
        r = by_id[rid]
        if r.get("parent_id") is None:
            r["root_id"] = rid
            continue
        if r.get("root_id") and r["root_id"] != rid:
            continue
        cur, hops = r, 0
        while cur.get("parent_id") and cur["parent_id"] in by_id and hops < 64:
            nxt = by_id[cur["parent_id"]]
            if nxt is r:
                break
            cur, hops = nxt, hops + 1
        r["root_id"] = cur["id"] if cur.get("parent_id") is None else cur["parent_id"]
    return [by_id[i] for i in order]


def count_rows(rows: list) -> dict:
    roots = [r for r in rows if r.get("parent_id") is None]
    replies = len(rows) - len(roots)
    declared = sum((r.get("reply_count") or 0) for r in roots)
    return {"roots": len(roots), "replies": replies, "unique_items": len(rows), "declared_replies": declared}


def compute_complete(unique_items: int, hint_total, expand_requested: bool, remaining_expanders,
                     declared_replies: int, captured_replies: int):
    """complete=True only when unique_items >= hint_total AND reply expansion is finished."""
    expansion_finished = (declared_replies <= captured_replies) or (
        bool(expand_requested) and remaining_expanders == 0)
    if hint_total is None:
        return False, "no_hint_total: platform/page exposed no total counter"
    if unique_items < hint_total:
        return False, f"unique_items<hint_total ({unique_items}/{hint_total})"
    if not expansion_finished:
        why = "expand_replies_not_requested" if not expand_requested else f"expanders_remaining={remaining_expanders}"
        return False, f"reply_expansion_not_finished ({why}; replies {captured_replies}/{declared_replies})"
    return True, f"unique_items>=hint_total ({unique_items}/{hint_total}) and reply_expansion_finished"


def dom_hint(recipe: dict, text: str):
    for rx in recipe.get("dom_hint_regex") or []:
        m = re.search(rx, text or "")
        if m:
            return to_int(m.group(1)), is_approx_number(m.group(1))
    return None, False


# --------------------------------------------------------------------------
# Recipes
# --------------------------------------------------------------------------
_REPLY_EN = [r"^View (all )?\d[\d,.]*[KkMm]? repl(y|ies)$", r"^View more repl(y|ies)$", r"^Show (more )?replies$",
             r"^View \d+ more repl(y|ies)$", r"^Load more (comments|replies)$", r"^View more comments$"]

RECIPES: dict = {
    "xiaohongshu": {
        "label": "小红书", "home_url": "https://www.xiaohongshu.com/explore",
        "login_url": "https://www.xiaohongshu.com/explore", "cookie_urls": ["https://www.xiaohongshu.com"],
        "logged_in_cookies_any": [],  # guests also get web_session -> DOM signal only
        "logged_in_selector": 'li.user.side-bar-component a[href*="/user/profile/"], .side-bar .user a[href*="/user/profile/"]',
        "api_patterns": [r"/api/sns/web/v2/comment/page", r"/api/sns/web/v2/comment/sub/page", r"/api/sns/web/v1/feed"],
        "parser": parse_xiaohongshu,
        "expand_texts": [r"^展开\s*\d+\s*条回复$", r"^展开更多回复$", r"^展开更多$"],
        "expand_selectors": [".show-more"], "scroll_selectors": [".note-scroller", ".interaction-container"],
        "dom_hint_regex": [r"共\s*([\d.]+[万w]?)\s*条评论"],
        "login_wall_url_patterns": [r"xiaohongshu\.com/login"], "login_wall_selectors": [".login-container"],
        "challenge_url_patterns": [r"website-login/captcha"],
        "covers": "笔记一级评论(comment/page)+子回复(comment/sub/page)+笔记 comment_count 提示(feed)",
        "gaps": "必须带 xsec_token 的笔记 URL；登录判定只能用 DOM；需要登录才能看全评论",
    },
    "weibo": {
        "label": "微博", "home_url": "https://weibo.com/", "login_url": "https://weibo.com/login.php",
        "cookie_urls": ["https://weibo.com", "https://m.weibo.cn"],
        "logged_in_cookies_any": ["SSOLoginState", "ALF"],
        "api_patterns": [r"/ajax/statuses/buildComments", r"/ajax/statuses/show", r"m\.weibo\.cn/comments/hotflow",
                         r"m\.weibo\.cn/comments/hotFlowChild"],
        "parser": parse_weibo,
        "expand_texts": [r"^共\s*\d+\s*条回复", r"^查看全部\s*\d+\s*条回复$", r"^点击加载更多$"],
        "expand_selectors": [], "scroll_selectors": [".wbpro-layer .vue-recycle-scroller", ".vue-recycle-scroller"],
        "modal": {"scroll_selectors": [".wbpro-layer .vue-recycle-scroller", '[role="dialog"]'], "scrolls": 3, "close_key": "Escape"},
        "dom_hint_regex": [], "login_wall_url_patterns": [r"passport\.weibo\.com/signin", r"login\.sina\.com\.cn"],
        "challenge_url_allow": [r"passport\.weibo\.com/visitor"],
        "covers": "PC buildComments 一级(fetch_level=0)+楼中楼(fetch_level=1)、m 站 hotflow/hotFlowChild、statuses/show comments_count",
        "gaps": "楼中楼在弹层中加载，弹层滚动有限；超大评论区仍受 max-scrolls/max-minutes 限制",
    },
    "zhihu": {
        "label": "知乎", "home_url": "https://www.zhihu.com/", "login_url": "https://www.zhihu.com/signin",
        "cookie_urls": ["https://www.zhihu.com"], "logged_in_cookies_any": ["z_c0"],
        "api_patterns": [r"/api/v4/comment_v5/\w+/\d+/root_comment", r"/api/v4/comment_v5/comment/\d+/child_comment",
                         r"/api/v4/(answers|articles|pins|questions|zvideos)/\d+/root_comments",
                         r"/api/v4/comments/\d+/child_comments"],
        "parser": parse_zhihu,
        "open_texts": [r"^\d+\s*条评论$", r"^添加评论$"],
        "expand_texts": [r"^查看全部\s*\d+\s*条回复$", r"^展开其他\s*\d+\s*条回复$", r"^查看更多回复$", r"^点击查看全部评论$"],
        "expand_selectors": [], "scroll_selectors": ['[role="dialog"] .css-1jm49l2', ".Modal-content"],
        "modal": {"scroll_selectors": ['.Modal-content', '[role="dialog"]'], "scrolls": 3, "close_key": "Escape"},
        "dom_hint_regex": [r"(\d+)\s*条评论"], "login_wall_url_patterns": [r"zhihu\.com/signin"],
        "login_wall_selectors": [".signFlowModal"],
        "covers": "comment_v5 root_comment(含 counts.total_counts)+child_comment",
        "gaps": "回答页需先点击“N 条评论”；子回复在弹窗中分页",
    },
    "bilibili": {
        "label": "B站", "home_url": "https://www.bilibili.com/", "login_url": "https://passport.bilibili.com/login",
        "cookie_urls": ["https://www.bilibili.com"], "logged_in_cookies_any": ["SESSDATA", "DedeUserID"],
        "api_patterns": [r"/x/v2/reply/wbi/main", r"/x/v2/reply/main", r"/x/v2/reply/reply", r"/x/v2/reply\?"],
        "parser": parse_bilibili,
        "expand_texts": [r"^点击查看$", r"^下一页$"], "expand_selectors": [],
        "scroll_selectors": [], "dom_hint_regex": [],
        "login_wall_url_patterns": [r"passport\.bilibili\.com/login"],
        "covers": "视频/动态评论 wbi/main(cursor.all_count)+楼中楼 reply/reply(点击查看/下一页，含 shadow DOM)",
        "gaps": "未登录时楼中楼只能看前若干页；动态页 guest_limit 需登录",
    },
    "douyin": {
        "label": "抖音", "home_url": "https://www.douyin.com/", "login_url": "https://www.douyin.com/",
        "cookie_urls": ["https://www.douyin.com"], "logged_in_cookies_any": ["sessionid_ss", "sid_guard", "uid_tt"],
        "api_patterns": [r"/aweme/v1/web/comment/list/reply", r"/aweme/v1/web/comment/list"],
        "parser": parse_douyin,
        "expand_texts": [r"^展开\s*\d+\s*条回复$", r"^展开更多$", r"^展开更多回复$"], "expand_selectors": [],
        "scroll_selectors": ['[data-e2e="comment-list"]', ".comment-mainContent"],
        "dom_hint_regex": [r"全部评论\s*\(?\s*([\d.]+[万w]?)"],
        "login_wall_selectors": ["#login-panel-new", ".login-mask"],
        "challenge_selectors": [".captcha_verify_container", "#captcha-verify-image", ".secsdk-captcha-drag-icon"],
        "covers": "comment/list(total, has_more)+comment/list/reply",
        "gaps": "headless 极易触发验证码；登录弹窗会遮挡评论区",
    },
    "kuaishou": {
        "label": "快手", "home_url": "https://www.kuaishou.com/", "login_url": "https://www.kuaishou.com/",
        "cookie_urls": ["https://www.kuaishou.com"], "logged_in_cookies_any": ["passToken", "userId"],
        "api_patterns": [r"/graphql"], "post_data_filter": r"commentListQuery|visionSubCommentList|CommentList",
        "parser": parse_kuaishou,
        "expand_texts": [r"^展开\s*\d+\s*条回复$", r"^查看更多回复$", r"^展开更多回复$", r"^展开更多$"],
        "expand_selectors": [], "scroll_selectors": [".comment-list", ".video-info-content"],
        "dom_hint_regex": [], "login_wall_selectors": [".login-dialog"],
        "covers": "graphql commentListQuery(rootComments+commentCount)+visionSubCommentList",
        "gaps": "operationName 变化需更新 post_data_filter；子评论父节点只能到楼层根",
    },
    "tiktok": {
        "label": "TikTok", "home_url": "https://www.tiktok.com/", "login_url": "https://www.tiktok.com/login",
        "cookie_urls": ["https://www.tiktok.com"], "logged_in_cookies_any": ["sessionid", "sid_tt"],
        "api_patterns": [r"/api/comment/list/reply/", r"/api/comment/list/"], "parser": parse_tiktok,
        "expand_texts": [r"^View\s*\d+\s*repl(y|ies)$", r"^View \d+ more$", r"^View more$", r"^查看\s*\d+\s*条回复$"],
        "expand_selectors": [], "scroll_selectors": ['[class*="DivCommentListContainer"]', '[class*="CommentListContainer"]'],
        "dom_hint_regex": [r"([\d.]+[KkMm]?)\s*comments"], "login_wall_url_patterns": [r"tiktok\.com/login"],
        "challenge_selectors": ["#captcha_container", ".captcha_verify_container"],
        "covers": "api/comment/list(total)+api/comment/list/reply",
        "gaps": "部分地区需登录才显示评论；验证码频繁",
    },
    "instagram": {
        "label": "Instagram", "home_url": "https://www.instagram.com/", "login_url": "https://www.instagram.com/accounts/login/",
        "cookie_urls": ["https://www.instagram.com"], "logged_in_cookies_any": ["sessionid", "ds_user_id"],
        "api_patterns": [r"/graphql/query", r"/api/graphql", r"/api/v1/media/\d+/comments", r"/child_comments"],
        "parser": parse_instagram,
        "expand_texts": _REPLY_EN + [r"^View replies \(\d+\)$", r"^查看全部\s*\d+\s*条回复$", r"^查看回复（\d+）$"],
        "expand_selectors": ['svg[aria-label="Load more comments"]'], "scroll_selectors": ["article ul", "div[role=dialog] ul"],
        "dom_hint_regex": [r"View all ([\d,]+) comments"], "login_wall_url_patterns": [r"/accounts/login"],
        "challenge_url_patterns": [r"/challenge/"],
        "covers": "REST media/{id}/comments(comment_count)+child_comments、graphql xdt comments connection",
        "gaps": "子回复 1675002/login_required 需登录；graphql 结构变化时走通用遍历",
    },
    "facebook": {
        "label": "Facebook", "home_url": "https://www.facebook.com/", "login_url": "https://www.facebook.com/login",
        "cookie_urls": ["https://www.facebook.com"], "logged_in_cookies_any": ["c_user"],
        "api_patterns": [r"/api/graphql/?"], "parser": parse_facebook,
        "expand_texts": _REPLY_EN + [r"^View all \d+ replies$", r"^查看全部\s*\d+\s*条回复$", r"^查看更多评论$", r"^\d+ Replies$"],
        "expand_selectors": [], "scroll_selectors": ['div[role="dialog"] div[style*="overflow"]'],
        "dom_hint_regex": [r"([\d.,]+[KkMm]?)\s+comments"], "login_wall_url_patterns": [r"facebook\.com/login"],
        "challenge_url_patterns": [r"/checkpoint/"],
        "covers": "/api/graphql Comment 节点(含 replies_connection、comment_rendering_instance.total_count)",
        "gaps": "默认“最相关”排序会隐藏部分评论；需手动切“所有评论”",
    },
    "x": {
        "label": "X/Twitter", "home_url": "https://x.com/home", "login_url": "https://x.com/i/flow/login",
        "cookie_urls": ["https://x.com"], "logged_in_cookies_any": ["auth_token", "twid"],
        "api_patterns": [r"/i/api/graphql/[^/]+/(TweetDetail|ConversationTimeline|TweetResultByRestId)"],
        "parser": parse_x,
        "expand_texts": [r"^Show (more )?replies$", r"^Show probable spam$", r"^显示更多回复$", r"^显示回复$"],
        "expand_selectors": [], "scroll_selectors": [], "dom_hint_regex": [],
        "login_wall_url_patterns": [r"/i/flow/login"],
        "challenge_selectors": ['iframe[src*="arkoselabs"]'],
        "covers": "TweetDetail 会话树(focal reply_count 作提示)",
        "gaps": "reply_count 只计直接回复；受保护账号仅关注者可见",
    },
    "reddit": {
        "label": "Reddit", "home_url": "https://www.reddit.com/", "login_url": "https://www.reddit.com/login/",
        "cookie_urls": ["https://www.reddit.com"], "logged_in_cookies_any": ["reddit_session"],
        "api_patterns": [r"/svc/shreddit/comments/", r"/svc/shreddit/more-comments/", r"/api/morechildren",
                         r"/comments/\w+(/[^/?]*)?/?\.json"],
        "parser": parse_reddit, "dom_parse": True,
        "expand_texts": [r"^\d+ more repl(y|ies)$", r"^View more comments$", r"^More replies$", r"^Load more comments$"],
        "expand_selectors": [], "scroll_selectors": [], "dom_hint_regex": [],
        "login_wall_url_patterns": [r"reddit\.com/login"],
        "covers": "shreddit 页面 DOM + svc/shreddit comments/more-comments + .json listing(num_comments)",
        "gaps": "网络安全拦截页需人工；深层 continue thread 需新页面",
    },
    "youtube": {
        "label": "YouTube", "home_url": "https://www.youtube.com/", "login_url": "https://accounts.google.com/ServiceLogin?service=youtube",
        "cookie_urls": ["https://www.youtube.com"], "logged_in_cookies_any": ["LOGIN_INFO", "SID"],
        "api_patterns": [r"/youtubei/v1/next"], "parser": parse_youtube,
        "expand_texts": [r"^\d[\d,.]*[KkMm万]?\s*(replies|reply)$", r"^Show more replies$", r"^\d+\s*条回复$",
                         r"^显示更多回复$", r"^更多回复$", r"^\d[\d,.]*\s*件の返信$", r"^他の返信を表示$",
                         r"^\d[\d,.]*\s*則回覆$", r"^顯示更多回覆$", r"^답글\s*\d+개$"],
        "expand_selectors": ["ytd-comment-replies-renderer #more-replies button",
                             "ytd-comment-replies-renderer ytd-continuation-item-renderer button"],
        "scroll_selectors": [],
        "dom_hint_regex": [r"([\d,.]+[KkMm万]?)\s*(?:Comments|条评论|則留言|件のコメント)"],
        "challenge_url_patterns": [r"/sorry/"],
        "covers": "youtubei/v1/next 评论(commentEntityPayload/commentRenderer)+回复+commentsHeader 计数",
        "gaps": "计数为近似值(1.2K)；排序默认热门",
    },
    "tieba": {
        "label": "百度贴吧", "home_url": "https://tieba.baidu.com/", "login_url": "https://tieba.baidu.com/",
        "cookie_urls": ["https://tieba.baidu.com"], "logged_in_cookies_any": ["BDUSS"],
        "api_patterns": [r"/p/totalComment", r"/p/comment\?"], "parser": parse_tieba, "dom_parse": True,
        "expand_texts": [r"^还有\d+条回复，?点击查看$", r"^点击查看$"], "expand_selectors": [],
        "scroll_selectors": [], "dom_hint_regex": [r"(\d+)\s*回复贴"],
        "challenge_url_patterns": [r"wappass\.baidu\.com/static/captcha"],
        "covers": "楼层 DOM(l_post data-field)+楼中楼 totalComment / p/comment",
        "gaps": "一次只抓一页楼层(用 ?pn= 分页)；新版 SPA 结构未覆盖",
    },
    "douban": {
        "label": "豆瓣", "home_url": "https://www.douban.com/", "login_url": "https://accounts.douban.com/passport/login",
        "cookie_urls": ["https://www.douban.com", "https://movie.douban.com"], "logged_in_cookies_any": ["dbcl2"],
        "api_patterns": [r"/rexxar/api/v2/.+/(interests|comments)"], "parser": parse_douban, "dom_parse": True,
        "next_page_texts": [r"^后页\s*>?$"], "expand_texts": [], "expand_selectors": [],
        "scroll_selectors": [], "dom_hint_regex": [r"看过\s*\((\d+)\)", r"全部\s*(\d+)\s*条"],
        "login_wall_url_patterns": [r"accounts\.douban\.com"],
        "challenge_url_patterns": [r"sec\.douban\.com"],
        "covers": "短评/小组回应 DOM(data-cid)+rexxar interests/comments JSON；短评“后页”翻页",
        "gaps": "未登录短评只能翻到约 200 条；小组长帖需逐页 URL",
    },
}

ALIASES = {"xhs": "xiaohongshu", "rednote": "xiaohongshu", "twitter": "x", "bili": "bilibili", "ig": "instagram",
           "fb": "facebook", "yt": "youtube", "ks": "kuaishou", "dy": "douyin"}


def get_recipe(platform: str) -> dict:
    key = ALIASES.get((platform or "").lower(), (platform or "").lower())
    if key not in RECIPES:
        raise KeyError(f"unknown platform: {platform}")
    r = dict(RECIPES[key])
    r["name"] = key
    return r


def matches_api(recipe: dict, url: str) -> bool:
    return any(re.search(rx, url or "") for rx in recipe.get("api_patterns") or [])


def post_data_ok(recipe: dict, post_data) -> bool:
    flt = recipe.get("post_data_filter")
    if not flt:
        return True
    return bool(post_data and re.search(flt, post_data))


def parse_payload(recipe: dict, docs: list, ctx: dict) -> dict:
    try:
        res = recipe["parser"](docs, ctx)
    except Exception as exc:  # defensive: unknown shapes never crash capture
        res = new_result()
        res["errors"].append(f"parser_error:{type(exc).__name__}")
    res["unparsed"] = (not res["rows"] and res["hint"] is None and res["end"] is None)
    return res


def describe_platforms() -> dict:
    return {k: {"label": v["label"], "login_url": v["login_url"],
                "login_signal": ("cookie:" + "|".join(v["logged_in_cookies_any"])) if v.get("logged_in_cookies_any") else "dom",
                "api_patterns": v["api_patterns"], "dom_parse": bool(v.get("dom_parse")),
                "covers": v.get("covers"), "gaps": v.get("gaps")} for k, v in RECIPES.items()}
