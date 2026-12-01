reddit -> deep-research-loop 1.6.145: Arctic Shift tree default 25000 plus credential-free proxy; live 1y10ss6 484 roots / 2469 nodes / depth 14, complete=false.
wechat_channels -> deep-research-loop 1.6.145: anonymous finder-preview probe found no comment API; comment control hands off to WeixinJSBridge/openFinderView, complete=false.

douban -> deep-research-loop 1.6.90 bare topic URLs are resolved through the public explore page to the canonical _spm_id link when present; live sample 38 replies, complete=false.
youtube -> deep-research-loop 1.6.89 comment union can merge Invidious parent/child nodes by comment id, rejects mismatched video ids, and stays complete=false.
bilibili -> deep-research-loop 1.6.88 dynamic tree --page-sizes 20,49 unions two anonymous root windows; live union 1162 nodes against a 1200 hint, complete=false.
xiaohongshu -> deep-research-loop 1.6.87 rednote signed guest API reads 10 roots + 50/37 child replies on two fresh public notes; an empty next page with has_more=true is an anonymous window boundary, not full coverage.
tieba -> deep-research-loop 1.6.86 aiotieba defaults 10 pages x 30 floors follow has_more to the public end; live thread 10834691961 193 floors + 54 children in 7 pages, complete=false.

bilibili_dynamic_reply_tree -> deep-research-loop 1.6.85: bounded empty-page continuation on root sorts; live dynamic 1270116370284019812 1161 nodes / 593 edges against 1199 hint, complete=false.

tumblr_reply_union -> deep-research-loop 1.6.84 research_tumblr_reply_union.py: exact author/text/timestamp join of canonical notes and first-party thread replies; live 254 unique replies and 36 resolved parent edges from 235+86 with 67 overlaps, complete=false.

youtube_invidious_tree -> deep-research-loop 1.6.83: follows root-page and per-parent reply continuations from public Invidious over Jina; live dQw4w9WgXcQ 359 nodes / 239 edges, 429 stops further requests, continuations redacted, complete=false.

bilibili_danmaku_meta -> deep-research-loop 1.6.82: decodes #VOTE#/#GRADE# payloads and expression text from anonymous dm/web/view protobuf; live vote question, three option counts and grade 8.4 retained, BAS pointer 0, complete=false.

reddit_arctic_window -> deep-research-loop 1.6.81 research_reddit_arctic_window.py: Arctic Shift after/before Unix timestamp windows with one-second overlap; live 1xtzyoo 9042 -> 9059 unique comments (+17), gzip receipts and SHA-256 retained, complete=false.

# 能力矩阵

| 平台 | 可匿名取得 | 明确边界 |
|---|---|---|
| X | 公开搜索、账号时间线、单帖、thread、conversation；Nitter 公共镜像 HTML/RSS 与游标翻页 | 关注流和受保护推文需账号；镜像有界，429/真人检查即停 |
| YouTube | 搜索、元数据、字幕、有界评论与回复 | 完整树需按预算分页 |
| B站 | 搜索、视频、热评、有界子回复 | 完整树不保证 |
| 微博 | 热榜、hotflow、旧版分页、PC AJAX 双排序、有界子回复 | 平台总数仍远大于匿名窗口 |
| 小红书 | 正文、公开评论样本、临时浏览器 DOM | 完整评论树需登录或授权服务 |
| TikTok | 元数据、公开评论与有界回复；原生评论失败时可走 Tikwm 公开镜像 | 出口地区影响可达性；镜像不提供完整回复树 |
| Tumblr | RSS、SSR 正文、第一方 v1 公开正文回退、指标、转发链 | `/post/<id>` 可能真人验证；私密内容不在范围 |
| Instagram | 匿名 Relay 游标分页（实测 2462 条评论/141 页）、SSR/yt-dlp 有界样本、公开 embed 元数据 | 匿名游标窗口结束后与平台提示仍有巨大差额；完整树和登录态内容不在范围；embed 不含评论 |
| Facebook | 公开搜索、帖子预览、匿名移动页正文与可见回复展开 | 完整反应/评论不保证；mbasic 跳登录 |
| 抖音 | 视频页正文与指标；匿名浏览器可读有界主评论 | 子回复匿名探测超时；不伪造完整树 |
| Reddit | 公开 JSON，失败后回退 Agent Reach 公开网页读取；授权归档树 | 有界样本，完整树不保证 |

计数只作线索；`comments_returned`、`replies_returned`、`complete=false` 必须分开登记。

## 0.3.0 新增渠道

- `bilibili_wbi roots` → `research_bilibili_wbi_comments.py`：公开 WBI 签名根评论分页，实测 5 页 99 条。
- `reddit_archive tree` → `research_reddit_archive.py`：Arctic Shift 匿名公开归档评论树，实测 42 条/6 层。
- `facebook_cli post comments reactions` → `research_facebook_cli.py`：包内 `fb` 0.3.0，tier 0、无 Cookie；实测正文、七类反应、10 条评论。
- `tumblr_resolve resolve` → `research_tumblr_resolve.py`：裸 `/post/<id>` 经公开索引解析到博客后读 SSR。
- TikTok/Tumblr/YouTube/微博/抖音的既有渠道已按本轮实测更新，所有评论仍标 `complete=false`。

## 0.3.59 Reddit 分支按量优先

- `reddit_gql` 依赖的 deep-research-loop 1.5.73 在顶层 sentinel 之后按公开 `more.count` 从大到小读取评论分支。默认 150 页下同一帖从 6007 提升到 6941 条唯一评论，仍 `complete=false`，无凭据落盘。

## 0.3.56 Nitter 深分页默认

- `nitter` 依赖的 deep-research-loop 1.5.72 把默认页数从 3 提到 20。公开查询 `OpenAI` 从 78 个唯一推文 ID 提升到 488 个，仍 `complete=false`；429/机器人检查即停，不轮换身份。

## 0.3.55 TikTok 深分页默认

- `tiktok` 依赖的 deep-research-loop 1.5.71 把根评论默认预算改为 `--pages 100 --total-limit 4000`。同一视频从 49 条提升到 2418 条根评论（提示 2750，仍 `complete=false`）。匿名公开镜像，不登录、不读 profile。

## 0.3.54 X 公共深分页

- `x` 依赖的 deep-research-loop 1.5.70 把 timeline/conversation 的默认 `--pages` 从 1 提到 20。同一公开会话从 5 页 62 条提升到 20 页 110 条回复，50 页无增益；仍是有界匿名窗口，complete=false。

## 0.3.53 微博回复游标

- `weibo` 依赖的 deep-research-loop 1.5.69 在 PC AJAX 回复接口用批次最后一条回复 ID 推进分页，响应自带 `max_id` 会得到空页。同一根评从首页 10 条提升到 31 条新增回复（提示 70，去重后仍 `complete=false`）。默认 `--ajax-reply-pages 10`，匿名访客会话只在内存。

## 0.3.52 TikTok 回复游标

- `tiktok` 依赖的 deep-research-loop 1.5.68 在公开 TikWM 镜像上跟随回复游标，不再因 `hasMore=false` 提前停止；`--reply-pages` 默认 10。同一根评从 9 条提升到 17 条唯一回复（提示 20，镜像跨页重复，仍 `complete=false`）。匿名、无 Cookie/profile。

## 0.3.51 默认预算

- `reddit_gql` 依赖的 deep-research-loop 1.5.67 把默认预算从 40 页提到 150 页 / 20000 节点：同一帖 6007 条唯一评论，350 页深跑 7006 条（提示 9045）。仍 `complete=false`。

## 0.3.50 新增渠道

- `reddit_gql comments|search` → deep-research-loop 1.5.66 `research_reddit_gql.py`：匿名 Android application-only GraphQL，顶层 `depth=0` sentinel 游标优先于评论分支游标。同一帖默认 40 页从 1399 提升到 2165 条唯一评论（提示 9045，仍是有界样本）。回执含 `cursor_strategy`、`sentinel_pages`、`branch_pages`；token/loid 只在内存，无 Cookie、profile 或令牌落盘。

## 0.3.49 新增渠道

- `instagram_http_ssr` → deep-research-loop 1.6.91 `research_instagram_http_comments.py`：普通浏览器请求头直接 GET 公开帖，解析登出态 Relay `comments_connection`，无需启动浏览器；线上 10 条真实评论并保留原始 HTML SHA-256。匿名 GraphQL 游标 POST 仍是登录外壳，样本 `complete=false`。
- `instagram_anon` → deep-research-loop 1.5.65 `research_instagram_anon_comments.py`：在全新非持久匿名浏览器上下文复用页面自身生成的请求元数据（只在内存），跟随公开 `comments_connection` 游标分页。同一帖 141 页 2462 条唯一评论，自然到达 `CURSOR_EXHAUSTED`；旧 `query_hash`/embed/`/api/v1` 路线分别 401、无评论节点、跳登录。无 Cookie、令牌落盘或 profile。

## 0.3.61 Tumblr v1 正文回退

- `tumblr_readv1` → `research_tumblr_readv1.py`：规范 `<blog>/<post_id>` 可用第一方 `/api/read/json?id=<id>&num=1` 直接取正文，线上 27864 字符、note 提示 101；无登录、API key、Cookie 或浏览器 profile，`complete=false`，不含完整回复树。
- 未封装候选：IGWatcher 冷却后仍 403；Random Giveaway Picker 只读到 93 条主评且子回复为空。

## 0.3.61 X guest 时间线与 Reddit 排序并集

`x_guest_timeline` 调用 `research_x_guest_gql.py`，guest token 只在内存，公开账号时间线可用；`SearchTimeline` 仍 404，关注流和受保护内容不在范围。

`reddit_sort_union` 调用 `research_reddit_gql.py --sorts NEW,CONFIDENCE`，按评论 ID 合并两个有界匿名排序窗口。实测并集 8331 条，提示约 9064，仍 `complete=false`。

## 0.3.62 X guest 单帖与 Instagram 深评

`agent-wholly-reach run x_guest_tweet --mode tweet --post-id <id> --output-dir <dir> [--proxy http://host:port]` 调用 `research_x_guest_gql.py` 的 `TweetResultByRestId`。guest token 与公开 bearer 只存内存；必须补齐站点公开 Relay 功能变量，否则接口返回 422。线上测试帖 2122750124543926515 读到 239 字正文。

`instagram_igwatcher_replies` 从早期 403 恢复，深跑读到 229 条主评论和 19 条回复，停止原因为 `cursor_exhausted`。两条路线都不读取用户 Cookie、登录态或浏览器 profile，不做验证码通过，结果都不标记为全量。

## 0.3.63 匿名回执并集

`instagram_comment_union` 和 `reddit_receipt_union` 只读取本地公开回执，按评论 ID 去重并保留每个节点的来源列表。Instagram 线上并集为 2510 个节点，Reddit 六排序并集为 8744/9072 条评论；两者都不是全量树，也不读取 Cookie、登录态或浏览器 profile。

## 0.3.64 微博匿名回执并集

`weibo_receipt_union` 摊平不同 `ajax_max_id_type` 的匿名回执，按评论 ID 去重，保留每个节点的来源列表；线上同帖 11674 个唯一节点（11013 根 + 661 回复），提示 13646，仍 `complete=false`。抖音匿名 reply 接口由页面自身发起仍返回 200/0 字节，因此只保留内嵌 `reply_comment`。

## 0.3.65 匿名边界

微博 max_id_type 2-9、X 公开搜索端点、免费网页 viewer 的脚本调用、抖音第三方回复 API 都已实测为不可用或需要凭据；保留有界公开回执路线，不把这些入口算作已解决。

## 0.3.66 微博 PC 匿名搜索

`weibo_pc_search` 用内存访客会话读取 `weibo.com/ajax/statuses/search`，合并默认/热门/时间窗口；线上查询 404 条唯一帖子，提示 407，仍 `complete=false`。

## 0.3.67 B站 WBI 匿名搜索

`bilibili_wbi_search` 用站点 nav 密钥签名公开搜索接口；线上 426 条唯一视频，提示 427，仍 `complete=false`，未签名端点 412。

## 0.3.68 B站 voucher 边界

B站搜索返回 `data.v_voucher` 时记为 `anti_bot_challenge` 并停止，不绕验证码。Reddit 官方 JSON、Tumblr 裸短链和小红书 SSR 本轮未发现新匿名入口。

## 0.3.69 TikTok 回复树与包内 CLI

按公开 reply_total 批量展开 TikTok 回复；包内 Apache-2.0 tt.exe 只用于 SSR 视频元数据，退出码 4 记为 WAF 挑战并停止。X 搜索与 Instagram 原生评论仍是无登录边界。

## 0.3.70 Facebook 公开回复样本

公共阅读器可匿名读到有界根评论和 reply_comment_id 回复；签名参数在保存前删除，读者不可用与登录跳转分别记录，complete=false。

## 0.3.71 Instagram 阅读器评论并集

公共阅读器的三个渲染按 comment id 去重，可作为 Instagram 评论并集的第三个有界来源；评论 permalink 仍需登录，不声称完整回复树。

## 0.3.72 Reddit 与 YouTube 深度

Arctic Shift 完整树可与 GQL 排序并集，但必须先归一 t1_ 前缀；YouTube 400 页读到 803/804 后 continuation 耗尽，仍为有界样本。

## 0.3.73 抖音评论窗口并集

匿名浏览器窗口按 cid 合并可得到更多主评；子回复端点仍不可读，提示数不代表覆盖。

## 0.3.74 微博/Reddit 匿名边界

微博 fetch_level 2/3 没有新增匿名回复；Reddit Redlib 首屏有界，续页遇反自动化挑战，cursor 重放只返回已知节点。

## 0.3.81 包内 x-cli 与 tiktok-cli

- `x_cli timeline|tweet|user|thread|replies` → `research_x_cli.py`：x-cli 0.5.0，guest tier 1 时间线/单帖；tier 2 搜索和首页明确阻断。签名 URL 只留路径。
- `tiktok_cli video|raw` → `research_tiktok_cli.py`：tiktok-cli 0.2.1，匿名 SSR 视频元数据。评论/回复 API 面若被 WAF 拒绝记为 `walled`，不重试、不导入登录态。
所有样本 `complete=false`。

## 0.3.82 X conversation 匿名回复

`x_twitterviewer replies|conversation|thread` → `research_x_twitterviewer.py`：公开 thread API 双排序翻页，实测 457 唯一回复 / 2214 提示；游标只在内存，不写入回执，`complete=false`。

## 0.3.85 TikWM 当前接口恢复

`research_tiktok_comments.py --mirror-first` 的公开 `POST /api/comment/list` 表单路线在东京出口读到 2419 根评与 177 回复，提示 2750/189，游标耗尽；不读登录态，`complete=false`。

## 0.3.84 X 匿名公开高级搜索

`x_twitterviewer search` 使用站点前端自身的 `/api/x/search` 字段与双排序游标翻页，实测 OpenAI 搜索 407 条唯一帖；游标只在内存，不写回执，样本 `complete=false`。不是登录关注流。

## 0.3.83 X 公开用户时间线

`x_twitterviewer timeline` 读取公开用户时间线，实测 OpenAI 44 页 723 条唯一帖文；游标不写盘，`complete=false`，不等于登录关注流。

- `youtube_invidious_direct_tree` → deep-research-loop 1.6.93 `research_youtube_invidious_direct_tree.py`：直连公共 Invidious JSON 评论端点，保留父子边；同题 724 节点/505 边，`complete=false`。

## 0.3.181 高德 POI 评论接口边界

`amap_review_gate` 读取公开 POI 页自身的评论 API 回执；匿名请求触发验证码时只记录边界，不绕验证码，不把其他地图评论写成高德原文。

## 0.3.182 京东评论签名接口边界

`jd_comment_gate` 观察公开商品页自身发出的签名评论接口；匿名出口频控或 403 时只记边界，不解签名、不换身份、不把搜索摘要冒充评论原文。

## 0.3.184 YouTube 显式边树形投影

把并集回执中已有的 parent_id/parent 投影成 children 结构；孤儿和环单列，不推断缺失边。
