# F_other_platforms：DRL 只读适配器审计报告（42 个脚本）

审计范围：`C:\Users\hghas\.codex\skills\deep-research-loop\scripts` 下清单 `groups/F_other_platforms.txt` 的 42 个脚本；未修改 DRL/AWR 仓库，未登录、未付费、未发写操作。全部时间均为 `Asia/Shanghai` ISO 8601，仅引用当前实测目录 `receipts/F_other_platforms/`（含 `_runlog/` 与各子目录结果/回执），不引用历史案例。

复现准备（下文命令沿用这些变量；`--output-dir` 应指向未消费的新目录，部分脚本拒绝覆盖）：

```powershell
$S='C:\Users\hghas\.codex\skills\deep-research-loop\scripts'
$A='C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit'
$R="$A\receipts\F_other_platforms"
$OUT="$R\_manual_out"
$env:PYTHONUTF8='1'; $env:PYTHONDONTWRITEBYTECODE='1'
```

当前实测回执概览：`receipts/F_other_platforms/` 共 184 个文件，`_runlog/` 有 31 条带时间戳的 runner 记录（31 次 LIVE 调用，覆盖 29 个不同脚本；#42 3 次、#23 仅 `--help`），其余 13 个脚本在当前目录无执行回执，标为 `CLI_HELP_ONLY`（仅按源码 argparse 给出命令，未以其他组或历史回执替代实测）。`TIMEOUT`/`exit 1`/`exit 2` 按回执原样记录；几乎所有采集器按设计固定 `complete=false`，`status=ok` 只代表该窗口采集流程完成。

## scripts/adapters/bluesky/research_bluesky_public.py

- **类型**：Adapter / Bluesky 公共 AT Protocol AppView 匿名读取器
- **能做什么**：以 `--handle` 或 `--url`（bsky.app 帖子 / at:// URI）读取公开 profile、作者 feed 与帖子回复树；存 `bluesky-public-result.json`，含 `rows_returned`、`stop_reason`、`limitations` 与逐条计数；公开 AppView 无需 token。
- **不能/边界**：只覆盖 AppView 匿名开放端点；`searchPosts` 需鉴权（403），不读 Cookie/token/浏览器资料，无写操作、无身份轮换；`--depth`/`--feed-limit`/`--max` 只约束展开与输出，服务端窗口不可保证全量。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\bluesky\research_bluesky_public.py" --handle bsky.app --feed-limit 3 --max 3 --timeout 20 --output-dir "$OUT\bluesky_public"
  ```
  CLI：`--url` 或 `--handle` 二选一；--output-dir（必填）、--depth（默认 6）、--feed-limit（20）、--max（300）、--timeout（30）。
- **当前实测**：`LIVE`；`2026-12-27T16:58:35+08:00`；exit 0，1.69s；命令：`python -X utf8 <script> --handle bsky.app --feed-limit 3 --max 3 --timeout 20 --output-dir $R\bluesky_public`。 stdout：`{"schema": "research-bluesky-public-v1", "status": "ok", "stop_reason": "OK", "rows_returned": 3}`。 结果文件 `bluesky_public/bluesky-public-result.json`：`status=ok, rows_returned=3, stop_reason=OK`，profile=bsky.app。 回执：`receipts/F_other_platforms/_runlog/bluesky_public.json`。
- **常见误判**：把 `rows_returned=3` 当作账号全部帖子；把公开 AppView 当作可匿名全文搜索（searchPosts 403）；把 `--max` 当服务端总量保证。
- **依赖**：标准库 urllib/json/pathlib + `_paths`；无需 Node/Playwright、无第三方包。
- **建议组合**：作为 Bluesky 正文/回复入口；本组无其他 Bluesky 适配器，跨源索引需另找公共搜索。

## scripts/adapters/douban/research_douban_comment_replies.py

- **类型**：Adapter / 豆瓣小组主题根评论 + 单评论回复分支读取器（mobile rexxar）
- **能做什么**：按 `--topic-id` 或主题 URL 读取公开 rexxar 根评论，再对每个根调用公开单评论端点取 `replies`/`total_replies`；保存 3 份响应回执与 `douban-replies-result.json`，含 `roots_read`/`replies_read`/`complete=false`。
- **不能/边界**：不读登录态/Cookie/token/浏览器资料；`--max-roots`/`--max-replies-per-root` 限制窗口，API hint 不等于全树；无自动重试、无验证码处理。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\douban\research_douban_comment_replies.py" --topic-id 509431645 --max-roots 2 --max-replies-per-root 2 --timeout 15 --output-dir "$OUT\douban_comment_replies"
  ```
  CLI：`--url` 或 `--topic-id`；--output-dir（必填）、--proxy、--timeout（25）、--max-roots（200）、--max-replies-per-root（100）。
- **当前实测**：`LIVE`；`2026-12-27T16:59:54+08:00`；exit 0，1.63s；命令：`python -X utf8 <script> --topic-id 509431645 --max-roots 2 --max-replies-per-root 2 --timeout 15 --output-dir $R\douban_comment_replies`。 stdout：`{"schema": "research-douban-comment-replies-v1", "topic_id": "509431645", "roots_read": 2, "root_hint": 120, "replies_read": 0, "reply_hint": 0, "complete": false}`。 结果文件 `douban_comment_replies/douban-replies-result.json`：`roots_read=2, root_hint=120, replies_read=0, reply_hint=0, complete=false`，3 条响应回执均 200。 回执：`receipts/F_other_platforms/_runlog/douban_comment_replies.json`。
- **常见误判**：把 `root_hint=120` 或 `roots_read=2` 当作完整讨论；把 `replies_read=0` 解读为该主题无回复（本次仅取 2 个根且响应中 `total_replies=0`）；与 #4 的 rexxar 树结果混用计数。
- **依赖**：标准库 urllib/hashlib/re/json/pathlib + `_paths`。
- **建议组合**：与 #4 `research_douban_rexxar_tree.py` 互补（#4 取分页根+回复树），二者结果均可交 #5 `research_douban_topic_closure.py` 做闭合核验；#3 HTML 路径可作入口发现。

## scripts/adapters/douban/research_douban_group_topic.py

- **类型**：Adapter / 豆瓣小组公开探索页与主题 HTML 读取器
- **能做什么**：从 `/group/explore` 发现带 `_spm_id` 的第一方公开主题链接（或读取显式 `--topic-url`），抓主题 HTML 并解析正文与可见回复，写 `douban-group-result.json` 与原 HTML 回执。
- **不能/边界**：裸主题 URL 可能被拒（`access=denied`），只通过公开探索路径解析；不读 Cookie/token/浏览器资料，无自动重试；`--max-topics` 限定主题数，`complete=false`。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\douban\research_douban_group_topic.py" --max-topics 1 --timeout 20 --output-dir "$OUT\douban_group_topic"
  ```
  CLI：--topic-url、--no-resolve、--output-dir（必填）、--proxy、--max-topics（8）、--timeout（30）。
- **当前实测**：`LIVE`；`2026-12-27T16:59:44+08:00`；exit 2，1.17s；命令：`python -X utf8 <script> --max-topics 1 --timeout 20 --output-dir $R\douban_group_topic`。 stdout：`{"schema": "research-douban-group-topic-v1", "status": "failed", "topics_returned": 1, "replies_returned": 0}`。 `douban_group_topic/explore.html`（51185 B）与 `topic-1.html`（3020 B）；结果 `status=failed, topics_returned=1, replies_returned=0`，主题项 `title=豆瓣, body_text="", access=denied`。 回执：`receipts/F_other_platforms/_runlog/douban_group_topic.json`。
- **常见误判**：把 HTTP 200 当作拿到正文（本次 200 但 `body_text` 为空、`access=denied`）；以为裸主题 URL 总能直接抓；把探索页回执误作评论数据。
- **依赖**：标准库 urllib/html/re/hashlib/json + `_paths`。
- **建议组合**：先用本脚本从探索页拿允许的 `_spm_id` 链接，再以主题 ID 交给 #2/#4 rexxar 接口取结构化评论，最后用 #5 核闭合。

## scripts/adapters/douban/research_douban_rexxar_tree.py

- **类型**：Adapter / 豆瓣小组主题 rexxar 完整评论树采集器
- **能做什么**：以主题 URL 或数字 ID 分页取根评论（`roots-001.json` 等）并对每根取回复页，保存 `topic-detail.json`、全部页回执与 `douban-rexxar-tree-result.json`，含 `api_root_total`、`unique_comment_nodes`、`explicit_reply_fetches`。
- **不能/边界**：不读 Cookie/token/浏览器资料，不解验证码、不轮换身份；`--count`/`--max-root-pages`/`--max-reply-pages`/`--pause-seconds` 控制窗口与节流；响应总数只是 hint，`complete=false`。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\douban\research_douban_rexxar_tree.py" --topic 509431645 --count 1 --max-root-pages 1 --max-reply-pages 1 --timeout 15 --pause-seconds 0 --output-dir "$OUT\douban_rexxar_tree"
  ```
  CLI：--topic（必填）、--output-dir（必填）、--count（100）、--max-root-pages（20）、--max-reply-pages（10）、--timeout（20）、--pause-seconds（0.1）、--proxy。
- **当前实测**：`LIVE`；`2026-12-27T16:59:56+08:00`；exit 0，1.38s；命令：`python -X utf8 <script> --topic 509431645 --count 1 --max-root-pages 1 --max-reply-pages 1 --timeout 15 --pause-seconds 0 --output-dir $R\douban_rexxar_tree`。 stdout：`{"schema": "research-douban-rexxar-tree-v1", "api_root_total": 89, "unique_comment_nodes": 1, "explicit_reply_fetches": 0, "complete": false}`。 结果 `api_root_total=89, unique_comment_nodes=1, explicit_reply_fetches=0, complete=false`；`roots-001.json` 为 `count=1,total=89`，`topic-detail.json` 标题“新疆某企业食堂（不花钱）”。 回执：`receipts/F_other_platforms/_runlog/douban_rexxar_tree.json`。
- **常见误判**：把 `api_root_total=89` 当作已采到 89 条（本次仅 1 页/1 条）；把 `complete=false` 当脚本报错；把 `--count 1` 当总条数上限而非每页 count。
- **依赖**：标准库 urllib/hashlib/json/time + `_paths`。
- **建议组合**：与 #5 强耦合：同一 `--result-dir` 直接交给 `research_douban_topic_closure.py` 做 ID/总数/媒体闭合检查；与 #2 对照回复分支。

## scripts/adapters/douban/research_douban_topic_closure.py

- **类型**：Tool / 豆瓣主题匿名评论语料闭合核验器（离线）
- **能做什么**：读取 #4 生成的目录（根页、回复页、`topic-detail.json`、可选 `--media-receipt`），核对 API hint 总数、去重评论 ID、父回复数与主题 `comments_count`，写 `closure.json` 与 `problems` 列表。
- **不能/边界**：纯本地只读核验，不访问网络、不读 Cookie/token/浏览器资料；只能证明“已保存窗口”的内部一致性，不能补齐缺失页；本脚本返回 exit 2 表示闭合失败而非下载失败。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\douban\research_douban_topic_closure.py" --result-dir "$R\douban_rexxar_tree"
  ```
  CLI：--result-dir（必填）；--media-receipt（可选，媒体回执文件）。
- **当前实测**：`LIVE`；`2026-12-27T16:59:57+08:00`；exit 2，0.33s；命令：`python -X utf8 <script> --result-dir $R\douban_rexxar_tree`。 stdout：`{"schema": "research-douban-topic-closure-v1", "topic_id": "509431645", "root_unique": 1, "reply_unique": 0, "unique_comment_nodes": 1, "complete": false, "problems": ["root id count != api total", "unique nodes != roots + replies", "topic comments_count != unique nodes"]}`。 `douban_rexxar_tree/closure.json`：`root_total_hinted=89, root_unique=1, reply_total_hinted=0, topic_comments_count=120, unique_comment_nodes=1, complete=false`，`problems=["root id count != api total","unique nodes != roots + replies","topic comments_count != unique nodes"]`。 回执：`receipts/F_other_platforms/_runlog/douban_topic_closure.json`。
- **常见误判**：把 exit 2 当运行崩溃；把 `complete=false` 当闭合通过；只看 `root_unique` 不看 `problems`；把 `topic_comments_count=120` 当作可断言的全站评论数。
- **依赖**：标准库 hashlib/json/pathlib/datetime + `_paths`；依赖 #4 的产物目录结构和文件名。
- **建议组合**：必须跟在 #4 之后；若 `problems` 非空，应回到 #4 增大 `--count`/`--max-root-pages`/`--max-reply-pages` 重采后再核。

## scripts/adapters/facebook/research_adlicio_comments.py

- **类型**：Adapter / Adlicio 公共 BFF 多平台评论采样（Facebook/IG/TikTok/YouTube/Reddit/X）
- **能做什么**：对站点自有公共 BFF 发单次 POST，`--platform` 从 `TOOLS` 字典选平台，按帖子 URL 取有界公开评论窗口；写 `adlicio-comments-result.json`，附 `credential_handling`、`pagination` 与各字段。
- **不能/边界**：仅一次 POST、无翻页；`--platform` 仅接受 instagram/tiktok/youtube/facebook/reddit/x；服务失败时 `status=failed`、`error=adlicio_http_0`；不读登录态，hasMore/totalComments 只是 hint。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\facebook\research_adlicio_comments.py" --platform facebook --url https://www.facebook.com/NASA/posts/1587860636042640 --timeout 25 --output-dir "$OUT\adlicio_comments"
  ```
  CLI：--platform（必填，6 选 1）、--url（必填）、--output-dir（必填）、--proxy、--timeout（180）。
- **当前实测**：`LIVE`；`2026-12-27T17:00:11+08:00`；exit 0，5.50s；命令：`python -X utf8 <script> --platform facebook --url https://www.facebook.com/NASA/posts/1587860636042640 --timeout 25 --output-dir $R\adlicio_comments`。 stdout：`{"schema": "research-adlicio-comments-v1", "retrieved_at": "2026-12-27T09:00:17.250714+00:00", "status": "failed", "service": "adlicio_public_tool_bff", "platform": "facebook", "url": "https://www.facebook.com/NASA/posts/1587860636042640", "comments": [], "comments_returned": 0, "total_comments_hint": null, "has_more": null, "service_title": null, "error": "adlicio_http_0", "proxy_used": false, "pagination": {"complete": false, "reason": "public service window; hasMore/totalC…`。 结果 `status=failed, error=adlicio_http_0, comments_returned=0, total_comments_hint=null, has_more=null, proxy_used=false, credential_handling={user_cookie_read:false,login_state_read:false,browser_profile_used:false}`。 回执：`receipts/F_other_platforms/_runlog/adlicio_comments.json`。
- **常见误判**：把 `status=failed` 与 `adlicio_http_0` 当作“该帖无评论”；把 exit 0 当作采集成功；把 `--platform` 当任意平台字符串；把 service hint 当全量。
- **依赖**：标准库 urllib/json/re/pathlib + `_paths`；依赖 Adlicio 公共 BFF 可用性。
- **建议组合**：与 #7 `research_facebook_adlicio.py`（浏览器版）互为对照；Facebook 评论优先用 #8/#12 的实测可行路径。

## scripts/adapters/facebook/research_facebook_adlicio.py

- **类型**：Adapter / 匿名浏览器经 Adlicio 公共查看器读 Facebook 帖子评论
- **能做什么**：启动全新非持久匿名浏览器打开公共查看器页面，由页面自身公共端点按 `--url`/`--post-id` 取有界评论，记录站点签名流程但不导出 Cookie/token；`--max-comments` 控制目标数。
- **不能/边界**：需要 Node + Playwright/Chromium 浏览器运行时；`--timeout` 是整体浏览器预算，本次在 55s runner 超时下被截断；结果固定 `complete=false`，不读用户资料、不解验证码。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\facebook\research_facebook_adlicio.py" --url https://www.facebook.com/NASA/posts/1587860636042640 --max-comments 20 --timeout 30 --output-dir "$OUT\fb_adlicio"
  ```
  CLI：--url 或 --post-id、--output-dir（必填）、--max-comments（200）、--timeout（120）；无 `--proxy` 参数。
- **当前实测**：`LIVE`；`2026-12-27T17:00:57+08:00`；TIMEOUT，58.04s；命令：`python -X utf8 <script> --url https://www.facebook.com/NASA/posts/1587860636042640 --max-comments 20 --timeout 30 --output-dir $R\fb_adlicio`。 `timed_out=true`，58.04s 被 runner 55s 上限终止，stdout/stderr 均空；`receipts/F_other_platforms/fb_adlicio/` 目录为空，无结果 JSON。 回执：`receipts/F_other_platforms/_runlog/fb_adlicio_browser.json`。
- **常见误判**：把空输出目录当作“0 条评论”；把 `--timeout 30` 当纯 HTTP 超时（实际为浏览器任务预算且外层进程仍可超时）；与 #6 的 Adlicio BFF 直连混为一谈。
- **依赖**：标准库 + `_paths` + `research_tumblr_notes`（Node/Playwright 桥）；外部公共 Adlicio 查看器。
- **建议组合**：Facebook 评论区优先 #8（fb CLI 实测取 5 条评论/7 反应）与 #12（permalink 渲染 110 项）；#6/#7 仅作 Adlicio 双路径对照。

## scripts/adapters/facebook/research_facebook_cli.py

- **类型**：Adapter / 捆绑 fb 0.3.0 CLI 读取 Facebook 帖子、评论与反应
- **能做什么**：以 tier 0、每次新建 `--data-dir` 调用捆绑 `fb` 二进制的 `post`/`comments`/`reactions` 三个只读命令，保存 `fb-post.json`、`fb-comments.json`、`fb-reactions.json`、各自 stderr 与 `facebook-cli-result.json`。
- **不能/边界**：仅 tier 0 首屏公开评论，不登录、不读 Cookie；`--limit` 限制顶层评论数，公开 `total_comment_hint=686` 只是 hint；依赖捆绑二进制可用。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\facebook\research_facebook_cli.py" --url https://www.facebook.com/NASA/posts/1587860636042640 --limit 5 --timeout 10 --output-dir "$OUT\fb_cli"
  ```
  CLI：--url（必填）、--output-dir（必填）、--limit（30）、--proxy、--timeout（45）。
- **当前实测**：`LIVE`；`2026-12-27T17:01:57+08:00`；exit 0，13.92s；命令：`python -X utf8 <script> --url https://www.facebook.com/NASA/posts/1587860636042640 --limit 5 --timeout 10 --output-dir $R\fb_cli`。 stdout：`{"schema": "research-facebook-cli-v1", "status": "ok", "comments": 5, "reactions": 7, "total_hint": 686, "error": null}`。 结果 `status=ok, comments_returned=5, total_comment_hint=686, error=null, complete=false`；`fb-reactions.json` 7 类反应（Like 12906、Love 2011 等），3 个 stderr 文件均 0 B。 回执：`receipts/F_other_platforms/_runlog/fb_cli.json`。
- **常见误判**：把 `total_comment_hint=686` 当作已获取条数；把 `comments_returned=5` 当完整评论树（tier 0 仅首屏）；忽略 `complete=false`；与 #12 的 110 项渲染文本直接相加去重。
- **依赖**：标准库 subprocess/json/hashlib + `_paths` + 捆绑 `fb` 0.3.0 二进制。
- **建议组合**：与 #12（permalink 浏览器渲染）和 #11（m.facebook 回复体）配合：#8 取结构化反应与首屏评论，#12 扩评论窗口，#11 补回复正文。

## scripts/adapters/facebook/research_facebook_comment_plugin_boundary.py

- **类型**：Adapter / Facebook 匿名评论插件边界取证（脱敏落盘）
- **能做什么**：做两次无凭据 GET：公共 Graph comments 端点与旧版 `plugins/comments.php`，对响应做 token/identifier 脱敏后写 `graph-comments.sanitized.*`、`plugin-comments.sanitized.html` 与 `result.json`，保留原始字节 SHA-256。
- **不能/边界**：只记录边界：本次 Graph 端点 SSL EOF 无响应、插件端点重定向到 no_js shell，`available=false, comment_count=0`；不读 Cookie/token/浏览器资料、不解题，不能据此断言平台产品策略。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\facebook\research_facebook_comment_plugin_boundary.py" --timeout 15 --output-dir "$OUT\fb_plugin_boundary"
  ```
  CLI：--url（默认 `https://www.facebook.com/NASA/posts/1587860636042640`）、--output-dir（必填）、--timeout（30）、--proxy。
- **当前实测**：`LIVE`；`2026-12-27T17:00:17+08:00`；exit 0，7.04s；命令：`python -X utf8 <script> --timeout 15 --output-dir $R\fb_plugin_boundary`。 stdout：`{"ok": true, "schema": "research-facebook-comment-plugin-boundary-v1", "boundary": "FACEBOOK_ANONYMOUS_COMMENT_PLUGIN_SHELL", "available": false, "complete": false, "comment_count": 0, "sanitized_files": ["graph-comments.sanitized.empty", "plugin-comments.sanitized.html"], "redactions": [0, 14], "output_dir": "C:\\Users\\hghas\\Documents\\deepseek-harness\\default-workspace\\_adapter-audit\\receipts\\F_other_platforms\\fb_plugin_boundary"}`。 `result.json`：`ok=true, boundary=FACEBOOK_ANONYMOUS_COMMENT_PLUGIN_SHELL, available=false, complete=false, comment_count=0, redactions=[0,14]`；`graph-comments.json` 记 `URLError [SSL: UNEXPECTED_EOF_WHILE_READING]`，`plugin-comments.json` 为 200/20076 B 的 shell。 回执：`receipts/F_other_platforms/_runlog/fb_plugin_boundary.json`。
- **常见误判**：把 `ok=true` 当成“插件可用/拿到评论”；把插件退役与帖子 permalink 线程（#12）混同；把脱敏后的 SHA-256 当原始正文。
- **依赖**：标准库 urllib/re/hashlib/json + `_paths`。
- **建议组合**：用于说清“插件端点不可用”边界，再改用 #12 permalink 或 #8 CLI 取真实评论；#9 的 `result.json` 可直接作为边界证据。

## scripts/adapters/facebook/research_facebook_jina_comments.py

- **类型**：Adapter / 经 Jina Reader 取 Facebook 公开评论与回复样本
- **能做什么**：匿名调用 `research_jina_reader` 渲染公开帖子 URL，脱敏 `__cft__`/`__tn__` 签名参数与 blob URL 后写 `jina-redacted.txt` 与 `facebook-jina-comments-result.json`。
- **不能/边界**：第三方 Reader 通道，不读登录态/资料；Reader 返回 403 时 `status=failed, stop_reason=HTTPError, nodes=0`；读不到评论时 `complete=false`，无自动绕过。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\facebook\research_facebook_jina_comments.py" --url https://www.facebook.com/NASA/posts/1587860636042640 --timeout 20 --output-dir "$OUT\fb_jina"
  ```
  CLI：--url（必填）、--output-dir（必填）、--proxy、--timeout（30）。
- **当前实测**：`LIVE`；`2026-12-27T17:00:25+08:00`；exit 2，1.03s；命令：`python -X utf8 <script> --url https://www.facebook.com/NASA/posts/1587860636042640 --timeout 20 --output-dir $R\fb_jina`。 stdout：`{"status": "failed", "nodes": 0, "hint": null, "complete": false}`。 结果 `status=failed, stop_reason=HTTPError, nodes=0, unique_nodes=0, complete=false`；`reader_attempts[0]` 为 `https://r.jinaai.cn/`、`http_status=403`、`endpoint_failover=false`；`jina-redacted.txt` 为空（2 B）。 回执：`receipts/F_other_platforms/_runlog/fb_jina_comments.json`。
- **常见误判**：把 exit 2 当参数错误（实为 Reader HTTP 403 导致的失败退出）；把空 Markdown 当帖子无评论；认为 Jina 能替代浏览器拿到 Facebook 评论正文。
- **依赖**：标准库 urllib/hashlib/re + `_paths` + `research_jina_reader`；外部 Reader 端点。
- **建议组合**：仅作 Jina 回退路径；Facebook 正文优先 #12/#8/#11，本组其他 Jina 适配器（#14/#25/#27）可共用同一 Reader 诊断。

## scripts/adapters/facebook/research_facebook_mobile_replies.py

- **类型**：Adapter / m.facebook.com 匿名移动页回复体读取器
- **能做什么**：用全新匿名浏览器上下文打开移动版帖子页，渲染公开评论线程，支持 `--comment-id` 指定目标根、`--scrolls`/`--expand-passes` 展开，提取回复正文与可见评论并写 `facebook-mobile-replies-result.json`。
- **不能/边界**：不导入 Cookie/token/用户资料；`--no-expand --scrolls 0` 为最小窗口，本次 `target_roots=0, replies=0` 但 `other_visible_comments=70`；`parent_hint` 来自公开 permalink 查询而非已验证服务端父 ID，`complete=false`。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\facebook\research_facebook_mobile_replies.py" --url https://m.facebook.com/NASA/posts/1587860636042640 --scrolls 0 --no-expand --timeout 20 --output-dir "$OUT\fb_mobile"
  ```
  CLI：--url（必填）、--comment-id（可重复/逗号分隔）、--output-dir（必填）、--proxy、--scrolls（4）、--expand-passes（2）、--no-expand、--timeout（90）。
- **当前实测**：`LIVE`；`2026-12-27T17:02:12+08:00`；exit 0，15.75s；命令：`python -X utf8 <script> --url https://m.facebook.com/NASA/posts/1587860636042640 --scrolls 0 --no-expand --timeout 20 --output-dir $R\fb_mobile`。 stdout：`{"schema": "research-facebook-mobile-replies-v1", "status": "ok", "root_ids": [], "target_roots": 0, "replies": 0, "other_visible": 70}`。 结果 `status=ok, root_ids=[], target_roots=0, replies=0, other_visible=70, complete=false`；`page_text_chars=29483`，`reply_expansion.enabled=false`。 回执：`receipts/F_other_platforms/_runlog/fb_mobile_replies.json`。
- **常见误判**：把 `status=ok` 当成已取回复（本次未给 `--comment-id` 且禁用了展开）；把 `other_visible=70` 当结构化回复树；把 `parent_hint` 当服务端确认的父子关系。
- **依赖**：标准库 urllib/base64/hashlib/json + `_paths` + `research_douyin_comments`（浏览器桥）+ CloakBrowser Chromium。
- **建议组合**：先用 #8/#12 拿根评论 ID，再以 `--comment-id` 跑本脚本并启用 `--expand-passes` 取回复体。

## scripts/adapters/facebook/research_facebook_permalink_comments.py

- **类型**：Adapter / Facebook 页面帖子 permalink 匿名渲染评论读取器
- **能做什么**：以真实无头浏览器打开 Page 帖子 permalink，等待 DOM 渲染并滚动，抽取 `role=article` 的评论节点（作者、正文、相对时间、comment_id），写 `facebook-permalink-comments-result.json`。
- **不能/边界**：不用已退役的 Comments 插件；普通 HTTP 返回 400，必须有浏览器引擎；不读 Cookie/凭据；`--wait-ms`/`--scrolls` 控制窗口，logged-out 仅首屏约 10 条评论，本次 `items=110` 含非评论节点，`complete` 未标真。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\facebook\research_facebook_permalink_comments.py" --url https://www.facebook.com/NASA/posts/1587860636042640 --wait-ms 4000 --scrolls 0 --output-dir "$OUT\fb_permalink"
  ```
  CLI：--url（必填）、--output-dir（必填）、--proxy、--wait-ms（12000）、--scrolls（3）、--headed；无单独 --timeout。
- **当前实测**：`LIVE`；`2026-12-27T17:00:28+08:00`；exit 0，20.20s；命令：`python -X utf8 <script> --url https://www.facebook.com/NASA/posts/1587860636042640 --wait-ms 4000 --scrolls 0 --output-dir $R\fb_permalink`。 stdout：`{"schema": "research-facebook-permalink-comments-v1", "status": "ok", "stop_reason": "OK", "comments_returned": 110}`。 结果 `status=ok, stop_reason=OK, comments_returned=110, browser_used=true, cookies_read=false, credentials_persisted=false`；`items` 110 项（首项 `id=fb_0,kind=comment`）。 回执：`receipts/F_other_platforms/_runlog/fb_permalink_comments.json`。
- **常见误判**：把 `comments_returned=110` 当 110 条独立评论（结果含 article 等非纯评论 DOM 节点，limitations 明确首屏仅约 10 条）；把 #9 插件退役等同于 permalink 不可用；把 `--wait-ms 4000` 当 HTTP 超时。
- **依赖**：标准库 base64/json/pathlib + `playwright` + `_paths`。
- **建议组合**：Facebook 匿名评论首选（本次最有效）；与 #8 反应/首屏数据、#11 回复体组合，覆盖正文+反应+回复。

## scripts/adapters/fliggy/research_fliggy_detail.py

- **类型**：Adapter / 飞猪旅行商品详情与可见评价匿名浏览器读取器
- **能做什么**：以全新非持久浏览器打开 `traveldetail.fliggy.com` 商品页，投影标题、价格、行程、评分与可见评价/卖家回复，存渲染文本与 SHA-256 回执（schema `research-fliggy-detail-v1`）。
- **不能/边界**：不读登录态/Cookie/token/资料；遇阿里滑块验证码仅记录边界不解；需要 Node + Playwright 浏览器；评价仅页面可见窗口，`complete=false`。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\fliggy\research_fliggy_detail.py" --item-id 123456 --output-dir "$OUT\fliggy_detail" --timeout 45
  ```
  CLI：--url 或 --item-id；--output-dir（必填）、--proxy、--timeout（45）。
- **当前实测**：CLI_HELP_ONLY；本组当前回执目录 `receipts/F_other_platforms/` 下无该脚本的 `_runlog`/结果记录，故仅能给出源码级信息，不引用其他组的实测或历史案例；未执行 LIVE（浏览器+滑块风险的最小预算未验证）。
- **常见误判**：把 `complete=false` 当脚本错误；把 DOM 可见评价窗口当全量评价；把滑块边界当“商品无评价”；以为无需 Node/Playwright。
- **依赖**：标准库 hashlib/json/re/subprocess + `_paths` + `research_tumblr_notes`（Node/Playwright 桥）。
- **建议组合**：先跑 #13 浏览器详情；若遇滑块验证码再切 #14 Jina Reader 回退取标题/正文摘要（不覆盖评价）。

## scripts/adapters/fliggy/research_fliggy_jina_detail.py

- **类型**：Adapter / 经 Jina Reader 读取飞猪公开商品详情（回退路径）
- **能做什么**：以 `--item` 指定的公开 URL/ID 通过 `research_jina_reader` 匿名取 Markdown，存原始文本与 SHA-256，并投影标题、章节标题与短正文摘录（schema `research-fliggy-jina-detail-v1`）。
- **不能/边界**：不读登录态/资料；Reader 抓取发生在评价异步渲染之前，因此不覆盖评价，`complete=false`；第三方通道可用性不受本机代理以外控制。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\fliggy\research_fliggy_jina_detail.py" --item "https://traveldetail.fliggy.com/item.htm?id=123456" --output-dir "$OUT\fliggy_jina" --timeout 60
  ```
  CLI：--item（必填）、--output-dir（必填）、--proxy、--timeout（60）。
- **当前实测**：CLI_HELP_ONLY；本组当前回执目录 `receipts/F_other_platforms/` 下无该脚本的 `_runlog`/结果记录，不引用其他组的实测或历史案例；未执行 LIVE（仅作 #13 的 Jina 回退路径）。
- **常见误判**：把 Reader Markdown 当完整商品评价来源；把 exit 0/完整标题当评价覆盖；把 #13 的浏览器评价与 #14 的详情摘录合并 dupe 计数。
- **依赖**：标准库 hashlib/json/re + `_paths` + `research_jina_reader`。
- **建议组合**：与 #13 配对：#13 主取可见评价，#14 在滑块拦截时补标题与正文摘录；勿用 #14 代替评价采集。

## scripts/adapters/github/research_github.py

- **类型**：Adapter / GitHub 公共 REST 匿名读取（repo/file/issues/search）
- **能做什么**：以匿名 GitHub REST 读仓库元数据、文件内容、issues 与仓库/代码搜索，支持 `--mode {auto,repo,file,issues,search}`、`--url` 或 `--owner/--repo/--path/--query`，写 `result.json`、`run-summary.json`。
- **不能/边界**：匿名限额 60 请求/小时、search 10 请求/分钟；不读 token/凭据；请求经共享 fetch 回退梯（同一机器直连 TLS 不稳定）；`--limit` 限制条数，结果仍有 `complete` 标记。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\github\research_github.py" --url https://github.com/psf/requests --mode repo --limit 3 --timeout 20 --output-dir "$OUT\github"
  ```
  CLI：--mode（auto/repo/file/issues/search，默认 auto）、--url、--owner、--repo、--path、--query、--state（all/open/closed）、--limit（10）、--timeout（30.0）、--output-dir（必填）。
- **当前实测**：`LIVE`；`2026-12-27T16:58:38+08:00`；exit 0，2.27s；命令：`python -X utf8 <script> --url https://github.com/psf/requests --mode repo --limit 3 --timeout 20 --output-dir $R\github`。 stdout：`{"schema": "research-github-v1", "ok": true, "rows_returned": 2, "stop_reason": "OK", "access_mode": "anonymous"}`。 stdout `{"schema":"research-github-v1","ok":true,"rows_returned":2,"stop_reason":"OK","access_mode":"anonymous"}`；`result.json` 中 `complete=true`、2 条 repo 项（psf/requests 等）。 回执：`receipts/F_other_platforms/_runlog/github.json`。
- **常见误判**：把 `rows_returned=2` 当 GitHub 仓库总数；以为可用匿名 API 抓私有仓库或无限翻页；把 `--mode auto` 当能自动推断所有参数组合。
- **依赖**：标准库 urllib/base64/ssl/json + `_paths` + `research_egress_probe`、`research_fetch_fallback`。
- **建议组合**：作为一手代码/issue 源独立使用；若需社媒讨论可与 #31 V2EX 或 Zhihu 系列并列，无直接依赖。

## scripts/adapters/kuaishou/research_kuaishou_amagi_comments.py

- **类型**：Adapter / 快手 H5 amagi 签名器匿名评论采集
- **能做什么**：调用捆绑 Node 运行时内的 amagi H5 签名器请求公开评论，按 `--photo-id`/`--url` 与 `--number`（1..500）取根/子评论节点，保存原始 H5 响应与 SHA-256 及 `kuaishou-amagi-result.json`。
- **不能/边界**：站点签名参数只在 Node 内部生成、不写入回执；不读登录态/Cookie/浏览器资料、不解验证码；服务 `commentCount` 只是 hint，`complete=false`，`--timeout` 为子进程上限。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\kuaishou\research_kuaishou_amagi_comments.py" --photo-id 3x9kmrx3z8qi6xa --number 10 --timeout 45 --output-dir "$OUT\ks_amagi"
  ```
  CLI：--url 或 --photo-id；--output-dir（必填）、--number（50，1..500）、--node（node）、--timeout（180）。
- **当前实测**：`LIVE`；`2026-12-27T17:03:03+08:00`；exit 0，10.51s；命令：`python -X utf8 <script> --photo-id 3x9kmrx3z8qi6xa --number 10 --timeout 45 --output-dir $R\ks_amagi`。 stdout：`{"status": "ok", "roots_returned": 1, "children_returned": 0, "nodes": 1, "comment_count_hint": 1, "stop_reason": "bounded_request", "complete": false}`。 stdout `{"status":"ok","roots_returned":1,"children_returned":0,"nodes":1,"comment_count_hint":1,"stop_reason":"bounded_request","complete":false}`；`receipts/comments.json`（15590 B）、`receipts/video.json`（1858 B）。 回执：`receipts/F_other_platforms/_runlog/ks_amagi_comments.json`。
- **常见误判**：把 `comment_count_hint=1` 当全站评论总数；把 `--number 10` 当实际返回条数；把 `stop_reason=bounded_request` 当游标耗尽；把签名参数当作可手工重放。
- **依赖**：标准库 subprocess/shutil/tempfile/hashlib + `_paths` + 捆绑 Node amagi 签名运行时。
- **建议组合**：与 #22（tesla GraphQL）并列采集，二者结果交 #18 `research_kuaishou_comment_union.py` 合并；#17 用 #16+tesla+可选媒体结果做闭合判定。

## scripts/adapters/kuaishou/research_kuaishou_comment_closure.py

- **类型**：Adapter / 快手公开评论树闭合判定（hint 分解 + 双路由对照）
- **能做什么**：重跑 amagi H5 与 tesla GraphQL 两个匿名窗口，核对 `service_hint == root_rows + child_rows`、游标 `no_more`、重复根 ID 记账、tesla 是否引入新 ID，并结合 `--media-result` 判定闭合，写 `kuaishou-comment-closure-result.json`。
- **不能/边界**：不读登录态/Cookie/token/资料、不解验证码、不轮换身份；需 Node amagi + Python requests 双通道；`complete=false` 表示仍有未证实部分（本次 `media_downloaded_and_read=false`），exit 2 表示窗口未闭合。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\kuaishou\research_kuaishou_comment_closure.py" --photo-id 3x9kmrx3z8qi6xa --number 10 --max-pages 1 --sub-pages 1 --timeout 45 --output-dir "$OUT\ks_closure"
  ```
  CLI：--photo-id（必填）、--output-dir（必填）、--number（500）、--max-pages（20）、--sub-pages（10）、--timeout（300）、--media-result（已有 `kuaishou-video-media-result.json`）。
- **当前实测**：`LIVE`；`2026-12-27T17:03:21+08:00`；exit 2，6.06s；命令：`python -X utf8 <script> --photo-id 3x9kmrx3z8qi6xa --number 10 --max-pages 1 --sub-pages 1 --timeout 45 --output-dir $R\ks_closure`。 stdout：`{"schema": "research-kuaishou-comment-closure-v1", "photo_id": "3x9kmrx3z8qi6xa", "service_hint": 1, "root_rows": 1, "child_rows": 0, "hint_equals_rows": true, "duplicate_root_ids": [], "unique_root_count": 1, "unique_child_count": 0, "unique_total": 1, "duplicate_accounting": true, "amagi_cursor": "no_more", "cursor_exhausted": true, "tesla_exhausted": true, "tesla_only_ids": [], "media_downloaded_and_read": false, "complete": false, "child_groups": {}}`。 stdout `{"schema":"research-kuaishou-comment-closure-v1","service_hint":1,"root_rows":1,"child_rows":0,"hint_equals_rows":true,"amagi_cursor":"no_more","cursor_exhausted":true,"tesla_exhausted":true,"media_downloaded_and_read":false,"complete":false}`；`ks_closure/amagi.stdout.txt` 与 `ks_closure/tesla.stdout.txt` 均存在。 回执：`receipts/F_other_platforms/_runlog/ks_comment_closure.json`。
- **常见误判**：把 `hint_equals_rows=true` 或 `cursor_exhausted=true` 当全量闭合（还需媒体读取与双路由无新 ID）；把 exit 2 当脚本安装失败；忽略 `complete_basis` 中的条件限定。
- **依赖**：标准库 subprocess/json/hashlib + `_paths` + amagi Node 桥 + `research_kuaishou_tesla_tree.py`（requests）；可选 #23 媒体结果。
- **建议组合**：在 #16 与 #22 取到同一 photo_id 后运行；若要满足 `media_downloaded_and_read=true`，需先以 #23 产出 `--media-result` 再重跑。

## scripts/adapters/kuaishou/research_kuaishou_comment_union.py

- **类型**：Tool / 快手双匿名路由（tesla + amagi）评论集合并（离线）
- **能做什么**：读取 #22 的 tesla 树结果与 #16 的 amagi 结果 JSON，按评论 ID 归一化为统一节点集，保留根/子边，复制原始回执与 SHA-256，写 `kuaishou-comment-union-result.json`。
- **不能/边界**：纯本地合并，不联网、不读凭据、不解题；仅合并已传入的两份结果，hint 不是覆盖率，`complete=false`，不自动补齐另一条路由的缺页。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\kuaishou\research_kuaishou_comment_union.py" --tesla "$R\ks_tesla\kuaishou-tesla-tree-result.json" --amagi "$R\ks_amagi\kuaishou-amagi-result.json" --output-dir "$OUT\ks_union"
  ```
  CLI：--tesla（必填，#22 结果 JSON）、--amagi（必填，#16 结果 JSON）、--output-dir（必填）。
- **当前实测**：`LIVE`；`2026-12-27T17:03:21+08:00`；exit 0，0.45s；命令：`python -X utf8 <script> --tesla $R\ks_tesla\kuaishou-tesla-tree-result.json --amagi $R\ks_amagi\kuaishou-amagi-result.json --output-dir $R\ks_union`。 stdout：`{"schema": "research-kuaishou-comment-union-v1", "status": "ok", "photo_id": "3x9kmrx3z8qi6xa", "route_counts": {"tesla": 1, "amagi": 1}, "hint": {"tesla_root_total": 1, "amagi_root_total": 1}, "union_nodes": 1, "union_roots": 1, "union_children": 0, "new_vs_tesla": 0, "complete": false}`。 stdout `{"schema":"research-kuaishou-comment-union-v1","status":"ok","photo_id":"3x9kmrx3z8qi6xa","route_counts":{"tesla":1,"amagi":1},"union_nodes":1,"union_roots":1,"union_children":0,"new_vs_tesla":0,"complete":false}`；输出目录含 `tesla-result.json`、`amagi-result.json`、`tesla-roots-p1.json`。 回执：`receipts/F_other_platforms/_runlog/ks_comment_union.json`。
- **常见误判**：把 `route_counts` 相加（1+1=2）当作并集条数（实际 `union_nodes=1`）；以为会自动重跑采集；把 `new_vs_tesla=0` 当两路由永远等价。
- **依赖**：标准库 json/hashlib/shutil/pathlib + `_paths`；输入依赖 #16 与 #22 的结果文件。
- **建议组合**：标准后处理：#16 + #22 → #18；需要媒体证据再串 #23/#17。

## scripts/adapters/kuaishou/research_kuaishou_dom_comments.py

- **类型**：Adapter / 快手桌面页 DOM 匿名评论读取器（浏览器桥）
- **能做什么**：以全新非持久桌面浏览器打开快手短视频页，绕过被验证码挡住的 GraphQL 评论 API，从渲染 DOM 抽取评论项并保存 `kuaishou-dom-comments-result.json`、`comments.json`、`comments_expanded.json`、`expanders.json`。
- **不能/边界**：不读 Cookie/token/浏览器资料、不解题；`--expands` 限制“查看更多回复”展开次数（本次 0），`complete=false`；需要 Node + Playwright 浏览器运行时。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\kuaishou\research_kuaishou_dom_comments.py" --video-id 3x9kmrx3z8qi6xa --expands 0 --timeout 25 --output-dir "$OUT\ks_dom"
  ```
  CLI：--url 或 --video-id；--output-dir（必填）、--proxy、--timeout（45）、--expands（8）。
- **当前实测**：`LIVE`；`2026-12-27T17:03:38+08:00`；exit 0，30.38s；命令：`python -X utf8 <script> --video-id 3x9kmrx3z8qi6xa --expands 0 --timeout 25 --output-dir $R\ks_dom`。 stdout：`{"schema": "research-kuaishou-dom-comments-v1", "video_id": "3x9kmrx3z8qi6xa", "comments_read": 1, "expander_nodes": 0, "complete": false}`。 stdout `{"schema":"research-kuaishou-dom-comments-v1","video_id":"3x9kmrx3z8qi6xa","comments_read":1,"expander_nodes":0,"complete":false}`；`comments.json`/`comments_expanded.json` 各 1 项，`expanders.json` 0 项，`result.json` 为 `null`。 回执：`receipts/F_other_platforms/_runlog/ks_dom_comments.json`。
- **常见误判**：把 DOM 1 条当该作品全部评论；把 `result.json` 为 null 当写盘失败（结果主文件是 `kuaishou-dom-comments-result.json`）；把 `--expands 0` 当无子回复。
- **依赖**：标准库 os/re/json/hashlib/subprocess + `_paths` + `research_tumblr_notes`（Node/Playwright 桥）。
- **建议组合**：当 #22 GraphQL 或 #16 amagi 受限时的 DOM 补充视图；与 #21 子评论窗口对照，不直接替代结构化树。

## scripts/adapters/kuaishou/research_kuaishou_h5_photo.py

- **类型**：Adapter / 快手无签名 H5REST 公开作品元数据读取器
- **能做什么**：匿名 POST `https://c.kuaishou.com/rest/wd/ugH5App/photo/simple/info`（仅 photoId），保存原始 JSON `photo-info.json` 与 `kuaishou-photo-result.json`；`--probe-comments` 可记录无签名评论端点的类型化边界。
- **不能/边界**：不读签名/token/Cookie/浏览器资料，不做登录；`--url`/`--photo-id` 二者至少给一；仅元数据与媒体 URL，不含评论树，`complete=false`；可选 `--proxy`。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\kuaishou\research_kuaishou_h5_photo.py" --photo-id 3x9kmrx3z8qi6xa --timeout 20 --output-dir "$OUT\ks_h5_photo"
  ```
  CLI：--url、--photo-id；--output-dir（必填）、--proxy、--probe-comments（开关）、--timeout（30）。
- **当前实测**：`LIVE`；`2026-12-27T17:02:58+08:00`；exit 0，0.84s；命令：`python -X utf8 <script> --photo-id 3x9kmrx3z8qi6xa --timeout 20 --output-dir $R\ks_h5_photo`。 stdout：`{"schema": "research-kuaishou-h5-photo-v1", "status": "ok", "photo_id": "3x9kmrx3z8qi6xa"}`。 stdout `{"schema":"research-kuaishou-h5-photo-v1","status":"ok","photo_id":"3x9kmrx3z8qi6xa"}`；`photo-info.json` 含 `result/counts/photo/serialInfo`，响应回执 200/9763 B。 回执：`receipts/F_other_platforms/_runlog/ks_h5_photo.json`。
- **常见误判**：把 `status=ok` 当已采到评论；把 H5REST 元数据当完整视频/互动数据；以为 `--probe-comments` 能绕过评论签名。
- **依赖**：标准库 urllib/json/hashlib/re + `_paths`。
- **建议组合**：作为快手链路入口：取 `photo_id` 与媒体 URL 后供 #23 下载，并驱动 #22/#16/#17/#18 的评论采集。

## scripts/adapters/kuaishou/research_kuaishou_sub_gate.py

- **类型**：Adapter / 快手页面自身子评论 GraphQL 窗口观测器
- **能做什么**：全新匿名浏览器打开公开短视频页，点击 `.more-sub-expand` 控件，保留页面自身 GraphQL 请求/响应与摘要（本次 12 个 `graphql-N.json`），写 `kuaishou-sub-gate-result.json`。
- **不能/边界**：只观测站点自身发出的子评论请求，不伪造签名重放、不登录、不读 Cookie/token/资料、不解验证码；`sub_comment_requests`/`sub_comment_rows` 受页面窗口与 captcha pointer 限制，`complete=false`。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\kuaishou\research_kuaishou_sub_gate.py" --url https://www.kuaishou.com/short-video/3x9kmrx3z8qi6xa --timeout 30 --output-dir "$OUT\ks_subgate"
  ```
  CLI：--url（必填）、--output-dir（必填）、--proxy、--timeout（60）。
- **当前实测**：`LIVE`；`2026-12-27T17:04:12+08:00`；exit 0，35.33s；命令：`python -X utf8 <script> --url https://www.kuaishou.com/short-video/3x9kmrx3z8qi6xa --timeout 30 --output-dir $R\ks_subgate`。 stdout：`{"schema": "research-kuaishou-sub-gate-v1", "sub_comment_requests": 0, "sub_comment_rows": 0, "captcha_pointer_present": false, "complete": false}`。 stdout `{"schema":"research-kuaishou-sub-gate-v1","sub_comment_requests":0,"sub_comment_rows":0,"captcha_pointer_present":false,"complete":false}`；`graphql-11.json` 含 `Need captcha` 错误与 `captcha` 指针，12 份 GraphQL 记录落盘。 回执：`receipts/F_other_platforms/_runlog/ks_sub_gate.json`。
- **常见误判**：把 `captcha_pointer_present=false` 与 `sub_comment_requests=0` 当“无子评论”；把保存的 12 份 GraphQL JSON 当已解码回复集合；把页面点击观测当可控翻页 API。
- **依赖**：标准库 os/re/json/hashlib/subprocess + `_paths` + `research_tumblr_notes`（Node/Playwright 桥）。
- **建议组合**：当 #22 子回复不足时作边界佐证；结构化回复优先 #22/#16/#18，浏览器视图用 #19 补充。

## scripts/adapters/kuaishou/research_kuaishou_tesla_tree.py

- **类型**：Adapter / 快手 tesla GraphQL 匿名根/子评论树
- **能做什么**：对 `https://www.kuaishou.com/graphql` 的 `teslaCommentList`/`teslaSubCommentList` 按 `pcursor` 翻根页（`roots-p1.json` 等），并按 `subCommentCount>0` 取子回复，保留原始响应与 SHA-256，写 `kuaishou-tesla-tree-result.json`。
- **不能/边界**：匿名桌面 UA 会话，不读 Cookie 值/token/浏览器资料、不解验证码、不轮换身份；`--max-pages`/`--sub-pages` 限定页数；服务计数只是 hint，隐藏/删除项不可排除，`complete=false`。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\kuaishou\research_kuaishou_tesla_tree.py" --photo-id 3x9kmrx3z8qi6xa --max-pages 1 --sub-pages 1 --timeout 15 --output-dir "$OUT\ks_tesla"
  ```
  CLI：--photo-id（必填，ID 或 URL）、--output-dir（必填）、--max-pages（20）、--sub-pages（10）、--timeout（20）。
- **当前实测**：`LIVE`；`2026-12-27T17:03:00+08:00`；exit 0，1.61s；命令：`python -X utf8 <script> --photo-id 3x9kmrx3z8qi6xa --max-pages 1 --sub-pages 1 --timeout 15 --output-dir $R\ks_tesla`。 stdout：`{"schema": "research-kuaishou-tesla-tree-v1", "status": "ok", "photo_id": "3x9kmrx3z8qi6xa", "roots_returned": 1, "children_returned": 0, "nodes": 1, "root_total_hint": 1, "child_hint_sum": 0, "complete": false}`。 stdout `{"schema":"research-kuaishou-tesla-tree-v1","status":"ok","photo_id":"3x9kmrx3z8qi6xa","roots_returned":1,"children_returned":0,"nodes":1,"root_total_hint":1,"child_hint_sum":0,"complete":false}`；`roots-p1.json` 响应 200/301 B。 回执：`receipts/F_other_platforms/_runlog/ks_tesla_tree.json`。
- **常见误判**：把 `root_total_hint=1` 当完整评论数；把旧 `visionCommentList` 与 tesla 端点混用；把 `--sub-pages 1` 当每根只取 1 条而非 1 页；忽略 `complete=false`。
- **依赖**：标准库 hashlib/json/pathlib + 第三方 `requests` + `_paths`。
- **建议组合**：快手匿名评论主路由；与 #16 并列喂给 #18 合并，并供 #17 做双路由闭合对照。

## scripts/adapters/kuaishou/research_kuaishou_video_media.py

- **类型**：Adapter / 快手公开作品媒体下载、抽帧与 ASR（CLI_HELP 级）
- **能做什么**：按 `--photo-id` 或 `--h5-result` 获取公开媒体 URL，下载视频/图片（单文件上限 `--max-filesize-mb`），抽 `--frame-count` 帧并对前 `--asr-seconds` 做语音识别，写 `kuaishou-video-media-result.json`。
- **不能/边界**：不读 Cookie/token/浏览器资料；含媒体下载与抽帧/ASR，可能触发大流量与较长运行时间；`--output-dir` 必填；需要 H5 元数据或 photo-id，且抽帧/ASR 依赖本机媒体工具链。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\kuaishou\research_kuaishou_video_media.py" --help
  ```
  CLI：--photo-id、--h5-result、--output-dir（必填）、--proxy（默认环境 HTTP(S)_PROXY）、--timeout（60）、--max-filesize-mb（100）、--frame-count（6）、--asr-seconds（30）。当前回执只验证到 `--help`。
- **当前实测**：`CLI_HELP`；`2026-12-27T17:04:49+08:00`；exit 0，0.70s；命令：`python -X utf8 <script> --help`。 stdout：`usage: research_kuaishou_video_media.py [-h] [--photo-id PHOTO_ID]
                                        [--h5-result H5_RESULT]
                                        --output-dir OUTPUT_DIR
                                        [--proxy PROXY] [--timeout TIMEOUT]
                                        [--max-filesize-mb MAX_FILESIZE_MB]
                                        [--frame-count FRAME_COUNT]
                                        [--asr-seconds ASR_SECOND…`。 stdout 为完整 `usage: research_kuaishou_video_media.py ...` 参数清单，exit 0；未跑 LIVE（媒体下载/抽帧/ASR 不属于最小只读预算）。 回执：`receipts/F_other_platforms/_runlog/ks_video_media_help.json`。
- **常见误判**：把 `--help` exit 0 当媒体/ASR 已可用；把单文件 `--max-filesize-mb` 当总下载预算；忽略它可能是 #17 闭合判定 `media_downloaded_and_read=true` 的前置。
- **依赖**：标准库 urllib/os/hashlib/subprocess + `_paths` + `research_kuaishou_h5_photo` + 本机抽帧/ASR 外部工具。
- **建议组合**：先 #20 取 H5 元数据 → 本脚本下载并抽帧 → 把 `kuaishou-video-media-result.json` 作为 #17 `--media-result` 输入。

## scripts/adapters/mafengwo/research_mafengwo_poi_comments.py

- **类型**：Adapter / 马蜂窝 POI 评论匿名 pagelet API 读取器
- **能做什么**：读公开 `pagelet.mafengwo.cn` 的 `poiCommentListApi`，按 `--poi-id`、`--types`（默认 `0,1` 两个不相交匿名窗口）、`--pages` 翻页，投影评论 HTML 至公开字段；仅存响应 SHA-256，写 `research-mafengwo-poi-comments-v1`。
- **不能/边界**：不读登录态/Cookie/token/浏览器资料；每页固定 15 条（`--page-size-note` 仅为保留开关），`--repeat-stop` 连续重复页停止；五页上限类服务窗口使结果有界，`complete=false`。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\mafengwo\research_mafengwo_poi_comments.py" --poi-id 123456 --pages 5 --output-dir "$OUT\mafengwo_poi_comments"
  ```
  CLI：--poi-id（必填）、--types（默认 0,1）、--pages（20）、--page-size-note（保留开关）、--pace（0.05）、--repeat-stop（2）、--timeout（20）、--proxy、--output-dir（必填）。
- **当前实测**：CLI_HELP_ONLY；本组当前回执目录 `receipts/F_other_platforms/` 下无该脚本的 `_runlog`/结果记录，不引用其他组的实测或历史案例；未执行 LIVE（需具体 POI 与多页预算）。
- **常见误判**：把 `--page-size-note` 当可调整每页条数（源码注明保留、端点固定 15）；把 `types=0,1` 当评论分类标签（实为两个不相交匿名窗口）；把 SHA-256 回执当评论正文落盘。
- **依赖**：标准库 urllib/html/re/hashlib/json/time + `_paths`。
- **建议组合**：与 #26 wxapp 标签窗口对照/互补：#24 首取 POI 评论样本，#26 用 `page.next=false` 做标签维度闭合。

## scripts/adapters/mafengwo/research_mafengwo_weng.py

- **类型**：Adapter / 经公共 Reader 读取马蜂窝短笔记（weng）
- **能做什么**：以 `--note`（ID 或 URL）通过 `research_jina_reader` 渲染 `m.mafengwo.cn/weng/detail`，保存原始 Markdown、SHA-256 回执及有界文本/评论样本（schema `research-mafengwo-weng-v1`）。
- **不能/边界**：直连匿名 HTTP 在测试环境收到探测/验证壳，故走第三方 Reader；不读登录态/Cookie/资料，评论仅可见摘录，`complete=false`。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\mafengwo\research_mafengwo_weng.py" --note "https://m.mafengwo.cn/weng/detail?gid=123456" --output-dir "$OUT\mafengwo_weng" --timeout 60
  ```
  CLI：--note 或 --url（别名）；--output-dir（必填）、--proxy、--timeout（60）。
- **当前实测**：CLI_HELP_ONLY；本组当前回执目录 `receipts/F_other_platforms/` 下无该脚本的 `_runlog`/结果记录，不引用其他组的实测或历史案例；未执行 LIVE（需具体公开笔记 ID 与 Reader 通道）。
- **常见误判**：把 Reader 渲染当直连马蜂窝成功；把有界摘录当完整笔记评论；把 `--note` 与 `--url` 当两个不同模式。
- **依赖**：标准库 urllib/hashlib/re/json + `_paths` + `research_jina_reader`。
- **建议组合**：与 #24/#26 POI 评论互补：POI 维度用 #24/#26，单条短笔记正文用本脚本。

## scripts/adapters/mafengwo/research_mafengwo_wxapp_closure_1775.py

- **类型**：Adapter / 马蜂窝 POI 评论 wxapp 标签窗口闭合采集器
- **能做什么**：调用公开 wxapp `gonglve/poi` `comment_list` 端点，按默认 `DEFAULT_TAGS=tuple(range(11))` 标签与 `--max-pages`（80）分页，利用 `page.next=false` 终止条件做匿名标签窗口闭合，写 `research-mafengwo-wxapp-closure-v1`。
- **不能/边界**：不读登录态/Cookie/token/浏览器资料、不解验证码、不轮换身份、无付费调用；`--pace` 节流；只能闭合 wxapp 公开标签窗口，隐藏/删除项仍不可断言，`--tags`/标签与 #24 pagelet 窗口不同。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\mafengwo\research_mafengwo_wxapp_closure_1775.py" --poi-id 123456 --max-pages 5 --output-dir "$OUT\mafengwo_wxapp"
  ```
  CLI：--poi-id（必填）、--tags（默认 0..10 逗号串）、--max-pages（80）、--pace（0.06）、--timeout（20）、--proxy、--output-dir（必填）。
- **当前实测**：CLI_HELP_ONLY；本组当前回执目录 `receipts/F_other_platforms/` 下无该脚本的 `_runlog`/结果记录，不引用其他组的实测或历史案例；未执行 LIVE（需具体 POI 且默认多标签分页预算较大）。
- **常见误判**：把 `page.next=false` 当平台全量评论闭合（仅 wxapp 标签窗口）；把默认 11 个标签当 11 页；把 `--max-pages` 当总请求上限（实际按标签分页）。
- **依赖**：标准库 urllib/hashlib/json/time + `_paths`。
- **建议组合**：与 #24 同 POI 对照：#24 pagelet 五页上限，#26 用 wxapp 标签维度补闭合。

## scripts/adapters/qq/research_qq_channel.py

- **类型**：Adapter / 经公共 Reader 读取 QQ 频道公开帖子与 guild 预览
- **能做什么**：对公开 QQ 频道 URL 通过 `research_jina_reader` 匿名渲染 Markdown，抽取频道页帖子链接/预览或帖子页标题/正文/浏览提示，存原文与 SHA-256（schema `research-qq-channel-v1`）。
- **不能/边界**：直连站点页在本环境触发 JS bot-check cookie 挑战，因此改走第三方 Reader；不读 Cookie/token/登录态/资料，仅首屏有界内容，`complete=false`。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\qq\research_qq_channel.py" --url "https://pd.qq.com/s/example" --output-dir "$OUT\qq_channel" --timeout 60
  ```
  CLI：--url（必填）、--output-dir（必填）、--proxy、--timeout（60）。
- **当前实测**：CLI_HELP_ONLY；本组当前回执目录 `receipts/F_other_platforms/` 下无该脚本的 `_runlog`/结果记录，不引用其他组的实测或历史案例；未执行 LIVE（需具体公开频道 URL）。
- **常见误判**：把 Reader 结果当直连 QQ 频道成功；把帖子预览当完整评论；把 bot-check 挑战当作本脚本已绕过。
- **依赖**：标准库 urllib/hashlib/re/json + `_paths` + `research_jina_reader`。
- **建议组合**：QQ 频道入口：先用本脚本发现频道/帖子链接，再把帖子 URL 交给 #28 与 #29 取评论与下一页回复。

## scripts/adapters/qq/research_qq_channel_comments.py

- **类型**：Adapter / QQ 频道帖子评论与自定义首屏窗口浏览器采集器
- **能做什么**：在站点自有匿名浏览器上下文捕获 `GetFeedComments` RPC 响应并投影评论/回复；`--probe-cursor` 触发一次站点匿名续页重放；第二次匿名捕获把公开 `replyListNum` 从 1 改到 20，按 ID 合并以暴露首屏遗漏的回复。
- **不能/边界**：不读 Cookie/token/头值/浏览器资料，只改公开请求字段；需要 Node + Playwright 桥；`--reply-list-num 0` 禁用二次捕获；计数只是 hint，`complete=false`。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\qq\research_qq_channel_comments.py" --url "https://pd.qq.com/s/example" --output-dir "$OUT\qq_comments" --probe-cursor --reply-list-num 20
  ```
  CLI：--url（必填）、--output-dir（必填）、--proxy、--timeout（45）、--probe-cursor（开关）、--reply-list-num（20，0 禁用）。
- **当前实测**：CLI_HELP_ONLY；本组当前回执目录 `receipts/F_other_platforms/` 下无该脚本的 `_runlog`/结果记录，不引用其他组的实测或历史案例；未执行 LIVE（需具体公开帖子 URL 与浏览器桥）。
- **常见误判**：把 `--probe-cursor` 当全量翻页开关（仅一次匿名续页重放）；把 `replyListNum` 当鉴权参数；把首屏捕获当完整评论树。
- **依赖**：标准库 os/re/json/hashlib/subprocess + `_paths` + `research_tumblr_notes`（Node/Playwright 桥）。
- **建议组合**：与 #29 串联：#28 取根评论与 `attachInfo`，#29 调 `GetNextPageReplies` 取下一页回复；#27 提供帖子 URL 发现。

## scripts/adapters/qq/research_qq_channel_replies.py

- **类型**：Adapter / QQ 频道下一页回复匿名 RPC 读取器
- **能做什么**：从公开帖子页取得 `GetFeedComments` 根评论与每根 `attachInfo`，经捆绑浏览器桥以官方前端公开字段（`comment_id`/`attach_info`/`feed_id`/`page_size=5`/`guild_id`/`channel_id`）调用 `GetNextPageReplies`，写 `research-qq-channel-replies-v1`。
- **不能/边界**：不读 Cookie/token/头值/浏览器资料；需要 #28 同页提供的公开字段与 Node/Playwright 桥；`--page-size`/`--max-pages` 限定窗口，结果 `complete=false`。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\qq\research_qq_channel_replies.py" --url "https://pd.qq.com/s/example" --output-dir "$OUT\qq_replies" --page-size 5 --max-pages 5
  ```
  CLI：--url（必填）、--output-dir（必填）、--proxy、--timeout（45）、--page-size（5）、--max-pages（20）。
- **当前实测**：CLI_HELP_ONLY；本组当前回执目录 `receipts/F_other_platforms/` 下无该脚本的 `_runlog`/结果记录，不引用其他组的实测或历史案例；未执行 LIVE（需具体公开帖子 URL 与浏览器桥）。
- **常见误判**：把 `page_size=5` 当回复总数；以为它能独立从零抓根评论（依赖页面已有的 `attachInfo`）；把公开 RPC 字段当作 token。
- **依赖**：标准库 os/re/json/hashlib/subprocess + `_paths` + `research_qq_channel_comments`、`research_tumblr_notes`（Node/Playwright 桥）。
- **建议组合**：紧接 #28 使用；先 #28 捕获根与 attachInfo，再本脚本扩下一页回复，#27 负责频道/帖子发现。

## scripts/adapters/sohu/research_sohu_author_feed.py

- **类型**：Adapter / 搜狐视频作者 feed 读取器（CloakBrowser 内嵌 RUNNER）
- **能做什么**：用 `CLOAKBROWSER_PYTHON` 或标准 agent-reach 安装位置的 CloakBrowser 打开作者页，捕获页面自身发出的 `hd-pc.my.tv.sohu.com/feed/public/pc/v1/home/list` JSON，并在页内会话尝试后续页，输出 `research-sohu-author-feed-v1`。
- **不能/边界**：直调 XHR 会遇 `{"name":"滑块验证","code":1}`；抓不到 feed 则明确返回 `status=blocked, stop_reason=WALL_SLIDER`，不伪造数据；不存储 Cookie 值；依赖 CloakBrowser Python venv 与滑块环境。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\sohu\research_sohu_author_feed.py" --uid 300622406 --output-dir "$OUT\sohu_feed" --max-pages 2 --num 10
  ```
  CLI：--uid（默认 300622406）、--output-dir（必填）、--max-pages（2）、--num（10）、--wait-ms（12000）、--attempts（1）。
- **当前实测**：CLI_HELP_ONLY；本组当前回执目录 `receipts/F_other_platforms/` 下无该脚本的 `_runlog`/结果记录，不引用其他组的实测或历史案例；未执行 LIVE（需 CloakBrowser venv 与滑块预算）。
- **常见误判**：把 `status=blocked` / `WALL_SLIDER` 当脚本崩溃或作者无视频；以为普通 requests 直接调 feed API 即可；把 `--wait-ms` 当单次 HTTP 超时。
- **依赖**：标准库 argparse/json/os/pathlib/subprocess/tempfile；内嵌 `RUNNER` 依赖 CloakBrowser Python venv（`CLOAKBROWSER_PYTHON`），不依赖 `_paths`。
- **建议组合**：作为独立搜狐视频作者 feed 源；与组内其他平台无直接耦合，可与 #15/#31 等公开索引并列。

## scripts/adapters/v2ex/research_v2ex.py

- **类型**：Adapter / V2EX 公共 JSON API 匿名读取（热门/节点/主题/用户/回复）
- **能做什么**：通过共享 fetch 梯读取 `/api/topics/hot.json`、`/api/topics/show.json`（`?id`/`?node_name`/`?username`）、`/api/replies/show.json?topic_id=`，写 `result.json`、`run-summary.json`（schema `research-v2ex-v1`）。
- **不能/边界**：匿名无 key；公共 API 仅返回第一页，深层翻页需 HTML 页；不读凭据；`--limit` 限定输出条数；共享 fetch 梯是为应对本机直连 TLS 不稳定。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\v2ex\research_v2ex.py" --limit 3 --timeout 20 --output-dir "$OUT\v2ex"
  ```
  CLI：--url、--node、--topic-id、--username、--replies-of、--limit（20）、--timeout（30.0）、--output-dir（必填）。
- **当前实测**：`LIVE`；`2026-12-27T16:58:41+08:00`；exit 0，1.51s；命令：`python -X utf8 <script> --limit 3 --timeout 20 --output-dir $R\v2ex`。 stdout：`{"schema": "research-v2ex-v1", "ok": true, "rows_returned": 3, "stop_reason": "OK"}`。 stdout `{"schema":"research-v2ex-v1","ok":true,"rows_returned":3,"stop_reason":"OK"}`；`result.json` 中 `complete=true`、3 条热门主题（首条 topic 1267861）。 回执：`receipts/F_other_platforms/_runlog/v2ex_hot.json`。
- **常见误判**：把 `complete=true` 当平台全量主题（仅当前 API 首屏窗口）；以为能按 `--node` 无限翻页；把 `--replies-of` 与 `--topic-id` 当作同一个查询。
- **依赖**：标准库 urllib/json/re/pathlib + `_paths` + `research_fetch_fallback`。
- **建议组合**：独立社区一手源；与 #15 GitHub 共用 fetch 梯，可与 Zhihu 系列做话题对照。

## scripts/adapters/xueqiu/research_xueqiu.py

- **类型**：Adapter / 雪球匿名行情与社区热点读取（quote/search/hot_posts/hot_stocks）
- **能做什么**：匿名访问首页取得 `xq_a_token`（内存态），再按 `--mode` 调 `/v5/stock/quote.json`、`/query/v1/suggest_stock.json`、`/statuses/hot/listV2.json`、`/v5/stock/hot_stock/list.json`，写 `result.json`、`run-summary.json`。
- **不能/边界**：token 来自普通匿名首页 Set-Cookie，不涉及账号；部分社区端点仍可能要求登录态；`--symbol`（可逗号分隔）或 `--query` 按模式使用，`--limit` 限条数，`complete=true` 仅代表当前请求窗口成功。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\xueqiu\research_xueqiu.py" --mode quote --symbol SH600519 --timeout 20 --limit 3 --output-dir "$OUT\xueqiu"
  ```
  CLI：--mode（quote/search/hot_posts/hot_stocks，默认 quote）、--symbol、--query、--limit（10）、--proxy、--timeout（30.0）、--output-dir（必填）。
- **当前实测**：`LIVE`；`2026-12-27T16:58:44+08:00`；exit 0，1.73s；命令：`python -X utf8 <script> --mode quote --symbol SH600519 --timeout 20 --limit 3 --output-dir $R\xueqiu`。 stdout：`{"schema": "research-xueqiu-v1", "ok": true, "rows_returned": 1, "stop_reason": "OK", "token_bootstrapped": true}`。 stdout `{"schema":"research-xueqiu-v1","ok":true,"rows_returned":1,"stop_reason":"OK","token_bootstrapped":true}`；`result.json` 中 `complete=true`、`mode=quote`、贵州茅台 SH600519 现价 1531.49。 回执：`receipts/F_other_platforms/_runlog/xueqiu_quote.json`。
- **常见误判**：把 `token_bootstrapped=true` 当已登录；把 `complete=true` 当全部雪球社区数据；在 `--mode quote` 下只给 `--query` 而不给 `--symbol`；以为匿名 token 能访问所有需要会话的接口。
- **依赖**：标准库 urllib/ssl/json/pathlib + `_paths`；无第三方包。
- **建议组合**：金融行情一手源；若需讨论文本可另配 #31 V2EX/#15 GitHub 等社区源，本组无雪球评论适配器。

## scripts/adapters/zhihu/research_zhihu_answer_comments.py

- **类型**：Adapter / 知乎回答评论匿名 API 读取器（legacy v4 + child_comment）
- **能做什么**：以正常页面 Referer 与 XHR 头访问 `/api/v4/answers/<id>/comments` 根评论，再用 `/comment_v5/comment/<id>/child_comment` 取子回复；仅投影公开字段、原始字节只存 SHA-256，写 `comments.json`、`requests.json`、`result.json`。
- **不能/边界**：不读 Cookie/token/浏览器资料、不解题、不轮换身份；`--max-pages` 限制根页；新版 `comment_v5` 根路由在本环境 403，故走 legacy v4；`complete=false`。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\zhihu\research_zhihu_answer_comments.py" --max-pages 1 --timeout 12 --output-dir "$OUT\zhihu_answer_comments"
  ```
  CLI：--url（默认 `https://www.zhihu.com/answer/2050463219832164626`）、--output-dir（必填）、--timeout（25）、--proxy、--max-pages（20）。
- **当前实测**：`LIVE`；`2026-12-27T16:58:59+08:00`；exit 0，4.20s；命令：`python -X utf8 <script> --max-pages 1 --timeout 12 --output-dir $R\zhihu_answer_comments`。 stdout：`{"ok": true, "schema": "research-zhihu-answer-comments-v1", "available": true, "complete": false, "root_hint": 11, "roots_read": 11, "child_hints": 2, "children_read": 2, "all_paging_end": true, "output_dir": "C:\\Users\\hghas\\Documents\\deepseek-harness\\default-workspace\\_adapter-audit\\receipts\\F_other_platforms\\zhihu_answer_comments"}`。 stdout `{"ok":true,"schema":"research-zhihu-answer-comments-v1","available":true,"complete":false,"root_hint":11,"roots_read":11,"child_hints":2,"children_read":2,"all_paging_end":true}`；`requests.json` 记录 12 次请求；`tardis_fallback_used=false`。 回执：`receipts/F_other_platforms/_runlog/zhihu_answer_comments.json`。
- **常见误判**：把 `all_paging_end=true` 当 `complete=true`；把默认 URL 当通用目标；以为原始响应体已落盘可复查；与 #37 答案评论语料直接叠加计数。
- **依赖**：标准库 urllib/hashlib/re/json/pathlib + `_paths`。
- **建议组合**：知乎评论核心可用路由；#37 `research_zhihu_question_answer_corpus.py` 内部直接调用本脚本，#42 Tardis 可作正文回退。

## scripts/adapters/zhihu/research_zhihu_article_comments.py

- **类型**：Adapter / 知乎文章评论匿名 API 读取器（numeric offset 窗口）
- **能做什么**：访问 `comment_v5/articles/<id>/root_comment`（score/ts 排序，匿名首屏需省略或置空 offset）与单评论 `child_comment`，仅存投影字段与请求 SHA-256，写 `comments.json`、`requests.json`、`result.json`。
- **不能/边界**：不读 Cookie/token/资料、不解题；本次 `score`/`ts` 两个根请求均 HTTP 403，`available=false, root_hint=0, roots_read=0`；`offset=0` 返回空数组即便 `counts.total_counts>0`；`--max-pages` 默认仅 3，`complete=false`。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\zhihu\research_zhihu_article_comments.py" --max-pages 1 --timeout 12 --output-dir "$OUT\zhihu_article_comments"
  ```
  CLI：--url（默认 `https://zhuanlan.zhihu.com/p/2068355085243871946`）、--output-dir（必填）、--timeout（25）、--proxy、--max-pages（3）。
- **当前实测**：`LIVE`；`2026-12-27T16:59:03+08:00`；exit 0，0.84s；命令：`python -X utf8 <script> --max-pages 1 --timeout 12 --output-dir $R\zhihu_article_comments`。 stdout：`{"ok": true, "schema": "research-zhihu-article-comments-v1", "available": false, "complete": false, "anonymous_window_complete": false, "root_hint": 0, "roots_read": 0, "child_hints": 0, "children_read": 0, "requests": 2, "output_dir": "C:\\Users\\hghas\\Documents\\deepseek-harness\\default-workspace\\_adapter-audit\\receipts\\F_other_platforms\\zhihu_article_comments"}`。 stdout `{"ok":true,"schema":"research-zhihu-article-comments-v1","available":false,"complete":false,"anonymous_window_complete":false,"root_hint":0,"roots_read":0,"requests":2}`；`requests.json` 两行均 `http_status=403, raw_bytes=243, error=HTTP 403`。 回执：`receipts/F_other_platforms/_runlog/zhihu_article_comments.json`。
- **常见误判**：把 `ok=true` 当拿到文章评论（实际 `available=false`）；把 `root_hint=0` 当文章无评论；给 offset=0 以为能翻页；与 #35 cursor 版混用分页参数。
- **依赖**：标准库 urllib/hashlib/re/json/pathlib + `_paths`。
- **建议组合**：文章评论优先用 #35 cursor 分页版（本轮两者均遇 403，需对照窗口差异）；正文可读 #42，回答评论用 #33。

## scripts/adapters/zhihu/research_zhihu_article_cursor_comments.py

- **类型**：Adapter / 知乎文章评论 cursor 分页匿名读取器
- **能做什么**：跟随公开 API `paging.next` 的不透明 cursor 对 score/time 两种排序翻根页，并按同样方式取每根子评论；cursor URL 仅存 SHA-256，写 `comments.json`、`result.json`（schema `research-zhihu-article-cursor-comments-v1`）。
- **不能/边界**：不读 Cookie/token/浏览器资料、不解题、不轮换身份；`--max-root-pages`/`--max-child-pages` 控制请求预算；本次 score 排序根请求 HTTP 403，`roots_read=0, complete=false`。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\zhihu\research_zhihu_article_cursor_comments.py" --article-url https://zhuanlan.zhihu.com/p/2068355085243871946 --max-root-pages 2 --max-child-pages 1 --timeout 10 --output-dir "$OUT\zhihu_article_cursor"
  ```
  CLI：--article-url（必填）、--output-dir（必填）、--proxy（默认环境 HTTP(S)_PROXY）、--timeout（20）、--max-root-pages（60）、--max-child-pages（20）。
- **当前实测**：`LIVE`；`2026-12-27T16:59:23+08:00`；exit 0，1.89s；命令：`python -X utf8 <script> --article-url https://zhuanlan.zhihu.com/p/2068355085243871946 --max-root-pages 2 --max-child-pages 1 --timeout 10 --output-dir $R\zhihu_article_cursor`。 stdout：`{"schema": "research-zhihu-article-cursor-comments-v1", "status": "ok", "root_hint": 0, "roots_read": 0, "children_read": 0, "complete": false}`。 stdout `{"schema":"research-zhihu-article-cursor-comments-v1","status":"ok","root_hint":0,"roots_read":0,"children_read":0,"complete":false}`；`result.json` 中 `root_requests[0]` score 页 `http_status=403, error=HTTP 403`，`child_requests=[]`。 回执：`receipts/F_other_platforms/_runlog/zhihu_article_cursor.json`。
- **常见误判**：把 `status=ok` 当拿到评论；把 `root_hint=0` 当文章无评论；把 cursor URL 的 SHA-256 当可重放 URL；与 #34 的 numeric offset 参数混用。
- **依赖**：标准库 urllib/hashlib/os/re/json + `_paths` + `research_zhihu_article_comments`（内部复用）。
- **建议组合**：替代 #34 的 offset 分页逻辑；文章正文可用 #42 Tardis，回答评论用 #33。

## scripts/adapters/zhihu/research_zhihu_question.py

- **类型**：Adapter / 知乎问题标题与回答匿名浏览器读取器（stealth Chromium）
- **能做什么**：以无头/隐身浏览器打开公开问题页，滚动直到回答数不再增长，读取 `.QuestionHeader-title`、`.QuestionRichText`、`.AnswerItem .RichText`，以提取文本而非 HTTP 状态判断成功，写 `research-zhihu-question-v1`。
- **不能/边界**：纯 urllib 得 403 且无 JS 生成的 `d_c0`，API v4 也 403；`__zse_ck` 需滚动并约 30s 才出现；依赖 CloakBrowser venv/Chromium，`--timeout` 默认 120s、`--max-scrolls`/`--idle-rounds` 限滚动；不读 Cookie 值。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\zhihu\research_zhihu_question.py" --question-id 123456789 --max-answers 20 --output-dir "$OUT\zhihu_question" --timeout 120
  ```
  CLI：--url 或 --question-id；--output-dir（必填）、--max-answers（20）、--max-scrolls（12）、--idle-rounds（3）、--timeout（120）。
- **当前实测**：CLI_HELP_ONLY；本组当前回执目录 `receipts/F_other_platforms/` 下无该脚本的 `_runlog`/结果记录，不引用其他组的实测或历史案例；未执行 LIVE（长滚动+30s 等待预算较大）。
- **常见误判**：把 HTTP 403 当页面无内容（源码明确“403 但浏览器水合 414 KB RichText”）；把 `--timeout` 当纯请求超时；以为不需要浏览器即可读知乎问题正文。
- **依赖**：标准库 subprocess/tempfile/os/json/re + `_paths`；内嵌 CloakBrowser RUNNER（`CLOAKBROWSER_PYTHON`）。
- **建议组合**：问题正文入口；可先 #41 发现 URL，再本脚本取回答正文，答案评论交 #33/#37、热评交 #38/#39。

## scripts/adapters/zhihu/research_zhihu_question_answer_corpus.py

- **类型**：Adapter / 知乎问题→答案→答案评论语料展开器
- **能做什么**：以新鲜匿名浏览器读取问题页 SSR 中 `hotComment` 内嵌路径得到答案 ID，再调用 #33 答案评论 API 与 #39 热评包装器读取根/子评论，写 `research-zhihu-question-answer-corpus-v1`。
- **不能/边界**：不读 Cookie/token/浏览器资料、不解题、不轮换身份；原始字节只存 SHA-256；`--max-answers`/`--max-root-pages`/`--max-child-pages`/`--max-child-roots` 与 `--pause-seconds` 控制预算；受 #33/#39 的 403 与 SSR 窗口影响，`complete=false`。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\zhihu\research_zhihu_question_answer_corpus.py" --url "https://www.zhihu.com/question/123456789" --output-dir "$OUT\zhihu_q_corpus" --max-answers 4 --pause-seconds 0
  ```
  CLI：--url（必填，问题 URL 或 ID）、--output-dir（必填）、--proxy（默认环境 HTTP(S)_PROXY）、--timeout（25）、--max-answers（8）、--max-root-pages（20）、--max-child-pages（5）、--max-child-roots（40）、--pause-seconds（0.0）。
- **当前实测**：CLI_HELP_ONLY；本组当前回执目录 `receipts/F_other_platforms/` 下无该脚本的 `_runlog`/结果记录，不引用其他组的实测或历史案例；未执行 LIVE（需具体公开问题 ID，并串联浏览器与多答案请求）。
- **常见误判**：把 `hotComment` 中的答案 ID 当问题全部答案；把 `--max-answers` 当评论条数；以为可脱离浏览器 SSR 独立运行；把 hinted totals 当覆盖率。
- **依赖**：标准库 urllib/hashlib/os/re/shutil/subprocess/tempfile/time + `_paths` + `research_zhihu_answer_comments`（#33）+ `research_zhihu_question_hot_comments`（#39）。
- **建议组合**：知乎问题级评论语料组合器：#36 取问题正文、#39/#38 取热评、#33 取单答案评论，本脚本负责串联扩展。

## scripts/adapters/zhihu/research_zhihu_question_hot_comments.mjs

- **类型**：Node 运行时 / 知乎问题页热评 `#js-initialData` 提取器（#39 的桥接子进程）
- **能做什么**：以 Node + Playwright 启动本机 Edge（无头、zh-CN/Asia/Shanghai UA），打开公开问题 URL，读取 `#js-initialData` 并递归寻找 `hotComment` 数组，按 ID 去重输出 `research-zhihu-question-hot-comments-v1`（含 `initial_data_sha256`、`comment_label`、`complete=false`）。
- **不能/边界**：不是 Python argparse CLI：位置参数只有 `process.argv[2]=url`、`process.argv[3]=out`，缺参或找不到 Edge 返回 exit 2；不读 Cookie/token/浏览器资料、不解题；仅 SSR 热评窗口。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  node "$S\adapters\zhihu\research_zhihu_question_hot_comments.mjs" "https://www.zhihu.com/question/123456789" "$OUT\hot_comments.json"
  ```
  位置参数：url、out（均必填）；无可选标志。源码硬编码查找 `C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe` 或 `C:/Program Files/Microsoft/Edge/Application/msedge.exe`，依赖 Node `playwright` 模块。
- **当前实测**：CLI_HELP_ONLY；本组当前回执目录 `receipts/F_other_platforms/` 下无该脚本的 `_runlog`/结果记录，不引用其他组的实测或历史案例；未执行 LIVE（本脚本由 #39 解压捆绑 Playwright 运行时后调用，未单独启动 Edge）。
- **常见误判**：把它当 Python 脚本传 `--url`（实为位置参数）；把 `http_status=403` 当热评一定为空（SSR 可能仍有 `#js-initialData`）；把 `comment_label` 当实际采到的评论条数；以为不需要 Edge/Playwright。
- **依赖**：Node.js + `playwright` + 本机 Microsoft Edge；通常由 #39 自动准备临时运行时并调用。
- **建议组合**：作为 #39 的内部桥接；实际使用请调用 #39 Python 包装器，#37 也通过 #39 间接使用它。

## scripts/adapters/zhihu/research_zhihu_question_hot_comments.py

- **类型**：Adapter / 知乎问题页热评 `#js-initialData` 包装器（Python CLI）
- **能做什么**：解压捆绑 Playwright Node 模块到临时目录并调用 #38 `.mjs`，在全新匿名上下文读取问题页 SSR 的 `hotComment`，仅落盘公开评论字段与 `initialData` SHA-256，写 `research-zhihu-question-hot-comments-v1`。
- **不能/边界**：不读 Cookie/token/浏览器资料、不解题；需要临时解压 `assets/agent-reach/runtime-tools/playwright-node-modules.zip` 与 Edge；即使 HTTP 403 也可能从 SSR 提取热评，`complete=false`。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\zhihu\research_zhihu_question_hot_comments.py" --url "https://www.zhihu.com/question/123456789" --output-dir "$OUT\zhihu_hot" --timeout 180
  ```
  CLI：--url（必填）、--output-dir（必填）、--timeout（180）。
- **当前实测**：CLI_HELP_ONLY；本组当前回执目录 `receipts/F_other_platforms/` 下无该脚本的 `_runlog`/结果记录，不引用其他组的实测或历史案例；未执行 LIVE（需解压运行时并启动 Edge 浏览器）。
- **常见误判**：把 `--timeout` 当纯 HTTP 超时（实为整个浏览器任务）；把 `complete=false` 当失败；以为不依赖 #38 `.mjs`；把 `hotComment` 当该问题全部评论。
- **依赖**：标准库 zipfile/shutil/subprocess/tempfile/hashlib + `_paths` + #38 `.mjs` + Node/Playwright/Edge。
- **建议组合**：问题热评入口；#37 内部依赖本脚本，#36 取回答正文，#33 取单答案完整评论。

## scripts/adapters/zhihu/research_zhihu_salt_market.py

- **类型**：Adapter / 知乎盐选公开目录、分区与免费音频读取器
- **能做什么**：匿名访问 `api.zhihu.com` 的公开端点：`--mode catalog`（`--types`/`--limit` 翻 rank_list）、`sections`（`--business-id`）、`album`（`--album-id`/`--max-free-tracks`）；付费内容仅列元数据，仅显式免费音轨下载，写 `catalog.json` 等。
- **不能/边界**：不读 Cookie/token/浏览器资料、不解题、不轮换身份、无付费调用；`--proxy` 显式且忽略环境代理；分页 `total=200` 只是 hint，本次仅 69 个去重 SKU，`complete=false`。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\zhihu\research_zhihu_salt_market.py" --mode catalog --types hottest --limit 5 --output-dir "$OUT\zhihu_salt_catalog"
  ```
  CLI：--mode（必填，catalog/sections/album）、--output-dir（必填）、--proxy（忽略环境代理）、--limit（100）、--types（hottest,newest）、--business-id、--album-id、--max-free-tracks（2）。
- **当前实测**：`LIVE`；`2026-12-27T16:59:25+08:00`；exit 0，11.04s；命令：`python -X utf8 <script> --mode catalog --types hottest --limit 5 --output-dir $R\zhihu_salt_catalog`。 stdout：`{"schema": "research-zhihu-salt-market-v1", "ok": true, "mode": "catalog", "unique_sku_count": 69, "pages": 30, "complete": false}`。 stdout `{"schema":"research-zhihu-salt-market-v1","ok":true,"mode":"catalog","unique_sku_count":69,"pages":30,"complete":false}`；`catalog.json` 中 `hinted_total_by_type={"hottest":200}`、`coverage_reason` 为有界窗口；`raw/rank_hottest_*.txt` 共 30 页。 回执：`receipts/F_other_platforms/_runlog/zhihu_salt_catalog.json`。
- **常见误判**：把 `unique_sku_count=69` 当盐选全部商品（hint 为 200）；把 `ok=true` 当全量闭合；把 `price` 元数据当已付费购买；以为 `--limit 5` 是最终商品数（实为每页 limit，30 页）。
- **依赖**：标准库 urllib/hashlib/json/os/pathlib + 第三方 `requests` + `_paths` + 捆绑 Node 桥（部分路径）。
- **建议组合**：知乎盐选元数据独立源；仅免费音轨可下，付费分区只产出目录证据，不与其他评论适配器混用。

## scripts/adapters/zhihu/research_zhihu_search.py

- **类型**：Adapter / 知乎内容 URL 第三方公共索引发现（360 Search 回退）
- **能做什么**：用 `site:zhihu.com <--query>` 请求 360 公共搜索索引，解析问题/回答/zvideo/话题 URL 并写 `zhihu-search-result.json`（schema `research-zhihu-search-v1`），含 `request_url`、`http_status`、`raw_sha256`。
- **不能/边界**：不是知乎原生搜索：知乎 `search_v3` 匿名请求返回 400/403、浏览器搜索页需登录，故走第三方 360 索引；不读 Cookie/资料；本次 200 但 `status=empty, items_returned=0`。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\zhihu\research_zhihu_search.py" --query DeepSeek --limit 5 --timeout 15 --output-dir "$OUT\zhihu_search"
  ```
  CLI：--query（必填）、--output-dir（必填）、--limit（10）、--timeout（25）。
- **当前实测**：`LIVE`；`2026-12-27T16:59:07+08:00`；exit 2，1.14s；命令：`python -X utf8 <script> --query DeepSeek --limit 5 --timeout 15 --output-dir $R\zhihu_search`。 stdout：`{"schema": "research-zhihu-search-v1", "status": "empty", "items_returned": 0}`。 stdout `{"schema":"research-zhihu-search-v1","status":"empty","items_returned":0}`；结果文件 `http_status=200, stop_reason=EMPTY, error=null, complete=false`，`request_url=https://www.so.com/s?q=site%3Azhihu.com+DeepSeek`，`items=[]`。 回执：`receipts/F_other_platforms/_runlog/zhihu_search.json`。
- **常见误判**：把 `http_status=200`/`error=null` 当检索成功有结果（`status=empty`）；把第三方 360 索引当知乎官方搜索覆盖；把空结果当“知乎上无相关内容”。
- **依赖**：标准库 bs4（BeautifulSoup4）/urllib/hashlib/re/json（未使用 `_paths`）；依赖 360 Search HTML 结构。
- **建议组合**：仅作 URL 发现入口：拿到知乎问题/回答 URL 后再交 #33/#36/#37/#42；空结果时换查询词或改用其他发现渠道。

## scripts/adapters/zhihu/research_zhihu_tardis.py

- **类型**：Adapter / 知乎官方 Tardis SSR 镜像回答/文章正文读取器
- **能做什么**：从 `--url` 推导 Tardis 公开镜像地址，匿名 GET 后解析 SSR 正文，最多取 `--max-items` 条；未命中或缺少 SSR 数据时保留类型化 `boundaries`，写 `zhihu-tardis-result.json`。
- **不能/边界**：仅覆盖镜像子集；不读 Cookie/token/登录态/资料；`--url` 须为公开知乎回答/文章 URL（canonical `/tardis/zm/ans/<id>` 或专栏 `/p/<id>`；普通 `/answer/<id>` 直接报参数错）；本次三例均未取到正文。
- **正确用法**（从源码 argparse 得出；可复制命令）：
  ```powershell
  python -X utf8 "$S\adapters\zhihu\research_zhihu_tardis.py" --url https://www.zhihu.com/tardis/zm/ans/2050463219832164626 --max-items 1 --timeout 15 --output-dir "$OUT\zhihu_tardis_answer"
  ```
  CLI：--url（必填）、--output-dir（必填）、--proxy、--timeout（30）、--max-items（1）。
- **当前实测**：`LIVE`（3 次调用）；`zhihu_tardis_answer/zhihu-tardis-result.json` 与 `zhihu_tardis_article/zhihu-tardis-result.json` 均记 `reason=tardis_miss_or_no_ssr_data, http_status=200, bytes=1255`。精确回执：
  - `zhihu_tardis`；`2026-12-27T16:59:05+08:00`；exit 1，0.60s；命令：`python -X utf8 <script> --url https://www.zhihu.com/answer/2050463219832164626 --max-items 1 --timeout 15 --output-dir $R\zhihu_tardis`。stdout：`(空)`；stderr：`public Zhihu answer/article URL required`。 回执：`receipts/F_other_platforms/_runlog/zhihu_tardis.json`。
  - `zhihu_tardis_answer_canonical`；`2026-12-27T16:59:20+08:00`；exit 2，1.47s；命令：`python -X utf8 <script> --url https://www.zhihu.com/tardis/zm/ans/2050463219832164626 --max-items 1 --timeout 15 --output-dir $R\zhihu_tardis_answer`。stdout：`{"schema": "research-zhihu-tardis-v1", "item_count": 0, "boundary_count": 1, "complete": false}`。 回执：`receipts/F_other_platforms/_runlog/zhihu_tardis_answer_canonical.json`。
  - `zhihu_tardis_article`；`2026-12-27T16:59:19+08:00`；exit 2，0.82s；命令：`python -X utf8 <script> --url https://zhuanlan.zhihu.com/p/2068355085243871946 --max-items 1 --timeout 15 --output-dir $R\zhihu_tardis_article`。stdout：`{"schema": "research-zhihu-tardis-v1", "item_count": 0, "boundary_count": 1, "complete": false}`。 回执：`receipts/F_other_platforms/_runlog/zhihu_tardis_article.json`。
- **常见误判**：把普通 `/answer/<id>` 直接传 `--url` 当合法（需 canonical/tardis 形态，否则 exit 1）；把 `http_status=200` 当正文已取（本次两例均 `tardis_miss_or_no_ssr_data`）；把 `boundary_count` 当正文条数；把 Tardis 子集当知乎全量镜像。
- **依赖**：标准库 urllib/html/re/hashlib/json/pathlib + `_paths`。
- **建议组合**：作为 #33/#36 正文回退通道；本轮 Tardis 未命中，正文须改用 #36 浏览器问题页或 #33 回答评论通道，发现入口可用 #41。

