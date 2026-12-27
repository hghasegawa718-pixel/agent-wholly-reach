# scripts 索引（agent-wholly-reach）
生成时间：2026-12-27 · 文件总数：**346**（.py/.mjs/.js；排除 `__pycache__`/`node_modules`/`.venv`/`vendor`/`assets`）
**AWR = 平台获取层（DRL 的子集）**；只放读取、搜索、抓取、解析、访问回退及其运行支撑。研究/写作/证据综合脚本不放 AWR。
本文件列出的 346 个脚本全部包含在 DRL 的 364 个脚本全量审计中；逐脚本报告见 `docs/adapter-audit/groups/`。
## 目录统计
| 目录 | 数量 |
|---|---:|
| `access/authorized_recipes.py` | 1 |
| `access/research_access_doctor.py` | 1 |
| `access/research_agent_reach.py` | 1 |
| `access/research_agent_reach_setup.py` | 1 |
| `access/research_authorized_browser.py` | 1 |
| `access/research_dataxapi.py` | 1 |
| `access/research_dataxapi_free_export.py` | 1 |
| `access/research_everyinfra.py` | 1 |
| `access/research_feedmcp.py` | 1 |
| `access/research_fetcher_sh.py` | 1 |
| `access/research_official_api.py` | 1 |
| `access/research_socialfetch.py` | 1 |
| `access/research_socialtoai.py` | 1 |
| `access/research_unrestricted.py` | 1 |
| `access/research_wechat_channels_dataxapi_free.py` | 1 |
| `adapters/amap` | 2 |
| `adapters/baidu` | 4 |
| `adapters/bilibili` | 34 |
| `adapters/bluesky` | 1 |
| `adapters/ctrip` | 4 |
| `adapters/dianping` | 6 |
| `adapters/douban` | 4 |
| `adapters/douyin` | 14 |
| `adapters/facebook` | 7 |
| `adapters/fliggy` | 2 |
| `adapters/github` | 1 |
| `adapters/instagram` | 18 |
| `adapters/jd` | 1 |
| `adapters/kuaishou` | 8 |
| `adapters/mafengwo` | 3 |
| `adapters/misc` | 34 |
| `adapters/qq` | 3 |
| `adapters/reddit` | 16 |
| `adapters/smzdm` | 3 |
| `adapters/sohu` | 1 |
| `adapters/tiktok` | 8 |
| `adapters/tumblr` | 12 |
| `adapters/v2ex` | 1 |
| `adapters/wechat` | 15 |
| `adapters/weibo` | 10 |
| `adapters/x` | 16 |
| `adapters/xhs` | 12 |
| `adapters/xianyu` | 4 |
| `adapters/xueqiu` | 1 |
| `adapters/youtube` | 8 |
| `adapters/zhihu` | 10 |
| `engine/research_ach.py` | 1 |
| `engine/research_calc_sandbox.py` | 1 |
| `engine/research_citation_snowball.py` | 1 |
| `engine/research_comment_analytics.py` | 1 |
| `engine/research_community.py` | 1 |
| `engine/research_community_coverage.py` | 1 |
| `engine/research_deep_crawl.py` | 1 |
| `engine/research_deep_doc.py` | 1 |
| `engine/research_evidence_graph.py` | 1 |
| `engine/research_global_breadth.py` | 1 |
| `engine/research_grounding_audit.py` | 1 |
| `engine/research_info_gain.py` | 1 |
| `engine/research_primary_sources.py` | 1 |
| `engine/research_provenance_trace.py` | 1 |
| `engine/research_source_memory.py` | 1 |
| `root` | 7 |
| `runtime/_safe_extract.py` | 1 |
| `runtime/firecrawl_local_stack.py` | 1 |
| `runtime/research_autoscraper.py` | 1 |
| `runtime/research_boundary_refresh_1197.py` | 1 |
| `runtime/research_browser_render.py` | 1 |
| `runtime/research_browser_use.py` | 1 |
| `runtime/research_camoufox.py` | 1 |
| `runtime/research_cloakbrowser.py` | 1 |
| `runtime/research_crawl4ai.py` | 1 |
| `runtime/research_crawlee.py` | 1 |
| `runtime/research_crawlee_runner.mjs` | 1 |
| `runtime/research_curl_impersonate.py` | 1 |
| `runtime/research_egress.py` | 1 |
| `runtime/research_egress_boundary.py` | 1 |
| `runtime/research_egress_probe.py` | 1 |
| `runtime/research_extract.py` | 1 |
| `runtime/research_fetch_fallback.py` | 1 |
| `runtime/research_fetch_shim.py` | 1 |
| `runtime/research_jina_reader.py` | 1 |
| `runtime/research_lightpanda.py` | 1 |
| `runtime/research_logged_browser.py` | 1 |
| `runtime/research_markitdown.py` | 1 |
| `runtime/research_mdream.py` | 1 |
| `runtime/research_media_full_read.py` | 1 |
| `runtime/research_pdf_layout.py` | 1 |
| `runtime/research_pdf_text.py` | 1 |
| `runtime/research_platform_search.py` | 1 |
| `runtime/research_public_browser.py` | 1 |
| `runtime/research_public_egress_route.py` | 1 |
| `runtime/research_public_fetch_batch.py` | 1 |
| `runtime/research_public_index.py` | 1 |
| `runtime/research_public_reader.py` | 1 |
| `runtime/research_rea_proxy_capture.py` | 1 |
| `runtime/research_runtime.py` | 1 |
| `runtime/research_scrapling.py` | 1 |
| `runtime/research_scrapling_gate.py` | 1 |
| `runtime/research_scraptool.py` | 1 |
| `runtime/research_scrapy.py` | 1 |
| `runtime/research_search_backends.py` | 1 |
| `runtime/research_social_search.py` | 1 |
| `runtime/research_upstream_cli.py` | 1 |
| `runtime/research_video_ytdlp.py` | 1 |
| `tools/research_acquisition_gap.py` | 1 |
| `tools/research_apify_actor.py` | 1 |
| `tools/research_crawlfeed.py` | 1 |
| `tools/research_frontier.py` | 1 |

## 平台/任务入口速查
- 平台获取主入口：`awr.py` / `awr.ps1` / `scripts/drl.py`（DRL） / `agent_wholly_reach/`；配置、凭据与边界见 `README.md`、`SKILL.md`、`docs/adapter-audit/README.md`。
- 具体任务的**正确组合**见 `docs/adapter-audit/README.md` 的“按平台/场景的正确组合搭配”表与 `docs/adapter-audit/CAPABILITY_MATRIX.md`。

## 全量脚本列表

### root
- `scripts/_paths.py`

### access
- `scripts/access/authorized_recipes.py`
- `scripts/access/research_access_doctor.py`
- `scripts/access/research_agent_reach.py`
- `scripts/access/research_agent_reach_setup.py`
- `scripts/access/research_authorized_browser.py`
- `scripts/access/research_dataxapi.py`
- `scripts/access/research_dataxapi_free_export.py`
- `scripts/access/research_everyinfra.py`
- `scripts/access/research_feedmcp.py`
- `scripts/access/research_fetcher_sh.py`
- `scripts/access/research_official_api.py`
- `scripts/access/research_socialfetch.py`
- `scripts/access/research_socialtoai.py`
- `scripts/access/research_unrestricted.py`
- `scripts/access/research_wechat_channels_dataxapi_free.py`

### adapters/amap
- `scripts/adapters/amap/research_amap_review_gate.py`
- `scripts/adapters/amap/research_amap_search_browser.py`

### adapters/baidu
- `scripts/adapters/baidu/research_baidu_map_comments.py`
- `scripts/adapters/baidu/research_baidu_map_places.py`
- `scripts/adapters/baidu/research_tieba_aiotieba.py`
- `scripts/adapters/baidu/research_visible_tieba.py`

### adapters/bilibili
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

### adapters/bluesky
- `scripts/adapters/bluesky/research_bluesky_public.py`

### adapters/ctrip
- `scripts/adapters/ctrip/research_ctrip_ask.py`
- `scripts/adapters/ctrip/research_ctrip_ask_browser.py`
- `scripts/adapters/ctrip/research_ctrip_comments.py`
- `scripts/adapters/ctrip/research_ctrip_travel.py`

### adapters/dianping
- `scripts/adapters/dianping/research_dianping_rank.py`
- `scripts/adapters/dianping/research_dianping_rank_pages.py`
- `scripts/adapters/dianping/research_dianping_review_boundary.py`
- `scripts/adapters/dianping/research_dianping_reviews_index.py`
- `scripts/adapters/dianping/research_dianping_search.py`
- `scripts/adapters/dianping/research_dianping_shop.py`

### adapters/douban
- `scripts/adapters/douban/research_douban_comment_replies.py`
- `scripts/adapters/douban/research_douban_group_topic.py`
- `scripts/adapters/douban/research_douban_rexxar_tree.py`
- `scripts/adapters/douban/research_douban_topic_closure.py`

### adapters/douyin
- `scripts/adapters/douyin/research_douyin_abogus.py`
- `scripts/adapters/douyin/research_douyin_browser_api.py`
- `scripts/adapters/douyin/research_douyin_child_replies_sfkj.py`
- `scripts/adapters/douyin/research_douyin_comments.py`
- `scripts/adapters/douyin/research_douyin_comments_pages.py`
- `scripts/adapters/douyin/research_douyin_complete_reply_tree.py`
- `scripts/adapters/douyin/research_douyin_detail.py`
- `scripts/adapters/douyin/research_douyin_native_scroll.py`
- `scripts/adapters/douyin/research_douyin_reply_boundary.py`
- `scripts/adapters/douyin/research_douyin_reply_gate.py`
- `scripts/adapters/douyin/research_douyin_reply_tree_sfkj.py`
- `scripts/adapters/douyin/research_douyin_search.py`
- `scripts/adapters/douyin/research_douyin_video.py`
- `scripts/adapters/douyin/research_douyin_video_media.py`

### adapters/facebook
- `scripts/adapters/facebook/research_adlicio_comments.py`
- `scripts/adapters/facebook/research_facebook_adlicio.py`
- `scripts/adapters/facebook/research_facebook_cli.py`
- `scripts/adapters/facebook/research_facebook_comment_plugin_boundary.py`
- `scripts/adapters/facebook/research_facebook_jina_comments.py`
- `scripts/adapters/facebook/research_facebook_mobile_replies.py`
- `scripts/adapters/facebook/research_facebook_permalink_comments.py`

### adapters/fliggy
- `scripts/adapters/fliggy/research_fliggy_detail.py`
- `scripts/adapters/fliggy/research_fliggy_jina_detail.py`

### adapters/github
- `scripts/adapters/github/research_github.py`

### adapters/instagram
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
- `scripts/adapters/instagram/research_instagram_profile.py`
- `scripts/adapters/instagram/research_instagram_public_graphql.py`
- `scripts/adapters/instagram/research_instagram_public_posts.py`
- `scripts/adapters/instagram/research_instagram_search.py`
- `scripts/adapters/instagram/research_instagram_session_replies.py`
- `scripts/adapters/instagram/research_instagram_ssr_comments.py`
- `scripts/adapters/instagram/research_instagram_toolzer_union.py`
- `scripts/adapters/instagram/research_instagram_video_media.py`

### adapters/jd
- `scripts/adapters/jd/research_jd_comment_gate.py`

### adapters/kuaishou
- `scripts/adapters/kuaishou/research_kuaishou_amagi_comments.py`
- `scripts/adapters/kuaishou/research_kuaishou_comment_closure.py`
- `scripts/adapters/kuaishou/research_kuaishou_comment_union.py`
- `scripts/adapters/kuaishou/research_kuaishou_dom_comments.py`
- `scripts/adapters/kuaishou/research_kuaishou_h5_photo.py`
- `scripts/adapters/kuaishou/research_kuaishou_sub_gate.py`
- `scripts/adapters/kuaishou/research_kuaishou_tesla_tree.py`
- `scripts/adapters/kuaishou/research_kuaishou_video_media.py`

### adapters/mafengwo
- `scripts/adapters/mafengwo/research_mafengwo_poi_comments.py`
- `scripts/adapters/mafengwo/research_mafengwo_weng.py`
- `scripts/adapters/mafengwo/research_mafengwo_wxapp_closure_1775.py`

### adapters/misc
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
- `scripts/adapters/misc/research_shortlink_forensics.py`
- `scripts/adapters/misc/research_so360_ecommerce.py`
- `scripts/adapters/misc/research_social_mcp.py`
- `scripts/adapters/misc/research_visible_domestic.py`
- `scripts/adapters/misc/research_visible_social.py`
- `scripts/adapters/misc/research_wayback.py`
- `scripts/adapters/misc/research_wmn.py`
- `scripts/adapters/misc/research_zocialcomment_comments.py`

### adapters/qq
- `scripts/adapters/qq/research_qq_channel.py`
- `scripts/adapters/qq/research_qq_channel_comments.py`
- `scripts/adapters/qq/research_qq_channel_replies.py`

### adapters/reddit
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

### adapters/smzdm
- `scripts/adapters/smzdm/research_smzdm_article.py`
- `scripts/adapters/smzdm/research_smzdm_comments.py`
- `scripts/adapters/smzdm/research_smzdm_search.py`

### adapters/sohu
- `scripts/adapters/sohu/research_sohu_author_feed.py`

### adapters/tiktok
- `scripts/adapters/tiktok/research_tiktok_adlicio.py`
- `scripts/adapters/tiktok/research_tiktok_cli.py`
- `scripts/adapters/tiktok/research_tiktok_cli_meta.py`
- `scripts/adapters/tiktok/research_tiktok_comments.py`
- `scripts/adapters/tiktok/research_tiktok_direct_replies.py`
- `scripts/adapters/tiktok/research_tiktok_region_gate.py`
- `scripts/adapters/tiktok/research_tiktok_signed_comments.py`
- `scripts/adapters/tiktok/research_tiktok_signed_media.py`

### adapters/tumblr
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

### adapters/v2ex
- `scripts/adapters/v2ex/research_v2ex.py`

### adapters/wechat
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
- `scripts/adapters/wechat/research_wechat_search_multi.py`

### adapters/weibo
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

### adapters/x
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

### adapters/xhs
- `scripts/adapters/xhs/research_xhs_api.py`
- `scripts/adapters/xhs/research_xhs_browser.py`
- `scripts/adapters/xhs/research_xhs_comment_boundary.py`
- `scripts/adapters/xhs/research_xhs_comments_guest.py`
- `scripts/adapters/xhs/research_xhs_dom_full.py`
- `scripts/adapters/xhs/research_xhs_note_media.py`
- `scripts/adapters/xhs/research_xhs_notes.py`
- `scripts/adapters/xhs/research_xhs_public.py`
- `scripts/adapters/xhs/research_xhs_rednote_comments.py`
- `scripts/adapters/xhs/research_xhs_search.py`
- `scripts/adapters/xhs/research_xhs_ssr_note.py`
- `scripts/adapters/xhs/research_xhs_ssr_state.py`

### adapters/xianyu
- `scripts/adapters/xianyu/research_xianyu_item_mtop.py`
- `scripts/adapters/xianyu/research_xianyu_mcp.py`
- `scripts/adapters/xianyu/research_xianyu_recommend.mjs`
- `scripts/adapters/xianyu/research_xianyu_recommend.py`

### adapters/xueqiu
- `scripts/adapters/xueqiu/research_xueqiu.py`

### adapters/youtube
- `scripts/adapters/youtube/research_visible_youtube.py`
- `scripts/adapters/youtube/research_youtube_comments_api.py`
- `scripts/adapters/youtube/research_youtube_invidious_direct_tree.py`
- `scripts/adapters/youtube/research_youtube_invidious_tree.py`
- `scripts/adapters/youtube/research_youtube_nested_tree.py`
- `scripts/adapters/youtube/research_youtube_piped_tree.py`
- `scripts/adapters/youtube/research_youtube_subtitle.py`
- `scripts/adapters/youtube/research_youtube_transcript.py`

### adapters/zhihu
- `scripts/adapters/zhihu/research_zhihu_answer_comments.py`
- `scripts/adapters/zhihu/research_zhihu_article_comments.py`
- `scripts/adapters/zhihu/research_zhihu_article_cursor_comments.py`
- `scripts/adapters/zhihu/research_zhihu_question.py`
- `scripts/adapters/zhihu/research_zhihu_question_answer_corpus.py`
- `scripts/adapters/zhihu/research_zhihu_question_hot_comments.mjs`
- `scripts/adapters/zhihu/research_zhihu_question_hot_comments.py`
- `scripts/adapters/zhihu/research_zhihu_salt_market.py`
- `scripts/adapters/zhihu/research_zhihu_search.py`
- `scripts/adapters/zhihu/research_zhihu_tardis.py`

### root
- `scripts/capture_fliggy_reviews_1774.mjs`
- `scripts/drl.py`

### engine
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

### root
- `scripts/research_qwen_native_writer.mjs`
- `scripts/research_qwen_web_guest.mjs`
- `scripts/research_weibo_sdk_replies.mjs`

### runtime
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

### root
- `scripts/setup_crawler_runtimes.py`

### tools
- `scripts/tools/research_acquisition_gap.py`
- `scripts/tools/research_apify_actor.py`
- `scripts/tools/research_crawlfeed.py`
- `scripts/tools/research_frontier.py`
