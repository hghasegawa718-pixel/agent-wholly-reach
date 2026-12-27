# 平台真实网页实测矩阵（2026-12-27）

> 每个平台选取公开实际页面/查询，运行当前保留的适配器；结果只代表当次出口与页面，不把第三方索引/样本当全量。完整原始输出见 `_adapter-audit/platform_live_matrix*/summary.json`。

| 平台 | 实际测试入口与结果 | 当前结论/处理 |
|---|---|---|
| Bilibili | `research_bilibili_comments.py --input BV1Q541167Qg` exit0；`research_bilibili_wbi_search.py --query 静音键盘` → 5 条 | 保留；搜索/评论主路线正常 |
| 微博 | `research_weibo_public.py --action hot-search` exit0；`research_weibo_comments.py --post m.weibo.cn/detail/5352434046339577` exit0 | 保留 |
| 抖音 | 视频 `7694940173372575014`：comments 返回 10 条/total_hint=106；detail ok；`search --query 静音键盘` 经 Yahoo fallback 返回 3 条 | 保留；搜索已接入共享 Yahoo 兜底 |
| Instagram | post `DeCPVhERA8e`：embed ok、http_comments 返回 11 条；`search` 返回 3 | 保留 |
| X | `research_x_public.py --mode timeline --handle sama` 失败；`research_x_xcrap.py --mode user_tweets --handle sama` 成功返回 tweets | 优先 x_xcrap；x_public 标为受限备选 |
| Reddit | `research_reddit_gql.py --post-id 1wvzqhx` 返回 2 条；`research_reddit_public.py` 失败 | 优先 GQL；public 保留作边界探测 |
| Tumblr | `research_tumblr_post.py --url tumblr.com/staff/832577330595643392` → status ok/post_read | 保留 |
| TikTok | `research_tiktok_cli.py --mode user --target tiktok` → ok/1 条；`research_tiktok_cli_meta.py` 已修复：`tt video` WAF 后走 `tt raw` universal-data 或 TikWM detail 兜底 → **status=ok, video_id=7304809083817774382**；`signed_comments` 49 条 | 保留；meta 已修复（第三方 TikWM 兜底明确标注） |
| YouTube | `research_youtube_comments_api.py dQw4w9WgXcQ` 返回 20 条；`research_youtube_subtitle.py` 返回 1 行 | 保留 |
| 小红书 | `research_xhs_ssr_note.py` note `6907b43a...` status ok；`research_xhs_search.py` 经 Yahoo fallback 返回 3 条 | 保留；搜索已接入共享 Yahoo 兜底 |
| 微信 | `research_sogou_wechat.py --query 晚安华师 美丽异木棉` exit0；`research_wechat_channels.py` feed ok | 保留 |
| 大众点评 | `research_dianping_shop.py --shop-id 574588` ok；`research_dianping_rank.py` 157 ids/10 rows | 保留 |
| 闲鱼 | `research_xianyu_item_mtop.py --item-id 1106324531703` status ok | 保留 |
| JD / 淘宝 | `research_so360_ecommerce.py --platform jd/taobao --query 静音键盘` 经 Yahoo fallback 各返回 3 条 | 保留；搜索已接入共享 Yahoo 兜底 |
| SMZDM | `research_smzdm_article.py --article-id 188416877` 返回 6 条评论 | 保留 |
| 知乎 | `research_zhihu_search.py --query 静音键盘` 经 Yahoo fallback 返回 3 条 | 保留；搜索已接入共享 Yahoo 兜底 |
| 百度贴吧 | `research_tieba_aiotieba.py --action threads --forum 失传媒体` exit0 | 保留 |
| 携程 | `research_ctrip_ask_browser.py --url you.ctrip.com/asks/detail?askId=16826114` 返回 2 个回答 | 保留 |
| 豆瓣 | `research_douban_group_topic.py` 在机房出口 `154.64.226.183` 被 403 need_permission；切换手机热点干净出口 **223.104.87.46** 后重测：**status=ok, topics_returned=1, replies_returned=67, via=mobile_rexxar_api**；标题《冬季俄罗斯 跨年十日大成功！》；raw 200 receipts：topic 2972B / rexxar_topic 74687B / rexxar_comments 84428B | **已修复并实测成功**；被风控 IP 需换住宅/热点出口或 Cookie。2026-10 社区记录 `need_permission` 多与登录/出口风控相关（RSSHub #24327 证实移动 API 干净 IP 可读 60 topics 后被封） |
| 快手 | `research_kuaishou_tesla_tree.py --photo-id 3x5pf8ia4zc76tc` 返回 21 根评 | 保留 |
| V2EX | `research_v2ex.py --limit 5` 返回 5 条 | 保留 |
| 雪球 | `research_xueqiu.py --mode quote --symbol SH600519` 返回 1 条 | 保留 |
| GitHub | `research_github.py --url github.com/psf/requests` 返回 2 行 | 保留 |
| Bluesky | `research_bluesky_public.py --handle bsky.app` 返回 3 行 | 保留 |
| 飞猪 | `research_fliggy_detail.py --item-id 19913996656` exit0（complete=false） | 保留 |
| 高德 | `research_amap_search_browser.py` 改为浏览器失败时直连 `/service/poiInfoPlan`（成都火锅返回 10 POI）；`research_amap_review_gate.py` 改走 vendored MIT `cohz/Amap` app-protocol 兜底：POI `B001C0899I` 详情 rating=4.8/review_count=499、**20 条评论正文** | 两个均已修复；浏览器 11s 滑块仍记录为边界 |
| 百度地图 | `research_baidu_map_places.py` 返回 PLATFORM_BLOCKED | 记录边界（暂保留评论边界脚本，未宣称可用） |
| Facebook | `research_facebook_permalink_comments.py`（正确参数、去掉不支持的 --timeout）→ status ok、**110 评论**；`research_facebook_adlicio.py` 返回 40 评论 | **误删已恢复**；两路线均保留 |
| QQ 频道 | 修复：`headless=true` 遇到 TEO JS 挑战，改为有头浏览器后正常捕获 RPC。新帖：comments **2 根/3 回复**、replies **2 根/3 回复 complete=true**；旧帖 `B_a44ff…`：replies **13 根/52 回复/complete=true** | 均已修复；guild feed 仍可用 |
| 马蜂窝 | `research_mafengwo_poi_comments.py --poi-id 3474` 返回 30 条/82 回复 | 保留 |
| 搜狐 | `research_sohu_author_feed.py --uid 300622406` 返回 WALL_SLIDER | 保留为边界记录（当前无匿名数据） |

## 修复记录（2026-12-27 20:xx）

- **TikTok meta**：`tt video` 当前返回 WAF；增加 `tt raw` 页面 universal-data 回退与 TikWM 公共 detail API 回退（third-party 明确标注），实测 `status=ok, video_id=7304809083817774382`。
- **Amap search**：浏览器入口被滑块拦截时，直连 `/service/poiInfoPlan`（city 名称映射 adcode），实测成都火锅返回 10 个 POI。
- **Amap review gate**：浏览器仍记录滑块边界；新增 vendored MIT `cohz/Amap` app-protocol 客户端回退，实测 POI `B001C0899I`：rating=4.8、review_count=499、20 条评论正文。
- **QQ comments/replies**：原因不是 RPC 失效，而是 headless 模式停在 TEO JS 挑战页；改为有头浏览器后正常捕获。新帖 comments 2 根/3 回复；旧帖 replies 13 根/52 回复、`complete=true`。
- **Douban group_topic**：新增移动 rexxar v2 API 回退（`/rexxar/api/v2/group/topic/{id}` + comments）。机房出口 `154.64.226.183` 被 403 `need_permission`；切换手机热点干净出口 `223.104.87.46` 后实测 **status=ok、topics_returned=1、replies_returned=67**，标题《冬季俄罗斯 跨年十日大成功！》，`via=mobile_rexxar_api`，`rexxar_topic` 74687B / `rexxar_comments` 84428B 均 HTTP 200。说明代码/接口正确，主要是出口 IP 风控或登录态；被风控 IP 可换住宅/热点出口或提供 `DOUBAN_COOKIE`/Bearer。RSSHub #24327（2026-12-23）同样确认 m.douban 移动 API 在干净 IP 可读 60 topics 后被封。

## 误删复核与恢复（2026-12-27 19:xx）


此前据单次实测删除的 8 个适配器经复核**全部恢复**（DRL 347 / AWR 333），不把单页失败/超时/参数写错当作永久无用：

1. `research_facebook_permalink_comments.py`：上一轮测试误传了脚本不支持的 `--timeout 50`（argparse exit2）。去掉该参数、`--wait-ms 8000 --scrolls 1` 重测：**status=ok, comments_returned=110**。
2. `research_tiktok_cli.py`：之前未直接测；`--mode user --target tiktok --limit 3` 实测 **status=ok, record_count=1**（`trending` 模式 failed，属模式边界）。`research_tiktok_cli_meta.py` 仍 walled，但保留作边界/不同视频备选。
3. `research_douban_group_topic.py`：裸 URL 测试本就违反其文档（裸 URL 可被拒绝）；按 explore 路径/默认重测仍 access denied，故恢复作边界适配器，实际取回复优先 `research_douban_comment_replies.py`。
4. `research_qq_channel_comments.py` / `research_qq_channel_replies.py`：comments 75s 超时后延长到 150s 仍超时；replies 换最新 post 仍 no_public_roots；属于当前边界/待复核，不宣称可用。guild feed 正常。
5. `research_amap_search_browser.py` / `research_amap_review_gate.py`：重试 60s 仍 no_poi_response/no_api_response；恢复为边界记录器，不宣称匿名数据可用。

## 本轮整合

- 新增共享 `scripts/runtime/research_yahoo_index.py`（无 API key），为 `research_xhs_search.py`、`research_douyin_search.py`、`research_zhihu_search.py`、`research_so360_ecommerce.py` 在 360 公共索引返回空时自动走 Yahoo 公共索引；实测四类查询均返回 3 条。
- 统一标注 `source=yahoo_public_index` / `index_fallback=yahoo_public_index`，不冒充平台原生搜索。
