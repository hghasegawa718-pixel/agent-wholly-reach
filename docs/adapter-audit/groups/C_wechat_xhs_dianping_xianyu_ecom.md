# C_wechat_xhs_dianping_xianyu_ecom 适配器组只读审计报告

- 清单：`_adapter-audit/groups/C_wechat_xhs_dianping_xianyu_ecom.txt`（41 个脚本）
- 源码根：`C:\Users\hghas\.codex\skills\deep-research-loop\scripts`
- 回执根：`C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\`
- 实测时间基准：所有「当前实测」均为 2026-12-27 Asia/Shanghai ISO 时间，取自上述回执目录中的 `run.json` / `stdout.txt` / `stderr.txt` / `*-result.json`，未引用历史案例；未重复跑已经成功验证的用例，只按源码补完报告。
- 命令惯例：下文可复制命令中 `SCRIPTS` 代指 `C:\Users\hghas\.codex\skills\deep-research-loop\scripts`，`RECEIPTS` 代指上述回执根；实际执行时可直接替换成绝对路径，或使用 `_run.py --slug <name> -- <command>` 记录回执。

## scripts/adapters/dianping/research_dianping_rank.py

- **类型**：大众点评必吃榜/必玩榜/必住榜公开榜单 SSR 状态读取器（匿名 HTTP 发现）。
- **能做什么**：抓取 `m.dianping.com/an/ranklist/...`，从 `window.__INITIAL_STATE__` 提取 `shopIds`（实测 157 个）与 `shopList` 行（店名、类目、区域、价格、评分、上榜年份、推荐理由、标签、图片 URL），保存原始 HTML 与状态 SHA-256 回执。
- **不能/边界**：只有榜单发现面；`shop/<id>` 与 `/shop/<id>/review` 对匿名客户端跳 `verify.meituan.com` / `mlogin.dianping.com`；每页只解出 10 行，`complete=false`；不读 cookie/token/登录态，不解验证码。
- **正确用法（必填 `--output-dir`）**：`python -X utf8 SCRIPTS\adapters\dianping\research_dianping_rank.py --output-dir RECEIPTS\research_dianping_rank --timeout 20`；可选 `--url`（默认 `https://m.dianping.com/an/ranklist/musteat2023/page/index?cityid=1&ranktype=3`，`ranktype` 3/9/10）、`--proxy`。输出目录若已有 `dianping-rank-result.json` 会返回 `output_directory_already_consumed`（rc=2）。
- **当前实测**：`2026-12-27T17:00:41.819404+08:00`–`17:00:43.121774+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\dianping\research_dianping_rank.py --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_dianping_rank --timeout 20`；status `ok`（rc=0）；关键输出 `{"schema": "research-dianping-rank-v1", "status": "ok", "shop_id_count": 157, "shop_rows": 10, "complete": false, "sha256": "6a196d85e8c874e28425f2514423f32c0a411581c8577a3b2458afd1aeda41bd"}`；回执 `research_dianping_rank/run.json`、`research_dianping_rank/dianping-rank-result.json`、`research_dianping_rank/initial-state.json`、`research_dianping_rank/ranklist.html`。
- **常见误判**：把 `shop_id_count=157` 当成已读 157 家店详情，实际只有 10 行；把榜单发现当成点评正文可读。
- **依赖**：Python 标准库 `_paths`；公开 `m.dianping.com` 页面。
- **建议组合**：与 `research_dianping_rank_pages.py` 扩行、与 `research_dianping_shop.py` 按 shop_id 补详情；点评正文只能走 `research_dianping_reviews_index.py` 索引摘要或 `research_dianping_review_boundary.py` 记边界。

## scripts/adapters/dianping/research_dianping_rank_pages.py

- **类型**：榜单 `start` 窗口分页并集器（匿名 HTTP）。
- **能做什么**：按 `--step` 遍历 `start=0..max_start`，解析每一页 `window.__INITIAL_STATE__`，按 `shop_id` 去重合并行，保存每页 HTML 与 SHA-256 回执。
- **不能/边界**：窗口是有界匿名样本且可能重叠；`shop_id_hint` 只是平台提示；无法进入店铺详情/评论；`complete=false`；`step` 须 1..100、`max_start` 须 0..2000。
- **正确用法（必填 `--output-dir`）**：`python -X utf8 SCRIPTS\adapters\dianping\research_dianping_rank_pages.py --output-dir RECEIPTS\research_dianping_rank_pages --step 10 --max-start 20 --timeout 12`；可选 `--url`、`--proxy`。
- **当前实测**：`2026-12-27T17:00:43.515743+08:00`–`17:00:45.451258+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\dianping\research_dianping_rank_pages.py --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_dianping_rank_pages --step 10 --max-start 20 --timeout 12`；status `failed`（rc=2）；关键输出 `{"schema": "research-dianping-rank-pages-v1", "status": "failed", "starts": 3, "shop_id_hint": null, "unique_ids_seen": 0, "unique_rows": 0, "complete": false}`，3 个 `rank-start-*.html` 已落盘但均未匹配 `__INITIAL_STATE__`；回执 `research_dianping_rank_pages/run.json`、`research_dianping_rank_pages/dianping-rank-pages-result.json`。
- **常见误判**：把 `starts=3` 解释为读了 3 页有效行；把失败当成参数错误而非页面形态变化（三个窗口全无状态块）。
- **依赖**：`research_dianping_rank.decode_state/rank_type`、`_paths`、Python 标准库。
- **建议组合**：以 `research_dianping_rank.py` 确认当前 URL 状态块格式后再翻页；失败时用其 `ranklist.html` 对照。

## scripts/adapters/dianping/research_dianping_review_boundary.py

- **类型**：大众点评 5 个匿名评论接口的边界取证器（`curl_cffi` Chrome 指纹）。
- **能做什么**：对 `mobile_review_page`、`mobile_ajax`、`pc_bizrev`、`mapi_reviews`、`outside_sifted` 各发一次匿名请求，记录 HTTP 状态、字节、SHA-256、JSON `code/message`，保存前 1024 字节头样本。
- **不能/边界**：不解析评论正文；签名浏览器请求需 session，属范围外；不读 cookie/凭证、不绕验证码、不自动重试；`complete=false`。
- **正确用法（必填 `--shop-id`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\dianping\research_dianping_review_boundary.py --shop-id 1000293082 --city-id 1 --output-dir RECEIPTS\research_dianping_review_boundary --timeout 8`；可选 `--proxy`。
- **当前实测**：`2026-12-27T17:00:45.856534+08:00`–`17:00:47.912499+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\dianping\research_dianping_review_boundary.py --shop-id 1000293082 --city-id 1 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_dianping_review_boundary --timeout 8`；status `ok`（rc=0，指边界取证完成）；关键输出 `{"schema": "research-dianping-review-boundary-v1", "shop_id": "1000293082", "rows": 5, "review_bodies_read": 0, "complete": false}`；细目：`mobile_review_page` 200/11129B 验证壳、`mobile_ajax` 200/2776B、`pc_bizrev` 404、`mapi_reviews` 200 但 `code=50001 找不到请求路径`、`outside_sifted` 403/552B；回执 `research_dianping_review_boundary/run.json`、`research_dianping_review_boundary/dianping-review-boundary-result.json` 及 5 个 `dianping-*-head.bin`。
- **常见误判**：`status=ok` 被误读为拿到评论；200 状态的验证壳/错误码被误读为有效评论数据。
- **依赖**：`curl_cffi`、`_paths`；`--shop-id`、`--city-id`（默认 1）。
- **建议组合**：与 `research_dianping_reviews_index.py` 形成「接口边界 + 搜索引擎索引」双证据链；与 `research_dianping_shop.py` 共享 shop_id。

## scripts/adapters/dianping/research_dianping_reviews_index.py

- **类型**：Yahoo 公开索引的点评评论摘要发现器（第三方索引回退）。
- **能做什么**：检索 `site:dianping.com/review <query>`，解码 Yahoo `/RU=` 跳转，只保留 `dianping.com/review/<id>` 行，输出 review_id、规范 URL、标题、索引片段（最多 900 字）。
- **不能/边界**：只是缓存/截断的索引摘要，不是实时完整评论页；Yahoo 可能限流，无重试无翻页；来源标记为 `yahoo_dianping_review_index`，`complete=false`。
- **正确用法（必填 `--query`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\dianping\research_dianping_reviews_index.py --query "上海 火锅" --limit 3 --output-dir RECEIPTS\research_dianping_reviews_index --timeout 20`。
- **当前实测**：`2026-12-27T17:00:49.110521+08:00`–`17:00:52.454547+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\dianping\research_dianping_reviews_index.py --query 上海 火锅 --limit 3 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_dianping_reviews_index --timeout 20`；status `ok`（rc=0，`http_status=200`）；关键输出 `{"schema": "research-dianping-reviews-index-v1", "status": "ok", "items_returned": 3}`；回执 `research_dianping_reviews_index/run.json`、`research_dianping_reviews_index/dianping-reviews-index-result.json`。
- **常见误判**：把索引 snippet 当成大众点评站内完整评论，或按 snippet 字数推断评论总数。
- **依赖**：`requests`、`bs4`。
- **建议组合**：与 `research_dianping_search.py`（360 索引）交叉验证 URL；配合 `research_dianping_review_boundary.py` 注明站内正文不可达。

## scripts/adapters/dianping/research_dianping_search.py

- **类型**：360 搜索公开索引的点评店铺/评论/发现 URL 发现器。
- **能做什么**：检索 `site:dianping.com <query>`，解析 `li.res-list`，抽取 `/shop/|/review/|/discovery/` 链接与标题/摘要并规范化 URL。
- **不能/边界**：第三方索引排序而非点评站内搜索；`review` 正文仍需登录；`discovery` 是用户帖不是店铺页；无登录、无 cookie；`complete=false`。
- **正确用法（必填 `--query`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\dianping\research_dianping_search.py --query "上海 火锅" --limit 3 --output-dir RECEIPTS\research_dianping_search --timeout 20`。
- **当前实测**：`2026-12-27T17:00:52.687915+08:00`–`17:00:53.639929+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\dianping\research_dianping_search.py --query 上海 火锅 --limit 3 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_dianping_search --timeout 20`；status `empty`（rc=2，`http_status=200`，`stop_reason=EMPTY`）；关键输出 `{"schema": "research-dianping-search-v1", "status": "empty", "items_returned": 0}`；回执 `research_dianping_search/run.json`、`research_dianping_search/dianping-search-result.json`（含 `raw_sha256=dc9d5f87...`）。
- **常见误判**：`http_status=200` 被当成有结果；`status=empty` 与平台封禁混淆（本例 `error=null`，是解析器未匹配到结果行）。
- **依赖**：`requests` 可缺（走 `urllib`）、`bs4`；Python 标准库。
- **建议组合**：与 `research_dianping_reviews_index.py` 互为备选索引；命中 shop id 后交给 `research_dianping_shop.py`。

## scripts/adapters/dianping/research_dianping_shop.py

- **类型**：大众点评移动店铺详情页公开信息解析器（匿名 HTTP）。
- **能做什么**：抓 `m.dianping.com/shop/<id>`，从 `window.__xhrCache__` 中优先取 `mapi/base/unify/shop.bin`，输出店名、类目、区域、均价、评分、单项分、地址、榜单元信息、营业时间/状态、图片与视频数；若传字母 UUID 且返回数字 ID，会自动二次抓数字页补全。
- **不能/边界**：只含店铺信息，不含评论正文（`reviews_available=false`）；评论页跳 `mlogin`；`complete=false`；不读 cookie。
- **正确用法（必填 `--output-dir`，`--shop-id` 或 `--url` 二选一）**：`python -X utf8 SCRIPTS\adapters\dianping\research_dianping_shop.py --shop-id 1000293082 --output-dir RECEIPTS\research_dianping_shop --timeout 20`；可选 `--url`。
- **当前实测**：`2026-12-27T17:00:54.029237+08:00`–`17:00:55.908956+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\dianping\research_dianping_shop.py --shop-id 1000293082 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_dianping_shop --timeout 20`；status `ok`（rc=0，`login_required=false`）；关键输出 `{"name": "菰城宴·大锅红烧羊肉面", "category": "面馆", "region": "肇嘉浜路/中山医院", "avg_price": 49, "rating": "4.4", "rank_title": "2026年上榜餐厅", "reviews_available": false}`，`http_status=200`、237841B；回执 `research_dianping_shop/run.json`、`research_dianping_shop/dianping-shop-result.json`。
- **常见误判**：把 `shop.bin` 里的评分/图片数当成评论覆盖；把字母 UUID 页的简化 `shopinfo` 当成完整店铺信息（脚本会自动补抓数字 ID）。
- **依赖**：`requests`（可缺时回退 `urllib`）；Python 标准库。
- **建议组合**：接在 `research_dianping_rank.py` / `research_dianping_search.py` 后批量补详情；与 `research_dianping_review_boundary.py` 共享 `--shop-id`。

## scripts/adapters/jd/research_jd_comment_gate.py

- **类型**：京东商品评论匿名边界取证器（Playwright 浏览器桥观察页面自身请求）。
- **能做什么**：打开 `https://item.jd.com/<sku>.html`，捕获 `getLegoWareDetailComment` 等评论 API 请求及响应，将 `h5st/uuid/x-api-eid-token/t/loginType/build` 脱敏后落盘，按频控/登录页/403/公开响应分类。
- **不能/边界**：只观察匿名页面自发请求，不重放、不带身份轮换、不读 cookie/token/profile、不解挑战；`complete=false`；`--timeout` 须 30..180。
- **正确用法（必填 `--sku`（6..20 位数字）、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\jd\research_jd_comment_gate.py --sku 100012043978 --output-dir RECEIPTS\research_jd_comment_gate --timeout 40`；可选 `--proxy`（`http://host:port`）。
- **当前实测**：`2026-12-27T17:00:56.981897+08:00`–`17:01:17.004734+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\jd\research_jd_comment_gate.py --sku 100012043978 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_jd_comment_gate --timeout 40`；status `ok`（rc=0）；关键输出 `{"schema": "research-jd-comment-gate-v1", "status": "ok", "classification": "frequency_control_or_login_gate", "receipts": [{"http_status": null, "bytes": 0, "raw_file": "jd-comment-api-1.txt", "classification": "frequency_control_or_login_gate"}]}`；回执 `research_jd_comment_gate/run.json`、`research_jd_comment_gate/jd-comment-gate-result.json`、`research_jd_comment_gate/jd-comment-api-1.txt`。
- **常见误判**：`status=ok` 是取证成功，不是评论可读；空响应 `bytes=0` 是频控/登录边界，不能推断商品没有评论。
- **依赖**：Node.js + Playwright 浏览器桥（`research_tumblr_notes.bridge_path/node_executable/playwright_modules`）、`_paths`。
- **建议组合**：作为京东评论的独立边界证据，与大众点评/视频号边界脚本构成平台对照表。

## scripts/adapters/smzdm/research_smzdm_article.py

- **类型**：什么值得买文章页 SSR 评论解析器（匿名 HTTP）。
- **能做什么**：抓公开 `https://www.smzdm.com/p/<id>/`，从 SSR HTML 的 `<article class="comment-item|comment-reply-item" data-comment-id=...>` 提取根评论与可见回复、作者、时间、正文，保存原始 HTML 与 SHA-256。
- **不能/边界**：仅首屏 SSR 样本，不是全量讨论树；回复父 ID 按渲染顺序推断；不接受字母文章 ID（须数字 ID）；`--timeout` 须 10..120；输出目录已消费则 rc=2；`complete=false`。
- **正确用法（必填 `--output-dir`，`--article-id` 或 `--url` 二选一）**：`python -X utf8 SCRIPTS\adapters\smzdm\research_smzdm_article.py --article-id 188416877 --output-dir RECEIPTS\research_smzdm_article\retry_numeric\out --timeout 25`。
- **当前实测**：两次回执（同脚本、不同 ID）。① `2026-12-27T17:01:27.691982+08:00`–`17:01:28.571752+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\smzdm\research_smzdm_article.py --article-id apqv7447 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_smzdm_article --timeout 25`；status `failed`（rc=2），`{"schema": "research-smzdm-article-v1", "status": "failed", "comments_returned": 0}`；回执 `research_smzdm_article/run.json`、`research_smzdm_article/smzdm-article-result.json`。② `2026-12-27T17:02:03.548469+08:00`–`17:02:04.471722+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\smzdm\research_smzdm_article.py --article-id 188416877 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_smzdm_article\retry_numeric\out --timeout 25`；status `ok`（rc=0），`{"schema": "research-smzdm-article-v1", "status": "ok", "comments_returned": 6}`；回执 `research_smzdm_article/retry_numeric/run.json`、`research_smzdm_article/retry_numeric/out/smzdm-article-result.json`。
- **常见误判**：字母 ID（如 `apqv7447`）失败被当成全站拦截，实为文章 URL 形态不匹配；把 6 条 SSR 评论当全量。
- **依赖**：`_paths`、`requests` 或 `urllib`。
- **建议组合**：与 `research_smzdm_comments.py` 配对（数字 ID 用文章 SSR、字母 ID 用评论 API）；先 `research_smzdm_search.py` 找文章 ID。

## scripts/adapters/smzdm/research_smzdm_comments.py

- **类型**：什么值得买公开评论 API 分页器（根评论游标 + 逐根回复）。
- **能做什么**：访问 `zhiyou.smzdm.com/web/article/ajax_comment_list`，按 `channel_id`/`article_id` 游标翻根评论并逐根抓回复（limit<=50），保存每份原始 JSON 与 SHA-256；用 `total_root`、`child_total`、`total` 三项交叉校验 `coverage_closed`。
- **不能/边界**：匿名有界窗口，隐藏/折叠/删除评论无法恢复；`--max-pages`/`--max-reply-pages` 限制深度；`channel_id` 省略时从文章页探测（失败默认 6）；不读 cookie/profile。
- **正确用法（必填 `--output-dir`，`--url`/`--article-id` 二选一）**：`python -X utf8 SCRIPTS\adapters\smzdm\research_smzdm_comments.py --article-id apqv7447 --channel-id 6 --max-pages 1 --max-reply-pages 1 --output-dir RECEIPTS\research_smzdm_comments --timeout 15`。
- **当前实测**：`2026-12-27T17:01:28.896665+08:00`–`17:01:31.659544+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\smzdm\research_smzdm_comments.py --article-id apqv7447 --channel-id 6 --max-pages 1 --max-reply-pages 1 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_smzdm_comments --timeout 15`；status `ok`（rc 未标失败，`coverage_closed=false`）；关键输出 `{"schema": "research-smzdm-comments-v1", "article_id": "apqv7447", "channel_id": 6, "roots_read": 20, "root_hint": 835, "replies_read": 27, "reply_hint": 27, "root_pages": 1, "coverage_closed": false, "complete": false}`（`total_hint=903`，`nodes_read=47`）；回执 `research_smzdm_comments/run.json`、`research_smzdm_comments/smzdm-comments-result.json`、`research_smzdm_comments/raw/*.json`。
- **常见误判**：`replies_read == reply_hint`（27=27）被误当成全量覆盖；实际 `roots_read=20` 远小于 `root_hint=835`，且 `max-pages 1` 人为截断。
- **依赖**：Python 标准库、`_paths`；公开评论 API。
- **建议组合**：与 `research_smzdm_article.py` 同一 `article_id` 对照；覆盖未闭合时增大 `--max-pages`。

## scripts/adapters/smzdm/research_smzdm_search.py

- **类型**：什么值得买关键词搜索渲染器（CloakBrowser 无头 Chromium）。
- **能做什么**：用 CloakBrowser 打开 `search.smzdm.com/?c=home&s=<query>` 绕过 JS 探针壳，提取 `/p/|/article` 链接、标题、卡片元信息、价格提示与来源商城。
- **不能/边界**：只渲染 1 页、无翻页；价格提示可能是券后价需详情页核实；依赖本地 CloakBrowser venv（缺失时直接 `status=unavailable` / `CLOAKBROWSER_UNAVAILABLE`）；不读用户 cookie/profile；`complete=false`。
- **正确用法（必填 `--query`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\smzdm\research_smzdm_search.py --query "电饭煲" --limit 3 --output-dir RECEIPTS\research_smzdm_search --timeout 55`。
- **当前实测**：`2026-12-27T17:01:33.003449+08:00`–`17:01:49.546797+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\smzdm\research_smzdm_search.py --query 电饭煲 --limit 3 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_smzdm_search --timeout 55`；status `ok`（rc=0，`page_title=电饭煲_搜索_什么值得买`）；关键输出 `{"schema": "research-smzdm-search-v1", "status": "ok", "items_returned": 3}`；回执 `research_smzdm_search/run.json`、`research_smzdm_search/smzdm-search-result.json`。
- **常见误判**：把搜索结果价格提示当最终成交价；把 `complete=false` 当失败（实际已返回 3 条）。
- **依赖**：CloakBrowser Python venv（`CLOAKBROWSER_PYTHON` 或 `~/.agent-reach/tools/cloakbrowser/venv`）、`cloakbrowser` 包。
- **建议组合**：输出 `/p/<id>` 交给 `research_smzdm_article.py` / `research_smzdm_comments.py`。

## scripts/adapters/wechat/research_sogou_wechat.py

- **类型**：搜狗微信公开索引元数据读取器（适配 2026-12 `iweixin` RSC 结果卡）。
- **能做什么**：预热匿名搜狗会话抓取 `weixin.sogou.com/weixin?type=2&query=...`，解析 `iweixin_result_card` 的直链结果卡，输出 55 条结果、页面 SHA-256、最终 URL、是否触发挑战；`--probe-redirect` 可选探测跳转边界。
- **不能/边界**：仅搜索元数据与直链，不读公众号文章正文；不读用户 cookie/登录态；`complete=false`；页面形态已从旧版列表切到 `iweixin` 卡片，旧解析器会失效。
- **正确用法（必填 `--query`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\wechat\research_sogou_wechat.py --query "人工智能" --pages 1 --output-dir RECEIPTS\research_sogou_wechat --timeout 25`。
- **当前实测**：`2026-12-27T17:02:13.057820+08:00`–`17:02:16.545561+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\wechat\research_sogou_wechat.py --query 人工智能 --pages 1 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_sogou_wechat --timeout 25`；status `ok`（rc=0，`http_status=200`，`challenge_detected=false`，`route=iweixin_result_card`）；关键输出 `{"schema": "research-sogou-wechat-v1", "status": "ok", "results_returned": 55, "stop_reason": null, "pages": [{"page": 1, "rows": 55, "new": 55, "bytes": 622284, "final_url": "https://www.sogou.com/iweixin?tab=weixin_vertical&query=%E4%BA%BA%E5%B7%A5%E6%99%BA%E8%83%BD&s_from=input"}], "redirect_boundary": {"checked": false}}`；回执 `research_sogou_wechat/run.json`、`research_sogou_wechat/sogou-wechat-result.json`、`research_sogou_wechat/search-page-1.html`。
- **常见误判**：把 `results_returned=55` 当 55 篇文章正文；把 `final_url` 变更当失败（实为正常落到 `iweixin` 卡页）；未开 `--probe-redirect` 时 `redirect_boundary.checked=false` 不代表直链已验证。
- **依赖**：`_paths`、Python 标准库（urllib）、公开搜狗微信页面。
- **建议组合**：命中文章链接后交 `research_wechat_mp_article.py` 读正文；与 `research_wechat_search.py` 对照（后者旧解析器在本轮返回空）。

## scripts/adapters/wechat/research_wechat_channels.py

- **类型**：视频号短链 feeds 匿名读取器（POST `post_feed`）。
- **能做什么**：接受 `https://weixin.qq.com/sph/<id>` 或裸 sph ID，匿名 POST 获取 feed 描述/元信息，保存响应字节与 SHA-256。
- **不能/边界**：只拿到 feed 描述文本（176 字符、1685B），不含评论列表；`complete=false`；不读 cookie/token、不保存签名媒体 URL、无自动重试。
- **正确用法（必填 `--target`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\wechat\research_wechat_channels.py --target AFWYoXF5Bw --output-dir RECEIPTS\research_wechat_channels --timeout 20`；可选 `--proxy`。
- **当前实测**：`2026-12-27T17:02:16.825697+08:00`–`17:02:17.878970+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\wechat\research_wechat_channels.py --target AFWYoXF5Bw --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_wechat_channels --timeout 20`；status `ok`（rc=0，`http_status=201`）；关键输出 `{"schema": "research-wechat-channels-feed-v1", "status": "ok", "bytes": 1685, "sha256": "4039f0431751ea7533a003ac180fb4434f29ec50e602c01a1f6305144e8bbb20", "chars": 176, "complete": false}`；回执 `research_wechat_channels/run.json`、`research_wechat_channels/wechat-channels-result.json`。
- **常见误判**：把 `status=ok` 当成视频号评论可读；把 HTTP 201 当错误。
- **依赖**：`_paths`、Python 标准库。
- **建议组合**：与 `research_wechat_channels_preview_api.py` 比较同一 `--target`；评论须走本地客户端桥 `research_wechat_channels_wxdl.py` / `..._wxdl_api.py`。

## scripts/adapters/wechat/research_wechat_channels_preview_api.py

- **类型**：视频号 `finder-preview` 匿名 API 元数据/评论边界探针。
- **能做什么**：调 `finder-preview/api/feed/get_feed_info` 读 feed 元信息、`comment_count_hint`，在 `--probe-comments` 下探测匿名评论接口能力，脱敏 `_rid` 等签名值并落盘。
- **不能/边界**：评论由 `WeixinJSBridge.openFinderView` 交给原生客户端，匿名预览 API 只暴露 `getFeedInfo`/`getProfileInfo`；实测 `request_status=201`、`metadata_read=true`、`comment_count_hint="0"`、`target_has_no_comments_hint=true`、`handoff_found=true`、`comment_rows=0`、`complete=false`。
- **正确用法（必填 `--target`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\wechat\research_wechat_channels_preview_api.py --target AFWYoXF5Bw --output-dir RECEIPTS\research_wechat_channels_preview_api --timeout 15 --probe-comments --max-probes 2`；可选 `--proxy`、`--max-probes`（默认 11）。
- **当前实测**：`2026-12-27T17:02:18.615841+08:00`–`17:02:20.458838+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\wechat\research_wechat_channels_preview_api.py --target AFWYoXF5Bw --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_wechat_channels_preview_api --timeout 15 --probe-comments --max-probes 2`；status `ok`（rc=0）；关键输出 `{"schema": "research-wechat-channels-preview-api-v1", "target_id": "AFWYoXF5Bw", "complete": false, "request_status": 201, "metadata_read": true, "comment_count_hint": "0", "target_has_no_comments_hint": true, "handoff_found": true, "comment_rows": 0}`；回执 `research_wechat_channels_preview_api/run.json`、`research_wechat_channels_preview_api/preview-api-result.json`。
- **常见误判**：`comment_count_hint="0"` 与 `handoff_found=true` 被误读为「该视频号确实没有评论」——更准确的结论是匿名预览 API 不提供评论列表；本目标恰好给出 0 提示。
- **依赖**：`_paths`、Python 标准库。
- **建议组合**：与 `research_wechat_channels_wxdl_api.py` 组成「匿名边界 → 用户授权本地 API」链路。

## scripts/adapters/wechat/research_wechat_channels_video_media.py

- **类型**：视频号媒体解析与帧/ASR 读取器（第三方解析 API + 本地 `research_media_full_read.py`）。
- **能做什么**：以 `--short-uri` 调 `https://api.bugpk.com/api/wxsph` 取视频直链与元数据，下载 MP4（限 `--max-filesize-mb`），再调 `research_media_full_read.py` 抽帧、OCR、字幕与 ASR 转录并落盘 SHA-256 回执；也可直接吃 `--parser-result` 文件。
- **不能/边界**：依赖第三方解析站可用性；解析签名直链会过期（只留 host 与 SHA-256）；抽帧/ASR 是有界样本、`complete=false`；不读 cookie/token/profile、不绕验证码。
- **正确用法（必填 `--output-dir`，`--short-uri` 或 `--parser-result` 二选一）**：`python -X utf8 SCRIPTS\adapters\wechat\research_wechat_channels_video_media.py --short-uri AYtCGrpUgl --max-filesize-mb 8 --frame-count 1 --asr-seconds 1 --timeout 25 --output-dir RECEIPTS\research_wechat_channels_video_media`。
- **当前实测**：`2026-12-27T17:15:11.423399+08:00`–`17:15:13.116227+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\wechat\research_wechat_channels_video_media.py --short-uri AYtCGrpUgl --max-filesize-mb 8 --frame-count 1 --asr-seconds 1 --timeout 25 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_wechat_channels_video_media`；status `failed`（rc=1）；关键输出 stderr `parser_no_media:None`；`parser-result.json` 为 `{"error": "所有兜底接口请求失败或返回无效格式", "Auther": "BugPk", "website": "https://api.bugpk.com/", "code": 503}`；回执 `research_wechat_channels_video_media/run.json`、`research_wechat_channels_video_media/stdout.txt`、`research_wechat_channels_video_media/stderr.txt`、`research_wechat_channels_video_media/parser-result.json`。
- **常见误判**：把 `parser_no_media:None` 当成 short-uri 无效，实际是上游 `api.bugpk.com` 返回 `code=503`；把失败当成脚本语法/参数缺失。
- **依赖**：`api.bugpk.com`、同目录 `research_media_full_read.py`、ffmpeg/ASR 环境（由 reader 负责）、`_paths`。
- **建议组合**：与 `research_wechat_channels.py` 的同一 sph ID 使用；上游恢复后重跑或提供手工 `--parser-result`。

## scripts/adapters/wechat/research_wechat_channels_wxdl.py

- **类型**：用户本地 `wx_channels_download` 客户端桥（v2.0）探测/评论读取器。
- **能做什么**：`probe` 子命令探测 `http://127.0.0.1:2022` 与 `:2026` 服务状态与版本；`comments` 子命令用 `--oid`/`--nid` 或 `--feed-url` 分页抓根评论与回复，`--with-replies` 展开二级；`setup` 输出用户侧安装指南；严格拒绝非本地 base。
- **不能/边界**：只连用户自己本机服务，需用户先启动 `wx_channels_download`；本轮服务未启动（`service_up=false`、`ready=false`）；不读平台 cookie/profile、不自动安装根证书或改系统代理。
- **正确用法（必填 `--output-dir`；`probe` 无额外必填，`comments` 需 `--oid`/`--nid` 或 `--feed-url`）**：`python -X utf8 SCRIPTS\adapters\wechat\research_wechat_channels_wxdl.py probe --output-dir RECEIPTS\research_wechat_channels_wxdl --timeout 2`；评论示例 `python -X utf8 SCRIPTS\adapters\wechat\research_wechat_channels_wxdl.py comments --oid O --nid N --with-replies --output-dir RECEIPTS\... --timeout 70`。
- **当前实测**：`2026-12-27T17:02:28.991886+08:00`–`17:02:37.509812+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\wechat\research_wechat_channels_wxdl.py probe --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_wechat_channels_wxdl --timeout 2`；status `ok`（rc=0，但 `service_up=false`）；关键输出 `{"schema": "research-wechat-channels-wxdl-v2.0", "ok": true, "access_mode": "user_client_bridge", "probed_at": "2026-12-27T09:02:37.453559+00:00", "service_up": false, "ready": false, "base": null, "results": [{"base": "http://127.0.0.1:2022", "up": false}, {"base": "http://127.0.0.1:2026", "up": false}], "hint": "service not running; see \`setup-guide\` (user-side steps only)"}`；回执 `research_wechat_channels_wxdl/run.json`、`research_wechat_channels_wxdl/stdout.txt`。
- **常见误判**：`ok=true` 被当成桥已就绪（实际只是 probe 自身执行成功）；把 `:2022/:2026` 与 `..._wxdl_api.py` 的 `:2020` 混为一谈。
- **依赖**：用户本机 `wx_channels_download` 服务（127.0.0.1:2022 或 :2026）、`_paths`。
- **建议组合**：先 `probe` 再 `setup`/`comments`；与 `research_wechat_channels_wxdl_api.py`（:2020）区分端口与授权模型。

## scripts/adapters/wechat/research_wechat_channels_wxdl_api.py

- **类型**：`wx_channels_download` 本地 API（默认 `127.0.0.1:2020`）评论读取器，需显式授权标记。
- **能做什么**：读 `/channels/feed_comment_list` 并归一化 `commentInfo`/`levelTwoComment` 为扁平行与父子边；支持 `--comment-id`、`--next-marker`、`--max-pages`；所有回执标记 `authorized=true`。
- **不能/边界**：前置条件包括微信桌面客户端打开目标视频号、用户本人批准根证书安装与系统代理改动、本地 API 可达；缺 `--authorize-local-api` 时直接拒跑（`NEED_AUTHORIZATION`）；不读平台 cookie/不打印本地 API token。
- **正确用法（必填 `--oid`、`--nid`、`--output-dir`；授权模式另加 `--authorize-local-api`）**：`python -X utf8 SCRIPTS\adapters\wechat\research_wechat_channels_wxdl_api.py --oid O --nid N --output-dir RECEIPTS\research_wechat_channels_wxdl_api_noauth`。
- **当前实测**：`2026-12-27T17:02:37.829640+08:00`–`17:02:38.345905+08:00`；方式 LIVE（CLI 守卫）；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\wechat\research_wechat_channels_wxdl_api.py --oid O --nid N --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_wechat_channels_wxdl_api_noauth`；status `failed`（rc=2）；关键输出 `{"ok": false, "error": {"code": "NEED_AUTHORIZATION", "hint": "wx_channels_download installs a root certificate and changes the system proxy. Re-run with --authorize-local-api only after you personally approved both."}}`；回执 `research_wechat_channels_wxdl_api/run.json`、`research_wechat_channels_wxdl_api/stdout.txt`。
- **常见误判**：把 `NEED_AUTHORIZATION` 当网络不通；把 `--oid O --nid N` 占位符当真实 ID 运行授权模式。
- **依赖**：用户本机 `wx_channels_download`（:2020）、微信桌面客户端、`--authorize-local-api`、`_paths`。
- **建议组合**：与 `research_wechat_channels_preview_api.py` 的匿名失败证据配对，形成「匿名不可达 → 用户授权桥」说明。

## scripts/adapters/wechat/research_wechat_comment_jina.py

- **类型**：经公共 Jina Reader 探测微信文章 `appmsg_comment` 端点的边界取证器。
- **能做什么**：校验 `--endpoint-url` 为 `mp.weixin.qq.com/mp/appmsg_comment` 且 `action=getcomment`，经 Jina Reader 抓取，解析 `base_resp` 等 JSON/JSONP 结构并保存 reader 原文与 SHA-256。
- **不能/边界**：本轮 `transport=fetched`、`parsed=unparseable`、`complete=false`，未产出评论；不提供 session/cookie、不绕登录；`--endpoint-url` 必填且必须带 `getcomment` action。
- **正确用法（必填 `--endpoint-url`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\wechat\research_wechat_comment_jina.py --endpoint-url "https://mp.weixin.qq.com/mp/appmsg_comment?action=getcomment&__biz=Mzg5Mjc3MjA5Nw==&appmsgid=2247495239&idx=1&comment_id=4520446507472535553&offset=0&limit=20" --output-dir RECEIPTS\research_wechat_comment_jina --timeout 45`。
- **当前实测**：`2026-12-27T17:15:17.250732+08:00`–`17:15:19.814640+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\wechat\research_wechat_comment_jina.py --endpoint-url https://mp.weixin.qq.com/mp/appmsg_comment?action=getcomment&__biz=Mzg5Mjc3MjA5Nw==&appmsgid=2247495239&idx=1&comment_id=4520446507472535553&offset=0&limit=20 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_wechat_comment_jina --timeout 45`；status `ok`（rc=0，取证完成但不可解析）；关键输出 `{"schema": "research-wechat-comment-jina-v1", "action": "getcomment", "transport": "fetched", "parsed": "unparseable", "no_session": null, "complete": false}`；回执 `research_wechat_comment_jina/run.json`、`research_wechat_comment_jina/wechat-comment-jina-result.json`、`research_wechat_comment_jina/reader-comment.txt`。
- **常见误判**：把 Jina 抓到内容（`transport=fetched`）当成评论可读；`parsed=unparseable` 才是结论。
- **依赖**：公共 Jina Reader、网络可达性、`_paths`。
- **建议组合**：与 `research_wechat_comment_token_variants.py`、`research_wechat_mp_comments.py` 三组证据共同说明微信评论匿名边界。

## scripts/adapters/wechat/research_wechat_comment_token_variants.py

- **类型**：微信 `appmsg_comment` 空 token 变体边界取证器。
- **能做什么**：从公开文章 HTML 提取 `__biz/appmsgid/idx/comment_id`，显式带空的 `pass_ticket`/`appmsg_token` 发两组 `getcomment` 查询，记录 ret/errmsg/cookie_count 与响应哈希；不持久化 token 值。
- **不能/边界**：断言 `--output-dir` 不存在（存在即 `AssertionError: output_directory_already_consumed`）；只记录边界，`complete=false`、评论数为 0；不读 cookie/profile、不绕验证码。
- **正确用法（必填 `--url`、`--output-dir`，输出目录必须全新）**：`python -X utf8 SCRIPTS\adapters\wechat\research_wechat_comment_token_variants.py --url https://mp.weixin.qq.com/s/hz9JXtJeUPRfUGzfD-pZuA --output-dir RECEIPTS\research_wechat_comment_token_variants\r2\out --timeout 20`。
- **当前实测**：两次回执。① `2026-12-27T17:15:20.128002+08:00`–`17:15:20.625124+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\wechat\research_wechat_comment_token_variants.py --url https://mp.weixin.qq.com/s/hz9JXtJeUPRfUGzfD-pZuA --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_wechat_comment_token_variants --timeout 20`；status `failed`（rc=1）；关键输出 stderr `AssertionError: output_directory_already_consumed`；回执 `research_wechat_comment_token_variants/run.json`、`.../stderr.txt`。② `2026-12-27T17:16:12.116781+08:00`–`17:16:15.971633+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\wechat\research_wechat_comment_token_variants.py --url https://mp.weixin.qq.com/s/hz9JXtJeUPRfUGzfD-pZuA --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_wechat_comment_token_variants\r2\out --timeout 20`；status `ok`（rc=0）；关键输出 `{"status": "ok", "variants": 2, "rets": [-3, -3], "complete": false}`；回执 `research_wechat_comment_token_variants/r2/run.json`、`.../r2/out/result.json`。
- **常见误判**：`status=ok` 被误读为取到评论（`rets=[-3,-3]` 为匿名拒绝）；复用已有输出目录触发断言被误判为接口变更。
- **依赖**：`_paths`、Python 标准库、公开微信文章页。
- **建议组合**：与 `research_wechat_mp_article.py`（提供文章 URL/参数）和 `research_wechat_comment_jina.py` 组合。

## scripts/adapters/wechat/research_wechat_index_body.py

- **类型**：搜狗微信索引 + 百度 `site:mp.weixin.qq.com` 文章正文/媒体 URL 解析器。
- **能做什么**：检索 Sogou WeChat 元数据与百度规范化跳转，解析文章正文文本和正文内公开媒体 URL（去掉 token 类查询参数），输出 `sogou_results/resolved_articles/articles_with_body/media_url_count`。
- **不能/边界**：依赖两处公开索引的当前可用性，本轮两路均归零；`--resolve` 控制解析预算；不读用户 cookie/token/profile、不解验证码、不轮换身份、无付费调用；`complete=false`。
- **正确用法（必填 `--query`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\wechat\research_wechat_index_body.py --query "人工智能" --pages 1 --baidu-pages 1 --resolve 2 --output-dir RECEIPTS\research_wechat_index_body --timeout 20`。
- **当前实测**：`2026-12-27T17:16:17.047937+08:00`–`17:16:19.198691+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\wechat\research_wechat_index_body.py --query 人工智能 --pages 1 --baidu-pages 1 --resolve 2 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_wechat_index_body --timeout 20`；status `failed`（rc=2）；关键输出 `{"schema": "research-wechat-index-body-v1", "status": "failed", "sogou_results": 0, "resolved_articles": 0, "articles_with_body": 0, "complete": false}`；回执 `research_wechat_index_body/run.json`、`research_wechat_index_body/wechat-index-body-result.json`。
- **常见误判**：拿同一时段 `research_sogou_wechat.py` 的 55 条结果推断本脚本应成功——两者解析器与请求形态不同（本脚本解析旧版搜狗列表）；把 `failed` 当成微信正文普遍不可达（此处是索引解析归零）。
- **依赖**：`requests`、`bs4`、`_paths`；Sogou WeChat 与 Baidu 公开索引。
- **建议组合**：与 `research_sogou_wechat.py` + `research_wechat_mp_article.py` 组成「索引发现 → 直链正文」替代链；为 `research_wechat_message_digest.py` 提供 `--from-index`/`--from-dir` 输入。

## scripts/adapters/wechat/research_wechat_message_digest.py

- **类型**：公众号「留言回复汇总」类公开文章摘录解析器（支持离线从索引回执解析）。
- **能做什么**：从文章正文解析编号「问/答」块（`digest_rows`）与整行引用读者留言（`quoted_rows`）；`--from-index <json>` 或 `--from-dir <dir>` 可从既有 `research_wechat_index_body` 回执离线解析，避免重复联网。
- **不能/边界**：只整理公众号自己公开发布的留言汇总文章，不是文章评论区 API；依赖上游能找到并解析出正文，本轮在线模式 `articles_read=0`、`digest_rows=0`；`complete=false`。
- **正确用法（必填 `--output-dir`；在线模式用 `--query`，离线用 `--from-index`/`--from-dir`）**：`python -X utf8 SCRIPTS\adapters\wechat\research_wechat_message_digest.py --query "公众号 文章 留言 回复汇总" --pages 1 --baidu-pages 1 --resolve 2 --output-dir RECEIPTS\research_wechat_message_digest --timeout 20`。
- **当前实测**：`2026-12-27T17:16:20.603910+08:00`–`17:16:22.540831+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\wechat\research_wechat_message_digest.py --query 公众号 文章 留言 回复汇总 --pages 1 --baidu-pages 1 --resolve 2 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_wechat_message_digest --timeout 20`；status `failed`（rc=2）；关键输出 `{"schema": "research-wechat-message-digest-v1", "status": "failed", "articles_read": 0, "digest_rows": 0, "complete": false}`；回执 `research_wechat_message_digest/run.json`、`research_wechat_message_digest/wechat-message-digest-result.json`。
- **常见误判**：把「留言回复汇总」当评论区抓取器；把零行当解析规则错误（实际是上游 `index_body` 未拿到正文）。
- **依赖**：`_paths`、`research_wechat_index_body` 检索/解析逻辑；可选本地回执 JSON/目录。
- **建议组合**：与 `research_wechat_index_body.py` 串联；若先通过 `research_wechat_mp_article.py` 取得正文，可用离线入口解析摘要。

## scripts/adapters/wechat/research_wechat_mp_article.py

- **类型**：微信公众号文章正文匿名读取器（标准库 HTMLParser）。
- **能做什么**：规范化 `mp.weixin.qq.com/s/<id>` 分享 URL，抓公开文章页并提取标题、正文纯文本、媒体信息与 SHA-256；实测单篇 5,490,087B HTML、30,711 字正文。
- **不能/边界**：仅公开 `/s/<id>` 正文，不含评论；可能遇到风控壳或安全检查页（`shell_detected`/`security_check_page`）；不读 cookie、不绕验证、无自动重试；`complete=false`。
- **正确用法（必填 `--url`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\wechat\research_wechat_mp_article.py --url https://mp.weixin.qq.com/s/hz9JXtJeUPRfUGzfD-pZuA --output-dir RECEIPTS\research_wechat_mp_article --timeout 25`。
- **当前实测**：`2026-12-27T17:02:22.303935+08:00`–`17:02:24.714174+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\wechat\research_wechat_mp_article.py --url https://mp.weixin.qq.com/s/hz9JXtJeUPRfUGzfD-pZuA --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_wechat_mp_article --timeout 25`；status `ok`（rc=0，`content_found=true`，`shell_detected=false`，`security_check_page=false`）；关键输出 `{"schema": "research-wechat-mp-article-v1", "status": "ok", "bytes": 5490087, "sha256": "65c38e51e9d8f01ce5cd69cf00a8c90ecc0b2ce5d3100695d83ebe60b9bfb496", "text_chars": 30711, "complete": false}`，标题「两万字长文，读懂人形机器人强化学习运动控制：42篇论文搭起的算法圣经」；回执 `research_wechat_mp_article/run.json`、`research_wechat_mp_article/wechat-mp-result.json`、`research_wechat_mp_article/article.html`（若落盘）。
- **常见误判**：把文章正文可读推论为评论可读；把 5.5MB HTML 大小当异常（含内嵌媒体/脚本）。
- **依赖**：`_paths`、Python 标准库（html.parser/urllib）。
- **建议组合**：与 `research_sogou_wechat.py` 的直链、`research_wechat_comment_token_variants.py` 的 `--url` 串联。

## scripts/adapters/wechat/research_wechat_mp_comments.py

- **类型**：微信公众号文章评论读取器（实验性，需用户提供 `wap_sid2` 会话）。
- **能做什么**：接受 `--cookie "wap_sid2=..."` 或 `AWR_SESSION_COOKIE` 环境变量，解析文章页 `__biz/mid/idx/sn/comment_id` 并调用 `appmsg_comment` 拉取 JSON/JSONP 评论；保存文章与响应回执。
- **不能/边界**：无会话时返回 `status=needs_auth`、`stop_reason=LOGIN_REQUIRED`（`experimental=true`）；不自行登录、不读浏览器 profile、不持久化凭证；`--output-dir` 若已存在 `wechat-mp-comments-result.json` 报 `output_directory_already_consumed`。
- **正确用法（必填 `--url`、`--output-dir`；真实拉评论还需 `--cookie`）**：`python -X utf8 SCRIPTS\adapters\wechat\research_wechat_mp_comments.py --url https://mp.weixin.qq.com/s/hz9JXtJeUPRfUGzfD-pZuA --output-dir RECEIPTS\research_wechat_mp_comments --timeout 20`（匿名边界取证）；授权模式追加 `--cookie "wap_sid2=..."`。
- **当前实测**：`2026-12-27T17:15:13.894525+08:00`–`17:15:15.379615+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\wechat\research_wechat_mp_comments.py --url https://mp.weixin.qq.com/s/hz9JXtJeUPRfUGzfD-pZuA --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_wechat_mp_comments --timeout 20`；status `needs_auth`（rc=2，`http_status=200`，`comments_returned=0`）；关键输出 `{"schema": "research-wechat-mp-comments-v1", "status": "needs_auth", "stop_reason": "LOGIN_REQUIRED", "article_params": {"biz": "Mzg5Mjc3MjA5Nw==", "mid": "2247495239", "idx": "1", "sn": "52b10a8b3b86889cbbc177508273cf3c", "comment_id": "4520446507472535553"}}`；回执 `research_wechat_mp_comments/run.json`、`research_wechat_mp_comments/wechat-mp-comments-result.json`。
- **常见误判**：`http_status=200` 被当成匿名可读评论；本脚本是「用户自带会话」路线，与匿名取证脚本定位不同。
- **依赖**：`_paths`、Python 标准库；可选用户提供的 `wap_sid2`。
- **建议组合**：文章参数可直接喂给 `research_wechat_comment_jina.py` 的 `--endpoint-url`；与 `research_wechat_comment_token_variants.py` 对照匿名边界。

## scripts/adapters/wechat/research_wechat_search.py

- **类型**：搜狗微信公开索引文章搜索器（旧版 HTML 解析）。
- **能做什么**：`BASE=https://weixin.sogou.com/weixin`，按 `--query`/`--page` 抓搜索页，解析 `weixin.sogou.com` 结果条目并保存字节、SHA-256 与脱敏链接。
- **不能/边界**：本轮 HTTP 200 但返回 0 字节（`result_count=0`），未跟随 2026-12 `iweixin` RSC 卡页形态；不读 cookie、不保存签名结果链接、`complete=false`。
- **正确用法（必填 `--query`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\wechat\research_wechat_search.py --query "人工智能" --page 1 --output-dir RECEIPTS\research_wechat_search --timeout 20`。
- **当前实测**：`2026-12-27T17:15:15.763910+08:00`–`17:15:16.301527+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\wechat\research_wechat_search.py --query 人工智能 --page 1 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_wechat_search --timeout 20`；status `empty`（rc=2，`http_status=200`，`bytes=0`）；关键输出 `{"schema": "research-wechat-search-v1", "status": "empty", "count": 0, "bytes": 0, "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855", "complete": false}`；回执 `research_wechat_search/run.json`、`research_wechat_search/wechat-search-result.json`。
- **常见误判**：与同组 `research_sogou_wechat.py` 混淆，误以为搜狗微信整站不可搜；实际是本脚本的旧解析路径未适配 `iweixin` 跳转。
- **依赖**：`_paths`、Python 标准库。
- **建议组合**：优先用 `research_sogou_wechat.py`；多引擎备选 `research_wechat_search_multi.py` / `research_wechat_search_baidu.py`。

## scripts/adapters/wechat/research_wechat_search_baidu.py

- **类型**：百度 `site:mp.weixin.qq.com` 公众号搜索与正文解析回退。
- **能做什么**：抓百度站点索引页，解析公众号文章链接，按 `--resolve` 解析前 N 条跳转并尝试读正文，落盘回执。
- **不能/边界**：本轮 `status=blocked`、`results_returned=0`；`--pages` 1..10、`--resolve` 默认 5（0 关闭）；不读 cookie、不绕验证码；`complete=false`；异常时 stderr 输出 `{"status": "error", ...}` 并 rc=2。
- **正确用法（必填 `--query`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\wechat\research_wechat_search_baidu.py --query "人工智能" --pages 1 --resolve 1 --timeout 20 --output-dir RECEIPTS\research_wechat_search_baidu`。
- **当前实测**：`2026-12-27T17:02:25.505284+08:00`–`17:02:27.966744+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\wechat\research_wechat_search_baidu.py --query 人工智能 --pages 1 --resolve 1 --timeout 20 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_wechat_search_baidu`；status `blocked`（rc=1）；关键输出 `{"status": "blocked", "results_returned": 0, "resolved_articles": 0, "articles_with_body": 0, "complete": false}`（结果 JSON `schema=1`、`platform=wechat`、`route=public Baidu site:mp.weixin.qq.com index`）；回执 `research_wechat_search_baidu/run.json`、`research_wechat_search_baidu/wechat-search-baidu-result.json`、`research_wechat_search_baidu/stdout.txt`。
- **常见误判**：把 `blocked` 与 `error` 混淆（本轮无异常栈，属索引返回阻断）；与 `research_wechat_index_body.py` 的百度部分失败相互印证而非独立成功案例。
- **依赖**：`requests`、`bs4`、`_paths`；百度公开索引。
- **建议组合**：与 `research_wechat_search_multi.py`（含 Yahoo/360/Bing RSS）及 `research_sogou_wechat.py` 并列作为搜索路线对照。

## scripts/adapters/wechat/research_wechat_search_multi.py

- **类型**：多引擎微信公众号文章搜索器（Bing RSS + Yahoo + 360）及可选正文解析。
- **能做什么**：对多个公开引擎并行/顺序查询并归一化去重，按 `--limit` 输出条目；`--resolve` 控制抓公开文章替换泛化标题的预算，输出 `elapsed_seconds`。
- **不能/边界**：本轮 `status=empty`、`items_returned=0`、`elapsed_seconds=2.42`；结果受各引擎索引与相关性过滤（token 匹配）影响；无登录、无 cookie、`complete=false`。
- **正确用法（必填 `--query`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\wechat\research_wechat_search_multi.py --query "人工智能" --limit 3 --resolve 1 --output-dir RECEIPTS\research_wechat_search_multi --timeout 12`。
- **当前实测**：`2026-12-27T17:15:21.723424+08:00`–`17:15:24.468267+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\wechat\research_wechat_search_multi.py --query 人工智能 --limit 3 --resolve 1 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_wechat_search_multi --timeout 12`；status `empty`（rc=2，`stop_reason=EMPTY`）；关键输出 `{"schema": "research-wechat-search-multi-v1", "status": "empty", "items_returned": 0, "elapsed_seconds": 2.42}`；回执 `research_wechat_search_multi/run.json`、`research_wechat_search_multi/wechat-search-multi-result.json`。
- **常见误判**：认为「多引擎」必然比单引擎稳，本轮同样归零；把 `elapsed_seconds=2.42` 当超时（实为快速返回空）。
- **依赖**：Python 标准库（`xml.etree.ElementTree` 等）、`_paths`；Bing RSS/Yahoo/360 公开端点。
- **建议组合**：与 `research_sogou_wechat.py`（唯一本轮出结果的微信搜索）并列，命中链接后交 `research_wechat_mp_article.py`。

## scripts/adapters/xhs/research_xhs_api.py

- **类型**：小红书笔记评论/详情 API 适配器（捆绑 `xiaohongshu-cli` 访客签名运行时）。
- **能做什么**：用本地生成的匿名 `a1/webId` 激活访客会话，按 `--mode detail|comments|tree` 调笔记/评论 API，保存根评论与子评论及错误分类；不读用户 cookie/token/browser profile。
- **不能/边界**：平台验证码是硬边界；本轮 `NeedVerifyError`、`boundary=platform_captcha_boundary`、`failure_category=captcha_required`；不伪造评论、`complete=false`。
- **正确用法（必填 `--url`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\xhs\research_xhs_api.py --url "https://www.xiaohongshu.com/explore/6aaa09e8000000001103aec1?xsec_token=<TOKEN>&xsec_source=pc_feed" --mode detail --output-dir RECEIPTS\research_xhs_api\out --timeout 15 --delay 0`。
- **当前实测**：`2026-12-27T17:18:41.135841+08:00`–`17:18:49.364992+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xhs\research_xhs_api.py --url https://www.xiaohongshu.com/explore/6aaa09e8000000001103aec1?xsec_token=<redacted>&xsec_source=pc_feed --mode detail --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xhs_api\out --timeout 15 --delay 0`；status `failed`（rc=2）；关键输出 stderr `Captcha triggered (count=1), cooling down 5s before raising`；stdout `{"schema": "research-xhs-api-v1", "status": "failed", "boundary": "platform_captcha_boundary", "failure_category": "captcha_required", "error_type": "NeedVerifyError", "error_detail": "Captcha required: type=unknown, uuid=unknown", "cookies_generated": ["a1", "webId"], "comments": [], "sub_comments": []}`；回执 `research_xhs_api/run.json`、`research_xhs_api/out/xhs-api-result.json`。
- **常见误判**：把 `cookies_generated: ["a1","webId"]` 当成已登录态；把验证码当可绕过的技术故障（脚本明确不解验证码，且已将 token 脱敏）。
- **依赖**：捆绑 `xhshow`/`xhs_cli` 访客运行时、`_safe_extract`；带 `xsec_token` 的公开笔记 URL。
- **建议组合**：与 `research_xhs_rednote_comments.py` 共享同一失败类别；成功路径优先看浏览器 DOM 路线 `research_xhs_browser.py` / `research_xhs_dom_full.py`。

## scripts/adapters/xhs/research_xhs_browser.py

- **类型**：小红书公开笔记评论的临时隐身浏览器 DOM 读取器（Playwright + CloakBrowser）。
- **能做什么**：无状态浏览器打开带 `xsec_token` 的笔记页，提取 `.comment-item` 根评论与回复、`.show-more` 展开、`total_hint`、登录墙可见性；`--try-expand`/`--expand-clicks` 控制展开，`--headed`/`--persist` 可选。
- **不能/边界**：DOM 样本有界（`login_wall_visible=true`，`total_hint=424` 但只读 10 根 + 7 回复）；不读用户 cookie/profile；`complete=false`（结果中无 complete 字段但仅 10 根且登录墙可见）。
- **正确用法（必填 `--url`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\xhs\research_xhs_browser.py --url "https://www.xiaohongshu.com/explore/6aaa09e8000000001103aec1?xsec_token=<TOKEN>&xsec_source=pc_feed" --wait-ms 4000 --timeout 20000 --try-expand --expand-clicks 2 --output-dir RECEIPTS\research_xhs_browser\out`。
- **当前实测**：`2026-12-27T17:19:11.744062+08:00`–`17:19:24.924804+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xhs\research_xhs_browser.py --url https://www.xiaohongshu.com/explore/6aaa09e8000000001103aec1?xsec_token=<redacted>&xsec_source=pc_feed --wait-ms 4000 --timeout 20000 --try-expand --expand-clicks 2 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xhs_browser\out`；status `ok`（rc=0）；关键输出 `{"schema": "research-xhs-browser-v1", "status": "ok", "root_count": 10, "reply_count": 7, "login_wall_visible": true, "note_missing": false, "error": null}`；结果 JSON 另含 `total_hint=424`、页面标题「同事3个人，没扛过半小时 - 小红书」、`route=ephemeral_cloak_browser_dom`；回执 `research_xhs_browser/run.json`、`research_xhs_browser/out/xhs-browser-result.json`。
- **常见误判**：`status=ok` 被当成拿到全部 424 条评论；`login_wall_visible=true` 说明存在登录墙，不代表所读 10 条是伪造的（DOM 实读）。
- **依赖**：CloakBrowser Chromium 二进制（`~/.agent-reach/cloak-binaries/...`）、Playwright node_modules、`_safe_extract`、`_paths`。
- **建议组合**：与 `research_xhs_dom_full.py` 做更深的滚动/展开；与 `research_xhs_comment_boundary.py` 的浏览器子证据一致（均 10 根 + 7 回复）。

## scripts/adapters/xhs/research_xhs_comment_boundary.py

- **类型**：小红书单篇笔记匿名评论窗口边界综合取证器（调度 SSR/API/Browser 三路 + 参数变体）。
- **能做什么**：复用/调用 `research_xhs_ssr_state.py`、`research_xhs_rednote_comments.py`、`research_xhs_browser.py` 及 `--skip-variants` 控制的 API 参数变体，脱敏复制三方结果，判定 `anonymous_boundary_confirmed`。
- **不能/边界**：本轮 `status=unresolved`、`anonymous_boundary_confirmed=false`：SSR `no_note`、API `NeedVerifyError`（验证码）、Browser 读到 10 根 + 7 回复但登录墙可见；`complete=false`；`--ssr-dir/--api-dir/--browser-dir` 可复用已有目录。
- **正确用法（必填 `--url`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\xhs\research_xhs_comment_boundary.py --url "https://www.xiaohongshu.com/explore/6aaa09e8000000001103aec1?xsec_token=<TOKEN>&xsec_source=pc_feed" --skip-variants --timeout 20 --output-dir RECEIPTS\research_xhs_comment_boundary\out`。
- **当前实测**：`2026-12-27T17:19:59.418222+08:00`–`17:20:35.285864+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xhs\research_xhs_comment_boundary.py --url https://www.xiaohongshu.com/explore/6aaa09e8000000001103aec1?xsec_token=<redacted>&xsec_source=pc_feed --skip-variants --timeout 20 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xhs_comment_boundary\out`；status `unresolved`（rc=2）；关键输出 `{"schema": "research-xhs-comment-boundary-v1", "status": "unresolved", "anonymous_boundary_confirmed": false, "api_roots": null, "browser_roots": 10, "complete": false}`；子证据 `out/ssr/xhs-ssr-state-result.json`（`no_note`）、`out/api/xhs-rednote-comments-result.json`（`captcha_required`）、`out/browser/xhs-browser-result.json`（10 根/7 回复，`login_wall_visible=true`）；回执 `research_xhs_comment_boundary/run.json`、`research_xhs_comment_boundary/out/xhs-comment-boundary-result.json`。
- **常见误判**：把 `browser_roots=10` 当成匿名边界已确认；`unresolved` 表示三路证据未能闭合（而非未执行）。
- **依赖**：`research_xhs_ssr_state.py`、`research_xhs_rednote_comments.py`、`research_xhs_browser.py`、`_paths`。
- **建议组合**：作为 XHS 评论结论的总览入口；与 `research_xhs_dom_full.py` 配合解释登录墙下的可见样本。

## scripts/adapters/xhs/research_xhs_comments_guest.py

- **类型**：RedCrack 访客签名会话评论器（MIT vendored 运行时，离线/演示回退）。
- **能做什么**：以 `--url` 指定带 `xsec_token` 的笔记，调用 vendored `vendor/redcrack` 访客签名客户端抓评论；空 `--url` 为 demo 模式；支持 `--python` 指定解释器。
- **不能/边界**：依赖 `vendor/redcrack` 目录；本轮该 vendored 运行时缺失，`status=empty`、`stop_reason=UNAVAILABLE`、`note=vendor/redcrack missing`；`--url` 不可只写裸 `--url` 而不给值；不读用户 cookie。
- **正确用法（必填 `--output-dir`）**：`python -X utf8 SCRIPTS\adapters\xhs\research_xhs_comments_guest.py --url "https://www.xiaohongshu.com/explore/<id>?xsec_token=<TOKEN>" --output-dir RECEIPTS\research_xhs_comments_guest\r2\out --timeout 50`。
- **当前实测**：两次回执。① `2026-12-27T17:16:39.654398+08:00`–`17:16:40.043431+08:00`；方式 LIVE（CLI_HELP 参数错误）；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xhs\research_xhs_comments_guest.py --url --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xhs_comments_guest\out --timeout 50`；status `failed`（rc=2）；关键输出 stderr `research_xhs_comments_guest.py: error: argument --url: expected one argument`；回执 `research_xhs_comments_guest/run.json`、`.../stderr.txt`。② `2026-12-27T17:18:34.937673+08:00`–`17:18:36.019590+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xhs\research_xhs_comments_guest.py --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xhs_comments_guest\r2\out --timeout 50`；status `empty`（rc=2）；关键输出 `{"schema": "research-xhs-comments-guest-v1", "status": "empty", "stop_reason": "UNAVAILABLE", "reason": null, "rows_returned": 0}`，结果 JSON `note=vendor/redcrack missing`；回执 `research_xhs_comments_guest/r2/run.json`、`.../r2/out/xhs-comments-result.json`。
- **常见误判**：`--url` 后未给值触发 argparse 错误被当成脚本损坏；`stop_reason=UNAVAILABLE` 是缺 vendored 运行时，与平台验证码不是同一边界。
- **依赖**：`vendor/redcrack`（本环境缺失）、`_paths`。
- **建议组合**：在补齐 vendored 运行时前不作为主路径；改用 `research_xhs_browser.py` / `research_xhs_dom_full.py`。

## scripts/adapters/xhs/research_xhs_dom_full.py

- **类型**：小红书笔记评论深度匿名 DOM 提取器（滚动 + 展开回复 + 图片）。
- **能做什么**：临时隐身浏览器打开笔记页，按 `--scroll-rounds`、`--target-roots`、`--expand-rounds` 深度滚动与点击展开二级评论，提取根/回复/图片与 `totalHint`、`loginWall`、`securityBlock`。
- **不能/边界**：仍受登录墙限制，`complete=false`；`--no-replies` 可关闭回复展开；不读用户 cookie/profile、无自动重试。
- **正确用法（必填 `--url`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\xhs\research_xhs_dom_full.py --url "https://www.xiaohongshu.com/explore/6aaa09e8000000001103aec1?xsec_token=<TOKEN>&xsec_source=pc_feed" --wait-ms 4000 --timeout 20000 --scroll-rounds 1 --target-roots 3 --expand-rounds 1 --expand-ms 300 --output-dir RECEIPTS\research_xhs_dom_full\out`。
- **当前实测**：`2026-12-27T17:19:26.889253+08:00`–`17:19:36.543347+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xhs\research_xhs_dom_full.py --url https://www.xiaohongshu.com/explore/6aaa09e8000000001103aec1?xsec_token=<redacted>&xsec_source=pc_feed --wait-ms 4000 --timeout 20000 --scroll-rounds 1 --target-roots 3 --expand-rounds 1 --expand-ms 300 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xhs_dom_full\out`；status `ok`（rc=0，`loginWall=false`、`securityBlock=false`）；关键输出 `{"schema": "research-xhs-dom-full-v1", "status": "ok", "root_count": 10, "reply_count": 7, "image_count": 4, "total_hint": "424", "error": null}`（结果另含 `rootNodes=20`）；回执 `research_xhs_dom_full/run.json`、`research_xhs_dom_full/out/xhs-dom-full-result.json`。
- **常见误判**：`loginWall=false` 与 `total_hint=424` 被误当成全量覆盖；实际 `root_count=10`、`reply_count=7`，且同笔记在 `research_xhs_browser.py` 中 `login_wall_visible=true`，两脚本的登录墙判定阈值不同。
- **依赖**：CloakBrowser Chromium、Playwright node_modules、`_safe_extract`、`_paths`。
- **建议组合**：与 `research_xhs_browser.py` 对照（同一笔记、同为 10 根 + 7 回复），与 `research_xhs_comment_boundary.py` 形成 DOM 侧证据。

## scripts/adapters/xhs/research_xhs_note_media.py

- **类型**：小红书公开笔记媒体（视频/图片/字幕）下载与帧/ASR 抽样读取器。
- **能做什么**：从临时浏览器 SSR 状态提取笔记信息与媒体 URL，下载视频/图片（受 `--max-video-mb`/`--max-images` 限制），调用 `research_media_full_read.py` 抽帧、字幕与 ASR，输出 `media_found` 计数与回执哈希。
- **不能/边界**：需要浏览器状态可读且笔记在状态中（`browser_state_unavailable`/`note_not_in_state`/`public_note_url_required`）；输出目录已消费则 `output_directory_already_consumed`；`visual_review_paths=0` 表示本轮未生成可视复核图，`complete=false`；不读 cookie/token/profile。
- **正确用法（必填 `--url`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\xhs\research_xhs_note_media.py --url "https://www.xiaohongshu.com/explore/<id>?xsec_token=<TOKEN>&xsec_source=pc_feed" --max-video-mb 1 --max-images 0 --frame-count 1 --asr-seconds 1 --wait-ms 4000 --timeout 15 --output-dir RECEIPTS\research_xhs_note_media\out`。
- **当前实测**：`2026-12-27T17:19:37.614709+08:00`–`17:19:47.284799+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xhs\research_xhs_note_media.py --url https://www.xiaohongshu.com/explore/6a75a2a700000000060043eb?xsec_token=<redacted>&xsec_source=pc_feed --max-video-mb 1 --max-images 0 --frame-count 1 --asr-seconds 1 --wait-ms 4000 --timeout 15 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xhs_note_media\out`；status `ok`（rc=0）；关键输出 `{"schema": "research-xhs-note-media-v2", "status": "ok", "note_id": "6a75a2a700000000060043eb", "media_found": {"videos": 1, "images": 1, "subtitles": 3}, "items": 3, "visual_review_paths": 0, "complete": false}`；标题「来苏州给太爷爷过96岁生日啦！」；回执 `research_xhs_note_media/run.json`、`research_xhs_note_media/out/xhs-note-media-result.json`、`.../note-media-state.json`。
- **常见误判**：把 `media_found` 计数当已下载/已转录数量；`--max-images 0` 会导致 `visual_review_paths=0`，不等于媒体提取失败。
- **依赖**：浏览器桥、同目录 `research_media_full_read.py`、`_paths`。
- **建议组合**：与 `research_xhs_notes.py` / `research_xhs_public.py` 发现的笔记 URL 串联。

## scripts/adapters/xhs/research_xhs_notes.py

- **类型**：小红书公开笔记发现与正文读取器（捆绑浏览器桥）。
- **能做什么**：打开 `--feed-url`（默认 `https://www.xiaohongshu.com/explore`），按 `--limit` 发现笔记链接并逐条读取标题/正文文本，支持 `--host` 在 `www.xiaohongshu.com`/`www.rednote.com` 间规范化、`--reuse-existing` 复用已有浏览器。
- **不能/边界**：只做发现与笔记正文，不抓评论；`--wait-ms` 默认 9000；结果受首页推荐流随机性影响（本轮 `discovered_count=1` 对应 `--limit 1`）；不读 cookie/profile。
- **正确用法（必填 `--output-dir`）**：`python -X utf8 SCRIPTS\adapters\xhs\research_xhs_notes.py --limit 1 --wait-ms 5000 --output-dir RECEIPTS\research_xhs_notes\out`。
- **当前实测**：`2026-12-27T17:16:41.004489+08:00`–`17:17:07.463656+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xhs\research_xhs_notes.py --limit 1 --wait-ms 5000 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xhs_notes\out`；status `ok`（rc=0）；关键输出 `{"discovered_count": 1, "read_count": 1, "status": "ok"}`；结果 JSON 另含 `feed_title=小红书 - 你的生活兴趣社区`、`feed_final_url=https://www.xiaohongshu.com/explore`；回执 `research_xhs_notes/run.json`、`research_xhs_notes/out/xhs-notes-result.json`。
- **常见误判**：把 `discovered_count=1` 当首页只有 1 条笔记（实为 `--limit 1` 限制）；把「读正文」当「读评论」。
- **依赖**：Node.js + 浏览器桥脚本、`_paths`。
- **建议组合**：发现的笔记 URL 交 `research_xhs_note_media.py` 或 `research_xhs_browser.py`；与 `research_xhs_public.py` 的 feed 模式互为备选。

## scripts/adapters/xhs/research_xhs_public.py

- **类型**：`hiroyuki879/xhs-public-scraper` 封装器（游客 Edge/Chrome Playwright 页面 API 捕获）。
- **能做什么**：`--mode note|feed|user` 三种模式读取公开笔记/推荐流/用户主页笔记及评论，归一化字段并保存上游原始 JSON/CSV 路径。
- **不能/边界**：依赖外部工具目录存在（否则 `status=adapter_missing`）；`note` 模式必填 `--url`，`user` 模式必填 `--user-id`（24 hex）或主页 URL；`feed` 模式本轮 `comments_returned=0`、`user_notes_returned=0`，`complete=false`；不登录、不使用签名。
- **正确用法（必填 `--output-dir`）**：`python -X utf8 SCRIPTS\adapters\xhs\research_xhs_public.py --mode feed --limit 1 --timeout 45 --output-dir RECEIPTS\research_xhs_public\out`。
- **当前实测**：`2026-12-27T17:17:09.585266+08:00`–`17:17:51.453184+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xhs\research_xhs_public.py --mode feed --limit 1 --timeout 45 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xhs_public\out`；status `ok`（rc=0）；关键输出 `{"schema": "research-xhs-public-v1", "mode": "feed", "status": "ok", "items_returned": 1, "comments_returned": 0, "user_notes_returned": 0}`；上游 stdout 显示「[推荐流] 打开首页（游客），最多取 1 条 √ 拿到 1 条」；回执 `research_xhs_public/run.json`、`research_xhs_public/out/xhs-public-result.json`、`research_xhs_public/out/xhs_public_raw/feed_20261227_171711.json/.csv`。
- **常见误判**：`mode=feed` 的 `comments_returned=0` 被当成评论接口损坏（该模式本就不抓评论）；`items_returned=1` 是 `--limit 1` 的结果。
- **依赖**：外部 `xhs-public-scraper` 工具与 Python venv、Playwright。
- **建议组合**：与 `research_xhs_notes.py` 对照 feed 发现；需要评论时转 `research_xhs_browser.py` / `research_xhs_dom_full.py`。

## scripts/adapters/xhs/research_xhs_rednote_comments.py

- **类型**：小红书/rednote 当前匿名 API 主机评论分页器（`xhs_cli` 客户端）。
- **能做什么**：以 `--url`+`xsec_token` 或 `--xsec-token` 对 `https://webapi.rednote.com` 分页抓根评论与子评论（`--root-pages`、`--sub-pages`、`--delay`），脱敏并保存回执，按 `classify_failure` 归类失败。
- **不能/边界**：验证码硬边界；本轮 `NeedVerifyError`、`failure_category=captcha_required`、`counts={}`、`complete=false`；不读用户 cookie/profile、不解验证码、身份不轮换。
- **正确用法（必填 `--url`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\xhs\research_xhs_rednote_comments.py --url "https://www.xiaohongshu.com/explore/6aaa09e8000000001103aec1?xsec_token=<TOKEN>&xsec_source=pc_feed" --output-dir RECEIPTS\research_xhs_rednote_comments\out --root-pages 1 --sub-pages 1 --timeout 15 --delay 0`。
- **当前实测**：`2026-12-27T17:18:50.440177+08:00`–`17:18:58.757130+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xhs\research_xhs_rednote_comments.py --url https://www.xiaohongshu.com/explore/6aaa09e8000000001103aec1?xsec_token=<redacted>&xsec_source=pc_feed --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xhs_rednote_comments\out --root-pages 1 --sub-pages 1 --timeout 15 --delay 0`；status `failed`（rc=1）；关键输出 stderr `Captcha triggered (count=1), cooling down 5s before raising`；stdout `{"status": "failed", "failure_category": "captcha_required", "counts": {}}`；结果 JSON `api_host=https://webapi.rednote.com`、`error_detail=Captcha required: type=unknown, uuid=unknown`；回执 `research_xhs_rednote_comments/run.json`、`research_xhs_rednote_comments/out/xhs-rednote-comments-result.json`。
- **常见误判**：把 `webapi.rednote.com` 域名变化当脚本配置错误；与 `research_xhs_api.py` 同属验证码边界，应作为同一类平台限制记录而非两个独立故障。
- **依赖**：`xhs_cli.client`/`xhs_cli.constants`、`_paths`、带 `xsec_token` 的笔记 URL。
- **建议组合**：与 `research_xhs_api.py` 和 `research_xhs_comment_boundary.py` 的 API 子证据共用结论。

## scripts/adapters/xhs/research_xhs_search.py

- **类型**：360 搜索公开索引的小红书笔记 URL 发现器。
- **能做什么**：检索 `site:xiaohongshu.com <query>`，解析 `li.res-list` 中的笔记链接与标题/摘要并输出规范化行。
- **不能/边界**：第三方索引排序，非站内搜索；本轮 `http_status=200` 但 `status=empty`、`items_returned=0`、`stop_reason=EMPTY`；不含评论正文；`complete=false`。
- **正确用法（必填 `--query`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\xhs\research_xhs_search.py --query "美食" --limit 3 --output-dir RECEIPTS\research_xhs_search\out --timeout 20`。
- **当前实测**：`2026-12-27T17:16:38.037046+08:00`–`17:16:39.323134+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xhs\research_xhs_search.py --query 美食 --limit 3 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xhs_search\out --timeout 20`；status `empty`（rc=2，`http_status=200`）；关键输出 `{"schema": "research-xhs-search-v1", "status": "empty", "items_returned": 0}`；结果 JSON `stop_reason=EMPTY`、`raw_sha256=51b07a103dfb4e7626e155c65c2955cf5f46d231ed69c797bdc5b2ce7f5cbbb5`；回执 `research_xhs_search/run.json`、`research_xhs_search/out/xhs-search-result.json`。
- **常见误判**：HTTP 200 被当命中结果；与 `research_xhs_notes.py`（浏览器真实推荐流）混为同类数据源。
- **依赖**：`requests` 或 `urllib`、`bs4`。
- **建议组合**：与 `research_dianping_search.py` 属同一 360 索引家族；站内发现优先用 `research_xhs_notes.py` / `research_xhs_public.py`。

## scripts/adapters/xhs/research_xhs_ssr_note.py

- **类型**：小红书笔记 SSR `__INITIAL_STATE__` 读取器（无需 token、无需签名库）。
- **能做什么**：接受笔记 URL 或 24 位 hex note id，纯 HTTP 抓页面并解析 `window.__INITIAL_STATE__`（容错 `undefined`/`\u002F`），提取标题、评论数、正文，保存状态回执。
- **不能/边界**：本轮两个不同 note id 均 `status=not_found`、`stop_reason=NOT_FOUND`、`state_found=true`、`token_seen=false`、`comment_content_available=false`，即 SSR 状态存在但不含笔记详情；不读 cookie/浏览器、不签名、不绕验证码；`complete=false`。
- **正确用法（必填 `--url`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\xhs\research_xhs_ssr_note.py --url 6aaa09e8000000001103aec1 --output-dir RECEIPTS\research_xhs_ssr_note\fresh\out --timeout 20`。
- **当前实测**：两次回执。① `2026-12-27T17:16:34.418286+08:00`–`17:16:35.480600+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xhs\research_xhs_ssr_note.py --url 6aa6e4d8000000002600a58d --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xhs_ssr_note\out --timeout 20`；status `not_found`（rc=2）；关键输出 `{"schema": "research-xhs-ssr-note-v1", "status": "not_found", "stop_reason": "NOT_FOUND", "note_id": "6aa6e4d8000000002600a58d", "state_found": true, "token_seen": false}`；回执 `research_xhs_ssr_note/run.json`、`.../out/xhs-ssr-note-result.json`。② `2026-12-27T17:18:30.748910+08:00`–`17:18:31.931754+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xhs\research_xhs_ssr_note.py --url 6aaa09e8000000001103aec1 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xhs_ssr_note\fresh\out --timeout 20`；status `not_found`（rc=2），`{"note_id": "6aaa09e8000000001103aec1", "state_found": true, "token_seen": false, "comment_content_available": false}`；回执 `research_xhs_ssr_note/fresh/run.json`、`.../fresh/out/xhs-ssr-note-result.json`。
- **常见误判**：`state_found=true` 被误当已经取到笔记；裸 note id 无 `xsec_token` 时 SSR 不给详情（`token_seen=false`）是现状而非 ID 失效。
- **依赖**：`_paths`、Python 标准库；可选 `--proxy`。
- **建议组合**：与 `research_xhs_ssr_state.py` 的 `no_note` 结论一致；需要正文时转浏览器路线 `research_xhs_browser.py`/`research_xhs_dom_full.py`。

## scripts/adapters/xhs/research_xhs_ssr_state.py

- **类型**：小红书/rednote 笔记页内联 SSR 状态纯 HTTP 解码器。
- **能做什么**：抓带 `xsec_token` 的公开笔记 URL，规范化 `undefined`/`Set`/`Map` 后 JSON 解码 `__INITIAL_STATE__`，解码笔记详情并保存原始 state、JSON 与 HTML 回执。
- **不能/边界**：本轮两次均 `status=no_note`、`notes=0`、`complete=false`，明确声明「The inline state carried no note detail; no note body is claimed」；不读 cookie/登录态、不绕验证码、无付费调用。
- **正确用法（必填 `--url`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\xhs\research_xhs_ssr_state.py --url "https://www.xiaohongshu.com/explore/<id>?xsec_token=<TOKEN>&xsec_source=pc_feed" --output-dir RECEIPTS\research_xhs_ssr_state\fresh\out --timeout 20`。
- **当前实测**：两次回执。① `2026-12-27T17:16:35.745816+08:00`–`17:16:36.493554+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xhs\research_xhs_ssr_state.py --url https://www.xiaohongshu.com/explore/6aa0baa4000000002502d87e?xsec_token=<redacted>&xsec_source=pc_feed --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xhs_ssr_state\out --timeout 20`；status `no_note`（rc=2）；关键输出 `{"schema": "research-xhs-ssr-state-v1", "status": "no_note", "notes": 0, "complete": false}`；回执 `research_xhs_ssr_state/run.json`、`.../out/xhs-ssr-state-result.json`、`.../out/initial-state.json`、`.../out/note-page.html`。② `2026-12-27T17:18:32.721487+08:00`–`17:18:33.677283+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xhs\research_xhs_ssr_state.py --url https://www.xiaohongshu.com/explore/6aaa09e8000000001103aec1?xsec_token=<redacted>&xsec_source=pc_feed --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xhs_ssr_state\fresh\out --timeout 20`；status `no_note`（rc=2），输出同上；回执 `research_xhs_ssr_state/fresh/run.json`、`.../fresh/out/xhs-ssr-state-result.json`。
- **常见误判**：HTTP 抓到 38–39KB HTML 和 `initial-state.json` 被误当笔记正文已取到；状态块存在 ≠ note detail 存在。
- **依赖**：`_paths`、Python 标准库；`--url` 需带 `xsec_token`。
- **建议组合**：作为 `research_xhs_comment_boundary.py` 的 SSR 子证据；与 `research_xhs_ssr_note.py` 联合判定 SSR 不可用。

## scripts/adapters/xianyu/research_xianyu_item_mtop.py

- **类型**：闲鱼公开商品 MTOP 网关详情读取器（站点自签发的匿名内存 token）。
- **能做什么**：接受 `--item-id` 或商品 URL，走匿名 MTOP 网关取商品描述等详情，生成内存态匿名 token，保存 `item-info.json` 与 `xianyu-item-result.json`（SHA-256 回执），不持久化凭证。
- **不能/边界**：`complete=false`；只覆盖当前商品详情，不含推荐流/评论；token 只在内存，不读用户 cookie/profile；`--url`/`--item-id` 至少其一。
- **正确用法（必填 `--output-dir`，`--item-id` 或 `--url` 二选一）**：`python -X utf8 SCRIPTS\adapters\xianyu\research_xianyu_item_mtop.py --item-id 843689572363 --timeout 15 --output-dir RECEIPTS\research_xianyu_item_mtop\out`。
- **当前实测**：`2026-12-27T17:20:48.937353+08:00`–`17:20:49.781920+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xianyu\research_xianyu_item_mtop.py --item-id 843689572363 --timeout 15 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xianyu_item_mtop\out`；status `ok`（rc=0，`authentication=site_issued_anonymous_token_in_memory`）；关键输出 `{"schema": "research-xianyu-item-mtop-v1", "status": "ok", "item_id": "843689572363"}`（`complete=false`、`cookies_read=false`）；回执 `research_xianyu_item_mtop/run.json`、`.../out/xianyu-item-result.json`、`.../out/item-info.json`（8569B）。
- **常见误判**：把 `site_issued_anonymous_token_in_memory` 当用户输入了登录凭证；把详情页 `status=ok` 推论为推荐流也能抓到卡片。
- **依赖**：`_paths`、Python 标准库（CookieJar）、闲鱼匿名 MTOP 网关。
- **建议组合**：与 `research_xianyu_mcp.py --mode item|related` 交叉验证同一 item；无法抓推荐流时用本脚本确认种子商品是否存在。

## scripts/adapters/xianyu/research_xianyu_mcp.py

- **类型**：`alperien/xianyu-mcp` 无账号 Goofish MCP stdio 驱动。
- **能做什么**：以 stdio JSON-RPC 驱动本地 `xianyu-mcp`，`--mode feed|recommendations|search|item|related|suggest`，返回归一化商品条目与原始信封；`search/suggest` 必填 `--query`，`item/related` 必填 `--item-id`；用匿名访客浏览器，不读闲鱼账号 cookie。
- **不能/边界**：依赖外部 `xianyu-mcp` 目录与本地浏览器；`complete=false`；单次调用受 `--timeout`（默认 70s）与 `--pages` 限制。
- **正确用法（必填 `--output-dir`）**：`python -X utf8 SCRIPTS\adapters\xianyu\research_xianyu_mcp.py --mode feed --limit 2 --pages 1 --timeout 40 --output-dir RECEIPTS\research_xianyu_mcp\out`。
- **当前实测**：`2026-12-27T17:20:36.147525+08:00`–`17:20:47.519813+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xianyu\research_xianyu_mcp.py --mode feed --limit 2 --pages 1 --timeout 40 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xianyu_mcp\out`；status `ok`（rc=0，`error=null`）；关键输出 `{"schema": "research-xianyu-mcp-v1", "mode": "feed", "status": "ok", "items_returned": 2}`（结果 JSON `authentication=none: anonymous visitor browser, no Xianyu account/cookies read`）；回执 `research_xianyu_mcp/run.json`、`research_xianyu_mcp/out/xianyu-mcp-result.json`（9958B）。
- **常见误判**：把 `status=ok` 当登录态可用；与 `research_xianyu_recommend.py` 混淆——本脚本是唯一本轮真正返回闲鱼商品条目的路线。
- **依赖**：外部 `xianyu-mcp` 安装目录、本地浏览器（Playwright）、`_paths`。
- **建议组合**：作为闲鱼主路径；`--mode item/related` 与 `research_xianyu_item_mtop.py` 互补；与 `research_xianyu_recommend.py` / `.mjs` 的零卡片结果对照。

## scripts/adapters/xianyu/research_xianyu_recommend.mjs

- **类型**：Node.js ESM 闲鱼商品页推荐卡片提取器（Playwright Chromium）。
- **能做什么**：读取 argv[2] 指定的 JSON 配置文件（`item_id/timeout/scrolls/headless`），打开 `https://www.goofish.com/item?id=<item_id>`，滚动后抽取 `a[href*="/item?id="]` 的标题、价格、想要数、卖家并输出 `{ok,url,title,cards}`。
- **不能/边界**：配置文件必须是无 BOM 的 UTF-8 JSON（否则 `JSON.parse` 抛 `SyntaxError: Unexpected token '\ufeff'`）；依赖本地 Edge/Chrome 与 `playwright` 模块；本轮成功运行但 `cards=[]`、`title="闲鱼 - 闲不住？上闲鱼！"`（页面未渲染商品/推荐卡）；脚本自身不写结果文件。
- **正确用法（必填 argv[2] 配置文件路径）**：`node SCRIPTS\adapters\xianyu\research_xianyu_recommend.mjs RECEIPTS\research_xianyu_recommend_mjs\r2\browser-config.json`；配置示例 `{"item_id": "1080545113205", "timeout": 25000, "scrolls": 2, "headless": true}`（确保无 BOM）。
- **当前实测**：两次回执。① `2026-12-27T17:21:33.254981+08:00`–`17:21:33.328566+08:00`；方式 LIVE；命令 `node C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xianyu\research_xianyu_recommend.mjs C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xianyu_recommend_mjs\browser-config.json`；status `failed`（rc=1）；关键输出 stderr `SyntaxError: Unexpected token '﻿', "﻿{"item_id"... is not valid JSON`；回执 `research_xianyu_recommend_mjs/run.json`、`.../browser-config.json`、`.../stderr.txt`。② `2026-12-27T17:21:40.943188+08:00`–`17:21:52.829296+08:00`；方式 LIVE；命令 `node C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xianyu\research_xianyu_recommend.mjs C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xianyu_recommend_mjs\r2\browser-config.json`；status `ok`（rc=0）；关键输出 `{"ok":true,"url":"https://www.goofish.com/item?id=1080545113205","title":"闲鱼 - 闲不住？上闲鱼！","cards":[]}`；回执 `research_xianyu_recommend_mjs/r2/run.json`、`.../r2/stdout.txt`、`.../r2/browser-config.json`。
- **常见误判**：把 `ok:true` 当抓到推荐卡片（实际 `cards=[]`）；把 BOM 导致的 `JSON.parse` 失败当成 Goofish 页面阻断。
- **依赖**：Node.js v22.23.5、Playwright、本地 Edge/Chrome、无 BOM JSON 配置文件。
- **建议组合**：由 `research_xianyu_recommend.py` 生成配置并调用；与 `research_xianyu_mcp.py` 的 `feed` 结果对照。

## scripts/adapters/xianyu/research_xianyu_recommend.py

- **类型**：闲鱼商品页匿名推荐流发现器（Python 侧调度 `.mjs` 浏览器桥）。
- **能做什么**：接受 `--item-id` 作为种子，生成 `browser-config.json` 并调用同目录 `research_xianyu_recommend.mjs`（`--scrolls`、`--headless`、`--timeout`），解析 `cards` 输出 `card_count` 与结果回执。
- **不能/边界**：本轮两次不同种子商品均 `status=failed`、`card_count=0`；浏览器 `url` 正常落在 `https://www.goofish.com/item?id=<id>` 但 `page_title=闲鱼 - 闲不住？上闲鱼！`，`browser-raw.json` 为 `{"ok":true,...,"cards":[]}`；输出目录已消费会返回 `output_directory_already_consumed`；`complete=false`；不读 cookie/profile。
- **正确用法（必填 `--item-id`、`--output-dir`）**：`python -X utf8 SCRIPTS\adapters\xianyu\research_xianyu_recommend.py --item-id 1080545113205 --scrolls 2 --headless --timeout 25 --output-dir RECEIPTS\research_xianyu_recommend\fresh\out`。
- **当前实测**：两次回执。① `2026-12-27T17:20:50.082792+08:00`–`17:21:00.480880+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xianyu\research_xianyu_recommend.py --item-id 843689572363 --scrolls 1 --headless --timeout 25 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xianyu_recommend\out`；status `failed`（rc=2）；关键输出 `{"schema": "research-xianyu-recommend-v1", "status": "failed", "card_count": 0}`；回执 `research_xianyu_recommend/run.json`、`.../out/xianyu-recommend-result.json`、`.../out/browser-raw.json`。② `2026-12-27T17:21:20.121792+08:00`–`17:21:32.423859+08:00`；方式 LIVE；命令 `python -X utf8 C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\xianyu\research_xianyu_recommend.py --item-id 1080545113205 --scrolls 2 --headless --timeout 25 --output-dir C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\C_wechat_xhs_dianping_xianyu_ecom\research_xianyu_recommend\fresh\out`；status `failed`（rc=2），`{"schema": "research-xianyu-recommend-v1", "status": "failed", "card_count": 0}`；回执 `research_xianyu_recommend/fresh/run.json`、`.../fresh/out/xianyu-recommend-result.json`、`.../fresh/out/browser-raw.json`。
- **常见误判**：把两个不同种子都零卡片解读为「商品 ID 无效」；实际 `research_xianyu_item_mtop.py` 对 843689572363 返回 `ok`，说明是匿名浏览器页面未渲染推荐卡（平台边界），不是 ID 问题。
- **依赖**：同目录 `research_xianyu_recommend.mjs`、Node.js + Playwright + 本地浏览器、`_paths`。
- **建议组合**：与 `research_xianyu_mcp.py --mode feed` 对比（后者有 2 条真实条目）；用 `research_xianyu_item_mtop.py` 先验证种子商品存在。

covered 41/41
