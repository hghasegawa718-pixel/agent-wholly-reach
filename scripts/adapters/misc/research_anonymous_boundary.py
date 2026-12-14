"""Save reproducible anonymous boundary receipts for gated public sources.

For sources whose anonymous public route is blocked, this adapter performs one
ordinary unauthenticated request, saves a bounded response projection and a
typed classification. It never reads or stores cookies, tokens, login state or
browser profiles, and never solves a challenge. All results complete=false.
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
from typing import Any
from urllib.parse import quote
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-anonymous-boundary-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
SECRET = re.compile(r"(captchaSession|token|access_token|code|key)=([^&\"'\s]+)", re.I)

TARGETS: dict[str, dict[str, Any]] = {
    "kuaishou_graphql": {
        "url": "https://www.kuaishou.com/graphql", "method": "POST",
        "body": {"operationName": "visionVideoDetail",
                 "variables": {"photoId": "3xhq9m9pk6k9bt2", "page": "search"},
                 "query": "query visionVideoDetail($photoId: String, $page: String) { visionVideoDetail(photoId: $photoId, page: $page) { photo { photoId caption likeCount viewCount timestamp } } }"},
        "referer": "https://www.kuaishou.com/", "expect": "captcha_or_login_required",
    },
    "zhihu_api": {
        "url": "https://www.zhihu.com/api/v4/questions/26669773/answers?limit=5&offset=0",
        "referer": "https://www.zhihu.com/", "expect": "login_or_unhuman_verification",
    },
    "zhihu_circle": {
        "url": "https://www.zhihu.com/api/v4/circles", "referer": "https://www.zhihu.com/",
        "expect": "private_or_removed_endpoint",
    },
    "zhihu_salt": {
        "url": "https://www.zhihu.com/market/paid_column", "referer": "https://www.zhihu.com/",
        "expect": "paid_or_removed_endpoint",
    },
    "fliggy_home": {
        "url": "https://www.fliggy.com/", "referer": "https://www.fliggy.com/",
        "expect": "public_shell_only",
    },
    "qq_channel_post": {
        "url": "https://pd.qq.com/g/pd88785544/post/B_8cfd736a9b3a03001441152197653765090X60",
        "referer": "https://pd.qq.com/", "expect": "site_js_challenge_or_deleted_post",
    },
    "wechat_sogou_link": {
        "url": "https://weixin.sogou.com/antispider/?antip=wx_sh2",
        "referer": "https://weixin.sogou.com/", "expect": "article_link_antispider_verification",
    },
    "amap_search": {
        "url": "https://www.amap.com/search?query=%E7%81%AB%E9%94%85", "referer": "https://www.amap.com/",
        "expect": "cookie_probe_redirect",
    },
    "dianping_search": {
        "url": "https://www.dianping.com/search/keyword/1/0_%E7%81%AB%E9%94%85",
        "referer": "https://www.dianping.com/", "expect": "login_required",
    },
    "jd_comments": {
        "url": "https://api.m.jd.com/client.action?functionId=getCommentList&body="
               + quote('{"productId":"100012043978","pageNum":1,"pageSize":10}')
               + "&appid=item-v3&client=pc&clientVersion=1.0.0",
        "referer": "https://item.jd.com/100012043978.html", "expect": "no_access",
    },
    "xianyu_item": {
        "url": "https://www.goofish.com/item?id=843689572363",
        "referer": "https://www.goofish.com/", "expect": "login_or_risk_control",
    },
    "ctrip_travel": {
        "url": "https://you.ctrip.com/travels/", "referer": "https://you.ctrip.com/",
        "expect": "verification_redirect",
    },
    "mafengwo_note": {
        "url": "https://www.mafengwo.cn/i/24165566.html", "referer": "https://www.mafengwo.cn/",
        "expect": "verification",
    },
    "wechat_channels": {
        "url": "https://channels.weixin.qq.com/", "referer": "https://channels.weixin.qq.com/",
        "expect": "login_required",
    },
    "qq_channel": {
        "url": "https://qun.qq.com/qqweb/qunpro/share", "referer": "https://qun.qq.com/",
        "expect": "login_required",
    },
    "taobao_search": {
        "url": "https://s.taobao.com/search?q=%E5%85%85%E7%94%B5%E5%AE%9D",
        "referer": "https://www.taobao.com/", "expect": "login_required",
    },
    "zhihu_comment_api_v4": {
        "url": "https://www.zhihu.com/api/v4/questions/543841577/comments?limit=20&offset=0&order=normal",
        "referer": "https://www.zhihu.com/question/543841577", "expect": "api_http_403",
    },
    "jd_pc_comment_api_v2": {
        "url": "https://api.m.jd.com/?appid=item-v3&functionId=pc_club_productPageComments"
               "&client=pc&clientVersion=1.0.0&productId=100087971268&score=0"
               "&sortType=5&page=0&pageSize=10",
        "referer": "https://item.jd.com/100087971268.html",
        "expect": "api_http_403_frequency_control",
    },
    "dianping_mobile_review": {
        "url": "https://m.dianping.com/shop/G41gaJfqGBICtiVY/review_all",
        "referer": "https://m.dianping.com/", "expect": "verify_406",
    },
    "fliggy_item_page": {
        "url": "https://traveldetail.fliggy.com/item.htm?id=19913996656",
        "referer": "https://www.fliggy.com/",
        "expect": "public_shell_or_slider_verification",
    },
    "mafengwo_poi_page6": {
        "url": "https://pagelet.mafengwo.cn/poi/pagelet/poiCommentListApi?params="
               "%7B%22poi_id%22%3A%223474%22%2C%22page%22%3A6%2C%22just_comment%22%3A1%2C"
               "%22rank%22%3A%22latest%22%2C%22with_reply%22%3A%22true%22%7D",
        "referer": "https://www.mafengwo.cn/poi/3474.html",
        "expect": "five_page_anonymous_cap_or_empty_response",
    },
    "wechat_mp_comments": {
        "url": "https://mp.weixin.qq.com/mp/appmsg_comment?action=getcomment"
               "&__biz=MzAwMzgwMzI2NQ%3D%3D&appmsgid=2649531386&idx=1"
               "&comment_id=3307674723606134785&offset=0&limit=100&scene=0",
        "referer": "https://mp.weixin.qq.com/s/KzLooaRFzUFgdk4ezXDNlg",
        "expect": "verification_shell_even_with_public_comment_id",
    },
}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sanitize(value: str) -> str:
    return SECRET.sub(lambda m: m.group(1) + "=<redacted>", value or "")


def probe(target: dict[str, Any], proxy: str | None, timeout: int) -> dict[str, Any]:
    handlers = [ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    data = None
    headers = {"User-Agent": UA, "Referer": target.get("referer", ""),
               "Accept-Language": "zh-CN,zh;q=0.9"}
    if target.get("method") == "POST":
        data = json.dumps(target["body"], ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
        headers["Origin"] = "https://www.kuaishou.com"
    request = Request(target["url"], data=data, headers=headers,
                      method=target.get("method", "GET"))
    try:
        with build_opener(*handlers).open(request, timeout=timeout) as response:
            raw = response.read(200_001)
            return {"http_status": response.status, "location": sanitize(response.headers.get("Location") or ""),
                    "body": sanitize(raw[:200_000].decode("utf-8", "replace")), "error": None}
    except Exception as exc:
        status = getattr(exc, "code", None)
        location = ""
        try:
            location = sanitize(getattr(exc, "headers", {}).get("Location") or "")
        except Exception:
            pass
        return {"http_status": status, "location": location, "body": "",
                "error": type(exc).__name__}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, choices=sorted(TARGETS))
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    if args.proxy and not PROXY.fullmatch(args.proxy):
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "bad_proxy"}, ensure_ascii=True))
        return 2
    out = Path(args.output_dir).resolve()
    marker = out / "boundary-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    spec = TARGETS[args.target]
    result = probe(spec, args.proxy, args.timeout)
    body_path = out / "response.txt"
    body_path.write_text(result["body"], encoding="utf-8")
    receipt = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "target": args.target,
        "url": spec["url"].split("?")[0] + ("?<query redacted>" if "?" in spec["url"] else ""),
        "method": spec.get("method", "GET"), "expected_class": spec["expect"],
        "http_status": result["http_status"], "location": result["location"],
        "response_file": body_path.name, "response_bytes": len(result["body"].encode("utf-8")),
        "response_sha256": hashlib.sha256(result["body"].encode("utf-8")).hexdigest(),
        "error": result["error"], "complete": False, "authentication": "none",
        "cookies_read": False, "credential_values_persisted": False,
        "automatic_retries": 0,
        "limitations": [
            "One unauthenticated request only; no challenge solving, identity rotation or login.",
            "Response is a bounded projection with token-like query values redacted.",
            "A blocked anonymous request does not prove the content is unavailable to a logged-in user.",
        ],
    }
    marker.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: receipt[key] for key in (
        "schema", "target", "http_status", "expected_class", "error")}, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
