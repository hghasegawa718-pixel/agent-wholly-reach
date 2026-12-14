# AWR 适配器全表（210 个）

自动盘点（整合后），来源：`scripts/research_*.py` 的模块 docstring + CLI 参数。

- 总数：**210**
- 可作读取器（接受 `--url` + `--output-dir`）：**82**

## 全部适配器

| 适配器 | 读取器 | 参数 | 一句话 |
|---|---|---|---|
| `research_access_doctor` |  | --egress-only, --egress-timeout, --output-dir, --probe-egress, --skip-browser-status, --wxdl-timeout | Access doctor: which NON-anonymous routes are usable on this |
| `research_ach` |  | --confidence-band, --evidence, --falsification, --file, --force, --hypothesis, --id, --measurement-family | Analysis of Competing Hypotheses (ACH) and 2D Confidence Cal |
| `research_acquisition_gap` | ✓ | --category, --city, --doi, --download, --fetch-snapshots, --from-year, --input, --kind | Targeted acquisition-gap adapters for info the ten-question  |
| `research_agent_reach` |  | --action, --agent-reach, --backend, --input, --limit, --output-dir, --platform, --reuse-existing | Run one bounded read-only Agent Reach action and preserve it |
| `research_agent_reach_setup` |  | --browser-exe, --check, --download-browser, --force, --install, --prepare-browser, --python | Validate and install the Agent Reach runtime bundled with th |
| `research_amap_review_gate` |  | --output-dir, --poi-id, --proxy, --timeout | Record the anonymous Amap POI comment boundary from the site |
| `research_anonymous_boundary` |  | --output-dir, --proxy, --target, --timeout | Save reproducible anonymous boundary receipts for gated publ |
| `research_anonymous_boundary_refresh_1213` |  | --output-dir, --proxy, --timeout | One-shot anonymous interface boundaries refreshed in turn 12 |
| `research_authorized_browser` | ✓ | --channel, --clicks-per-round, --expand-replies, --headed, --headless, --human-wait, --idle-rounds, --interval | Opt-in authorized-session capture (deep-research-loop 2.0). |
| `research_baidu_map_comments` | ✓ | --output-dir, --proxy, --sorts, --tabs, --timeout, --uid, --url | Read public Baidu Map POI comments through the site's choice |
| `research_baidu_map_places` |  | --city, --output-dir, --pages, --proxy, --query, --timeout | Read public Baidu Map POI search results, ratings and visibl |
| `research_bilibili_all_layers` |  | --input, --max-nodes, --output-dir, --proxy, --timeout | Read all publicly exposed B站 danmaku layers for one video. |
| `research_bilibili_article` | ✓ | --article-id, --comment-pages, --max-retries, --output-dir, --proxy, --sort, --timeout, --url | Read public Bilibili articles (专栏) and their visible replies |
| `research_bilibili_article_media` | ✓ | --article-id, --output-dir, --proxy, --timeout, --url | Read a public B站 article (专栏) with its full text and origina |
| `research_bilibili_article_wbi_tree` | ✓ | --article-id, --child-pages, --comment-pages, --modes, --output-dir, --proxy, --timeout, --url | Read a public B站 article and its WBI-signed comment tree ano |
| `research_bilibili_bas_package` | ✓ | --output-dir, --proxy, --timeout, --url | Read B站 BAS/command danmaku from a public special-danmaku pa |
| `research_bilibili_comments` |  | --deep-children, --expand-replies, --input, --limit, --max-child-pages, --max-reply-roots, --output-dir, --pages | Read bounded public Bilibili video comments through the publ |
| `research_bilibili_danmaku_corpus` |  | --all-layers-dir, --output-dir, --overwrite, --wbi-app-dir | Build a B站 danmaku corpus from saved anonymous layer receipt |
| `research_bilibili_danmaku_direct_segments` |  | --input, --max-segments, --output-dir, --timeout | Read B站 danmaku directly from public segmented protobuf endp |
| `research_bilibili_danmaku_meta` |  | --oid, --output-dir, --proxy, --timeout | Read anonymous B站 danmaku metadata, including BAS and comman |
| `research_bilibili_danmaku_segments` |  | --bvid, --max-nodes, --oid, --output-dir, --timeout | Read public B站 danmaku through the anonymous segmented proto |
| `research_bilibili_danmaku_wbi_app` |  | --input, --max-segments, --output-dir, --pause, --timeout | Read B站 danmaku through WBI public segments with one explici |
| `research_bilibili_danmaku_xml` | ✓ | --max-nodes, --oid, --output-dir, --proxy, --timeout, --url | Read public Bilibili danmaku XML in one anonymous request. |
| `research_bilibili_dual_cursor_tree` |  | --child-cap, --child-delay, --input, --output-dir, --page-size, --root-pages, --timeout | Recover a maximal anonymous Bilibili comment tree with both  |
| `research_bilibili_dynamic_guest_limit` |  | --dynamic-id, --oid, --output-dir, --pages, --timeout | Record the anonymous guest-limit boundary for one B站 dynamic |
| `research_bilibili_dynamic_media` |  | --dynamic-id, --max-duration-seconds, --max-filesize-mb, --output-dir, --proxy, --quality, --timeout | Download and expose all public media inside a B站 dynamic for |
| `research_bilibili_dynamic_pn_boundary` |  | --comment-type, --modes, --oid, --output-dir, --pages, --proxy, --timeout | Record the anonymous WBI pagination_str PN boundary on a Bil |
| `research_bilibili_dynamic_reply_tree` |  | --child-pages, --deep, --dynamic-id, --max-child-roots, --max-empty-pages, --max-root-pages, --output-dir, --page-sizes | Read a B站 dynamic comment tree through anonymous public web  |
| `research_bilibili_dynamic_route_probe` |  | --dynamic-id, --media-url, --oid, --output-dir, --reply-type, --timeout | Bounded anonymous route probe for one Bilibili dynamic comme |
| `research_bilibili_dynamic_tree_full` |  | --child-cap, --comment-type, --input, --output-dir, --root-pages, --timeout | Read a Bilibili dynamic comment tree with the cursor its typ |
| `research_bilibili_guest_limit_routes` |  | --oid, --output-dir, --timeout | Exhaust anonymous public Bilibili comment routes for one dyn |
| `research_bilibili_main_roots` |  | --aid, --child-pages, --max-pages, --modes, --oid, --output-dir, --retries, --timeout | Read public Bilibili video comments through the non-WBI main |
| `research_bilibili_union_tree` |  | --child-delay, --child-pages, --input, --output-dir, --page-size, --pages, --timeout | Build a bounded Bilibili tree from WBI sort union roots plus |
| `research_bilibili_wbi_comments` |  | --input, --mode, --output-dir, --page-size, --pages, --timeout | Read Bilibili root comments with the public WBI-signed endpo |
| `research_bilibili_wbi_core` |  |  | Single source of truth for Bilibili WBI signing. |
| `research_bilibili_wbi_search` |  | --orders, --output-dir, --page-size, --pages, --query, --timeout | Anonymous Bilibili video search through the WBI-signed publi |
| `research_bilibili_wbi_typed_comments` |  | --aid, --child-pages, --max-pages, --modes, --oid, --output-dir, --page-size, --timeout | Read public Bilibili typed comment trees via the site's WBI- |
| `research_bilibili_wbi_union` |  | --input, --modes, --output-dir, --page-size, --pages, --timeout | Merge B站 public WBI root comments from both sort orders. |
| `research_bluesky_public` | ✓ | --depth, --feed-limit, --handle, --max, --output-dir, --timeout, --url | Read Bluesky anonymously through the public AT Protocol AppV |
| `research_boundary_refresh_1197` |  | --output-dir, --proxy, --timeout | One-shot interface-level boundaries observed in turn 1197. |
| `research_browser_render` |  | --check, --no-block-assets, --no-scroll, --patchright, --preview, --proxy, --save, --timeout | Headless-browser renderer: the last rung for pages that ship |
| `research_calc_sandbox` |  | --fail-on-mismatch, --min-topic-overlap, --output-dir, --spec, --state |  |
| `research_citation_snowball` |  | --id, --max-backward, --max-forward, --output-dir, --proxy |  |
| `research_cloakbrowser` | ✓ | --output-dir, --proxy, --timeout, --url, --wait-ms | CloakBrowser adapter — stealth Chromium that passes bot dete |
| `research_comment_analytics` |  | --bucket, --input, --output-dir, --sample-size, --seed |  |
| `research_community` |  |  | Per-run optional community-source consent and executor admis |
| `research_community_coverage` |  | --coverage, --db, --require-complete | Check current selected-platform search receipts and honest r |
| `research_ctrip_comments` |  | --collapse-type, --configs, --no-public-archive, --output-dir, --pace, --page-size, --pages, --poi-id | Anonymous Ctrip public comment API adapter. |
| `research_deep_crawl` | ✓ | --delay, --fetch-top, --filter, --limit, --max-sitemaps, --max-urls, --output-dir, --pattern |  |
| `research_deep_doc` |  | --input, --max-pages, --output-dir, --proxy, --query, --timeout |  |
| `research_dianping_rank` | ✓ | --output-dir, --proxy, --timeout, --url | Read a public Dianping (大众点评) ranklist page's inline SSR sta |
| `research_dianping_review_boundary` |  | --city-id, --output-dir, --proxy, --shop-id, --timeout | Record anonymous Dianping public review-endpoint boundaries. |
| `research_domain_recon` |  | --budget, --domain, --output-dir, --sources, --timeout | Domain reconnaissance: subdomains, host/IP pairs and mail re |
| `research_douban_group_topic` |  | --max-topics, --no-resolve, --output-dir, --proxy, --timeout, --topic-url | Read public Douban group topics and visible replies anonymou |
| `research_douban_rexxar_tree` |  | --count, --max-reply-pages, --max-root-pages, --output-dir, --pause-seconds, --proxy, --timeout, --topic | Read a public Douban group topic's full comment tree through |
| `research_douban_topic_closure` |  | --media-receipt, --result-dir | Certify that a public Douban topic's anonymous comment corpu |
| `research_douyin_abogus` |  | --count, --max-pages, --output-dir, --send, --video | Offline-first Douyin a_bogus signer + deep comment paginatio |
| `research_douyin_browser_api` | ✓ | --count, --output-dir, --pages, --proxy, --timeout, --url, --wait-ms | Read public Douyin comments through the page's own same-orig |
| `research_douyin_child_replies_sfkj` |  | --comment-id, --count, --cursor, --max-items, --output-dir, --timeout, --video-id | Read a bounded Douyin child-reply page through a keyless pub |
| `research_douyin_comments` | ✓ | --count, --cursor, --output-dir, --probe-replies, --proxy, --timeout, --url | Read a bounded public Douyin comment window without user log |
| `research_douyin_complete_reply_tree` |  | --max-roots, --output-dir, --timeout, --video-id | Rebuild complete Douyin reply trees from the public v2 web r |
| `research_douyin_reply_boundary` |  | --output-dir, --proxy, --timeout, --video-id | Record Douyin reply boundaries with a fresh root comment id. |
| `research_douyin_reply_tree_sfkj` |  | --count, --max-items, --output-dir, --parent-comment-id, --proxy, --timeout, --video-id | Close one Douyin anonymous reply tree through the keyless si |
| `research_douyin_video` | ✓ | --max-bytes, --output-dir, --proxy, --timeout, --url, --wait-ms | Download a public Douyin video via the anonymous browser's m |
| `research_douyin_video_media` | ✓ | --asr-seconds, --frame-count, --max-bytes, --output-dir, --proxy, --timeout, --url, --wait-ms |  |
| `research_egress` |  | --detect, --proxy, --timeout, --url | Direct-vs-egress disambiguation: one dead TLS connection is  |
| `research_egress_probe` |  | --no-proxy-retry, --only, --output, --proxy, --target, --timeout, --workers | Egress reachability probe: separate "this machine cannot rea |
| `research_evidence_graph` |  | --ach, --analytics, --audit, --calc, --out, --state, --svg | Generate a zero-dependency interactive HTML Evidence Graph & |
| `research_facebook_adlicio` | ✓ | --max-comments, --output-dir, --post-id, --timeout, --url | Read a bounded public Facebook post comment sample through a |
| `research_facebook_comment_plugin_boundary` | ✓ | --output-dir, --proxy, --timeout, --url | Record the anonymous Facebook comment-plugin boundary with S |
| `research_facebook_mobile_replies` | ✓ | --comment-id, --expand-passes, --no-expand, --output-dir, --proxy, --scrolls, --timeout, --url | Read public Facebook reply bodies from the anonymous mobile  |
| `research_facebook_permalink_comments` | ✓ | --headed, --output-dir, --proxy, --scrolls, --url, --wait-ms | Read Facebook Page post comments anonymously via the rendere |
| `research_feedgrab` | ✓ | --min-chars, --output-dir, --proxy, --timeout, --url | Read any URL through feedgrab's CLI and normalise it into ou |
| `research_fetch_fallback` |  | --browser, --browser-wait-ms, --no-cors, --no-jina, --no-proxy-retry, --no-wayback, --prefer, --preview | Fetch a page through a ladder of transports instead of givin |
| `research_fetch_shim` |  | --accept-wall, --api, --no-proxy-retry, --preview, --proxy, --save, --timeout, --want | One transport call that changes route inside itself instead  |
| `research_fetcher_sh` |  | --endpoint, --output-dir, --params-json, --probe, --proxy, --refresh-catalog, --send, --timeout | Plan one fetcher.sh licensed social-data request; send only  |
| `research_firecrawl` | ✓ | --base, --output-dir, --timeout, --url, --wait | Firecrawl self-hosted adapter — optional 4th extraction laye |
| `research_fliggy_jina_detail` |  | --item, --output-dir, --proxy, --timeout | Read a public Fliggy item detail page through Jina Reader as |
| `research_frontier` |  |  | Optional source-duty review over existing runtime gaps/notes |
| `research_gallery_dl` | ✓ | --cookies-from-browser, --debug, --download, --list-presets, --max, --output-dir, --preset, --proxy |  |
| `research_generic_article` | ✓ | --favor-recall, --jina-min, --min-chars, --no-js, --output-dir, --proxy, --timeout, --url | Generic article extraction: any URL -> clean text, via trafi |
| `research_github` | ✓ | --limit, --mode, --output-dir, --owner, --path, --query, --repo, --state | GitHub adapter — anonymous read of repos, files, issues, and |
| `research_global_breadth` |  | --delay, --langs, --max-records, --max-results, --mode, --output-dir, --proxy, --query |  |
| `research_gravatar` |  | --email, --output-dir, --proxy, --timeout | Email -> public profile via Gravatar, without disclosing the |
| `research_grounding_audit` |  | --apply-exemptions, --calc-receipt, --calibers, --manuscript, --out-json, --red-team-packet, --state, --strict-citations | Pre-delivery sentence-level grounding, citation-drift, and n |
| `research_holehe` |  | --budget, --email, --no-color, --only-used, --output-dir | Email registration OSINT via holehe. |
| `research_info_gain` |  | --ignore-duplicates, --new, --old, --out-md, --state, --window | Information Gain / Anti-Spin Monitor and Living Research Dif |
| `research_instagram_anon_comments` | ✓ | --max-pages, --output-dir, --proxy, --url, --wait-ms | Read Instagram public comments through the site's anonymous  |
| `research_instagram_comment_union` |  | --anon-receipt, --igwatcher-receipt, --jina-receipt, --output-dir | Merge anonymous public Instagram comment receipts by comment |
| `research_instagram_current_docids` |  | --max-bundles, --output-dir, --parent-comment-id, --post, --proxy | Discover current public Instagram comment GraphQL doc ids fr |
| `research_instagram_igwatcher_replies` | ✓ | --max-reply-roots, --output-dir, --pages, --pause-seconds, --proxy, --reply-pages, --send, --timeout | Anonymous Instagram comment replies through IgWatcher's publ |
| `research_instagram_loggedout_comments` |  | --limit, --output-dir, --post, --proxy | Read public Instagram comments through a fresh logged-out we |
| `research_instagram_public_graphql` |  | --asr-seconds, --frame-count, --limit, --max-media, --max-media-mb, --max-media-seconds, --mode, --output-dir | Anonymous public Instagram GraphQL reader (comments, post, s |
| `research_instagram_session_replies` |  | --media-id, --output-dir, --pages-per-root, --pause-seconds, --root-comment, --timeout |  |
| `research_instagram_toolzer_union` |  | --comments, --limit, --output-dir, --prior-union, --proxy, --scraper, --shortcode | Union the bundled ToolzerHub logged-out Instagram comment wi |
| `research_instagram_video_media` | ✓ | --asr-seconds, --frame-count, --max-filesize-mb, --output-dir, --proxy, --timeout, --url | Read a public Instagram Reel/post video anonymously from its |
| `research_jd_comment_gate` |  | --output-dir, --proxy, --sku, --timeout | Record the anonymous JD product-comment boundary from the si |
| `research_jina_reader` |  |  | Public Jina Reader transport with the official China mirror  |
| `research_kuaishou_amagi_comments` | ✓ | --node, --number, --output-dir, --photo-id, --timeout, --url | Bounded anonymous 快手 comments through the bundled amagi H5 s |
| `research_kuaishou_comment_closure` |  | --max-pages, --media-result, --number, --output-dir, --photo-id, --sub-pages, --timeout | Close a 快手 public comment tree by decomposing the service hi |
| `research_kuaishou_dom_comments` | ✓ | --expands, --output-dir, --proxy, --timeout, --url, --video-id | Read public Kuaishou video comments from the rendered deskto |
| `research_kuaishou_h5_photo` | ✓ | --output-dir, --photo-id, --probe-comments, --proxy, --timeout, --url | Read public Kuaishou video metadata through the unsigned H5R |
| `research_kuaishou_sub_gate` | ✓ | --output-dir, --proxy, --timeout, --url | Record and project the anonymous Kuaishou sub-comment window |
| `research_kuaishou_video_media` |  | --asr-seconds, --frame-count, --h5-result, --max-filesize-mb, --output-dir, --photo-id, --proxy, --timeout |  |
| `research_mafengwo_poi_comments` |  | --output-dir, --pace, --page-size-note, --pages, --poi-id, --proxy, --repeat-stop, --timeout | Anonymous Mafengwo POI comment adapter with two disjoint pub |
| `research_mafengwo_wxapp_closure_1775` |  | --max-pages, --output-dir, --pace, --poi-id, --proxy, --tags, --timeout | Anonymous Mafengwo POI comment closure through the public wx |
| `research_maigret` |  | --budget, --cloudflare-bypass, --connections, --output-dir, --proxy, --timeout, --top-sites, --username | Username OSINT across thousands of sites via maigret. |
| `research_media_discovery_enforce` |  | --asr-seconds, --frame-count, --max-files, --max-items, --max-media-mb, --max-seconds, --output-dir, --proxy | Enforce mandatory media reading across social-platform recei |
| `research_media_full_read` | ✓ | --asr-seconds, --frame-count, --local-file, --max-duration-seconds, --max-filesize-mb, --ocr-languages, --ocr-timeout, --output-dir | Force full media acquisition and information extraction for  |
| `research_nitter_instances` |  | --handle, --insecure-tls, --instances, --output-dir, --proxy, --query, --timeout | Discover a usable anonymous Nitter instance from a small pub |
| `research_nitter_public` |  | --filter, --format, --handle, --insecure-tls, --instance, --mode, --output-dir, --page-delay | Read bounded public X pages through an anonymous Nitter inst |
| `research_nitter_readiness` |  | --capabilities, --handle, --insecure-tls, --instances, --max-age-hours, --no-canary, --output-dir, --post-id | Per-capability anonymous Nitter readiness probe. |
| `research_nitter_rss_union` |  | --label, --output-dir, --receipts | Deterministically union anonymous Nitter search RSS receipts |
| `research_nitter_search_rss_1180` |  | --insecure-tls, --instance, --output-dir, --pause-seconds, --proxy, --queries, --timeout, --ua-family | Read anonymous public X search results through a Nitter sear |
| `research_nodriver` | ✓ | --max-chars, --min-chars, --output-dir, --proxy, --timeout, --url, --wait |  |
| `research_official_api` | ✓ | --chunk, --depth, --expected-items, --max-pages, --max-requests, --max-usd, --order, --output-dir | Official-API comment/post collectors that use the USER'S OWN |
| `research_pdf_layout` |  | --input, --json | Rebuild PDF text layout from Tm/TD positions -- for **line-o |
| `research_pdf_text` |  | --input, --json, --max-bytes |  |
| `research_platform_search` |  | --output-dir, --platform, --proxy, --query, --timeout | Robust public search across community platforms. |
| `research_primary_sources` |  | --countries, --form, --forms, --indicator, --limit, --new, --old, --output-dir |  |
| `research_public_egress_route` | ✓ | --output-dir, --proxy, --timeout, --url | Probe direct and optional local anonymous proxy routes for p |
| `research_public_fetch_batch` |  | --config, --outdir, --proxy, --timeout | Batch fetch public URLs into hashed receipts (stdlib only; n |
| `research_public_index` |  |  | Anonymous Agent Reach web search without recording CLI healt |
| `research_qq_channel_comments` | ✓ | --output-dir, --probe-cursor, --proxy, --reply-list-num, --timeout, --url | Read public Tencent QQ Channel post comments through the sit |
| `research_qq_channel_replies` | ✓ | --max-pages, --output-dir, --page-size, --proxy, --timeout, --url | Read QQ Channel next-page replies through the site's anonymo |
| `research_qwen_web_guest` | ✓ | --headless, --output-dir, --prompt, --send, --timeout, --url | Qwen normal web guest writer with site-local storage recover |
| `research_receipt_archive` |  | --archive | Manage the historical receipt archive for the lean deep-rese |
| `research_reddit_archive` | ✓ | --limit, --output-dir, --proxy, --start-breadth, --start-depth, --timeout, --url | Read a Reddit post's public comment tree from Arctic Shift. |
| `research_reddit_arctic_window` | ✓ | --batch, --output-dir, --pages, --retries, --timeout, --union-receipt, --url | Read a Reddit post's archived comments through Arctic Shift  |
| `research_reddit_gql` | ✓ | --count, --depth, --max-nodes, --mode, --output-dir, --pages, --post-id, --proxy | Read public Reddit posts and comments through the Android ap |
| `research_reddit_light` | ✓ | --limit, --output-dir, --pages, --post-id, --timeout, --url |  |
| `research_reddit_oauth` |  | --credential-env, --identity, --limit, --output-dir, --post-id, --sort, --timeout |  |
| `research_reddit_post_body` | ✓ | --output-dir, --post-id, --timeout, --url |  |
| `research_reddit_redlib` | ✓ | --budget, --max-instances, --output-dir, --proxy, --timeout, --url | Read public Reddit comment trees through public Redlib front |
| `research_reddit_redlib_jina` |  | --max-instances, --output-dir, --path, --proxy, --timeout | Read public Reddit comment trees via official Redlib instanc |
| `research_reddit_video_media` | ✓ | --asr-seconds, --frame-count, --max-video-mb, --output-dir, --proxy, --timeout, --url | Read a public Reddit-hosted video anonymously and perform fu |
| `research_redlib_cursor` |  | --instance, --max-pages, --output-dir, --post-url, --prior-union, --proxy, --timeout | Crawl one public Redlib instance's bounded comment cursors,  |
| `research_rsshub_feed` | ✓ | --max, --output-dir, --proxy, --route, --timeout, --url | Read any RSSHub route through the instances that actually an |
| `research_runtime` |  | --action, --actor-limit, --answer-source, --approved-by-user, --attestation-file, --budget, --capability, --check-only | Durable research dispatcher. Local readers execute; other to |
| `research_scholar_search` |  | --limit, --output-dir, --query, --sources | Search scholarly sources anonymously: arXiv, Crossref, PubMe |
| `research_scrapling` | ✓ | --impersonate, --mode, --output-dir, --proxy, --python, --solve-cloudflare, --timeout, --url | Scrapling adapter — optional stealth/Cloudflare tier via an  |
| `research_scrapling_gate` | ✓ | --executable-path, --item, --mcp-timeout, --offline-fixture, --output-dir, --pattern, --proxy, --selector | Mandatory Scrapling full-method gate for every platform rese |
| `research_search_backends` |  | --backend, --cache-dir, --format, --insecure, --limit, --max-workers, --no-cache, --no-relevance-check | Multi-backend web search scheduler with failure-mode classif |
| `research_session_fetch` | ✓ | --body, --body-json, --header, --method, --output-dir, --platform, --timeout, --url |  |
| `research_sherlock` |  | --budget, --no-local, --output-dir, --proxy, --timeout, --username | Username OSINT across ~400 sites via sherlock, as the wide-n |
| `research_smzdm_comments` | ✓ | --article-id, --channel-id, --max-pages, --max-reply-pages, --output-dir, --proxy, --timeout, --url | Read SMZDM article comments and replies through its public c |
| `research_social_search` |  | --db, --focus, --input, --platform, --prompt-id, --question-sha256, --run-id, --stage | Plan per-platform searches and read three narrow public meta |
| `research_sogou_wechat` |  | --output-dir, --pages, --probe-redirect, --proxy, --query, --timeout | Read public Sogou WeChat search metadata without login or br |
| `research_source_memory` |  | --access-mode, --category, --db, --domain, --domain-or-org, --format, --limit, --local-lang |  |
| `research_tieba_aiotieba` |  | --action, --comment-limit, --forum, --input, --limit, --output-dir, --page, --pages | Read bounded public Baidu Tieba search results or thread pos |
| `research_tiktok_comments` | ✓ | --checkpoint, --count, --include-replies, --max-cursor-skips, --max-reply-roots, --max-transient-errors, --mirror-first, --output-dir | Read bounded public TikTok comments through the site's anony |
| `research_tiktok_direct_replies` |  | --delay, --max-pages, --max-roots, --output-dir, --proxy, --roots, --timeout | Read TikTok public comment replies through the site's anonym |
| `research_tiktok_region_gate` |  | --expect-region, --output-dir, --proxy, --timeout, --video-url |  |
| `research_tiktok_signed_comments` |  | --country, --empty-stop, --max-comment-pages, --max-cursor, --max-reply-pages, --max-reply-roots, --no-sweep, --output-dir | Anonymous TikTok signed comment/reply reader with a vendored |
| `research_tiktok_signed_media` |  | --asr-seconds, --country, --frame-count, --max-mb, --ocr-languages, --ocr-timeout, --output-dir, --proxy | Anonymous TikTok signed video/metadata/caption reader with m |
| `research_tumblr_bare_embed_boundary` | ✓ | --canonical-url, --output-dir, --proxy, --timeout, --url | Record the anonymous Tumblr bare-post embed boundary without |
| `research_tumblr_canonical_notes` | ✓ | --blog, --modes, --output-dir, --pages, --proxy, --timeout, --url | Resolve a public Tumblr reblog to its canonical post, then r |
| `research_tumblr_notes` |  | --modes, --output-dir, --pages, --post, --proxy, --timeout | Read public Tumblr notes/replies through the site's own anon |
| `research_tumblr_post` | ✓ | --blog, --output-dir, --proxy, --timeout, --url | Read one public Tumblr post from its first-party server-rend |
| `research_tumblr_post_media` | ✓ | --max-image-mb, --max-images, --output-dir, --proxy, --timeout, --url, --wait-ms | Read public Tumblr post images from the canonical path, anon |
| `research_tumblr_thread` |  | --max-depth, --max-nodes, --output-dir, --pages, --post, --proxy, --timeout | Read public Tumblr reply threads through the site's anonymou |
| `research_unrestricted` |  | --browsers, --cdp, --cookie, --domain, --formats, --get, --image, --kind | UNRESTRICTED capability engine for agent-wholly-reach 3.1 (o |
| `research_v2ex` | ✓ | --limit, --node, --output-dir, --replies-of, --timeout, --topic-id, --url, --username | V2EX adapter — anonymous read of hot topics, nodes, topics,  |
| `research_video_ytdlp` | ✓ | --comment-limit, --comment-parent-limit, --comment-replies-per-thread, --comment-reply-depth, --comment-reply-limit, --cookies-browser, --ffprobe, --limit | Search or download YouTube/Bilibili videos and read public T |
| `research_wayback` | ✓ | --fetch-newest, --max-snapshots, --only-ok, --output-dir, --proxy, --timeout, --url | Wayback Machine snapshots: what a page looked like, and whet |
| `research_wechat_channels` |  | --output-dir, --proxy, --target, --timeout | Read a public WeChat Channels (视频号) short-link feed anonymou |
| `research_wechat_channels_preview_api` |  | --max-probes, --output-dir, --probe-comments, --proxy, --target, --timeout | Read a public WeChat Channels feed through the anonymous fin |
| `research_wechat_channels_video_media` |  | --asr-seconds, --frame-count, --max-filesize-mb, --output-dir, --parser-result, --proxy, --short-uri, --timeout |  |
| `research_wechat_channels_wxdl` |  | --base, --feed-url, --max-pages, --max-reply-pages, --nid, --oid, --output-dir, --timeout | Client for the USER'S locally running wx_channels_download ( |
| `research_wechat_channels_wxdl_api` |  | --authorize-local-api, --base-url, --comment-id, --max-pages, --next-marker, --nid, --oid, --output-dir |  |
| `research_wechat_comment_token_variants` | ✓ | --output-dir, --proxy, --timeout, --url | Record WeChat comment endpoint boundary with empty site-issu |
| `research_wechat_index_body` |  | --baidu-pages, --output-dir, --pages, --proxy, --query, --resolve, --timeout | Resolve public 微信公众号 articles from public WeChat/Baidu searc |
| `research_wechat_message_digest` |  | --baidu-pages, --from-dir, --from-index, --output-dir, --pages, --proxy, --query, --resolve | Read publicly published WeChat 留言回复汇总 digests without login. |
| `research_wechat_mp_article` | ✓ | --output-dir, --proxy, --timeout, --url | Read a public WeChat Official Account article from mp.weixin |
| `research_wechat_mp_comments` | ✓ | --cookie, --limit, --output-dir, --proxy, --timeout, --url | Read WeChat official-account article comments with a stored  |
| `research_weibo_comments` |  | --ajax-max-id-type, --ajax-pages, --ajax-reply-fetch-level, --ajax-reply-pages, --ajax-reply-roots, --flow, --include-replies, --legacy-pages | Read bounded public Weibo comments and embedded replies with |
| `research_weibo_light` |  | --count, --empty-retries, --flow, --include-replies, --max-items, --max-reply-roots, --merge-from, --output-dir | Fast anonymous weibo comments: direct buildComments paging,  |
| `research_weibo_pc_search` |  | --output-dir, --pages, --proxy, --query, --sorts, --timeout | Anonymous Weibo PC search through the public statuses/search |
| `research_weibo_session_deep` |  | --anchor, --count, --family, --max-id-type, --output-dir, --pages, --pause-seconds, --post-id |  |
| `research_weibo_video_media` | ✓ | --asr-seconds, --frame-count, --max-video-mb, --output-dir, --proxy, --timeout, --url, --wait-ms | Read a public Weibo video anonymously and perform full media |
| `research_weibo_visitor_boundary` |  | --output-dir, --post-id, --proxy | Test whether site-minted anonymous Weibo visitor cookies unl |
| `research_wmn` |  | --budget, --category, --data, --limit, --output-dir, --proxy, --timeout, --username | Username OSINT over the What's My Name dataset — 691 sites,  |
| `research_x_following_public` |  | --expand-pause, --expand-timelines, --following-pages, --instances, --output-dir, --posts-per-account, --proxy, --resume-expansions | Read a public X following graph through Nitter, and optional |
| `research_x_list_public` |  | --instances, --list, --max-items, --output-dir, --proxy, --timeout | Public X List timeline: anonymous, complete, and a real subs |
| `research_x_public` |  | --count, --cursor, --feed, --handle, --mode, --output-dir, --pages, --post-id | Read bounded public X content through FxTwitter's credential |
| `research_x_video_media` | ✓ | --asr-seconds, --frame-count, --max-width, --output-dir, --proxy, --timeout, --url | Read public X/Twitter post video anonymously via FxTwitter m |
| `research_x_xcrap` | ✓ | --count, --cursor, --exclude-replies, --feed, --handle, --max-items, --max-tweets, --media-only | Read a bounded public X sample through XCrap's keyless publi |
| `research_xhs_api` | ✓ | --delay, --max-roots, --mode, --output-dir, --proxy, --sub-num, --timeout, --url | Read Xiaohongshu note comments/sub-comments via the bundled  |
| `research_xhs_browser` | ✓ | --expand-clicks, --headed, --output-dir, --persist, --proxy, --scroll-ms, --scroll-steps, --timeout | Read public Xiaohongshu note comments from an ephemeral stea |
| `research_xhs_comment_boundary` | ✓ | --api-dir, --browser-dir, --output-dir, --proxy, --skip-variants, --ssr-dir, --timeout, --url | Record the anonymous XHS/rednote comment-window boundary for |
| `research_xhs_comments_guest` | ✓ | --output-dir, --proxy, --python, --timeout, --url | Xiaohongshu comments via RedCrack guest-signed session (MIT, |
| `research_xhs_dom_full` | ✓ | --expand-ms, --expand-rounds, --no-replies, --output-dir, --proxy, --scroll-ms, --scroll-rounds, --stall-limit | Deep anonymous DOM extraction for Xiaohongshu/rednote public |
| `research_xhs_note_media` | ✓ | --asr-seconds, --frame-count, --max-images, --max-video-mb, --output-dir, --proxy, --timeout, --url | Read public Xiaohongshu note media (video/images) anonymousl |
| `research_xhs_rednote_comments` | ✓ | --delay, --output-dir, --proxy, --root-pages, --sub-pages, --timeout, --url, --xsec-token | Read XHS/rednote public note comments and replies via the cu |
| `research_xhs_ssr_note` | ✓ | --output-dir, --proxy, --timeout, --url | Read a xiaohongshu note anonymously: SSR state, no token nee |
| `research_xhs_ssr_state` | ✓ | --output-dir, --proxy, --timeout, --url | Read a public Xiaohongshu/rednote note's inline SSR state ov |
| `research_xianyu_item_mtop` | ✓ | --item-id, --output-dir, --proxy, --timeout, --url | Read public Xianyu item descriptions through the anonymous M |
| `research_xianyu_recommend` |  | --headless, --item-id, --output-dir, --scrolls, --timeout | Discover Xianyu items through the anonymous recommendation f |
| `research_xueqiu` |  | --limit, --mode, --output-dir, --proxy, --query, --symbol, --timeout | Xueqiu (雪球) adapter — quote, stock search, hot posts, hot st |
| `research_youtube_comments_api` | ✓ | --max-comments, --max-reply-threads, --output-dir, --pages, --proxy, --reply-pages, --retries, --sort | Read public YouTube comments through the site's anonymous In |
| `research_youtube_invidious_tree` |  | --instance, --max-reply-pages, --max-roots, --output-dir, --proxy, --root-pages, --timeout, --video-id | Read YouTube comment parent/child structure via public Invid |
| `research_youtube_piped_tree` |  | --instance, --max-reply-pages, --max-reply-pages-per-root, --max-roots, --output-dir, --pace, --proxy, --root-pages | Read YouTube comment parent/child pages from public Piped AP |
| `research_youtube_subtitle` | ✓ | --cookies-file, --cookies-from-browser, --instance, --lang, --output-dir, --proxy, --timeout, --url | YouTube subtitle adapter — captions via Invidious, no API ke |
| `research_zhihu_answer_comments` | ✓ | --max-pages, --output-dir, --proxy, --timeout, --url | Read public Zhihu answer comments anonymously from the legac |
| `research_zhihu_article_comments` | ✓ | --max-pages, --output-dir, --proxy, --timeout, --url | Read public Zhihu article comments anonymously from the firs |
| `research_zhihu_article_cursor_comments` |  | --article-url, --max-child-pages, --max-root-pages, --output-dir, --proxy, --timeout | Read Zhihu article comments via cursor-style paging, anonymo |
| `research_zhihu_question` | ✓ | --idle-rounds, --max-answers, --max-scrolls, --output-dir, --question-id, --timeout, --url | Read a Zhihu question's title, detail and answers anonymousl |
| `research_zhihu_question_answer_corpus` | ✓ | --max-answers, --max-child-pages, --max-child-roots, --max-root-pages, --output-dir, --pause-seconds, --proxy, --timeout | Expand one public Zhihu question into answer comments read a |
| `research_zhihu_question_hot_comments` | ✓ | --output-dir, --timeout, --url | Read anonymously rendered Zhihu question hot comments from i |
| `research_zhihu_salt_market` |  | --album-id, --business-id, --limit, --max-free-tracks, --mode, --output-dir, --proxy, --types | Anonymous Zhihu Salt Market catalog, section and free media  |
