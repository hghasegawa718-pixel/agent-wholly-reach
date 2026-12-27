# DRL/AWR 全量脚本审计目录（364/364）
审计时间：2026-12-27 16:56–17:55 Asia/Shanghai。依据：本轮逐脚本源码阅读 + 当前实测回执（LIVE/CLI_HELP/COMPILE/IMPORT/OFFLINE_TEST），未使用历史回执替代当前验证。未破解登录/付费/验证码；未修改 DRL/AWR 仓库。
总览：8 组报告完整覆盖 364/364，逐脚本当前实测证据在 `_adapter-audit/receipts/<组名>/`。
## 按平台/场景的正确组合搭配
| 场景 | 首选脚本与顺序 | 不要误判 |
|---|---|---|
| B站视频/弹幕/评论 | `research_bilibili_comments.py` 读评论；弹幕用 `research_bilibili_danmaku_meta.py` / `_xml.py` / `_bas_package.py` / `_segments.py` 后由 `_danmaku_union.py` 合并；大分层快照才用 `research_bilibili_all_layers.py` | `complete=false` 不等于失败；`--max-nodes` 只截输出不是网络预算 |
| 微博搜索/评论 | `research_weibo_search.py`（m.weibo.cn 匿名移动搜索）→ `research_weibo_comments.py` / 深层回复脚本 | 不要把 PC visitor 登录墙当全站不可读 |
| 抖音评论 | `research_douyin_comments.py --cursor 0 --count 50` → 把 `pagination.cursor` 传给下一窗；自动合并用 `research_douyin_comments_pages.py`；完整一层子回复用 `research_douyin_child_replies_sfkj.py` / `_complete_reply_tree.py` | 0 评论样本不等于适配器坏；窗口重叠按 cid 去重；原生搜索仍是 2483 |
| 抖音正文/详情 | `research_douyin_detail.py` 先试 `iesdouyin` 分享页 `_ROUTER_DATA`，失败再 CloakBrowser | 详情可读不代表搜索可读 |
| Instagram 评论 | `research_instagram_loggedout_comments.py --limit 500` 多页匿名 GraphQL；备选 `research_instagram_anon_comments.py`、`research_instagram_adlicio.py`、`research_instagram_http_comments.py`；首屏另可 DataXAPI free | 游客 GraphQL 间歇截断时重跑；不要拿一次 66 条当硬上限；子回复硬墙仍在 |
| Instagram 账号/主页/搜索 | `research_instagram_profile.py` 读公开 profile；`research_instagram_search.py` 走 Yahoo 公开索引；精确 joined_month 需 DataXAPI 或授权 | AgentReach 上游 User not found 不代表账号不存在 |
| 小红书笔记/评论/博主 | `research_xhs_search.py` 360 索引发现 → `research_xhs_public.py --mode note/user/feed`（可见窗口 `--show`）读正文/评论/博主资料；DataXAPI free 另读首屏一级评论 | 原生站内搜索仍需登录；无头模式评论为 0，可见窗口才有首屏评论 |
| 微信文章搜索 | `research_sogou_wechat.py`（iweixin 2026-12 优先）→ `research_wechat_search_multi.py` fallback | 旧 `research_wechat_search.py` 0 字节，不要用它判死公众号搜索 |
| 视频号评论 | `research_wechat_channels_dataxapi_free.py --mode browser`（AWR Scrapling real Chrome + `_cloudflare_solver`）拿首屏；`research_wechat_channels_wxdl.py`/`_wxdl_api.py` 需本机微信客户端桥 | 匿名 preview 仅元数据；无微信进程则 `channels/available=false` |
| 大众点评 | `research_dianping_rank.py` / `_shop.py` 读榜单与店铺；`research_dianping_reviews_index.py` 取 Yahoo 评论摘录；实时完整评论仍需登录/H5guard | Yahoo 摘录不是实时完整评论；crawl/认证脚本需登录 |
| 闲鱼 | `research_xianyu_mcp.py --mode feed/recommendations/suggest` 可用；`research_xianyu_item_mtop.py` 读单品；关键词搜索当前会话过期/RGV587 | 推荐流不能冒充搜索结果 |
| Reddit/Tumblr/TikTok/YouTube | 按组 D 报告：Reddit GQL/Redlib、TikTok TikWM/签名 API、Tumblr canonical、YouTube Innertube/Invidious/Piped/transcript | Arctic Shift 301/500、Jina invalid_json 是上游边界，不是无内容 |
| 通用运行时/浏览器/抓取 | `runtime/research_cloakbrowser.py`、`research_scrapling.py`、`research_public_browser.py`、`research_public_index.py`、`research_fetch_fallback.py` | CLI_HELP/COMPILE 只证明可加载，不等于上游业务成功 |
| 研究引擎/工具 | `tools/research_record.py`、`research_ledger.py`、`research_manuscript.py`、`engine/research_grounding_audit.py`、`research_comment_analytics.py` | 研究工具成功不等于平台取数成功 |

## 分组报告索引
- [A_bilibili_weibo.md](groups/A_bilibili_weibo.md)：44 个脚本逐项审计（类型/能力/边界/正确用法/当前实测/常见误判/依赖/组合）
- [B_douyin_instagram_x.md](groups/B_douyin_instagram_x.md)：48 个脚本逐项审计（类型/能力/边界/正确用法/当前实测/常见误判/依赖/组合）
- [C_wechat_xhs_dianping_xianyu_ecom.md](groups/C_wechat_xhs_dianping_xianyu_ecom.md)：41 个脚本逐项审计（类型/能力/边界/正确用法/当前实测/常见误判/依赖/组合）
- [D_reddit_tumblr_tiktok_youtube.md](groups/D_reddit_tumblr_tiktok_youtube.md)：44 个脚本逐项审计（类型/能力/边界/正确用法/当前实测/常见误判/依赖/组合）
- [E_misc_and_domestic_vertical.md](groups/E_misc_and_domestic_vertical.md)：53 个脚本逐项审计（类型/能力/边界/正确用法/当前实测/常见误判/依赖/组合）
- [F_other_platforms.md](groups/F_other_platforms.md)：42 个脚本逐项审计（类型/能力/边界/正确用法/当前实测/常见误判/依赖/组合）
- [G_root_access_tools_engine.md](groups/G_root_access_tools_engine.md)：50 个脚本逐项审计（类型/能力/边界/正确用法/当前实测/常见误判/依赖/组合）
- [H_runtime.md](groups/H_runtime.md)：42 个脚本逐项审计（类型/能力/边界/正确用法/当前实测/常见误判/依赖/组合）

## 全量 364 脚本快速索引
| 脚本 | 组 | 类型/用途摘要 |
|---|---|---|
| `scripts/adapters/bilibili/research_bilibili_all_layers.py` | A_bilibili_weibo | Read all publicly exposed B站 danmaku layers for one video. |
| `scripts/adapters/bilibili/research_bilibili_article.py` | A_bilibili_weibo | Read public Bilibili articles (专栏) and their visible replies anonymously. |
| `scripts/adapters/bilibili/research_bilibili_article_media.py` | A_bilibili_weibo | Read a public B站 article (专栏) with its full text and original media. |
| `scripts/adapters/bilibili/research_bilibili_article_wbi_tree.py` | A_bilibili_weibo | Read a public B站 article and its WBI-signed comment tree anonymously. |
| `scripts/adapters/bilibili/research_bilibili_bas_package.py` | A_bilibili_weibo | Read B站 BAS/command danmaku from a public special-danmaku package. |
| `scripts/adapters/bilibili/research_bilibili_comments.py` | A_bilibili_weibo | Read bounded public Bilibili video comments through the public web API. |
| `scripts/adapters/bilibili/research_bilibili_danmaku_browser.py` | A_bilibili_weibo | Capture B站 anonymous WBI danmaku segment responses from a public video. |
| `scripts/adapters/bilibili/research_bilibili_danmaku_corpus.py` | A_bilibili_weibo | Build a B站 danmaku corpus from saved anonymous layer receipts. |
| `scripts/adapters/bilibili/research_bilibili_danmaku_direct_segments.py` | A_bilibili_weibo | Read B站 danmaku directly from public segmented protobuf endpoint. |
| `scripts/adapters/bilibili/research_bilibili_danmaku_meta.py` | A_bilibili_weibo | Read anonymous B站 danmaku metadata, including BAS and command pointers. |
| `scripts/adapters/bilibili/research_bilibili_danmaku_segments.py` | A_bilibili_weibo | Read public B站 danmaku through the anonymous segmented protobuf endpoint. |
| `scripts/adapters/bilibili/research_bilibili_danmaku_union.py` | A_bilibili_weibo | Union anonymous B站 segmented danmaku with command/interactive entries. |
| `scripts/adapters/bilibili/research_bilibili_danmaku_wbi_app.py` | A_bilibili_weibo | Read B站 danmaku through WBI public segments with one explicit APP fallback. |
| `scripts/adapters/bilibili/research_bilibili_danmaku_xml.py` | A_bilibili_weibo | Read public Bilibili danmaku XML in one anonymous request. |
| `scripts/adapters/bilibili/research_bilibili_dual_cursor_tree.py` | A_bilibili_weibo | Recover a maximal anonymous Bilibili comment tree with both child cursors. |
| `scripts/adapters/bilibili/research_bilibili_dynamic_browser.py` | A_bilibili_weibo | Read public B站 user dynamics through the site's own anonymous browser. |
| `scripts/adapters/bilibili/research_bilibili_dynamic_browser_comments.py` | A_bilibili_weibo | Read B站 dynamic comments through the site's own WBI-signed browser request. |
| `scripts/adapters/bilibili/research_bilibili_dynamic_comments.py` | A_bilibili_weibo | Read public comments on a Bilibili dynamic through the reply/main API. |
| `scripts/adapters/bilibili/research_bilibili_dynamic_guest_limit.py` | A_bilibili_weibo | Record the anonymous guest-limit boundary for one B站 dynamic comment tree. |
| `scripts/adapters/bilibili/research_bilibili_dynamic_media.py` | A_bilibili_weibo | Download and expose all public media inside a B站 dynamic for model review. |
| `scripts/adapters/bilibili/research_bilibili_dynamic_oid_comments.py` | A_bilibili_weibo | Resolve a B站 dynamic/opus id to its real comment oid and read public comments. |
| `scripts/adapters/bilibili/research_bilibili_dynamic_pn_boundary.py` | A_bilibili_weibo | Record the anonymous WBI pagination_str PN boundary on a Bilibili dynamic. |
| `scripts/adapters/bilibili/research_bilibili_dynamic_reply_tree.py` | A_bilibili_weibo | Read a B站 dynamic comment tree through anonymous public web endpoints. |
| `scripts/adapters/bilibili/research_bilibili_dynamic_route_probe.py` | A_bilibili_weibo | Bounded anonymous route probe for one Bilibili dynamic comment thread. |
| `scripts/adapters/bilibili/research_bilibili_dynamic_tree_full.py` | A_bilibili_weibo | Read a Bilibili dynamic comment tree with the cursor its type supports. |
| `scripts/adapters/bilibili/research_bilibili_guest_limit_routes.py` | A_bilibili_weibo | Exhaust anonymous public Bilibili comment routes for one dynamic/opus oid. |
| `scripts/adapters/bilibili/research_bilibili_main_roots.py` | A_bilibili_weibo | Read public Bilibili video comments through the non-WBI main endpoint. |
| `scripts/adapters/bilibili/research_bilibili_union_tree.py` | A_bilibili_weibo | Build a bounded Bilibili tree from WBI sort union roots plus public child pages. |
| `scripts/adapters/bilibili/research_bilibili_wbi_comments.py` | A_bilibili_weibo | Read Bilibili root comments with the public WBI-signed endpoint. |
| `scripts/adapters/bilibili/research_bilibili_wbi_core.py` | A_bilibili_weibo | Single source of truth for Bilibili WBI signing. |
| `scripts/adapters/bilibili/research_bilibili_wbi_search.py` | A_bilibili_weibo | Anonymous Bilibili video search through the WBI-signed public web API. |
| `scripts/adapters/bilibili/research_bilibili_wbi_typed_comments.py` | A_bilibili_weibo | Read public Bilibili typed comment trees via the site's WBI-signed endpoint. |
| `scripts/adapters/bilibili/research_bilibili_wbi_union.py` | A_bilibili_weibo | Merge B站 public WBI root comments from both sort orders. |
| `scripts/adapters/bilibili/research_social_content.py` | A_bilibili_weibo | Candidate Bilibili public detail and hot-comment reader; not installed. |
| `scripts/adapters/weibo/research_weibo_comments.py` | A_bilibili_weibo | Read bounded public Weibo comments and embedded replies without credentials. |
| `scripts/adapters/weibo/research_weibo_jina_hotflow.py` | A_bilibili_weibo | Anonymous Weibo hot-comment fallback through the public Jina Reader. |
| `scripts/adapters/weibo/research_weibo_light.py` | A_bilibili_weibo | Fast anonymous weibo comments: direct buildComments paging, no browser, no login. |
| `scripts/adapters/weibo/research_weibo_pc_search.py` | A_bilibili_weibo | Anonymous Weibo PC search through the public statuses/search endpoint. |
| `scripts/adapters/weibo/research_weibo_public.py` | A_bilibili_weibo | Read the public Weibo hot-search endpoint without account credentials. |
| `scripts/adapters/weibo/research_weibo_receipt_union.py` | A_bilibili_weibo | Deterministically union bounded anonymous Weibo comment receipts by max_id_type. |
| `scripts/adapters/weibo/research_weibo_search.py` | A_bilibili_weibo | Anonymous Weibo search: expand across mobile tabs and related topics. |
| `scripts/adapters/weibo/research_weibo_session_deep.py` | A_bilibili_weibo | Weibo deep comments using the user's own session (authorized completion). |
| `scripts/adapters/weibo/research_weibo_video_media.py` | A_bilibili_weibo | Read a public Weibo video anonymously and perform full media extraction. |
| `scripts/adapters/weibo/research_weibo_visitor_boundary.py` | A_bilibili_weibo | Test whether site-minted anonymous Weibo visitor cookies unlock deep comments. |
| `scripts/adapters/douyin/research_douyin_abogus.py` | B_douyin_instagram_x | Offline-first Douyin a_bogus signer + deep comment pagination adapter. |
| `scripts/adapters/douyin/research_douyin_browser_api.py` | B_douyin_instagram_x | Read public Douyin comments through the page's own same-origin fetch. |
| `scripts/adapters/douyin/research_douyin_child_replies_sfkj.py` | B_douyin_instagram_x | Read a bounded Douyin child-reply page through a keyless public signer. |
| `scripts/adapters/douyin/research_douyin_comments.py` | B_douyin_instagram_x | Read a bounded public Douyin comment window without user login state. |
| `scripts/adapters/douyin/research_douyin_comments_pages.py` | B_douyin_instagram_x | Paginate Douyin public comments across multiple anonymous windows. |
| `scripts/adapters/douyin/research_douyin_complete_reply_tree.py` | B_douyin_instagram_x | Rebuild complete Douyin reply trees from the public v2 web reply endpoint. |
| `scripts/adapters/douyin/research_douyin_detail.py` | B_douyin_instagram_x | Read public Douyin video/note detail text via CloakBrowser (anonymous). |
| `scripts/adapters/douyin/research_douyin_native_scroll.py` | B_douyin_instagram_x | Bounded Douyin comments from the page's own signed request stream. |
| `scripts/adapters/douyin/research_douyin_reply_boundary.py` | B_douyin_instagram_x | Record Douyin reply boundaries with a fresh root comment id. |
| `scripts/adapters/douyin/research_douyin_reply_gate.py` | B_douyin_instagram_x | Record whether anonymous Douyin reply expansion issues a public RPC. |
| `scripts/adapters/douyin/research_douyin_reply_tree_sfkj.py` | B_douyin_instagram_x | Close one Douyin anonymous reply tree through the keyless signer route. |
| `scripts/adapters/douyin/research_douyin_search.py` | B_douyin_instagram_x | Public-index discovery for Douyin videos/notes (360 Search fallback). |
| `scripts/adapters/douyin/research_douyin_video.py` | B_douyin_instagram_x | Download a public Douyin video via the anonymous browser's media URL. |
| `scripts/adapters/douyin/research_douyin_video_media.py` | B_douyin_instagram_x |  |
| `scripts/adapters/instagram/instagram_anon_pagination.mjs` | B_douyin_instagram_x |  |
| `scripts/adapters/instagram/research_instagram_adlicio.py` | B_douyin_instagram_x | Read a bounded public Instagram comment sample through a public viewer. |
| `scripts/adapters/instagram/research_instagram_anon_comments.py` | B_douyin_instagram_x | Read Instagram public comments through the site's anonymous Relay pagination. |
| `scripts/adapters/instagram/research_instagram_comment_union.py` | B_douyin_instagram_x | Merge anonymous public Instagram comment receipts by comment id. |
| `scripts/adapters/instagram/research_instagram_current_docids.py` | B_douyin_instagram_x | Discover current public Instagram comment GraphQL doc ids from site bundles. |
| `scripts/adapters/instagram/research_instagram_embed.py` | B_douyin_instagram_x | Read bounded public Instagram post metadata from the anonymous embed page. |
| `scripts/adapters/instagram/research_instagram_http_comments.py` | B_douyin_instagram_x | Read anonymous Instagram comments from the logged-out post SSR payload over plain HTTP. |
| `scripts/adapters/instagram/research_instagram_igwatcher_replies.py` | B_douyin_instagram_x | Anonymous Instagram comment replies through IgWatcher's public widget API. |
| `scripts/adapters/instagram/research_instagram_jina_comments.py` | B_douyin_instagram_x | Read bounded public Instagram comments from a post page via Jina reader. |
| `scripts/adapters/instagram/research_instagram_loggedout_comments.py` | B_douyin_instagram_x | Read public Instagram comments through a fresh logged-out web session. |
| `scripts/adapters/instagram/research_instagram_profile.py` | B_douyin_instagram_x | Anonymous Instagram public profile metadata via CloakBrowser. |
| `scripts/adapters/instagram/research_instagram_public_graphql.py` | B_douyin_instagram_x | Anonymous public Instagram GraphQL reader (comments, post, search). |
| `scripts/adapters/instagram/research_instagram_public_posts.py` | B_douyin_instagram_x | Anonymous Instagram public profile posts through IgWatcher's signed public API. |
| `scripts/adapters/instagram/research_instagram_search.py` | B_douyin_instagram_x | Public search-index discovery for Instagram accounts/posts (Yahoo Search). |
| `scripts/adapters/instagram/research_instagram_session_replies.py` | B_douyin_instagram_x | Instagram child comments with the user's own session (authorized completion). |
| `scripts/adapters/instagram/research_instagram_ssr_comments.py` | B_douyin_instagram_x | Read anonymous Instagram comments embedded in the logged-out post SSR payload. |
| `scripts/adapters/instagram/research_instagram_toolzer_union.py` | B_douyin_instagram_x | Union the bundled ToolzerHub logged-out Instagram comment window with an existing receipt. |
| `scripts/adapters/instagram/research_instagram_video_media.py` | B_douyin_instagram_x | Read a public Instagram Reel/post video anonymously from its embed page. |
| `scripts/adapters/x/research_anon_tweet.py` | B_douyin_instagram_x | Anonymous X/Instagram public reads through anonTweet's public BFF API. |
| `scripts/adapters/x/research_nitter_instances.py` | B_douyin_instagram_x | Discover a usable anonymous Nitter instance from a small public candidate set. |
| `scripts/adapters/x/research_nitter_public.py` | B_douyin_instagram_x | Read bounded public X pages through an anonymous Nitter instance. |
| `scripts/adapters/x/research_nitter_readiness.py` | B_douyin_instagram_x | Per-capability anonymous Nitter readiness probe. |
| `scripts/adapters/x/research_nitter_rss_union.py` | B_douyin_instagram_x | Deterministically union anonymous Nitter search RSS receipts. |
| `scripts/adapters/x/research_nitter_search_rss_1180.py` | B_douyin_instagram_x | Read anonymous public X search results through a Nitter search RSS route. |
| `scripts/adapters/x/research_x_adlicio_profile.py` | B_douyin_instagram_x | Read a bounded public X profile sample through a public viewer. |
| `scripts/adapters/x/research_x_cli.py` | B_douyin_instagram_x | Read public X surfaces with the bundled x-cli binary, anonymously. |
| `scripts/adapters/x/research_x_following_public.py` | B_douyin_instagram_x | Read a public X following graph through Nitter, and optionally rebuild a feed. |
| `scripts/adapters/x/research_x_guest_gql.py` | B_douyin_instagram_x | Read public X timelines through X's anonymous guest GraphQL route. |
| `scripts/adapters/x/research_x_list_public.py` | B_douyin_instagram_x | Public X List timeline: anonymous, complete, and a real substitute for /home. |
| `scripts/adapters/x/research_x_public.py` | B_douyin_instagram_x | Read bounded public X content through FxTwitter's credential-free v2 API. |
| `scripts/adapters/x/research_x_syndication_timeline.py` | B_douyin_instagram_x | Read a public X profile timeline from the site's anonymous syndication embed. |
| `scripts/adapters/x/research_x_twitterviewer.py` | B_douyin_instagram_x | Read public X conversation replies through the anonymous TwitterViewer API. |
| `scripts/adapters/x/research_x_video_media.py` | B_douyin_instagram_x | Read public X/Twitter post video anonymously via FxTwitter metadata. |
| `scripts/adapters/x/research_x_xcrap.py` | B_douyin_instagram_x | Read a bounded public X sample through XCrap's keyless public API. |
| `scripts/adapters/dianping/research_dianping_rank.py` | C_wechat_xhs_dianping_xianyu_ecom | Read a public Dianping (大众点评) ranklist page's inline SSR state anonymously. |
| `scripts/adapters/dianping/research_dianping_rank_pages.py` | C_wechat_xhs_dianping_xianyu_ecom | Read more public Dianping ranklist rows through anonymous start windows. |
| `scripts/adapters/dianping/research_dianping_review_boundary.py` | C_wechat_xhs_dianping_xianyu_ecom | Record anonymous Dianping public review-endpoint boundaries. |
| `scripts/adapters/dianping/research_dianping_reviews_index.py` | C_wechat_xhs_dianping_xianyu_ecom | Public search-index excerpts for Dianping review pages (Yahoo fallback). |
| `scripts/adapters/dianping/research_dianping_search.py` | C_wechat_xhs_dianping_xianyu_ecom | Public-index discovery for Dianping shops/reviews (360 Search fallback). |
| `scripts/adapters/dianping/research_dianping_shop.py` | C_wechat_xhs_dianping_xianyu_ecom | Read public mobile Dianping shop info (no login) from m.dianping.com/shop/<id>. |
| `scripts/adapters/jd/research_jd_comment_gate.py` | C_wechat_xhs_dianping_xianyu_ecom | Record the anonymous JD product-comment boundary from the site's own browser. |
| `scripts/adapters/smzdm/research_smzdm_article.py` | C_wechat_xhs_dianping_xianyu_ecom | Read public SMZDM article pages with their visible comments and replies. |
| `scripts/adapters/smzdm/research_smzdm_comments.py` | C_wechat_xhs_dianping_xianyu_ecom | Read SMZDM article comments and replies through its public comment endpoint. |
| `scripts/adapters/smzdm/research_smzdm_search.py` | C_wechat_xhs_dianping_xianyu_ecom | Anonymous SMZDM (什么值得买) keyword search via CloakBrowser. |
| `scripts/adapters/wechat/research_sogou_wechat.py` | C_wechat_xhs_dianping_xianyu_ecom | Read public Sogou WeChat search metadata without login or browser state. |
| `scripts/adapters/wechat/research_wechat_channels.py` | C_wechat_xhs_dianping_xianyu_ecom | Read a public WeChat Channels (视频号) short-link feed anonymously. |
| `scripts/adapters/wechat/research_wechat_channels_preview_api.py` | C_wechat_xhs_dianping_xianyu_ecom | Read a public WeChat Channels feed through the anonymous finder-preview API. |
| `scripts/adapters/wechat/research_wechat_channels_video_media.py` | C_wechat_xhs_dianping_xianyu_ecom |  |
| `scripts/adapters/wechat/research_wechat_channels_wxdl.py` | C_wechat_xhs_dianping_xianyu_ecom | Client for the USER'S locally running wx_channels_download (WeChat Channels comments). |
| `scripts/adapters/wechat/research_wechat_channels_wxdl_api.py` | C_wechat_xhs_dianping_xianyu_ecom | WeChat Channels (视频号) comments through the wx_channels_download local API. |
| `scripts/adapters/wechat/research_wechat_comment_jina.py` | C_wechat_xhs_dianping_xianyu_ecom | Probe WeChat article comment endpoints through the public Jina Reader. |
| `scripts/adapters/wechat/research_wechat_comment_token_variants.py` | C_wechat_xhs_dianping_xianyu_ecom | Record WeChat comment endpoint boundary with empty site-issued token variants. |
| `scripts/adapters/wechat/research_wechat_index_body.py` | C_wechat_xhs_dianping_xianyu_ecom | Resolve public 微信公众号 articles from public WeChat/Baidu search indexes. |
| `scripts/adapters/wechat/research_wechat_message_digest.py` | C_wechat_xhs_dianping_xianyu_ecom | Read publicly published WeChat 留言回复汇总 digests without login. |
| `scripts/adapters/wechat/research_wechat_mp_article.py` | C_wechat_xhs_dianping_xianyu_ecom | Read a public WeChat Official Account article from mp.weixin.qq.com. |
| `scripts/adapters/wechat/research_wechat_mp_comments.py` | C_wechat_xhs_dianping_xianyu_ecom | Read WeChat official-account article comments with a stored `wap_sid2` session. |
| `scripts/adapters/wechat/research_wechat_search.py` | C_wechat_xhs_dianping_xianyu_ecom | Anonymous WeChat article search through the public Sogou WeChat index. |
| `scripts/adapters/wechat/research_wechat_search_baidu.py` | C_wechat_xhs_dianping_xianyu_ecom | Anonymous 微信公众号 search fallback through the public Baidu site: index. |
| `scripts/adapters/wechat/research_wechat_search_multi.py` | C_wechat_xhs_dianping_xianyu_ecom | Multi-engine WeChat Official Account article search (anonymous). |
| `scripts/adapters/xhs/research_xhs_api.py` | C_wechat_xhs_dianping_xianyu_ecom | Read Xiaohongshu note comments/sub-comments via the bundled xiaohongshu-cli guest runtime. |
| `scripts/adapters/xhs/research_xhs_browser.py` | C_wechat_xhs_dianping_xianyu_ecom | Read public Xiaohongshu note comments from an ephemeral stealth browser. |
| `scripts/adapters/xhs/research_xhs_comment_boundary.py` | C_wechat_xhs_dianping_xianyu_ecom | Record the anonymous XHS/rednote comment-window boundary for one public note. |
| `scripts/adapters/xhs/research_xhs_comments_guest.py` | C_wechat_xhs_dianping_xianyu_ecom | Xiaohongshu comments via RedCrack guest-signed session (MIT, vendored). |
| `scripts/adapters/xhs/research_xhs_dom_full.py` | C_wechat_xhs_dianping_xianyu_ecom | Deep anonymous DOM extraction for Xiaohongshu/rednote public note comments. |
| `scripts/adapters/xhs/research_xhs_note_media.py` | C_wechat_xhs_dianping_xianyu_ecom | Read public Xiaohongshu note media (video/images) anonymously. |
| `scripts/adapters/xhs/research_xhs_notes.py` | C_wechat_xhs_dianping_xianyu_ecom | Discover and read public Xiaohongshu notes via the bundled browser bridge. |
| `scripts/adapters/xhs/research_xhs_public.py` | C_wechat_xhs_dianping_xianyu_ecom | Wrap hiroyuki879/xhs-public-scraper for anonymous XHS note/feed reads. |
| `scripts/adapters/xhs/research_xhs_rednote_comments.py` | C_wechat_xhs_dianping_xianyu_ecom | Read XHS/rednote public note comments and replies via the current anonymous API host. |
| `scripts/adapters/xhs/research_xhs_search.py` | C_wechat_xhs_dianping_xianyu_ecom | Public-index discovery for Xiaohongshu notes (360 Search fallback). |
| `scripts/adapters/xhs/research_xhs_ssr_note.py` | C_wechat_xhs_dianping_xianyu_ecom | Read a xiaohongshu note anonymously: SSR state, no token needed, no signing library. |
| `scripts/adapters/xhs/research_xhs_ssr_state.py` | C_wechat_xhs_dianping_xianyu_ecom | Read a public Xiaohongshu/rednote note's inline SSR state over plain HTTP. |
| `scripts/adapters/xianyu/research_xianyu_item_mtop.py` | C_wechat_xhs_dianping_xianyu_ecom | Read public Xianyu item descriptions through the anonymous MTOP gateway. |
| `scripts/adapters/xianyu/research_xianyu_mcp.py` | C_wechat_xhs_dianping_xianyu_ecom | Drive alperien/xianyu-mcp (no-account Goofish MCP) over stdio. |
| `scripts/adapters/xianyu/research_xianyu_recommend.mjs` | C_wechat_xhs_dianping_xianyu_ecom |  |
| `scripts/adapters/xianyu/research_xianyu_recommend.py` | C_wechat_xhs_dianping_xianyu_ecom | Discover Xianyu items through the anonymous recommendation feed on a known item page. |
| `scripts/adapters/reddit/research_adlicio_reddit_search.py` | D_reddit_tumblr_tiktok_youtube | Anonymous Reddit comment search through Adlicio's public tool API. |
| `scripts/adapters/reddit/research_reddit_adlicio.py` | D_reddit_tumblr_tiktok_youtube | Read a bounded public Reddit post comment sample through a public viewer. |
| `scripts/adapters/reddit/research_reddit_archive.py` | D_reddit_tumblr_tiktok_youtube | Read a Reddit post's public comment tree from Arctic Shift. |
| `scripts/adapters/reddit/research_reddit_arctic_window.py` | D_reddit_tumblr_tiktok_youtube | Read a Reddit post's archived comments through Arctic Shift time windows. |
| `scripts/adapters/reddit/research_reddit_fetcher.py` | D_reddit_tumblr_tiktok_youtube | Plan one audited reddit.fetcher.sh licensed call; no automatic payment. |
| `scripts/adapters/reddit/research_reddit_gql.py` | D_reddit_tumblr_tiktok_youtube | Read public Reddit posts and comments through the Android app's anonymous GraphQL. |
| `scripts/adapters/reddit/research_reddit_light.py` | D_reddit_tumblr_tiktok_youtube | Lightweight anonymous Reddit comment reader (Arctic Shift + PullPush). |
| `scripts/adapters/reddit/research_reddit_oauth.py` | D_reddit_tumblr_tiktok_youtube | Reddit real-time comments via OAuth app-only token (the untested gap). |
| `scripts/adapters/reddit/research_reddit_post_body.py` | D_reddit_tumblr_tiktok_youtube | Read a public Reddit post's own text (title + selftext) anonymously. |
| `scripts/adapters/reddit/research_reddit_public.py` | D_reddit_tumblr_tiktok_youtube | Bounded, credential-free attempt at Reddit's ordinary public JSON endpoint. |
| `scripts/adapters/reddit/research_reddit_read.py` | D_reddit_tumblr_tiktok_youtube | Read a public Reddit post with a documented fallback chain. |
| `scripts/adapters/reddit/research_reddit_receipt_union.py` | D_reddit_tumblr_tiktok_youtube | Deterministically union comment nodes from several bounded Reddit GQL receipts. |
| `scripts/adapters/reddit/research_reddit_redlib.py` | D_reddit_tumblr_tiktok_youtube | Read public Reddit comment trees through public Redlib frontends. |
| `scripts/adapters/reddit/research_reddit_redlib_jina.py` | D_reddit_tumblr_tiktok_youtube | Read public Reddit comment trees via official Redlib instances over Jina Reader. |
| `scripts/adapters/reddit/research_reddit_video_media.py` | D_reddit_tumblr_tiktok_youtube | Read a public Reddit-hosted video anonymously and perform full media extraction. |
| `scripts/adapters/reddit/research_redlib_cursor.py` | D_reddit_tumblr_tiktok_youtube | Crawl one public Redlib instance's bounded comment cursors, anonymously. |
| `scripts/adapters/tiktok/research_tiktok_adlicio.py` | D_reddit_tumblr_tiktok_youtube | Read a bounded public TikTok comment sample through a public viewer. |
| `scripts/adapters/tiktok/research_tiktok_cli.py` | D_reddit_tumblr_tiktok_youtube | Read public TikTok metadata with the bundled tiktok-cli binary, anonymously. |
| `scripts/adapters/tiktok/research_tiktok_cli_meta.py` | D_reddit_tumblr_tiktok_youtube | Read one public TikTok video record with the bundled Apache-2.0 tt CLI. |
| `scripts/adapters/tiktok/research_tiktok_comments.py` | D_reddit_tumblr_tiktok_youtube | Read bounded public TikTok comments through the site's anonymous JSON API. |
| `scripts/adapters/tiktok/research_tiktok_direct_replies.py` | D_reddit_tumblr_tiktok_youtube | Read TikTok public comment replies through the site's anonymous reply endpoint. |
| `scripts/adapters/tiktok/research_tiktok_region_gate.py` | D_reddit_tumblr_tiktok_youtube | TikTok egress-region gate: separate "our exit is blocked" from "TikTok is down". |
| `scripts/adapters/tiktok/research_tiktok_signed_comments.py` | D_reddit_tumblr_tiktok_youtube | Anonymous TikTok signed comment/reply reader with a vendored MIT scraper. |
| `scripts/adapters/tiktok/research_tiktok_signed_media.py` | D_reddit_tumblr_tiktok_youtube | Anonymous TikTok signed video/metadata/caption reader with mandatory media review. |
| `scripts/adapters/tumblr/research_tumblr_bare_embed_boundary.py` | D_reddit_tumblr_tiktok_youtube | Record the anonymous Tumblr bare-post embed boundary without keeping tokens. |
| `scripts/adapters/tumblr/research_tumblr_canonical_notes.py` | D_reddit_tumblr_tiktok_youtube | Resolve a public Tumblr reblog to its canonical post, then read its notes. |
| `scripts/adapters/tumblr/research_tumblr_notes.py` | D_reddit_tumblr_tiktok_youtube | Read public Tumblr notes/replies through the site's own anonymous page API. |
| `scripts/adapters/tumblr/research_tumblr_oembed.py` | D_reddit_tumblr_tiktok_youtube | Read bounded Tumblr oEmbed metadata for one known public post URL. |
| `scripts/adapters/tumblr/research_tumblr_post.py` | D_reddit_tumblr_tiktok_youtube | Read one public Tumblr post from its first-party server-rendered page. |
| `scripts/adapters/tumblr/research_tumblr_post_media.py` | D_reddit_tumblr_tiktok_youtube | Read public Tumblr post images from the canonical path, anonymously. |
| `scripts/adapters/tumblr/research_tumblr_public.py` | D_reddit_tumblr_tiktok_youtube | Standalone CLI for the first-party public Tumblr RSS reader. |
| `scripts/adapters/tumblr/research_tumblr_readv1.py` | D_reddit_tumblr_tiktok_youtube | Read a public Tumblr post through its first-party v1 read endpoint. |
| `scripts/adapters/tumblr/research_tumblr_reply_union.py` | D_reddit_tumblr_tiktok_youtube | Union anonymous Tumblr notes and first-party reply-thread receipts. |
| `scripts/adapters/tumblr/research_tumblr_resolve.py` | D_reddit_tumblr_tiktok_youtube | Resolve a bare Tumblr /post/<id> URL through public index results. |
| `scripts/adapters/tumblr/research_tumblr_thread.py` | D_reddit_tumblr_tiktok_youtube | Read public Tumblr reply threads through the site's anonymous in-page API. |
| `scripts/adapters/tumblr/research_visible_tumblr.py` | D_reddit_tumblr_tiktok_youtube | Pure stdlib parser for supplied visible-tumblr-conversation-v1 captures. |
| `scripts/adapters/youtube/research_visible_youtube.py` | D_reddit_tumblr_tiktok_youtube | Read-only parser for visible-youtube-video-v1; no fetch, files or hidden state. |
| `scripts/adapters/youtube/research_youtube_comments_api.py` | D_reddit_tumblr_tiktok_youtube | Read public YouTube comments through the site's anonymous Innertube next API. |
| `scripts/adapters/youtube/research_youtube_invidious_direct_tree.py` | D_reddit_tumblr_tiktok_youtube | Read YouTube comment parent/child structure directly from a public Invidious instance. |
| `scripts/adapters/youtube/research_youtube_invidious_tree.py` | D_reddit_tumblr_tiktok_youtube | Read YouTube comment parent/child structure via public Invidious over Jina Reader. |
| `scripts/adapters/youtube/research_youtube_nested_tree.py` | D_reddit_tumblr_tiktok_youtube | Project a YouTube union receipt into an explicit parent/child tree. |
| `scripts/adapters/youtube/research_youtube_piped_tree.py` | D_reddit_tumblr_tiktok_youtube | Read YouTube comment parent/child pages from public Piped API instances. |
| `scripts/adapters/youtube/research_youtube_subtitle.py` | D_reddit_tumblr_tiktok_youtube | YouTube subtitle adapter — captions via Invidious, no API key, no login. |
| `scripts/adapters/youtube/research_youtube_transcript.py` | D_reddit_tumblr_tiktok_youtube | Read bounded excerpts from an explicitly supplied browser YouTube transcript. |
| `scripts/adapters/amap/research_amap_review_gate.py` | E_misc_and_domestic_vertical | Record the anonymous Amap POI comment boundary from the site's own browser. |
| `scripts/adapters/amap/research_amap_search_browser.py` | E_misc_and_domestic_vertical | Capture the anonymous Amap search response through the site's own browser. |
| `scripts/adapters/baidu/research_baidu_map_comments.py` | E_misc_and_domestic_vertical | Read public Baidu Map POI comments through the site's choicepage API. |
| `scripts/adapters/baidu/research_baidu_map_places.py` | E_misc_and_domestic_vertical | Read public Baidu Map POI search results, ratings and visible comments. |
| `scripts/adapters/baidu/research_tieba_aiotieba.py` | E_misc_and_domestic_vertical | Read bounded public Baidu Tieba search results or thread posts with aiotieba. |
| `scripts/adapters/baidu/research_visible_tieba.py` | E_misc_and_domestic_vertical | Pure stdlib parser for explicitly supplied normal-browser Tieba exports. |
| `scripts/adapters/ctrip/research_ctrip_ask.py` | E_misc_and_domestic_vertical | Read public Ctrip Q&A and attraction reviews through the public reader. |
| `scripts/adapters/ctrip/research_ctrip_ask_browser.py` | E_misc_and_domestic_vertical | Read a public Ctrip Q&A page in an anonymous real browser. |
| `scripts/adapters/ctrip/research_ctrip_comments.py` | E_misc_and_domestic_vertical | Anonymous Ctrip public comment API adapter. |
| `scripts/adapters/ctrip/research_ctrip_travel.py` | E_misc_and_domestic_vertical | Read public Ctrip travel notes through a third-party public page reader. |
| `scripts/adapters/misc/egress_manager.py` | E_misc_and_domestic_vertical | Egress self-healing manager for agent-wholly-reach / deep-research-loop. |
| `scripts/adapters/misc/research_anonymous_boundary.py` | E_misc_and_domestic_vertical | Save reproducible anonymous boundary receipts for gated public sources. |
| `scripts/adapters/misc/research_anonymous_boundary_refresh_1213.py` | E_misc_and_domestic_vertical | One-shot anonymous interface boundaries refreshed in turn 1213. |
| `scripts/adapters/misc/research_cooperative_ledger.py` | E_misc_and_domestic_vertical | Task-side canonical write gate using the frozen Skill's existing checker/writer. |
| `scripts/adapters/misc/research_delivery_coverage.py` | E_misc_and_domestic_vertical | Optional explicit claim disposition checks; never semantic approval. |
| `scripts/adapters/misc/research_domain_recon.py` | E_misc_and_domestic_vertical | Domain reconnaissance: subdomains, host/IP pairs and mail records, without an API key. |
| `scripts/adapters/misc/research_external_writer.py` | E_misc_and_domestic_vertical | Freeze a complete UTF-8 prompt; explicitly send at most one external request. |
| `scripts/adapters/misc/research_external_writer_configured.py` | E_misc_and_domestic_vertical | Launch the unchanged writer with the selected locally configured credential. |
| `scripts/adapters/misc/research_feedgrab.py` | E_misc_and_domestic_vertical | Read any URL through feedgrab's CLI and normalise it into our receipt format. |
| `scripts/adapters/misc/research_firecrawl.py` | E_misc_and_domestic_vertical | Firecrawl self-hosted adapter — optional 4th extraction layer via REST. |
| `scripts/adapters/misc/research_gallery_dl.py` | E_misc_and_domestic_vertical | Read public gallery/post METADATA from 100+ sites via vendored gallery-dl. |
| `scripts/adapters/misc/research_generic_article.py` | E_misc_and_domestic_vertical | Generic article extraction: any URL -> clean text, via trafilatura. |
| `scripts/adapters/misc/research_gravatar.py` | E_misc_and_domestic_vertical | Email -> public profile via Gravatar, without disclosing the address. |
| `scripts/adapters/misc/research_groq_sdk_writer.py` | E_misc_and_domestic_vertical | One deliberate Groq SDK recovery attempt; dry-run unless --send is present. |
| `scripts/adapters/misc/research_holehe.py` | E_misc_and_domestic_vertical | Email registration OSINT via holehe. |
| `scripts/adapters/misc/research_licensed_social.py` | E_misc_and_domestic_vertical | Plan and optionally run one licensed social-data API request (Crawlora). |
| `scripts/adapters/misc/research_maigret.py` | E_misc_and_domestic_vertical | Username OSINT across thousands of sites via maigret. |
| `scripts/adapters/misc/research_media_discovery_enforce.py` | E_misc_and_domestic_vertical | Enforce mandatory media reading across social-platform receipts. |
| `scripts/adapters/misc/research_nodriver.py` | E_misc_and_domestic_vertical | Optional browser fallback via nodriver (AGPL-3.0, subprocess-isolated). |
| `scripts/adapters/misc/research_openosint.py` | E_misc_and_domestic_vertical | OpenOSINT bridge: 16-source OSINT sweep (email/username/breach/WHOIS/IP/dorks/ |
| `scripts/adapters/misc/research_platform_matrix.py` | E_misc_and_domestic_vertical | Per-platform readability matrix: which sources can actually be read right now. |
| `scripts/adapters/misc/research_public_metadata.py` | E_misc_and_domestic_vertical | Read bounded public metadata for one known social post or video URL. |
| `scripts/adapters/misc/research_public_source_reader.py` | E_misc_and_domestic_vertical | Read selected public consumer/community pages through the Jina reader. |
| `scripts/adapters/misc/research_public_text.py` | E_misc_and_domestic_vertical | Isolated stdlib-only adapters for host web text and public Tumblr RSS. |
| `scripts/adapters/misc/research_qwen_openrouter.py` | E_misc_and_domestic_vertical | One complete Qwen article request through OpenRouter. |
| `scripts/adapters/misc/research_qwen_web_guest.py` | E_misc_and_domestic_vertical | Qwen normal web guest writer with site-local storage recovery. |
| `scripts/adapters/misc/research_qwen_writer.py` | E_misc_and_domestic_vertical | Plan, then explicitly send one frozen whole-prompt request to official Qwen. |
| `scripts/adapters/misc/research_receipt_archive.py` | E_misc_and_domestic_vertical | Manage the historical receipt archive for the lean deep-research-loop 2.x install. |
| `scripts/adapters/misc/research_resume_pack.py` | E_misc_and_domestic_vertical | Optional read-only runtime context plus hash-bound research-ledger retrieval index. |
| `scripts/adapters/misc/research_rsshub_feed.py` | E_misc_and_domestic_vertical | Read any RSSHub route through the instances that actually answer. |
| `scripts/adapters/misc/research_scholar_search.py` | E_misc_and_domestic_vertical | Search scholarly sources anonymously: arXiv, Crossref, PubMed. |
| `scripts/adapters/misc/research_session_fetch.py` | E_misc_and_domestic_vertical | Authorized session fetch: the shared building block for login-gated routes. |
| `scripts/adapters/misc/research_sherlock.py` | E_misc_and_domestic_vertical | Username OSINT across ~400 sites via sherlock, as the wide-net counterpart to maigret. |
| `scripts/adapters/misc/research_shortlink_forensics.py` | E_misc_and_domestic_vertical | Resolve or rigorously classify Taobao/Xianyu m.tb.cn share short links. |
| `scripts/adapters/misc/research_so360_ecommerce.py` | E_misc_and_domestic_vertical | Public 360 Search index fallback for JD/Taobao/Tmall product pages. |
| `scripts/adapters/misc/research_social_compare.py` | E_misc_and_domestic_vertical | Audit an explicit public-community comparison table; never infer opinion or truth. |
| `scripts/adapters/misc/research_social_mcp.py` | E_misc_and_domestic_vertical | Run-scoped read-only social content MCP (official mcp==1.26.0 SDK). |
| `scripts/adapters/misc/research_visible_domestic.py` | E_misc_and_domestic_vertical | Pure parsers for supplied Weibo/Douyin visible exports; no I/O or inference. |
| `scripts/adapters/misc/research_visible_social.py` | E_misc_and_domestic_vertical | Parse explicitly supplied normal-browser visible exports. No fetch or hidden state. |
| `scripts/adapters/misc/research_wayback.py` | E_misc_and_domestic_vertical | Wayback Machine snapshots: what a page looked like, and whether it still exists. |
| `scripts/adapters/misc/research_wmn.py` | E_misc_and_domestic_vertical | Username OSINT over the What's My Name dataset — 691 sites, string-based checks. |
| `scripts/adapters/misc/research_writing_packet.py` | E_misc_and_domestic_vertical | Freeze explicitly selected writing inputs; never sends them to a service. |
| `scripts/adapters/misc/research_zocialcomment_comments.py` | E_misc_and_domestic_vertical | Bounded anonymous comment samples from ZocialComment's public guest export BFF. |
| `scripts/adapters/bluesky/research_bluesky_public.py` | F_other_platforms | Read Bluesky anonymously through the public AT Protocol AppView. |
| `scripts/adapters/douban/research_douban_comment_replies.py` | F_other_platforms | Read Douban group topic replies through the public mobile rexxar endpoints. |
| `scripts/adapters/douban/research_douban_group_topic.py` | F_other_platforms | Read public Douban group topics and visible replies anonymously. |
| `scripts/adapters/douban/research_douban_rexxar_tree.py` | F_other_platforms | Read a public Douban group topic's full comment tree through anonymous rexxar. |
| `scripts/adapters/douban/research_douban_topic_closure.py` | F_other_platforms | Certify that a public Douban topic's anonymous comment corpus is closed. |
| `scripts/adapters/facebook/research_adlicio_comments.py` | F_other_platforms | Anonymous public comment samples from Adlicio's public tool API. |
| `scripts/adapters/facebook/research_facebook_adlicio.py` | F_other_platforms | Read a bounded public Facebook post comment sample through a public viewer. |
| `scripts/adapters/facebook/research_facebook_cli.py` | F_other_platforms | Read public Facebook posts, comments and reactions with the bundled fb CLI. |
| `scripts/adapters/facebook/research_facebook_comment_plugin_boundary.py` | F_other_platforms | Record the anonymous Facebook comment-plugin boundary with SHA-256 receipts. |
| `scripts/adapters/facebook/research_facebook_jina_comments.py` | F_other_platforms | Read a bounded public comment/reply sample from a Facebook post via Jina. |
| `scripts/adapters/facebook/research_facebook_mobile_replies.py` | F_other_platforms | Read public Facebook reply bodies from the anonymous mobile page. |
| `scripts/adapters/facebook/research_facebook_permalink_comments.py` | F_other_platforms | Read Facebook Page post comments anonymously via the rendered permalink. |
| `scripts/adapters/fliggy/research_fliggy_detail.py` | F_other_platforms | Read public Fliggy travel-product detail and visible reviews anonymously. |
| `scripts/adapters/fliggy/research_fliggy_jina_detail.py` | F_other_platforms | Read a public Fliggy item detail page through Jina Reader as a fallback. |
| `scripts/adapters/github/research_github.py` | F_other_platforms | GitHub adapter — anonymous read of repos, files, issues, and search. |
| `scripts/adapters/kuaishou/research_kuaishou_amagi_comments.py` | F_other_platforms | Bounded anonymous 快手 comments through the bundled amagi H5 signer. |
| `scripts/adapters/kuaishou/research_kuaishou_comment_closure.py` | F_other_platforms | Close a 快手 public comment tree by decomposing the service hint. |
| `scripts/adapters/kuaishou/research_kuaishou_comment_union.py` | F_other_platforms | Union anonymous Kuaishou comment receipts from tesla GraphQL and amagi H5. |
| `scripts/adapters/kuaishou/research_kuaishou_dom_comments.py` | F_other_platforms | Read public Kuaishou video comments from the rendered desktop page. |
| `scripts/adapters/kuaishou/research_kuaishou_h5_photo.py` | F_other_platforms | Read public Kuaishou video metadata through the unsigned H5REST endpoint. |
| `scripts/adapters/kuaishou/research_kuaishou_sub_gate.py` | F_other_platforms | Record and project the anonymous Kuaishou sub-comment window from the site's own UI. |
| `scripts/adapters/kuaishou/research_kuaishou_tesla_tree.py` | F_other_platforms | Read public Kuaishou root comments and their child replies anonymously. |
| `scripts/adapters/kuaishou/research_kuaishou_video_media.py` | F_other_platforms |  |
| `scripts/adapters/mafengwo/research_mafengwo_poi_comments.py` | F_other_platforms | Anonymous Mafengwo POI comment adapter with two disjoint public windows. |
| `scripts/adapters/mafengwo/research_mafengwo_weng.py` | F_other_platforms | Read public Mafengwo short notes through a third-party public page reader. |
| `scripts/adapters/mafengwo/research_mafengwo_wxapp_closure_1775.py` | F_other_platforms | Anonymous Mafengwo POI comment closure through the public wxapp window. |
| `scripts/adapters/qq/research_qq_channel.py` | F_other_platforms | Read public Tencent QQ Channel guild feeds and posts via a public reader. |
| `scripts/adapters/qq/research_qq_channel_comments.py` | F_other_platforms | Read public Tencent QQ Channel post comments through the site's own browser. |
| `scripts/adapters/qq/research_qq_channel_replies.py` | F_other_platforms | Read QQ Channel next-page replies through the site's anonymous RPC. |
| `scripts/adapters/sohu/research_sohu_author_feed.py` | F_other_platforms | Sohu Video author feed reader (uid -> paginated 视频 feed items). |
| `scripts/adapters/v2ex/research_v2ex.py` | F_other_platforms | V2EX adapter — anonymous read of hot topics, nodes, topics, and replies. |
| `scripts/adapters/xueqiu/research_xueqiu.py` | F_other_platforms | Xueqiu (雪球) adapter — quote, stock search, hot posts, hot stocks. |
| `scripts/adapters/zhihu/research_zhihu_answer_comments.py` | F_other_platforms | Read public Zhihu answer comments anonymously from the legacy first-party API. |
| `scripts/adapters/zhihu/research_zhihu_article_comments.py` | F_other_platforms | Read public Zhihu article comments anonymously from the first-party comment API. |
| `scripts/adapters/zhihu/research_zhihu_article_cursor_comments.py` | F_other_platforms | Read Zhihu article comments via cursor-style paging, anonymously. |
| `scripts/adapters/zhihu/research_zhihu_question.py` | F_other_platforms | Read a Zhihu question's title, detail and answers anonymously, via stealth Chromium. |
| `scripts/adapters/zhihu/research_zhihu_question_answer_corpus.py` | F_other_platforms | Expand one public Zhihu question into answer comments read anonymously. |
| `scripts/adapters/zhihu/research_zhihu_question_hot_comments.mjs` | F_other_platforms |  |
| `scripts/adapters/zhihu/research_zhihu_question_hot_comments.py` | F_other_platforms | Read anonymously rendered Zhihu question hot comments from initialData. |
| `scripts/adapters/zhihu/research_zhihu_salt_market.py` | F_other_platforms | Anonymous Zhihu Salt Market catalog, section and free media reader. |
| `scripts/adapters/zhihu/research_zhihu_search.py` | F_other_platforms | Public-index discovery for Zhihu questions/answers (360 Search fallback). |
| `scripts/adapters/zhihu/research_zhihu_tardis.py` | F_other_platforms | Read public Zhihu answer/article text from the official Tardis SSR mirror. |
| `scripts/_paths.py` | G_root_access_tools_engine | Shared script locator: resolves research_*.py under the scripts tree. |
| `scripts/access/authorized_recipes.py` | G_root_access_tools_engine | Data-driven recipes for the opt-in *authorized session* capture layer (2.0). |
| `scripts/access/research_access_doctor.py` | G_root_access_tools_engine | Access doctor: which NON-anonymous routes are usable on this machine right now (v2.0). |
| `scripts/access/research_agent_reach.py` | G_root_access_tools_engine | Run one bounded read-only Agent Reach action and preserve its receipt. |
| `scripts/access/research_agent_reach_setup.py` | G_root_access_tools_engine | Validate and install the Agent Reach runtime bundled with this skill. |
| `scripts/access/research_authorized_browser.py` | G_root_access_tools_engine | Opt-in authorized-session capture (deep-research-loop 2.0). |
| `scripts/access/research_dataxapi.py` | G_root_access_tools_engine | Plan (and optionally make) one audited DataXAPI call for a research gap. |
| `scripts/access/research_dataxapi_free_export.py` | G_root_access_tools_engine | DataXAPI free first-page comment export across Douyin / XHS / Instagram / WeChat Channels. |
| `scripts/access/research_everyinfra.py` | G_root_access_tools_engine | Plan and optionally make one audited EveryInfra licensed social-data call. |
| `scripts/access/research_feedmcp.py` | G_root_access_tools_engine | Audited FeedMCP hosted-API plan/call for WeChat Channels comments. |
| `scripts/access/research_fetcher_sh.py` | G_root_access_tools_engine | Plan one fetcher.sh licensed social-data request; send only with a user key. |
| `scripts/access/research_official_api.py` | G_root_access_tools_engine | Official-API comment/post collectors that use the USER'S OWN keys (v2.0.0). |
| `scripts/access/research_socialfetch.py` | G_root_access_tools_engine | Thin adapter over the MIT-licensed, dependency-free socialfetch CLI. |
| `scripts/access/research_socialtoai.py` | G_root_access_tools_engine | Plan (and optionally make) one audited SocialToAI call for a research gap. |
| `scripts/access/research_unrestricted.py` | G_root_access_tools_engine | UNRESTRICTED capability engine for agent-wholly-reach 3.1 (operator build). |
| `scripts/access/research_wechat_channels_dataxapi_free.py` | G_root_access_tools_engine | DataXAPI free WeChat Channels comment export (first page, up to 30). |
| `scripts/capture_fliggy_reviews_1774.mjs` | G_root_access_tools_engine |  |
| `scripts/drl.py` | G_root_access_tools_engine | Unified CLI hub for deep-research-loop 3.1. |
| `scripts/engine/research_ach.py` | G_root_access_tools_engine | Analysis of Competing Hypotheses (ACH) and 2D Confidence Calibration engine (stdlib only). |
| `scripts/engine/research_calc_sandbox.py` | G_root_access_tools_engine | Reproducible Calculation & Tornado Sensitivity Sandbox for deep-research-loop 3.2. |
| `scripts/engine/research_citation_snowball.py` | G_root_access_tools_engine | Academic Citation Graph Snowballing + Retraction/Correction Checker. |
| `scripts/engine/research_comment_analytics.py` | G_root_access_tools_engine | Full-Corpus Quantitative Comment Analytics Pipeline for deep-research-loop 3.0.0. |
| `scripts/engine/research_community.py` | G_root_access_tools_engine | Per-run optional community-source consent and executor admission checks. |
| `scripts/engine/research_community_coverage.py` | G_root_access_tools_engine | Check current selected-platform search receipts and honest reading gaps. |
| `scripts/engine/research_deep_crawl.py` | G_root_access_tools_engine | Official Sitemap, RSS/Atom & Bounded Primary Link-Hop Engine (deep-research-loop 3.0.0). |
| `scripts/engine/research_deep_doc.py` | G_root_access_tools_engine | Deep Document & Structured Table Extractor (deep-research-loop 3.0.0). |
| `scripts/engine/research_evidence_graph.py` | G_root_access_tools_engine | Generate a zero-dependency interactive HTML Evidence Graph & Audit Dashboard (DRL 3.0). |
| `scripts/engine/research_global_breadth.py` | G_root_access_tools_engine | Multi-Lingual & Multi-Domain Global Breadth Connectors (deep-research-loop 3.0.0). |
| `scripts/engine/research_grounding_audit.py` | G_root_access_tools_engine | Pre-delivery sentence-level grounding, citation-drift, and numeric caliber auditor (stdlib only). |
| `scripts/engine/research_info_gain.py` | G_root_access_tools_engine | Information Gain / Anti-Spin Monitor and Living Research Diff (stdlib only). |
| `scripts/engine/research_primary_sources.py` | G_root_access_tools_engine | Structured Primary Source Connectors for deep-research-loop 3.0.0. |
| `scripts/engine/research_provenance_trace.py` | G_root_access_tools_engine | Internet-detective / lost-media provenance toolkit (stdlib-first). |
| `scripts/engine/research_source_memory.py` | G_root_access_tools_engine | Cross-Task Source Reputation & Terminology Knowledge Base (SQLite). |
| `scripts/research_qwen_native_writer.mjs` | G_root_access_tools_engine |  |
| `scripts/research_qwen_web_guest.mjs` | G_root_access_tools_engine |  |
| `scripts/research_weibo_sdk_replies.mjs` | G_root_access_tools_engine |  |
| `scripts/setup_crawler_runtimes.py` | G_root_access_tools_engine | Provision/verify the 9-tool web-crawler stack (DRL canonical vendor; AWR shares via sync/junctions). |
| `scripts/sync_roots.py` | G_root_access_tools_engine | Keep the two `scripts/` roots in lockstep (the deep-research-loop copy is authoritative). |
| `scripts/tools/research_acquisition_gap.py` | G_root_access_tools_engine | Targeted acquisition-gap adapters for info the ten-question audit could not fetch. |
| `scripts/tools/research_apify_actor.py` | G_root_access_tools_engine | Plan and optionally run one licensed Apify actor request. |
| `scripts/tools/research_audit_regress.py` | G_root_access_tools_engine | Re-audit every finished research run in a workspace (stdlib only). |
| `scripts/tools/research_cooperative.py` | G_root_access_tools_engine | Optional cooperating-role host setup and idle phase changes; no model/network tools. |
| `scripts/tools/research_crawlfeed.py` | G_root_access_tools_engine | Plan and optionally run one licensed Crawlfeed public-data request. |
| `scripts/tools/research_dashboard.py` | G_root_access_tools_engine | Research progress/article projection, static export or loopback live viewer. |
| `scripts/tools/research_frontier.py` | G_root_access_tools_engine | Optional source-duty review over existing runtime gaps/notes/leads/actions. |
| `scripts/tools/research_ledger.py` | G_root_access_tools_engine | Portable research-state checks and honest manuscript counts (stdlib only). |
| `scripts/tools/research_manuscript.py` | G_root_access_tools_engine | Assemble actual UTF-8 chapters into a durable, mechanically checked article. |
| `scripts/tools/research_record.py` | G_root_access_tools_engine | Fetch a URL and record it as a ledger source in one step (stdlib only). |
| `scripts/tools/research_state.py` | G_root_access_tools_engine | Cooperative research-state writer: prior-byte snapshots, ID preservation, key-stable appends. |
| `scripts/tools/research_workbench.py` | G_root_access_tools_engine | Ensure a detached, loopback-only, read-only research workbench. |
| `scripts/runtime/_safe_extract.py` | H_runtime | Safe, ZipSlip-checked, user-scoped archive extraction helper for research scripts. |
| `scripts/runtime/firecrawl_local_stack.py` | H_runtime | Manage the optional local Firecrawl self-hosted API stack (Docker Compose, localhost:3002). |
| `scripts/runtime/research_autoscraper.py` | H_runtime | AutoScraper adapter - learn lightweight HTML extraction rules from a few wanted samples. |
| `scripts/runtime/research_boundary_refresh_1197.py` | H_runtime | One-shot interface-level boundaries observed in turn 1197. |
| `scripts/runtime/research_browser_render.py` | H_runtime | Headless-browser renderer: the last rung for pages that ship no data in the HTML. |
| `scripts/runtime/research_browser_use.py` | H_runtime | browser-use bridge: LLM-driven browser agent for interactive scraping tasks. |
| `scripts/runtime/research_camoufox.py` | H_runtime | Camoufox/camoucat bridge: the Firefox-based anti-detect browser, optional tier. |
| `scripts/runtime/research_cloakbrowser.py` | H_runtime | CloakBrowser adapter — stealth Chromium that passes bot detection. |
| `scripts/runtime/research_crawl4ai.py` | H_runtime | Crawl4AI vendor tier: LLM-optimized Markdown extraction with a real browser. |
| `scripts/runtime/research_crawlee.py` | H_runtime | Crawlee adapter - Node.js Crawlee 4 (CheerioCrawler) HTTP/HTML crawl, bounded same-domain follow. |
| `scripts/runtime/research_crawlee_runner.mjs` | H_runtime |  |
| `scripts/runtime/research_curl_impersonate.py` | H_runtime | curl-impersonate adapter - browser TLS/HTTP2 fingerprint impersonation via real curl wrapper. |
| `scripts/runtime/research_egress.py` | H_runtime | Direct-vs-egress disambiguation: one dead TLS connection is not a platform verdict. |
| `scripts/runtime/research_egress_boundary.py` | H_runtime | Record bounded anonymous egress evidence for public research endpoints. |
| `scripts/runtime/research_egress_probe.py` | H_runtime | Egress reachability probe: separate "this machine cannot reach it" from "the platform blocked you". |
| `scripts/runtime/research_extract.py` | H_runtime | Readable-content extraction with the vendored extract-runtime (trafilatura + |
| `scripts/runtime/research_fetch_fallback.py` | H_runtime | Fetch a page through a ladder of transports instead of giving up at the first wall. |
| `scripts/runtime/research_fetch_shim.py` | H_runtime | One transport call that changes route inside itself instead of failing the adapter. |
| `scripts/runtime/research_jina_reader.py` | H_runtime | Public Jina Reader transport with the official China mirror first. |
| `scripts/runtime/research_lightpanda.py` | H_runtime | Lightpanda bridge: run the vendored Linux binary inside WSL2 and fetch pages |
| `scripts/runtime/research_logged_browser.py` | H_runtime | Read a public or user-authorized page in the local persistent browser. |
| `scripts/runtime/research_markitdown.py` | H_runtime | MarkItDown adapter - convert local documents or one URL to Markdown via Microsoft MarkItDown. |
| `scripts/runtime/research_mdream.py` | H_runtime | mdream bridge: the fastest HTML->Markdown converter (Rust core, zero deps), |
| `scripts/runtime/research_media_full_read.py` | H_runtime | Force full media acquisition and information extraction for research. |
| `scripts/runtime/research_pdf_layout.py` | H_runtime | Rebuild PDF text layout from Tm/TD positions -- for **line-oriented** PDFs only. |
| `scripts/runtime/research_pdf_text.py` | H_runtime | Extract text from CID-font PDFs using only the standard library. |
| `scripts/runtime/research_platform_search.py` | H_runtime | Robust public search across community platforms. |
| `scripts/runtime/research_public_browser.py` | H_runtime | Read one public social page through an optional headed-browser bridge. |
| `scripts/runtime/research_public_egress_route.py` | H_runtime | Probe direct and optional local anonymous proxy routes for public URLs. |
| `scripts/runtime/research_public_fetch_batch.py` | H_runtime | Batch fetch public URLs into hashed receipts (stdlib only; no cookies/login). |
| `scripts/runtime/research_public_index.py` | H_runtime | Anonymous Agent Reach web search without recording CLI health state. |
| `scripts/runtime/research_public_reader.py` | H_runtime | Read a public page through the third-party Jina reader, without login state. |
| `scripts/runtime/research_rea_proxy_capture.py` | H_runtime | Prepare a proxy-aware Edge CDP target for REA browser scenario capture. |
| `scripts/runtime/research_runtime.py` | H_runtime | Durable research dispatcher. Local readers execute; other tools use begin/finish. |
| `scripts/runtime/research_scrapling.py` | H_runtime | Scrapling adapter — optional stealth/Cloudflare tier via an isolated venv. |
| `scripts/runtime/research_scrapling_gate.py` | H_runtime | Mandatory Scrapling full-method gate for every platform research item. |
| `scripts/runtime/research_scraptool.py` | H_runtime | scrapper-tool bridge: curl-cffi TLS-impersonation ladder for protected pages. |
| `scripts/runtime/research_scrapy.py` | H_runtime | Scrapy adapter - isolated Scrapy framework crawl for one URL (optional same-domain following). |
| `scripts/runtime/research_search_backends.py` | H_runtime | Multi-backend web search scheduler with failure-mode classification. |
| `scripts/runtime/research_social_search.py` | H_runtime | Plan per-platform searches and read three narrow public metadata/embed APIs. |
| `scripts/runtime/research_upstream_cli.py` | H_runtime | Passthrough bridge to upstream-native CLIs in the vendored runtimes. |
| `scripts/runtime/research_video_ytdlp.py` | H_runtime | Search or download YouTube/Bilibili videos and read public TikTok/Instagram/Douyin |
