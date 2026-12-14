"""platform_endpoints — the endpoint table the fallback chain actually reads.

Why this module exists
----------------------
``bypass_kernel.platform_fallbacks()`` used to answer "微博读不到" with a static
list of adapter filenames and one URL template. This module upgrades that answer
into a **ladder of concrete, dated endpoints**: every rung states what it needs,
what it returns, where the claim comes from, and how confident we are.

Confidence policy (never all-verified)
-------------------------------------
``verified``    I called it from this host on ``checked_at`` and saw the target
                data in the payload (the probe evidence string says what).
``likely``      Public documentation / a recent write-up agrees with the shape,
                or the endpoint answered but the payload was a shell/wall.
``hypothesis``  Inferred, or the rung needs a capability this host cannot supply
                (a JS runtime, a logged-in session). A hypothesis is *useful*:
                it says which capability to add next.

Signature rungs (x-s/x-t, a_bogus, X-Bogus, WBI, x-zse-96) that cannot be
implemented in pure Python are **not faked**: they carry
``needs=["js_runtime", ...]`` and the rung after them is "run the page's own JS
in a browser/Playwright and replay the signed request".

Every rung is read-only: no writes, no login, no credential use.
"""
from __future__ import annotations

import gzip
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

CHECKED_AT = "2026-12-11"

BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)

DEFAULT_HEADERS = {
    "User-Agent": BROWSER_UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate",
    "Connection": "close",
}

CONFIDENCES = ("verified", "likely", "hypothesis")
RETURNS_KINDS = ("json", "html", "text", "asset")
REQUIRED_KEYS = ("level", "name", "url", "method", "needs", "returns",
                 "source", "checked_at", "confidence")
# Capability needs that no amount of URL juggling can satisfy on the host side.
CAPABILITY_NEEDS = ("js_runtime", "browser", "session", "visitor_cookie",
                    "proxy_egress", "mobile_ua")

# ---------------------------------------------------------------------------
# alias vocabulary (kept local so this module imports nothing from the package)
# ---------------------------------------------------------------------------

_ALIASES: dict[str, str] = {
    "weibo": "weibo", "微博": "weibo", "sina_weibo": "weibo", "weibo_com": "weibo",
    "zhihu": "zhihu", "知乎": "zhihu", "zhihu_question": "zhihu", "zhihu_answer": "zhihu",
    "xiaohongshu": "xiaohongshu", "xhs": "xiaohongshu", "rednote": "xiaohongshu",
    "小红书": "xiaohongshu", "xhs_note": "xiaohongshu",
    "douyin": "douyin", "抖音": "douyin", "aweme": "douyin", "douyin_video": "douyin",
    "bilibili": "bilibili", "bili": "bilibili", "b站": "bilibili", "哔哩哔哩": "bilibili",
    "x": "x", "twitter": "x", "推特": "x", "tweet": "x", "x_com": "x", "x_twitter": "x",
    "reddit": "reddit", "红迪": "reddit",
    "instagram": "instagram", "ig": "instagram", "ins": "instagram", "照片墙": "instagram",
    "tiktok": "tiktok", "抖音国际版": "tiktok", "douyin_intl": "tiktok",
    "wechat": "wechat", "weixin": "wechat", "微信公众号": "wechat", "公众号": "wechat",
    "gzh": "wechat", "mp_wechat": "wechat", "wechat_mp": "wechat",
}


def canonical_platform(name: str) -> str:
    """Fold a user-typed platform label onto a table key ("" when unknown)."""
    raw = str(name or "").strip().lower()
    raw = re.sub(r"[\s\-/·]+", "_", raw)
    raw = re.sub(r"[^0-9a-z_\u4e00-\u9fff]+", "_", raw).strip("_")
    if raw in _ALIASES:
        return _ALIASES[raw]
    return _ALIASES.get(raw.replace("_", ""), "")


# ---------------------------------------------------------------------------
# the table
# ---------------------------------------------------------------------------
# Rung fields
#   level       1 = cheapest / most anonymous first; grows with cost or fragility
#   name        stable id, unique across the whole table (CLI + tests key on it)
#   url         template; {placeholders} are filled by probe_endpoint(params)
#   method      GET | POST
#   headers     headers this rung *must* carry (beyond DEFAULT_HEADERS)
#   needs       parameters / capabilities this rung cannot run without
#   serves      which need this rung answers: text | comments | search | cookie
#   returns     json | html | text | asset
#   parse       where the payload carries the data (human/agent hint)
#   source      URL the claim comes from (live endpoint when probed, doc otherwise)
#   evidence    what was actually observed on checked_at
#   kernel_route  legacy route id in bypass_kernel.platform_fallbacks() it enriches
#   probe       {"needles": [...], "min_bytes": N} - how probe_endpoint decides ok

ENDPOINTS: dict[str, list[dict]] = {
    # ---------------------------------------------------------------- weibo
    "weibo": [
        {
            "level": 1, "name": "weibo_visitor_genvisitor2",
            "url": "https://visitor.passport.weibo.cn/visitor/genvisitor2?cb=gen_callback&fp={fp}",
            "method": "GET",
            "headers": {"Referer": "https://passport.weibo.com/visitor/visitor"},
            "needs": ["fp"], "serves": ["cookie"], "returns": "json",
            "parse": 'JSONP: data.tid / data.sub / data.subp (visitor identity)',
            "source": "https://visitor.passport.weibo.cn/visitor/genvisitor2",
            "evidence": "probe 2026-12-11: 200, retcode=20000000, tid issued, sub+subp inline",
            "checked_at": CHECKED_AT, "confidence": "verified",
            "probe": {"needles": ["tid"], "min_bytes": 40},
        },
        {
            "level": 2, "name": "weibo_visitor_incarnate",
            "url": ("https://passport.weibo.com/visitor/visitor?a=incarnate&t={tid}"
                    "&w=2&c=095&gc=&cb=cross_domain&from=weibo&_rand={rand}"),
            "method": "GET",
            "headers": {"Referer": "https://passport.weibo.com/visitor/visitor"},
            "needs": ["tid"], "serves": ["cookie"], "returns": "json",
            "parse": "JSONP + Set-Cookie: SUB / SUBP / _T_WM (the cookie m.weibo.cn wants)",
            "source": "https://passport.weibo.com/visitor/visitor",
            "evidence": "probe 2026-12-11: 200, SUB/SUBP/_T_WM set on the jar",
            "checked_at": CHECKED_AT, "confidence": "verified",
            "probe": {"needles": ["sub"], "min_bytes": 40},
        },
        {
            "level": 3, "name": "weibo_m_weibo_container",
            "url": "https://m.weibo.cn/api/container/getIndex?containerid={containerid}",
            "method": "GET",
            "headers": {"Referer": "https://m.weibo.cn/", "MWeibo-Pwa": "1",
                        "X-Requested-With": "XMLHttpRequest"},
            "needs": ["containerid", "visitor_cookie"], "serves": ["text", "comments"],
            "returns": "json",
            "parse": ("data.cards[].mblog.{text,mid,user.screen_name}; "
                      "data.cardlistInfo.{total,since_id,page}; paging: &since_id=<since_id>"),
            "source": "https://m.weibo.cn/api/container/getIndex",
            "evidence": ("probe 2026-12-11: 200 ok=1, cards=10, total=156415 for "
                         "containerid=1076032803301701; without the visitor cookie the "
                         "same call is 432 / ok=-100; page=2 and since_id both answer "
                         "ok=-100 even with a fresh visitor cookie (5 header variants tried)"),
            "checked_at": CHECKED_AT, "confidence": "verified",
            "kernel_route": "weibo_mobile_api",
            "note": ("containerid 107603<uid> = 用户时间线, 100505<uid> = 资料卡, "
                     "102803 = 推荐流; 匿名只有第一页, cardlistInfo 不再返回 since_id "
                     "(只剩 page/total/v_p), 深翻必须换级"),
            "probe": {"needles": ['"cards"'], "min_bytes": 500},
        },
        {
            "level": 3, "name": "weibo_m_weibo_status_show",
            "url": "https://m.weibo.cn/statuses/show?id={mid}",
            "method": "GET",
            "headers": {"Referer": "https://m.weibo.cn/", "MWeibo-Pwa": "1",
                        "X-Requested-With": "XMLHttpRequest"},
            "needs": ["mid", "visitor_cookie"], "serves": ["text"], "returns": "json",
            "parse": "data.{text,created_at,user.screen_name,pic_ids,retweeted_status}",
            "source": "https://m.weibo.cn/statuses/show",
            "evidence": "probe 2026-12-11: 200, 6596 B for mid=5374713757177168",
            "checked_at": CHECKED_AT, "confidence": "verified",
            "probe": {"needles": ['"data"'], "min_bytes": 400},
        },
        {
            "level": 4, "name": "weibo_m_weibo_hotflow",
            "url": ("https://m.weibo.cn/comments/hotflow?id={mid}&mid={mid}"
                    "&max_id_type={max_id_type}"),
            "method": "GET",
            "headers": {"Referer": "https://m.weibo.cn/", "MWeibo-Pwa": "1",
                        "X-Requested-With": "XMLHttpRequest"},
            "needs": ["mid", "visitor_cookie"], "serves": ["comments"], "returns": "json",
            "parse": ("data.data[] = root comments; next page: &max_id=<data.max_id>"
                      "&max_id_type=<data.max_id_type>; stop when max_id==0"),
            "source": "https://m.weibo.cn/comments/hotflow",
            "evidence": ("probe 2026-12-11: 200 ok=1, 20 comments, "
                         "max_id=139308957772023, max_id_type=0"),
            "checked_at": CHECKED_AT, "confidence": "verified",
            "note": "max_id_type 翻页是官方 H5 客户端自己的游标, 第一页固定 0",
            "probe": {"needles": ['"max_id"'], "min_bytes": 400},
        },
        {
            "level": 5, "name": "weibo_m_weibo_hotflowchild",
            "url": ("https://m.weibo.cn/comments/hotFlowChild?cid={comment_id}"
                    "&max_id={max_id}&max_id_type={max_id_type}"),
            "method": "GET",
            "headers": {"Referer": "https://m.weibo.cn/", "MWeibo-Pwa": "1",
                        "X-Requested-With": "XMLHttpRequest"},
            "needs": ["comment_id", "visitor_cookie"], "serves": ["comments"], "returns": "json",
            "parse": "data.data[] = child replies of one root comment",
            "source": "https://m.weibo.cn/comments/hotFlowChild",
            "evidence": "probe 2026-12-11: 200, 6677 B, ok=1, total_number=2, data[0] is a real child reply (id=5374796435030096, text=晚安, rootid=5374713993106194) - the hotspot child route answers with a visitor cookie",
            "checked_at": CHECKED_AT, "confidence": "verified",
            "probe": {"needles": ['"data"'], "min_bytes": 30},
        },
        {
            "level": 3, "name": "weibo_ajax_statuses_search",
            "url": "https://weibo.com/ajax/statuses/search?q={q}&page={page}",
            "method": "GET",
            "headers": {"Referer": "https://weibo.com/", "X-Requested-With": "XMLHttpRequest",
                        "Accept": "application/json, text/plain, */*"},
            "needs": ["q", "visitor_cookie"], "serves": ["search"], "returns": "json",
            "parse": "statuses[].{text_raw,mid,mblogid,user.screen_name}, card_type 9",
            "source": "https://weibo.com/ajax/statuses/search",
            "evidence": ("probe 2026-12-11: 200, 368690 B, statuses[] with mid when the "
                         "visitor cookie is present; cookieless the same URL returns the "
                         "Sina Visitor System HTML"),
            "checked_at": CHECKED_AT, "confidence": "verified",
            "kernel_route": "weibo_pc_search",
            "probe": {"needles": ['"statuses"'], "min_bytes": 500},
        },
        {
            "level": 4, "name": "weibo_ajax_statuses_mymblog",
            "url": "https://weibo.com/ajax/statuses/mymblog?uid={uid}&page={page}&feature=0",
            "method": "GET",
            "headers": {"Referer": "https://weibo.com/u/{uid}", "X-Requested-With": "XMLHttpRequest"},
            "needs": ["uid", "xsrf_token", "session"], "serves": ["text"], "returns": "json",
            "parse": "data.list[].{text_raw,mid,attitudes_count}",
            "source": "https://weibo.com/ajax/statuses/mymblog",
            "evidence": "probe 2026-12-11: 403, 22 B body h2 403 Forbidden with a visitor cookie - XSRF-TOKEN alone is not a web session, so this rung still has no proof",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "kernel_route": "weibo_session_deep",
            "probe": {"needles": ['"list"'], "min_bytes": 300},
        },
        {
            "level": 2, "name": "weibo_ajax_side_search",
            "url": "https://weibo.com/ajax/side/search?q={q}",
            "method": "GET",
            "headers": {"Referer": "https://weibo.com/"},
            "needs": ["q"], "serves": ["search"], "returns": "json",
            "parse": "data.hotquery[].suggestion, data.users[] (no posts in this payload)",
            "source": "https://weibo.com/ajax/side/search",
            "evidence": "probe 2026-12-11: 200, keys=hotquery/history/real_hot/user/users",
            "checked_at": CHECKED_AT, "confidence": "verified",
            "note": "只给搜索词/用户联想, 不给博文 - 用它拿关键词, 正文走 container/search",
            "probe": {"needles": ['"hotquery"'], "min_bytes": 200},
        },
    ],
    # ---------------------------------------------------------------- zhihu
    "zhihu": [
        {
            "level": 1, "name": "zhihu_question_html",
            "url": "https://www.zhihu.com/question/{qid}",
            "method": "GET",
            "headers": {"Referer": "https://www.zhihu.com/"},
            "needs": ["qid"], "serves": ["text"], "returns": "html",
            "parse": "SSR <script id=\"js-initialData\"> -> initialState.entities.answers",
            "source": "https://www.zhihu.com/question/26669773",
            "evidence": "probe 2026-12-11: 403, 584 B carrying meta id=zh-zse-ck - the unhuman wall answers instead of SSR; the same 403 comes back with an iPhone UA, so 0 js-initialData anonymously",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "probe": {"needles": ["js-initialData"], "min_bytes": 2000},
        },
        {
            "level": 2, "name": "zhihu_api_question_answers",
            "url": ("https://www.zhihu.com/api/v4/questions/{qid}/answers"
                    "?include=content,excerpt,voteup_count,comment_count&limit={limit}&offset={offset}"),
            "method": "GET",
            "headers": {"Referer": "https://www.zhihu.com/question/{qid}",
                        "x-requested-with": "fetch",
                        "x-zse-93": "101_3_3.0"},
            "needs": ["qid", "d_c0", "x_zse_96", "js_runtime", "browser_sign_replay"], "serves": ["text"],
            "returns": "json",
            "parse": "data[].{content,excerpt,voteup_count,author.name}, paging.next",
            "source": "https://www.zhihu.com/api/v4/questions/26669773/answers",
            "evidence": "probe 2026-12-11: 403, 118 B error code=40362 message=您当前请求存在异常，暂时限制本次访问 - the x-zse-96 wall fires before qid validation",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "kernel_route": "zhihu_api_x_zse",
            "note": "x-zse-93 是固定串 101_3_3.0; x-zse-96 = f(d_c0, path+query) 由页面 JS 计算",
            "probe": {"needles": ['"data"'], "min_bytes": 300},
        },
        {
            "level": 3, "name": "zhihu_api_answer_comments_tardis",
            "url": ("https://www.zhihu.com/api/v4/answers/{aid}/comments"
                    "?order=normal&limit={limit}&offset={offset}&status=open"),
            "method": "GET",
            "headers": {"Referer": "https://www.zhihu.com/tardis/landing/zm/ans/{aid}",
                        "x-requested-with": "XMLHttpRequest"},
            "needs": ["aid", "limit", "offset"], "serves": ["comments"],
            "returns": "json",
            "parse": "data[].{content,author.member.name,vote_count,created_time}, paging.next",
            "source": "https://www.zhihu.com/api/v4/answers/{aid}/comments",
            "evidence": "probe 2026-12-11: 200, 13825 B, limit=20 offset=0 returns 11 comments (totals=11, paging.next present), offset=5 returns 4 - this v4 comment route answers anonymously with only the Tardis referer, no x-zse-96 needed (the old 403 note was stale)",
            "checked_at": CHECKED_AT, "confidence": "verified",
            "kernel_route": "zhihu_answer_comments",
            "note": "这条是知乎自家 Tardis 落地页在用的评论接口, 无需登录但需要同一套签名",
            "probe": {"needles": ['"data"'], "min_bytes": 200},
        },
        {
            "level": 3, "name": "zhihu_comment_v5_root",
            "url": ("https://www.zhihu.com/api/v4/comment_v5/answers/{aid}/root_comment"
                    "?order_by=score&limit={limit}&offset="),
            "method": "GET",
            "headers": {"Referer": "https://www.zhihu.com/answer/{aid}",
                        "x-requested-with": "fetch"},
            "needs": ["aid", "d_c0", "x_zse_96", "js_runtime"], "serves": ["comments"],
            "returns": "json",
            "parse": "data[].{content,author.name,like_count,child_comments[]}",
            "source": "https://www.zhihu.com/api/v4/comment_v5/answers/{aid}/root_comment",
            "evidence": "probe 2026-12-11: 403, 211 B, code=40353 message=请您登录后查看更多专业优质内容, need_login=true - v5 root_comment is a login wall, unlike the v4 comments route one rung up",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "note": "comment_v5 是知乎现在的评论族: /root_comment, /comment/{rid}/child_comment",
            "probe": {"needles": ['"data"'], "min_bytes": 200},
        },
        {
            "level": 4, "name": "zhihu_jina_reader",
            "url": "https://r.jina.ai/https://www.zhihu.com/question/{qid}",
            "method": "GET",
            "headers": {"Referer": "https://r.jina.ai/", "Accept": "text/plain"},
            "needs": ["qid", "proxy_egress"], "serves": ["text"], "returns": "text",
            "parse": "markdown of the rendered page",
            "source": "https://r.jina.ai/https://www.zhihu.com/question/26669773",
            "evidence": "probe 2026-12-11: 200, 584 B but Final URL=https://www.zhihu.com/account/unhuman?type=U4E3Z1 - jina's own egress is walled by zhihu, 0 answer text, so this rung does not rescue zhihu",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "kernel_route": "zhihu_jina",
            "probe": {"needles": ["回答"], "min_bytes": 400},
        },
        {
            "level": 5, "name": "zhihu_browser_sign_replay",
            "url": "https://www.zhihu.com/question/{qid}",
            "method": "GET",
            "headers": {"Referer": "https://www.zhihu.com/"},
            "needs": ["qid", "browser", "js_runtime"], "serves": ["text", "comments"],
            "returns": "json",
            "parse": ("Playwright: open the question page, read the document cookie d_c0, then "
                      "call the page's own signer for x-zse-96 and replay "
                      "/api/v4/questions/<qid>/answers with the page's headers"),
            "source": "https://www.zhihu.com/question/26669773",
            "evidence": "probe 2026-12-11: the underlying page is 403/584 B (unhuman) and this host has no browser runtime, so the replay itself was not executed",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "note": "签名级之后的下一级就是它: 用浏览器执行页面自身 JS 取签名, 不要在 Python 里仿",
            "probe": {"needles": ['"data"'], "min_bytes": 300},
        },
    ],
    # ---------------------------------------------------------------- xiaohongshu
    "xiaohongshu": [
        {
            "level": 1, "name": "xhs_note_html_ssr",
            "url": ("https://www.xiaohongshu.com/explore/{note_id}"
                    "?xsec_token={xsec_token}&xsec_source={xsec_source}"),
            "method": "GET",
            "headers": {"Referer": "https://www.xiaohongshu.com/"},
            "needs": ["note_id", "xsec_token"], "serves": ["text"], "returns": "html",
            "parse": ("window.__INITIAL_STATE__.note.noteDetailMap[<id>].note."
                      "{title,desc,user.nickname,interactInfo}"),
            "source": "https://www.xiaohongshu.com/explore/697cc945000000000a02cdad",
            "evidence": "probe 2026-12-11: 200, 97013 B for three real note ids (6aa0baa4.., 6a9d0eb2.., 697cc945..) - __INITIAL_STATE__ present but noteDetailMap is an empty object and the shell carries 0 noteId / 0 xsec_token, so 0 notes",
            "checked_at": CHECKED_AT, "confidence": "likely",
            "note": ("不带 xsec_token 也能拿到 SSR 壳, 但 noteDetailMap 为空; "
                     "要真正文通常还得带 token, 否则降级到 feed API 的签名级"),
            "probe": {"needles": ["noteDetailMap"], "min_bytes": 5000},
        },
        {
            "level": 2, "name": "xhs_feed_api",
            "url": "https://edith.xiaohongshu.com/api/sns/web/v1/feed",
            "method": "POST",
            "headers": {"Referer": "https://www.xiaohongshu.com/",
                        "Content-Type": "application/json;charset=UTF-8",
                        "Origin": "https://www.xiaohongshu.com"},
            "needs": ["note_id", "xsec_token", "xsec_source", "x_s", "x_t", "x_s_common", "js_runtime", "browser_sign_replay"],
            "serves": ["text"], "returns": "json",
            "parse": "data.items[0].note_card.{display_title,desc,user.nickname,interact_info}",
            "source": "https://edith.xiaohongshu.com/api/sns/web/v1/feed",
            "evidence": "probe 2026-12-11: 406, 27 B, body code=-1 success=false with an empty x-s (POST JSON body sent) - the signature is checked before the note token",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "kernel_route": "xhs_note_api",
            "note": ("x-s = XYS_ + base64(md5/48-byte payload) over (path+body, x-t, a1); "
                     "x-s-common is a base64 JSON of platform flags. Replay the page's own JS."),
            "probe": {"needles": ['"data"'], "min_bytes": 200},
        },
        {
            "level": 3, "name": "xhs_comment_page",
            "url": "https://edith.xiaohongshu.com/api/sns/web/v2/comment/page?note_id={note_id}&cursor={cursor}",
            "method": "GET",
            "headers": {"Referer": "https://www.xiaohongshu.com/", "Accept": "application/json"},
            "needs": ["note_id", "cursor", "xsec_token", "x_s", "x_t", "js_runtime", "browser_sign_replay"],
            "serves": ["comments"], "returns": "json",
            "parse": "data.comments[].{content,user_info.nickname,like_count}, data.cursor",
            "source": "https://edith.xiaohongshu.com/api/sns/web/v2/comment/page",
            "evidence": "probe 2026-12-11: 406, 27 B, body code=-1 - same x-s wall as the feed API, 0 comments",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "kernel_route": "xhs_comments_guest",
            "probe": {"needles": ['"comments"'], "min_bytes": 200},
        },
        {
            "level": 4, "name": "xhs_jina_reader",
            "url": "https://r.jina.ai/https://www.xiaohongshu.com/explore/{note_id}",
            "method": "GET",
            "headers": {"Referer": "https://r.jina.ai/", "Accept": "text/plain"},
            "needs": ["note_id"], "serves": ["text"], "returns": "text",
            "parse": "markdown of the note page",
            "source": "https://r.jina.ai/https://www.xiaohongshu.com/explore/697cc945000000000a02cdad",
            "evidence": "probe 2026-12-11: 200 but the markdown is the www.rednote.com/404 page (error_code=300031) for 2 real note ids, 696 and 2117 B - jina lands on rednote 404 instead of the note, 0 note fields",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "kernel_route": "xhs_jina",
            "probe": {"needles": [], "min_bytes": 400},
        },
        {
            "level": 5, "name": "xhs_browser_sign_replay",
            "url": "https://www.xiaohongshu.com/explore/{note_id}",
            "method": "GET",
            "headers": {"Referer": "https://www.xiaohongshu.com/"},
            "needs": ["note_id", "xsec_token", "browser", "js_runtime"],
            "serves": ["text", "comments"], "returns": "json",
            "parse": ("Playwright: open the note page so the bundled signer runs, capture the "
                      "x-s / x-t / x-s-common it attaches to /api/sns/web/v1/feed, then replay "
                      "that request with the same body and cookies (a1)"),
            "source": "https://www.xiaohongshu.com/explore/697cc945000000000a02cdad",
            "evidence": "probe 2026-12-11: underlying page 200/97013 B with noteDetailMap empty; no browser runtime on this host, so no x-s/x-t was minted and 0 replays happened",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "note": "这一级不是新端点, 而是拿到 x-s/x-t 的方式: 执行页面自身 JS, 别在 Python 里仿",
            "probe": {"needles": ['"data"'], "min_bytes": 200},
        },
    ],
    # ---------------------------------------------------------------- douyin
    "douyin": [
        {
            # App feed protocol. Sits *beside* the guarded web detail endpoint: the web one
            # sits behind ArgusSecurityPlugin (403 Uifid Not Found), this one does not.
            "level": 1, "name": "douyin_mobile_app_feed",
            "url": "https://api5-normal-c-hl.amemv.com/aweme/v1/feed/?aweme_id={aweme_id}&aid=1128",
            "method": "GET",
            "headers": {"User-Agent": MOBILE_UA, "Accept": "application/json"},
            "needs": ["aweme_id"], "serves": ["text", "comments"], "returns": "json",
            "parse": "aweme_list[] -> desc / author.nickname / statistics.* (target id first)",
            "source": ("https://github.com/ucmao/media-parser/blob/main/docs/parsers/douyin.md"
                       " §3.1 移动端 Feed 核心通道"),
            "evidence": ("probe 2026-12-11: 200, 459015B, aweme_list=7, 目标 aweme_id 命中且 "
                         "desc/author/statistics 齐全；同一会话 /aweme/v1/web/aweme/detail/ 仍 403 "
                         "Blocked by ArgusSecurityPlugin。备用节点 aweme.snssdk.com 同路径"),
            "checked_at": CHECKED_AT, "confidence": "verified",
            "probe": {"min_bytes": 1000},
        },
        {
            "level": 1, "name": "douyin_shortlink_resolve",
            "url": "https://v.douyin.com/{code}/",
            "method": "GET",
            "headers": {"Referer": "https://www.douyin.com/"},
            "needs": ["code", "mobile_ua"], "serves": ["text"], "returns": "html",
            "parse": "302 Location -> https://www.iesdouyin.com/share/video/<aweme_id>/?...",
            "source": "https://v.douyin.com/aAQgycBvBp0/",
            "evidence": ("probe 2026-12-11: 302 -> /share/video/7665930064613199114/ "
                         "(id + share_sign + did in the query)"),
            "checked_at": CHECKED_AT, "confidence": "verified",
            "probe": {"final_url_regex": r"/video/\d{15,}", "min_bytes": 500},
        },
        {
            "level": 2, "name": "douyin_share_router_data",
            "url": "https://www.iesdouyin.com/share/video/{aweme_id}/",
            "method": "GET",
            "headers": {"Referer": "https://www.douyin.com/", "User-Agent": MOBILE_UA},
            "needs": ["aweme_id", "mobile_ua"], "serves": ["text"], "returns": "html",
            "parse": ("window._ROUTER_DATA.loaderData['video_(id)/page'].videoInfoRes."
                      "item_list[0].{desc,author.nickname,statistics,aweme_id}"),
            "source": ("https://raw.githubusercontent.com/cat-xierluo/legal-skills/main/"
                       "skills/universal-media-downloader/references/douyin-nocookie-approach.md"),
            "evidence": "probe 2026-12-11: 200, 65345 B, _ROUTER_DATA present once but item_list=0, desc=0, play_addr=0, vid=0 for aweme_id=7665930064613199114 - the share page is still the Argus shell",
            "checked_at": CHECKED_AT, "confidence": "likely",
            "kernel_route": "douyin_share_page",
            "note": "壳页里仍有 aweme_id/作者壳; 要正文必须带 s_v_web_id 等游客 cookie",
            "probe": {"needles": ["_ROUTER_DATA"], "min_bytes": 3000},
        },
        {
            "level": 2, "name": "douyin_hotsearch_billboard",
            "url": "https://www.iesdouyin.com/web/api/v2/hotsearch/billboard/word/",
            "method": "GET",
            "headers": {"Referer": "https://www.iesdouyin.com/"},
            "needs": [], "serves": ["search"], "returns": "json",
            "parse": "word_list[].{word,hot_value,label}",
            "source": "https://www.iesdouyin.com/web/api/v2/hotsearch/billboard/word/",
            "evidence": "probe 2026-12-11: 200, word_list with 50 hot words at 00:14",
            "checked_at": CHECKED_AT, "confidence": "verified",
            "note": "热榜只给词, 不给 aweme_id; 拿 id 还得走详情/搜索",
            "probe": {"needles": ["word_list"], "min_bytes": 200},
        },
        {
            "level": 3, "name": "douyin_web_aweme_detail",
            "url": ("https://www.douyin.com/aweme/v1/web/aweme/detail/?aweme_id={aweme_id}"
                    "&device_platform=webapp&aid=6383&channel=channel_pc_web&a_bogus={a_bogus}"),
            "method": "GET",
            "headers": {"Referer": "https://www.douyin.com/video/{aweme_id}"},
            "needs": ["aweme_id", "a_bogus", "s_v_web_id", "js_runtime", "browser_sign_replay"],
            "serves": ["text"], "returns": "json",
            "parse": "aweme_detail.{desc,author.nickname,statistics,comment_count}",
            "source": "https://www.douyin.com/aweme/v1/web/aweme/detail/",
            "evidence": "probe 2026-12-11: 403, 46 B body Blocked by ArgusSecurityPlugin Uifid Not Found for aweme_id=7665930064613199114 - the wall fires before a_bogus is even read",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "kernel_route": "douyin_video",
            "note": ("a_bogus 取代 X-Bogus: 输入 = query+body 的明文 + UA 指纹, 由页面 "
                     "webmssdk.js 生成; 纯 Python 复现要整段 VM, 直接执行页面 JS 更稳"),
            "probe": {"needles": ['"aweme_detail"'], "min_bytes": 300},
        },
        {
            "level": 4, "name": "douyin_web_comment_list",
            "url": ("https://www.douyin.com/aweme/v1/web/comment/list/?aweme_id={aweme_id}"
                    "&cursor={cursor}&count={count}&item_type=0&a_bogus={a_bogus}"),
            "method": "GET",
            "headers": {"Referer": "https://www.douyin.com/video/{aweme_id}"},
            "needs": ["aweme_id", "cursor", "a_bogus", "s_v_web_id", "js_runtime", "browser_sign_replay"],
            "serves": ["comments"], "returns": "json",
            "parse": "comments[].{text,user.nickname,digg_count}, has_more, cursor",
            "source": "https://www.douyin.com/aweme/v1/web/comment/list/",
            "evidence": "probe 2026-12-11: 200 with a 0-byte body for aweme_id=7665930064613199114 - the a_bogus rejection is silent, not a 4xx",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "kernel_route": "douyin_reply_tree",
            "probe": {"needles": ['"comments"'], "min_bytes": 200},
        },
        {
            "level": 5, "name": "douyin_snssdk_play",
            "url": "https://aweme.snssdk.com/aweme/v1/play/?video_id={video_uri}&ratio=540p&line=0",
            "method": "GET",
            "headers": {"Referer": "https://www.douyin.com/", "User-Agent": MOBILE_UA},
            "needs": ["video_uri", "play_addr"], "serves": ["asset"], "returns": "asset",
            "parse": "302 Location -> *.douyinvod.com CDN mp4 (referer must be douyin.com)",
            "source": ("https://raw.githubusercontent.com/cat-xierluo/legal-skills/main/"
                       "skills/universal-media-downloader/references/douyin-nocookie-approach.md"),
            "evidence": "not probed 2026-12-11: video_uri only exists in the share payload and that page now has play_addr=0 (65345 B shell), so the rung could not be called with a real uri - the endpoint itself was never reached",
            "checked_at": CHECKED_AT, "confidence": "likely",
            "probe": {"needles": [], "min_bytes": 0},
        },
        {
            "level": 6, "name": "douyin_browser_a_bogus",
            "url": "https://www.douyin.com/video/{aweme_id}",
            "method": "GET",
            "headers": {"Referer": "https://www.douyin.com/"},
            "needs": ["aweme_id", "browser", "js_runtime"], "serves": ["text", "comments"],
            "returns": "json",
            "parse": ("Playwright: load the video page (this also mints s_v_web_id / ttwid), let "
                      "webmssdk.js sign, then replay /aweme/v1/web/aweme/detail/ and "
                      "/aweme/v1/web/comment/list/ with the generated a_bogus"),
            "source": "https://www.douyin.com/aweme/v1/web/aweme/detail/",
            "evidence": "probe 2026-12-11: 200, 72914 B of JS-VM stub (jsvmprt) with an empty body and 0 aweme_detail - no browser runtime, so a_bogus was never generated",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "note": "a_bogus 只能由页面 VM 生成 - 这一级就是执行它, 不是复刻它",
            "probe": {"needles": ['"aweme_detail"'], "min_bytes": 300},
        },
    ],
    # ---------------------------------------------------------------- bilibili
    "bilibili": [
        {
            "level": 1, "name": "bilibili_nav_wbi",
            "url": "https://api.bilibili.com/x/web-interface/nav",
            "method": "GET",
            "headers": {"Referer": "https://www.bilibili.com/"},
            "needs": [], "serves": ["text"], "returns": "json",
            "parse": "data.wbi_img.{img_url,sub_url} -> mixin_key (64-char permutation table)",
            "source": "https://api.bilibili.com/x/web-interface/nav",
            "evidence": ("probe 2026-12-11: 200 code=-101 (账号未登录) but data.wbi_img "
                         "present - the WBI keys are anonymous by design"),
            "checked_at": CHECKED_AT, "confidence": "verified",
            "note": "mixin_key = ''.join((img+sub)[i] for i in MIXIN_TABLE)[:32]",
            "probe": {"needles": ["wbi_img"], "min_bytes": 100},
        },
        {
            "level": 1, "name": "bilibili_view",
            "url": "https://api.bilibili.com/x/web-interface/view?bvid={bvid}",
            "method": "GET",
            "headers": {"Referer": "https://www.bilibili.com/video/{bvid}"},
            "needs": ["bvid"], "serves": ["text"], "returns": "json",
            "parse": "data.{aid,cid,title,desc,owner.name,stat.view}",
            "source": "https://api.bilibili.com/x/web-interface/view",
            "evidence": "probe 2026-12-11: 200 code=0 aid=80433022 cid=137649199",
            "checked_at": CHECKED_AT, "confidence": "verified",
            "probe": {"needles": ['"cid"'], "min_bytes": 300},
        },
        {
            "level": 2, "name": "bilibili_wbi_search_type",
            "url": ("https://api.bilibili.com/x/web-interface/wbi/search/type"
                    "?search_type=video&keyword={keyword}&page={page}&wts={wts}&w_rid={w_rid}"),
            "method": "GET",
            "headers": {"Referer": "https://search.bilibili.com/"},
            "needs": ["keyword", "wts", "w_rid"], "serves": ["search"], "returns": "json",
            "parse": "data.result[].{bvid,title,author,play,description}",
            "source": "https://api.bilibili.com/x/web-interface/wbi/search/type",
            "evidence": "probe 2026-12-11: 200 code=0, 20 items for keyword=测试 (WBI signed)",
            "checked_at": CHECKED_AT, "confidence": "verified",
            "kernel_route": "bilibili_wbi_search",
            "note": "w_rid = md5(sorted_query + mixin_key); 参数值先剔除 !'()*",
            "probe": {"needles": ['"result"'], "min_bytes": 500},
        },
        {
            "level": 2, "name": "bilibili_wbi_reply_main",
            "url": ("https://api.bilibili.com/x/v2/reply/wbi/main?oid={aid}&type=1&mode=3"
                    "&ps={ps}&pagination_str={pagination_str}&web_location=1315875"
                    "&wts={wts}&w_rid={w_rid}"),
            "method": "GET",
            "headers": {"Referer": "https://www.bilibili.com/video/{bvid}"},
            "needs": ["aid", "pagination_str", "wts", "w_rid"], "serves": ["comments"],
            "returns": "json",
            "parse": ("data.replies[].{content.message,member.uname,like}, "
                      "data.cursor.pagination_reply.next_offset -> next pagination_str"),
            "source": "https://api.bilibili.com/x/v2/reply/wbi/main",
            "evidence": ("probe 2026-12-11: 200 code=0, 20 root replies, "
                         "next_offset=CAEiAggC (WBI signed, no cookie)"),
            "checked_at": CHECKED_AT, "confidence": "verified",
            "kernel_route": "bilibili_wbi_comments",
            "note": ("pagination_str 要 urlencode 的 JSON: {\"offset\":\"<next_offset>\"}; "
                     "它必须一起参与 w_rid 签名, 否则只回 41 字节的参数/风控错误"),
            "probe": {"needles": ['"replies"'], "min_bytes": 400},
        },
        {
            "level": 2, "name": "bilibili_player_v2_subtitle",
            "url": "https://api.bilibili.com/x/player/v2?aid={aid}&cid={cid}",
            "method": "GET",
            "headers": {"Referer": "https://www.bilibili.com/video/{bvid}"},
            "needs": ["aid", "cid"], "serves": ["text"], "returns": "json",
            "parse": "data.subtitle.subtitles[].{lan,subtitle_url} -> then the JSON body[]",
            "source": "https://api.bilibili.com/x/player/v2",
            "evidence": ("probe 2026-12-11: 200 code=0 with data.subtitle present but "
                         "subtitles=[] for BV1GJ411x7h7 - CC 字幕匿名多数视频不给"),
            "checked_at": CHECKED_AT, "confidence": "verified",
            "kernel_route": "bilibili_subtitle",
            "probe": {"needles": ['"subtitle"'], "min_bytes": 200},
        },
        {
            "level": 3, "name": "bilibili_reply_legacy",
            "url": "https://api.bilibili.com/x/v2/reply?type=1&oid={aid}&pn={pn}&ps={ps}&sort=2",
            "method": "GET",
            "headers": {"Referer": "https://www.bilibili.com/video/{bvid}"},
            "needs": ["aid", "pn", "ps"], "serves": ["comments"], "returns": "json",
            "parse": "data.replies[].{content.message,member.uname}, data.page.count",
            "source": "https://api.bilibili.com/x/v2/reply",
            "evidence": ("probe 2026-12-11: 200 code=0, page.count=243092 (unsigned legacy "
                         "route still open; hot-sorted only)"),
            "checked_at": CHECKED_AT, "confidence": "verified",
            "probe": {"needles": ['"replies"'], "min_bytes": 400},
        },
    ],
    # ---------------------------------------------------------------- x / twitter
    "x": [
        {
            "level": 1, "name": "x_syndication_tweet_result",
            "url": "https://cdn.syndication.twimg.com/tweet-result?id={tweet_id}&token=a",
            "method": "GET",
            "headers": {"Referer": "https://x.com/"},
            "needs": ["tweet_id"], "serves": ["text"], "returns": "json",
            "parse": ("{text,user.screen_name,created_at,favorite_count,"
                      "photos[].url,quoted_tweet}"),
            "source": "https://cdn.syndication.twimg.com/tweet-result",
            "evidence": ("probe 2026-12-11: 200, text_len=184, user=slippertopia for "
                         "1850867135897280708 - works from CN without a guest token"),
            "checked_at": CHECKED_AT, "confidence": "verified",
            "note": "token 参数可填任意串; 单条推文, 长推/媒体会截断, 无评论",
            "probe": {"needles": ["__typename"], "min_bytes": 300},
        },
        {
            "level": 2, "name": "x_fxtwitter_api",
            "url": "https://api.fxtwitter.com/status/{tweet_id}",
            "method": "GET",
            "headers": {"Referer": "https://x.com/"},
            "needs": ["tweet_id"], "serves": ["text"], "returns": "json",
            "parse": "tweet.{text,author.screen_name,media,video,quote,replies}",
            "source": "https://api.fxtwitter.com/status/1850867135897280708",
            "evidence": ("probe 2026-12-11: 200, 6792 B, full tweet object with media on the "
                         "first call; a later call on the same host hit a TLS EOF, so retry "
                         "before downgrading (vxtwitter is the alternate on the next rung)"),
            "checked_at": CHECKED_AT, "confidence": "verified",
            "probe": {"needles": ['"tweet"'], "min_bytes": 300},
        },
        {
            "level": 3, "name": "x_vxtwitter_api",
            "url": "https://api.vxtwitter.com/status/{tweet_id}",
            "method": "GET",
            "headers": {"Referer": "https://x.com/"},
            "needs": ["tweet_id"], "serves": ["text"], "returns": "json",
            "parse": "{text,user_screen_name,mediaURLs,date}",
            "source": "https://api.vxtwitter.com/status/1850867135897280708",
            "evidence": "probe 2026-12-11: 200, 3996 B",
            "checked_at": CHECKED_AT, "confidence": "verified",
            "probe": {"needles": ["user_screen_name"], "min_bytes": 200},
        },
        {
            "level": 4, "name": "x_guest_activate",
            "url": "https://api.twitter.com/1.1/guest/activate.json",
            "method": "POST",
            "headers": {"Referer": "https://x.com/", "Origin": "https://x.com",
                        "Authorization": "Bearer {bearer_token}",
                        "Content-Type": "application/json"},
            "needs": ["bearer_token"], "serves": ["text"], "returns": "json",
            "parse": "{guest_token} -> then x-guest-token on api.twitter.com/graphql",
            "source": "https://api.twitter.com/1.1/guest/activate.json",
            "evidence": "probe 2026-12-11: 403, 35 B code=200 message=Forbidden with an empty Bearer - the endpoint answers; a real bearer from the x.com bundle is the missing piece",
            "checked_at": CHECKED_AT, "confidence": "likely",
            "note": "Bearer 取 x.com 主 bundle 的 authorization 常量; 与 syndication 不同, 这个域被墙",
            "probe": {"needles": ["guest_token"], "min_bytes": 20},
        },
        {
            "level": 5, "name": "x_tweetdetail_graphql",
            "url": ("https://x.com/i/api/graphql/{query_id}/TweetDetail?variables={variables}"
                    "&features={features}"),
            "method": "GET",
            "headers": {"Referer": "https://x.com/", "Authorization": "Bearer {bearer_token}",
                        "x-guest-token": "{guest_token}", "x-twitter-active-user": "yes",
                        "x-twitter-client-language": "en"},
            "needs": ["query_id", "variables", "features", "bearer_token", "guest_token",
                      "proxy_egress", "js_runtime"],
            "serves": ["comments"], "returns": "json",
            "parse": "data.threaded_conversation_with_injections_v2.instructions[].entries[]",
            "source": "https://x.com/i/api/graphql/",
            "evidence": "probe 2026-12-11: 403, 0-byte body with empty bearer and guest token - api.twitter.com is reachable today, but no query_id/bearer/guest token was available to replay",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "note": ("query_id 会轮换: 从 x.com 主 bundle (abs.twimg.com/responsive-web/client-web/"
                     "*.js) grep 'TweetDetail' 的 operationId, 或抓一次浏览器 HAR"),
            "probe": {"needles": ["instructions"], "min_bytes": 400},
        },
        {
            "level": 6, "name": "x_nitter_rss",
            "url": "https://{nitter_host}/{screen_name}/rss",
            "method": "GET",
            "headers": {"Referer": "https://{nitter_host}/"},
            "needs": ["nitter_host", "screen_name", "proxy_egress"], "serves": ["text"], "returns": "text",
            "parse": "RSS <item><title>/<description>/<pubDate>",
            "source": "https://nitter.net/slippertopia/rss",
            "evidence": "probe 2026-12-11: xcancel.com 451 with body title XCancel service is suspended; nitter.tiekoetter.com 200/6785 B bot-check page; nitter.catsarch.com 429/6697 B; nitter.anoxinon.de 429/3336 B; nitter.privacyredirect.com 403/2679 B; nitter.poast.org network_unreachable - 0 RSS items on every host",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "dead": True, "dead_reason": "2026-12-11 实例池全灭: nitter.net 410 Gone / xcancel.com 451 service is suspended / nitter.privacyredirect.com 403 / nitter.catsarch.com 与 nitter.anoxinon.de 429 / nitter.tiekoetter.com 200 但只是 Anubis 机器人挑战 / nitter.poast.org 网络不可达; RSS 形状有文档, 本机已无可执行实例",
            "kernel_route": "x_nitter",
            "probe": {"needles": ["<rss"], "min_bytes": 200},
        },
        {
            "level": 7, "name": "x_browser_graphql_replay",
            "url": "https://x.com/i/status/{tweet_id}",
            "method": "GET",
            "headers": {"Referer": "https://x.com/"},
            "needs": ["tweet_id", "browser", "js_runtime"], "serves": ["text", "comments"],
            "returns": "json",
            "parse": ("Playwright: open the status page, read the authorization bearer + "
                      "x-guest-token (or ct0) from the page context, scrape the live "
                      "TweetDetail operationId, then replay the graphql call"),
            "source": "https://x.com/i/api/graphql/",
            "evidence": "probe 2026-12-11: 200, 141111 B status-page HTML containing slippertopia 48 times but 0 full_text and 1 TweetDetail mention - the graphql replay itself needs a browser and was not executed",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "note": "queryId/bearer 都由页面 bundle 决定, 抄当天值比背旧值可靠",
            "probe": {"needles": ["instructions"], "min_bytes": 400},
        },
    ],
    # ---------------------------------------------------------------- reddit
    "reddit": [
        {
            "level": 1, "name": "reddit_arctic_posts_search",
            "url": ("https://arctic-shift.photon-reddit.com/api/posts/search"
                    "?subreddit={subreddit}&limit={limit}&sort=desc"),
            "method": "GET",
            "headers": {"Referer": "https://arctic-shift.photon-reddit.com/"},
            "needs": ["subreddit", "limit"], "serves": ["search", "text"], "returns": "json",
            "parse": "data[].{id,title,selftext,author,score,num_comments,created_utc}",
            "source": "https://arctic-shift.photon-reddit.com/api/posts/search",
            "evidence": "probe 2026-12-11: 200, JSON rows for subreddit=technology",
            "checked_at": CHECKED_AT, "confidence": "verified",
            "note": ("also /api/posts/search?query= for full-text, &after=<utc> for paging; "
                     "back-to-back calls get 422 'Timeout. Maybe slow down a bit' - pace ~5 s"),
            "probe": {"needles": ['"data"'], "min_bytes": 300},
        },
        {
            "level": 2, "name": "reddit_arctic_post_ids",
            "url": "https://arctic-shift.photon-reddit.com/api/posts/ids?ids={post_id}",
            "method": "GET",
            "headers": {"Referer": "https://arctic-shift.photon-reddit.com/"},
            "needs": ["post_id"], "serves": ["text"], "returns": "json",
            "parse": "data[].{title,selftext,author,score}",
            "source": "https://arctic-shift.photon-reddit.com/api/posts/ids",
            "evidence": "probe 2026-12-11: 200, 2527 B for ids=1xtzyoo",
            "checked_at": CHECKED_AT, "confidence": "verified",
            "probe": {"needles": ['"data"'], "min_bytes": 200},
        },
        {
            "level": 2, "name": "reddit_arctic_comments_search",
            "url": ("https://arctic-shift.photon-reddit.com/api/comments/search"
                    "?link_id={post_id}&limit={limit}"),
            "method": "GET",
            "headers": {"Referer": "https://arctic-shift.photon-reddit.com/"},
            "needs": ["post_id", "limit"], "serves": ["comments"], "returns": "json",
            "parse": "data[].{body,author,score,parent_id,created_utc}",
            "source": "https://arctic-shift.photon-reddit.com/api/comments/search",
            "evidence": ("probe 2026-12-11: 200 rows=3 after a 5 s pause; back-to-back calls "
                         "get 422 'Timeout. Maybe slow down a bit' - pace it"),
            "checked_at": CHECKED_AT, "confidence": "verified",
            "note": "link_id 用不带 t3_ 前缀的 id; 每 5 s 一次可稳定通过",
            "probe": {"needles": ['"data"'], "min_bytes": 200},
        },
        {
            "level": 3, "name": "reddit_arctic_comments_tree",
            "url": ("https://arctic-shift.photon-reddit.com/api/comments/tree"
                    "?link_id={post_id}&limit={limit}"),
            "method": "GET",
            "headers": {"Referer": "https://arctic-shift.photon-reddit.com/"},
            "needs": ["post_id", "limit"], "serves": ["comments"], "returns": "json",
            "parse": "nested data[].{body,replies[]}",
            "source": "https://arctic-shift.photon-reddit.com/api/comments/tree",
            "evidence": "probe 2026-12-11: 200, 99856 B, 3 top rows (two t1 nodes + one more cursor), first body=Neoliberalism. with 2 nested replies, after the required 5 s pause",
            "checked_at": CHECKED_AT, "confidence": "verified",
            "probe": {"needles": ['"data"'], "min_bytes": 200},
        },
        {
            "level": 4, "name": "reddit_shreddit_comments",
            "url": "https://www.reddit.com/svc/shreddit/comments/r/{subreddit}/t3_{post_id}",
            "method": "GET",
            "headers": {"Referer": "https://www.reddit.com/r/{subreddit}/comments/{post_id}/"},
            "needs": ["subreddit", "post_id"], "serves": ["comments"], "returns": "html",
            "parse": "<shreddit-comment> custom elements with slot=\"comment\" text",
            "source": "https://www.reddit.com/svc/shreddit/comments/r/technology/t3_1xtzyoo",
            "evidence": "probe 2026-12-11: 403, 189906 B reddit block page with 0 shreddit-comment - the route answered 200 earlier today, then rate-limited the repeat",
            "checked_at": CHECKED_AT, "confidence": "likely",
            "kernel_route": "reddit_shreddit",
            "probe": {"needles": ["shreddit-comment"], "min_bytes": 3000},
        },
        {
            "level": 5, "name": "reddit_old_json",
            "url": "https://old.reddit.com/r/{subreddit}/.json?limit={limit}",
            "method": "GET",
            "headers": {"Referer": "https://old.reddit.com/r/{subreddit}/"},
            "needs": ["subreddit", "limit", "proxy_egress"], "serves": ["text"],
            "returns": "json",
            "parse": "data.children[].data.{title,selftext,score}",
            "source": "https://old.reddit.com/r/technology/.json",
            "evidence": "probe 2026-12-11: 200 but 339996 B of HTML titled 欢迎使用 Reddit - the edge refuses anonymous JSON from this egress, 0 children",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "kernel_route": "reddit_public_json",
            "probe": {"needles": ['"children"'], "min_bytes": 200},
        },
    ],
    # ---------------------------------------------------------------- instagram
    "instagram": [
        {
            "level": 1, "name": "ig_embed_captioned",
            "url": "https://www.instagram.com/p/{shortcode}/embed/captioned/",
            "method": "GET",
            "headers": {"Referer": "https://www.instagram.com/"},
            "needs": ["shortcode"], "serves": ["text"], "returns": "html",
            "parse": ("embedded JSON in the embed HTML: edge_media_to_caption.edges[0].node.text "
                      "or \"caption\":\"...\" plus owner username"),
            "source": "https://www.instagram.com/p/DfajF1zvsbl/embed/captioned/",
            "evidence": "probe 2026-12-11: 200, 634424 B but caption=0, username=0, og:description=0 - the embed is the login shell, 0 caption JSON",
            "checked_at": CHECKED_AT, "confidence": "likely",
            "kernel_route": "instagram_embed",
            "probe": {"needles": ["Caption"], "min_bytes": 5000},
        },
        {
            "level": 2, "name": "ig_web_profile_info",
            "url": "https://i.instagram.com/api/v1/users/web_profile_info/?username={username}",
            "method": "GET",
            "headers": {"Referer": "https://www.instagram.com/{username}/",
                        "x-ig-app-id": "936619743392459",
                        "x-ig-www-claim": "0",
                        "x-requested-with": "XMLHttpRequest",
                        "Origin": "https://www.instagram.com"},
            "needs": ["username"], "serves": ["text"], "returns": "json",
            "parse": "data.user.{biography,follower_count,edge_owner_to_timeline_media.edges[]}",
            "source": "https://i.instagram.com/api/v1/users/web_profile_info/",
            "evidence": "probe 2026-12-11: 404, 20445 B HTML login shell even with x-ig-app-id 936619743392459 and x-ig-www-claim 0",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "kernel_route": "instagram_profile",
            "note": "x-ig-app-id 936619743392459 是 Instagram Web 自己的 app id, 仍是必需 header",
            "probe": {"needles": ['"data"'], "min_bytes": 300},
        },
        {
            "level": 3, "name": "ig_graphql_docid",
            "url": "https://www.instagram.com/graphql/query/?doc_id={doc_id}&variables={variables}",
            "method": "GET",
            "headers": {"Referer": "https://www.instagram.com/p/{shortcode}/",
                        "x-ig-app-id": "936619743392459",
                        "x-requested-with": "XMLHttpRequest"},
            "needs": ["doc_id", "variables", "shortcode"], "serves": ["comments"],
            "returns": "json",
            "parse": "data.shortcode_media.edge_media_to_parent_comment.edges[].node",
            "source": "https://www.instagram.com/graphql/query/",
            "evidence": "probe 2026-12-11: 400, 108 B message=invalid request, errors severity=CRITICAL with an empty doc_id - a parameter gap rather than a wall, 0 comments",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "kernel_route": "instagram_graphql",
            "note": ("doc_id 会换: 抓 /static/bundles/*.js 搜 'PolarisPostCommentsPaginationQuery' "
                     "等 operationName 旁的 doc_id 数字, 或浏览器 HAR 里抄一个当次值"),
            "probe": {"needles": ['"data"'], "min_bytes": 300},
        },
    ],
    # ---------------------------------------------------------------- tiktok
    "tiktok": [
        {
            "level": 1, "name": "tiktok_oembed",
            "url": "https://www.tiktok.com/oembed?url=https://www.tiktok.com/@{username}/video/{video_id}",
            "method": "GET",
            "headers": {"Referer": "https://www.tiktok.com/"},
            "needs": ["username", "video_id"], "serves": ["text"], "returns": "json",
            "parse": "{title,author_name,author_url,thumbnail_url,html}",
            "source": "https://www.tiktok.com/oembed",
            "evidence": "probe 2026-12-11: 200, 542 B, keys are version/type/width/height/html/thumbnail_* only - the iframe shell proves the video exists, title and author_name are gone",
            "checked_at": CHECKED_AT, "confidence": "likely",
            "note": "只给标题/作者/封面的时代过去了 - 现在匿名只回播放器 iframe 壳",
            "probe": {"needles": ["provider_name"], "min_bytes": 100},
        },
        {
            "level": 2, "name": "tiktok_embed_v2",
            "url": "https://www.tiktok.com/embed/v2/{video_id}",
            "method": "GET",
            "headers": {"Referer": "https://www.tiktok.com/"},
            "needs": ["video_id"], "serves": ["text"], "returns": "html",
            "parse": "__UNIVERSAL_DATA_FOR_REHYDRATION__ -> webapp.video-detail.itemInfo",
            "source": "https://www.tiktok.com/embed/v2/7106594312292453675",
            "evidence": "probe 2026-12-11: 200, 38894 B of player JS with 0 __UNIVERSAL_DATA_FOR_REHYDRATION__ and 0 itemList",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "probe": {"needles": ["__UNIVERSAL_DATA_FOR_REHYDRATION__"], "min_bytes": 5000},
        },
        {
            "level": 2, "name": "tiktok_video_page_ssr",
            "url": "https://www.tiktok.com/@{username}/video/{video_id}",
            "method": "GET",
            "headers": {"Referer": "https://www.tiktok.com/"},
            "needs": ["username", "video_id"], "serves": ["text"], "returns": "html",
            "parse": "__UNIVERSAL_DATA_FOR_REHYDRATION__ -> webapp.video-detail.itemInfo",
            "source": "https://www.tiktok.com/@tiktok/video/7106594312292453675",
            "evidence": "probe 2026-12-11: 200, 1485 B verify/captcha shell, 0 rehydration payload",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "kernel_route": "tiktok_video_page",
            "probe": {"needles": ["__UNIVERSAL_DATA_FOR_REHYDRATION__"], "min_bytes": 5000},
        },
        {
            "level": 3, "name": "tiktok_post_item_list",
            "url": ("https://www.tiktok.com/api/post/item_list/?aid=1988&count={count}"
                    "&cursor={cursor}&device_platform=web_pc&msToken={ms_token}&X-Bogus={x_bogus}"),
            "method": "GET",
            "headers": {"Referer": "https://www.tiktok.com/",
                        "User-Agent": BROWSER_UA},
            "needs": ["count", "cursor", "ms_token", "x_bogus", "js_runtime", "browser_sign_replay"],
            "serves": ["text"], "returns": "json",
            "parse": "itemList[].{desc,author.uniqueId,stats.{diggCount,commentCount}}",
            "source": "https://www.tiktok.com/api/post/item_list/",
            "evidence": "probe 2026-12-11: 200 with a 0-byte body when msToken/X-Bogus are blank - the signature failure is silent",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "kernel_route": "tiktok_item_list",
            "note": ("顺序: GET / 拿 ttwid cookie -> msToken (首页 JS 或 /api/... 响应) -> "
                     "X-Bogus 由 webmssdk.js 用 URL+UA 生成; X-Gnarly 是更新的同类参数"),
            "probe": {"needles": ["itemList"], "min_bytes": 200},
        },
        {
            "level": 4, "name": "tiktok_comment_list",
            "url": ("https://www.tiktok.com/api/comment/list/?aweme_id={video_id}"
                    "&count={count}&cursor={cursor}&msToken={ms_token}&X-Bogus={x_bogus}"),
            "method": "GET",
            "headers": {"Referer": "https://www.tiktok.com/"},
            "needs": ["video_id", "count", "cursor", "ms_token", "x_bogus", "js_runtime", "browser_sign_replay"],
            "serves": ["comments"], "returns": "json",
            "parse": "comments[].{text,user.unique_id,digg_count}, has_more, cursor",
            "source": "https://www.tiktok.com/api/comment/list/",
            "evidence": "probe 2026-12-11: 200, 91 B, status_code=5, log_pb.impr_id=2026121107540519AC1A0EBA884232A160 - the explicit signature-required answer",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "kernel_route": "tiktok_comment_list",
            "probe": {"needles": ['"comments"'], "min_bytes": 200},
        },
        {
            "level": 5, "name": "tiktok_browser_x_bogus",
            "url": "https://www.tiktok.com/@{username}/video/{video_id}",
            "method": "GET",
            "headers": {"Referer": "https://www.tiktok.com/"},
            "needs": ["username", "video_id", "browser", "js_runtime"],
            "serves": ["text", "comments"], "returns": "json",
            "parse": ("Playwright: load the video page so ttwid + msToken exist, run the "
                      "page's webmssdk signer for X-Bogus (X-Gnarly on newer builds), then "
                      "replay /api/post/item_list/ and /api/comment/list/"),
            "source": "https://www.tiktok.com/@tiktok/video/7106594312292453675",
            "evidence": "probe 2026-12-11: 200, 1485 B captcha shell; no browser runtime, so X-Bogus was never signed",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "note": "顺序: ttwid cookie -> msToken -> X-Bogus/X-Gnarly -> 业务接口",
            "probe": {"needles": ["itemList"], "min_bytes": 200},
        },
    ],
    # ---------------------------------------------------------------- wechat
    "wechat": [
        {
            "level": 1, "name": "wechat_mp_short_link",
            "url": "https://mp.weixin.qq.com/s/{short_id}",
            "method": "GET",
            "headers": {"Referer": "https://mp.weixin.qq.com/"},
            "needs": ["short_id"], "serves": ["text"], "returns": "html",
            "parse": ("<div id=\"js_content\"> 正文 HTML; "
                      "var msg_title / nickname / ct / __biz / mid / idx / sn / pass_ticket"),
            "source": "https://mp.weixin.qq.com/s/hz9JXtJeUPRfUGzfD-pZuA",
            "evidence": ("probe 2026-12-11: 200, ~1.5 MB page, js_content div at byte 1183688, "
                         "carries var biz/mid/sn/idx + pass_ticket slot"),
            "checked_at": CHECKED_AT, "confidence": "verified",
            "kernel_route": "wechat_mp_direct",
            "note": "短链 /s/<hash> 才是匿名可读的那一扇门; 参数式 /s?__biz= 见下一级",
            "probe": {"needles": ['js_content'], "min_bytes": 5000},
        },
        {
            "level": 2, "name": "wechat_mp_article_by_biz",
            "url": "https://mp.weixin.qq.com/s?__biz={biz}&mid={mid}&idx={idx}&sn={sn}",
            "method": "GET",
            "headers": {"Referer": "https://mp.weixin.qq.com/"},
            "needs": ["biz", "mid", "idx", "sn", "chksm"], "serves": ["text"], "returns": "html",
            "parse": "same js_content div as the short link (when the shell resolves)",
            "source": "https://mp.weixin.qq.com/s?__biz={biz}&mid={mid}&idx={idx}&sn={sn}",
            "evidence": "probe 2026-12-11: the rung's own URL returns 200/17697 B with 0 js_content; the same biz/mid/idx/sn plus chksm=c03ba601f74c2f177e075bf9eedc1279f442136a1b679d0c47e71fec458 and scene=27 returns 200/4903599 B with js_content x17 - what is missing is a parameter this template cannot carry",
            "checked_at": CHECKED_AT, "confidence": "likely",
            "note": "缺 chksm/scene 时只回壳页; 有完整分享参数时等价于短链",
            "probe": {"needles": ['js_content'], "min_bytes": 5000},
        },
        {
            "level": 2, "name": "wechat_mp_appmsg_comment",
            "url": ("https://mp.weixin.qq.com/mp/appmsg_comment?action=getcomment"
                    "&__biz={biz}&appmsgid={mid}&idx={idx}&comment_id={comment_id}"
                    "&offset={offset}&limit={limit}&f=json"),
            "method": "GET",
            "headers": {"Referer": "https://mp.weixin.qq.com/s?__biz={biz}&mid={mid}&idx={idx}"},
            "needs": ["biz", "mid", "idx", "comment_id", "session"], "serves": ["comments"],
            "returns": "json",
            "parse": "elected_comment[].{content,nick_name,like_num}, continue_flag",
            "source": "https://mp.weixin.qq.com/mp/appmsg_comment",
            "evidence": "probe 2026-12-11: 200, 111 B body base_resp.ret=-3 errmsg=no session cookie_count=0 - the endpoint speaks JSON, a WeChat session is the gate",
            "checked_at": CHECKED_AT, "confidence": "likely",
            "kernel_route": "wechat_mp_comments",
            "probe": {"needles": ["elected_comment"], "min_bytes": 200},
        },
        {
            "level": 3, "name": "wechat_mp_getappmsgext",
            "url": ("https://mp.weixin.qq.com/mp/getappmsgext?f=json&mock=&uin=&key="
                    "&pass_ticket={pass_ticket}&wxtoken=&devicetype=&clientversion="
                    "&__biz={biz}&appmsg_token={appmsg_token}&x5=0"),
            "method": "POST",
            "headers": {"Referer": "https://mp.weixin.qq.com/s?__biz={biz}&mid={mid}&idx={idx}",
                        "Content-Type": "application/x-www-form-urlencoded",
                        "X-Requested-With": "XMLHttpRequest"},
            "needs": ["biz", "pass_ticket", "appmsg_token", "session"],
            "serves": ["comments"], "returns": "json",
            "parse": "appmsgstat.{read_num,like_num,old_like_num}, comment_count",
            "source": "https://mp.weixin.qq.com/mp/getappmsgext",
            "evidence": "probe 2026-12-11: 200, 45 B body base_resp.exportkey_token empty ret=-2 - an anonymous empty pass_ticket/appmsg_token is rejected",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "kernel_route": "wechat_mp_comments",
            "note": "body 需带 comment_id/proc_idx 等表单字段; 纯匿名拿不到 pass_ticket",
            "probe": {"needles": ["appmsgstat"], "min_bytes": 100},
        },
        {
            "level": 3, "name": "wechat_sogou_search",
            "url": "https://weixin.sogou.com/weixin?type=2&query={query}&page={page}",
            "method": "GET",
            "headers": {"Referer": "https://weixin.sogou.com/"},
            "needs": ["query"], "serves": ["search"], "returns": "html",
            "parse": "ul.news-list li -> h3 a[href] (跳转链) + .txt-info",
            "source": "https://weixin.sogou.com/weixin?type=2&query=%E4%BA%BA%E5%B7%A5%E6%99%BA%E8%83%BD",
            "evidence": "probe 2026-12-11: 200 with a 0-byte text/plain body - that is the antip answer, not a page",
            "checked_at": CHECKED_AT, "confidence": "hypothesis",
            "kernel_route": "wechat_search_sogou",
            "note": ("antip 现状: 无 SNUID/SUV cookie 时直接空响应; "
                     "要过需先 GET / 拿 SNUID, 再带 SUV/SNUID 请求, 且高频会跳 antispider 验证码"),
            "probe": {"needles": ["news-list"], "min_bytes": 1000},
        },
    ],
}


# ---------------------------------------------------------------------------
# lookups
# ---------------------------------------------------------------------------

def all_endpoints() -> list[dict]:
    """Every rung, with its platform attached (stable order: table order)."""
    rows: list[dict] = []
    for platform, rungs in ENDPOINTS.items():
        for rung in rungs:
            row = dict(rung)
            row["platform"] = platform
            rows.append(row)
    return rows


def endpoint_names() -> list[str]:
    return [row["name"] for row in all_endpoints()]


def get_endpoint(name: str) -> dict | None:
    """Look a rung up by name (platform-agnostic)."""
    wanted = str(name or "").strip()
    if not wanted:
        return None
    for row in all_endpoints():
        if row["name"] == wanted:
            return row
    return None


def _need_rank(rung: dict, need: str) -> int:
    if need in ("", "auto"):
        return 0
    serves = rung.get("serves") or []
    if need in serves:
        return 0
    if need == "text" and "text" in serves:
        return 0
    return 1


def endpoint_chain(platform: str, need: str = "auto") -> list[dict]:
    """Ordered rungs for one platform: cheapest first, then need-relevant first.

    Returns ``[]`` for an unknown platform or one without a table, so callers can
    fall back to their own static chain without special-casing.
    """
    key = canonical_platform(platform)
    if not key or key not in ENDPOINTS:
        return []
    need = (need or "auto").strip().lower()
    rungs = [dict(rung) for rung in ENDPOINTS[key]]
    rungs.sort(key=lambda r: (_need_rank(r, need), int(r.get("level") or 99)))
    for rung in rungs:
        rung["platform"] = key
    return rungs


# ---------------------------------------------------------------------------
# probing
# ---------------------------------------------------------------------------

def _fill(template: str, params: dict) -> tuple[str, list[str]]:
    """Format a URL template; values are percent-encoded for query use."""
    missing: list[str] = []
    out = str(template or "")
    for key in re.findall(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}", out):
        if key not in params or params[key] is None:
            missing.append(key)
            continue
        out = out.replace("{" + key + "}", urllib.parse.quote(str(params[key]), safe=""))
    return out, sorted(set(missing))


def _decode(body: bytes, content_type: str = "") -> str:
    match = re.search(r"charset=([\w\-]+)", content_type or "", re.I)
    for encoding in ([match.group(1)] if match else []) + ["utf-8", "gb18030", "latin-1"]:
        try:
            return body.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            continue
    return body.decode("utf-8", "replace")


def _http(method: str, url: str, *, headers: dict, data: bytes | None,
          timeout: float, proxy: str | None, max_bytes: int = 4_000_000) -> dict:
    """One request; never raises. Same shape the kernel uses for its attempts."""
    merged = dict(DEFAULT_HEADERS)
    merged.update({k: v for k, v in (headers or {}).items() if v})
    opener = urllib.request.build_opener()
    if proxy:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    started = time.monotonic()
    status = None
    text = ""
    error = ""
    error_kind = ""
    final_url = url
    try:
        request = urllib.request.Request(url, headers=merged, data=data,
                                         method=(method or "GET").upper())
        with opener.open(request, timeout=timeout) as response:
            status = getattr(response, "status", None) or 200
            final_url = response.geturl()
            raw = response.read(max_bytes)
            encoding = (response.headers.get("Content-Encoding") or "").lower()
            if encoding == "gzip":
                try:
                    raw = gzip.decompress(raw)
                except OSError:
                    pass
            elif encoding == "deflate":
                try:
                    raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                except zlib.error:
                    pass
            text = _decode(raw, response.headers.get("Content-Type", "") or "")
    except urllib.error.HTTPError as exc:
        status = exc.code
        error = f"HTTP {exc.code}"
        try:
            text = _decode(exc.read() or b"", (exc.headers or {}).get("Content-Type", ""))
        except Exception:  # noqa: BLE001 - body already consumed
            text = ""
        if exc.code in (401, 403, 406, 412, 429, 461):
            error_kind = "signature_or_wall"
    except (urllib.error.URLError, OSError, ValueError, RuntimeError) as exc:
        error = f"{type(exc).__name__}: {exc}"[:300]
        lowered = error.lower()
        for marker, kind in (("name or service not known", "dns_fail"),
                             ("nodename nor servname", "dns_fail"),
                             ("getaddrinfo", "dns_fail"),
                             ("certificate", "tls_error"),
                             ("ssl", "tls_error"),
                             ("timed out", "timeout"),
                             ("timeout", "timeout"),
                             ("refused", "connect_refused"),
                             ("reset", "connect_reset")):
            if marker in lowered:
                error_kind = kind
                break
        else:
            error_kind = "unreachable"
    return {
        "status": status, "text": text, "error": error, "error_kind": error_kind,
        "final_url": final_url, "bytes": len(text),
        "ms": int((time.monotonic() - started) * 1000),
    }


def _judge(ep: dict, got: dict) -> tuple[bool, str]:
    text = got.get("text") or ""
    status = got.get("status")
    spec = ep.get("probe") or {}
    min_bytes = int(spec.get("min_bytes") or 1)
    needles = list(spec.get("needles") or [])
    url_needles = spec.get("final_url_contains") or []
    if isinstance(url_needles, str):
        url_needles = [url_needles]
    url_pattern = spec.get("final_url_regex") or ""
    if got.get("error") and status is None:
        return False, got.get("error") or "network_error"
    if status is not None and not (200 <= status < 300):
        return False, got.get("error") or f"status {status}"
    if len(text) < min_bytes:
        return False, f"too_small({len(text)}<{min_bytes})"
    for needle in needles:
        if needle not in text:
            return False, f"marker_missing({needle})"
    final = str(got.get("final_url") or "")
    for needle in url_needles:
        if needle not in final:
            return False, f"final_url_missing({needle})"
    if url_pattern and not re.search(url_pattern, final):
        return False, f"final_url_mismatch({url_pattern})"
    return True, ""


def probe_endpoint(name: str, *, params: dict | None = None, timeout: float = 20.0,
                   proxy: str | None = None, headers: dict | None = None,
                   body: dict | None = None) -> dict:
    """Call one rung once and say what came back.

    Returns ``{ok, status, sample_len, error, confidence_after, ...}``. This is a
    read-only GET/POST: no cookie is harvested, no credential is used.

    ``params`` fills the URL template (values are percent-encoded). ``body`` is
    sent as JSON for POST rungs. ``headers`` overrides the rung's own headers
    (e.g. inject a cookie minted by a previous rung).
    """
    ep = get_endpoint(name)
    result = {"name": name, "ok": False, "status": None, "sample_len": 0,
              "error": "", "confidence_after": "hypothesis", "confidence": "",
              "level": None, "platform": "", "method": "", "url": "", "error_kind": "",
              "ms": 0, "via": "probe"}
    if not ep:
        result["error"] = f"unknown_endpoint:{name}"
        return result
    result.update(confidence=ep.get("confidence", ""), level=ep.get("level"),
                  platform=ep.get("platform", ""), method=ep.get("method", "GET"))
    merged_params = dict(params or {})
    url, missing = _fill(ep.get("url", ""), merged_params)
    result["url"] = url
    if missing:
        result["error"] = "missing_param:" + ",".join(missing)
        result["needs"] = missing
        return result
    send_headers = dict(ep.get("headers") or {})
    if headers:
        send_headers.update(headers)
    # header templates may reference the same params (Referer: .../video/{bvid})
    for key, value in list(send_headers.items()):
        if isinstance(value, str):
            send_headers[key] = _fill(value, merged_params)[0]
    data = None
    method = (ep.get("method") or "GET").upper()
    if body is not None and method != "GET":
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    got = _http(method, url, headers=send_headers, data=data, timeout=timeout,
                proxy=proxy)
    ok, why = _judge(ep, got)
    sample = got.get("text") or ""
    result.update(ok=ok, status=got.get("status"), sample_len=len(sample),
                  error="" if ok else why, ms=got.get("ms", 0),
                  error_kind=got.get("error_kind", ""), final_url=got.get("final_url", url),
                  sample=sample[:400])
    if ok:
        result["confidence_after"] = "verified"
    elif got.get("status") is None:
        # never reached the host: the rung's own claim is unchanged, but unproven
        result["confidence_after"] = "hypothesis" if ep.get("confidence") == "verified" else ep.get("confidence", "hypothesis")
    elif got.get("status") in (401, 403, 406, 412, 429, 461):
        result["confidence_after"] = "hypothesis"
    elif got.get("status") == 404:
        result["confidence_after"] = "hypothesis"
    else:
        result["confidence_after"] = "likely"
    return result


def probe_platform(platform: str, need: str = "auto", *, timeout: float = 20.0,
                   proxy: str | None = None, max_rungs: int = 4,
                   params: dict | None = None) -> dict:
    """Walk the chain until one rung answers; returns the trace either way."""
    chain = endpoint_chain(platform, need)
    rows: list[dict] = []
    winner = ""
    for ep in chain[:max(1, int(max_rungs))]:
        row = probe_endpoint(ep["name"], params=params, timeout=timeout, proxy=proxy)
        rows.append(row)
        if row["ok"]:
            winner = ep["name"]
            break
    return {"platform": canonical_platform(platform) or platform, "need": need,
            "winner": winner, "attempts": rows,
            "ok": bool(winner), "tried": len(rows)}


def summary() -> dict:
    """Counts per confidence, for the CLI/report to quote instead of hand-waving."""
    rows = all_endpoints()
    counts = {level: 0 for level in CONFIDENCES}
    for row in rows:
        counts[row.get("confidence", "hypothesis")] = counts.get(
            row.get("confidence", "hypothesis"), 0) + 1
    per_platform = {}
    for platform, rungs in ENDPOINTS.items():
        per_platform[platform] = {
            "rungs": len(rungs),
            "levels": sorted({r.get("level") for r in rungs}),
            "verified": sum(1 for r in rungs if r.get("confidence") == "verified"),
            "likely": sum(1 for r in rungs if r.get("confidence") == "likely"),
            "hypothesis": sum(1 for r in rungs if r.get("confidence") == "hypothesis"),
        }
    return {"checked_at": CHECKED_AT, "platforms": len(ENDPOINTS), "rungs": len(rows),
            "confidence": counts, "per_platform": per_platform}
