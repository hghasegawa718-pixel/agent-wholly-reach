# scripts 索引（agent-wholly-reach）

生成时间：2026-12-26 · 文件总数：**330**（.py/.mjs/.cjs；不含缓存/虚拟环境）

**AWR = 平台获取层（DRL 的子集）**；只放读取、搜索、抓取、解析、访问回退及其运行支撑。DRL 内置同一套获取层并追加研究能力；研究/写作/证据综合脚本不放AWR。

**2026-12-21 回填**：25个原先只在DRL的获取类文件已补齐（社交MCP/需求清单、public metadata/text、visible Tieba/YouTube/Tumblr/Weibo、YouTube transcript、logged browser、CrawlFeed等）；DRL 也已纳入AWR全套核心与平台脚本。

## 平台获取/侦探重点入口（2026-12-20~21 新增或增强）

| 脚本 | 角色 | 用法/备注 |
|---|---|---|
| `awr.py` / `agent_wholly_reach/`（包根） | AWR平台获取CLI与引擎（两份skill均已内置） | `python awr.py get <URL>` / `find` / `run ...`；版本：`python awr.py version`；AWR定位为平台获取子集 |
| `scripts/drl.py` | 研究枢纽；`detective` 路由provenance工具 | `python scripts/drl.py detective <version / sources / inspect / compare / wayback / add / report> ...` |
| `scripts/engine/research_provenance_trace.py` | 失传媒体/物证溯源工具箱（stdlib-first） | `inspect`物品固定 / `compare`母本比对 / `wayback`CDX考古 / `sources`资源地图 / `add`入案 / `report`出稿；测试`tests/test_provenance_trace_detective.py` |
| `scripts/adapters/baidu/research_tieba_aiotieba.py` | 贴吧只读适配器（aiotieba 4.8.4） | `--action threads --forum <吧>` / `search --input <词>` / `thread --input <tid或/p/链接> --pages N --comment-limit 200`；输出`tieba-aiotieba-result.json`；见README 6.1 |
| `scripts/adapters/sohu/research_sohu_author_feed.py` | 搜狐公开作者页XHR feed捕获（CloakBrowser） | `--uid <uid> --output-dir DIR --max-pages N --num 10 --wait-ms 12000 --attempts 1`；滑块返回`WALL_SLIDER`；只覆盖公开feed，旧rVideo边界见README 6.4/领域档案 |
| `scripts/sync_roots.py`（仅DRL） | 两个skill脚本根同步/子集审计 | `--check`列出共享漂移和AWR多出的脚本；默认修复共享DRL→AWR，并把AWR-only脚本回填DRL；DRL-only研究脚本不自动搬AWR |

> 纯研究/写作/证据综合/工作台脚本（ACH、grounding audit、comment analytics、calc、ledger、manuscript、dashboard等）只属于DRL，不是AWR平台获取层的一部分。

## 分组统计

| 分组 | 数量 |
|---|---:|
| access | 12 |
| adapters/amap | 2 |
| adapters/baidu | 4 |
| adapters/bilibili | 34 |
| adapters/bluesky | 1 |
| adapters/ctrip | 4 |
| adapters/dianping | 3 |
| adapters/douban | 4 |
| adapters/douyin | 11 |
| adapters/facebook | 7 |
| adapters/fliggy | 2 |
| adapters/github | 1 |
| adapters/instagram | 16 |
| adapters/jd | 1 |
| adapters/kuaishou | 8 |
| adapters/mafengwo | 3 |
| adapters/misc | 32 |
| adapters/qq | 3 |
| adapters/reddit | 16 |
| adapters/smzdm | 2 |
| adapters/sohu | 1 |
| adapters/tiktok | 8 |
| adapters/tumblr | 12 |
| adapters/v2ex | 1 |
| adapters/wechat | 14 |
| adapters/weibo | 10 |
| adapters/x | 16 |
| adapters/xhs | 10 |
| adapters/xianyu | 3 |
| adapters/xueqiu | 1 |
| adapters/youtube | 8 |
| adapters/zhihu | 9 |
| engine | 15 |
| runtime | 34 |
| tools | 4 |
| （根） | 9 |

## access（12）

- `scripts/access/authorized_recipes.py`
- `scripts/access/research_access_doctor.py`
- `scripts/access/research_agent_reach.py`
- `scripts/access/research_agent_reach_setup.py`
- `scripts/access/research_authorized_browser.py`
- `scripts/access/research_dataxapi.py`
- `scripts/access/research_everyinfra.py`
- `scripts/access/research_fetcher_sh.py`
- `scripts/access/research_official_api.py`
- `scripts/access/research_socialfetch.py`
- `scripts/access/research_socialtoai.py`
- `scripts/access/research_unrestricted.py`

## adapters/amap（2）

- `scripts/adapters/amap/research_amap_review_gate.py`
- `scripts/adapters/amap/research_amap_search_browser.py`

## adapters/baidu（4）

- `scripts/adapters/baidu/research_baidu_map_comments.py`
- `scripts/adapters/baidu/research_baidu_map_places.py`
- `scripts/adapters/baidu/research_tieba_aiotieba.py`
- `scripts/adapters/baidu/research_visible_tieba.py`

## adapters/bilibili（34）

- `scripts/adapters/bilibili/research_bilibili_all_layers.py`
- `scripts/adapters/bilibili/research_bilibili_article.py`
- `scripts/adapters/bilibili/research_bilibili_article_media.py`
- `scripts/adapters/bilibili/research_bilibili_article_wbi_tree.py`
- `scripts/adapters/bilibili/research_bilibili_bas_package.py`
- `scripts/adapters/bilibili/research_bilibili_comments.py`
- `scripts/adapters/bilibili/research_bilibili_danmaku_browser.py`
- `scripts/adapters/bilibili/research_bilibili_danmaku_corpus.py`
- `scripts/adapters/bilibili/research_bilibili_danmaku_direct_segments.py`
- `scripts/adapters/bilibili/research_bilibili_danmaku_meta.py`
- `scripts/adapters/bilibili/research_bilibili_danmaku_segments.py`
- `scripts/adapters/bilibili/research_bilibili_danmaku_union.py`
- `scripts/adapters/bilibili/research_bilibili_danmaku_wbi_app.py`
- `scripts/adapters/bilibili/research_bilibili_danmaku_xml.py`
- `scripts/adapters/bilibili/research_bilibili_dual_cursor_tree.py`
- `scripts/adapters/bilibili/research_bilibili_dynamic_browser.py`
- `scripts/adapters/bilibili/research_bilibili_dynamic_browser_comments.py`
- `scripts/adapters/bilibili/research_bilibili_dynamic_comments.py`
- `scripts/adapters/bilibili/research_bilibili_dynamic_guest_limit.py`
- `scripts/adapters/bilibili/research_bilibili_dynamic_media.py`
- `scripts/adapters/bilibili/research_bilibili_dynamic_oid_comments.py`
- `scripts/adapters/bilibili/research_bilibili_dynamic_pn_boundary.py`
- `scripts/adapters/bilibili/research_bilibili_dynamic_reply_tree.py`
- `scripts/adapters/bilibili/research_bilibili_dynamic_route_probe.py`
- `scripts/adapters/bilibili/research_bilibili_dynamic_tree_full.py`
- `scripts/adapters/bilibili/research_bilibili_guest_limit_routes.py`
- `scripts/adapters/bilibili/research_bilibili_main_roots.py`
- `scripts/adapters/bilibili/research_bilibili_union_tree.py`
- `scripts/adapters/bilibili/research_bilibili_wbi_comments.py`
- `scripts/adapters/bilibili/research_bilibili_wbi_core.py`
- `scripts/adapters/bilibili/research_bilibili_wbi_search.py`
- `scripts/adapters/bilibili/research_bilibili_wbi_typed_comments.py`
- `scripts/adapters/bilibili/research_bilibili_wbi_union.py`
- `scripts/adapters/bilibili/research_social_content.py`

## adapters/bluesky（1）

- `scripts/adapters/bluesky/research_bluesky_public.py`

## adapters/ctrip（4）

- `scripts/adapters/ctrip/research_ctrip_ask.py`
- `scripts/adapters/ctrip/research_ctrip_ask_browser.py`
- `scripts/adapters/ctrip/research_ctrip_comments.py`
- `scripts/adapters/ctrip/research_ctrip_travel.py`

## adapters/dianping（3）

- `scripts/adapters/dianping/research_dianping_rank.py`
- `scripts/adapters/dianping/research_dianping_rank_pages.py`
- `scripts/adapters/dianping/research_dianping_review_boundary.py`

## adapters/douban（4）

- `scripts/adapters/douban/research_douban_comment_replies.py`
- `scripts/adapters/douban/research_douban_group_topic.py`
- `scripts/adapters/douban/research_douban_rexxar_tree.py`
- `scripts/adapters/douban/research_douban_topic_closure.py`

## adapters/douyin（11）

- `scripts/adapters/douyin/research_douyin_abogus.py`
- `scripts/adapters/douyin/research_douyin_browser_api.py`
- `scripts/adapters/douyin/research_douyin_child_replies_sfkj.py`
- `scripts/adapters/douyin/research_douyin_comments.py`
- `scripts/adapters/douyin/research_douyin_complete_reply_tree.py`
- `scripts/adapters/douyin/research_douyin_native_scroll.py`
- `scripts/adapters/douyin/research_douyin_reply_boundary.py`
- `scripts/adapters/douyin/research_douyin_reply_gate.py`
- `scripts/adapters/douyin/research_douyin_reply_tree_sfkj.py`
- `scripts/adapters/douyin/research_douyin_video.py`
- `scripts/adapters/douyin/research_douyin_video_media.py`

## adapters/facebook（7）

- `scripts/adapters/facebook/research_adlicio_comments.py`
- `scripts/adapters/facebook/research_facebook_adlicio.py`
- `scripts/adapters/facebook/research_facebook_cli.py`
- `scripts/adapters/facebook/research_facebook_comment_plugin_boundary.py`
- `scripts/adapters/facebook/research_facebook_jina_comments.py`
- `scripts/adapters/facebook/research_facebook_mobile_replies.py`
- `scripts/adapters/facebook/research_facebook_permalink_comments.py`

## adapters/fliggy（2）

- `scripts/adapters/fliggy/research_fliggy_detail.py`
- `scripts/adapters/fliggy/research_fliggy_jina_detail.py`

## adapters/github（1）

- `scripts/adapters/github/research_github.py`

## adapters/instagram（16）

- `scripts/adapters/instagram/instagram_anon_pagination.mjs`
- `scripts/adapters/instagram/research_instagram_adlicio.py`
- `scripts/adapters/instagram/research_instagram_anon_comments.py`
- `scripts/adapters/instagram/research_instagram_comment_union.py`
- `scripts/adapters/instagram/research_instagram_current_docids.py`
- `scripts/adapters/instagram/research_instagram_embed.py`
- `scripts/adapters/instagram/research_instagram_http_comments.py`
- `scripts/adapters/instagram/research_instagram_igwatcher_replies.py`
- `scripts/adapters/instagram/research_instagram_jina_comments.py`
- `scripts/adapters/instagram/research_instagram_loggedout_comments.py`
- `scripts/adapters/instagram/research_instagram_public_graphql.py`
- `scripts/adapters/instagram/research_instagram_public_posts.py`
- `scripts/adapters/instagram/research_instagram_session_replies.py`
- `scripts/adapters/instagram/research_instagram_ssr_comments.py`
- `scripts/adapters/instagram/research_instagram_toolzer_union.py`
- `scripts/adapters/instagram/research_instagram_video_media.py`

## adapters/jd（1）

- `scripts/adapters/jd/research_jd_comment_gate.py`

## adapters/kuaishou（8）

- `scripts/adapters/kuaishou/research_kuaishou_amagi_comments.py`
- `scripts/adapters/kuaishou/research_kuaishou_comment_closure.py`
- `scripts/adapters/kuaishou/research_kuaishou_comment_union.py`
- `scripts/adapters/kuaishou/research_kuaishou_dom_comments.py`
- `scripts/adapters/kuaishou/research_kuaishou_h5_photo.py`
- `scripts/adapters/kuaishou/research_kuaishou_sub_gate.py`
- `scripts/adapters/kuaishou/research_kuaishou_tesla_tree.py`
- `scripts/adapters/kuaishou/research_kuaishou_video_media.py`

## adapters/mafengwo（3）

- `scripts/adapters/mafengwo/research_mafengwo_poi_comments.py`
- `scripts/adapters/mafengwo/research_mafengwo_weng.py`
- `scripts/adapters/mafengwo/research_mafengwo_wxapp_closure_1775.py`

## adapters/misc（32）

- `scripts/adapters/misc/egress_manager.py`
- `scripts/adapters/misc/research_anonymous_boundary.py`
- `scripts/adapters/misc/research_anonymous_boundary_refresh_1213.py`
- `scripts/adapters/misc/research_domain_recon.py`
- `scripts/adapters/misc/research_feedgrab.py`
- `scripts/adapters/misc/research_firecrawl.py`
- `scripts/adapters/misc/research_gallery_dl.py`
- `scripts/adapters/misc/research_generic_article.py`
- `scripts/adapters/misc/research_gravatar.py`
- `scripts/adapters/misc/research_holehe.py`
- `scripts/adapters/misc/research_licensed_social.py`
- `scripts/adapters/misc/research_maigret.py`
- `scripts/adapters/misc/research_media_discovery_enforce.py`
- `scripts/adapters/misc/research_nodriver.py`
- `scripts/adapters/misc/research_openosint.py`
- `scripts/adapters/misc/research_platform_matrix.py`
- `scripts/adapters/misc/research_public_metadata.py`
- `scripts/adapters/misc/research_public_source_reader.py`
- `scripts/adapters/misc/research_public_text.py`
- `scripts/adapters/misc/research_qwen_openrouter.py`
- `scripts/adapters/misc/research_qwen_web_guest.py`
- `scripts/adapters/misc/research_receipt_archive.py`
- `scripts/adapters/misc/research_rsshub_feed.py`
- `scripts/adapters/misc/research_scholar_search.py`
- `scripts/adapters/misc/research_session_fetch.py`
- `scripts/adapters/misc/research_sherlock.py`
- `scripts/adapters/misc/research_social_mcp.py`
- `scripts/adapters/misc/research_visible_domestic.py`
- `scripts/adapters/misc/research_visible_social.py`
- `scripts/adapters/misc/research_wayback.py`
- `scripts/adapters/misc/research_wmn.py`
- `scripts/adapters/misc/research_zocialcomment_comments.py`

## adapters/qq（3）

- `scripts/adapters/qq/research_qq_channel.py`
- `scripts/adapters/qq/research_qq_channel_comments.py`
- `scripts/adapters/qq/research_qq_channel_replies.py`

## adapters/reddit（16）

- `scripts/adapters/reddit/research_adlicio_reddit_search.py`
- `scripts/adapters/reddit/research_reddit_adlicio.py`
- `scripts/adapters/reddit/research_reddit_archive.py`
- `scripts/adapters/reddit/research_reddit_arctic_window.py`
- `scripts/adapters/reddit/research_reddit_fetcher.py`
- `scripts/adapters/reddit/research_reddit_gql.py`
- `scripts/adapters/reddit/research_reddit_light.py`
- `scripts/adapters/reddit/research_reddit_oauth.py`
- `scripts/adapters/reddit/research_reddit_post_body.py`
- `scripts/adapters/reddit/research_reddit_public.py`
- `scripts/adapters/reddit/research_reddit_read.py`
- `scripts/adapters/reddit/research_reddit_receipt_union.py`
- `scripts/adapters/reddit/research_reddit_redlib.py`
- `scripts/adapters/reddit/research_reddit_redlib_jina.py`
- `scripts/adapters/reddit/research_reddit_video_media.py`
- `scripts/adapters/reddit/research_redlib_cursor.py`

## adapters/smzdm（2）

- `scripts/adapters/smzdm/research_smzdm_article.py`
- `scripts/adapters/smzdm/research_smzdm_comments.py`

## adapters/sohu（1）

- `scripts/adapters/sohu/research_sohu_author_feed.py`

## adapters/tiktok（8）

- `scripts/adapters/tiktok/research_tiktok_adlicio.py`
- `scripts/adapters/tiktok/research_tiktok_cli.py`
- `scripts/adapters/tiktok/research_tiktok_cli_meta.py`
- `scripts/adapters/tiktok/research_tiktok_comments.py`
- `scripts/adapters/tiktok/research_tiktok_direct_replies.py`
- `scripts/adapters/tiktok/research_tiktok_region_gate.py`
- `scripts/adapters/tiktok/research_tiktok_signed_comments.py`
- `scripts/adapters/tiktok/research_tiktok_signed_media.py`

## adapters/tumblr（12）

- `scripts/adapters/tumblr/research_tumblr_bare_embed_boundary.py`
- `scripts/adapters/tumblr/research_tumblr_canonical_notes.py`
- `scripts/adapters/tumblr/research_tumblr_notes.py`
- `scripts/adapters/tumblr/research_tumblr_oembed.py`
- `scripts/adapters/tumblr/research_tumblr_post.py`
- `scripts/adapters/tumblr/research_tumblr_post_media.py`
- `scripts/adapters/tumblr/research_tumblr_public.py`
- `scripts/adapters/tumblr/research_tumblr_readv1.py`
- `scripts/adapters/tumblr/research_tumblr_reply_union.py`
- `scripts/adapters/tumblr/research_tumblr_resolve.py`
- `scripts/adapters/tumblr/research_tumblr_thread.py`
- `scripts/adapters/tumblr/research_visible_tumblr.py`

## adapters/v2ex（1）

- `scripts/adapters/v2ex/research_v2ex.py`

## adapters/wechat（14）

- `scripts/adapters/wechat/research_sogou_wechat.py`
- `scripts/adapters/wechat/research_wechat_channels.py`
- `scripts/adapters/wechat/research_wechat_channels_preview_api.py`
- `scripts/adapters/wechat/research_wechat_channels_video_media.py`
- `scripts/adapters/wechat/research_wechat_channels_wxdl.py`
- `scripts/adapters/wechat/research_wechat_channels_wxdl_api.py`
- `scripts/adapters/wechat/research_wechat_comment_jina.py`
- `scripts/adapters/wechat/research_wechat_comment_token_variants.py`
- `scripts/adapters/wechat/research_wechat_index_body.py`
- `scripts/adapters/wechat/research_wechat_message_digest.py`
- `scripts/adapters/wechat/research_wechat_mp_article.py`
- `scripts/adapters/wechat/research_wechat_mp_comments.py`
- `scripts/adapters/wechat/research_wechat_search.py`
- `scripts/adapters/wechat/research_wechat_search_baidu.py`

## adapters/weibo（10）

- `scripts/adapters/weibo/research_weibo_comments.py`
- `scripts/adapters/weibo/research_weibo_jina_hotflow.py`
- `scripts/adapters/weibo/research_weibo_light.py`
- `scripts/adapters/weibo/research_weibo_pc_search.py`
- `scripts/adapters/weibo/research_weibo_public.py`
- `scripts/adapters/weibo/research_weibo_receipt_union.py`
- `scripts/adapters/weibo/research_weibo_search.py`
- `scripts/adapters/weibo/research_weibo_session_deep.py`
- `scripts/adapters/weibo/research_weibo_video_media.py`
- `scripts/adapters/weibo/research_weibo_visitor_boundary.py`

## adapters/x（16）

- `scripts/adapters/x/research_anon_tweet.py`
- `scripts/adapters/x/research_nitter_instances.py`
- `scripts/adapters/x/research_nitter_public.py`
- `scripts/adapters/x/research_nitter_readiness.py`
- `scripts/adapters/x/research_nitter_rss_union.py`
- `scripts/adapters/x/research_nitter_search_rss_1180.py`
- `scripts/adapters/x/research_x_adlicio_profile.py`
- `scripts/adapters/x/research_x_cli.py`
- `scripts/adapters/x/research_x_following_public.py`
- `scripts/adapters/x/research_x_guest_gql.py`
- `scripts/adapters/x/research_x_list_public.py`
- `scripts/adapters/x/research_x_public.py`
- `scripts/adapters/x/research_x_syndication_timeline.py`
- `scripts/adapters/x/research_x_twitterviewer.py`
- `scripts/adapters/x/research_x_video_media.py`
- `scripts/adapters/x/research_x_xcrap.py`

## adapters/xhs（10）

- `scripts/adapters/xhs/research_xhs_api.py`
- `scripts/adapters/xhs/research_xhs_browser.py`
- `scripts/adapters/xhs/research_xhs_comment_boundary.py`
- `scripts/adapters/xhs/research_xhs_comments_guest.py`
- `scripts/adapters/xhs/research_xhs_dom_full.py`
- `scripts/adapters/xhs/research_xhs_note_media.py`
- `scripts/adapters/xhs/research_xhs_notes.py`
- `scripts/adapters/xhs/research_xhs_rednote_comments.py`
- `scripts/adapters/xhs/research_xhs_ssr_note.py`
- `scripts/adapters/xhs/research_xhs_ssr_state.py`

## adapters/xianyu（3）

- `scripts/adapters/xianyu/research_xianyu_item_mtop.py`
- `scripts/adapters/xianyu/research_xianyu_recommend.mjs`
- `scripts/adapters/xianyu/research_xianyu_recommend.py`

## adapters/xueqiu（1）

- `scripts/adapters/xueqiu/research_xueqiu.py`

## adapters/youtube（8）

- `scripts/adapters/youtube/research_visible_youtube.py`
- `scripts/adapters/youtube/research_youtube_comments_api.py`
- `scripts/adapters/youtube/research_youtube_invidious_direct_tree.py`
- `scripts/adapters/youtube/research_youtube_invidious_tree.py`
- `scripts/adapters/youtube/research_youtube_nested_tree.py`
- `scripts/adapters/youtube/research_youtube_piped_tree.py`
- `scripts/adapters/youtube/research_youtube_subtitle.py`
- `scripts/adapters/youtube/research_youtube_transcript.py`

## adapters/zhihu（9）

- `scripts/adapters/zhihu/research_zhihu_answer_comments.py`
- `scripts/adapters/zhihu/research_zhihu_article_comments.py`
- `scripts/adapters/zhihu/research_zhihu_article_cursor_comments.py`
- `scripts/adapters/zhihu/research_zhihu_question.py`
- `scripts/adapters/zhihu/research_zhihu_question_answer_corpus.py`
- `scripts/adapters/zhihu/research_zhihu_question_hot_comments.mjs`
- `scripts/adapters/zhihu/research_zhihu_question_hot_comments.py`
- `scripts/adapters/zhihu/research_zhihu_salt_market.py`
- `scripts/adapters/zhihu/research_zhihu_tardis.py`

## engine（15）

- `scripts/engine/research_ach.py`
- `scripts/engine/research_calc_sandbox.py`
- `scripts/engine/research_citation_snowball.py`
- `scripts/engine/research_comment_analytics.py`
- `scripts/engine/research_community.py`
- `scripts/engine/research_community_coverage.py`
- `scripts/engine/research_deep_crawl.py`
- `scripts/engine/research_deep_doc.py`
- `scripts/engine/research_evidence_graph.py`
- `scripts/engine/research_global_breadth.py`
- `scripts/engine/research_grounding_audit.py`
- `scripts/engine/research_info_gain.py`
- `scripts/engine/research_primary_sources.py`
- `scripts/engine/research_provenance_trace.py`
- `scripts/engine/research_source_memory.py`

## runtime（42）

- `scripts/runtime/_safe_extract.py`
- `scripts/runtime/firecrawl_local_stack.py`
- `scripts/runtime/research_autoscraper.py`
- `scripts/runtime/research_boundary_refresh_1197.py`
- `scripts/runtime/research_browser_render.py`
- `scripts/runtime/research_browser_use.py`
- `scripts/runtime/research_camoufox.py`
- `scripts/runtime/research_cloakbrowser.py`
- `scripts/runtime/research_crawl4ai.py`
- `scripts/runtime/research_crawlee.py`
- `scripts/runtime/research_crawlee_runner.mjs`
- `scripts/runtime/research_curl_impersonate.py`
- `scripts/runtime/research_egress.py`
- `scripts/runtime/research_egress_boundary.py`
- `scripts/runtime/research_egress_probe.py`
- `scripts/runtime/research_extract.py`
- `scripts/runtime/research_fetch_fallback.py`
- `scripts/runtime/research_fetch_shim.py`
- `scripts/runtime/research_jina_reader.py`
- `scripts/runtime/research_lightpanda.py`
- `scripts/runtime/research_logged_browser.py`
- `scripts/runtime/research_markitdown.py`
- `scripts/runtime/research_mdream.py`
- `scripts/runtime/research_media_full_read.py`
- `scripts/runtime/research_pdf_layout.py`
- `scripts/runtime/research_pdf_text.py`
- `scripts/runtime/research_platform_search.py`
- `scripts/runtime/research_public_browser.py`
- `scripts/runtime/research_public_egress_route.py`
- `scripts/runtime/research_public_fetch_batch.py`
- `scripts/runtime/research_public_index.py`
- `scripts/runtime/research_public_reader.py`
- `scripts/runtime/research_rea_proxy_capture.py`
- `scripts/runtime/research_runtime.py`
- `scripts/runtime/research_scrapling.py`
- `scripts/runtime/research_scrapling_gate.py`
- `scripts/runtime/research_scraptool.py`
- `scripts/runtime/research_scrapy.py`
- `scripts/runtime/research_search_backends.py`
- `scripts/runtime/research_social_search.py`
- `scripts/runtime/research_upstream_cli.py`
- `scripts/runtime/research_video_ytdlp.py`


## tools（4）

- `scripts/tools/research_acquisition_gap.py`
- `scripts/tools/research_apify_actor.py`
- `scripts/tools/research_crawlfeed.py`
- `scripts/tools/research_frontier.py`

## （根）（10）

- `scripts/_paths.py`
- `scripts/capture_fliggy_reviews_1774.mjs`
- `scripts/drl.py`
- `scripts/research_cooperative_host.cjs`
- `scripts/research_host_bridge.cjs`
- `scripts/research_qwen_native_writer.mjs`
- `scripts/research_qwen_web_guest.mjs`
- `scripts/research_result_store.cjs`
- `scripts/research_weibo_sdk_replies.mjs`
- `scripts/setup_crawler_runtimes.py`
