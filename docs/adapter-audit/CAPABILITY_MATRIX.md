# 平台能力矩阵（2026-12-27 审计摘要；2026-12-30 清理注记）

> 本页为历史观测摘要；已删除 Firecrawl、Lightpanda、Camoufox、gallery-dl，当前工具与版本以 `RUNTIME_CRAWLER_GUIDE.md` 为准。

> 爬虫/浏览器/抓取的专项整合（CloakBrowser、Crawl4AI、Scrapling、Scrapy、Crawlee、curl-impersonate、MarkItDown 等随包 runtime；Firecrawl/Lightpanda/Camoufox 已移除）见 [`RUNTIME_CRAWLER_GUIDE.md`](RUNTIME_CRAWLER_GUIDE.md)。

> 只列本轮审计实际看到的验证路径/边界；完整每脚本字段与回执见 `groups/*.md`。`LIVE` 表示公开只读调用成功/有业务响应；`CLI_HELP/COMPILE/IMPORT/OFFLINE_TEST` 只证明可加载或离线可跑，不代表上游业务成功。

| 平台/层 | 当前已验证的主通道（审计记录） | 硬边界/不要误判 |
|---|---|---|
| B站 | 评论、弹幕、文章/动态、视频媒体适配器；详见组 A | 多数产物 `complete=false` 是有界样本；`--max-nodes` 不是网络预算 |
| 微博 | `research_weibo_search.py` 移动匿名搜索；评论/回复适配器；详见组 A | PC visitor 登录墙不是全站不可读 |
| 抖音 | `research_douyin_comments.py --cursor/--count`（本轮测 `cursor 0 count 10` 10 条、`cursor 10 count 10` 19 条、`total_hint=106`、`has_more=1`）；`research_douyin_comments_pages.py` 自动按 cursor 合并；v2 keyless child replies 实测成功；`research_douyin_detail.py` 分享页+浏览器 fallback | 0 评论视频不能判死工具；窗口重叠按 cid 去重；原生搜索匿名 `status_code=2483` |
| Instagram | `instagram_anon_pagination.mjs`（14 GraphQL+9 SSR）；`research_instagram_http_comments.py`（9 条）；`research_instagram_adlicio.py`（98 评论+38 回复，total_hint=15363）；`research_instagram_embed.py`；`research_instagram_loggedout_comments.py` 源码支持 `--limit` 多页 | 多路线结果都是样本；子回复完整树仍登录墙；游客 GraphQL 间歇截断，需重试并保留回执 |
| 小红书 | `research_xhs_browser.py`/`_dom_full`（10 根+7 回复，total_hint=424）；`research_xhs_notes.py`（1 篇）；`research_xhs_public.py`（feed 1 条）；`research_xhs_note_media.py`（1 视频/1 图/3 字幕） | 原生 `research_xhs_api.py`/`rednote_comments` 报 NeedVerifyError/captcha；SSR 可 no_note；无头模式评论可能为 0 |
| 微信文章 | `research_sogou_wechat.py` iweixin 页实测 55 条；`research_wechat_mp_article.py` 30711 字正文；`research_wechat_search_multi.py` fallback | 旧 `research_wechat_search.py` 0 字节，不能判死公众号搜索 |
| 微信视频号 | `research_wechat_channels.py` 1685B feed 描述；`research_wechat_channels_preview_api.py` metadata_read=true/comment_rows=0；DataXAPI free 另测首屏评论 | 匿名 preview 只有元数据；wxdl 客户端桥需本机微信会话；无进程时 `channels/available=false` |
| 大众点评 | `research_dianping_rank.py`（157 IDs/10 行）；`research_dianping_shop.py`（1000293082 店铺信息）；`research_dianping_reviews_index.py`（Yahoo 3 条摘要）；`research_dianping_review_boundary.py`（5 接口边界取证） | 实时完整评论仍需登录/滑块/H5guard；Yahoo 摘要不是完整评论；接口 404/403/50001 不是无内容 |
| 闲鱼 | `research_xianyu_item_mtop.py` 单品 ok；`research_xianyu_mcp.py` feed 2 条；suggest 可用（前轮）；`research_xianyu_recommend.mjs` 去 BOM 后 `ok:true` 但 cards=0（本轮审计） | 推荐流不能冒充关键词搜索；搜索会话过期/RGV587 边界未解决 |
| JD / SMZDM | `research_smzdm_search.py` 3 条；`research_smzdm_article.py` 数字 ID 得 6 评论；`research_smzdm_comments.py` 20 根/27 回复（root_hint=835，coverage_closed=false）；JD comment gate 记录登录门 | 字母 ID 可能失败；评论只是有界样本；JD 评论频控 |
| Reddit | `research_reddit_gql.py` 19/20；双档案 5 条；`research_redlib` 19 nodes | Arctic Shift 部分 301/500；官方实时树 403；匿名 GQL 有界 |
| Tumblr | canonical 路由/回复（84 replies）；30/31/32/35 等 live；RSS 403512B | 以组 D 报告为准；不外推全量 |
| TikTok | TikWM 5/5692；直接回复 20；出口 OK/JP；签名 API 50 根+20 回复 | 无效代理会使脚本抛错；出口被封禁时一切不可读；结果有界 |
| YouTube | Innertube 20/2464279；Invidious 直连 20 根；Piped 3 根；`youtube_transcript_api` 字幕成功 | Jina 可能 invalid_json；不同实例数量不同，不是全量 |
| Facebook/Douban/Kuaishou/Zhihu/Bluesky/GitHub/V2EX/雪球/携程/地图等 | 见组 F / E；组 F 有 31 条 live、13 个仅 CLI_HELP；组 E 有 37 LIVE、4 CLI_HELP、4 IMPORT/OFFLINE、8 OFFLINE_TEST | 仅 CLI_HELP/COMPILE 的脚本不能称业务成功；按报告逐项看 |
| 通用 runtime/浏览器/抓取 | CloakBrowser、Scrapling、公共浏览器/索引/批量抓取、PDF/视频等；组 H 30 个脚本有逐脚本 JSON 当前运行回执，12 个仅编译 | 运行时依赖缺失/超时是当前错误，不是“没有内容”；不要无预算大下载 |
| access/许可服务 | DataXAPI 免费导出/公开索引/官方 API 计划等；付费/凭据适配器已删除 | 缺凭据时 plan/dry-run 不等于已调用；不要发付费调用 |
| engine/tools/root | 研究引擎、台账、写稿、审计工具；组 G 全部 75 条当前回执覆盖 | 研究工具成功不等于平台取数成功；输出目录/状态文件按脚本契约使用 |
