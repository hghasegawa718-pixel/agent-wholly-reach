# 全量脚本分类与工作合同

登记版本：AWR；共 393 个逐路径合同。由 `capabilities/registry.json` 确定性生成。

## 选型规则

- `candidate` 可规划；其他角色是审卡、诊断、父模块支持、控制器阶段或维护步骤，不是独立业务候选。
- 每条记录显示输入模式、需要、输出、脚本依赖、排除事实、互斥组和失败处理；边界不能升级为“空”。
- 每个 SHA-256 绑定仓内脚本字节；变更须先审代码/合同，再由 audit 报漂移并显式更新。
- 计划不执行网络或脚本，执行证据须读取实际回执。

## candidate（117）

### `scripts/adapters/misc/research_wayback.py`

- **Category / scope / role**：`platform-archive` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：历史版本 · wayback；需要 archive；前置 url、time-window
- **Needs / input modes**：`archive`；default[url,time-window]
- **Outputs**：archive-snapshot archive-snapshot.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：分别标注存档时间、发布时间、实际访问时间。；`historical_only`；SHA-256 `c3eab3c1572da7662bc5e309fc617f940a5ac68052d541936d1cb8e17f4137df`。

### `scripts/adapters/baidu/research_baidu_map_places.py`

- **Category / scope / role**：`platform-baidu-places` / `baidu` / `candidate`；target：`poi`。
- **职责与触发**：发现候选 · baidu_map_places；需要 places；前置 query
- **Needs / input modes**：`places`；default[query]
- **Outputs**：place-list places.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：仅核实公开地点匹配结果；无法取得时保留边界。；`historical_only`；SHA-256 `5ad5b5fecd2d4811ee0e9bd396f6b7a67bdda3305640ff65e025191beaeeb498`。

### `scripts/adapters/baidu/research_baidu_map_comments.py`

- **Category / scope / role**：`platform-baidu-roots` / `baidu` / `candidate`；target：`poi`。
- **职责与触发**：根评论 · baidu_map_comments；需要 roots；前置 poi-id
- **Needs / input modes**：`roots`；default[poi-id]
- **Outputs**：comment-rows comment-rows.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：限同一地点的可见评论窗口，缺失不当作零。；`historical_only`；SHA-256 `dd461bbab6196f61d73043e2e6808befd07cf1b6fa629dd600e00f5ed8302aca`。

### `scripts/adapters/misc/research_scholar_search.py`

- **Category / scope / role**：`platform-bibliography` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：发现候选 · scholar_search；需要 bibliography；前置 query
- **Needs / input modes**：`bibliography`；default[query]
- **Outputs**：bibliography bibliography.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：题名、作者、DOI 与版本一致，摘要不是全文。；`historical_only`；SHA-256 `6845ba49d1313f5d0d0a0d92b16bded9dc09739e6ff24fdfd85334c5b5f765d8`。

### `scripts/adapters/bilibili/research_bilibili_bas_package.py`

- **Category / scope / role**：`platform-bilibili-bas-package` / `bilibili` / `candidate`；target：`video`。
- **职责与触发**：媒体线索 · bilibili_bas_package；需要 bas-package；前置 package-url
- **Needs / input modes**：`bas-package`；default[package-url]
- **Outputs**：subtitle-package subtitle-package.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：限定公开包文件及哈希，不能替代弹幕文字或画面。；`historical_only`；SHA-256 `4ebbf03aca4e1fffcd9d94813c429c982b5b830ce9f16486a9aa7c70fe2c5b38`。

### `scripts/adapters/bilibili/research_bilibili_article.py`

- **Category / scope / role**：`platform-bilibili-body` / `bilibili` / `candidate`；target：`article`。
- **职责与触发**：原始正文 · bilibili_article；需要 body；前置 url
- **Needs / input modes**：`body`；default[url]
- **Outputs**：source-body source-body.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核实文章 ID、正文段落与发布时间，不能用索引代替。；`historical_only`；SHA-256 `04498139b59d6f56276923478d4aab4d143ad3b4bee11a75481bd27231801389`。

### `scripts/adapters/bilibili/research_bilibili_danmaku_xml.py`

- **Category / scope / role**：`platform-bilibili-danmaku` / `bilibili` / `candidate`；target：`video`。
- **职责与触发**：弹幕数据 · bilibili_danmaku_xml；需要 danmaku；前置 cid
- **Needs / input modes**：`danmaku`；default[cid]
- **Outputs**：timed-comments timed-comments.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对分 P、CID、时间码和可见范围。；`historical_only`；SHA-256 `ccf0db7cbc8cda31d9a801254804e882cdb50d5b72ffe57396b20e27aaae780a`。

### `scripts/adapters/bilibili/research_bilibili_danmaku_corpus.py`

- **Category / scope / role**：`platform-bilibili-dm-corpus` / `bilibili` / `candidate`；target：`video`。
- **职责与触发**：弹幕合并 · bilibili_danmaku_corpus；需要 dm-corpus；前置 layers-dir、supplemental-dir
- **Needs / input modes**：`dm-corpus`；default[layers-dir,supplemental-dir]
- **Outputs**：danmaku-corpus dm-corpus.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对两份兼容目录、分 P 和语料去重。；`historical_only`；SHA-256 `14e684e45100aa4a650c9ca973518a5cbe5fc019976c3d42005286c2ffc7ae54`。

### `scripts/adapters/bilibili/research_bilibili_danmaku_union.py`

- **Category / scope / role**：`platform-bilibili-dm-merge` / `bilibili` / `candidate`；target：`video`。
- **职责与触发**：弹幕合并 · bilibili_danmaku_union；需要 dm-merge；前置 meta-dir、segments-dir
- **Needs / input modes**：`dm-merge`；default[meta-dir,segments-dir]
- **Outputs**：merged-danmaku dm-merge.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：要求同一 CID 的两类输入及去重统计，XML 不可替代。；`historical_only`；SHA-256 `ffede62f31bdaed61f9240853a525e8a5b19090d7f3a4abc02f3e6e8c8446382`。

### `scripts/adapters/bilibili/research_bilibili_danmaku_meta.py`

- **Category / scope / role**：`platform-bilibili-dm-meta` / `bilibili` / `candidate`；target：`video`。
- **职责与触发**：弹幕元数据 · bilibili_danmaku_meta；需要 dm-meta；前置 cid
- **Needs / input modes**：`dm-meta`；default[cid]
- **Outputs**：media-metadata media-metadata.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核实分 P、CID、分段信息；非弹幕正文。；`historical_only`；SHA-256 `56b6f860dabaa9a04a2d67264950f72f07a5cbf4efb8c0a35282f0918e8bafc8`。

### `scripts/adapters/bilibili/research_bilibili_danmaku_direct_segments.py`

- **Category / scope / role**：`platform-bilibili-dm-segments` / `bilibili` / `candidate`；target：`video`。
- **职责与触发**：弹幕数据 · bilibili_danmaku_direct_segments；需要 dm-segments；前置 cid、segment-index
- **Needs / input modes**：`dm-segments`；default[cid,segment-index]
- **Outputs**：timed-segments timed-segments.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：仅指定分段，不能视为完整弹幕；核实时间窗。；`historical_only`；SHA-256 `0d1a9511b1ecff4e242bdd9ce7a25fbaf717e8f4068f74bd7a06b38d6c0a608e`。

### `scripts/adapters/bilibili/research_bilibili_danmaku_segments.py`

- **Category / scope / role**：`platform-bilibili-dm-segments` / `bilibili` / `candidate`；target：`video`。
- **职责与触发**：弹幕数据 · bilibili_danmaku_segments；需要 dm-segments；前置 cid
- **Needs / input modes**：`dm-segments`；default[cid]
- **Outputs**：timed-segments timed-segments.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：逐段记录时间范围、缺段及数量；旧帮助记录不算成功。；`conflict_help_only`；SHA-256 `a80a7c2c0f9d278406caa32ad1f0e4ada4d2e11508d1a7d34cfe84d8986d349f`。

### `scripts/adapters/bilibili/research_bilibili_article_media.py`

- **Category / scope / role**：`platform-bilibili-media-index` / `bilibili` / `candidate`；target：`article`。
- **职责与触发**：媒体线索 · bilibili_article_media；需要 media-index；前置 article-id
- **Needs / input modes**：`media-index`；default[article-id]
- **Outputs**：media-index media-index.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：登记专栏已公开的媒体链接及对象 ID；不作已看完。；`historical_only`；SHA-256 `2371afd5f6f44a28af4dbf74198ff41ac1b4b67cabbc1d70ccc119f4436a4702`。

### `scripts/adapters/bilibili/research_bilibili_dynamic_media.py`

- **Category / scope / role**：`platform-bilibili-media-index` / `bilibili` / `candidate`；target：`dynamic`。
- **职责与触发**：媒体线索 · bilibili_dynamic_media；需要 media-index；前置 dynamic-id
- **Needs / input modes**：`media-index`；default[dynamic-id]
- **Outputs**：media-index media-index.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：只作动态附件目录，区分转发与原件。；`conflict_help_only`；SHA-256 `e36d7c0ef41c75f82bf2c1ae62d016073d4f7442670773e08214ca036cf47bb6`。

### `scripts/adapters/bilibili/research_bilibili_video.py`

- **Category / scope / role**：`platform-bilibili-public` / `bilibili` / `candidate`；target：`video`。
- **职责与触发**：B站公开搜索、详情、热门和带分P定位的字幕；按对象及输入选择：--url；--action subtitle --url；--action hot；--action search --query
- **Needs / input modes**：`read,metadata,captions,subtitle,hot,search,discovery`；--url[url]；--action subtitle --url[url]；--action hot[hot-list]；--action search --query[query]
- **Outputs**：public-window research-bilibili-video-v1 @ result.json
- **Dependencies**：`scripts/runtime/research_public_json.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return BAD_INPUT; do not guess identifiers.；boundary: Record boundary and stop; do not switch identity, credentials or bypass.；runtime: Record typed runtime failure; do not infer empty.；empty: Keep bounded empty window and stop reason.；partial: Keep partial count and complete=false.；not_applicable: Do not invoke when an existing native adapter satisfies the need.
- **验收 / history**：核对对象 ID、内容类型、停止原因和时间；公开索引仅提供候选，描述不是视频，字幕须有实际文字；窗口非全量。；`not_tested`；SHA-256 `0e3f08e3c5124a36afc3448bc055058e37fab3bc50b8fcb9b00826146bf7fc74`。

### `scripts/adapters/bilibili/research_bilibili_dynamic_reply_tree.py`

- **Category / scope / role**：`platform-bilibili-replies` / `bilibili` / `candidate`；target：`dynamic`。
- **职责与触发**：分页或回复 · bilibili_dynamic_reply_tree；需要 replies；前置 dynamic-id
- **Needs / input modes**：`replies`；default[dynamic-id]
- **Outputs**：reply-tree reply-tree.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对动态 ID 及回复父子关系。；`historical_only`；SHA-256 `580c8a139a725d668640d30bb3e2cf0a0736130549da37a350b727fbc5035280`。

### `scripts/adapters/bilibili/research_bilibili_comments.py`

- **Category / scope / role**：`platform-bilibili-roots` / `bilibili` / `candidate`；target：`video`。
- **职责与触发**：根评论 · bilibili_comments；需要 roots；前置 url
- **Needs / input modes**：`roots`；default[url]
- **Outputs**：comment-rows comment-rows.v1 @ returned items plus retained raw receipt
- **Dependencies**：`scripts/adapters/bilibili/research_bilibili_wbi_core.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对视频 ID 与根评论 ID、分页和截断。；`historical_only`；SHA-256 `79868927c9ca22b1f164aa932352ce70014dc2ba1f39a5a579dc7251013c6a2e`。

### `scripts/adapters/bilibili/research_bilibili_dynamic_comments.py`

- **Category / scope / role**：`platform-bilibili-roots` / `bilibili` / `candidate`；target：`dynamic`。
- **职责与触发**：根评论 · bilibili_dynamic_comments；需要 roots；前置 comment-id
- **Needs / input modes**：`roots`；default[comment-id]
- **Outputs**：comment-rows comment-rows.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：仅动态评论，不能作为视频评论。；`historical_only`；SHA-256 `6370490e6f22dd41973c696ae6b64844fd61aff3948820feafcfb0930217fc88`。

### `scripts/adapters/bluesky/research_bluesky_public.py`

- **Category / scope / role**：`platform-bluesky-public-post` / `bluesky` / `candidate`；target：`post`。
- **职责与触发**：公开列表 · bluesky_public；需要 public-post；前置 url
- **Needs / input modes**：`public-post`；default[url]
- **Outputs**：public-post post.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：标注帖子标识、时间及可见范围。；`historical_only`；SHA-256 `ffaa61f6c5a063089dc00b1be80a68a0f977fd592b2f63c6bb141bd00b48d4d4`。

### `scripts/adapters/boss/research_boss_jobs.py`

- **Category / scope / role**：`platform-boss-public` / `boss` / `candidate`；target：`job`。
- **职责与触发**：boss 站内公开列表、索引、详情及字段来源；按所需动作匹配输入：--query；--url
- **Needs / input modes**：`search,discovery,read,body,job`；--query[query]；--url[url]；--source direct：search,discovery,read,body,job
- **Outputs**：public-window research-boss-public-v1 @ result.json
- **Dependencies**：`scripts/adapters/web/research_scoped_pages.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return BAD_INPUT; do not guess identifiers.；boundary: Record boundary and stop; do not switch identity, credentials or bypass.；runtime: Record typed runtime failure; do not infer empty.；empty: Keep bounded empty window and stop reason.；partial: Keep partial count and complete=false.；not_applicable: Do not invoke when an existing native adapter satisfies the need.
- **验收 / history**：核对对象 ID、内容类型、停止原因和时间；公开索引仅提供候选，描述不是视频，字幕须有实际文字；窗口非全量。；`not_tested`；SHA-256 `169e12cb42ef346ad303b2ed7446748198c8efa4d7b472d5804bad695f2f692e`。

### `scripts/adapters/ctrip/research_ctrip_ask.py`

- **Category / scope / role**：`platform-ctrip-answers` / `ctrip` / `candidate`；target：`question`。
- **职责与触发**：公开列表 · ctrip_ask；需要 answers；前置 url
- **Needs / input modes**：`answers`；default[url]
- **Outputs**：answer-list answers.v1 @ returned items plus retained raw receipt
- **Dependencies**：`scripts/runtime/research_jina_reader.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：区分列表与问答原件，保留定位。；`historical_only`；SHA-256 `3d3c2e95e14f71d7553e6330041a3c3c9f4f31e8d7ccde6b8504fd99e5c72faf`。

### `scripts/adapters/ctrip/research_ctrip_travel.py`

- **Category / scope / role**：`platform-ctrip-body` / `ctrip` / `candidate`；target：`article`。
- **职责与触发**：原始正文 · ctrip_travel；需要 body；前置 url
- **Needs / input modes**：`body`；default[url]
- **Outputs**：source-body source-body.v1 @ returned items plus retained raw receipt
- **Dependencies**：`scripts/runtime/research_jina_reader.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：区分列表和游记详情，核对原文。；`historical_only`；SHA-256 `ffa62b3456e85d4c798d71e71e2a97d4a9391e73c8e3e229a9edc93db34fa647`。

### `scripts/adapters/ctrip/research_ctrip_comments.py`

- **Category / scope / role**：`platform-ctrip-roots` / `ctrip` / `candidate`；target：`poi`。
- **职责与触发**：根评论 · ctrip_comments；需要 roots；前置 poi-id
- **Needs / input modes**：`roots`；default[poi-id]
- **Outputs**：comment-rows comment-rows.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：限同一地点的可见评论窗口，缺失不当作零。；`historical_only`；SHA-256 `eb8eaa993eeaddde024984dd46e40ae057dea5e936b7b6d0e2417edbadbf5396`。

### `scripts/adapters/dianping/research_dianping_reviews_index.py`

- **Category / scope / role**：`platform-dianping-discovery` / `dianping` / `candidate`；target：`review`。
- **职责与触发**：仅线索或索引 · dianping_reviews_index；需要 discovery；前置 query
- **Needs / input modes**：`discovery`；default[query]
- **Outputs**：candidate-list candidate-list.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：仅定位评论页面；摘要不算一手评论。；`historical_only`；SHA-256 `4bde5def1128a600ece71a4291f2ee910d25c853d41d25eb060c560d0315a93a`。

### `scripts/adapters/dianping/research_dianping_search.py`

- **Category / scope / role**：`platform-dianping-discovery` / `dianping` / `candidate`；target：`通用/未限定`。
- **职责与触发**：发现候选 · dianping_search；需要 discovery；前置 query
- **Needs / input modes**：`discovery`；default[query]
- **Outputs**：candidate-list candidate-list.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：按查询核实目标地址和实际来源。外站索引只产生线索。；`historical_only`；SHA-256 `e377af1bae2f14f3ac31a80e603d80785f3fce26dfaeb6dcfdac34ad8930d469`。

### `scripts/adapters/dianping/research_dianping_rank.py`

- **Category / scope / role**：`platform-dianping-ranking` / `dianping` / `candidate`；target：`ranking`。
- **职责与触发**：公开列表 · dianping_rank；需要 ranking；前置 url
- **Needs / input modes**：`ranking`；default[url]
- **Outputs**：ranking-window ranking.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对榜单维度和范围，不代表评价正文。；`historical_only`；SHA-256 `d41d0d3f597d071a954e42ac40910fe8b47d0f7b64c8b32d53f2e2f9371dd7e4`。

### `scripts/adapters/dianping/research_dianping_rank_pages.py`

- **Category / scope / role**：`platform-dianping-ranking-pages` / `dianping` / `candidate`；target：`ranking`。
- **职责与触发**：公开列表 · dianping_rank_pages；需要 ranking-pages；前置 url、page-budget
- **Needs / input modes**：`ranking-pages`；default[url,page-budget]
- **Outputs**：ranking-pages ranking-pages.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：逐页留偏移、排序与终点。；`historical_only`；SHA-256 `97f3482497bb0c23a7c8e3959a2078a7a97a996aaff380a8248cecfc597581a5`。

### `scripts/adapters/dianping/research_dianping_shop.py`

- **Category / scope / role**：`platform-dianping-shop` / `dianping` / `candidate`；target：`shop`。
- **职责与触发**：原始正文 · dianping_shop；需要 shop；前置 shop-id
- **Needs / input modes**：`shop`；default[shop-id]
- **Outputs**：shop-detail shop.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对店铺 ID、详情、时间，不替代评论。；`historical_only`；SHA-256 `081afc59079781aa26a58dd860f3837c28e89bb166f06e5cccc34c983f51cd99`。

### `scripts/adapters/douban/research_douban_group_topic.py`

- **Category / scope / role**：`platform-douban-body` / `douban` / `candidate`；target：`topic`。
- **职责与触发**：原始正文 · douban_group_topic；需要 body；前置 url
- **Needs / input modes**：`body`；default[url]
- **Outputs**：source-body source-body.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：仅限可直接访问的公开主题，分离原帖与回帖。；`historical_only`；SHA-256 `3c91980b98c41eb51c63a217baeca344c28023625469802018b9a1f5529aacf6`。

### `scripts/adapters/douban/research_douban_comment_replies.py`

- **Category / scope / role**：`platform-douban-replies` / `douban` / `candidate`；target：`topic`。
- **职责与触发**：分页或回复 · douban_comment_replies；需要 replies；前置 topic、root-id
- **Needs / input modes**：`replies`；default[topic,root-id]
- **Outputs**：reply-tree reply-tree.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对主题及父评论，保留未展开项。；`historical_only`；SHA-256 `7d29f59dd3243baf5e3a941ffa7a6b3c9c522ff3e360d5d6320998f94f7e4f00`。

### `scripts/adapters/douban/research_douban_rexxar_tree.py`

- **Category / scope / role**：`platform-douban-replies` / `douban` / `candidate`；target：`topic`。
- **职责与触发**：分页或回复 · douban_rexxar_tree；需要 replies；前置 topic、root-receipt
- **Needs / input modes**：`replies`；default[topic,root-receipt]
- **Outputs**：reply-tree reply-tree.v1 @ returned items plus retained raw receipt
- **Dependencies**：`输入:root-receipt`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：同一公开主题的父子关系，遇权限要求即停止。；`historical_only`；SHA-256 `cac1e4f6ebcf6c9bfc23c77542622371758eb9de5ef96be3d371227bc382085e`。

### `scripts/adapters/douyin/research_douyin_search.py`

- **Category / scope / role**：`platform-douyin-discovery` / `douyin` / `candidate`；target：`通用/未限定`。
- **职责与触发**：发现候选 · douyin_search；需要 discovery；前置 query
- **Needs / input modes**：`discovery`；default[query]
- **Outputs**：candidate-list candidate-list.v1 @ returned items plus retained raw receipt
- **Dependencies**：`scripts/runtime/research_yahoo_index.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：记录实际检索来源，索引命中仅为候选，不作站内全量。；`historical_only`；SHA-256 `3c4162f8770745f1742e4d44749aafabd8ee25aa4e3cdb3914f3aa08693f2625`。

### `scripts/adapters/facebook/research_facebook_public.py`

- **Category / scope / role**：`platform-facebook-public` / `facebook` / `candidate`；target：`profile`。
- **职责与触发**：facebook 站内公开列表、索引、详情及字段来源；按所需动作匹配输入：--query；--url
- **Needs / input modes**：`search,discovery,read,body,profile`；--query[query]；--url[url]；--source direct：search,discovery,read,body,profile
- **Outputs**：public-window research-facebook-public-v1 @ result.json
- **Dependencies**：`scripts/adapters/web/research_scoped_pages.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return BAD_INPUT; do not guess identifiers.；boundary: Record boundary and stop; do not switch identity, credentials or bypass.；runtime: Record typed runtime failure; do not infer empty.；empty: Keep bounded empty window and stop reason.；partial: Keep partial count and complete=false.；not_applicable: Do not invoke when an existing native adapter satisfies the need.
- **验收 / history**：核对对象 ID、内容类型、停止原因和时间；公开索引仅提供候选，描述不是视频，字幕须有实际文字；窗口非全量。；`not_tested`；SHA-256 `e14829c9de244610f2ed7fbb5afec9b9bd288ef5c2e98668735bf245a778399c`。

### `scripts/adapters/misc/research_public_text.py`

- **Category / scope / role**：`platform-generic-body` / `generic` / `candidate`；target：`article,page`。
- **职责与触发**：原始正文 · public_text；需要 body；前置 url
- **Needs / input modes**：`body`；default[url]
- **Outputs**：source-body source-body.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：正文与目标一致，排除空壳及登录提示。；`historical_only`；SHA-256 `6409b6137406c64cf1dbcb0356b6f2cab491df4c909da56b4ffb89a76107a4f9`。

### `scripts/adapters/misc/research_rsshub_feed.py`

- **Category / scope / role**：`platform-generic-feed` / `generic` / `candidate`；target：`feed`。
- **职责与触发**：公开列表 · rsshub_feed；需要 feed；前置 feed-url
- **Needs / input modes**：`feed`；default[feed-url]
- **Outputs**：feed-items feed.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：只作订阅索引，核对发布时间和原文链接。；`historical_only`；SHA-256 `68aa1856c4f5557bd2e8ec1048b3e331deda0d1a5d9ac2b5cb64ce75b98bc7b8`。

### `scripts/adapters/misc/research_public_metadata.py`

- **Category / scope / role**：`platform-generic-metadata` / `generic` / `candidate`；target：`通用/未限定`。
- **职责与触发**：详情元数据 · public_metadata；需要 metadata；前置 url
- **Needs / input modes**：`metadata`；default[url]
- **Outputs**：source-metadata metadata.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：仅元数据，不代替原始内容。；`historical_only`；SHA-256 `33024ab43991ccd61176f8ce32bbd8e288810d4df2b44d9f7e9bc3f441cb022e`。

### `scripts/adapters/github/research_github.py`

- **Category / scope / role**：`platform-github-repository` / `github` / `candidate`；target：`repository,issue`。
- **职责与触发**：GitHub 匿名 REST：仓库、README、指定 Issue/PR 及评论；按所需动作匹配输入：--url owner/repo；--url；--query
- **Needs / input modes**：`repository,read,body,search,discovery`；--url owner/repo[repo]；--url[url]；--query[query]
- **Outputs**：public-window research-github-v1 @ result.json
- **Dependencies**：`scripts/runtime/research_public_json.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对对象 ID、内容类型、停止原因和时间；公开索引仅提供候选，描述不是视频，字幕须有实际文字；窗口非全量。；`not_tested`；SHA-256 `bd3fbe4640a44785a1d2c3f18f7f6c972e6411dc8dcd92f3e5bddaa9f63c2823`。

### `scripts/adapters/instagram/research_instagram_search.py`

- **Category / scope / role**：`platform-instagram-discovery` / `instagram` / `candidate`；target：`通用/未限定`。
- **职责与触发**：发现候选 · instagram_search；需要 discovery；前置 query
- **Needs / input modes**：`discovery`；default[query]
- **Outputs**：candidate-list candidate-list.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：记录实际检索来源，索引命中仅为候选，不作站内全量。；`historical_only`；SHA-256 `a482d9568998308f4e3a2b6035b38d28a73655c74da348b57c21c8bfdd383421`。

### `scripts/adapters/instagram/research_instagram_comment_union.py`

- **Category / scope / role**：`platform-instagram-merge` / `instagram` / `candidate`；target：`post`。
- **职责与触发**：本地合并 · instagram_comment_union；需要 merge；前置 anon-receipt、replies-receipt
- **Needs / input modes**：`merge`；default[anon-receipt,replies-receipt]
- **Outputs**：merged-corpus merged-corpus.v1 @ returned items plus retained raw receipt
- **Dependencies**：`输入:anon-receipt；输入:replies-receipt`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：兼容的两组有界回执，按评论 ID 去重。；`historical_only`；SHA-256 `99a863f0eb6b29fada73fcbc5feeafdac877f3449ee5745ff4e262ffd8b3bc4e`。

### `scripts/adapters/instagram/research_instagram_embed.py`

- **Category / scope / role**：`platform-instagram-metadata` / `instagram` / `candidate`；target：`post`。
- **职责与触发**：详情元数据 · instagram_embed；需要 metadata；前置 url
- **Needs / input modes**：`metadata`；default[url]
- **Outputs**：source-metadata metadata.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：只有嵌入元数据与预览，不作完整媒体或评论。；`historical_only`；SHA-256 `de000e08b5fce6f9104bb28b7cc7b9f0c8e30882e682797e732f063325943aa9`。

### `scripts/adapters/instagram/research_instagram_union.py`

- **Category / scope / role**：`platform-instagram-union` / `instagram` / `candidate`；target：`profile,post`。
- **职责与触发**：Instagram 账号检索、公开资料、帖子；公开索引单独标记；按对象及输入选择：--action search --query；--action profile --username；--action posts --username
- **Needs / input modes**：`search,discovery,profile,posts`；--action search --query[query]；--action profile --username[username]；--action posts --username[username]；--source direct：search,discovery,profile,posts
- **Outputs**：public-window research-instagram-union-v1 @ result.json
- **Dependencies**：`scripts/runtime/research_public_window.py；scripts/adapters/instagram/research_instagram_profile.py；scripts/adapters/instagram/research_instagram_search.py；输入:beautifulsoup4 (HTML)`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return BAD_INPUT; do not guess identifiers.；boundary: Record boundary and stop; do not switch identity, credentials or bypass.；runtime: Record typed runtime failure; do not infer empty.；empty: Keep bounded empty window and stop reason.；partial: Keep partial count and complete=false.；not_applicable: Do not invoke when an existing native adapter satisfies the need.
- **验收 / history**：核对主体和来源、限制和父 ID；索引不是站内结果，未加载不是零条。；`not_tested`；SHA-256 `7777e4bd4f43d3fcbcc6c290afd50e6e493d501e27ec4ac4f2a9f7979cb3f765`。

### `scripts/adapters/misc/research_so360_ecommerce.py`

- **Category / scope / role**：`platform-jd-discovery` / `jd` / `candidate`；target：`product`。
- **职责与触发**：发现候选 · so360_ecommerce；需要 discovery；前置 query
- **Needs / input modes**：`discovery`；default[query]
- **Outputs**：candidate-list candidate-list.v1 @ returned items plus retained raw receipt
- **Dependencies**：`scripts/runtime/research_yahoo_index.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：限定商品索引；只返回待核商品候选。；`historical_only`；SHA-256 `ada249a8afff4b3a84abf55946295349229f6ba0b12999dcad57e2f6687791bf`。

### `scripts/adapters/kuaishou/research_kuaishou_comment_union.py`

- **Category / scope / role**：`platform-kuaishou-merge` / `kuaishou` / `candidate`；target：`video`。
- **职责与触发**：本地合并 · kuaishou_comment_union；需要 merge；前置 tree-receipt、list-receipt
- **Needs / input modes**：`merge`；default[tree-receipt,list-receipt]
- **Outputs**：merged-corpus merged-corpus.v1 @ returned items plus retained raw receipt
- **Dependencies**：`输入:list-receipt；输入:tree-receipt`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：输入必须同一视频、两种兼容格式，检查冲突。；`historical_only`；SHA-256 `8ef34de6799918cf5cdc34cb2c1ec1eeb0383482bc9d3333870bc60124422097`。

### `scripts/adapters/linkedin/research_linkedin_jobs.py`

- **Category / scope / role**：`platform-linkedin-public` / `linkedin` / `candidate`；target：`job`。
- **职责与触发**：linkedin 站内公开列表、索引、详情及字段来源；按所需动作匹配输入：--query；--url
- **Needs / input modes**：`search,discovery,jobs,read,body,job`；--query[query]；--url[url]；--source direct：search,discovery,jobs,read,body,job
- **Outputs**：public-window research-linkedin-public-v1 @ result.json
- **Dependencies**：`scripts/adapters/web/research_scoped_pages.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return BAD_INPUT; do not guess identifiers.；boundary: Record boundary and stop; do not switch identity, credentials or bypass.；runtime: Record typed runtime failure; do not infer empty.；empty: Keep bounded empty window and stop reason.；partial: Keep partial count and complete=false.；not_applicable: Do not invoke when an existing native adapter satisfies the need.
- **验收 / history**：核对对象 ID、内容类型、停止原因和时间；公开索引仅提供候选，描述不是视频，字幕须有实际文字；窗口非全量。；`not_tested`；SHA-256 `cd9a415dee0e7647726eb287279f0476e7bb967f8e594e527ef07b736f2b3488`。

### `scripts/adapters/mafengwo/research_mafengwo_poi_comments.py`

- **Category / scope / role**：`platform-mafengwo-roots` / `mafengwo` / `candidate`；target：`poi`。
- **职责与触发**：根评论 · mafengwo_poi_comments；需要 roots；前置 poi-id
- **Needs / input modes**：`roots`；default[poi-id]
- **Outputs**：comment-rows comment-rows.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对景点 ID 与根评、回复层级。；`conflict_help_only`；SHA-256 `f159b257c1f75a876a526b4e93cfbd9fab4d98e4cc9a10ee59a06dc93c749d2d`。

### `scripts/adapters/misc/research_media_discovery_enforce.py`

- **Category / scope / role**：`platform-media-coverage` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：视听核验 · media_discovery_enforce；需要 media-coverage；前置 media-receipts
- **Needs / input modes**：`media-coverage`；default[media-receipts]
- **Outputs**：media-coverage media-coverage.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核验媒体发现与阅读回执差额，不能证明实际看过。；`historical_only`；SHA-256 `38ad9bed6cd8e1e82a36969c8a3506b0dad614a1a6c908f999d8e23e40876897`。

### `scripts/adapters/qq/research_qq_channel.py`

- **Category / scope / role**：`platform-qq-channel-list` / `qq` / `candidate`；target：`channel`。
- **职责与触发**：公开列表 · qq_channel；需要 channel-list；前置 url
- **Needs / input modes**：`channel-list`；default[url]
- **Outputs**：channel-list channels.v1 @ returned items plus retained raw receipt
- **Dependencies**：`scripts/runtime/research_jina_reader.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：可见频道列表与帖子地址，不能代替评论。；`conflict_help_only`；SHA-256 `b62927a1f7a6d98c7502449571082e7f161ad6edebd549e73212c7e6a8a237ce`。

### `scripts/adapters/misc/research_receipt_archive.py`

- **Category / scope / role**：`platform-receipt-index` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：Manage the historical receipt archive for the lean deep-research-loop 2.x install.；需要 receipt-index；前置 archive-dir
- **Needs / input modes**：`receipt-index`；default[archive-dir]
- **Outputs**：receipt-index receipt-index.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：仅查历史回执索引，不作为当前在线验证。；`historical_only`；SHA-256 `512658187c7fd8706b1ee56839691cb02ddec4015a536a79e5c7c4417d8c51d2`。

### `scripts/adapters/reddit/research_reddit_archive.py`

- **Category / scope / role**：`platform-reddit-archive` / `reddit` / `candidate`；target：`post`。
- **职责与触发**：历史版本 · reddit_archive；需要 archive；前置 post-id、time-window
- **Needs / input modes**：`archive`；default[post-id,time-window]
- **Outputs**：archive-snapshot archive-snapshot.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：按归档时间和帖子 ID 核对，不作当前状态。；`historical_only`；SHA-256 `2be4c9d534f6105bf469b4a51ab721266f83a428b1bec3f81275b17102940a32`。

### `scripts/adapters/reddit/research_reddit_arctic_window.py`

- **Category / scope / role**：`platform-reddit-archive` / `reddit` / `candidate`；target：`post`。
- **职责与触发**：历史版本 · reddit_arctic_window；需要 archive；前置 post-id、time-window
- **Needs / input modes**：`archive`；default[post-id,time-window]
- **Outputs**：archive-snapshot archive-snapshot.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：按归档时间和帖子 ID 核对，不作当前状态。；`historical_only`；SHA-256 `2e121a0cf41d612bf27e1910e36b335a225b4443017969bf446f7af7a96b6e2c`。

### `scripts/adapters/reddit/research_reddit_post_body.py`

- **Category / scope / role**：`platform-reddit-archived-body` / `reddit` / `candidate`；target：`post`。
- **职责与触发**：历史正文或投影 · reddit_post_body；需要 archived-body；前置 post-id
- **Needs / input modes**：`archived-body`；default[post-id]
- **Outputs**：archived-body archived-body.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对归档时点与帖子 ID，不作实时原文。；`historical_only`；SHA-256 `b1401438373f6ac4f8bb12ba557bd59773c0a1f12f4c8d0fbfc11a4de4a5d7bd`。

### `scripts/adapters/reddit/research_reddit_public.py`

- **Category / scope / role**：`platform-reddit-body` / `reddit` / `candidate`；target：`post,subreddit`。
- **职责与触发**：Reddit URL、短链或帖 ID 阅读；社区列表、关键词及评论可排序；按对象及输入选择：--url；--post-id；--subreddit；--query
- **Needs / input modes**：`body,roots,read,subreddit,topics,search,discovery`；--url[url]；--post-id[post-id]；--subreddit[subreddit]；--query[query]
- **Outputs**：public-window research-reddit-public-v1 @ reddit-public-result.json
- **Dependencies**：`scripts/runtime/research_public_json.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对对象 ID、内容类型、停止原因和时间；公开索引仅提供候选，描述不是视频，字幕须有实际文字；窗口非全量。；`not_tested`；SHA-256 `2c0b10b99e1b7fa372087272e1ad70127ae4d6f5ec313775e18770e226d0b510`。

### `scripts/adapters/reddit/research_reddit_receipt_union.py`

- **Category / scope / role**：`platform-reddit-merge` / `reddit` / `candidate`；target：`post`。
- **职责与触发**：本地合并 · reddit_receipt_union；需要 merge；前置 receipts-2
- **Needs / input modes**：`merge`；default[receipts-2]
- **Outputs**：analysis analysis-report.v1 @ input hashes plus derived result；merged-corpus merged-corpus.v1 @ returned items plus retained raw receipt
- **Dependencies**：`输入:receipts-2`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：同一帖子、多份回执、稳定 ID、去重前后计数。；`historical_only`；SHA-256 `49c36aeef6f86d1b8f82a5d2713551ec7179e7faba868b353441cda36f04b8ce`。

### `scripts/adapters/reddit/research_reddit_gql.py`

- **Category / scope / role**：`platform-reddit-roots` / `reddit` / `candidate`；target：`post`。
- **职责与触发**：根评论 · reddit_gql；需要 roots；前置 post-id
- **Needs / input modes**：`roots`；default[post-id]
- **Outputs**：comment-rows comment-rows.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：仅限可直接读取的公开样本，核对目标和截断；受限即停。；`historical_only`；SHA-256 `6f91734899e46ffc1a6ea38e07272d5631bbce4ce264e0c7417261d787020acf`。

### `scripts/adapters/reddit/research_reddit_light.py`

- **Category / scope / role**：`platform-reddit-roots` / `reddit` / `candidate`；target：`post`。
- **职责与触发**：根评论 · reddit_light；需要 roots；前置 url
- **Needs / input modes**：`roots`；default[url]
- **Outputs**：comment-rows comment-rows.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：仅该帖子公开可见评论，核对截断和时间。；`historical_only`；SHA-256 `3114255d346fffddcd3f3883c99c0ce2c3e8178bf91111f23c4275f3efc2af9f`。

### `scripts/adapters/smzdm/research_smzdm_article.py`

- **Category / scope / role**：`platform-smzdm-body` / `smzdm` / `candidate`；target：`article`。
- **职责与触发**：原始正文 · smzdm_article；需要 body；前置 url
- **Needs / input modes**：`body`；default[url]
- **Outputs**：source-body source-body.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核实文章 ID、正文段落与发布时间，不能用索引代替。；`historical_only`；SHA-256 `d7065350223d2e445e56efdc42c956109f5ee6a25a79ee24802972d9be8a9245`。

### `scripts/adapters/smzdm/research_smzdm_search.py`

- **Category / scope / role**：`platform-smzdm-discovery` / `smzdm` / `candidate`；target：`通用/未限定`。
- **职责与触发**：发现候选 · smzdm_search；需要 discovery；前置 query
- **Needs / input modes**：`discovery`；default[query]
- **Outputs**：candidate-list candidate-list.v1 @ returned items plus retained raw receipt
- **Dependencies**：`scripts/adapters/_browser_runtime.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：按查询核实目标地址和实际来源。外站索引只产生线索。；`historical_only`；SHA-256 `3a41778812afe99c0f056377b17e5fdd4197564a91fae70089b5402c7e7c9fb1`。

### `scripts/adapters/smzdm/research_smzdm_comments.py`

- **Category / scope / role**：`platform-smzdm-roots` / `smzdm` / `candidate`；target：`article`。
- **职责与触发**：根评论 · smzdm_comments；需要 roots；前置 url
- **Needs / input modes**：`roots`；default[url]
- **Outputs**：comment-rows comment-rows.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对文章 ID 和评论层级。；`historical_only`；SHA-256 `6306d24136a033060707937c7c835d7af97196d20c36fd2507c9cc6c6b931e9b`。

### `scripts/adapters/tumblr/research_tumblr_post.py`

- **Category / scope / role**：`platform-tumblr-body` / `tumblr` / `candidate`；target：`post`。
- **职责与触发**：原始正文 · tumblr_post；需要 body；前置 url
- **Needs / input modes**：`body`；default[url]
- **Outputs**：source-body source-body.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：区分正文、转载、注释。；`historical_only`；SHA-256 `0ba0d6761be927819ce54061640aa63582a5132d6971ff46bfad1a0b0513cb08`。

### `scripts/adapters/tumblr/research_tumblr_readv1.py`

- **Category / scope / role**：`platform-tumblr-body` / `tumblr` / `candidate`；target：`post`。
- **职责与触发**：公开列表待核 · tumblr_readv1；需要 body；前置 blog、post-id
- **Needs / input modes**：`body`；default[blog,post-id]
- **Outputs**：source-body source-body.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：按原帖标识对齐正文，注明版本。；`historical_only`；SHA-256 `02a9882b801a28940a795158c31c35877378f6175558526648053029f9242cc9`。

### `scripts/adapters/tumblr/research_tumblr_resolve.py`

- **Category / scope / role**：`platform-tumblr-discovery` / `tumblr` / `candidate`；target：`post`。
- **职责与触发**：仅线索或索引 · tumblr_resolve；需要 discovery；前置 post-id
- **Needs / input modes**：`discovery`；default[post-id]
- **Outputs**：candidate-list candidate-list.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：候选地址须核对帖子 ID，不替代正文。；`historical_only`；SHA-256 `41c59256d788084c36a372648c06ba8fdf1a6e49943eab8a885d0c4db716fd66`。

### `scripts/adapters/tumblr/research_tumblr_public.py`

- **Category / scope / role**：`platform-tumblr-feed` / `tumblr` / `candidate`；target：`feed`。
- **职责与触发**：公开列表待核 · tumblr_public；需要 feed；前置 blog
- **Needs / input modes**：`feed`；default[blog]
- **Outputs**：feed-items feed.v1 @ returned items plus retained raw receipt
- **Dependencies**：`scripts/adapters/_browser_runtime.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：公开订阅窗口，只验证时间和帖子链接。；`historical_only`；SHA-256 `af35e6ce9e3a5d9b2bb56bb7ffe26a60b1abc1cdd3853421592dad8e6152292c`。

### `scripts/adapters/tumblr/research_tumblr_reply_union.py`

- **Category / scope / role**：`platform-tumblr-merge` / `tumblr` / `candidate`；target：`post`。
- **职责与触发**：本地合并 · tumblr_reply_union；需要 merge；前置 notes-receipt、thread-receipt
- **Needs / input modes**：`merge`；default[notes-receipt,thread-receipt]
- **Outputs**：analysis analysis-report.v1 @ input hashes plus derived result；merged-corpus merged-corpus.v1 @ returned items plus retained raw receipt
- **Dependencies**：`输入:notes-receipt；输入:thread-receipt`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：合并回复而非全部互动，按来源去重。；`historical_only`；SHA-256 `05667bf30050750e9662080e2b57cf2f85aff2894f41224d8ce44c24d2babd85`。

### `scripts/adapters/tumblr/research_tumblr_oembed.py`

- **Category / scope / role**：`platform-tumblr-metadata` / `tumblr` / `candidate`；target：`post`。
- **职责与触发**：详情元数据 · tumblr_oembed；需要 metadata；前置 url
- **Needs / input modes**：`metadata`；default[url]
- **Outputs**：source-metadata metadata.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：只有嵌入元数据与预览，不作完整媒体或评论。；`historical_only`；SHA-256 `1260ca4d3682350a038dc5639506893ace732cb268a5ebea5d24f24f8197dc10`。

### `scripts/adapters/tumblr/research_tumblr_thread.py`

- **Category / scope / role**：`platform-tumblr-replies` / `tumblr` / `candidate`；target：`post`。
- **职责与触发**：分页或回复 · tumblr_thread；需要 replies；前置 post-id
- **Needs / input modes**：`replies`；default[post-id]
- **Outputs**：reply-tree reply-tree.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：留父子关系和未展开项。；`historical_only`；SHA-256 `e16eea4ec0d15afe21d420f96714144378c08eb119e92241008e5d681662a965`。

### `scripts/adapters/tumblr/research_tumblr_canonical_notes.py`

- **Category / scope / role**：`platform-tumblr-roots` / `tumblr` / `candidate`；target：`post`。
- **职责与触发**：根评论 · tumblr_canonical_notes；需要 roots；前置 url
- **Needs / input modes**：`roots`；default[url]
- **Outputs**：comment-rows comment-rows.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：只纳入有正文的回复，点赞和转发另计。；`historical_only`；SHA-256 `cb7d74ae14dbc15af515a94ab08f2074cdfdc1555cec4c7d7bd3c17b61b7385f`。

### `scripts/adapters/v2ex/research_v2ex.py`

- **Category / scope / role**：`platform-v2ex-topics` / `v2ex` / `candidate`；target：`forum,topic,member`。
- **职责与触发**：V2EX 热门、节点、主题与回复、用户资料；按对象及输入选择：hot (no target)；--node；--user；--username；--topic-id；--replies-of；--url
- **Needs / input modes**：`hot,topics,node,user,profile,member-topics,read,body,replies`；hot (no target)[hot-list]；--node[node]；--user[username]；--username[username]；--topic-id[topic-id]；--replies-of[topic-id]；--url[url]
- **Outputs**：public-window research-v2ex-v1 @ result.json
- **Dependencies**：`scripts/runtime/research_public_json.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对对象 ID、内容类型、停止原因和时间；公开索引仅提供候选，描述不是视频，字幕须有实际文字；窗口非全量。；`not_tested`；SHA-256 `fad0cc183472eba4abf25004a26f6371abd05c8acb841128bba94a2edf6186f6`。

### `scripts/adapters/web/research_web_public.py`

- **Category / scope / role**：`platform-web-public` / `web` / `candidate`；target：`page,web`。
- **职责与触发**：公开 Exa 检索与 Jina 网页阅读；按所需动作匹配输入：--query；--url
- **Needs / input modes**：`search,discovery,read,body`；--query[query]；--url[url]
- **Outputs**：public-window research-web-public-v1 @ result.json
- **Dependencies**：`scripts/runtime/research_jina_reader.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return BAD_INPUT; do not guess identifiers.；boundary: Record boundary and stop; do not switch identity, credentials or bypass.；runtime: Record typed runtime failure; do not infer empty.；empty: Keep bounded empty window and stop reason.；partial: Keep partial count and complete=false.；not_applicable: Do not invoke when an existing native adapter satisfies the need.
- **验收 / history**：核对对象 ID、内容类型、停止原因和时间；公开索引仅提供候选，描述不是视频，字幕须有实际文字；窗口非全量。；`not_tested`；SHA-256 `2e384119a3d46a75d3bc964a67d70f74acb1f6df74fee89ed32e075d665dd1e0`。

### `scripts/adapters/wechat/research_wechat_mp_article.py`

- **Category / scope / role**：`platform-wechat-body` / `wechat` / `candidate`；target：`article`。
- **职责与触发**：原始正文 · wechat_mp_article；需要 body；前置 url
- **Needs / input modes**：`body`；default[url]
- **Outputs**：source-body source-body.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核实文章 ID、正文段落与发布时间，不能用索引代替。；`historical_only`；SHA-256 `34dea73426ef3966df187139a01032017cf6624b97d10a500606a67d51d81032`。

### `scripts/adapters/wechat/research_sogou_wechat.py`

- **Category / scope / role**：`platform-wechat-discovery` / `wechat` / `candidate`；target：`article`。
- **职责与触发**：发现候选 · sogou_wechat；需要 discovery；前置 query
- **Needs / input modes**：`discovery`；default[query]
- **Outputs**：candidate-list candidate-list.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：索引只作候选，核实原文后再引用。；`historical_only`；SHA-256 `3e10b97fb19ab73f69319ad1655053a2a286bb4102e041cdb2f8cf517e470422`。

### `scripts/adapters/wechat/research_wechat_index_body.py`

- **Category / scope / role**：`platform-wechat-discovery` / `wechat` / `candidate`；target：`article`。
- **职责与触发**：仅线索或索引 · wechat_index_body；需要 discovery；前置 query
- **Needs / input modes**：`discovery`；default[query]
- **Outputs**：candidate-list candidate-list.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：分开记录命中索引与真实正文；仅为检索候选。；`historical_only`；SHA-256 `8fcec76976d2562fe465402a09061404c3976adedb004996aeba11ffc8cb9bcc`。

### `scripts/adapters/wechat/research_wechat_search_baidu.py`

- **Category / scope / role**：`platform-wechat-discovery` / `wechat` / `candidate`；target：`通用/未限定`。
- **职责与触发**：发现候选 · wechat_search_baidu；需要 discovery；前置 query
- **Needs / input modes**：`discovery`；default[query]
- **Outputs**：candidate-list candidate-list.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：按查询核实目标地址和实际来源。外站索引只产生线索。；`historical_only`；SHA-256 `7d589222d283ce3ed738396d0d904a5d6df980c3a5f4d1c69570129f246a71cf`。

### `scripts/adapters/wechat/research_wechat_search_multi.py`

- **Category / scope / role**：`platform-wechat-discovery` / `wechat` / `candidate`；target：`通用/未限定`。
- **职责与触发**：发现候选 · wechat_search_multi；需要 discovery；前置 query
- **Needs / input modes**：`discovery`；default[query]
- **Outputs**：candidate-list candidate-list.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：按查询核实目标地址和实际来源。外站索引只产生线索。；`historical_only`；SHA-256 `0902f8513e2066eee30dea6d9dabfff25ccbaf72386e42b19b63a310c0f1608e`。

### `scripts/adapters/wechat/research_wechat_channels_preview_api.py`

- **Category / scope / role**：`platform-wechat-metadata` / `wechat` / `candidate`；target：`video`。
- **职责与触发**：详情元数据 · wechat_channels_preview_api；需要 metadata；前置 url
- **Needs / input modes**：`metadata`；default[url]
- **Outputs**：source-metadata metadata.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：预览元数据，不得计为完整视频。；`historical_only`；SHA-256 `a6f1efe7cb542d0ed59567a7fc39b65203c42d5a5e437327e36af1b380cc65d6`。

### `scripts/adapters/wechat/research_wechat_message_digest.py`

- **Category / scope / role**：`platform-wechat-quoted-excerpts` / `wechat` / `candidate`；target：`article`。
- **职责与触发**：引用摘录而非评论 · wechat_message_digest；需要 quoted-excerpts；前置 article-text
- **Needs / input modes**：`quoted-excerpts`；default[article-text]
- **Outputs**：quoted-excerpts excerpts.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：仅文中摘录，不作原始评论。；`historical_only`；SHA-256 `6eb47512ac93bd7b2c4b5005a0ae9066988fa191f8346d637a7398170cbe1763`。

### `scripts/adapters/weibo/research_weibo_search.py`

- **Category / scope / role**：`platform-weibo-discovery` / `weibo` / `candidate`；target：`post`。
- **职责与触发**：发现候选 · weibo_search；需要 discovery；前置 query
- **Needs / input modes**：`discovery`；default[query]
- **Outputs**：candidate-list candidate-list.v1 @ returned items plus retained raw receipt
- **Dependencies**：`scripts/adapters/_browser_runtime.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对关键词与命中帖子；热榜和推荐流不算检索。；`conflict_help_only`；SHA-256 `5163731e3dfc3bdb3af6feb7b82d9036825b04d74bcaba66f8a04214e7c9600a`。

### `scripts/adapters/weibo/research_weibo_receipt_union.py`

- **Category / scope / role**：`platform-weibo-merge` / `weibo` / `candidate`；target：`post`。
- **职责与触发**：本地合并 · weibo_receipt_union；需要 merge；前置 receipts-2
- **Needs / input modes**：`merge`；default[receipts-2]
- **Outputs**：analysis analysis-report.v1 @ input hashes plus derived result；merged-corpus merged-corpus.v1 @ returned items plus retained raw receipt
- **Dependencies**：`输入:receipts-2`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：同一帖子、多份回执、稳定 ID、去重前后计数。；`historical_only`；SHA-256 `9331caed52ebf59f6811f56031d5c421ec1db231d84a9a90237a8f7ae4d26b16`。

### `scripts/adapters/weibo/research_weibo_public.py`

- **Category / scope / role**：`platform-weibo-ranking` / `weibo` / `candidate`；target：`ranking`。
- **职责与触发**：公开列表 · weibo_public；需要 ranking；前置 time-window
- **Needs / input modes**：`ranking`；default[time-window]
- **Outputs**：ranking-window ranking.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：记录热榜快照时间与排序，不作查询结果。；`historical_only`；SHA-256 `b4e08acebafbc7900c1df1bc1b624ce50fc9fa711f95704d91b032d0025ed47b`。

### `scripts/adapters/weibo/research_weibo_comments.py`

- **Category / scope / role**：`platform-weibo-roots` / `weibo` / `candidate`；target：`post`。
- **职责与触发**：根评论 · weibo_comments；需要 roots；前置 url
- **Needs / input modes**：`roots`；default[url]
- **Outputs**：comment-rows comment-rows.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：逐条核对帖子 ID、根评及样本边界。；`historical_only`；SHA-256 `7c326c3dd508438c973a0d64691870c6b0fa760a27cb62c189242c47d8efabd4`。

### `scripts/adapters/x/research_nitter_rss_union.py`

- **Category / scope / role**：`platform-x-feed-merge` / `x` / `candidate`；target：`feed`。
- **职责与触发**：本地合并 · nitter_rss_union；需要 feed-merge；前置 receipts-2
- **Needs / input modes**：`feed-merge`；default[receipts-2]
- **Outputs**：merged-feed feed-merge.v1 @ returned items plus retained raw receipt
- **Dependencies**：`输入:receipts-2`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对多份历史 RSS 回执格式与去重键，不代表实时全量。；`historical_only`；SHA-256 `c3d3adebc579a375b606a9e0532762664bb151408527139064ed591b5b292b15`。

### `scripts/adapters/x/research_x_list_public.py`

- **Category / scope / role**：`platform-x-list` / `x` / `candidate`；target：`feed`。
- **职责与触发**：公开列表待核 · x_list_public；需要 list；前置 list-id
- **Needs / input modes**：`list`；default[list-id]
- **Outputs**：public-list list.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：区分公开列表与个性化信息流。；`historical_only`；SHA-256 `e14158982295d6b8c604b1a45a2530360d60a1ec0dc2c3b1a82c6fc3553f1fcc`。

### `scripts/adapters/x/research_x_syndication_timeline.py`

- **Category / scope / role**：`platform-x-timeline` / `x` / `candidate`；target：`feed`。
- **职责与触发**：公开列表待核 · x_syndication_timeline；需要 timeline；前置 public-url
- **Needs / input modes**：`timeline`；default[public-url]
- **Outputs**：analysis analysis-report.v1 @ input hashes plus derived result；timeline-items timeline.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：仅公开时间窗，不能推出完整历史。；`historical_only`；SHA-256 `a6042c7ea3422e41d06cf8fda396607e454c5cd73354d97d0603682033ae435d`。

### `scripts/adapters/x/research_x_union.py`

- **Category / scope / role**：`platform-x-union` / `x` / `candidate`；target：`post,profile,feed`。
- **职责与触发**：X 近期推文、会话回复与资料；按作者筛选、父子关联，镜像非原站；按对象及输入选择：--action search --query；--action tweets --username；--action profile --username；--action thread --url；--action thread --post-id
- **Needs / input modes**：`search,discovery,tweets,timeline,profile,roots,replies`；--action search --query[query]；--action tweets --username[username]；--action profile --username[username]；--action thread --url[url]；--action thread --post-id[post-id]；--source direct：tweets,timeline
- **Outputs**：public-window research-x-union-v1 @ result.json
- **Dependencies**：`scripts/runtime/research_public_window.py；scripts/adapters/x/research_x_public.py；scripts/adapters/x/research_x_syndication_timeline.py；输入:beautifulsoup4 (HTML)`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return BAD_INPUT; do not guess identifiers.；boundary: Record boundary and stop; do not switch identity, credentials or bypass.；runtime: Record typed runtime failure; do not infer empty.；empty: Keep bounded empty window and stop reason.；partial: Keep partial count and complete=false.；not_applicable: Do not invoke when an existing native adapter satisfies the need.
- **验收 / history**：核对主体和来源、限制和父 ID；索引不是站内结果，未加载不是零条。；`not_tested`；SHA-256 `60078fbc3fd737d4d6207fa107ae3be8354da4e0a404b5458313d9997a2e3c46`。

### `scripts/adapters/xhs/research_xhs_search.py`

- **Category / scope / role**：`platform-xhs-discovery` / `xhs` / `candidate`；target：`通用/未限定`。
- **职责与触发**：发现候选 · xhs_search；需要 discovery；前置 query
- **Needs / input modes**：`discovery`；default[query]
- **Outputs**：candidate-list candidate-list.v1 @ returned items plus retained raw receipt
- **Dependencies**：`scripts/runtime/research_yahoo_index.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：记录实际检索来源，索引命中仅为候选，不作站内全量。；`historical_only`；SHA-256 `9a588f758cd65d5356612e2666caf27f3c2bae91a529fc4b56d6c8d2c0484429`。

### `scripts/adapters/xhs/research_xhs_union.py`

- **Category / scope / role**：`platform-xhs-union` / `xhs` / `candidate`；target：`note`。
- **职责与触发**：小红书笔记、公开检索、已载入一级评论及子回复；按对象及输入选择：--action search --query；--action read --url；--action comments --url
- **Needs / input modes**：`search,discovery,read,body,comments,roots,replies`；--action search --query[query]；--action read --url[url]；--action comments --url[url]；--source direct：search,discovery,read,body,comments,roots,replies
- **Outputs**：public-window research-xiaohongshu-union-v1 @ result.json
- **Dependencies**：`scripts/runtime/research_public_window.py；scripts/adapters/xhs/research_xhs_ssr_note.py；scripts/adapters/xhs/research_xhs_search.py；scripts/runtime/research_yahoo_index.py；输入:beautifulsoup4 (HTML)`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return BAD_INPUT; do not guess identifiers.；boundary: Record boundary and stop; do not switch identity, credentials or bypass.；runtime: Record typed runtime failure; do not infer empty.；empty: Keep bounded empty window and stop reason.；partial: Keep partial count and complete=false.；not_applicable: Do not invoke when an existing native adapter satisfies the need.
- **验收 / history**：核对主体和来源、限制和父 ID；索引不是站内结果，未加载不是零条。；`not_tested`；SHA-256 `992ef0e8093b1b5110d21ca6f65971013b78ef7f162594b15a38ebbd003e613f`。

### `scripts/adapters/xueqiu/research_xueqiu.py`

- **Category / scope / role**：`platform-xueqiu-quote` / `xueqiu` / `candidate`；target：`security`。
- **职责与触发**：腾讯公开行情快照与证券检索，不是雪球社区内容；按所需动作匹配输入：--symbol；--url；--query
- **Needs / input modes**：`quote,search,discovery`；--symbol[symbol]；--url[url]；--query[query]
- **Outputs**：public-window research-xueqiu-v1 @ result.json
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对对象 ID、内容类型、停止原因和时间；公开索引仅提供候选，描述不是视频，字幕须有实际文字；窗口非全量。；`not_tested`；SHA-256 `7fce4e4fe469786998f9cae8ee3e30ae29e1621a9d4589a4de39a53ef2905a02`。

### `scripts/adapters/youtube/research_youtube_transcript.py`

- **Category / scope / role**：`platform-youtube-captions` / `youtube` / `candidate`；target：`video`。
- **职责与触发**：字幕 · youtube_transcript；需要 captions；前置 transcript、source-url
- **Needs / input modes**：`captions`；default[transcript,source-url]
- **Outputs**：timed-captions timed-captions.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对本地逐字稿与视频来源及时间码。；`historical_only`；SHA-256 `ba9d5c9ce102b0bc40a2e95d3127854a865995cdf315a0db5d228cdc733a087c`。

### `scripts/adapters/youtube/research_youtube_video.py`

- **Category / scope / role**：`platform-youtube-public` / `youtube` / `candidate`；target：`video`。
- **职责与触发**：youtube 公开视频详情与单轨字幕；yt-dlp 搜索；按所需动作匹配输入：--url；--action subtitle --url；--action search --query
- **Needs / input modes**：`read,metadata,captions,subtitle,search,discovery`；--url[url]；--action subtitle --url[url]；--action search --query[query,yt-dlp]
- **Outputs**：public-window research-youtube-video-v1 @ result.json
- **Dependencies**：`agent_wholly_reach/portable_runtime.py；scripts/runtime/research_public_json.py；输入:yt-dlp (verified local, venv, PATH or Python; search only)`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return BAD_INPUT; do not guess identifiers.；boundary: Record boundary and stop; do not switch identity, credentials or bypass.；runtime: Record typed runtime failure; do not infer empty.；empty: Keep bounded empty window and stop reason.；partial: Keep partial count and complete=false.；not_applicable: Do not invoke when an existing native adapter satisfies the need.
- **验收 / history**：核对对象 ID、内容类型、停止原因和时间；公开索引仅提供候选，描述不是视频，字幕须有实际文字；窗口非全量。；`not_tested`；SHA-256 `cd649053355196b395ed1e1d564b05b75107eecf5f25ec3834be682a9653f111`。

### `scripts/adapters/youtube/research_youtube_nested_tree.py`

- **Category / scope / role**：`platform-youtube-replies` / `youtube` / `candidate`；target：`video`。
- **职责与触发**：分页或回复 · youtube_nested_tree；需要 replies；前置 root-receipt
- **Needs / input modes**：`replies`；default[root-receipt]
- **Outputs**：reply-tree reply-tree.v1 @ returned items plus retained raw receipt
- **Dependencies**：`输入:root-receipt`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对回复父 ID、根回执及可见页。；`historical_only`；SHA-256 `19eee3008d61ab2b0e0a711a043dfef11dabfa49bc0b149b48643452203ab716`。

### `scripts/adapters/youtube/research_youtube_comments_api.py`

- **Category / scope / role**：`platform-youtube-roots` / `youtube` / `candidate`；target：`video`。
- **职责与触发**：根评论 · youtube_comments_api；需要 roots；前置 url
- **Needs / input modes**：`roots`；default[url]
- **Outputs**：comment-rows comment-rows.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对视频 ID 与根评论 ID、分页和截断。；`historical_only`；SHA-256 `e0c578e2bb06bb6063a26e674700f81b324eda53b7e0e27deab9b6d758c7b705`。

### `scripts/adapters/zhihu/research_zhihu_article_cursor_comments.py`

- **Category / scope / role**：`platform-zhihu-comment-pages` / `zhihu` / `candidate`；target：`article`。
- **职责与触发**：分页或回复 · zhihu_article_cursor_comments；需要 comment-pages；前置 url、page-budget
- **Needs / input modes**：`comment-pages`；default[url,page-budget]
- **Outputs**：comment-pages comment-pages.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：按文章与游标核对重复及截断。；`historical_only`；SHA-256 `7edb34bd632e578779d68fc43455bdab561a0d08cf2d1a6db46f6c5ecd343c81`。

### `scripts/adapters/zhihu/research_zhihu_search.py`

- **Category / scope / role**：`platform-zhihu-discovery` / `zhihu` / `candidate`；target：`通用/未限定`。
- **职责与触发**：发现候选 · zhihu_search；需要 discovery；前置 query
- **Needs / input modes**：`discovery`；default[query]
- **Outputs**：candidate-list candidate-list.v1 @ returned items plus retained raw receipt
- **Dependencies**：`scripts/runtime/research_yahoo_index.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：记录实际检索来源，索引命中仅为候选，不作站内全量。；`historical_only`；SHA-256 `b31234164bd9d66d38390f9c21d2517502055780c367b9b374e864c6e6ae0c77`。

### `scripts/adapters/zhihu/research_zhihu_answer_comments.py`

- **Category / scope / role**：`platform-zhihu-roots` / `zhihu` / `candidate`；target：`answer`。
- **职责与触发**：根评论 · zhihu_answer_comments；需要 roots；前置 url
- **Needs / input modes**：`roots`；default[url]
- **Outputs**：comment-rows comment-rows.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：保留回答 ID，区分问题页评论。；`historical_only`；SHA-256 `bfe813f50538360e281fdc8688ac6e4fefbc1141300297861d1d981b5fb2e142`。

### `scripts/adapters/zhihu/research_zhihu_article_comments.py`

- **Category / scope / role**：`platform-zhihu-roots` / `zhihu` / `candidate`；target：`article`。
- **职责与触发**：根评论 · zhihu_article_comments；需要 roots；前置 url
- **Needs / input modes**：`roots`；default[url]
- **Outputs**：comment-rows comment-rows.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：只计对应文章评论，不计问答。；`historical_only`；SHA-256 `3b588430f3930d8e66f849fe3d71f6af99f15ca5294ff4538831fbc87d468bc7`。

### `scripts/adapters/zhihu/research_zhihu_question_hot_comments.py`

- **Category / scope / role**：`platform-zhihu-roots` / `zhihu` / `candidate`；target：`question`。
- **职责与触发**：根评论 · zhihu_question_hot_comments；需要 roots；前置 url
- **Needs / input modes**：`roots`；default[url]
- **Outputs**：comment-rows comment-rows.v1 @ returned items plus retained raw receipt
- **Dependencies**：`scripts/adapters/_browser_runtime.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：明确标注为热评窗口，不推断全量。；`conflict_help_only`；SHA-256 `282d06dccf7faf33ea092b2e7e8df78911214ef09d2a1351f3914f328aec7d92`。

### `scripts/engine/research_global_breadth.py`

- **Category / scope / role**：`research-engine-breadth` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：Multi-Lingual & Multi-Domain Global Breadth Connectors (deep-research-loop 3.0.0).；需要 breadth；前置 query
- **Needs / input modes**：`breadth`；default[query]
- **Outputs**：source-matrix breadth.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：按语种、地区列假说缺口，保留来源独立性。；`historical_only`；SHA-256 `88f7d58826bb68fa698c6afbfc21dc1cfc2896857b2e9ba342d9fa57af24c81c`。

### `scripts/engine/research_provenance_trace.py`

- **Category / scope / role**：`research-engine-compare` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：Internet-detective / lost-media provenance toolkit (stdlib-first).；需要 compare；前置 local-original、local-candidate
- **Needs / input modes**：`compare`；default[local-original,local-candidate]
- **Outputs**：task-result result.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：比对本地物证，感知相似不能证明同源。；`historical_only`；SHA-256 `bb00a802d4586df80c1655f1423993f83e585ab9f6055473fa0f5f65518b6e81`。

### `scripts/engine/research_citation_snowball.py`

- **Category / scope / role**：`research-engine-corrections` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：Academic Citation Graph Snowballing + Retraction/Correction Checker.；需要 corrections；前置 doi
- **Needs / input modes**：`corrections`；default[doi]
- **Outputs**：correction-list corrections.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：校验标识和更正范围；未发现不等于不存在。；`historical_only`；SHA-256 `76b532e77d064ad16b4a47ad917c8659d502b59a221eb638ce667b0f0218cd7d`。

### `scripts/engine/research_community_coverage.py`

- **Category / scope / role**：`research-engine-coverage` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：Check current selected-platform search receipts and honest reading gaps.；需要 coverage；前置 db、coverage-spec
- **Needs / input modes**：`coverage`；default[db,coverage-spec]
- **Outputs**：coverage-report coverage.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核实要求清单与实际样本，保留未覆盖项。；`historical_only`；SHA-256 `b21210d7149441c433fd76c4904b6d0959ef0233686e60deaec0e36d30d0acfc`。

### `scripts/engine/research_primary_sources.py`

- **Category / scope / role**：`research-engine-filing` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：Structured Primary Source Connectors for deep-research-loop 3.0.0.；需要 filing；前置 ticker、period
- **Needs / input modes**：`filing`；default[ticker,period]
- **Outputs**：primary-record primary-record.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对第一方披露、报告期与币种。；`historical_only`；SHA-256 `93226baed0613c3eec2c56f78ff5b82753c016312fafd5e1efbddb9c55492237`。

### `scripts/engine/research_deep_doc.py`

- **Category / scope / role**：`research-engine-fulltext` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：Deep Document & Structured Table Extractor (deep-research-loop 3.0.0).；需要 fulltext / table；前置 document
- **Needs / input modes**：`fulltext,table`；default[document]
- **Outputs**：document-text document-text.v1 @ returned items plus retained raw receipt；located-table located-table.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：原件正文定位，表格须列出页码、列标题与单位。；`historical_only`；SHA-256 `daaef3f96452f3460f50468f19384174618fba01a1080b342bda93e2127c1e6e`。

### `scripts/engine/research_evidence_graph.py`

- **Category / scope / role**：`research-engine-graph` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：Generate a zero-dependency interactive HTML Evidence Graph & Audit Dashboard (DRL 3.0).；需要 graph；前置 ledger
- **Needs / input modes**：`graph`；default[ledger]
- **Outputs**：evidence-graph graph.v1 @ returned items plus retained raw receipt
- **Dependencies**：`输入:ledger`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对主张及证据节点，检查孤点；图不构成验证。；`historical_only`；SHA-256 `2a4c50bb815b1f2c32f2c8f321cd7cd74720b130b4f6b6847c62e2dc5d88e928`。

### `scripts/engine/research_calc_sandbox.py`

- **Category / scope / role**：`research-engine-numeric` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：Reproducible Calculation & Tornado Sensitivity Sandbox for deep-research-loop 3.2.；需要 numeric；前置 spec、inputs
- **Needs / input modes**：`numeric`；default[spec,inputs]
- **Outputs**：analysis analysis-report.v1 @ input hashes plus derived result；calculation calculation.v1 @ returned items plus retained raw receipt
- **Dependencies**：`输入:inputs；输入:spec`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核实输入出处、单位、公式及复算结果。；`historical_only`；SHA-256 `039a0f1f2f46644aa11f1d02e5aa2e241116cde82536d6b3b679e21cab0894ab`。

### `scripts/engine/research_comment_analytics.py`

- **Category / scope / role**：`research-engine-sample` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：Full-Corpus Quantitative Comment Analytics Pipeline for deep-research-loop 3.0.0.；需要 sample；前置 corpus
- **Needs / input modes**：`sample`；default[corpus]
- **Outputs**：analysis analysis-report.v1 @ input hashes plus derived result；analysis-report analysis-report.v1 @ returned items plus retained raw receipt
- **Dependencies**：`输入:corpus`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对分母、缺失、重复及样本层级。；`historical_only`；SHA-256 `690ecd56b85998af224d174b1b3eb467730f002aaa1ca53ce74d055edb57a8d1`。

### `scripts/engine/research_source_memory.py`

- **Category / scope / role**：`research-engine-source-history` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：Cross-Task Source Reputation & Terminology Knowledge Base (SQLite).；需要 source-history；前置 ledger
- **Needs / input modes**：`source-history`；default[ledger]
- **Outputs**：source-memory source-memory.v1 @ returned items plus retained raw receipt
- **Dependencies**：`输入:ledger`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：既有来源作为线索，必须核实版本与时点。；`historical_only`；SHA-256 `883fa55f51a8d97c5b938a30ffb4ad7c22b7c09fe007b94407dc5ba84b759648`。

### `scripts/runtime/research_public_fetch_batch.py`

- **Category / scope / role**：`research-runtime-batch` / `generic` / `candidate`；target：`通用/未限定`。
- **职责与触发**：基础设施或专项 · public_fetch_batch；需要 batch；前置 public-urls、budget
- **Needs / input modes**：`batch`；default[public-urls,budget]
- **Outputs**：batch-receipts batch.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,hard-request-cap,http-401,http-403,http-429,js-required,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：只抓清单中的 URL，非链接发现器；检查各页状态、原件摘要和范围，重定向不算同一 HTTP 请求。；`historical_only`；SHA-256 `d46f53c60855cb0561717002cd7ca3e478e052bd57aa30ce191df93dd5f58d19`。

### `scripts/runtime/research_markitdown.py`

- **Category / scope / role**：`research-runtime-convert` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：文档与表格 · markitdown；需要 convert；前置 document
- **Needs / input modes**：`convert`；default[document]
- **Outputs**：converted-document convert.v1 @ returned items plus retained raw receipt
- **Dependencies**：`agent_wholly_reach/native_packages.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：对本地文档转换后抽查表格、标题、缺页，不能独立证明事实。；`historical_only`；SHA-256 `8a845c398b967bfdf60c09f09a35c810cfd7ecbd541c71d8a8304db1f4daa303`。

### `scripts/runtime/research_public_index.py`

- **Category / scope / role**：`research-runtime-discovery` / `generic` / `candidate`；target：`通用/未限定`。
- **职责与触发**：发现候选 · public_index；需要 discovery；前置 query
- **Needs / input modes**：`discovery`；default[query]
- **Outputs**：candidate-list candidate-list.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：仅公开索引，须回到原始文档核对。；`historical_only`；SHA-256 `95f14c73287801a0643d8ae50a910f08ef45b4a28e30edf82fa9942acea7e425`。

### `scripts/runtime/research_extract.py`

- **Category / scope / role**：`research-runtime-extract` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：处理已经取得的本地 HTML；仅推荐 --html 文件或标准输入模式。；需要 extract 且已有本地 HTML；不需重新下载。
- **Needs / input modes**：`extract`；article-text-from-html[html]
- **Outputs**：analysis analysis-report.v1 @ input hashes plus derived result；extracted-article extract.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：仅核对本地网页正文抽取，包括实质段落和乱码。；`historical_only`；SHA-256 `3946c8956b0fa4f8e49f2bdad0aac3e22b71401d5a43baff460f921cad36409a`。

### `scripts/runtime/research_media_full_read.py`

- **Category / scope / role**：`research-runtime-frames` / `*` / `candidate`；target：`video`。
- **职责与触发**：视听核验 · media_full_read；需要 frames / audio；前置 local-media
- **Needs / input modes**：`frames,audio`；default[local-media]
- **Outputs**：frame-evidence frame-evidence.v1 @ returned items plus retained raw receipt；audio-evidence audio-evidence.v1 @ returned items plus retained raw receipt
- **Dependencies**：`agent_wholly_reach/portable_runtime.py；scripts/runtime/research_video_ytdlp.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：只用已有本地原件，帧与声音分别保留时间码和人工核对。；`historical_only`；SHA-256 `78c5b0c40ca44b49c2b07f1ef7130e2cd8b286451668f02fc8ced584cbb0c437`。

### `scripts/runtime/research_pdf_text.py`

- **Category / scope / role**：`research-runtime-fulltext` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：文档与表格 · pdf_text；需要 fulltext；前置 pdf
- **Needs / input modes**：`fulltext`；default[pdf]
- **Outputs**：analysis analysis-report.v1 @ input hashes plus derived result；document-text document-text.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：本地 PDF 文本与页码对照，乱码不能视为正文。；`historical_only`；SHA-256 `a1fb9ce8edcf4c799ea21e1bbe0856c38bfb200e1cd9af2e3a68ff2ad13ceeea`。

### `scripts/runtime/research_mdream.py`

- **Category / scope / role**：`research-runtime-markdown` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：处理已经取得的本地 HTML；仅推荐 --html 文件或标准输入模式。；需要 markdown 且已有本地 HTML；不需重新下载。
- **Needs / input modes**：`markdown`；markdown-from-html[html]
- **Outputs**：analysis analysis-report.v1 @ input hashes plus derived result；markdown-document markdown.v1 @ returned items plus retained raw receipt
- **Dependencies**：`agent_wholly_reach/portable_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：只转换已有公开 HTML，检查正文与引用保留。；`historical_only`；SHA-256 `544f14ecba0ac3aa87ccba333299baa38d862a5cde18fc6c4991e4e168cb845f`。

### `scripts/runtime/research_crawl4ai.py`

- **Category / scope / role**：`research-runtime-render` / `generic` / `candidate`；target：`通用/未限定`。
- **职责与触发**：基础设施或专项 · crawl4ai；静态内容不足且确认是普通前端渲染时读取单个公开页面；核对最终 URL 和正文，遇访问限制停止。
- **Needs / input modes**：`render`；default[public-url,js-required,browser-ready,time-budget]
- **Outputs**：rendered-page render.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,hard-request-cap,http-401,http-403,http-429,login-required,paywall,rate-limited,static-html-sufficient`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：仅普通公开 JS 渲染；静态已满足、访问边界、或需硬网络请求上限时不选。检查渲染后的正文与最终 URL。；`historical_only`；SHA-256 `8e22e263b7e328bfb7e7ab9085bd053ee12d08a4824826910993a1b33f144e88`。

### `scripts/runtime/research_crawlee.py`

- **Category / scope / role**：`research-runtime-static-site` / `generic` / `candidate`；target：`通用/未限定`。
- **职责与触发**：基础设施或专项 · crawlee；从一个公开入口用 Cheerio 跟随同域链接，不执行 JS；核对各页 URL 与请求上限。
- **Needs / input modes**：`static-site`；default[public-seed,same-domain,page-budget,crawlee-ready]
- **Outputs**：task-result result.v1 @ returned items plus retained raw receipt
- **Dependencies**：`agent_wholly_reach/portable_runtime.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,hard-request-cap,http-401,http-403,http-429,js-required,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：maxRequestsPerCrawl 约束处理请求条目；底层重试与跳转不是严格的网络请求上限。按实际页逐项验收。；`historical_only`；SHA-256 `60ec59cc873a569f7db2c47fc8d4586053033db0f0a135b405a411ed29124ef2`。

### `scripts/runtime/research_scrapy.py`

- **Category / scope / role**：`research-runtime-static-site` / `generic` / `candidate`；target：`通用/未限定`。
- **职责与触发**：基础设施或专项 · scrapy；按单个公开入口读取同域静态 HTML；记录逐页 URL、正文、状态和实际页数。
- **Needs / input modes**：`static-site`；default[public-seed,same-domain,page-budget,scrapy-ready]
- **Outputs**：task-result result.v1 @ returned items plus retained raw receipt
- **Dependencies**：`agent_wholly_reach/native_packages.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,hard-request-cap,http-401,http-403,http-429,js-required,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：核对实际返回页数和同域范围。此适配器可能提前入队多条链接，不保证 HTTP 请求数严格不超过 max-pages。；`historical_only`；SHA-256 `fb4080889d96f9619a4202e9f2bdb04073ddb44dea3aa834353324964ac30e80`。

### `scripts/runtime/research_autoscraper.py`

- **Category / scope / role**：`research-runtime-structured` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：从公开 URL 学习或复用字段提取规则；有公开页面 URL，并有已保存模型或页面上可见的示例值；已有合适模型时优先复用。
- **Needs / input modes**：`structured`；reuse-model[public-url,saved-model]；learn-visible-value[public-url,example]
- **Outputs**：structured-records structured.v1 @ returned items plus retained raw receipt
- **Dependencies**：`agent_wholly_reach/native_packages.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：区分精确匹配和相似匹配；零字段不算已取得数据。离线 HTML 不是此 CLI 的输入。；`historical_only`；SHA-256 `f55776e7c33e26cb98ed79a5ead076d4fe8dd04de46ccea91d0dfa983205efe8`。

### `scripts/runtime/research_pdf_layout.py`

- **Category / scope / role**：`research-runtime-table` / `*` / `candidate`；target：`通用/未限定`。
- **职责与触发**：文档与表格 · pdf_layout；需要 table；前置 pdf、line-layout
- **Needs / input modes**：`table`；default[pdf,line-layout]
- **Outputs**：analysis analysis-report.v1 @ input hashes plus derived result；located-table located-table.v1 @ returned items plus retained raw receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：仅行式 PDF，抽查跨页错行及原表单位。；`historical_only`；SHA-256 `762d727513f7652cebb043ea0070f73bbf85dd0045e2355448b459d79c264b41`。

## manual（92）

### `scripts/adapters/baidu/research_tieba_aiotieba.py`

- **Category / scope / role**：`review-manual-baidu` / `baidu` / `manual`；target：`通用/未限定`。
- **职责与触发**：公开列表待核 · tieba_aiotieba；存在 list 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对列表对象和窗口，禁止外推全量。；`historical_only`；SHA-256 `1818b67b4eaff76decceaa9b7ea871d497fcc9f3629d7e91d3bcfdb29164b222`。

### `scripts/adapters/bilibili/research_bilibili_all_layers.py`

- **Category / scope / role**：`review-manual-bilibili` / `bilibili` / `manual`；target：`通用/未限定`。
- **职责与触发**：媒体线索 · bilibili_all_layers；存在 media-index 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只登记媒体线索；不得把封面、文字和元数据当视听核验。；`conflict_help_only`；SHA-256 `f8188b93905c2d98602e59f50072142e1efcada7cb5e9ef7b23fc8c3504fd33f`。

### `scripts/adapters/bilibili/research_bilibili_dual_cursor_tree.py`

- **Category / scope / role**：`review-manual-bilibili` / `bilibili` / `manual`；target：`通用/未限定`。
- **职责与触发**：线程取证待核 · bilibili_dual_cursor_tree；存在 thread-check 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对帖子类型、父子关系与实际窗口；不得假定离线合并。；`historical_only`；SHA-256 `3b95d6b9cd1d2a6752bcf8fbb40939b7b8374a380b88a233ec4881fe18282dcc`。

### `scripts/adapters/bilibili/research_bilibili_dynamic_oid_comments.py`

- **Category / scope / role**：`review-manual-bilibili` / `bilibili` / `manual`；target：`通用/未限定`。
- **职责与触发**：线程取证待核 · bilibili_dynamic_oid_comments；存在 thread-check 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对帖子类型、父子关系与实际窗口；不得假定离线合并。；`historical_only`；SHA-256 `4263e03a7b4129837fbf7d4d0ee3071419c390e04ee2702824029c5189f436e0`。

### `scripts/adapters/bilibili/research_bilibili_dynamic_tree_full.py`

- **Category / scope / role**：`review-manual-bilibili` / `bilibili` / `manual`；target：`通用/未限定`。
- **职责与触发**：线程取证待核 · bilibili_dynamic_tree_full；存在 thread-check 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对帖子类型、父子关系与实际窗口；不得假定离线合并。；`historical_only`；SHA-256 `7c40659d1e75a02c22b5ff1dc520d2bcafa212199591986399fb1c39688d595c`。

### `scripts/adapters/bilibili/research_bilibili_main_roots.py`

- **Category / scope / role**：`review-manual-bilibili` / `bilibili` / `manual`；target：`通用/未限定`。
- **职责与触发**：线程取证待核 · bilibili_main_roots；存在 thread-check 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对帖子类型、父子关系与实际窗口；不得假定离线合并。；`historical_only`；SHA-256 `e0697171dc6ff3eae34d9b47dce0f86c59ba18b3ae789b4b770296234f613df6`。

### `scripts/adapters/bilibili/research_bilibili_union_tree.py`

- **Category / scope / role**：`review-manual-bilibili` / `bilibili` / `manual`；target：`通用/未限定`。
- **职责与触发**：线程取证待核 · bilibili_union_tree；存在 thread-check 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对帖子类型、父子关系与实际窗口；不得假定离线合并。；`historical_only`；SHA-256 `3ff568568ec55e32fbc7a7d444336fc89cad8813c8b6ad5b41724f3d92b5c6f6`。

### `scripts/adapters/bilibili/research_social_content.py`

- **Category / scope / role**：`review-manual-bilibili` / `bilibili` / `manual`；target：`通用/未限定`。
- **职责与触发**：复合入口待核 · social_content；存在 multi-mode 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：按实际子模式拆分回执，不能把相邻对象的内容记在目标名下。；`historical_only`；SHA-256 `0215ccdc3540dcccc51d4213002c12c1ee226f3e4e1692137272fd10d175dde0`。

### `scripts/adapters/douyin/research_douyin_comments.py`

- **Category / scope / role**：`review-manual-douyin` / `douyin` / `manual`；target：`通用/未限定`。
- **职责与触发**：根评论 · douyin_comments；存在 roots 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`scripts/adapters/_browser_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对目标和根评 ID、去重数及可见范围。；`historical_only`；SHA-256 `65da724a11fdcb3a3744e7834ff203be5892ba5a4d59aaa642896a6333f26916`。

### `scripts/adapters/douyin/research_douyin_comments_pages.py`

- **Category / scope / role**：`review-manual-douyin` / `douyin` / `manual`；target：`通用/未限定`。
- **职责与触发**：分页或回复 · douyin_comments_pages；存在 replies 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对游标及父子关系；分页不等于获得子回复。；`historical_only`；SHA-256 `b7844b0b76130c2bb082a5ae54dca2f8632f54aa998ae404873d53715b659fc6`。

### `scripts/adapters/douyin/research_douyin_complete_reply_tree.py`

- **Category / scope / role**：`review-manual-douyin` / `douyin` / `manual`；target：`通用/未限定`。
- **职责与触发**：分页或回复 · douyin_complete_reply_tree；存在 replies 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对游标及父子关系；分页不等于获得子回复。；`historical_only`；SHA-256 `87567d717119ed2c2e7ef6f585bd7c7a261cd3b83d76b56d34e7e7256537ab48`。

### `scripts/adapters/douyin/research_douyin_detail.py`

- **Category / scope / role**：`review-manual-douyin` / `douyin` / `manual`；target：`通用/未限定`。
- **职责与触发**：详情元数据 · douyin_detail；存在 metadata 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只核对公开元数据和目标 ID，不能代表原文或媒体。；`historical_only`；SHA-256 `1869c39f5e176918f8c81875bc265a1e4058b993eb894e175ae7ab9b100a5c2f`。

### `scripts/adapters/douyin/research_douyin_video.py`

- **Category / scope / role**：`review-manual-douyin` / `douyin` / `manual`；target：`通用/未限定`。
- **职责与触发**：媒体线索 · douyin_video；存在 media-index 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`scripts/adapters/_browser_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只登记媒体线索；不得把封面、文字和元数据当视听核验。；`historical_only`；SHA-256 `80e16e5417331515d53dd340b0c749a7d822d3d535415ba4522c23aab729fd6f`。

### `scripts/adapters/douyin/research_douyin_video_media.py`

- **Category / scope / role**：`review-manual-douyin` / `douyin` / `manual`；target：`通用/未限定`。
- **职责与触发**：媒体线索 · douyin_video_media；存在 media-index 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只登记媒体线索；不得把封面、文字和元数据当视听核验。；`historical_only`；SHA-256 `4c2800184cec27681e64cd253108cfb122b5bd409e18898b549188f7435c8886`。

### `scripts/adapters/facebook/research_adlicio_comments.py`

- **Category / scope / role**：`review-manual-facebook` / `facebook` / `manual`；target：`通用/未限定`。
- **职责与触发**：第三方样本待核 · adlicio_comments；存在 third-party 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：第三方投影仅作线索，核对来源时间和目标，不用作完整原始样本。；`historical_only`；SHA-256 `2a844539051b34c34ab6946bd6d7c45b064a74a1a3e36d8e537a7cea5c474e7d`。

### `scripts/adapters/facebook/research_facebook_adlicio.py`

- **Category / scope / role**：`review-manual-facebook` / `facebook` / `manual`；target：`通用/未限定`。
- **职责与触发**：第三方样本待核 · facebook_adlicio；存在 third-party 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：第三方投影仅作线索，核对来源时间和目标，不用作完整原始样本。；`historical_only`；SHA-256 `3a2b75e1f1f53c21cdfbf9ff8b2f8afaf9487617538c0c44590e4e6203aa381e`。

### `scripts/adapters/facebook/research_facebook_cli.py`

- **Category / scope / role**：`review-manual-facebook` / `facebook` / `manual`；target：`通用/未限定`。
- **职责与触发**：复合入口待核 · facebook_cli；存在 multi-mode 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：按实际子模式拆分回执，不能把相邻对象的内容记在目标名下。；`historical_only`；SHA-256 `b6dec8735881964eef8bd3125b2626cff7ba67d9457b74e4cabf73d70cdbbef3`。

### `scripts/adapters/facebook/research_facebook_jina_comments.py`

- **Category / scope / role**：`review-manual-facebook` / `facebook` / `manual`；target：`通用/未限定`。
- **职责与触发**：评论候选 · facebook_jina_comments；存在 roots 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：仅作评论线索，逐条核验是否来自目标。；`historical_only`；SHA-256 `a769a5d13d36f51a0b2cdc9fb20ed8e64ceef1da68f4025ab94e3f8694a6d672`。

### `scripts/adapters/facebook/research_facebook_mobile_replies.py`

- **Category / scope / role**：`review-manual-facebook` / `facebook` / `manual`；target：`通用/未限定`。
- **职责与触发**：回复候选 · facebook_mobile_replies；存在 replies 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：已有根评且需要回复；核实父子关系与终止原因。；`historical_only`；SHA-256 `18434c3880a8f50ccd83da47ad505141378b8da490880f1a857ec0b3240bb4c1`。

### `scripts/adapters/facebook/research_facebook_permalink_comments.py`

- **Category / scope / role**：`review-manual-facebook` / `facebook` / `manual`；target：`通用/未限定`。
- **职责与触发**：根评论 · facebook_permalink_comments；存在 roots 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`scripts/adapters/_browser_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对目标和根评 ID、去重数及可见范围。；`historical_only`；SHA-256 `d5e0a1697e938d268db263982b7f0b3a376e9229d57e0684d31f7641dfbd154e`。

### `scripts/adapters/fliggy/research_fliggy_detail.py`

- **Category / scope / role**：`review-manual-fliggy` / `fliggy` / `manual`；target：`通用/未限定`。
- **职责与触发**：原始正文 · fliggy_detail；存在 body 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核实目标及实际正文；空白、登录或验证页不作证据。；`conflict_help_only`；SHA-256 `da69c4f91a422bc352eacfbf7aa3e5692d52323faec4de08766db2fa8893c281`。

### `scripts/adapters/fliggy/research_fliggy_jina_detail.py`

- **Category / scope / role**：`review-manual-fliggy` / `fliggy` / `manual`；target：`通用/未限定`。
- **职责与触发**：历史正文或投影 · fliggy_jina_detail；存在 archived-body 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：当前页与归档投影分层，说明时点与缺失。；`conflict_help_only`；SHA-256 `b11219c09ed6474c0092318c420d3013c0d725dd60aaf57ed2224f2c29616ca0`。

### `scripts/adapters/instagram/research_instagram_adlicio.py`

- **Category / scope / role**：`review-manual-instagram` / `instagram` / `manual`；target：`通用/未限定`。
- **职责与触发**：第三方样本待核 · instagram_adlicio；存在 third-party 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：第三方投影仅作线索，核对来源时间和目标，不用作完整原始样本。；`historical_only`；SHA-256 `1be938b3d53cf1fa91a1c6baa61567effc911b13c06cbbca7c6dc08a1bd64cae`。

### `scripts/adapters/instagram/research_instagram_anon_comments.py`

- **Category / scope / role**：`review-manual-instagram` / `instagram` / `manual`；target：`通用/未限定`。
- **职责与触发**：根评论 · instagram_anon_comments；存在 roots 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对目标和根评 ID、去重数及可见范围。；`historical_only`；SHA-256 `33bc86e2ac29910f7f5d539e4df4824c36c42e573b3b9a283db43140ab0b014d`。

### `scripts/adapters/instagram/research_instagram_http_comments.py`

- **Category / scope / role**：`review-manual-instagram` / `instagram` / `manual`；target：`通用/未限定`。
- **职责与触发**：根评论 · instagram_http_comments；存在 roots 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对目标和根评 ID、去重数及可见范围。；`historical_only`；SHA-256 `ad4ff3f369b40120139056bf4b15e4f6d02ca5db40ef5cf234016fd25c488bce`。

### `scripts/adapters/instagram/research_instagram_jina_comments.py`

- **Category / scope / role**：`review-manual-instagram` / `instagram` / `manual`；target：`通用/未限定`。
- **职责与触发**：评论候选 · instagram_jina_comments；存在 roots 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：仅作评论线索，逐条核验是否来自目标。；`historical_only`；SHA-256 `bf52d33d9ef9a266ddb4fbe226af6cf4f0cc12ae9fccddb93bc268b634b33934`。

### `scripts/adapters/instagram/research_instagram_loggedout_comments.py`

- **Category / scope / role**：`review-manual-instagram` / `instagram` / `manual`；target：`通用/未限定`。
- **职责与触发**：根评论 · instagram_loggedout_comments；存在 roots 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对目标和根评 ID、去重数及可见范围。；`historical_only`；SHA-256 `9d9cc232d8cd9095d25848556af27e5233d0fee65972a0d1db3db1416588a6dd`。

### `scripts/adapters/instagram/research_instagram_profile.py`

- **Category / scope / role**：`review-manual-instagram` / `instagram` / `manual`；target：`通用/未限定`。
- **职责与触发**：发现候选待核 · instagram_profile；存在 discovery 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`scripts/runtime/research_cloakbrowser.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：索引仅供发现，本身不能核实目标。；`historical_only`；SHA-256 `339e2db41b88b57fab310924c2efb2bf9bbb10003149aeaef38c10e07d1a406a`。

### `scripts/adapters/instagram/research_instagram_ssr_comments.py`

- **Category / scope / role**：`review-manual-instagram` / `instagram` / `manual`；target：`通用/未限定`。
- **职责与触发**：评论候选 · instagram_ssr_comments；存在 roots 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`scripts/adapters/_browser_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：仅作评论线索，逐条核验是否来自目标。；`historical_only`；SHA-256 `58865b512a15e78afcbd2deb2b6f9117b686029c46c85ab34cc545dbb862ce02`。

### `scripts/adapters/instagram/research_instagram_toolzer_union.py`

- **Category / scope / role**：`review-manual-instagram` / `instagram` / `manual`；target：`通用/未限定`。
- **职责与触发**：合并候选 · instagram_toolzer_union；存在 merge 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：多份同目标兼容数据，先查是否含外部副作用。；`historical_only`；SHA-256 `2bd7a132dccf7c46ad2eaedca34ac264607c4fb27cdbbf0cb58d4ee68fb3a7a3`。

### `scripts/adapters/instagram/research_instagram_video_media.py`

- **Category / scope / role**：`review-manual-instagram` / `instagram` / `manual`；target：`通用/未限定`。
- **职责与触发**：媒体线索 · instagram_video_media；存在 media-index 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只登记媒体线索；不得把封面、文字和元数据当视听核验。；`historical_only`；SHA-256 `0070d470277eef8a3bd9193aaf6371489bcfa50f27d756af56051905bb1ab6aa`。

### `scripts/adapters/kuaishou/research_kuaishou_h5_photo.py`

- **Category / scope / role**：`review-manual-kuaishou` / `kuaishou` / `manual`；target：`通用/未限定`。
- **职责与触发**：详情元数据 · kuaishou_h5_photo；存在 metadata 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只核对公开元数据和目标 ID，不能代表原文或媒体。；`historical_only`；SHA-256 `63212716b1314206ba7580cfc33df99761198c8a3abbf4b26e07ecdea2ee4581`。

### `scripts/adapters/kuaishou/research_kuaishou_tesla_tree.py`

- **Category / scope / role**：`review-manual-kuaishou` / `kuaishou` / `manual`；target：`通用/未限定`。
- **职责与触发**：分页或回复 · kuaishou_tesla_tree；存在 replies 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对游标及父子关系；分页不等于获得子回复。；`historical_only`；SHA-256 `a17bf85edd7cfc821ca11a61183f8053d5b1a10c1d898b607e443f26287e3efa`。

### `scripts/adapters/kuaishou/research_kuaishou_video_media.py`

- **Category / scope / role**：`review-manual-kuaishou` / `kuaishou` / `manual`；target：`通用/未限定`。
- **职责与触发**：媒体线索 · kuaishou_video_media；存在 media-index 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只登记媒体线索；不得把封面、文字和元数据当视听核验。；`historical_only`；SHA-256 `b17625b3e5c46a5f40f981ef88c91105fcbedcb91fa57a8b5b1be9842e81f6b0`。

### `scripts/adapters/mafengwo/research_mafengwo_weng.py`

- **Category / scope / role**：`review-manual-mafengwo` / `mafengwo` / `manual`；target：`通用/未限定`。
- **职责与触发**：历史正文或投影 · mafengwo_weng；存在 archived-body 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：当前页与归档投影分层，说明时点与缺失。；`conflict_help_only`；SHA-256 `292fcb4dda7f33e706a9c3684e189c3566ed0c325ab1192283176fbc1e5670f6`。

### `scripts/adapters/misc/research_feedgrab.py`

- **Category / scope / role**：`review-manual-misc` / `misc` / `manual`；target：`通用/未限定`。
- **职责与触发**：历史正文或投影 · feedgrab；存在 archived-body 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：当前页与归档投影分层，说明时点与缺失。；`historical_only`；SHA-256 `34e3d9d98abec70f4ce3c5a1b5c694984deee283e90f2daaf88f09765793757b`。

### `scripts/adapters/misc/research_generic_article.py`

- **Category / scope / role**：`review-manual-misc` / `misc` / `manual`；target：`通用/未限定`。
- **职责与触发**：原始正文 · generic_article；存在 body 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核实目标及实际正文；空白、登录或验证页不作证据。；`version_changed`；SHA-256 `ba382e02de4627e0269b3f136e87bf587c9308a358ec77a87f78669c47668d3e`。

### `scripts/adapters/misc/research_public_source_reader.py`

- **Category / scope / role**：`review-manual-misc` / `misc` / `manual`；target：`通用/未限定`。
- **职责与触发**：历史正文或投影 · public_source_reader；存在 archived-body 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：当前页与归档投影分层，说明时点与缺失。；`historical_only`；SHA-256 `bf9eddef86950d979c91f3d1bda42fe9918fd45a191ffcb48067721036f6a662`。

### `scripts/adapters/misc/research_shortlink_forensics.py`

- **Category / scope / role**：`review-manual-misc` / `misc` / `manual`；target：`通用/未限定`。
- **职责与触发**：仅线索或索引 · shortlink_forensics；存在 discovery 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只作候选链接；拒绝将摘要当正文。；`historical_only`；SHA-256 `ba195a13f4f1d125bf36985e388031b85ff3039f35d9fec674f1c671bd3fbb03`。

### `scripts/adapters/qq/research_qq_channel_comments.py`

- **Category / scope / role**：`review-manual-qq` / `qq` / `manual`；target：`通用/未限定`。
- **职责与触发**：根评论 · qq_channel_comments；存在 roots 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对目标和根评 ID、去重数及可见范围。；`conflict_help_only`；SHA-256 `d47173f454dae212ddc32369eb6735dad811d26857734960befa2ec4cc8d73d6`。

### `scripts/adapters/qq/research_qq_channel_replies.py`

- **Category / scope / role**：`review-manual-qq` / `qq` / `manual`；target：`通用/未限定`。
- **职责与触发**：分页或回复 · qq_channel_replies；存在 replies 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对游标及父子关系；分页不等于获得子回复。；`conflict_help_only`；SHA-256 `37ff05e3708d20cdd792741bb97c097b24956059bbe8d062a768c347b31c1a2f`。

### `scripts/adapters/reddit/research_adlicio_reddit_search.py`

- **Category / scope / role**：`review-manual-reddit` / `reddit` / `manual`；target：`通用/未限定`。
- **职责与触发**：发现候选 · adlicio_reddit_search；存在 discovery 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只作候选，核实可定位的原始地址，不将推荐流当搜索。；`historical_only`；SHA-256 `59aac11507b00af936a32f668883c6fafc3a92d94f40fd162146b17adf59a3e0`。

### `scripts/adapters/reddit/research_reddit_adlicio.py`

- **Category / scope / role**：`review-manual-reddit` / `reddit` / `manual`；target：`通用/未限定`。
- **职责与触发**：第三方样本待核 · reddit_adlicio；存在 third-party 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：第三方投影仅作线索，核对来源时间和目标，不用作完整原始样本。；`historical_only`；SHA-256 `eed80309f466f171cb22740b690dc72556dbc95dba9b8e7c1deb73e56679a9ff`。

### `scripts/adapters/reddit/research_reddit_read.py`

- **Category / scope / role**：`review-manual-reddit` / `reddit` / `manual`；target：`通用/未限定`。
- **职责与触发**：线程取证待核 · reddit_read；存在 thread-check 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`scripts/adapters/reddit/research_reddit_public.py；scripts/adapters/reddit/research_reddit_archive.py；scripts/adapters/web/research_web_public.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对帖子类型、父子关系与实际窗口；不得假定离线合并。；`historical_only`；SHA-256 `3ab64b660e3c0266cf2601bc1ccc5fd9a442cb539c2f148cb40adb69e38ae923`。

### `scripts/adapters/reddit/research_reddit_redlib.py`

- **Category / scope / role**：`review-manual-reddit` / `reddit` / `manual`；target：`通用/未限定`。
- **职责与触发**：第三方样本待核 · reddit_redlib；存在 third-party 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：第三方投影仅作线索，核对来源时间和目标，不用作完整原始样本。；`historical_only`；SHA-256 `4eece106c97ff26dd739ddb76b4c6b70281736c449db80e73d9d465f774a5661`。

### `scripts/adapters/reddit/research_reddit_redlib_jina.py`

- **Category / scope / role**：`review-manual-reddit` / `reddit` / `manual`；target：`通用/未限定`。
- **职责与触发**：第三方样本待核 · reddit_redlib_jina；存在 third-party 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：第三方投影仅作线索，核对来源时间和目标，不用作完整原始样本。；`historical_only`；SHA-256 `ee1ed87b6876a4ba89b6d578b456c79c2b7a2b9f68875195aa33a8b8967c06a4`。

### `scripts/adapters/reddit/research_reddit_video_media.py`

- **Category / scope / role**：`review-manual-reddit` / `reddit` / `manual`；target：`通用/未限定`。
- **职责与触发**：媒体线索 · reddit_video_media；存在 media-index 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只登记媒体线索；不得把封面、文字和元数据当视听核验。；`historical_only`；SHA-256 `0b025f168386013792dcb0ebc5ad451033df924d7bb15c59e42bb3564a2f171d`。

### `scripts/adapters/reddit/research_redlib_cursor.py`

- **Category / scope / role**：`review-manual-reddit` / `reddit` / `manual`；target：`通用/未限定`。
- **职责与触发**：回复候选 · redlib_cursor；存在 replies 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：已有根评且需要回复；核实父子关系与终止原因。；`historical_only`；SHA-256 `c826e6caecdf025b9a0e4d35006d59e8770d4b3060647af74cb44781022140ca`。

### `scripts/runtime/research_fetch_fallback.py`

- **Category / scope / role**：`review-manual-research-fetch-fallback-py` / `generic` / `manual`；target：`通用/未限定`。
- **职责与触发**：基础设施或专项 · fetch_fallback；需要 body 时核对运行时合同和依赖；仅供人工审阅。
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：仅核实本地依赖、版本和输出格式，不能证明目标可用。；`historical_only`；SHA-256 `1ab05e720ce7775f237891b483c2a680b8cb66c3a4b46a9d03a232b72640a268`。

### `scripts/runtime/research_fetch_shim.py`

- **Category / scope / role**：`review-manual-research-fetch-shim-py` / `generic` / `manual`；target：`通用/未限定`。
- **职责与触发**：基础设施或专项 · fetch_shim；需要 body 时核对运行时合同和依赖；仅供人工审阅。
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：仅核实本地依赖、版本和输出格式，不能证明目标可用。；`historical_only`；SHA-256 `8fdb42544a79103a4b57103ed2076ce8610d27ffaaca8fc74901130625648b32`。

### `scripts/runtime/research_platform_search.py`

- **Category / scope / role**：`review-manual-research-platform-search-py` / `generic` / `manual`；target：`通用/未限定`。
- **职责与触发**：发现候选 · platform_search；需要 discovery 时核对运行时合同和依赖；仅供人工审阅。
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只作候选，核实可定位的原始地址，不将推荐流当搜索。；`historical_only`；SHA-256 `3606ce75f9eed586c2dc5c1b26330b986590adc2b8e84d5863d6feb4f61189e5`。

### `scripts/runtime/research_public_reader.py`

- **Category / scope / role**：`review-manual-research-public-reader-py` / `generic` / `manual`；target：`通用/未限定`。
- **职责与触发**：基础设施或专项 · public_reader；需要 body 时核对运行时合同和依赖；仅供人工审阅。
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：仅核实本地依赖、版本和输出格式，不能证明目标可用。；`historical_only`；SHA-256 `87b38bd5c9aad563c8f9b7e5e823feb62529918896630e714cd8108245da933b`。

### `scripts/runtime/research_runtime.py`

- **Category / scope / role**：`review-manual-research-runtime-py` / `generic` / `manual`；target：`通用/未限定`。
- **职责与触发**：基础设施或专项 · runtime；需要 runtime-evaluation 时核对运行时合同和依赖；仅供人工审阅。
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：仅核实本地依赖、版本和输出格式，不能证明目标可用。；`historical_only`；SHA-256 `f549da3a5928884fa7500805d7d3fd1365c7392f1705f46af518068120a833b9`。

### `scripts/runtime/research_search_backends.py`

- **Category / scope / role**：`review-manual-research-search-backends-py` / `generic` / `manual`；target：`通用/未限定`。
- **职责与触发**：基础设施或专项 · search_backends；需要 discovery 时核对运行时合同和依赖；仅供人工审阅。
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：仅核实本地依赖、版本和输出格式，不能证明目标可用。；`historical_only`；SHA-256 `a4bbfc57de31abf245c6278fb60757c6a6222f0de74486e837c7a007efd08fae`。

### `scripts/runtime/research_social_search.py`

- **Category / scope / role**：`review-manual-research-social-search-py` / `generic` / `manual`；target：`通用/未限定`。
- **职责与触发**：发现候选 · social_search；需要 discovery 时核对运行时合同和依赖；仅供人工审阅。
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只作候选，核实可定位的原始地址，不将推荐流当搜索。；`historical_only`；SHA-256 `718e6cce96b7623402fc363c2c90ca0142127fe7eb7652a73e1c81e61c1839b0`。

### `scripts/runtime/research_upstream_cli.py`

- **Category / scope / role**：`review-manual-research-upstream-cli-py` / `generic` / `manual`；target：`通用/未限定`。
- **职责与触发**：基础设施或专项 · upstream_cli；需要 runtime-evaluation 时核对运行时合同和依赖；仅供人工审阅。
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`agent_wholly_reach/portable_runtime.py；agent_wholly_reach/native_packages.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：仅核实本地依赖、版本和输出格式，不能证明目标可用。；`historical_only`；SHA-256 `5ac98c0bc9fc621d2be50e44510d89e49d00a31b037002b1ae49d3bbb1792b9d`。

### `scripts/runtime/research_video_ytdlp.py`

- **Category / scope / role**：`review-manual-research-video-ytdlp-py` / `generic` / `manual`；target：`通用/未限定`。
- **职责与触发**：基础设施或专项 · video_ytdlp；需要 media-index 时核对运行时合同和依赖；仅供人工审阅。
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`agent_wholly_reach/portable_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：仅核实本地依赖、版本和输出格式，不能证明目标可用。；`historical_only`；SHA-256 `e5228a365cc7b76bd6a1c966f1ba7d249dfc864dfbd459bd0a6da740f3814c0f`。

### `scripts/adapters/tiktok/research_tiktok_adlicio.py`

- **Category / scope / role**：`review-manual-tiktok` / `tiktok` / `manual`；target：`通用/未限定`。
- **职责与触发**：第三方样本待核 · tiktok_adlicio；存在 third-party 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：第三方投影仅作线索，核对来源时间和目标，不用作完整原始样本。；`historical_only`；SHA-256 `3b76113825f1b001ae25ec92abbd112cf6a641c4908ae0c1af1f6e6b2840de63`。

### `scripts/adapters/tiktok/research_tiktok_cli.py`

- **Category / scope / role**：`review-manual-tiktok` / `tiktok` / `manual`；target：`通用/未限定`。
- **职责与触发**：复合入口待核 · tiktok_cli；存在 multi-mode 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：按实际子模式拆分回执，不能把相邻对象的内容记在目标名下。；`historical_only`；SHA-256 `015a48b7c9a08ae97992020313326a3c842a98c6a1f5806e3c39298d9cc24781`。

### `scripts/adapters/tiktok/research_tiktok_cli_meta.py`

- **Category / scope / role**：`review-manual-tiktok` / `tiktok` / `manual`；target：`通用/未限定`。
- **职责与触发**：详情元数据 · tiktok_cli_meta；存在 metadata 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只核对公开元数据和目标 ID，不能代表原文或媒体。；`historical_only`；SHA-256 `070e03acf51ba0755c4605004f083ccb18815b10d19a35069d0c385fe73cb6bb`。

### `scripts/adapters/tiktok/research_tiktok_comments.py`

- **Category / scope / role**：`review-manual-tiktok` / `tiktok` / `manual`；target：`通用/未限定`。
- **职责与触发**：根评论 · tiktok_comments；存在 roots 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对目标和根评 ID、去重数及可见范围。；`historical_only`；SHA-256 `3b3e8884dd79372a9dfd163d2529d05d670e95598b014df491da1789872a0186`。

### `scripts/adapters/tiktok/research_tiktok_direct_replies.py`

- **Category / scope / role**：`review-manual-tiktok` / `tiktok` / `manual`；target：`通用/未限定`。
- **职责与触发**：线程取证待核 · tiktok_direct_replies；存在 thread-check 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对帖子类型、父子关系与实际窗口；不得假定离线合并。；`historical_only`；SHA-256 `deb3a6286c0fe29888b00bf5c9f7a110d48ff9456c896b3c865fb97c46cb82d5`。

### `scripts/adapters/tumblr/research_tumblr_notes.py`

- **Category / scope / role**：`review-manual-tumblr` / `tumblr` / `manual`；target：`通用/未限定`。
- **职责与触发**：线程取证待核 · tumblr_notes；存在 thread-check 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`scripts/adapters/_browser_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对帖子类型、父子关系与实际窗口；不得假定离线合并。；`historical_only`；SHA-256 `38ca6f887a363e36b382855be654f4a7a3e04c9709de2775da12fdd152548a70`。

### `scripts/adapters/tumblr/research_tumblr_post_media.py`

- **Category / scope / role**：`review-manual-tumblr` / `tumblr` / `manual`；target：`通用/未限定`。
- **职责与触发**：媒体线索 · tumblr_post_media；存在 media-index 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只登记媒体线索；不得把封面、文字和元数据当视听核验。；`historical_only`；SHA-256 `fc004fccc67c2e9dd3ee17ecb838fc703499b93859f573827a6160a9432875a0`。

### `scripts/adapters/wechat/research_wechat_channels.py`

- **Category / scope / role**：`review-manual-wechat` / `wechat` / `manual`；target：`通用/未限定`。
- **职责与触发**：媒体线索 · wechat_channels；存在 media-index 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只登记媒体线索；不得把封面、文字和元数据当视听核验。；`historical_only`；SHA-256 `ba0fb9982d4fb8ad9d434565e4aea624c3fb519e7f0c7e59699548bc124e5bb0`。

### `scripts/adapters/wechat/research_wechat_channels_video_media.py`

- **Category / scope / role**：`review-manual-wechat` / `wechat` / `manual`；target：`通用/未限定`。
- **职责与触发**：媒体线索 · wechat_channels_video_media；存在 media-index 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只登记媒体线索；不得把封面、文字和元数据当视听核验。；`historical_only`；SHA-256 `3219cf4bf616ede043ce4d0d016e632e97730d181f25991826274e81afdc95db`。

### `scripts/adapters/wechat/research_wechat_search.py`

- **Category / scope / role**：`review-manual-wechat` / `wechat` / `manual`；target：`通用/未限定`。
- **职责与触发**：发现候选 · wechat_search；存在 discovery 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只作候选，核实可定位的原始地址，不将推荐流当搜索。；`historical_only`；SHA-256 `838845c661ecd7eaa544370feaa1f57f081756836915c05ed4fd0b4965b6052d`。

### `scripts/adapters/weibo/research_weibo_jina_hotflow.py`

- **Category / scope / role**：`review-manual-weibo` / `weibo` / `manual`；target：`通用/未限定`。
- **职责与触发**：第三方样本待核 · weibo_jina_hotflow；存在 third-party 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：第三方投影仅作线索，核对来源时间和目标，不用作完整原始样本。；`historical_only`；SHA-256 `cb3725f4d18791754a99aefc957efd57b9c7917cb27206067e75e615084194e7`。

### `scripts/adapters/weibo/research_weibo_pc_search.py`

- **Category / scope / role**：`review-manual-weibo` / `weibo` / `manual`；target：`通用/未限定`。
- **职责与触发**：公开列表待核 · weibo_pc_search；存在 list 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对列表对象和窗口，禁止外推全量。；`historical_only`；SHA-256 `0ece326e0a0651032df9c33fd3a1fb71e9ab3dd3da0e8740c580231337cad413`。

### `scripts/adapters/weibo/research_weibo_video_media.py`

- **Category / scope / role**：`review-manual-weibo` / `weibo` / `manual`；target：`通用/未限定`。
- **职责与触发**：媒体线索 · weibo_video_media；存在 media-index 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只登记媒体线索；不得把封面、文字和元数据当视听核验。；`conflict_help_only`；SHA-256 `4ac3b882dfabc84cf084115e57737d3a843841fe34bb1980d5c2004ad7157de3`。

### `scripts/adapters/x/research_anon_tweet.py`

- **Category / scope / role**：`review-manual-x` / `x` / `manual`；target：`通用/未限定`。
- **职责与触发**：复合入口待核 · anon_tweet；存在 multi-mode 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：按实际子模式拆分回执，不能把相邻对象的内容记在目标名下。；`historical_only`；SHA-256 `9a58767753b7d925beeeeb318bebd0179ed49d35cefb22af9177f48e25f7ea50`。

### `scripts/adapters/x/research_nitter_public.py`

- **Category / scope / role**：`review-manual-x` / `x` / `manual`；target：`通用/未限定`。
- **职责与触发**：复合入口待核 · nitter_public；存在 multi-mode 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：按实际子模式拆分回执，不能把相邻对象的内容记在目标名下。；`historical_only`；SHA-256 `b591699836f560fed9eafce8b58fb1fa13842d5c8b52c0ba32ea6a3d96e095b9`。

### `scripts/adapters/x/research_nitter_search_rss_1180.py`

- **Category / scope / role**：`review-manual-x` / `x` / `manual`；target：`通用/未限定`。
- **职责与触发**：仅线索或索引 · nitter_search_rss_1180；存在 discovery 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只作候选链接；拒绝将摘要当正文。；`historical_only`；SHA-256 `d60ad60a079429195952cc9f1e511726c21c1e6c4cbba490839fddd061a76919`。

### `scripts/adapters/x/research_x_adlicio_profile.py`

- **Category / scope / role**：`review-manual-x` / `x` / `manual`；target：`通用/未限定`。
- **职责与触发**：发现候选待核 · x_adlicio_profile；存在 discovery 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：索引仅供发现，本身不能核实目标。；`historical_only`；SHA-256 `45b5243ba87064e3c3df15059c46f65f6b8868efb15041ea312006bdb8bc9947`。

### `scripts/adapters/x/research_x_cli.py`

- **Category / scope / role**：`review-manual-x` / `x` / `manual`；target：`通用/未限定`。
- **职责与触发**：复合入口待核 · x_cli；存在 multi-mode 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：按实际子模式拆分回执，不能把相邻对象的内容记在目标名下。；`historical_only`；SHA-256 `9875992dad3046b1f9637bad7feb3d418175edc0f7f532d603cd78ee0cc881b4`。

### `scripts/adapters/x/research_x_public.py`

- **Category / scope / role**：`review-manual-x` / `x` / `manual`；target：`通用/未限定`。
- **职责与触发**：复合入口待核 · x_public；存在 multi-mode 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：按实际子模式拆分回执，不能把相邻对象的内容记在目标名下。；`historical_only`；SHA-256 `b564ead9685cd9a496178a4fd4757168cb3202d16b15c947d1b450f50a86691d`。

### `scripts/adapters/x/research_x_twitterviewer.py`

- **Category / scope / role**：`review-manual-x` / `x` / `manual`；target：`通用/未限定`。
- **职责与触发**：复合入口待核 · x_twitterviewer；存在 multi-mode 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：按实际子模式拆分回执，不能把相邻对象的内容记在目标名下。；`historical_only`；SHA-256 `9b14f6774c9c809a39e0fbc42506ade910c061b0ec33aa1271063a350d86839e`。

### `scripts/adapters/x/research_x_video_media.py`

- **Category / scope / role**：`review-manual-x` / `x` / `manual`；target：`通用/未限定`。
- **职责与触发**：媒体线索 · x_video_media；存在 media-index 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只登记媒体线索；不得把封面、文字和元数据当视听核验。；`historical_only`；SHA-256 `9a6ae085fbc1b08663b6c91ff64ac64991adf538b1510a6f4c1eb01f61e2da3a`。

### `scripts/adapters/x/research_x_xcrap.py`

- **Category / scope / role**：`review-manual-x` / `x` / `manual`；target：`通用/未限定`。
- **职责与触发**：复合入口待核 · x_xcrap；存在 multi-mode 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：按实际子模式拆分回执，不能把相邻对象的内容记在目标名下。；`historical_only`；SHA-256 `3af64150992a9d01321d204f96bdad98b95b348cadfd0eeaf29dbc03122cc507`。

### `scripts/adapters/xhs/research_xhs_note_media.py`

- **Category / scope / role**：`review-manual-xhs` / `xhs` / `manual`；target：`通用/未限定`。
- **职责与触发**：媒体线索 · xhs_note_media；存在 media-index 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只登记媒体线索；不得把封面、文字和元数据当视听核验。；`historical_only`；SHA-256 `fb8d69356954d53bb5e0175069e777fdd913675a03567e1a26936f026b38b375`。

### `scripts/adapters/xhs/research_xhs_notes.py`

- **Category / scope / role**：`review-manual-xhs` / `xhs` / `manual`；target：`通用/未限定`。
- **职责与触发**：仅线索或索引 · xhs_notes；存在 discovery 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`scripts/adapters/_browser_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只作候选链接；拒绝将摘要当正文。；`historical_only`；SHA-256 `20aae546b278574e19a20ea21157118a41f250b8c9c75e71346aa94c1be01e2b`。

### `scripts/adapters/xhs/research_xhs_public.py`

- **Category / scope / role**：`review-manual-xhs` / `xhs` / `manual`；target：`通用/未限定`。
- **职责与触发**：复合入口待核 · xhs_public；存在 multi-mode 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`scripts/adapters/_browser_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：按实际子模式拆分回执，不能把相邻对象的内容记在目标名下。；`version_changed`；SHA-256 `51bbeca3c0baa1740eb82ff800874a92c0cc90b8317b335ccaeac5ec4f3ff7c3`。

### `scripts/adapters/xhs/research_xhs_ssr_note.py`

- **Category / scope / role**：`review-manual-xhs` / `xhs` / `manual`；target：`通用/未限定`。
- **职责与触发**：原始正文 · xhs_ssr_note；存在 body 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核实目标及实际正文；空白、登录或验证页不作证据。；`historical_only`；SHA-256 `20e50d05ecc3975a05b32e167eec5edf07bcf4f657b41a7dac3e65293929ddef`。

### `scripts/adapters/xianyu/research_xianyu_item_mtop.py`

- **Category / scope / role**：`review-manual-xianyu` / `xianyu` / `manual`；target：`通用/未限定`。
- **职责与触发**：原始正文 · xianyu_item_mtop；存在 body 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核实目标及实际正文；空白、登录或验证页不作证据。；`historical_only`；SHA-256 `c16f3949a0ff3afd5257a9e3e27169b6320eac4c832d691cbfc820ad16e3f891`。

### `scripts/adapters/xianyu/research_xianyu_mcp.py`

- **Category / scope / role**：`review-manual-xianyu` / `xianyu` / `manual`；target：`通用/未限定`。
- **职责与触发**：复合入口待核 · xianyu_mcp；存在 multi-mode 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`scripts/adapters/_browser_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：按实际子模式拆分回执，不能把相邻对象的内容记在目标名下。；`version_changed`；SHA-256 `294be871a8b358d5b574fcd629d7eb3d7a92c520d6d0412f4631608dd4a25bc8`。

### `scripts/adapters/xianyu/research_xianyu_recommend.py`

- **Category / scope / role**：`review-manual-xianyu` / `xianyu` / `manual`；target：`通用/未限定`。
- **职责与触发**：仅线索或索引 · xianyu_recommend；存在 discovery 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`scripts/adapters/_browser_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只作候选链接；拒绝将摘要当正文。；`historical_only`；SHA-256 `40d81cccb7c7ae0b5e894ff254af13c6b67f17ec5b5316ec80cafcca520b2768`。

### `scripts/adapters/youtube/research_youtube_invidious_direct_tree.py`

- **Category / scope / role**：`review-manual-youtube` / `youtube` / `manual`；target：`通用/未限定`。
- **职责与触发**：第三方样本待核 · youtube_invidious_direct_tree；存在 third-party 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：第三方投影仅作线索，核对来源时间和目标，不用作完整原始样本。；`historical_only`；SHA-256 `9669ccd89f015178be3c779d67ef271b31fd6dd273cc51173b40c41ebcea86bd`。

### `scripts/adapters/youtube/research_youtube_invidious_tree.py`

- **Category / scope / role**：`review-manual-youtube` / `youtube` / `manual`；target：`通用/未限定`。
- **职责与触发**：第三方样本待核 · youtube_invidious_tree；存在 third-party 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：第三方投影仅作线索，核对来源时间和目标，不用作完整原始样本。；`historical_only`；SHA-256 `a83600507ca7f1415b7dd578e957d62e77febc23c125c6c230ede9105194eb18`。

### `scripts/adapters/youtube/research_youtube_piped_tree.py`

- **Category / scope / role**：`review-manual-youtube` / `youtube` / `manual`；target：`通用/未限定`。
- **职责与触发**：第三方样本待核 · youtube_piped_tree；存在 third-party 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：第三方投影仅作线索，核对来源时间和目标，不用作完整原始样本。；`historical_only`；SHA-256 `2afa9e6795f219782ceb7bb4d583dfa2cd75f90cdcf8d899dc042c82fd8ec61e`。

### `scripts/adapters/zhihu/research_zhihu_question_answer_corpus.py`

- **Category / scope / role**：`review-manual-zhihu` / `zhihu` / `manual`；target：`通用/未限定`。
- **职责与触发**：原始正文 · zhihu_question_answer_corpus；存在 body 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核实目标及实际正文；空白、登录或验证页不作证据。；`conflict_help_only`；SHA-256 `b29f641ad174e13dfc7bbe92790a4c7a5466185364ecb1da82f2395ce66e0129`。

### `scripts/adapters/zhihu/research_zhihu_salt_market.py`

- **Category / scope / role**：`review-manual-zhihu` / `zhihu` / `manual`；target：`通用/未限定`。
- **职责与触发**：仅线索或索引 · zhihu_salt_market；存在 discovery 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只作候选链接；拒绝将摘要当正文。；`historical_only`；SHA-256 `b4f8b4003884bbd278228196445c5aaeb759142b88086647ba4861170194df39`。

### `scripts/adapters/zhihu/research_zhihu_tardis.py`

- **Category / scope / role**：`review-manual-zhihu` / `zhihu` / `manual`；target：`通用/未限定`。
- **职责与触发**：历史正文或投影 · zhihu_tardis；存在 archived-body 缺口时仅供核对审计卡；不直接派单
- **Needs / input modes**：`无独立业务 need`；inspect-card[contract-review]
- **Outputs**：review-note manual-review.v1 @ card path and reviewed contract
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Keep as documentation lead until required facts are supplied.；boundary: Record the known boundary; do not schedule a network action.；runtime: Record runtime unavailability; keep the capability unverified.；empty: Retain the gap; a missing observation is not an empty result.；partial: Report the bounded window and do not claim completeness.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：当前页与归档投影分层，说明时点与缺失。；`historical_only`；SHA-256 `cc8b3d7e27edbe2e1f6618c8cbeaf27cb9ceedd47f4ea240c4b46d4bc9d68094`。

## review（87）

### `scripts/adapters/amap/research_amap_review_gate.py`

- **Category / scope / role**：`review-boundary-amap` / `amap` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · amap_review_gate；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `3f5e78ce4c5b49e024041bf642728da1532ec5f0a27000d4cf0a9abda5548e2d`。

### `scripts/adapters/amap/research_amap_search_browser.py`

- **Category / scope / role**：`review-boundary-amap` / `amap` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · amap_search_browser；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `960e11899361a16a72736a739aeb9109730414e466ff0e9d03404c6ea156a0cd`。

### `scripts/access/authorized_recipes.py`

- **Category / scope / role**：`review-boundary-authorized-recipes-py` / `access` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · authorized_recipes；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `15f9ddf43c10f3ed68eb29985edde7bfeddb1e4c54af42cb2edb4390ccdf4e51`。

### `scripts/adapters/bilibili/research_bilibili_article_wbi_tree.py`

- **Category / scope / role**：`review-boundary-bilibili` / `bilibili` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · bilibili_article_wbi_tree；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `6b116d408e325db43eb7387cf47e3049f99a84063044b29fd199abb840acac71`。

### `scripts/adapters/bilibili/research_bilibili_danmaku_browser.py`

- **Category / scope / role**：`review-boundary-bilibili` / `bilibili` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · bilibili_danmaku_browser；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`conflict_help_only`；SHA-256 `f1241f8ef930f09378cef6458281b06c2bd8a2132078de8e86357a6882cf9114`。

### `scripts/adapters/bilibili/research_bilibili_danmaku_wbi_app.py`

- **Category / scope / role**：`review-boundary-bilibili` / `bilibili` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · bilibili_danmaku_wbi_app；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `ddfe0254433d428795ae593dbd90cf85759732be1cd1a8a640664e5770d4360e`。

### `scripts/adapters/bilibili/research_bilibili_dynamic_browser.py`

- **Category / scope / role**：`review-boundary-bilibili` / `bilibili` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · bilibili_dynamic_browser；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`conflict_help_only`；SHA-256 `c5acc1d792c7aa1f0c5703e9ee560b6970b338b4d6f5dff0f350c7c60e3ec413`。

### `scripts/adapters/bilibili/research_bilibili_dynamic_browser_comments.py`

- **Category / scope / role**：`review-boundary-bilibili` / `bilibili` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · bilibili_dynamic_browser_comments；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`conflict_help_only`；SHA-256 `e77d1bbc5aeb5da91a9016d6020e0f025e11a2e4b7e3c7c5d8019d11c31f776e`。

### `scripts/adapters/bilibili/research_bilibili_dynamic_guest_limit.py`

- **Category / scope / role**：`review-boundary-bilibili` / `bilibili` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · bilibili_dynamic_guest_limit；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`conflict_help_only`；SHA-256 `6f1fc3237d604d498cf9f738241d10c775fd16327c4b855a824674431a9b6e79`。

### `scripts/adapters/bilibili/research_bilibili_dynamic_route_probe.py`

- **Category / scope / role**：`review-boundary-bilibili` / `bilibili` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · bilibili_dynamic_route_probe；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`conflict_help_only`；SHA-256 `5167c839fba2c84a3a822a592b73f2ba08277ff13fc3e8cf41e98bdf6d53f46e`。

### `scripts/adapters/bilibili/research_bilibili_guest_limit_routes.py`

- **Category / scope / role**：`review-boundary-bilibili` / `bilibili` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · bilibili_guest_limit_routes；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`conflict_help_only`；SHA-256 `cc3134f83f1c3340e937b63ec234f2a884c7cdd3bf00475b510832384cc2ba75`。

### `scripts/adapters/bilibili/research_bilibili_wbi_comments.py`

- **Category / scope / role**：`review-boundary-bilibili` / `bilibili` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · bilibili_wbi_comments；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `9ac56861fac0ad18eae532e310d11cfe1ead3457a7ea4c4e2b5ac8f5c3850e5b`。

### `scripts/adapters/bilibili/research_bilibili_wbi_search.py`

- **Category / scope / role**：`review-boundary-bilibili` / `bilibili` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · bilibili_wbi_search；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `67f7f5c322052c84a601edf29add5f8be3b20e4461cb8c68cc1c9ffac1333e32`。

### `scripts/adapters/bilibili/research_bilibili_wbi_typed_comments.py`

- **Category / scope / role**：`review-boundary-bilibili` / `bilibili` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · bilibili_wbi_typed_comments；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `2d6c309662d7320900c52ccbf128fd19072d4b0ec0a589ab055229a8443d8510`。

### `scripts/adapters/bilibili/research_bilibili_wbi_union.py`

- **Category / scope / role**：`review-boundary-bilibili` / `bilibili` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · bilibili_wbi_union；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `b3be18c730a93002d26c7471e861dda17f9d57d8c67f223c3993ffe434c68a08`。

### `scripts/adapters/ctrip/research_ctrip_ask_browser.py`

- **Category / scope / role**：`review-boundary-ctrip` / `ctrip` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · ctrip_ask_browser；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `806eab96c90c0045141adc359c80f68c79b75dc8074d5c897925e12c6e97e6ba`。

### `scripts/adapters/douyin/research_douyin_abogus.py`

- **Category / scope / role**：`review-boundary-douyin` / `douyin` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · douyin_abogus；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `0f932cda6347222b98016576fa21c2e397ca99ee4a7d5ec4d9c0b9c43ec65ad3`。

### `scripts/adapters/douyin/research_douyin_browser_api.py`

- **Category / scope / role**：`review-boundary-douyin` / `douyin` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · douyin_browser_api；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`scripts/adapters/_browser_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `833e61a1097e4e09fd88e17be9bb74a95031e6156f9cbe5da783b0e00b908a13`。

### `scripts/adapters/douyin/research_douyin_child_replies_sfkj.py`

- **Category / scope / role**：`review-boundary-douyin` / `douyin` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · douyin_child_replies_sfkj；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `1714a0a7e2557d5e41fad1520cd0cf9bee23e533d5cf3e2451dd4fdcad62a2a2`。

### `scripts/adapters/douyin/research_douyin_native_scroll.py`

- **Category / scope / role**：`review-boundary-douyin` / `douyin` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · douyin_native_scroll；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `df574bd324f198b0d2421889c9e6746ac4ceeaa593ea00bff4e5c61a1ce3e152`。

### `scripts/adapters/douyin/research_douyin_reply_gate.py`

- **Category / scope / role**：`review-boundary-douyin` / `douyin` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · douyin_reply_gate；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `855ae87b3aabe7a16c80e008b2bf76961f10a478852c0bd28b89d2096dfcbd2f`。

### `scripts/adapters/douyin/research_douyin_reply_tree_sfkj.py`

- **Category / scope / role**：`review-boundary-douyin` / `douyin` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · douyin_reply_tree_sfkj；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `38bddb6d8c4a38692c446e4e6515c0965a5071eee71742ef0a850e31721a7ac3`。

### `scripts/adapters/instagram/research_instagram_current_docids.py`

- **Category / scope / role**：`review-boundary-instagram` / `instagram` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · instagram_current_docids；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `3f5db6341088ae533f5d6cba656f7249d38ee60607fea88e5e9a1a74d42034a1`。

### `scripts/adapters/instagram/research_instagram_igwatcher_replies.py`

- **Category / scope / role**：`review-boundary-instagram` / `instagram` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · instagram_igwatcher_replies；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `a4a94545dfdf3943e7bde8ac1cc44e6643f271b8dbd5787ae7d86e8a430306d8`。

### `scripts/adapters/instagram/research_instagram_public_graphql.py`

- **Category / scope / role**：`review-boundary-instagram` / `instagram` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · instagram_public_graphql；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `6da9ec94b5ef99609d87c509f9311da210cbb8db2a32d03a472cc88a5e5fa5be`。

### `scripts/adapters/instagram/research_instagram_public_posts.py`

- **Category / scope / role**：`review-boundary-instagram` / `instagram` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · instagram_public_posts；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `dcadf486d9045163cbe6e5d9bb43813b67fc8e71e53ff58fcdb890baedc55a8d`。

### `scripts/adapters/instagram/research_instagram_session_replies.py`

- **Category / scope / role**：`review-boundary-instagram` / `instagram` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · instagram_session_replies；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `a925d980c9e6be8e48b6a2b4b185f3c7806acd9d8013a4f211a0cb86861410ac`。

### `scripts/adapters/jd/research_jd_comment_gate.py`

- **Category / scope / role**：`review-boundary-jd` / `jd` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · jd_comment_gate；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `bd91794eb8e041de8dfb3c69764ba2b88e15da72417ae21a8ddd0e45a61f7d70`。

### `scripts/adapters/kuaishou/research_kuaishou_amagi_comments.py`

- **Category / scope / role**：`review-boundary-kuaishou` / `kuaishou` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · kuaishou_amagi_comments；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`scripts/adapters/_browser_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `ac832a473d32e5eda7708b7ad75275fa8e8f5555f8d81a63859dda0ce3dff9b7`。

### `scripts/adapters/kuaishou/research_kuaishou_dom_comments.py`

- **Category / scope / role**：`review-boundary-kuaishou` / `kuaishou` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · kuaishou_dom_comments；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `20275eefa159194a05a6c3a6ad4b6c5eefbca7ccf2070d248b27077b9edb1257`。

### `scripts/adapters/kuaishou/research_kuaishou_sub_gate.py`

- **Category / scope / role**：`review-boundary-kuaishou` / `kuaishou` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · kuaishou_sub_gate；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `df50fc4ae01b352feb53a0415f0233a4a6271f8e7651d0678ad1531ec4a51757`。

### `scripts/adapters/misc/egress_manager.py`

- **Category / scope / role**：`review-boundary-misc` / `misc` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · egress_manager；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `4ad1ae41ec348dd34e72042ab30b834412fb122d574429014d1551db103c302d`。

### `scripts/adapters/misc/research_domain_recon.py`

- **Category / scope / role**：`review-boundary-misc` / `misc` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · domain_recon；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `1515fcce4c4defb36b8049213a8ebfaaa22f16b0a473979416fda58e9d79ce96`。

### `scripts/adapters/misc/research_gravatar.py`

- **Category / scope / role**：`review-boundary-misc` / `misc` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · gravatar；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `e64a5ecd36be6f3a41a565c06d28e19e602a2b08a485db4e5e5b1d34fd8b0d53`。

### `scripts/adapters/misc/research_holehe.py`

- **Category / scope / role**：`review-boundary-misc` / `misc` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · holehe；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `151734a8b112aa06778a9f04b3d3d60917edf97aa07eba95a7953c136db26fa3`。

### `scripts/adapters/misc/research_maigret.py`

- **Category / scope / role**：`review-boundary-misc` / `misc` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · maigret；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `1bea18f48458b9caef85fb0e76d804179ac85b605da74f22bb73bdc413a3d26a`。

### `scripts/adapters/misc/research_nodriver.py`

- **Category / scope / role**：`review-boundary-misc` / `misc` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · nodriver；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `c79060b9b43420787aae36f6cd67274003d3430bd104120e6ffbf2eb6c16907f`。

### `scripts/adapters/misc/research_openosint.py`

- **Category / scope / role**：`review-boundary-misc` / `misc` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · openosint；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `59e05d1f3458c85eb4c7e171e516694ccd3825c626c694dab92b67747d59f5c6`。

### `scripts/adapters/misc/research_qwen_web_guest.py`

- **Category / scope / role**：`review-boundary-misc` / `misc` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · qwen_web_guest；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `758a7c5b8310cb7a5389719f61ddc00f29a2e51e533d3497757667f706e55eec`。

### `scripts/adapters/misc/research_sherlock.py`

- **Category / scope / role**：`review-boundary-misc` / `misc` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · sherlock；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `ad07fe41e0135cbafb7e967f3e7b26e0e3bf18380aace47e1187407312108392`。

### `scripts/adapters/misc/research_wmn.py`

- **Category / scope / role**：`review-boundary-misc` / `misc` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · wmn；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `e23ca49b4fc0acc3de7d49eca1f32158dd2f52cc1dafa6bca720dccbabf2d79e`。

### `scripts/access/research_access_doctor.py`

- **Category / scope / role**：`review-boundary-research-access-doctor-py` / `access` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · access_doctor；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `8b8c13a95dc93269a5408e8d88bacbdacd825f5def398d0886d4217a69117a8a`。

### `scripts/access/research_agent_reach.py`

- **Category / scope / role**：`review-boundary-research-agent-reach-py` / `access` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · agent_reach；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `a0c4dcb320de9d337b2185fdb62e9c4e7dd3daba890cad5b23034ac48cc4ce73`。

### `scripts/access/research_agent_reach_setup.py`

- **Category / scope / role**：`review-boundary-research-agent-reach-setup-py` / `access` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · agent_reach_setup；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `32d0ec7284bbb401d2c0c32266bf1321723689add93c7547fe8ef3030c2caa7f`。

### `scripts/access/research_authorized_browser.py`

- **Category / scope / role**：`review-boundary-research-authorized-browser-py` / `access` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · authorized_browser；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `a2c379c86b21f5f70bad19deda663f28090bab78b65ac4e1a050bfa9b5f86496`。

### `scripts/runtime/research_browser_render.py`

- **Category / scope / role**：`review-boundary-research-browser-render-py` / `runtime` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · browser_render；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `d6962186a4a2901107b22915f3f8773d9da1b7b2acd55a641f2f435e70adbc0b`。

### `scripts/runtime/research_cloakbrowser.py`

- **Category / scope / role**：`review-boundary-research-cloakbrowser-py` / `runtime` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · cloakbrowser；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `8e9218f16170fc10ff29737a3ae7892193da4cb6adda6ccbbea08b480f563c67`。

### `scripts/runtime/research_curl_impersonate.py`

- **Category / scope / role**：`review-boundary-research-curl-impersonate-py` / `runtime` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · curl_impersonate；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `cdbcc70b104718ec87f8f1022bef4d9dce48d8e4d9b43e28171d37eefdca3450`。

### `scripts/access/research_dataxapi_free_export.py`

- **Category / scope / role**：`review-boundary-research-dataxapi-free-export-py` / `access` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · dataxapi_free_export；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `ea2ff18b3fe9fe92171531b081ccd6324d9d3c2219296e9a8f862d4bd1ede409`。

### `scripts/runtime/research_egress_boundary.py`

- **Category / scope / role**：`review-boundary-research-egress-boundary-py` / `runtime` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · egress_boundary；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `500f6b5f8301f09f51a255b2adf65d465d19f509f6645e8744d29e9e790a3fe3`。

### `scripts/runtime/research_egress_probe.py`

- **Category / scope / role**：`review-boundary-research-egress-probe-py` / `runtime` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · egress_probe；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `e4748651b6550d41b6974f4d6c055c2c06e63a4fcae2d2e2283ac63e08cbad1f`。

### `scripts/runtime/research_egress.py`

- **Category / scope / role**：`review-boundary-research-egress-py` / `runtime` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · egress；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `ddd7b272f829b95f3b29ffcf9c3f0dea029b227bd9955d9f5078ba3ebf9c2dbb`。

### `scripts/tools/research_gate.py`

- **Category / scope / role**：`review-boundary-research-gate-py` / `tools` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · gate；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`not_tested`；SHA-256 `7507c7eb02d1fde46a5e002c8fb9940ea43339877e96ffeeb4f8643ba0c4d491`。

### `scripts/tools/research_gateway.py`

- **Category / scope / role**：`review-boundary-research-gateway-py` / `tools` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · gateway；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`not_tested`；SHA-256 `66fe84b9c464f30d898525878ce41c14ea3e326da050ae78bed6c2a48c1882bd`。

### `scripts/runtime/research_logged_browser.py`

- **Category / scope / role**：`review-boundary-research-logged-browser-py` / `runtime` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · logged_browser；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `039970ed46be89c83eb90ac109752976bd3db3d58f7af75ca567484f5481d5de`。

### `scripts/runtime/research_public_browser.py`

- **Category / scope / role**：`review-boundary-research-public-browser-py` / `runtime` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · public_browser；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `a7138378bf3f58091512ad380c1e17aaa8db6ebb7703f9a13ac474f8c57208ce`。

### `scripts/runtime/research_public_egress_route.py`

- **Category / scope / role**：`review-boundary-research-public-egress-route-py` / `runtime` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · public_egress_route；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `7011fc492e6d21a39786209256770ae6dd7acac0e8039d22a02320da9b6dd15d`。

### `scripts/runtime/research_rea_proxy_capture.py`

- **Category / scope / role**：`review-boundary-research-rea-proxy-capture-py` / `runtime` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · rea_proxy_capture；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `d6c43ec24971fa4e6d9e985e27044dceb1ab6a87f3b0c19b12d3657390d349ec`。

### `scripts/runtime/research_scrapling_gate.py`

- **Category / scope / role**：`review-boundary-research-scrapling-gate-py` / `runtime` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · scrapling_gate；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `d3277ed42fa23f05324780c5aff5d189915c270b9ee9c4317cccc99141e1e9f3`。

### `scripts/runtime/research_scrapling.py`

- **Category / scope / role**：`review-boundary-research-scrapling-py` / `runtime` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · scrapling；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `676b4a8e5d4b72a9e8a5addfef7880fe67eca089a1859c5b0d01c3e5232b6786`。

### `scripts/runtime/research_scraptool.py`

- **Category / scope / role**：`review-boundary-research-scraptool-py` / `runtime` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · scraptool；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `674242780aaee9c6f69347dc505c265efe2ffd9b84301632dd79607ebc55109c`。

### `scripts/access/research_socialfetch.py`

- **Category / scope / role**：`review-boundary-research-socialfetch-py` / `access` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · socialfetch；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `f845d25d9ab61c6261b4ad3b3f1f4018d9c3cb23953c83f1da74ec5eb9d3765f`。

### `scripts/access/research_unrestricted.py`

- **Category / scope / role**：`review-boundary-research-unrestricted-py` / `access` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · unrestricted；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `3952c5e6922c2e83d81ede8281d044b703caf967d587af63e2410660b580eb6c`。

### `scripts/access/research_wechat_channels_dataxapi_free.py`

- **Category / scope / role**：`review-boundary-research-wechat-channels-dataxapi-free-py` / `access` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · wechat_channels_dataxapi_free；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `0667cdcea204db9703d2d379a91c1c9bea1f10852739466b8ad7481df82fafd0`。

### `scripts/research_qwen_native_writer.mjs`

- **Category / scope / role**：`review-boundary-scripts` / `root` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · qwen_native_writer；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `0251e71588dc16a1fa35fda3c8a431f0df979a7ca701c1e894aab575a166da66`。

### `scripts/research_qwen_web_guest.mjs`

- **Category / scope / role**：`review-boundary-scripts` / `root` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · qwen_web_guest；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `2ea790441ac16a394bc41b9576e21af6c4eb80d3c0c4e997e06c680b53ea8287`。

### `scripts/adapters/sohu/research_sohu_author_feed.py`

- **Category / scope / role**：`review-boundary-sohu` / `sohu` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · sohu_author_feed；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`scripts/adapters/_browser_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`conflict_help_only`；SHA-256 `63fdcc8036fbd26c373cfa3813933d9160f11af8a9d782c00978f12dd4eeef5b`。

### `scripts/adapters/tiktok/research_tiktok_region_gate.py`

- **Category / scope / role**：`review-boundary-tiktok` / `tiktok` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · tiktok_region_gate；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `6cdb3a7c22b6b2a7bceee0fa96f3eefbc2d1c1eda9499eb91a734aa4dc314ed4`。

### `scripts/adapters/tiktok/research_tiktok_signed_comments.py`

- **Category / scope / role**：`review-boundary-tiktok` / `tiktok` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · tiktok_signed_comments；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `a1349c42b3aaf9ae207a10ba091fa155cd99d2aedb844d0b21de7cfda43ca4e8`。

### `scripts/adapters/tiktok/research_tiktok_signed_media.py`

- **Category / scope / role**：`review-boundary-tiktok` / `tiktok` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · tiktok_signed_media；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `83d286391ddd1f849c0f8e8f390f4455e8f8d84c3e17da394461851ee84e58c4`。

### `scripts/adapters/wechat/research_wechat_channels_wxdl.py`

- **Category / scope / role**：`review-boundary-wechat` / `wechat` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · wechat_channels_wxdl；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `6add0f778fc0ace73bb7b806fb7cae93fe651b860054f19b2c5852ee646605ae`。

### `scripts/adapters/wechat/research_wechat_channels_wxdl_api.py`

- **Category / scope / role**：`review-boundary-wechat` / `wechat` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · wechat_channels_wxdl_api；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `a760f30f8862d36cdaad16ab99af86a5bbfed440c9d52bb84b97cd1293d5ed42`。

### `scripts/adapters/wechat/research_wechat_comment_jina.py`

- **Category / scope / role**：`review-boundary-wechat` / `wechat` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · wechat_comment_jina；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `4f65d406698a4d16b6765baa0fda366745e33a81d925c52b8f91ee866d375696`。

### `scripts/adapters/wechat/research_wechat_comment_token_variants.py`

- **Category / scope / role**：`review-boundary-wechat` / `wechat` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · wechat_comment_token_variants；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `5a36f7cff1c45863265a0aff4cf0638e7b52f07fa78931597be3498064147890`。

### `scripts/adapters/wechat/research_wechat_mp_comments.py`

- **Category / scope / role**：`review-boundary-wechat` / `wechat` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · wechat_mp_comments；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `5befbbbbd6d0049a083cb44a5135da98367995466fe44cdcad59ea6df90929be`。

### `scripts/adapters/weibo/research_weibo_light.py`

- **Category / scope / role**：`review-boundary-weibo` / `weibo` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · weibo_light；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `c5cb67f0f621ce26582a8e6af8d8dce6db50475864591973d94d83ce741bc9ba`。

### `scripts/adapters/weibo/research_weibo_session_deep.py`

- **Category / scope / role**：`review-boundary-weibo` / `weibo` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · weibo_session_deep；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `a1521772b78ed9a33dc1ad2847d763557a6e53226277e0338398295597edc710`。

### `scripts/adapters/weibo/research_weibo_visitor_boundary.py`

- **Category / scope / role**：`review-boundary-weibo` / `weibo` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · weibo_visitor_boundary；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `88298a342f5ac3fa9cdaf98dcdb86645c88e1a59de39a8562e1983dee1d9933f`。

### `scripts/adapters/x/research_x_following_public.py`

- **Category / scope / role**：`review-boundary-x` / `x` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · x_following_public；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `af55914e1fbaacb57ab5653d25d4da09698021997b7e996ffbb6a4438e38260e`。

### `scripts/adapters/x/research_x_guest_gql.py`

- **Category / scope / role**：`review-boundary-x` / `x` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · x_guest_gql；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `c1a7fe89997c383d5d106101c7bc04ac0b2fe8643dfa11f78c0292f4e4a5b2b5`。

### `scripts/adapters/xhs/research_xhs_api.py`

- **Category / scope / role**：`review-boundary-xhs` / `xhs` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · xhs_api；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `dd74ac4014a16cc006f89a389cb639c215f10463ac40251f64a3834173e87904`。

### `scripts/adapters/xhs/research_xhs_browser.py`

- **Category / scope / role**：`review-boundary-xhs` / `xhs` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · xhs_browser；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`scripts/runtime/research_cloakbrowser.py；scripts/adapters/_browser_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `e52c7406cefe6fb8f79c80b94670d57263693475a33900b53a12bc918339e3dd`。

### `scripts/adapters/xhs/research_xhs_comments_guest.py`

- **Category / scope / role**：`review-boundary-xhs` / `xhs` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · xhs_comments_guest；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `7e105e845d7039755177779cddbe348fe0077f9ec88fe9a0841a18004b8cfcf3`。

### `scripts/adapters/xhs/research_xhs_dom_full.py`

- **Category / scope / role**：`review-boundary-xhs` / `xhs` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · xhs_dom_full；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`scripts/runtime/research_cloakbrowser.py；scripts/adapters/_browser_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `f22e3821d7fdb48ad291209bff73d792655fb0ba221287cbac1e537983592dfa`。

### `scripts/adapters/xhs/research_xhs_rednote_comments.py`

- **Category / scope / role**：`review-boundary-xhs` / `xhs` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · xhs_rednote_comments；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `2b18c24f3d1ae83a926c79c80e8e4aee3f83a8811fd9af0e7092ef7dc63a4418`。

### `scripts/adapters/xhs/research_xhs_ssr_state.py`

- **Category / scope / role**：`review-boundary-xhs` / `xhs` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · xhs_ssr_state；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`historical_only`；SHA-256 `0f0675e26487767dc2fa6ec6078f907b5d56bf5e212d57b3e4381824d67548d9`。

### `scripts/adapters/zhihu/research_zhihu_question.py`

- **Category / scope / role**：`review-boundary-zhihu` / `zhihu` / `review`；target：`通用/未限定`。
- **职责与触发**：访问或专项边界登记 · zhihu_question；仅登记，人工复核适用性；不加入自动候选
- **Needs / input modes**：`无独立业务 need`；inspect-boundary[manual-policy-review]
- **Outputs**：boundary-review boundary-review.v1 @ boundary card path
- **Dependencies**：`scripts/adapters/_browser_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Use only to explain a matching need and scope.；boundary: Boundary remains closed; preserve it as the terminal outcome.；runtime: Report the unverified route as a gap.；empty: Do not infer absence from no hit.；partial: Keep advertised and actually observed coverage distinct.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：未核实或涉及访问边界；保留缺口，不自动运行。；`conflict_help_only`；SHA-256 `e2c3895b502bf17379db94de96b698605ee3a56fe091b6e12a2f7faac42e7b9d`。

## diagnostic（17）

### `scripts/adapters/bilibili/research_bilibili_dynamic_pn_boundary.py`

- **Category / scope / role**：`diagnostic-bilibili` / `bilibili` / `diagnostic`；target：`通用/未限定`。
- **职责与触发**：Record the anonymous WBI pagination_str PN boundary on a Bilibili dynamic.；出现对应异常时检查既有回执；不作为业务入口
- **Needs / input modes**：`无独立业务 need`；inspect-failure[prior-error]
- **Outputs**：diagnostic-record diagnostic.v1 @ diagnostic receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Do not run until the triggering error receipt exists.；boundary: Explain and preserve the boundary; do not reopen collection.；runtime: Record diagnostic failure independently of source failure.；empty: Do not treat missing diagnostic evidence as source emptiness.；partial: State exactly which failure facts remain unknown.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只记录原因和边界，不能证明目标无数据。；`historical_only`；SHA-256 `ee66435ba03db6e8f5d6009daccfb692a012dc47325169379bf8572cd5b2878b`。

### `scripts/adapters/dianping/research_dianping_review_boundary.py`

- **Category / scope / role**：`diagnostic-dianping` / `dianping` / `diagnostic`；target：`通用/未限定`。
- **职责与触发**：Record anonymous Dianping public review-endpoint boundaries.；出现对应异常时检查既有回执；不作为业务入口
- **Needs / input modes**：`无独立业务 need`；inspect-failure[prior-error]
- **Outputs**：diagnostic-record diagnostic.v1 @ diagnostic receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Do not run until the triggering error receipt exists.；boundary: Explain and preserve the boundary; do not reopen collection.；runtime: Record diagnostic failure independently of source failure.；empty: Do not treat missing diagnostic evidence as source emptiness.；partial: State exactly which failure facts remain unknown.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只记录原因和边界，不能证明目标无数据。；`historical_only`；SHA-256 `75907a6f3d8efdab7d30b5a8a68ddbd67e394973e28167ee99a0a49936caedde`。

### `scripts/adapters/douban/research_douban_topic_closure.py`

- **Category / scope / role**：`diagnostic-douban` / `douban` / `diagnostic`；target：`通用/未限定`。
- **职责与触发**：Certify that a public Douban topic's anonymous comment corpus is closed.；出现对应异常时检查既有回执；不作为业务入口
- **Needs / input modes**：`无独立业务 need`；inspect-failure[prior-error]
- **Outputs**：diagnostic-record diagnostic.v1 @ diagnostic receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Do not run until the triggering error receipt exists.；boundary: Explain and preserve the boundary; do not reopen collection.；runtime: Record diagnostic failure independently of source failure.；empty: Do not treat missing diagnostic evidence as source emptiness.；partial: State exactly which failure facts remain unknown.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只记录原因和边界，不能证明目标无数据。；`historical_only`；SHA-256 `1006f7704cb77b3fafae95dcc06abe3ab4ba3b0c49dd42246456f3674e544486`。

### `scripts/adapters/douyin/research_douyin_reply_boundary.py`

- **Category / scope / role**：`diagnostic-douyin` / `douyin` / `diagnostic`；target：`通用/未限定`。
- **职责与触发**：Record Douyin reply boundaries with a fresh root comment id.；出现对应异常时检查既有回执；不作为业务入口
- **Needs / input modes**：`无独立业务 need`；inspect-failure[prior-error]
- **Outputs**：diagnostic-record diagnostic.v1 @ diagnostic receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Do not run until the triggering error receipt exists.；boundary: Explain and preserve the boundary; do not reopen collection.；runtime: Record diagnostic failure independently of source failure.；empty: Do not treat missing diagnostic evidence as source emptiness.；partial: State exactly which failure facts remain unknown.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只记录原因和边界，不能证明目标无数据。；`historical_only`；SHA-256 `b2131b3c876da6c88bd1aac350208d2203ac8240062cd8e02caec113cc515528`。

### `scripts/adapters/facebook/research_facebook_comment_plugin_boundary.py`

- **Category / scope / role**：`diagnostic-facebook` / `facebook` / `diagnostic`；target：`通用/未限定`。
- **职责与触发**：Record the anonymous Facebook comment-plugin boundary with SHA-256 receipts.；出现对应异常时检查既有回执；不作为业务入口
- **Needs / input modes**：`无独立业务 need`；inspect-failure[prior-error]
- **Outputs**：diagnostic-record diagnostic.v1 @ diagnostic receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Do not run until the triggering error receipt exists.；boundary: Explain and preserve the boundary; do not reopen collection.；runtime: Record diagnostic failure independently of source failure.；empty: Do not treat missing diagnostic evidence as source emptiness.；partial: State exactly which failure facts remain unknown.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只记录原因和边界，不能证明目标无数据。；`historical_only`；SHA-256 `e5afbfdd050e617353eb667359f3e742053159d52472828042533a9c0665de4c`。

### `scripts/adapters/kuaishou/research_kuaishou_comment_closure.py`

- **Category / scope / role**：`diagnostic-kuaishou` / `kuaishou` / `diagnostic`；target：`通用/未限定`。
- **职责与触发**：Close a 快手 public comment tree by decomposing the service hint.；出现对应异常时检查既有回执；不作为业务入口
- **Needs / input modes**：`无独立业务 need`；inspect-failure[prior-error]
- **Outputs**：diagnostic-record diagnostic.v1 @ diagnostic receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Do not run until the triggering error receipt exists.；boundary: Explain and preserve the boundary; do not reopen collection.；runtime: Record diagnostic failure independently of source failure.；empty: Do not treat missing diagnostic evidence as source emptiness.；partial: State exactly which failure facts remain unknown.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只记录原因和边界，不能证明目标无数据。；`historical_only`；SHA-256 `a33b61d0355697848fdc71be092086f9ddd7ad23ffd8b4c5d1ebce4f1a7827fb`。

### `scripts/adapters/mafengwo/research_mafengwo_wxapp_closure_1775.py`

- **Category / scope / role**：`diagnostic-mafengwo` / `mafengwo` / `diagnostic`；target：`通用/未限定`。
- **职责与触发**：Anonymous Mafengwo POI comment closure through the public wxapp window.；出现对应异常时检查既有回执；不作为业务入口
- **Needs / input modes**：`无独立业务 need`；inspect-failure[prior-error]
- **Outputs**：diagnostic-record diagnostic.v1 @ diagnostic receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Do not run until the triggering error receipt exists.；boundary: Explain and preserve the boundary; do not reopen collection.；runtime: Record diagnostic failure independently of source failure.；empty: Do not treat missing diagnostic evidence as source emptiness.；partial: State exactly which failure facts remain unknown.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只记录原因和边界，不能证明目标无数据。；`conflict_help_only`；SHA-256 `b7a1672e8bc995193cc3ff1091d1c9e96bc3f265da5a1850952faab670b304c5`。

### `scripts/adapters/misc/research_anonymous_boundary.py`

- **Category / scope / role**：`diagnostic-misc` / `misc` / `diagnostic`；target：`通用/未限定`。
- **职责与触发**：Save reproducible anonymous boundary receipts for gated public sources.；出现对应异常时检查既有回执；不作为业务入口
- **Needs / input modes**：`无独立业务 need`；inspect-failure[prior-error]
- **Outputs**：diagnostic-record diagnostic.v1 @ diagnostic receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Do not run until the triggering error receipt exists.；boundary: Explain and preserve the boundary; do not reopen collection.；runtime: Record diagnostic failure independently of source failure.；empty: Do not treat missing diagnostic evidence as source emptiness.；partial: State exactly which failure facts remain unknown.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只记录原因和边界，不能证明目标无数据。；`historical_only`；SHA-256 `6bc9dd3835d757fdb999e3fe15f165c41cf4b5121dd5eb19d6895cb2301424a8`。

### `scripts/adapters/misc/research_anonymous_boundary_refresh_1213.py`

- **Category / scope / role**：`diagnostic-misc` / `misc` / `diagnostic`；target：`通用/未限定`。
- **职责与触发**：One-shot anonymous interface boundaries refreshed in turn 1213.；出现对应异常时检查既有回执；不作为业务入口
- **Needs / input modes**：`无独立业务 need`；inspect-failure[prior-error]
- **Outputs**：diagnostic-record diagnostic.v1 @ diagnostic receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Do not run until the triggering error receipt exists.；boundary: Explain and preserve the boundary; do not reopen collection.；runtime: Record diagnostic failure independently of source failure.；empty: Do not treat missing diagnostic evidence as source emptiness.；partial: State exactly which failure facts remain unknown.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只记录原因和边界，不能证明目标无数据。；`historical_only`；SHA-256 `a76274222527e70906ad2b0b42c66b0be2e1fdfd0209dcdad68b7ff72929a918`。

### `scripts/adapters/misc/research_platform_matrix.py`

- **Category / scope / role**：`diagnostic-misc` / `misc` / `diagnostic`；target：`通用/未限定`。
- **职责与触发**：Per-platform readability matrix: which sources can actually be read right now.；出现对应异常时检查既有回执；不作为业务入口
- **Needs / input modes**：`无独立业务 need`；inspect-failure[prior-error]
- **Outputs**：diagnostic-record diagnostic.v1 @ diagnostic receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Do not run until the triggering error receipt exists.；boundary: Explain and preserve the boundary; do not reopen collection.；runtime: Record diagnostic failure independently of source failure.；empty: Do not treat missing diagnostic evidence as source emptiness.；partial: State exactly which failure facts remain unknown.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只记录原因和边界，不能证明目标无数据。；`historical_only`；SHA-256 `5b1a599ae3e7f4064a2811ea59fd94ed8a6b5c8e0633ed8555035669cd1a6557`。

### `scripts/runtime/research_boundary_refresh_1197.py`

- **Category / scope / role**：`diagnostic-research-boundary-refresh-1197-py` / `runtime` / `diagnostic`；target：`通用/未限定`。
- **职责与触发**：One-shot interface-level boundaries observed in turn 1197.；出现对应异常时检查既有回执；不作为业务入口
- **Needs / input modes**：`无独立业务 need`；inspect-failure[prior-error]
- **Outputs**：diagnostic-record diagnostic.v1 @ diagnostic receipt
- **Dependencies**：`agent_wholly_reach/portable_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Do not run until the triggering error receipt exists.；boundary: Explain and preserve the boundary; do not reopen collection.；runtime: Record diagnostic failure independently of source failure.；empty: Do not treat missing diagnostic evidence as source emptiness.；partial: State exactly which failure facts remain unknown.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只记录原因和边界，不能证明目标无数据。；`historical_only`；SHA-256 `49cedab62a6f31690832726a9bd66873ebac86ad75019a6906781db93fcf3e95`。

### `scripts/tools/research_closure_v3.py`

- **Category / scope / role**：`diagnostic-research-closure-v3-py` / `tools` / `diagnostic`；target：`通用/未限定`。
- **职责与触发**：RFC-0003 research truthfulness / closure integrity validators.；出现对应异常时检查既有回执；不作为业务入口
- **Needs / input modes**：`无独立业务 need`；inspect-failure[prior-error]
- **Outputs**：diagnostic-record diagnostic.v1 @ diagnostic receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Do not run until the triggering error receipt exists.；boundary: Explain and preserve the boundary; do not reopen collection.；runtime: Record diagnostic failure independently of source failure.；empty: Do not treat missing diagnostic evidence as source emptiness.；partial: State exactly which failure facts remain unknown.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只记录原因和边界，不能证明目标无数据。；`not_tested`；SHA-256 `b98d76ce6872db5d955ee7ece1b6b7c92250990e9488a76527e8542019ef7155`。

### `scripts/tools/research_closure_v4.py`

- **Category / scope / role**：`diagnostic-research-closure-v4-py` / `tools` / `diagnostic`；target：`通用/未限定`。
- **职责与触发**：RFC-0004 validators: packet provenance, per-finding closure, fresh refetch, plan/proofreading, closure pack.；出现对应异常时检查既有回执；不作为业务入口
- **Needs / input modes**：`无独立业务 need`；inspect-failure[prior-error]
- **Outputs**：diagnostic-record diagnostic.v1 @ diagnostic receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Do not run until the triggering error receipt exists.；boundary: Explain and preserve the boundary; do not reopen collection.；runtime: Record diagnostic failure independently of source failure.；empty: Do not treat missing diagnostic evidence as source emptiness.；partial: State exactly which failure facts remain unknown.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只记录原因和边界，不能证明目标无数据。；`not_tested`；SHA-256 `5d1c5d1ae0f022397b869f7b2f27ca82651ed823fd27bde314c819a477d1084f`。

### `scripts/adapters/tumblr/research_tumblr_bare_embed_boundary.py`

- **Category / scope / role**：`diagnostic-tumblr` / `tumblr` / `diagnostic`；target：`通用/未限定`。
- **职责与触发**：边界诊断 · tumblr_bare_embed_boundary；出现对应异常时检查既有回执；不作为业务入口
- **Needs / input modes**：`无独立业务 need`；inspect-failure[prior-error]
- **Outputs**：diagnostic-record diagnostic.v1 @ diagnostic receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Do not run until the triggering error receipt exists.；boundary: Explain and preserve the boundary; do not reopen collection.；runtime: Record diagnostic failure independently of source failure.；empty: Do not treat missing diagnostic evidence as source emptiness.；partial: State exactly which failure facts remain unknown.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只记录原因和边界，不能证明目标无数据。；`historical_only`；SHA-256 `9f6223a0e2d67bd5706b9356eb8c84e7945b5dfb64c787d4114d75b80fca1f94`。

### `scripts/adapters/x/research_nitter_instances.py`

- **Category / scope / role**：`diagnostic-x` / `x` / `diagnostic`；target：`通用/未限定`。
- **职责与触发**：Discover a usable anonymous Nitter instance from a small public candidate set.；出现对应异常时检查既有回执；不作为业务入口
- **Needs / input modes**：`无独立业务 need`；inspect-failure[prior-error]
- **Outputs**：diagnostic-record diagnostic.v1 @ diagnostic receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Do not run until the triggering error receipt exists.；boundary: Explain and preserve the boundary; do not reopen collection.；runtime: Record diagnostic failure independently of source failure.；empty: Do not treat missing diagnostic evidence as source emptiness.；partial: State exactly which failure facts remain unknown.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只记录原因和边界，不能证明目标无数据。；`historical_only`；SHA-256 `dc501c93f74e33fd89f5f2131d270566cbd95395edbc2989b08370cf2d101bd4`。

### `scripts/adapters/x/research_nitter_readiness.py`

- **Category / scope / role**：`diagnostic-x` / `x` / `diagnostic`；target：`通用/未限定`。
- **职责与触发**：Per-capability anonymous Nitter readiness probe.；出现对应异常时检查既有回执；不作为业务入口
- **Needs / input modes**：`无独立业务 need`；inspect-failure[prior-error]
- **Outputs**：diagnostic-record diagnostic.v1 @ diagnostic receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Do not run until the triggering error receipt exists.；boundary: Explain and preserve the boundary; do not reopen collection.；runtime: Record diagnostic failure independently of source failure.；empty: Do not treat missing diagnostic evidence as source emptiness.；partial: State exactly which failure facts remain unknown.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只记录原因和边界，不能证明目标无数据。；`historical_only`；SHA-256 `ca35e55fd69f5a19f6cb6c13468306e45c410ffaba9735e0b7c3ffe8c30db823`。

### `scripts/adapters/xhs/research_xhs_comment_boundary.py`

- **Category / scope / role**：`diagnostic-xhs` / `xhs` / `diagnostic`；target：`通用/未限定`。
- **职责与触发**：Record the anonymous XHS/rednote comment-window boundary for one public note.；出现对应异常时检查既有回执；不作为业务入口
- **Needs / input modes**：`无独立业务 need`；inspect-failure[prior-error]
- **Outputs**：diagnostic-record diagnostic.v1 @ diagnostic receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Do not run until the triggering error receipt exists.；boundary: Explain and preserve the boundary; do not reopen collection.；runtime: Record diagnostic failure independently of source failure.；empty: Do not treat missing diagnostic evidence as source emptiness.；partial: State exactly which failure facts remain unknown.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：只记录原因和边界，不能证明目标无数据。；`historical_only`；SHA-256 `b9e9b67bad5ec9b6032f60b6a00b4564cffc637e6bd7170ccf5eb1d9092300ba`。

## support（55）

### `agent_wholly_reach/adapter_status.py`

- **Category / scope / role**：`support-adapter-status` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：Diagnose action-specific host compatibility and distinguish runtime evidence from live results.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`agent_wholly_reach/portable_runtime.py；agent_wholly_reach/native_packages.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：Check host-specific tests and action evidence. Not a standalone route.；`not_tested`；SHA-256 `ba4484a64c76d67c31e3c47adfd9da9e27881f271d9ada774c987587b78b37d8`。

### `scripts/adapters/bilibili/research_bilibili_wbi_core.py`

- **Category / scope / role**：`support-adapters-bilibili-wbi-core` / `bilibili` / `support`；target：`通用/未限定`。
- **职责与触发**：依赖模块 · bilibili_wbi_core；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`historical_only`；SHA-256 `10017c31d732befd5d2ad0b02990832b03c8bea8bc61a14b20a9ac1fdb136ead`。

### `scripts/adapters/instagram/instagram_anon_pagination.mjs`

- **Category / scope / role**：`support-adapters-instagram-anon-pagination` / `instagram` / `support`；target：`通用/未限定`。
- **职责与触发**：JS 配套 · instagram_anon_pagination；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`historical_only`；SHA-256 `87385cd3e7e2735dfbf8630d4fc9c80b3381e783c80e90b24d62c91db39ca6fd`。

### `scripts/adapters/misc/research_visible_domestic.py`

- **Category / scope / role**：`support-adapters-visible-domestic` / `misc` / `support`；target：`通用/未限定`。
- **职责与触发**：Pure parsers for supplied Weibo/Douyin visible exports; no I/O or inference.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`historical_only`；SHA-256 `1ea43a7b132ef3734a7792f0d74b7bd79af2064437b64e20924db142c0dc54df`。

### `scripts/adapters/misc/research_visible_social.py`

- **Category / scope / role**：`support-adapters-visible-social` / `misc` / `support`；target：`通用/未限定`。
- **职责与触发**：Parse explicitly supplied normal-browser visible exports. No fetch or hidden state.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`historical_only`；SHA-256 `9b925ab32235c67e92295e6d1c1fff4ae6cd7be2edcfadcccd4e6d9bc446e340`。

### `scripts/adapters/baidu/research_visible_tieba.py`

- **Category / scope / role**：`support-adapters-visible-tieba` / `baidu` / `support`；target：`通用/未限定`。
- **职责与触发**：Pure stdlib parser for explicitly supplied normal-browser Tieba exports.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`historical_only`；SHA-256 `1e0bb93786d74e68eef890b3dcaa66d6d250be19f9a27c0d4ffd6186e3a5e4eb`。

### `scripts/adapters/tumblr/research_visible_tumblr.py`

- **Category / scope / role**：`support-adapters-visible-tumblr` / `tumblr` / `support`；target：`通用/未限定`。
- **职责与触发**：Pure stdlib parser for supplied visible-tumblr-conversation-v1 captures.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`historical_only`；SHA-256 `d94296832658b6ad81ee72e59a5f79d2b7fdd6514e17c4513cd28da8e283a30a`。

### `scripts/adapters/youtube/research_visible_youtube.py`

- **Category / scope / role**：`support-adapters-visible-youtube` / `youtube` / `support`；target：`通用/未限定`。
- **职责与触发**：Read-only parser for visible-youtube-video-v1; no fetch, files or hidden state.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`historical_only`；SHA-256 `5e3f740b4e991c39433fb27b961c1285b25d8cc80bc146c5d1677a08e2ec857f`。

### `scripts/adapters/xianyu/research_xianyu_recommend.mjs`

- **Category / scope / role**：`support-adapters-xianyu-recommend` / `xianyu` / `support`；target：`通用/未限定`。
- **职责与触发**：JS 配套 · xianyu_recommend；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`historical_only`；SHA-256 `b1bc6f366ad6c27fa44717a137f71dc687cef68d7636cf6754a54467d28cc5c3`。

### `scripts/adapters/zhihu/research_zhihu_question_hot_comments.mjs`

- **Category / scope / role**：`support-adapters-zhihu-question-hot-comments` / `zhihu` / `support`；target：`通用/未限定`。
- **职责与触发**：JS 配套 · zhihu_question_hot_comments；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`conflict_help_only`；SHA-256 `065033a9da2c1e7c2700f0db9b1aa2219f5006b88e9d9ed93fbc0794f176df7b`。

### `agent_wholly_reach/artifact_cli.py`

- **Category / scope / role**：`support-artifact-cli-py-artifact-cli` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：将本地物证包或已核验的评论回执送入确定性检查；artifact 命令或受控工作台接纳本地物证时调用
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：重新核对对象标签、需求、原件字节及观察值。；`not_tested`；SHA-256 `00738d707ad13c83809202b87e57f4f615ada7e7fdda9542eaaab87992bc6a3b`。

### `agent_wholly_reach/artifact_evidence.py`

- **Category / scope / role**：`support-artifact-evidence-py-artifact-evidence` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：按评论、字幕、像素和 PCM 内容重新解析物证字节；artifact 命令或受控工作台接纳本地物证时调用
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：重新核对对象标签、需求、原件字节及观察值。；`not_tested`；SHA-256 `c63e2b2c59ad4b5f4833b52cefbe60a6b6570018a028a2cd3aa826f024273851`。

### `agent_wholly_reach/auth.py`

- **Category / scope / role**：`support-auth-py-auth` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：配套入口 · auth；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `a86861a84764adbac296336cc3438b2b53275fd409ad41f7c0978b035e7943b5`。

### `scripts/adapters/_browser_runtime.py`

- **Category / scope / role**：`support-browser-runtime` / `amap` / `support`；target：`通用/未限定`。
- **职责与触发**：Discover host-compatible browser, Node and virtual environments.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`agent_wholly_reach/portable_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：Check host-specific tests and action evidence. Not a standalone route.；`not_tested`；SHA-256 `6e29d9ccafe9d886246ad2b9169d18a2ccea02ed43cf9d45da43dc098487c7d8`。

### `agent_wholly_reach/bypass_kernel.py`

- **Category / scope / role**：`support-bypass-kernel-py-bypass-kernel` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：配套入口 · bypass_kernel；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `a3083e5365153325b2a619ae4695e1efb6b41a9387724f3a745f590305cf09b9`。

### `agent_wholly_reach/channels.py`

- **Category / scope / role**：`support-channels-py-channels` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：Channel registry for Agent Wholly Reach.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `5e4b8957c9eec5e50296e3f0ab8f07faed4d377b93c988a046767f0e6f32b090`。

### `agent_wholly_reach/cli.py`

- **Category / scope / role**：`support-cli-py-cli` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：CLI entry point: one JSON line per command.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`agent_wholly_reach/portable_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `50c5109c9fb2e5bb9c21278fdd002ca0827b1ac7f5e4cec1ecba930dd00d71e0`。

### `agent_wholly_reach/doctor.py`

- **Category / scope / role**：`support-doctor-py-doctor` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：Report local tool versions and action readiness separately; explicit probes use offline fixtures.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`agent_wholly_reach/portable_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `00d415c58935a7926f5dbd9a5d98040039a63959ef79878659c126a1bd000103`。

### `agent_wholly_reach/egress.py`

- **Category / scope / role**：`support-egress-py-egress` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：Direct-vs-egress disambiguation: one dead TLS connection is not a platform verdict.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `bc0ea35366f5354b43211d862092768541396500d442ade65c5c8815a21e7388`。

### `agent_wholly_reach/escalation.py`

- **Category / scope / role**：`support-escalation-py-escalation` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：Automatic escalation ladder for the anonymous read path.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `68f1bc70b31cbe72d5b27f61fafbfdbe42f7bea45823c2f75f6ab66d7e2de7f9`。

### `agent_wholly_reach/evidence.py`

- **Category / scope / role**：`support-evidence-py-evidence` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：Project canonical, versioned receipts across all 47 audited platform routes.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `0594ef5a33d0c01066839cd1077b04c73d448c1f05e6eb845508f2c680773ebe`。

### `agent_wholly_reach/formatters.py`

- **Category / scope / role**：`support-formatters-py-formatters` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：Human- and pipeline-friendly formatters (Markdown / CSV / JSONL) for AWR envelopes.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `26548971d8b139c0c674e1b158dbd146e8bec23b1eeb1353a87e9d1f6290414f`。

### `agent_wholly_reach/ig_tt_x.py`

- **Category / scope / role**：`support-ig-tt-x-py-ig-tt-x` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：Instagram / TikTok / X — three hard anonymous reads behind one module.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `49b1acab4fd034bc000d97a09ddc6a0ad21812eb7063214b3f9d9905d3a75daf`。

### `agent_wholly_reach/__init__.py`

- **Category / scope / role**：`support-init-py-init` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：Agent Wholly Reach - unified read-only CLI over social, primary-source, and quantitative routes.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `a0e90b2c538e86210d59d95b53146404fb25696f26c005b61f4ef84e3168ace0`。

### `agent_wholly_reach/local_evidence.py`

- **Category / scope / role**：`support-local-evidence-py-local-evidence` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：以本地评论原件和统计产物核验 sample 需求；analyze --require-evidence；仅限本地 JSONL
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对脚本、输入和统计产物摘要，以及去重数和实际导出行数。；`not_tested`；SHA-256 `984010a5a0ef3ad58db226cf0f6a648bec3d136a95e7f4232d64c1e268839b56`。

### `agent_wholly_reach/locate.py`

- **Category / scope / role**：`support-locate-py-locate` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：Locate the deep-research-loop skill directory across hosts (Antigravity, Codex, sibling, env).；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `9061d7689d626001bd32ad7957e02197a0395f33ca24ae4174c4559793503c30`。

### `agent_wholly_reach/native_packages.py`

- **Category / scope / role**：`support-native-packages` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：Resolve local Python package layouts for the running interpreter.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`agent_wholly_reach/portable_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：Check host-specific tests and action evidence. Not a standalone route.；`not_tested`；SHA-256 `ee4f5f3ee4affc2c608794fc22087c173f264dd639a4f9ccd2371282389e043c`。

### `scripts/_paths.py`

- **Category / scope / role**：`support-paths-py-paths` / `root` / `support`；target：`通用/未限定`。
- **职责与触发**：Shared script locator: resolves research_*.py under the scripts tree.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`historical_only`；SHA-256 `fefbb079847942b0c64a5d50e5ab296e107fb30dc10b9d05796d0da7532de207`。

### `agent_wholly_reach/plain_api.py`

- **Category / scope / role**：`support-plain-api-py-plain-api` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：Plain-HTTP platform APIs that need no signature at all.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `5914d0c441862342395ea2dfc913d9a54fcaad6b38f92fa165413a7e309ad3b5`。

### `agent_wholly_reach/platform_endpoints.py`

- **Category / scope / role**：`support-platform-endpoints-py-platform-endpoints` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：platform_endpoints — the endpoint table the fallback chain actually reads.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `c4797792f2bacc9afc22f8ee220b4353314be8b3f06040b98b7c9359ee01cc53`。

### `agent_wholly_reach/portable_runtime.py`

- **Category / scope / role**：`support-portable-runtime` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：Resolve platform, architecture and optional tool argv offline; verify local yt-dlp hashes without starting tools.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：Check portable runtime tests and host diagnostics. Discovery alone is not execution.；`not_tested`；SHA-256 `59d0433d9fa6b35237fba33c076364f5fb8304469fb5861eea086e36a634f3f2`。

### `scripts/adapters/_special_cli.py`

- **Category / scope / role**：`support-portable-runtime` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：Host-specific portability support and dependency discovery.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：Run its focused portability tests; discovery is not live platform proof.；`not_tested`；SHA-256 `e32c5dc12e574e5e6c813c5ac0ed9c7cd1853d13200d3fb4fcf995edcf6a76c2`。

### `agent_wholly_reach/proxy.py`

- **Category / scope / role**：`support-proxy-py-proxy` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：配套入口 · proxy；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `5e3162bc1c205bc929cae452d0a8b784233cb4d157b5ab007271c420374b5a90`。

### `scripts/runtime/research_public_json.py`

- **Category / scope / role**：`support-public-json` / `runtime` / `support`；target：`通用/未限定`。
- **职责与触发**：固定域名、限长、拒绝跳转的匿名 JSON 传输；仅由对应平台模块导入，不单独调度。
- **Needs / input modes**：`无独立业务 need`；import[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent receipt
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Return BAD_INPUT; do not guess identifiers.；boundary: Record boundary and stop; do not switch identity, credentials or bypass.；runtime: Record typed runtime failure; do not infer empty.；empty: Keep bounded empty window and stop reason.；partial: Keep partial count and complete=false.；not_applicable: Do not invoke when an existing native adapter satisfies the need.
- **验收 / history**：检查父适配器的响应边界和内容范围。；`not_tested`；SHA-256 `9135ab5a6fb955cc628e0b48df2ac5b02f7892bd9078bb41bbd7299d6dd1686a`。

### `scripts/runtime/research_public_window.py`

- **Category / scope / role**：`support-public-window` / `runtime` / `support`；target：`通用/未限定`。
- **职责与触发**：公开窗口请求、可选临时渲染、字段级合并、拒绝即停；仅由对应平台模块导入，不单独调度。
- **Needs / input modes**：`无独立业务 need`；import[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent receipt
- **Dependencies**：`scripts/runtime/research_public_json.py；scripts/runtime/research_cloakbrowser.py；输入:beautifulsoup4 (HTML)；输入:playwright (explicit --render only)`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`false
- **Failure branches**：input: Return BAD_INPUT; do not guess identifiers.；boundary: Record boundary and stop; do not switch identity, credentials or bypass.；runtime: Record typed runtime failure; do not infer empty.；empty: Keep bounded empty window and stop reason.；partial: Keep partial count and complete=false.；not_applicable: Do not invoke when an existing native adapter satisfies the need.
- **验收 / history**：检查父适配器的响应边界和内容范围。；`not_tested`；SHA-256 `7920a9f1b76099c938ca418d2baa335b480b11fc152101e65a0552cd0a55ad0f`。

### `agent_wholly_reach/read.py`

- **Category / scope / role**：`support-read-py-read` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：URL -> channel auto-dispatch for ``agent-wholly-reach read``.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `a1aa2d0f86a7d9b6aab8fefcad59426a7b6cdf1e56fe0f3a8077a86ccb7a5dd2`。

### `agent_wholly_reach/registry.py`

- **Category / scope / role**：`support-registry-py-registry` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：Unified channel registry: anonymous channels + 2.0 access-layer + 3.0 primary/analytics routes.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `5ac950bb1033f6070bacefa39a3bd88eb79cb3bbea9e10e166a0a740119db806`。

### `scripts/research_cooperative_host.cjs`

- **Category / scope / role**：`support-research-cooperative-host-cjs-cooperative-host` / `root` / `support`；target：`通用/未限定`。
- **职责与触发**：JS 配套 · cooperative_host；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `9bff4e590ea3b2d0051c1357679c548ee1e3d443858680d52f8719d6cdf98780`。

### `scripts/research_host_bridge.cjs`

- **Category / scope / role**：`support-research-host-bridge-cjs-host-bridge` / `root` / `support`；target：`通用/未限定`。
- **职责与触发**：JS 配套 · host_bridge；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`version_changed`；SHA-256 `2ec62a65ab8399ecfc7132fef5a258833d7505128b8e0c100d0a7f4c80420a56`。

### `scripts/research_result_store.cjs`

- **Category / scope / role**：`support-research-result-store-cjs-result-store` / `root` / `support`；target：`通用/未限定`。
- **职责与触发**：JS 配套 · result_store；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `8e3d34a81e68922a3b02e5c482ab743f63d1a65ce8c2e1a961369b473ba87bf0`。

### `scripts/research_weibo_sdk_replies.mjs`

- **Category / scope / role**：`support-research-weibo-sdk-replies-mjs-weibo-sdk-replies` / `root` / `support`；target：`通用/未限定`。
- **职责与触发**：JS 配套 · weibo_sdk_replies；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`historical_only`；SHA-256 `3ff1924c3fb8ed60898bbab3af57a4ab46c9827cf76dfbda2f54596f893df94e`。

### `agent_wholly_reach/result_cache.py`

- **Category / scope / role**：`support-result-cache-py-result-cache` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：Lightweight on-disk result cache for deterministic AWR entry points.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `7b05740d8712805bca22ac37303c9e9d82f21b3096e2c6a8a4278f5a27d6557f`。

### `scripts/capture_fliggy_reviews_1774.mjs`

- **Category / scope / role**：`support-root-fliggy-review-capture` / `root` / `support`；target：`通用/未限定`。
- **职责与触发**：JS 配套 · capture_fliggy_reviews_1774；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`historical_only`；SHA-256 `03ea42aceaee9ad42c9a874b069dac65b208024818faf53d3eece4742590963f`。

### `agent_wholly_reach/routes.py`

- **Category / scope / role**：`support-routes-py-routes` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：Anonymous, one-command routing: URL in, bounded public comments out.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `04e9ccfd2928f35ea89d493b6189e64dafbe782204516dc177fb73be5739bc5f`。

### `scripts/runtime/research_crawlee_runner.mjs`

- **Category / scope / role**：`support-runtime-crawlee-runner` / `runtime` / `support`；target：`通用/未限定`。
- **职责与触发**：JS 配套 · crawlee_runner；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`historical_only`；SHA-256 `7ebf273fa01c44f7554866ce075eca47272a25c9517d2069431fed6a834cb7c2`。

### `scripts/runtime/research_jina_reader.py`

- **Category / scope / role**：`support-runtime-jina-reader` / `runtime` / `support`；target：`通用/未限定`。
- **职责与触发**：Public Jina Reader transport with the official China mirror first.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`historical_only`；SHA-256 `f6d730b4c2699aa6c2b7745fcf8a5528d078026800ab88f7f6aee94cd762f52a`。

### `scripts/runtime/_safe_extract.py`

- **Category / scope / role**：`support-runtime-safe-extract` / `runtime` / `support`；target：`通用/未限定`。
- **职责与触发**：Safe, ZipSlip-checked, user-scoped archive extraction helper for research scripts.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`historical_only`；SHA-256 `eb9333a3633b0c997e4ef55e76cbc310fc9231f5f9053ef207df2451b2d4be36`。

### `scripts/runtime/research_yahoo_index.py`

- **Category / scope / role**：`support-runtime-yahoo-index` / `runtime` / `support`；target：`通用/未限定`。
- **职责与触发**：Small shared Yahoo public-index fallback for platform discovery adapters.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`historical_only`；SHA-256 `c636b9c9be1d2c26d8cdb497131c29ef24b5f74305b4537625f8a8eaf5bdbc1f`。

### `scripts/adapters/web/research_scoped_pages.py`

- **Category / scope / role**：`support-scoped-pages` / `web` / `support`；target：`通用/未限定`。
- **职责与触发**：站内 HTML、JSON-LD 和索引的同对象合并，拒绝即停；仅由对应平台模块导入，不单独调度。
- **Needs / input modes**：`无独立业务 need`；import[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent receipt
- **Dependencies**：`scripts/runtime/research_public_window.py；scripts/adapters/web/research_web_public.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Return BAD_INPUT; do not guess identifiers.；boundary: Record boundary and stop; do not switch identity, credentials or bypass.；runtime: Record typed runtime failure; do not infer empty.；empty: Keep bounded empty window and stop reason.；partial: Keep partial count and complete=false.；not_applicable: Do not invoke when an existing native adapter satisfies the need.
- **验收 / history**：检查父适配器的响应边界和内容范围。；`not_tested`；SHA-256 `9cd935ee50a4d9dcf6f207fe17f6142ac452ca8c6ee8706edc897a8532eb1469`。

### `agent_wholly_reach/sign_replay.py`

- **Category / scope / role**：`support-sign-replay-py-sign-replay` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：配套入口 · sign_replay；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `5d787f2e85ca4534b5c194081b8c9e00a79253ec779c21068fe819a9b19c23a9`。

### `agent_wholly_reach/unrestricted.py`

- **Category / scope / role**：`support-unrestricted-py-unrestricted` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：UNRESTRICTED capability engine for agent-wholly-reach 3.1 (operator build).；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `8fd92a1e77fbf5ca9a47e85f46211e34de0ae87a1e99b3c41eda320490d3650c`。

### `agent_wholly_reach/url_router.py`

- **Category / scope / role**：`support-url-router-py-url-router` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：Route a URL to the adapters that can read it, in two lanes.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `bde51dd01b05e640fbb54e030542e006d9f0adef7cf311d4ee70b379dce9252a`。

### `agent_wholly_reach/xhs_read.py`

- **Category / scope / role**：`support-xhs-read-py-xhs-read` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：配套入口 · xhs_read；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `c90a701b59adcf1076a875767102116b1bea6d06f69627da72bfe9f4f0a8a0c7`。

### `scripts/adapters/youtube/research_youtube_subtitle.py`

- **Category / scope / role**：`support-youtube-subtitle` / `youtube` / `support`；target：`通用/未限定`。
- **职责与触发**：旧字幕命令兼容入口，不重复请求；仅供旧入口调用；由 youtube_video 实现。
- **Needs / input modes**：`无独立业务 need`；legacy[parent-workflow]
- **Outputs**：timed-captions timed-captions.v1 @ returned items plus retained raw receipt
- **Dependencies**：`scripts/adapters/youtube/research_youtube_video.py`；exclusive group：`无`
- **Exclude facts**：`access-denied,captcha,http-401,http-403,http-429,login-required,paywall,rate-limited`；local_only：`false
- **Failure branches**：input: Return waiting_input with the exact missing mode inputs; acquire none implicitly.；boundary: Record boundary and stop this route; do not retry under another identity.；runtime: Record exception and runtime/version; do not infer an empty result.；empty: Return empty with the searched window and stop reason; do not claim zero beyond that window.；partial: Return partial with count, cursor/window and stop reason; keep dependent tasks blocked unless partial is explicitly accepted.；not_applicable: Do not invoke this candidate; retain the exact unsupported requirement as a gap.
- **验收 / history**：确认语言、时间码；不替音轨、画面。；`historical_only`；SHA-256 `1b6d09599d5f904ff39ee22538ce8b52d18f1d4f108d9b05980da24b0bd15b47`。

### `agent_wholly_reach/zhihu_read.py`

- **Category / scope / role**：`support-zhihu-read-py-zhihu-read` / `package` / `support`；target：`通用/未限定`。
- **职责与触发**：Zhihu read routes that do **not** need an account — and an honest map of the wall.；由依赖它的入口间接加载
- **Needs / input modes**：`无独立业务 need`；load-from-parent[parent-workflow]
- **Outputs**：internal-component support-component.v1 @ parent workflow output
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Parent reports the missing dependency.；boundary: Propagate the parent boundary without independent retry.；runtime: Propagate a typed error to the parent; emit no source receipt.；empty: Return the parent-defined empty value with no evidence claim.；partial: Mark the parent result incomplete; do not upgrade its status.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：由父入口的合同测试核对；不提供独立业务证据。；`not_tested`；SHA-256 `afc3d901863bab18fcd81b92cc54785ebb25e2caed8dfcc93e8a214c29a2adf6`。

## internal（19）

### `scripts/adapters/misc/research_social_mcp.py`

- **Category / scope / role**：`workflow-adapters-social-mcp` / `misc` / `internal`；target：`通用/未限定`。
- **职责与触发**：Run-scoped read-only social content MCP (official mcp==1.26.0 SDK).；仅在所属工作流阶段由控制器管理
- **Needs / input modes**：`无独立业务 need`；controller-stage[controller-stage]
- **Outputs**：workflow-record workflow-stage.v1 @ controller-owned record
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对版本、输入输出绑定及阶段回执；不单独判定研究通过。；`historical_only`；SHA-256 `93761d6dc2ed7f8252728c482b6b35cd6937ff923fcb28a761e8f5375a841871`。

### `scripts/drl.py`

- **Category / scope / role**：`workflow-drl-py-drl` / `root` / `internal`；target：`通用/未限定`。
- **职责与触发**：Unified CLI hub for deep-research-loop 3.1.；仅在所属工作流阶段由控制器管理
- **Needs / input modes**：`无独立业务 need`；controller-stage[controller-stage]
- **Outputs**：workflow-record workflow-stage.v1 @ controller-owned record
- **Dependencies**：`agent_wholly_reach/portable_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对版本、输入输出绑定及阶段回执；不单独判定研究通过。；`version_changed`；SHA-256 `14e6ecf4a9f6c076838343eb6fb7f9228b3db08fe5036fac05f029ca10d97d93`。

### `scripts/engine/research_ach.py`

- **Category / scope / role**：`workflow-engine-ach` / `engine` / `internal`；target：`通用/未限定`。
- **职责与触发**：Analysis of Competing Hypotheses (ACH) and 2D Confidence Calibration engine (stdlib only).；仅在所属工作流阶段由控制器管理
- **Needs / input modes**：`无独立业务 need`；controller-stage[controller-stage]
- **Outputs**：workflow-record workflow-stage.v1 @ controller-owned record
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对版本、输入输出绑定及阶段回执；不单独判定研究通过。；`historical_only`；SHA-256 `195cf9db7465e2936dd7d7045f605019c9fa2ff14c518ef309e5d85dcb97c00a`。

### `scripts/engine/research_community.py`

- **Category / scope / role**：`workflow-engine-community` / `engine` / `internal`；target：`通用/未限定`。
- **职责与触发**：Per-run optional community-source consent and executor admission checks.；仅在所属工作流阶段由控制器管理
- **Needs / input modes**：`无独立业务 need`；controller-stage[controller-stage]
- **Outputs**：workflow-record workflow-stage.v1 @ controller-owned record
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对版本、输入输出绑定及阶段回执；不单独判定研究通过。；`historical_only`；SHA-256 `b5a329116d443dd8b63a292421ec10cc00d2463a64fae02f796b634080798bdf`。

### `scripts/engine/research_deep_crawl.py`

- **Category / scope / role**：`workflow-engine-deep-crawl` / `engine` / `internal`；target：`通用/未限定`。
- **职责与触发**：Official Sitemap, RSS/Atom & Bounded Primary Link-Hop Engine (deep-research-loop 3.0.0).；仅在所属工作流阶段由控制器管理
- **Needs / input modes**：`无独立业务 need`；controller-stage[controller-stage]
- **Outputs**：workflow-record workflow-stage.v1 @ controller-owned record
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对版本、输入输出绑定及阶段回执；不单独判定研究通过。；`historical_only`；SHA-256 `1c957b658a6cd69cafa30a9533c55b76c2782cc318ce4894b8649b0223ac7588`。

### `scripts/engine/research_grounding_audit.py`

- **Category / scope / role**：`workflow-engine-grounding-audit` / `engine` / `internal`；target：`通用/未限定`。
- **职责与触发**：Pre-delivery sentence-level grounding, citation-drift, and numeric caliber auditor (stdlib only).；仅在所属工作流阶段由控制器管理
- **Needs / input modes**：`无独立业务 need`；controller-stage[controller-stage]
- **Outputs**：workflow-record workflow-stage.v1 @ controller-owned record
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对版本、输入输出绑定及阶段回执；不单独判定研究通过。；`version_changed`；SHA-256 `65d385fde8691d49a5e33ff13002b18677c9ba62e7a20b9363dd6bd704c69a2e`。

### `scripts/engine/research_info_gain.py`

- **Category / scope / role**：`workflow-engine-info-gain` / `engine` / `internal`；target：`通用/未限定`。
- **职责与触发**：Information Gain / Anti-Spin Monitor and Living Research Diff (stdlib only).；仅在所属工作流阶段由控制器管理
- **Needs / input modes**：`无独立业务 need`；controller-stage[controller-stage]
- **Outputs**：workflow-record workflow-stage.v1 @ controller-owned record
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对版本、输入输出绑定及阶段回执；不单独判定研究通过。；`historical_only`；SHA-256 `029312390475bc97b292cdc840b6a628c4766fc81f93407697f4becdd7ea0634`。

### `awr.ps1`

- **Category / scope / role**：`workflow-root-awr` / `package` / `internal`；target：`通用/未限定`。
- **职责与触发**：配套入口 · awr；仅在所属工作流阶段由控制器管理
- **Needs / input modes**：`无独立业务 need`；controller-stage[controller-stage]
- **Outputs**：workflow-record workflow-stage.v1 @ controller-owned record
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对版本、输入输出绑定及阶段回执；不单独判定研究通过。；`not_tested`；SHA-256 `202edea95bfa7f9e5d4b946818485feef5858b06a814ffcfcb432563746545d0`。

### `awr.py`

- **Category / scope / role**：`workflow-root-awr` / `package` / `internal`；target：`通用/未限定`。
- **职责与触发**：Zero-install launcher: `python awr.py <command>` (no pip install needed).；仅在所属工作流阶段由控制器管理
- **Needs / input modes**：`无独立业务 need`；controller-stage[controller-stage]
- **Outputs**：workflow-record workflow-stage.v1 @ controller-owned record
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对版本、输入输出绑定及阶段回执；不单独判定研究通过。；`not_tested`；SHA-256 `cd393b8e652b7b52cd8c872722b6eddb5122bed260f5826cab14c4e635c034fa`。

### `scripts/tools/research_acquisition_gap.py`

- **Category / scope / role**：`workflow-tools-acquisition-gap` / `tools` / `internal`；target：`通用/未限定`。
- **职责与触发**：Targeted acquisition-gap adapters for info the ten-question audit could not fetch.；仅在所属工作流阶段由控制器管理
- **Needs / input modes**：`无独立业务 need`；controller-stage[controller-stage]
- **Outputs**：workflow-record workflow-stage.v1 @ controller-owned record
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对版本、输入输出绑定及阶段回执；不单独判定研究通过。；`historical_only`；SHA-256 `905b7075ac1503a75d0776d0fbb6b6d72f9cec4b0655f54f7991a52b66a62bd4`。

### `scripts/tools/research_crawlfeed.py`

- **Category / scope / role**：`workflow-tools-crawlfeed` / `tools` / `internal`；target：`通用/未限定`。
- **职责与触发**：Plan and optionally run one licensed Crawlfeed public-data request.；仅在所属工作流阶段由控制器管理
- **Needs / input modes**：`无独立业务 need`；controller-stage[controller-stage]
- **Outputs**：workflow-record workflow-stage.v1 @ controller-owned record
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对版本、输入输出绑定及阶段回执；不单独判定研究通过。；`historical_only`；SHA-256 `04507f4abbfbed9de26e70b02d34036c8a4f74b1f98f451a0f4b28bdbf4084a0`。

### `scripts/tools/research_e2e_admission.py`

- **Category / scope / role**：`workflow-tools-e2e-admission` / `tools` / `internal`；target：`通用/未限定`。
- **职责与触发**：RFC-0010 Real E2E Admission: accepted only with host-journal, verified lifecycle, and host seal.；仅在所属工作流阶段由控制器管理
- **Needs / input modes**：`无独立业务 need`；controller-stage[controller-stage]
- **Outputs**：workflow-record workflow-stage.v1 @ controller-owned record
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对版本、输入输出绑定及阶段回执；不单独判定研究通过。；`not_tested`；SHA-256 `1bea00b54d73e7dc5a9524c163996283f062fc6aae612bec81d012cf32037da0`。

### `scripts/tools/research_frontier.py`

- **Category / scope / role**：`workflow-tools-frontier` / `tools` / `internal`；target：`通用/未限定`。
- **职责与触发**：Optional source-duty review over existing runtime gaps/notes/leads/actions.；仅在所属工作流阶段由控制器管理
- **Needs / input modes**：`无独立业务 need`；controller-stage[controller-stage]
- **Outputs**：workflow-record workflow-stage.v1 @ controller-owned record
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对版本、输入输出绑定及阶段回执；不单独判定研究通过。；`historical_only`；SHA-256 `049e66cbab0c741c9cbb887ae19864912ab1b4f7adb74e20ce672f93e2e7e458`。

### `scripts/tools/research_harness.py`

- **Category / scope / role**：`workflow-tools-harness` / `tools` / `internal`；target：`通用/未限定`。
- **职责与触发**：Portable DRL runtime hints. Selecting a profile never proves host enforcement.；仅在所属工作流阶段由控制器管理
- **Needs / input modes**：`无独立业务 need`；controller-stage[controller-stage]
- **Outputs**：workflow-record workflow-stage.v1 @ controller-owned record
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对版本、输入输出绑定及阶段回执；不单独判定研究通过。；`not_tested`；SHA-256 `3ad09ec6af142744242c8a7e110b319280a850fbd0ab4f3a3a116f98e3914c7a`。

### `scripts/tools/research_host_evidence.py`

- **Category / scope / role**：`workflow-tools-host-evidence` / `tools` / `internal`；target：`通用/未限定`。
- **职责与触发**：Trusted delivery evidence. A transcript projection is never an authority.；仅在所属工作流阶段由控制器管理
- **Needs / input modes**：`无独立业务 need`；controller-stage[controller-stage]
- **Outputs**：workflow-record workflow-stage.v1 @ controller-owned record
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对版本、输入输出绑定及阶段回执；不单独判定研究通过。；`not_tested`；SHA-256 `bce8937c6803874b53aa3f3a37a09e4f4e243356c2226bcbb9ec7434b92b4f84`。

### `scripts/tools/research_host_journal.py`

- **Category / scope / role**：`workflow-tools-host-journal` / `tools` / `internal`；target：`通用/未限定`。
- **职责与触发**：RFC-0010: project host transcripts into drl-host-events-v1 (not an attestation).；仅在所属工作流阶段由控制器管理
- **Needs / input modes**：`无独立业务 need`；controller-stage[controller-stage]
- **Outputs**：workflow-record workflow-stage.v1 @ controller-owned record
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对版本、输入输出绑定及阶段回执；不单独判定研究通过。；`not_tested`；SHA-256 `619d4fec7c7988322bc0a7784f2caee5ae2645ebee7897fb9c3be1f9d4cc10ec`。

### `scripts/tools/research_lifecycle.py`

- **Category / scope / role**：`workflow-tools-lifecycle` / `tools` / `internal`；target：`通用/未限定`。
- **职责与触发**：RFC-0008: single fail-closed research lifecycle, append-only events, sealed deliverables.；仅在所属工作流阶段由控制器管理
- **Needs / input modes**：`无独立业务 need`；controller-stage[controller-stage]
- **Outputs**：workflow-record workflow-stage.v1 @ controller-owned record
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对版本、输入输出绑定及阶段回执；不单独判定研究通过。；`not_tested`；SHA-256 `e2ee6b511f240dead3871fe6b240a1bf7a7bb85ab7e4dbf50cd6e3d774559548`。

### `scripts/tools/research_rfc0005.py`

- **Category / scope / role**：`workflow-tools-rfc0005` / `tools` / `internal`；target：`通用/未限定`。
- **职责与触发**：RFC-0005: immutable red-team audit handoff, strict all-round schema, independent final and final-artifact binding.；仅在所属工作流阶段由控制器管理
- **Needs / input modes**：`无独立业务 need`；controller-stage[controller-stage]
- **Outputs**：workflow-record workflow-stage.v1 @ controller-owned record
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对版本、输入输出绑定及阶段回执；不单独判定研究通过。；`not_tested`；SHA-256 `f9acc2ef9d202fdb8d5a23cbc51a04fc9811791c83298f24b2016d96900ba095`。

### `scripts/tools/research_rfc0006.py`

- **Category / scope / role**：`workflow-tools-rfc0006` / `tools` / `internal`；target：`通用/未限定`。
- **职责与触发**：RFC-0006: canonical red-team prompt/audit, R+1 reread chain, managed manuscript and delivery preflight.；仅在所属工作流阶段由控制器管理
- **Needs / input modes**：`无独立业务 need`；controller-stage[controller-stage]
- **Outputs**：workflow-record workflow-stage.v1 @ controller-owned record
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：核对版本、输入输出绑定及阶段回执；不单独判定研究通过。；`not_tested`；SHA-256 `7605dc6e10027718f739a7086e93522ee77777ee24ab1db2f6cc7cc0f70f52fa`。

## maintenance（6）

### `capabilities/plan.py`

- **Category / scope / role**：`maintenance-plan-py-plan` / `package` / `maintenance`；target：`通用/未限定`。
- **职责与触发**：Offline capability routing. Never imports or starts the scripts being inspected.；仅在安装、同步、维护或离线自检时使用
- **Needs / input modes**：`无独立业务 need`；explicit-maintenance[maintenance-request]
- **Outputs**：maintenance-report maintenance.v1 @ stdout or output directory
- **Dependencies**：`agent_wholly_reach/portable_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：检查依赖与版本差异，不作业务验证。；`not_tested`；SHA-256 `51d1dfae8d050976ed96dc6cfa087ade62414bc2087061a478dd587f56831215`。

### `bootstrap.ps1`

- **Category / scope / role**：`maintenance-root-bootstrap` / `package` / `maintenance`；target：`通用/未限定`。
- **职责与触发**：默认离线检查；按明确选项安装依赖或调用运行时安装器。；仅在安装、同步、维护或离线自检时使用
- **Needs / input modes**：`无独立业务 need`；explicit-maintenance[maintenance-request]
- **Outputs**：maintenance-report maintenance.v1 @ stdout or output directory
- **Dependencies**：`capabilities/plan.py；setup_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：检查依赖与版本差异，不作业务验证。；`not_tested`；SHA-256 `c9b0ce51558411bb81e6c7f2ac4033248c19a90c85520abc39670e01ace822c9`。

### `bootstrap.sh`

- **Category / scope / role**：`maintenance-root-bootstrap` / `package` / `maintenance`；target：`通用/未限定`。
- **职责与触发**：默认离线检查；按明确选项安装依赖或调用运行时安装器。；仅在安装、同步、维护或离线自检时使用
- **Needs / input modes**：`无独立业务 need`；explicit-maintenance[maintenance-request]
- **Outputs**：maintenance-report maintenance.v1 @ stdout or output directory
- **Dependencies**：`capabilities/plan.py；setup_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：检查依赖与版本差异，不作业务验证。；`not_tested`；SHA-256 `cbcfc1ece9b59aea89ef42ae9827f4789d0a19cd49dbb4f5d7a67d6a9c6d5358`。

### `setup_runtime.py`

- **Category / scope / role**：`maintenance-root-setup-runtime` / `package` / `maintenance`；target：`通用/未限定`。
- **职责与触发**：Offline runtime discovery by default; opt in to verified yt-dlp or a legacy Windows x64 pack.；仅在安装、同步、维护或离线自检时使用
- **Needs / input modes**：`无独立业务 need`；explicit-maintenance[maintenance-request]
- **Outputs**：maintenance-report maintenance.v1 @ stdout or output directory
- **Dependencies**：`agent_wholly_reach/portable_runtime.py`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：Check selected architecture, SHA-256 and optional components independently.；`not_tested`；SHA-256 `86db49efdfbac6a9533740ecdac7c8a20fc57aac7ea15455753057e9ea74523d`。

### `scripts/setup_antibot_runtimes.py`

- **Category / scope / role**：`maintenance-scripts-setup-antibot-runtimes-py` / `root` / `maintenance`；target：`通用/未限定`。
- **职责与触发**：Inspect/install the optional anti-bot runtime (Xvfb, Patchright Chromium, nodriver, scrapper-tool).；仅在安装、同步、维护或离线自检时使用
- **Needs / input modes**：`无独立业务 need`；explicit-maintenance[maintenance-request]
- **Outputs**：maintenance-report maintenance.v1 @ stdout or output directory
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：--check validates pinned package versions, browser revision and Xvfb presence; --install fetches only missing items.；`not_tested`；SHA-256 `8aff351218dd3dbeb48f716681203ab777436ef8d6fde583c60e60c5ad4399ea`。

### `scripts/setup_crawler_runtimes.py`

- **Category / scope / role**：`maintenance-setup-crawler-runtimes-py-setup-crawler-runtimes` / `root` / `maintenance`；target：`通用/未限定`。
- **职责与触发**：Offline verification of the self-contained 7-tool web-crawler runtime (DRL canonical vendor).；仅在安装、同步、维护或离线自检时使用
- **Needs / input modes**：`无独立业务 need`；explicit-maintenance[maintenance-request]
- **Outputs**：maintenance-report maintenance.v1 @ stdout or output directory
- **Dependencies**：`无本地脚本依赖`；exclusive group：`无`
- **Exclude facts**：`无专属排除；通用边界仍作用于联网卡`；local_only：`true
- **Failure branches**：input: Controller blocks this stage and reports missing prerequisites.；boundary: Preserve the failed stage and stop dependent controller stages.；runtime: Fail the owning stage with exit code and typed error; no success receipt.；empty: Report no stage output; do not advance the lifecycle.；partial: Preserve partial artifacts and leave the stage uncommitted.；not_applicable: This role is not an independent business candidate; keep it in its parent, diagnostic, review or maintenance flow.
- **验收 / history**：检查依赖与版本差异，不作业务验证。；`version_changed`；SHA-256 `4681dbe274a231ae10e849ee86b65ea2d3f9951bb585172c06ffbc858da99ddd`。
