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
| TikTok | `research_tiktok_cli_meta.py` 返回 walled；`research_tiktok_signed_comments.py` 返回 49 条，`research_tiktok_comments.py` exit0 | 删除 CLI 两适配器，保留 signed/comments |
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
| 豆瓣 | `research_douban_group_topic.py` 失败；`research_douban_comment_replies.py` topic 506062472 返回 67 根/20 回复 | 删除 group_topic；保留 rexxar 回复适配器 |
| 快手 | `research_kuaishou_tesla_tree.py --photo-id 3x5pf8ia4zc76tc` 返回 21 根评 | 保留 |
| V2EX | `research_v2ex.py --limit 5` 返回 5 条 | 保留 |
| 雪球 | `research_xueqiu.py --mode quote --symbol SH600519` 返回 1 条 | 保留 |
| GitHub | `research_github.py --url github.com/psf/requests` 返回 2 行 | 保留 |
| Bluesky | `research_bluesky_public.py --handle bsky.app` 返回 3 行 | 保留 |
| 飞猪 | `research_fliggy_detail.py --item-id 19913996656` exit0（complete=false） | 保留 |
| 高德 | `research_amap_search_browser.py` / `research_amap_review_gate.py` 均 no_api_response | 删除两个 Amap 适配器 |
| 百度地图 | `research_baidu_map_places.py` 返回 PLATFORM_BLOCKED | 记录边界（暂保留评论边界脚本，未宣称可用） |
| Facebook | `research_facebook_permalink_comments.py` 失败；`research_facebook_adlicio.py` NASA post 返回 40 评论 | 删除 permalink；保留 Adlicio |
| QQ 频道 | `research_qq_channel.py` guild feed ok；comments timeout、replies no_public_roots | 删除 comments/replies，保留 feed |
| 马蜂窝 | `research_mafengwo_poi_comments.py --poi-id 3474` 返回 30 条/82 回复 | 保留 |
| 搜狐 | `research_sohu_author_feed.py --uid 300622406` 返回 WALL_SLIDER | 保留为边界记录（当前无匿名数据） |

## 本轮删除的“实测无用/被替代”适配器

1. `research_tiktok_cli.py`、`research_tiktok_cli_meta.py`（CLI WAF walled，signed/comments 可用）
2. `research_facebook_permalink_comments.py`（渲染失败，Adlicio 可用）
3. `research_douban_group_topic.py`（失败，comment_replies 可用）
4. `research_amap_search_browser.py`、`research_amap_review_gate.py`（均 no_api_response）
5. `research_qq_channel_comments.py`、`research_qq_channel_replies.py`（超时/no_public_roots，guild feed 可用）

## 本轮整合

- 新增共享 `scripts/runtime/research_yahoo_index.py`（无 API key），为 `research_xhs_search.py`、`research_douyin_search.py`、`research_zhihu_search.py`、`research_so360_ecommerce.py` 在 360 公共索引返回空时自动走 Yahoo 公共索引；实测四类查询均返回 3 条。
- 统一标注 `source=yahoo_public_index` / `index_fallback=yahoo_public_index`，不冒充平台原生搜索。
