# 端点逐级实打报告 1813（platform_endpoints.py）

- 日期：`2026-12-11`（UTC+8 07:51–08:12 执行）
- 范围：`agent_wholly_reach/platform_endpoints.py` 里全部 **26 级 hypothesis + 12 级 likely = 38 级**
- 方式：`probe_endpoint` 同款调用（浏览器 UA + 端点自带 Referer + `Accept-Language: zh-CN`），单次 GET/POST，只读、匿名、无用户 cookie
- 节流：同域 ≥2 s；`arctic-shift.photon-reddit.com` 强制 ≥5 s（否则 422 Timeout）
- 真实 id 来源：微博 `mid=5374713757177168`（hotflow 拿评论 id）、知乎 `qid=2014397594542040051` / `aid=2050463219832164626`（仓库 `scripts/research_zhihu_answer_comments.py` 默认值）、小红书 `6aa0baa4000000002502d87e` / `6a9d0eb2000000002a024480` / `697cc945000000000a02cdad`、抖音 `aweme_id=7665930064613199114`、Reddit `1xtzyoo`(r/AskReddit)、TikTok `7106594312292453675`(@tiktok)、Instagram `DfajF1zvsbl`、X `1850867135897280708`、微信 `__biz=Mzg5Mjc3MjA5Nw==&mid=2247495239&idx=1&sn=52b10a8b3b86889cbbc177508273cf3c`
- 判定标准：`verified` = 2xx + 正文确有目标数据且条数 >0；`likely` = 可达、结构对、本次无数据；`hypothesis` = 仍无法判定；`dead` = 端点/实例已下线（保留 + `dead_reason`，不删）
- 总量：**60 级不变**，`verified 22→25` / `likely 12→9` / `hypothesis 26→26`

## 1. 逐级结论（38 级）

| 平台 | 级 | name | 原 | 新 | 实测证据（状态码 / 字节 / 条数 / 错误码原文） |
|---|---|---|---|---|---|
| weibo | 5 | weibo_m_weibo_hotflowchild | likely | **verified** | 200, 6677 B, ok=1, total_number=2, data[0]=id 5374796435030096「晚安」(rootid=5374713993106194) |
| weibo | 4 | weibo_ajax_statuses_mymblog | hypothesis | hypothesis | 403, 22 B, body `<h2>403 Forbidden</h2>`（带 visitor cookie 仍 403） |
| zhihu | 1 | zhihu_question_html | hypothesis | hypothesis | 403, 584 / 590 B, `<meta id="zh-zse-ck">`；换 iPhone UA 同样 403，0 `js-initialData` |
| zhihu | 2 | zhihu_api_question_answers | hypothesis | hypothesis | 403, 118 B, `code=40362`「您当前请求存在异常，暂时限制本次访问」 |
| zhihu | 3 | zhihu_api_answer_comments_tardis | hypothesis | **verified** | 200, 13825 B, `limit=20&offset=0` → **11 条评论**(totals=11)，`offset=5` → 4 条，`paging.next` 在；**只需 Tardis Referer，不需要 x-zse-96** |
| zhihu | 3 | zhihu_comment_v5_root | hypothesis | hypothesis | 403, 211 B, `code=40353`「请您登录后查看更多专业优质内容」`need_login=true` |
| zhihu | 4 | zhihu_jina_reader | hypothesis | hypothesis | 200 但 Final URL=`/account/unhuman?type=U4E3Z1`，584 B，0 正文 |
| zhihu | 5 | zhihu_browser_sign_replay | hypothesis | hypothesis | 底层页面 403/584 B，本机无浏览器运行时，未执行 |
| xiaohongshu | 1 | xhs_note_html_ssr | likely | likely | 200, 97013 B（3 个真实 note_id 同尺寸），`__INITIAL_STATE__` 在但 `"noteDetailMap":{}`，壳内 0 `noteId` / 0 `xsec_token` |
| xiaohongshu | 2 | xhs_feed_api | hypothesis | hypothesis | 406, 27 B, `code=-1 success=false`（带 JSON body，x-s 空） |
| xiaohongshu | 3 | xhs_comment_page | hypothesis | hypothesis | 406, 27 B, `code=-1`，同一道 x-s 墙 |
| xiaohongshu | 4 | xhs_jina_reader | likely | **hypothesis** | 200 但落地 `www.rednote.com/404`（`error_code=300031`），2 个真实 note_id 分别 696 / 2117 B，0 note 字段 |
| xiaohongshu | 5 | xhs_browser_sign_replay | hypothesis | hypothesis | 200, 97013 B 壳 + `noteDetailMap` 空；未铸 x-s/x-t，0 次回放 |
| douyin | 2 | douyin_share_router_data | likely | likely | 200, 65345 B, `_ROUTER_DATA`×1 但 `item_list=0` `desc=0` `play_addr=0` `vid=0` |
| douyin | 3 | douyin_web_aweme_detail | hypothesis | hypothesis | 403, 46 B 原文 `Blocked by ArgusSecurityPlugin Uifid Not Found` |
| douyin | 4 | douyin_web_comment_list | hypothesis | hypothesis | 200 但 **0 B 空体**（a_bogus 静默拒绝） |
| douyin | 6 | douyin_browser_a_bogus | hypothesis | hypothesis | 200, 72914 B 仅 jsvmprt 桩，body 空，0 `aweme_detail` |
| x | 4 | x_guest_activate | likely | likely | 403, 35 B `{"code":200,"message":"Forbidden."}`（Bearer 空）→ 端点可答，缺真 Bearer |
| x | 5 | x_tweetdetail_graphql | hypothesis | hypothesis | 403, **0 B**（bearer/guest token 双空） |
| x | 6 | x_nitter_rss | hypothesis | hypothesis **+dead** | xcancel 451「XCancel service is suspended」；tiekoetter 200/6785 B 机器人挑战；catsarch 429；anoxinon 429；privacyredirect 403；poast 网络不可达 |
| x | 7 | x_browser_graphql_replay | hypothesis | hypothesis | 200, 141111 B 状态页 HTML（`slippertopia`×48、0 `full_text`、1 处 `TweetDetail`），graphql 回放未执行 |
| reddit | 3 | reddit_arctic_comments_tree | likely | **verified** | 200, 99856 B, 3 条顶层（2×`t1` + 1×`more`），首条 body=`Neoliberalism.` 且带 2 条子回复（5 s 间隔） |
| reddit | 4 | reddit_shreddit_comments | likely | likely | 403, 189906 B 拦截页，0 `shreddit-comment`（当日早先 200，随后限流） |
| reddit | 5 | reddit_old_json | hypothesis | hypothesis | 200 但 339996 B HTML「欢迎使用 Reddit」，0 `children` |
| instagram | 1 | ig_embed_captioned | likely | likely | 200, 634424 B, `caption`=0 `username`=0 `og:description`=0（登录壳） |
| instagram | 2 | ig_web_profile_info | hypothesis | hypothesis | 404, 20445 B 登录壳（含 x-ig-app-id 936619743392459 / x-ig-www-claim 0） |
| instagram | 3 | ig_graphql_docid | hypothesis | hypothesis | 400, 108 B `{"message":"invalid request","errors":[{"severity":"CRITICAL"}]}`（doc_id 空 = 参数缺口，非墙） |
| tiktok | 1 | tiktok_oembed | likely | likely | 200, 542 B，仅 `version/type/width/height/html/thumbnail_*`，无 `title`/`author_name` |
| tiktok | 2 | tiktok_embed_v2 | hypothesis | hypothesis | 200, 38894 B 播放器 JS，0 `__UNIVERSAL_DATA_FOR_REHYDRATION__` / 0 `itemList` |
| tiktok | 2 | tiktok_video_page_ssr | hypothesis | hypothesis | 200, 1485 B 验证码壳，0 rehydration |
| tiktok | 3 | tiktok_post_item_list | hypothesis | hypothesis | 200，**0 B 空体**（msToken/X-Bogus 空时静默） |
| tiktok | 4 | tiktok_comment_list | hypothesis | hypothesis | 200, 91 B，`status_code=5`，`log_pb.impr_id=2026121107540519AC1A0EBA884232A160` |
| tiktok | 5 | tiktok_browser_x_bogus | hypothesis | hypothesis | 200, 1485 B 验证码壳，未签 X-Bogus |
| wechat | 2 | wechat_mp_article_by_biz | likely | likely | 模板 URL 200/17697 B 且 0 `js_content`；同参数补 `&chksm=c03ba601f74c2f177e075bf9eedc1279f442136a1b679d0c47e71fec458&scene=27` → 200/**4903599 B** 且 `js_content`×17 |
| wechat | 2 | wechat_mp_appmsg_comment | likely | likely | 200, 111 B `{"base_resp":{"ret":-3,"errmsg":"no session","cookie_count":0}}` |
| wechat | 3 | wechat_mp_getappmsgext | hypothesis | hypothesis | 200, 45 B `{"base_resp":{"exportkey_token":"","ret":-2}}` |
| wechat | 3 | wechat_sogou_search | hypothesis | hypothesis | 200 但 **0 B** text/plain（antip 空响应） |

## 2. 升级 / 降级统计

- **hypothesis → verified：1 级**
  - `zhihu_api_answer_comments_tardis`（v4 评论族匿名可读，11/11 条全拿到；此前写的「same 403 unhuman wall」是过期结论）
- **likely → verified：2 级**
  - `weibo_m_weibo_hotflowchild`（子评论真拿到）
  - `reddit_arctic_comments_tree`（嵌套树 + 子回复）
- **likely → hypothesis：1 级**
  - `xhs_jina_reader`（jina 出口落地 rednote 404，`error_code=300031`，2 个真实 id 全废）
- **新增 dead：1 级**
  - `x_nitter_rss`：`dead=true`。原因：2026-12-11 尝试 8 个实例——nitter.net 410 Gone、xcancel.com 451「service is suspended」、privacyredirect 403、catsarch/anoxinon 429、tiekoetter 200 但是 Anubis 机器人挑战、poast 网络不可达。**不是「本机网络问题」，是实例池已空**。
- 其余 34 级维持原级，但 `evidence` 全部换成当日状态码/字节数/错误码原文。

## 3. 只差签名（对接 sign_replay.py）

`needs` 里已补 `"browser_sign_replay"`，语义是「要跑页面自身 JS 取签名」，不是 Python 仿写：

| 平台 | 级别 | needs 里的签名 |
|---|---|---|
| xiaohongshu | `xhs_feed_api` | `x-s` / `x-t` / `x-s-common`（406 code=-1） |
| xiaohongshu | `xhs_comment_page` | `x-s` / `x-t`（406 code=-1） |
| douyin | `douyin_web_aweme_detail` | `a_bogus` + `s_v_web_id`（403 Argus Uifid Not Found） |
| douyin | `douyin_web_comment_list` | `a_bogus`（200 但 0 字节） |
| zhihu | `zhihu_api_question_answers` | `x-zse-96`（403 code=40362） |
| tiktok | `tiktok_post_item_list` | `X-Bogus` / `msToken`（200 但 0 字节） |
| tiktok | `tiktok_comment_list` | `X-Bogus`（200 `status_code=5`） |

纯浏览器级（不是签名参数，而是执行页面）：`xhs_browser_sign_replay`、`douyin_browser_a_bogus`、`tiktok_browser_x_bogus`、`zhihu_browser_sign_replay`、`x_browser_graphql_replay`——本机无 Playwright，未执行，保持 hypothesis。

## 4. 本轮新发现（比结论更重要）

1. **知乎 v4 答案评论匿名可读**：`GET /api/v4/answers/{aid}/comments?order=normal&limit=20&offset=0&status=open`，只带 `Referer: https://www.zhihu.com/tardis/landing/zm/ans/{aid}` 就回 11 条。v5 `comment_v5/.../root_comment` 是另一道门（`code=40353` 登录墙）。→ 结论：知乎不是「全站要签名」，是**按端点分**。
2. **微信参数式链接只缺 `chksm`**：同一个 biz/mid/idx/sn，加 `chksm`+`scene=27` 从 17 KB 壳变 4.9 MB 正文。当前 URL 模板装不下 `chksm`（模板不可改），故留 `likely` + `needs` 补 `chksm`；要真正打通需给模板加 `{chksm}` 占位（下一轮）。
3. **静默墙比 4xx 更难判**：抖音评论、TikTok item_list 都是 `200 + 0 字节`。用「HTTP 2xx 就 ok」的判据会把它们误判成可用——本表判定改成「2xx 且正文有目标数据」。
4. **`xhs_note_html_ssr` 的 needle 会骗人**：`noteDetailMap` 字样永远在壳里（`"noteDetailMap":{}`），所以 `probe.judge` 报 ok 而实际 0 条笔记。已降为 `likely`，不要按 judge=ok 当能力。
5. **测试断言过期**：`tests/test_platform_endpoints_1809.py::JS_RUNTIME_RUNGS` 原先把 `zhihu_api_answer_comments_tardis` 钉成「必须 js_runtime」，与当日实测矛盾（该断言同时禁止 verified）。已从该元组移除并留注释指向本文件；其余 9 条签名级断言不变。

## 5. 复现命令

```bash
# 单级
python -c "from agent_wholly_reach import platform_endpoints as pe; import json; \
print(json.dumps(pe.probe_endpoint('zhihu_api_answer_comments_tardis', \
params={'aid':'2050463219832164626','limit':'20','offset':'0'}), ensure_ascii=False)[:400])"

# 知乎 v4 评论（今日可读的形态）
curl -s 'https://www.zhihu.com/api/v4/answers/2050463219832164626/comments?order=normal&limit=20&offset=0&status=open' \
  -H 'Referer: https://www.zhihu.com/tardis/landing/zm/ans/2050463219832164626' \
  -H 'x-requested-with: XMLHttpRequest' -H 'User-Agent: Mozilla/5.0 ... Chrome/131.0.0.0'

# 微信参数式（必须带 chksm，否则只有壳）
curl -s 'https://mp.weixin.qq.com/s?__biz=Mzg5Mjc3MjA5Nw==&mid=2247495239&idx=1&sn=52b10a8b3b86889cbbc177508273cf3c&chksm=c03ba601f74c2f177e075bf9eedc1279f442136a1b679d0c47e71fec458&scene=27'
```

## 6. 测试

```
python -m pytest tests\test_platform_endpoints_1809.py -q          -> 37 passed
python -m pytest tests -q -k "bypass or endpoint or routes"       -> 109 passed, 919 deselected
```
