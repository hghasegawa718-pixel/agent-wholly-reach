# A_bilibili_weibo：DRL 只读适配器审计报告

审计范围：`C:\Users\hghas\.codex\skills\deep-research-loop\scripts` 下清单 `groups/A_bilibili_weibo.txt` 的 44 个脚本；未改动 DRL/AWR 源文件。验证环境：Windows、Python 3.14.7、`PYTHONUTF8=1`、`PYTHONDONTWRITEBYTECODE=1`、`python -B -X utf8`；所有时间均为 Asia/Shanghai ISO 8601。只进行了匿名公开读取、本地编译/导入、对已保存回执的离线处理及无凭据门禁测试；未登录、未发帖、未付费、未下载音视频正片，也未使用历史回执代替本次实测。

复现准备（下文命令沿用这些变量）：

```powershell
$S='C:\Users\hghas\.codex\skills\deep-research-loop\scripts'
$A='C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit'
$R="$A\receipts\A_bilibili_weibo"
$OUT="$R\_out"
$env:PYTHONUTF8='1'; $env:PYTHONDONTWRITEBYTECODE='1'
```

公共基线：44/44 均通过 `py_compile.compile(..., cfile=$R\_pyc\...)` 和真实 `--help` 进程（exit 0）；逐脚本元数据、完整命令与 stdout 在 `$R\<脚本名>.json`（即 `_adapter-audit/receipts/A_bilibili_weibo/<脚本名>.json`）。`LIVE` 记录在对应 JSON 的 `validations`；`_out\` 保留本次请求原文/输出，仅作本次只读审计证据，不是历史缓存。`--help` 正常只证明 CLI 可加载，不证明上游业务成功。

## scripts/adapters/bilibili/research_bilibili_all_layers.py

- **类型**：adapter / B站匿名弹幕多层聚合器（实验编排器）。
- **能做什么**：解析 BV/av/URL/数字 cid；取 `/x/web-interface/view`、`DmWebViewReply` 元数据、公开 BAS `.bin`、交互命令/表情、旧 XML，再经浏览器桥读取分段弹幕；写 `bilibili-danmaku-union-result.json`、`danmaku-union.txt`、`danmaku-union-full.txt`、`dm-web-view.bin`、`danmaku.xml`、`segments-browser.json`、`bas-package-*.bin/.decoded.json`、表情图标等，按来源留哈希；`complete` 恒 false。
- **不能/边界**：不读用户登录、Cookie 值、token 或浏览器资料，但**会启动匿名无头浏览器**；`--max-nodes` 只截断解析/输出文本，不限制 BAS 包、图标、分段请求量或文件数；任一依赖失败会影响分层结果，不能称全弹幕或全视频覆盖。
- **正确用法**（`--input`、`--output-dir` 必填；输出目录必须未消费）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_all_layers.py" --input BV1Q541167Qg --output-dir "$OUT\manual_all_layers" --timeout 45 --max-nodes 2000
  ```
- **当前实测**：`CLI_HELP_ONLY`。`CLI_HELP 2026-12-27T16:58:23+08:00` exit 0（0.544s），`COMPILE 2026-12-27T16:58:23+08:00` ok；精确命令 `python -B -X utf8 "$S\adapters\bilibili\research_bilibili_all_layers.py" --help`。未跑 LIVE：其 BAS/图标下载与分段拉取不是 `--max-nodes` 可约束的最小预算，且可能触发运行库解包到用户缓存。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_all_layers.json`。
- **常见误判**：把 `unique_text_count` 或 `count_hint` 当完整语料；把 `max-nodes` 当网络预算；以为完全不用浏览器；把产物 `bilibili-danmaku-union-result.json` 与脚本 12 的同名标记混用（会命中 `output_directory_already_consumed`）。
- **依赖**：标准库 + 本目录 `research_bilibili_comments`、`_danmaku_meta`、`_bas_package`、`_danmaku_xml`、`_danmaku_segments`；后者通过 `research_tumblr_notes` 调 Node + Playwright/Chromium 桥。
- **建议组合**：要与脚本 8（离线语料）配合时先保存完整产物目录；常规预算化采集改用 10+14+9/13，再用 12 合并；脚本 1 只适合能接受其多源扇出的完整分层快照。

## scripts/adapters/bilibili/research_bilibili_article.py

- **类型**：adapter / B站专栏正文 + 旧版公开评论读取。
- **能做什么**：`--url` 或 `--article-id` 取 `x/article/view`，规范化标题/作者/摘要/正文/计数；再取 `x/v2/reply/main?type=12` 的 `next` 游标页并去重；写 `article-0.json`、`comments-N.json`、`bilibili-article-result.json`，含 `receipts`、`automatic_retries`、`complete=false`。
- **不能/边界**：完全匿名、无 Cookie/登录；正文/回复是窗口样本；文章接口可返回 `-509/-352/-412`，只有文章首个请求会按 `--max-retries` 重试，评论不重试；`article-0.json` 即使在失败时也落盘；重跑同一目录拒绝覆盖。
- **正确用法**（`--output-dir` 必填，`--url`/`--article-id` 至少一个；`--comment-pages` 0–20、`--max-retries` 0–2、`--timeout` 10–120）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_article.py" --article-id 44774074 --output-dir "$OUT\manual_article" --comment-pages 1 --timeout 15 --max-retries 1
  ```
- **当前实测**：`LIVE`。`CLI_HELP 2026-12-27T16:58:23+08:00` exit 0；`COMPILE` ok。首次 `LIVE 2026-12-27T17:02:58+08:00` exit 2：`article-0.json` 为 `{"code":-509,"message":"请求过于频繁，请稍后再试"}`，但同轮 `comments-1.json` 已返回 15 条，最终 `status=failed,replies_returned=15`。随后重试实际命令 `python -B -X utf8 "$S\adapters\bilibili\research_bilibili_article.py" --article-id 44774074 --output-dir "$OUT\02_article_one_reply_page" --comment-pages 1 --timeout 15 --max-retries 0`，`LIVE 2026-12-27T17:18:19+08:00` exit 0（1.071s）：`status=ok,replies_returned=15`，文章《美国失去了方向》。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_article.json`。
- **常见误判**：`status=failed` 时仍有评论数据；`replies_returned=15` 就等同完整（`complete=false`，服务端计数另计）；以为 `--max-retries` 保护评论；把原始 `article-0.json` 的 `-509` 当脚本崩溃。
- **依赖**：标准库 `urllib`、`html`、`re`、`json` 等。
- **建议组合**：正文/评论聚合优先用 4（WBI 分页树，能按 hint 校验），需要纯历史旧接口兼容时用 2；媒体原文交 3；结果可喂搜索/报告管线但不应绕过 1/8 的分层证据标识。

## scripts/adapters/bilibili/research_bilibili_article_media.py

- **类型**：adapter / B站专栏全文与原创图片抓取。
- **能做什么**：先访问首页取得站点签发的匿名访客标识 `buvid3`/`b_nut`（仅内存 CookieJar），再请求文章；提取 `image_urls/origin_image_urls/banner_url/opus` 段落图片及正文 HTML 图片，逐图下载（每图最多读约 20MB），写 `article-view.bin`、`homepage.bin`、`article-text.txt`、`images/media-NN-*`、`bilibili-article-media-result.json`，含正文、图片 SHA-256、`visual_review`、`visitor_cookie_names`、`complete=false`。
- **不能/边界**：不读用户登录态/用户 Cookie，但**确实需要匿名访客 Cookie**；图片数量/总量无独立上限（每图封顶不等于总预算）；仍要模型直接看图，`semantic_review_required=true`；非零业务码返回 exit 3 并只写部分结果；已有结果目录拒绝重跑。
- **正确用法**（`--output-dir` 必填，`--article-id` 或 `--url` 至少一个）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_article_media.py" --article-id 44774074 --output-dir "$OUT\manual_article_media" --timeout 20
  ```
- **当前实测**：`LIVE`。`CLI_HELP 2026-12-27T16:58:24+08:00` exit 0、`COMPILE` ok；精确命令 `python -B -X utf8 "$S\adapters\bilibili\research_bilibili_article_media.py" --article-id 44774074 --output-dir "$OUT\03_article_minimal_media" --timeout 20`，`LIVE 2026-12-27T17:03:42+08:00` exit 0（4.161s）：`ok=true,title=美国失去了方向,images=5,visual_review_images=5,errors=0`；落盘 9 文件（含 `images/` 5 张图与文本）。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_article_media.json`。
- **常见误判**：宣称“无 Cookie”而实际有匿名访客 Cookie；把 `images=5` 当只有正文图片（还含 opus/封面等来源的并集）；以为无需看图即可下结论；忽略每图 20MB 但张数不限。
- **依赖**：标准库（含 `http.cookiejar`）+ `scripts/runtime/research_media_full_read.py`（图像视觉清单）。
- **建议组合**：用 2/4 取文字/评论，用 3 下载并审阅原图；与 1 无关（弹幕）。若只要轻量正文，用 2 或 4 避免图片写盘。

## scripts/adapters/bilibili/research_bilibili_article_wbi_tree.py

- **类型**：adapter / 专栏 WBI 评论树。
- **能做什么**：带 `web_location=1315875` 取专栏 `type=12` 的 `x/article/view`，用 nav 公钥派生 WBI 密钥，对 `reply/wbi/main` 的指定 `mode` 根页按 `pagination_reply.next_offset` 翻页，合并 `replies/top_replies/top/hots`，再对 `rcount>0` 的根取 `reply/reply` 子页；写 `article.json`、`roots-m{mode}-p{n}.json`、`children-{rid}-p{n}.json`、`bilibili-article-wbi-tree-result.json`。只有节点数达到公开 `all_count` 且各回执干净时才置 `complete=true`。
- **不能/边界**：无登录/Cookie 值；隐藏/删除及更深楼中楼不保证；`complete=true` 也只是“等于服务端匿名 hint”的条件式结论；每根子页、每个 mode 均耗请求；默认 20 页较深。
- **正确用法**（`--output-dir` 必填，`--url`/`--article-id` 至少一个；可加 `--proxy`）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_article_wbi_tree.py" --article-id 44774074 --output-dir "$OUT\manual_article_wbi" --modes 2,3 --comment-pages 2 --child-pages 2 --timeout 20
  ```
- **当前实测**：`LIVE`。`CLI_HELP 2026-12-27T16:58:24+08:00` exit 0、`COMPILE` ok；最小精确命令 `python -B -X utf8 "$S\adapters\bilibili\research_bilibili_article_wbi_tree.py" --article-id 44774074 --modes 2 --comment-pages 1 --child-pages 1 --timeout 15 --output-dir "$OUT\04_article_wbi_tree_tiny"`，`LIVE 2026-12-27T17:04:18+08:00` exit 0（3.646s）：`status=ok,roots_returned=15,replies_returned=1,nodes=16,comment_total_hint=16,coverage_hint=1.0,complete=true,mode_stats={"2":{"pages":1,"unique_roots":15,"is_end":true}}`。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_article_wbi_tree.json` 与 `_out\04_article_wbi_tree_tiny\`。
- **常见误判**：把 `complete=true` 理解为无遗漏（代码只做 hint 等式）；只跑一个 mode 就以为所有排序都读完；以为 `child-pages` 是总子请求数（它是每根每层上限）；忽略文章 view 不含 Cookie 时可能被 `-509`。
- **依赖**：第三方 `requests` + 本地 `research_bilibili_article`、`_comments`、`_wbi_comments`、`_wbi_typed_comments`（标准库签名核心）；默认走网络，没有必填 key。
- **建议组合**：文章正文/摘要先用 2 或 3；本脚本专取专栏评论树，可与 29/31/32 的 WBI 家族对照；若只要轻量根样本用 29，若需带媒体则用 3。

## scripts/adapters/bilibili/research_bilibili_bas_package.py

- **类型**：adapter / 公开 BAS（mode 9）弹幕包解码。
- **能做什么**：对一个公开 HTTP(S) `.bin` 包匿名下载（单次最多约 8,000,001 字节），写 `bas.bin`，以自定义 protobuf wire 解码 `DmSegMobileReply` 及条目，提取 `field_3` 模式、`is_command=(mode==9)`、`script`、正则 `content="..."` 的前 500 字符 `bas_content`，写 `bilibili-bas-package-result.json`（`entries/commands/all_modes/parse_errors`、字节数、hash、`complete=false`）。
- **不能/边界**：只读显式传入的包 URL，不给视频 ID 自动发现（需先用 10 从 `special_danmaku_urls` 获取）；`parse` 只抓脚本文本，不呈现/执行/还原渲染效果；无登录 Cookie；只有检测到条目才 exit 0；输出目录已消费即拒写。
- **正确用法**（`--url`、`--output-dir` 必填；可选 `--proxy`、`--timeout`）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_bas_package.py" --url "http://i0.hdslb.com/bfs/dm/20cef686d34cedc2491e6452f2b6b9b28189dba6.bin" --output-dir "$OUT\manual_bas" --timeout 20
  ```
- **当前实测**：`LIVE`。`CLI_HELP 2026-12-27T16:58:26+08:00` exit 0、`COMPILE` ok；精确命令同推荐，输出目录换为 `$OUT\05_bas_one_public_package`，`LIVE 2026-12-27T17:18:17+08:00` exit 0（0.732s）：`bytes=155263,entries=164,all_modes=[8,9],command_count=163,parse_errors=[]`。URL 来自同轮 `LIVE #10` cid 62131 的元数据 `special_danmaku_urls`（1 个）。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_bas_package.json` 与 `_out\05_bas_one_public_package\`。
- **常见误判**：把任意视频 URL 或普通弹幕 XML 当 `--url`；认为 `commands=163` 等于完整视频弹幕量；忽略 `all_modes` 同时含 8/9；把解析出的脚本当作已渲染特效；未先查元数据就以为所有视频都有 BAS 包。
- **依赖**：标准库 + 本地 `research_bilibili_danmaku_meta`（`fields/text/redact_url`）。
- **建议组合**：10 发现 URL → 5 读包 → 1 聚合；8 的离线语料读取 `*.bin` 时走的是 `research_bilibili_direct_segments` 的 protobuf 解码，不能替代对 mode=9 BAS 包的 5 解析。

## scripts/adapters/bilibili/research_bilibili_comments.py

- **类型**：adapter / B站公开视频评论（根评论 + 可选子回复）核心。
- **能做什么**：解析 BV/av/URL，先取 `view` 与实际 aid/cid/标题等；用非 WBI `/x/v2/reply/main` 读取根容器；若返回平台风控 `-352/-412` 则自动取 nav 派生 WBI key 并改走 `/reply/wbi/main`（hot=mode3,new=mode2），使用 `pagination_reply.next_offset` 翻页；可选 `--expand-replies` 以未签名 `/reply/reply` 扩展有限根（必要时匿名取 `spi` buvid Cookie），`--deep-children` 控每根页数；写 `bilibili-comments-raw.json`、`bilibili-comments-result.json`，含 `items`、`route`、计数、子请求摘要、`complete=false`。
- **不能/边界**：无登录/用户 Cookie；仍可能被平台 412/风控挡住或只给部分窗口；`--sort` 的 hot/new 只映射 mode 3/2，不能自定义；`automatic_retries=false`（无自动重试，但失败前的有限回退存在）；`--reuse-existing` 仅跳过已消费检查后重新请求并覆盖，不是复用旧数据；子回复是样本而非完整树。
- **正确用法**（`--input`、`--output-dir` 必填；`--pages` 1–200、`--limit` 1–49、`--timeout` 5–120；子回复另有范围）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_comments.py" --input BV1Q541167Qg --output-dir "$OUT\manual_comments" --pages 1 --limit 5 --sort hot --timeout 15
  ```
- **当前实测**：`LIVE`。`CLI_HELP 2026-12-27T16:58:26+08:00` exit 0、`COMPILE` ok；`LIVE 2026-12-27T17:02:59+08:00` 用上面精确参数（输出 `$OUT\06_comments_one_page`）exit 0（1.577s）：`status=ok,route=x/v2/reply/wbi/main,aid=455017605,comment_total_hint=1703,pages_requested=1`，最终 `items` 6 条（`--limit 5` 仍因合并 pinned/top 容器得到 6）；无子回复。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_comments.json`。
- **常见误判**：只看 `items/limit` 以为绝不超限；把 `route` 少看而误认走了已弃用 unsigned；以为 `--sort` 会按 legacy 排序；把 `--reuse-existing` 当本地缓存；把 6 条样本或 1703 hint 当全量；开启 `--expand-replies` 后以为所有楼中楼完整。
- **依赖**：标准库 + `research_bilibili_wbi_core` 的 `wbi_mixin_key/wbi_sign`。
- **建议组合**：它是 9/13/15/25/28/29 等的基础；要 WBI 根统一窗口用 29/33，要子回复/双游标用 15/28，要纯弹幕不要用它；结果可交 27/28 或分析管线。

## scripts/adapters/bilibili/research_bilibili_danmaku_browser.py

- **类型**：adapter / 浏览器侧捕获匿名分段弹幕投影。
- **能做什么**：通过 `research_tumblr_notes` 的 Playwright 桥启动临时无头浏览器打开给定视频 URL，捕获含 `/x/v2/dm/wbi/web/seg.so` 或 `/seg.so` 的网络响应（最多 30 条、每体最多 1MB），把桥返回的**有损字符串投影**存为 `danmaku-segment-N.txt`，启发式抽取可见文字样本（最多 40），写 `bilibili-danmaku-result.json`（段状态、脱敏 URL、投影 hash、`visible_samples`、`complete=false`）。
- **不能/边界**：只支持浏览器捕获到的投影，不保存/还原原始 protobuf，不保证完整弹幕；启动浏览器、等待 9s+3s，超时范围 30–300；结果不是全集，不能当解析器；可能触发 Playwright 资产解包到用户缓存，因此本次不 LIVE。
- **正确用法**（`--url`、`--output-dir` 必填，建议新目录）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_danmaku_browser.py" --url "https://www.bilibili.com/video/BV1Q541167Qg/" --output-dir "$OUT\manual_danmaku_browser" --timeout 90
  ```
- **当前实测**：`CLI_HELP_ONLY`。`CLI_HELP 2026-12-27T16:58:27+08:00` exit 0（0.378s）、`COMPILE 2026-12-27T16:58:27+08:00` ok；精确命令 `python -B -X utf8 "$S\adapters\bilibili\research_bilibili_danmaku_browser.py" --help`。未 LIVE（浏览器+固定等待/缓存解包，最小预算不可保证）；回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_danmaku_browser.json`。
- **常见误判**：把 `visible_samples` 当全弹幕；把“页面抓到的 seg.so 请求”当原始二进制完整响应；以为不需要 Node/Playwright；以为 `--timeout` 只是 HTTP 超时（还影响整个浏览器任务）。
- **依赖**：标准库 + `adapters/tumblr/research_tumblr_notes.py`、`assets/browser-bridge/pw.mjs`、Node、Playwright/Chromium（可能从 zip 解包到用户缓存）。
- **建议组合**：仅作为浏览器补证/对照；需要可复核二进制与哈希用 9/13；元数据/命令用 10；离线汇总用 8。

## scripts/adapters/bilibili/research_bilibili_danmaku_corpus.py

- **类型**：tool / 离线弹幕语料合并器（只读既有结果，写新结果）。
- **能做什么**：读取 `--all-layers-dir` 下固定名 `danmaku.xml`、`segments-browser.json`、`bilibili-danmaku-union-result.json`，并扫描 `--wbi-app-dir/*.bin`（≥100 字节）用直连段解析器解码；合并 XML 文本、WBI protobuf 文本、浏览器字符串投影、`interactive_commands.title`、`expressions.texts`，按文本去重排序写 `danmaku-corpus.txt` 和 `danmaku-corpus-result.json`（各源计数、hash、身份计数、`complete=false`）。
- **不能/边界**：**不访问网络**；硬依赖上述文件名和结构，缺一即 exit 2；不验证各来源属于同一视频/oid；不用 `--wbi-app-dir` 的 `bas.bin` 专门抽 BAS 命令（普通 `*.bin` 当直连 protobuf 解）；`--overwrite` 仅允许重写已消费目录；计数是样本去重，不是全流覆盖。
- **正确用法**（三个目录参数均必填；可 `--overwrite`；示例全为本次已生成/构造的离线夹具）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_danmaku_corpus.py" --all-layers-dir "$R\_fixtures\corpus_all_layers" --wbi-app-dir "$OUT\13_wbi_app_one_segment" --output-dir "$OUT\08_corpus_offline" --overwrite
  ```
- **当前实测**：`OFFLINE_TEST`。`CLI_HELP 2026-12-27T16:58:27+08:00` exit 0、`COMPILE` ok；离线命令为上方精确命令，`2026-12-27T17:19:11+08:00` exit 0（1.09s）：`raw_observations=400,union_unique_texts=271,union_unique_identities=393,interactive_commands=1,expressions=1,hinted_count=342`。输入实况：`danmaku.xml` 为 #14 本次真实下载，`wbi-app-dir` 为 #13 真实 `wbi-001.bin`（6132B/52 条）；`segments-browser.json` 与 union 元数据是明确合成的离线夹具（因 #1/#11 未 LIVE，不冒充实测浏览器输出）。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_danmaku_corpus.json`，产物 `_out\08_corpus_offline\`。
- **常见误判**：拿 #9 的 `bilibili-danmaku-direct-result.json` 目录冒充 all-layers（缺 3 个固定文件）；以为会自动抓网络；把 `counts.view_hint` 当真实 view 计数（代码读取的其实是 `layers.receipts.view.api_code`，值 0 只是 API 码）；把 400 条观察当视频全部弹幕。
- **依赖**：标准库 + `research_bilibili_danmaku_xml`、`research_bilibili_danmaku_direct_segments`。
- **建议组合**：上游先跑 1 或按需拼装同名产物，并跑 13 生成 `*.bin`；输出 `danmaku-corpus.txt` 可给文本分析/报告引用，仍必须注明覆盖限制。

## scripts/adapters/bilibili/research_bilibili_danmaku_direct_segments.py

- **类型**：adapter / 匿名直连分段 protobuf 弹幕读取。
- **能做什么**：将 BV/av/数字输入经 view API 解析为 `cid`；按 `segment_index=1..--max-segments` 请求 `api.bilibili.com/x/v2/dm/web/seg.so?type=1&oid=<cid>&segment_index=...`；每段保存 `segment-%04d.bin`；以 protobuf wire 遍历 message 字节去重，抽字段 3/7 文本（字段7兼容 JSON 数组槽4），写 `danmaku-texts.txt`、`view.json`、`bilibili-danmaku-direct-result.json`，含 `segments_fetched/message_rows/unique_messages/unique_texts/complete=false`。
- **不能/边界**：`--input` 实际只按 BV 或数字 av/aid 处理，**不支持完整 URL 解析**（虽然帮助文字写 “or video URL”）；`--max-segments` 是显式网络预算，取 1 只证明第一段；返回 JSON（如 -352）会记录并停止；无 Cookie/登录/浏览器；提示 `hint_danmaku` 不是覆盖。
- **正确用法**（`--input`、`--output-dir` 必填；`--max-segments` 1–300、`--timeout` 5–120）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_danmaku_direct_segments.py" --input BV1Q541167Qg --output-dir "$OUT\manual_direct_segments" --max-segments 1 --timeout 15
  ```
- **当前实测**：`LIVE`。`CLI_HELP 2026-12-27T16:58:28+08:00` exit 0、`COMPILE` ok；精确命令用 `--output-dir "$OUT\09_direct_segment_one"`，`LIVE 2026-12-27T17:03:01+08:00` exit 0（0.908s）：`oid=168409646,hint=342,segments=1,unique_messages=52,unique_texts=51,complete=false`，生成 `segment-0001.bin` 6132B 等 4 文件。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_danmaku_direct_segments.json`。
- **常见误判**：传完整视频 URL（应改 BV 或数字输入，或先解析）；把 `--max-segments 1` 的 52 条当全部/提示数 342；以为每段是 XML（它是二进制 protobuf）；把 `--max-segments` 设很大但不设超时/节流导致长时间抓取。
- **依赖**：标准库 `urllib.request`、`hashlib`、`json` 等 + 本地 `research_bilibili_comments`（`API_HEADERS/api_get` 仅作请求/view 解析）。
- **建议组合**：想避开浏览器取真实分段用 9；需要元数据/命令/BAS 指针用 10，需要 WBI 签名/APP 回退用 13，需统一文本/哈希用 12/8；全量多源才用 1。

## scripts/adapters/bilibili/research_bilibili_danmaku_meta.py

- **类型**：adapter / 弹幕元数据 `DmWebViewReply` protobuf 读取器。
- **能做什么**：用一个匿名 GET `/x/v2/dm/web/view?type=1&oid=<cid>`（可选 HTTP(S) 代理）读取最多 4,000,001 字节并保存 `dm-web-view.bin`；解析 `state/count_hint/segment_config/flag_config_fields/special_danmaku_urls/command_danmaku/expressions`，对命令 payload 与 expression 嵌套字段做可读解码、URL 脱敏；写 `bilibili-danmaku-meta-result.json`（`parsed`、`complete=false`、哈希/长度/截断标志）。
- **不能/边界**：`--oid` 必须是数字 cid/oid，不是 BV；只读一个元数据窗口，**不出实质全量弹幕**；不登录无 Cookie；未知字段只报编号不保留（`unknown_fields_preserved=false`）；BAS/命令缺失只代表这次端点未返回，不能断言全站没有；`--timeout` 虽帮助无范围，函数未校验且默认30。
- **正确用法**（`--oid`、`--output-dir` 必填；可选 `--proxy`/`--timeout`）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_danmaku_meta.py" --oid 168409646 --output-dir "$OUT\manual_meta" --timeout 15
  ```
- **当前实测**：`LIVE`（两次）。`CLI_HELP 2026-12-27T16:58:28+08:00` exit 0、`COMPILE` ok。第一次 `LIVE 2026-12-27T17:03:02+08:00` exit 0（0.683s），`--oid 168409646 --output-dir "$OUT\10_metadata_one_cid"`：309B、`count_hint=342`、`special_danmaku_urls=0`、`expressions=1`、`command_danmaku=0`。第二次 `LIVE 2026-12-27T17:18:18+08:00` exit 0（0.725s），`--oid 62131 --output-dir "$OUT\10_metadata_source_62131_has_bas_pointer"`：382B、`count_hint=6000`、`special_danmaku_urls=1`（实际返回 `http://i0.hdslb.com/bfs/dm/20cef686d34cedc2491e6452f2b6b9b28189dba6.bin`）。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_danmaku_meta.json`。
- **常见误判**：把 `count_hint` 或 `expressions=1` 当完整内容；以为元数据响应自带实质常规弹幕；把 `special_danmaku_urls=0` 的一般化；把 `--oid` 传成动态评论 oid 或 BV。
- **依赖**：标准库 `urllib.request/re/json/hashlib`。
- **建议组合**：10 是 5 的前置指针发现；与 12/1 读命令/表达式，与 14/9/13 取实质文本；要先看公开 hint 并用 15/29/4 做 WBI 树一致性时也读 10。

## scripts/adapters/bilibili/research_bilibili_danmaku_segments.py

- **类型**：adapter / 浏览器内匿名分段弹幕读取（helpers + CLI）。
- **能做什么**：`--bvid` 必填，`--oid` 可选；没有 oid 时 `_bv_to_oid()` 调 view API 但取的是 `aid`（不是 `cid`）；`run_browser()` 将 JS 注入 Playwright 桥，打开 `bilibili.com/video/<bvid>`，页面内 `fetch(...credentials:'include')` 读取 `seg.so` 循环最多120段、每段约250ms、连续2个无文本响应停止；浏览器算原始段 SHA-256，返回 `texts/segments/...` 后写 `danmaku-segments-raw.json`、`danmaku-segments-result.json`（`danmaku` 行、`--max-nodes` 截断输出，`complete=false`）。
- **不能/边界**：**不会保存原始段字节**，只保存浏览器计算摘要/大小与解码文本；`--max-nodes` 只截断行数，不限制最多120段的网络预算；默认90s、循环固定等待；需 Node+Playwright，可能解包到用户缓存；`--bvid` 单跑时把 `aid` 当 `oid` 极可能查错命名空间（须显式给真实 `cid`，如从 view API 取 `cid`）；不是完整弹幕保证。
- **正确用法**（若运行，给真实 `--oid` 且新目录；`--timeout` 建议≤90）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_danmaku_segments.py" --bvid BV1Q541167Qg --oid 168409646 --output-dir "$OUT\manual_browser_segments" --timeout 60 --max-nodes 2000
  ```
- **当前实测**：`CLI_HELP_ONLY`。`CLI_HELP 2026-12-27T16:58:29+08:00` exit 0（0.347s）、`COMPILE 2026-12-27T16:58:29+08:00` ok；精确帮助命令 `python -B -X utf8 "$S\adapters\bilibili\research_bilibili_danmaku_segments.py" --help`。未 LIVE：循环≥120段含浏览器/资产解包，不是最小只读预算；仅实读源码 AST/正文。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_danmaku_segments.json`。
- **常见误判**：只给 BV 不给 cid（函数用 aid 查询，可能空/错）；以为生成原始 `.bin`；把 `--max-nodes` 当请求上限；以为结果可直接喂 12 的全管网/浏览器（它的 marker 名为 `danmaku-segments-result.json`，与 12 要求恰好一致，但内容是文字样本而非原始段）；把浏览器摘要当可离线复算的原始字节。
- **依赖**：标准库 `subprocess/os/hashlib/json` + `adapters/tumblr/research_tumblr_notes` 的 Node/Playwright 桥与浏览器运行时。
- **建议组合**：无需浏览器优先 9/13；若必须补浏览器投影用 7（投影）或本脚本（文本+每段hash），产出可喂 12 的段结果（配合 10 元数据），而 #8 的 `segments-browser.json` 更接近 1/7 的投影结构，不要混用。

## scripts/adapters/bilibili/research_bilibili_danmaku_union.py

- **类型**：tool / 离线弹幕元数据与分段回执并集（只读输入，写汇总）。
- **能做什么**：硬性要求 `--meta-dir/bilibili-danmaku-meta-result.json` 与 `--segments-dir/danmaku-segments-result.json`，校验两者 `oid` 相同；读元数据 `parsed.command_danmaku` 的 payload 摘要（`aid/bvid/title/question/vote_id/...` 与 options 前10），读分段回执 `danmaku` 行，写 `bilibili-danmaku-union-result.json`（`count_hint`、`regular_danmaku_read`、`regular_samples` 前5、`command_danmaku_read`、`command_danmaku`、输入回执 SHA-256、`complete=false`）。
- **不能/边界**：不发网络请求；只理解固定文件名/结构，不能直接吃 #10 目录里的任意名称变体或 #9 的 direct-result；只比 `oid` 字符串，不验证其他语义；普通弹幕与命令计数不能相加为总量；有行或命令才 exit 0，否则 exit 2。
- **正确用法**（三个目录必须给，且各自包含上述固定文件）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_danmaku_union.py" --meta-dir "$OUT\10_metadata_one_cid" --segments-dir "$OUT\11_browser_segments_fixture" --output-dir "$OUT\manual_danmaku_union"
  ```
  （本次没有 #11 真输出，下面用合成 `_fixtures\union_segments\danmaku-segments-result.json`，不冒充 LIVE。）
- **当前实测**：`OFFLINE_TEST`。`CLI_HELP 2026-12-27T16:58:29+08:00` exit 0、`COMPILE 2026-12-27T16:58:29+08:00` ok；实际命令 `python -B -X utf8 "$S\adapters\bilibili\research_bilibili_danmaku_union.py" --meta-dir "$OUT\10_metadata_one_cid" --segments-dir "$R\_fixtures\union_segments" --output-dir "$OUT\12_union_offline"`，`2026-12-27T17:19:12+08:00` exit 0（0.652s）：`oid=168409646,bvid=BV1Q541167Qg,count_hint=342,regular_danmaku_read=5,command_danmaku_read=0,complete=false`。元数据来自本次真实 #10（该视频无命令/BAS）；分段回执为明确合成的 5 行夹具（文本取自本次 #9 实测）。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_danmaku_union.json`，产物 `_out\12_union_offline\`。
- **常见误判**：以为可接 #9 的输出目录或 #11 的 raw 摘要（缺 `danmaku` 行时只会 0 行）；把 `regular_danmaku_read` 与 `command_danmaku_read` 当同一口径做总覆盖；忽略 `command_danmaku` 只是摘要字段，不是原命令全 payload；用 #1 的同名 marker 在同一目录造成冲突。
- **依赖**：仅标准库 `argparse/datetime/hashlib/json/pathlib`。
- **建议组合**：10（真元数据）+ 11（若可运行）或等结构保存的离线段结果 → 12；若只要 BAS 脚本，用 5+10 而非 12；要收集多层文本用 8。

## scripts/adapters/bilibili/research_bilibili_danmaku_wbi_app.py

- **类型**：adapter / WBI 签名分段 + 公开 APP 端点回退读取。
- **能做什么**：`--input` 接受 BV 或数字 aid（帮助写 URL 但实际未实现 URL 解析），先 view 取 `cid/duration`，读 nav 得 mixin，计算预期段数（`duration/360` 上取整 +4 或80），逐段按顺序尝试 `wbi/web/seg.so`→`list/seg.so`（APP）→`web/seg.so`（plain）；非 JSON protobuf 才接受，JSON 错误只记录并同段只切下一公开端点一次；保存 `nav.json`、`view.json`、各尝试 `{label}-NNN.bin` 和 `bilibili-danmaku-wbi-app-result.json`（尝试列表、接受端点、消息去重统计、`complete=false`）。
- **不能/边界**：不读 Cookie/登录，不绕过 -352；`--max-segments` 默认0按预计或80，必须显式给小预算；`--input` 传完整 URL 会被当 bvid 导致无 cid；`authentication` 固定描述为 `public_wbi_sign_and_public_app_endpoint`，但实际可能只用了 WBI 首个端点；返回段的二进制/文本是样本，不是全弹幕。
- **正确用法**（`--input`、`--output-dir` 必填；最小示例 `--max-segments 1 --pause 0`）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_danmaku_wbi_app.py" --input BV1Q541167Qg --output-dir "$OUT\manual_wbi_app" --max-segments 1 --pause 0 --timeout 15
  ```
- **当前实测**：`LIVE`。`CLI_HELP 2026-12-27T16:58:29+08:00` exit 0、`COMPILE` ok；精确命令用 `--output-dir "$OUT\13_wbi_app_one_segment"`，`LIVE 2026-12-27T17:03:46+08:00` exit 0（2.069s）：`oid=168409646,expected_segments_from_duration=1,segments_with_messages=1,unique_messages=52,unique_texts=51,last_successful_segment=1`；首段只尝试 `('wbi', bytes=6132, messages=52)` 即成功，未走 APP/plain；`nav.json` 是匿名 `code=-101` 但保留公钥。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_danmaku_wbi_app.json`。
- **常见误判**：以为每次都会走 APP；把 `authentication` 字符串当使用范围证明；以为 `--input` 可直传 URL；把 `segments_with_messages`/`unique_messages` 当完整（`complete=false`）；不设 `--max-segments` 时对长视频发起很多段请求。
- **依赖**：标准库 + 本地 `research_bilibili_comments`、`_wbi_comments`、`_direct_segments`。
- **建议组合**：想要匿名且最清晰 WBI→APP 回退证据用 13；普通直连 9、元数据 10、离线语料 8 可消费它的 `.bin`；需元数据命令时另跑 10。

## scripts/adapters/bilibili/research_bilibili_danmaku_xml.py

- **类型**：adapter / 旧版弹幕 XML 匿名读取。
- **能做什么**：`--oid` 直接请求 `comment.bilibili.com/<oid>.xml`，或 `--url` 用正则抽 BV 再调 view 解析 cid；urllib 匿名获取（默认 `Referer`/UA、可选 proxy），按 `Content-Encoding: deflate/gzip` 解压，正则解析 `<d p="...">文本</d>`（HTML 去标签/反转义）为 `text/time/attribs`；写整个解压 `danmaku.xml`、截断文本 `danmaku.txt`、`bilibili-danmaku-result.json`。只有有文本才 exit 0。
- **不能/边界**：单匿名请求只读旧 XML 窗口，不是全部弹幕；`--max-nodes` 只截断解析行与 `danmaku.txt`，**不截断整个 XML 写盘**（本次 34,502B）；BV URL 模式会额外发一次 view 请求，所以文档“ one anonymous request”仅对 `--oid` 成立；不 WBI、不登录、无重试、网络错误也继续写出空/失败结果。
- **正确用法**（`--output-dir` 必填，`--url` 或 `--oid` 至少一个；例用 `--oid` 控制单请求）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_danmaku_xml.py" --oid 168409646 --output-dir "$OUT\manual_xml" --max-nodes 5 --timeout 15
  ```
- **当前实测**：`LIVE`。`CLI_HELP 2026-12-27T16:58:30+08:00` exit 0、`COMPILE` ok；精确命令把输出目录换 `$OUT\14_xml_one_cid_max5`，`LIVE 2026-12-27T17:03:03+08:00` exit 0（0.751s）：`status=ok,count=5,content_encoding=deflate,compressed_bytes=12875,xml_bytes=34502,danmaku_returned=5`；`danmaku.xml` 实际 34,502B。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_danmaku_xml.json`。
- **常见误判**：把 `count=5` 当只有 5 条可用（其余在完整 XML 内）；把 34KB XML 当压缩包大小（解压后）；以为 `--max-nodes` 限制下载量；给普通 BV URL 时以为仍只一次请求；把旧 XML 当新分段/命令全量。
- **依赖**：仅标准库（`urllib.request/zlib/re/html/html.parser` 等）。
- **建议组合**：14 提供旧窗口原文，9/13 提供新 protobuf 分段，10 提供元数据/BAS 指针，8 可读取其 `danmaku.xml`；需要最小可信字面文本且能接受旧窗口时 14 最稳。

## scripts/adapters/bilibili/research_bilibili_dual_cursor_tree.py

- **类型**：adapter / 视频评论双游标并集树。
- **能做什么**：BV/av 解析 view/nav，WBI 读两种排序根（内部固定 3,2），把 `replies` 与 `top_replies` 合并为 roots；对 `rcount>0` 根同时以**无 Cookie opener**读 `/reply/detail` floor 游标 `next`，以**站点匿名访客 CookieJar**读 `/reply/reply` page 游标 `pn`，各受 `--child-cap` 上限；记录根/子请求回执、floor/page 节点数、only 差、union、`hint_coverage`、`missing_vs_hint`，写 `bilibili-dual-cursor-tree-raw.json` 与 result，`complete=false`。
- **不能/边界**：只匿名、无用户 Cookie/token/浏览器；只抓有正 `rcount` hint 的根，更深层父子不递归；`--child-cap` 是**每根每种游标**页数，默认200很高；根数由 `--root-pages`×根页大小控制；根请求两种排序固定，不能 CLI 选择；无 proxy 参数；结果虽可能给 `page_only_nodes` 仍不是全树。
- **正确用法**（`--input`、`--output-dir` 必填；`--root-pages` 1–20、`--page-size` 1–49、`--child-cap` 1–500）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_dual_cursor_tree.py" --input BV1Q541167Qg --output-dir "$OUT\manual_dual_cursor" --root-pages 1 --page-size 3 --child-cap 1 --child-delay 0 --timeout 15
  ```
- **当前实测**：`LIVE`。`CLI_HELP 2026-12-27T16:58:30+08:00` exit 0、`COMPILE` ok；精确命令用输出 `$OUT\15_dual_cursor_tiny`，`LIVE 2026-12-27T17:03:48+08:00` exit 0（4.024s）：`status=ok,roots_returned=6,declared_replies_on_roots=139,floor_cursor_nodes=60,page_cursor_nodes=60,page_only_nodes=0,union_child_nodes=60,tree_nodes_reported=66,hint_coverage=0.0388,missing_vs_hint=1637,complete=false`；匿名访客 Cookie 名称 `b_nut/buvid3`，值未持久化。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_dual_cursor_tree.json`。
- **常见误判**：以为两个游标必能互补出额外节点（本次 `page_only_nodes=0`）；把 60 floor/60 page 相加得120（实际 union 60，同一批节点）；忽略 `--child-cap` 是每根每 shape；把 `hint_coverage=0.0388` 当完整；以为 `--input URL` 与 BV 都支持（`parse_video_id` 支持 BV/av/URL 转 aid/cid；本例 BV 正常）。
- **依赖**：标准库 urllib/cookiejar + 本地 `research_bilibili_comments`、`_wbi_comments`。
- **建议组合**：根概览用 29/33；要比较 floor/page 两游标找差异用 15；要按 `pn` 扩更宽或类型 1/11 用 25/28/32；若 15 无可观测增益不要推断全量已读。

## scripts/adapters/bilibili/research_bilibili_dynamic_browser.py

- **类型**：adapter / B站用户动态页浏览器网络捕获。
- **能做什么**：给定数字 `--mid`、`--steps`，用 `research_tumblr_notes` 桥启动临时无头浏览器访问 `space.bilibili.com/<mid>/dynamic`，滚动并捕获含 `/x/polymer/web-dynamic/v1/feed/space` 的 JSON 响应（最多50条，每体≤4MB）；提取 `basic/module_author/module_dynamic` 的 id/type/comment_id/author/time/text/jump_url；写 `dynamic-response-N.json` 与 `bilibili-dynamic-result.json`（`pages/items/items_returned/offsets_seen/status/complete=false`）。
- **不能/边界**：只代表页面滚动捕获窗口，不是用户全部动态，更不取评论正文（仅回传 `comment_id` 作为后续线索）；`--steps` 2–30 控制滚动次数，额外每次等待约1.8s+固定8s+2.5s×2，较慢；依赖 Node/Playwright 及可能的缓存解包；`mid` 必须纯数字；`complete=false`，即使有 `status=ok` 也不是无遗漏。
- **正确用法**（`--mid`、`--output-dir` 必填；`--steps`≥2、`--timeout` 30–300）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_dynamic_browser.py" --mid 455017605 --output-dir "$OUT\manual_dynamic_browser" --steps 2 --timeout 60
  ```
- **当前实测**：`CLI_HELP_ONLY`。`CLI_HELP 2026-12-27T16:58:31+08:00` exit 0（0.344s）、`COMPILE 2026-12-27T16:58:31+08:00` ok；精确命令 `python -B -X utf8 "$S\adapters\bilibili\research_bilibili_dynamic_browser.py" --help`。未 LIVE：固定浏览器等待/滚动、缓存解包与较高耗时，非最小预算。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_dynamic_browser.json`。
- **常见误判**：把 `items` 当所有动态；把 `comment_id` 直接当 `--comment-id` 而不确认评论类型；以为不用登录浏览器就必成功（站点常给风控/空页）；把 `--steps` 当请求次数；忽略空响应时 `status=failed` 仍可能写 marker。
- **依赖**：标准库 `os/subprocess/hashlib/json` + `research_tumblr_notes` 桥、Node、Playwright/Chromium（或本地模块 zip）。
- **建议组合**：API 直读动态详情/评论用 21/18/23；本脚本只在需浏览器可见 feed 元数据时补充；结果里的 comment_id 可交 18/21 继续尝试，但别把动态 id 直接当评论 id。

## scripts/adapters/bilibili/research_bilibili_dynamic_browser_comments.py

- **类型**：adapter / 动态评论的浏览器网络捕获。
- **能做什么**：以 `--dynamic-id` 或 `--url` 正则取数字 id，打开 `https://www.bilibili.com/opus/<id>`，临时无头浏览器等待 10s、两次滚动并捕获含 `reply/wbi/main` 或 `reply/main` 的响应（最多10条/每体4MB）；从 `data.replies` 提取 rpid/文本/作者/时间/like 与内嵌 replies 摘要；写 `reply-N.json`、`bilibili-dynamic-browser-comments-result.json`（`roots_read/replies_read/comment_count_hint/complete=false`），有评论才 exit 0。
- **不能/边界**：只捕获页面实际发出的 WBI/主接口窗口，非递归完整评论树；`reply-N.json` 保存整段响应正文（可能含页面附带字段），未对 URL 内所有标识做脱敏；需 Node/Playwright，可能解包缓存；无登录、无用户 Cookie，但可能被站点重定向/空数据；`--url` 的数字正则取首个数字段，优先用干净的 `--dynamic-id`。
- **正确用法**（`--output-dir` 必填，`--dynamic-id` 或 `--url` 至少一个；推荐显式 id）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_dynamic_browser_comments.py" --dynamic-id 1256741885056122905 --output-dir "$OUT\manual_dynamic_browser_comments" --timeout 45
  ```
- **当前实测**：`CLI_HELP_ONLY`。`CLI_HELP 2026-12-27T16:58:31+08:00` exit 0（0.307s）、`COMPILE 2026-12-27T16:58:31+08:00` ok；精确帮助命令 `python -B -X utf8 "$S\adapters\bilibili\research_bilibili_dynamic_browser_comments.py" --help`。未 LIVE：无头浏览器固定 12s+等待及可能缓存解包；只有帮助/编译实测。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_dynamic_browser_comments.json`。
- **常见误判**：把 `roots_read` 当全部评论数（另有 `comment_count_hint`）；把 `--url` 随意链接中的首个数字当 id；以为 `authentication=none` 表示无匿名浏览器会话；把捕获到的 `reply/main` 非 WBI 响应当比 API 直连更全；不可把此脚本当递归子回复读取器。
- **依赖**：标准库 + `research_tumblr_notes`、Node、Playwright/Chromium；无额外 pip key。
- **建议组合**：API 直连优先 18（动态 comment_id 根）、21（detail 解析 oid）、23（WBI 根 + 子页）；当直连 `reply/main` 412 或页面 WBI 有额外窗口时，用 17 浏览器侧佐证，再与 23/18 的节点去重比较，不用它自己宣称完整。

## scripts/adapters/bilibili/research_bilibili_dynamic_comments.py

- **类型**：adapter / 动态 `comment_id` 的未签名根评论读取。
- **能做什么**：`--comment-id` 数字；按 `--reply-type`、`--modes`、`--max-pages` 调 `x/v2/reply/main`（type=1/11等、next 游标），在无根时递归尝试候选类型 11、1（有 `tried` 防重复）；把每页回执（URL/状态/字节/hash/error）和 `comments`（rpid/正文/作者/ctime/like/children 内嵌）写 `bilibili-dynamic-comments-result.json`；`complete=false`；CLI 主函数不返回业务码，进程通常 exit 0（即使空/失败）。
- **不能/边界**：只读未签名 `reply/main` 的有限窗口，不主动补子回复、不做 WBI；`--comment-id` 是动态详情暴露的评论 oid（例如 411665573），不是动态帖 id；`--reply-type` 默认1，动态常需11/由 fallback 试探；`--max-pages` 是每种 mode 上限；`complete=false`，无 `status` 顶层字段；无 `--proxy` 参数（源码有 get(proxy) 但 CLI 没暴露），CLI timeout 默认25 无校验。
- **正确用法**（`--comment-id`、`--output-dir` 必填；最小给单模式/单页）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_dynamic_comments.py" --comment-id 411665573 --reply-type 11 --modes 3 --max-pages 1 --output-dir "$OUT\manual_dynamic_comments" --timeout 15
  ```
- **当前实测**：`LIVE`。`CLI_HELP 2026-12-27T16:58:31+08:00` exit 0、`COMPILE` ok；精确命令用输出 `$OUT\18_dynamic_comments_one_page`，`LIVE 2026-12-27T17:03:03+08:00` exit 0（0.906s）：`comment_id=411665573,reply_type=11,roots_read=21,children_read=1,comment_count_hint=2126,complete=false`；没有发 WBI 签名请求。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_dynamic_comments.json`。
- **常见误判**：把动态帖 id 直接传 `--comment-id`；以为 exit 0 就有数据（看 `roots_read`）；把内嵌 children 当递归完整；以为 `--modes 2,3` 都能出数（本次只用 mode3，未声明 mode2 有效）；忽略 2126 仅是 hint。
- **依赖**：标准库 `urllib.request/re/json/hashlib/datetime`。
- **建议组合**：先 21/23 从 dynamic-id 解析 oid；18 提供不依赖 WBI 的根/内嵌回复基线；要 WBI 子回复树用 23/25/32，要双游标用15。

## scripts/adapters/bilibili/research_bilibili_dynamic_guest_limit.py

- **类型**：diagnostic adapter / 匿名动态评论访客上限取证（多探针+浏览器）。
- **能做什么**：取 nav/WBI mixin；请求 SSR HTML（保存 `ssr-summary.json` 及原响应 hash）、`reply/subject/description`（`subject-description.json`，`guest_limit`）、基线 mode3（`baseline-mode3.json`）、固定 6 个首探针（`probe-*.json`，含 mode/pagination/seek/legacy）、两排序各 `--pages` 轮分页 walk、再启浏览器读取 shadow DOM `limit-mask-tip` 与页面内 description，最后输出 `bilibili-dynamic-guest-limit-result.json` 的 `conclusion.anonymous_ceiling_confirmed`、`guest_limit_flag`、`browser_login_mask`、mode 并集、探针差集；只有其严格 ceiling 全条件满足才 exit 0，否则2；`complete=false`。
- **不能/边界**：不是通用评论导出器，更不是绕过登录；要同时满足 guest_limit=true、页面登录遮罩、两排序无新节点且所有探针0新增等条件才会 confirmed；`--pages` 默认120，且固定首探针+两轮 walk+浏览器（约8.5s+），即使减页仍非最小预算；默认 dynamic-id/oid 是硬编码样本，须与目标一致且 oid 是评论 oid非帖id；依赖 Node/Playwright；不登录、不付费、不做挑战绕过。
- **正确用法**（`--output-dir` 必填；全量诊断示例，仅在能接受高请求量时运行）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_dynamic_guest_limit.py" --dynamic-id 1256741885056122905 --oid 411665573 --output-dir "$OUT\manual_guest_limit" --pages 120 --timeout 30
  ```
- **当前实测**：`CLI_HELP_ONLY`。`CLI_HELP 2026-12-27T16:58:32+08:00` exit 0（0.529s）、`COMPILE 2026-12-27T16:58:32+08:00` ok；精确帮助命令 `python -B -X utf8 "$S\adapters\bilibili\research_bilibili_dynamic_guest_limit.py" --help`。未 LIVE：固定 6 首探针 + 双 walk 默认各120页 + 浏览器属于大量抓取/长耗时，超出本次最小只读预算。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_dynamic_guest_limit.json`。
- **常见误判**：把 `anonymous_ceiling_confirmed=false` 误读为“没有访客上限”，源码区分 `unresolved`；把 `guest_limit=true` 单独当全限制已证明；把默认 id/oid 用错目标；以为这是 WBI 评论收集器；把 `--pages` 当总请求数。
- **依赖**：标准库 `urllib/hashlib/subprocess` + 本地 `research_bilibili_comments`、`_wbi_comments`、`research_tumblr_notes` 的 Node/Playwright 桥。
- **建议组合**：若要证明某段时间匿名边界，用此诊断并保留全部原始 receipt；想实际取评论用 18/21/23；想核查其他参数空间可看 24/26，但不要用诊断脚本替代语料抽取。

## scripts/adapters/bilibili/research_bilibili_dynamic_media.py

- **类型**：adapter / 动态公开图片和嵌入视频原始媒体抓取。
- **能做什么**：`--dynamic-id`（id/URL 正则）读取 `/x/polymer/web-dynamic/v1/detail`；从 `module_dynamic.major` 的 draw/archive/pgc/article/music/common 收集封面/图片 URL，下载原图（每图读最多约20MB）到 `images/`；收集 archive bvid 或 pgc 链接，调用本地 `runtime/research_video_ytdlp.py` 以 `--quality/--max-filesize-mb/--max-duration-seconds` 下载视频到 `videos/video-NN/`，再由 `research_media_full_read` 做视觉清单；写 `detail.json`、`bilibili-dynamic-media-result.json`（media 文件/哈希、errors、visual_review、`complete=false`）。
- **不能/边界**：不读评论（只取动态媒体），无登录/用户 Cookie，但**下载原图和视频会写大量文件/流量**；`--max-filesize-mb` 仅传给视频 yt-dlp，不限制图片数量/总大小；默认视频上限100MB、时长1800s、timeout600，且视频成功/失败按条目记录，不改变整体 exit0（有成功路径就0）；依赖媒体 runtime/yt-dlp/ffmpeg 可选；不保证所有嵌入播放器可解析，不把 OCR 当视觉结论；输出 consumed 拒重跑。
- **正确用法**（`--dynamic-id`、`--output-dir` 必填；预算化例子仍可能下载媒体）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_dynamic_media.py" --dynamic-id 1256741885056122905 --output-dir "$OUT\manual_dynamic_media" --max-filesize-mb 5 --max-duration-seconds 30 --timeout 60
  ```
- **当前实测**：`CLI_HELP_ONLY`。`CLI_HELP 2026-12-27T16:58:32+08:00` exit 0（0.589s）、`COMPILE 2026-12-27T16:58:32+08:00` ok；精确帮助命令 `python -B -X utf8 "$S\adapters\bilibili\research_bilibili_dynamic_media.py" --help`。未 LIVE：会下载图片并可能触发 yt-dlp/ffmpeg 大文件、媒体解码与用户缓存/工具资产，非最小只读；回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_dynamic_media.json`。
- **常见误判**：把 `--max-filesize-mb` 误认为图片上限；把 `status`/exit0 误认为所有视频成功（看 `errors`/每行 status）；把 `visual_review` 当自动 OCR 结论；以为评论在此返回（不返回）；给普通动态 id 当评论 oid。
- **依赖**：标准库 + 本地 `runtime/research_media_full_read.py`、`research_video_ytdlp.py`（yt-dlp 资产或系统 yt-dlp，ffmpeg/ffprobe 用于视频帧/音轨；图像 HTTP 用标准库）。
- **建议组合**：要动态评论用 18/21/23/17；要单张动态封面/视觉证据且能接受下载用 20，且下载结果不替代文本评论；同系统微博媒体适配器 43 属另一平台，不直接串联。

## scripts/adapters/bilibili/research_bilibili_dynamic_oid_comments.py

- **类型**：adapter / 动态 id→评论 oid 解析 + 匿名评论。
- **能做什么**：`did()` 从动态/opus URL 或数字提取；GET detail `x/polymer/web-dynamic/v1/detail` 保存 `detail.json`，取 `item.comment_id_str`（或 basic）与 `comment_type`；按 `--modes`（默认2,3）、`--max-pages` 轮 `/x/v2/reply/main` type=ctype、oid、mode、next、ps20；保存 `replies-m{mode}-p{n}.json` 与 `bilibili-dynamic-oid-comments-result.json`，去重 rpid/作者/正文/like/root、提示/回执，`complete=false`。
- **不能/边界**：不 WBI 签名、不取子回复（只根）；不登录/Cookie；detail 可 -352/无 comment_id 导致失败；**有些 mode 可空**（本次仅 mode2 exit2，mode2+3 才得 20 条）；`--max-pages` 是每模式上限；无 `--proxy`；exit2 当无行，即使 detail 正常；结果不是完整树。
- **正确用法**（`--dynamic-id`、`--output-dir` 必填；默认两模式；`--modes` 是逗号串、`--max-pages` 是整数）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_dynamic_oid_comments.py" --dynamic-id 1256741885056122905 --output-dir "$OUT\manual_dynamic_oid" --modes 2,3 --max-pages 1 --timeout 15
  ```
- **当前实测**：`LIVE`（两轮）。`CLI_HELP 2026-12-27T16:58:33+08:00` exit 0、`COMPILE` ok。第一轮 `LIVE 2026-12-27T17:03:04+08:00` `--modes 2 --max-pages 1 --output-dir $OUT\21_dynamic_oid_one_mode` exit 2：`status=failed,resolved_oid=411665573,comment_type=11,comment_count_hint=2126,unique_comments=0`，但 `detail.json` 与 `replies-m2-p0.json` 均 HTTP200 JSON，mode2 空。第二轮精确命令 `... --modes 2,3 --max-pages 1 --output-dir "$OUT\21_dynamic_oid_two_modes" --timeout 15`，`LIVE 2026-12-27T17:18:21+08:00` exit 0（1.174s）：`status=ok,resolved_oid=411665573,comment_type=11,unique_comments=20,comment_count_hint=2126`（实际 `replies-m3` 82KB 贡献数据，m2空）。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_dynamic_oid_comments.json`。
- **常见误判**：只跑 mode2 就判断动态无评论；把详情 `comment_count_hint` 当 root 数（含所有回复）；把 `comment_type=11` 当视频 type1；把 `comment_id_str` 是字符串/长整数混用；把 exit2 误认脚本崩溃。
- **依赖**：标准库 `urllib.request/parse/re/json/hashlib/datetime`。
- **建议组合**：21 是动态评论最快解析器；需要 WBI/子回复/翻页树时接 23/25/32；需无签名根和内嵌预览可对照18；诊断匿名上限用19/26。

## scripts/adapters/bilibili/research_bilibili_dynamic_pn_boundary.py

- **类型**：diagnostic adapter / 动态 WBI `pagination_str` PN 探测。
- **能做什么**：以 `importlib` 加载 `research_bilibili_wbi_typed_comments`；取 nav mixin、按 `--modes`×`--pages` 对每个组合构造 `pagination_str={"type":1,"direction":1,"data":{"pn":pn}}`，WBI 签名请求 `/reply/wbi/main` type=args.comment_type、oid、ps20、extra params；保存每页 `bili-pn-m{mode}-p{pn}.json`，汇总 `rows/unique_ids/request_count` 到 `bilibili-dynamic-pn-boundary-result.json`，`complete=false`，返回0无条件（导航成功后）。
- **不能/边界**：仅探测指定参数组合，**不证明全参数空间边界**；默认 4 mode×5 pages=20 请求，`--modes/--pages` 无范围校验；当前加载的 typed 模块 `mixin_key()` 用无自定义 UA 的 `requests.Session.get(nav)`，本次直接 JSONDecodeError；无 proxy 透传到 requests? `--proxy` 会更新 `wbi.SESSION.proxies`，但我们未设；结果无 status，nav失败时未写 marker；不能当普通评论抓取器。
- **正确用法**（`--oid`、`--output-dir` 必填；最小探测应显式限制一个 mode 一个 pn，如 `--modes 2 --pages 1`）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_dynamic_pn_boundary.py" --oid 411665573 --comment-type 11 --modes 2 --pages 1 --output-dir "$OUT\manual_pn_boundary" --timeout 15
  ```
- **当前实测**：`LIVE` 失败（当前错误本身为实测）。`CLI_HELP 2026-12-27T16:58:33+08:00` exit 0（0.328s）、`COMPILE` ok；实际 `LIVE 2026-12-27T17:03:05+08:00` 用上面精确命令（`$OUT\22_pn_boundary_one_probe`）exit 1（1.873s），stderr `requests.exceptions.JSONDecodeError: Expecting value: line 1 column 1 (char 0)`，回溯到 `research_bilibili_wbi_typed_comments.py:48` 的 `mixin_key()`→`nav.json()`；无任何输出文件/回执 marker。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_dynamic_pn_boundary.json`（`validations[0]` 保存 traceback）。
- **常见误判**：以为返回0表示探测成功（实际 nav 失败直接异常）；把 `pagination_str` 的 PN 当被服务端一定接受；以为默认 20 probe 是小请求；忽略它依赖 #32 的私有 `SESSION` 和无UA nav；把此脚本当数据导出。
- **依赖**：标准库 `importlib/urllib.parse/hashlib/json/time` + 动态加载 #32（依赖第三方 `requests`）。
- **建议组合**：常规评论用 18/21/29/33；若要诊断 PN 行为，先确认 #32 的 nav 请求能成功（当前失败），再用最小 modes/pages；不要把它接在 #40 的匿名取证链中当作已取到评论。

## scripts/adapters/bilibili/research_bilibili_dynamic_reply_tree.py

- **类型**：adapter / 动态评论 WBI 根 + page-cursor 子回复树。
- **能做什么**：`--dynamic-id` 取 detail、解析 `comment_id_str`/`comment_type`；按 `--root-modes`、`--page-sizes`、`--max-root-pages`、`--max-empty-pages` 对未签名 `reply/main` 轮根（可为每种根页大小重复）；对正 `rcount` 根按 `--max-child-roots` 取前N、`--child-pages` 轮 `/reply/reply`，汇总唯一节点/父子边与 receipts；写 `detail.json`、`roots-s{size}-m{mode}-p{n}.json`、`children-{root}-p{n}.json`、`bilibili-dynamic-reply-tree-result.json`；有节点 exit0，否则2；`complete=false` 永远。
- **不能/边界**：根接口是 **未签名** `reply/main`（不是 WBI `reply/wbi/main` 标签尽管 docstring 讲 WBI页）；`--root-modes`/page sizes 需要合理组合，单 mode2 可零根；detail `-352` 会使无 marker；只读 detail/根/子，不登录不绕过；`--deep` 放大至90页/30页大/300子根，成本高；无 proxy CLI? 有 `--proxy`需 `http://host:port`无凭证；根类型来自 detail 非固定 type11；不证明全树。
- **正确用法**（`--dynamic-id`、`--output-dir` 必填；最小预算应限根/子页和根数，最好同时尝试3）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_dynamic_reply_tree.py" --dynamic-id 1256741885056122905 --root-modes 3 --max-root-pages 1 --max-child-roots 1 --child-pages 1 --page-sizes 3 --output-dir "$OUT\manual_dynamic_reply_tree" --timeout 15
  ```
- **当前实测**：`LIVE`，两次均未取到节点（非覆盖全树）。`CLI_HELP 2026-12-27T16:58:34+08:00` exit 0、`COMPILE` ok。试验1 `LIVE 2026-12-27T17:03:52+08:00` 用同一动态（输出 `$OUT\23_reply_tree_tiny`）`--root-modes 2 --max-root-pages 1 --max-child-roots 1 --child-pages 1 --page-sizes 3`：exit 2（1.198s），detail 解析 oid=411665573/type=11/hint=2126，但根 mode2 空，`unique_nodes=0,status=failed`。试验2 `LIVE 2026-12-27T17:04:22+08:00` 改 `--root-modes 3`（同目录被 `--fresh` 清空后重跑）：exit2（0.72s），stdout `{"status":"failed","error":"comment_oid_not_resolved","detail_code":-352}`，只留下 `detail.json`，这次 detail 本身被风控拒绝；故本脚本当前未验证成功抓取评论。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_dynamic_reply_tree.json`（两条 validations，底层 `detail.json` 可复核）。
- **常见误判**：看 docstring 以为已用 WBI 签名（源码 `REPLY=/x/v2/reply/main` 未签名）；只有 mode2 空就以为视频无评论；把 detail -352 当脚本语法错误；以为 `--max-root-pages` 限制根数（根节点总数还受每页大小/模式影响）；把 `complete=false`/failed 当完整或永久无数据；上游风控随时间会变，不能复用历史成功。
- **依赖**：标准库 `urllib.request/parse/json/hashlib/re`；无第三方依赖但无 Cookie/WBI 兜底。
- **建议组合**：动态取评论优先 21（detail 解析 + main 根）或 17（浏览器 WBI 捕获）；若需要根+子并愿意等待风控窗口，再用 23 的 mode3/子页；25/32 的 WBI 版本理论上更适合树，但 #32 当前 nav UA 失败、#25 参数/类型需核对；不要用 23 一次失败断言评论不存在。

## scripts/adapters/bilibili/research_bilibili_dynamic_route_probe.py

- **类型**：diagnostic adapter / 动态评论多路由参数探测。
- **能做什么**：默认或传入 `--oid/--dynamic-id/--reply-type`，先 nav WBI；依次 WBI probe：4 个 mode（0,1,2,3）+2 个 plat（0,2）+5 个 `pagination_str` 变体 +2 个 `seek_rpid`；再 plain probe：legacy `reply?sort2/0`、main-app、`reply/hot`、`wbi/hot`、`subject/description`、`interaction-status` 共7；再取 `t.bilibili.com/<dynamic_id>` 并从 HTML 正则抽图片 URL（至多3，只有 PNG/RIFF 魔数才存 `dynamic-media-N.*`）；写 `probe-*.json` 与 `route-probe-result.json`，列出每探针状态/条数/首3 ids/hint/has_next；`complete=false`，正常 exit0。
- **不能/边界**：固定20+探针，**非参数化小预算**；不是评论爬虫，只做环境诊断；旧 `seek_rpid` 硬编码、默认 dynamic_id/oid 仅样本；每次 `--media-url` 或页面抽图可能下载最多3个媒体；无去重持久数据；WBI mixin 失败时可能只打印 ok:false 但 exit2?（main returns2 for no mixin；仅已消费返回2；之后正常0）；无用户登录/挑战绕过。
- **正确用法**（`--output-dir` 必填；推荐仅在需要诊断时运行，`--timeout` 足够，`--media-url`一般留空）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_dynamic_route_probe.py" --oid 411665573 --dynamic-id 1256741885056122905 --reply-type 11 --output-dir "$OUT\manual_route_probe" --timeout 15
  ```
- **当前实测**：`CLI_HELP_ONLY`。`CLI_HELP 2026-12-27T16:58:34+08:00` exit 0（0.536s）、`COMPILE 2026-12-27T16:58:34+08:00` ok；精确帮助命令 `python -B -X utf8 "$S\adapters\bilibili\research_bilibili_dynamic_route_probe.py" --help`。未 LIVE：固定 20+路由请求并可能取媒体，不适合最小只读；回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_dynamic_route_probe.json`。
- **常见误判**：把探针返回 `reply_count` 当完整评论；以为 `--timeout` 限制总请求数；把默认旧 uid 的 `seek_rpid` 或 sample dynamic id 当当前目标；把诊断结果喂分析管线；未设置 `--media-url` 也可能抓页面图片。
- **依赖**：标准库 urllib/urllib.parse/json/hashlib/re + 本地 `research_bilibili_comments`、`_wbi_comments`。
- **建议组合**：诊断路由用 24，边界成体系用19/26，实际抓评论用18/21/29；若 24 报某路由异常，选已验证 fallback 而非硬重试。

## scripts/adapters/bilibili/research_bilibili_dynamic_tree_full.py

- **类型**：adapter / 动态评论页游标根+子节点树（带 hint/complete 标志）。
- **能做什么**：`--input` 当数字 oid 直接用（不做 detail 解析！），取 nav WBI；对 `root_types=sorted({1, --comment-type})`（默认1,11 两类根）各跑 mode3、2 的 `reply/wbi/main` 根页（`--root-pages` 默认30，ps49，按 next_offset 翻页），合并 `replies/top_replies/top/hots` 去重；对正 rcount 根用匿名 `reply/reply`（未签名）按 `pn=1..child-cap` 取子页；写 `bilibili-dynamic-tree-full-raw.json`、result（`roots_returned/declared_child_nodes/child_nodes/tree_nodes/child_codes/children_complete`、`complete=false`）。
- **不能/边界**：**输入应为数字评论 oid**；帮助说“dynamic id or numeric oid”但源码直接把 `--input` 当 oid，给长帖 id 不等价；默认会读 type1 与11 两种根，且对每个有 rcount 根扩大量子页，**无根数总预算**，因此本次只选零回复公开视频 oid 411665573/type1 来保证空扩展；有 WBI 根签名但子页未签；`complete=false` 恒定，另有 `children_complete` 只在节点数≥声明且 hint>0 的布尔；不登录不绕过；不遍历深层祖父关系。
- **正确用法**（若运行，`--input` 用 oid，`--output-dir` 必填；建议 `--comment-type 1 --root-pages 1 --child-cap 1` 先试探）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_dynamic_tree_full.py" --input 411665573 --comment-type 1 --root-pages 1 --child-cap 1 --output-dir "$OUT\manual_tree_full" --timeout 15
  ```
- **当前实测**：`LIVE`（有界空视频边界）。`CLI_HELP 2026-12-27T16:58:35+08:00` exit 0、`COMPILE` ok；精确命令同推荐但输出 `$OUT\25_tree_full_zero_child_budget`，`LIVE 2026-12-27T17:04:23+08:00` exit 0? 实际进程 exit 2（1.052s），stdout `status=failed,roots_returned=0,declared_child_nodes=0,child_nodes=0,tree_nodes=0,child_codes={},complete=false`；原始 receipt `root_pages` 两条均 `{rows:0,is_end:true,error:null}`（type1，mode3/2），未触发子页。选择 `BV1nV411Q7Vb`/aid411665573（view 报 `reply=0`）是为避免两类型×多根子页超预算，不把它解释为动态411665573全平台无评论。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_dynamic_tree_full.json`。
- **常见误判**：把 `--input` 传长 dynamic id（源码未解析，实际应按评论 oid，先用21）；以为只抓 `--comment-type 11`（还总会加1）；把 `child_cap` 当总子页（每根上限）；把 `children_complete` 当全面完整（仅声明子节点计数，且 `complete` 仍 false）；在热门帖用默认30根页×所有正rcount根会非常多请求；把零回复选的 exit2 当脚本坏了。
- **依赖**：标准库 urllib.parse/urllib.request/json/hashlib + 本地 `research_bilibili_comments`、`_wbi_comments`（通过 `wbi` 签名）。
- **建议组合**：先 21 解析动态 oid；要小预算动态根/少量子页用 23；要确认类型1/11差异可用本脚本但限根页/child-cap，接受失败/空结果并保留 raw；静态视频树用 28/15/29，不要用 25 直接传 BV。

## scripts/adapters/bilibili/research_bilibili_guest_limit_routes.py

- **类型**：diagnostic adapter / 动态评论多路由访客上限固定探针。
- **能做什么**：读取 nav WBI、用 baseline WBI main、subject description（含 guest_limit/count），对固定规格表逐一请求：type 17/1/12、`reply/search`（keyword“的” totalRank，WBI 签名）、plat0/2、mode2/4/5/6、非WBI main、legacy reply nohot0/1；保存每条原文 `variant-*.json`（以及 baseline/subject-description）和 `bilibili-guest-limit-routes-result.json`，用 `build_result` 计算 `crossed_guest_limit`/hint等；固定返回0（navigation成功即可，即使全失败）。
- **不能/边界**：固定约17请求且只列出的变体，不是所有可能路由的数学穷尽；不是通用导出器，不能提取整棵评论树；不登录、不 Cookie、不绕过；`--oid` 默认旧样本411665573；无 browser；`--timeout` single请求超时；`complete=false`；没有输出消费 mark保护? 有 marker.exists check；返回值常0，要看 JSON。
- **正确用法**（`--output-dir` 必填；`--oid` 可选默认411665573）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_guest_limit_routes.py" --oid 411665573 --output-dir "$OUT\manual_guest_routes" --timeout 20
  ```
- **当前实测**：`CLI_HELP_ONLY`。`CLI_HELP 2026-12-27T16:58:35+08:00` exit 0（0.442s）、`COMPILE 2026-12-27T16:58:35+08:00` ok；精确帮助命令 `python -B -X utf8 "$S\adapters\bilibili\research_bilibili_guest_limit_routes.py" --help`。未 LIVE：固定17请求的多路由探针不是“最小单次”，且会大量落原始变体。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_guest_limit_routes.json`。
- **常见误判**：把 `crossed_guest_limit=false` 当作已证明无任何登录外评论（仅这些变体未见新增）；看 exit0 就以为有成功数据；把 `totalRank` 搜索响应当评论正文树；把 WBI `web_location` 参数与浏览器页面、Cookie 会话混为一谈。
- **依赖**：标准库 urllib.parse/urllib.request/json/hashlib/time + 本地 `research_bilibili_comments`、`_wbi_comments`（及 WBI 签名器）。
- **建议组合**：边界综合证据用 19+26（或24）；抽取用18/21/23/29；26 与19 的 `unresolved/false` 只能说明探针集未收敛，不证明所有匿名用户都一样。

## scripts/adapters/bilibili/research_bilibili_main_roots.py

- **类型**：adapter / 视频评论旧非 WBI `reply/main` 根+子页。
- **能做什么**：`--aid` 或 `--oid` 数字，`--type` choices(1,11,12)默认1；用 `requests.Session()` 取 `/x/v2/reply/main`（`next`游标、每页 `ps=20` 硬编码，按 `--modes` 逗号、`--max-pages`、`--retries`）；存 `roots-mode{m}-p{n}.json`；合并 `replies/top_replies/top/hots` 得 roots（rpid/rcount/正文200/首次mode），对正 rcount 根逐页 `/reply/reply?pn=` 存 `child-{rid}-p{n}.json`；最后读原始根 JSON 找 `cursor.all_count`，写 raw? result `bilibili-main-roots-result.json`（roots/children/nodes/hint/child_codes/receipts、complete=false）；有 roots exit0 else2。
- **不能/边界**：非 WBI、接口旧/不稳定，公开文档标 deprecated，可能返回0行或 code0空集；`--retries` 只用于根请求，子页无重试；`--type` 不是从 URL 解析；根页 `ps=20` 固定不暴露；每根子页上限 `--child-pages`，不取更深递归；无 cookie/token使用但 requests 有默认 session；无 `--proxy`；`complete=false`；help不校验 timeout/pages范围? argparse no bounds check so careful。
- **正确用法**（`--output-dir` 必填，`--aid` 或 `--oid` 至少一个数字）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_main_roots.py" --aid 455017605 --output-dir "$OUT\manual_main_roots_heavy" --modes 3 --max-pages 1 --child-pages 1 --timeout 15 --retries 0
  ```
  注意：有评论的视频会对其每个正 rcount 根各取子页；预算极小先用零评论视频或改用 29。
- **当前实测**：`LIVE`（零评论边界）。`CLI_HELP 2026-12-27T16:58:36+08:00` exit 0（0.846s）、`COMPILE` ok；实际精确命令 `python -B -X utf8 "$S\adapters\bilibili\research_bilibili_main_roots.py" --aid 411665573 --modes 3 --max-pages 1 --child-pages 1 --timeout 15 --retries 0 --output-dir "$OUT\27_main_roots_zero_child_budget"`，`LIVE 2026-12-27T17:04:24+08:00` exit 2（1.516s）：`status=failed,roots_returned=0,children_returned=0,nodes=0,comment_total_hint=None`；`roots-mode3-p1.json` 实际是 `{"code":0,"message":"OK"}` 但无可用行（零评论公开视频 BV1nV411Q7Vb/aid411665573），故不是传输异常。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_main_roots.json`。
- **常见误判**：以为还是当前主接口（已 deprecated，可能只对部分视频答）；code=0空数组判成脚本成功/数据完整（status failed exit2）；把 `comment_total_hint` 当完整；不设小预算在热门视频上对每根扩子页；忽略 `--type` 对动态需11/12而默认1。
- **依赖**：第三方 `requests` + 标准库 `urllib.parse/json/hashlib/time/datetime`。
- **建议组合**：当前活跃视频优先 29/33/6（WBI）或 4/32（typed）；27 作为旧接口 A/B 对照，而非主要来源；要递归子页用15/28/23/25，用后对照其 `child_codes`。

## scripts/adapters/bilibili/research_bilibili_union_tree.py

- **类型**：adapter / 视频 WBI 根双排序 + 匿名访客子页树。
- **能做什么**：`--input` parse BV/av/URL；取 view/nav；用 WBI `read_root_page` 对 mode3、2 各读 `--pages` 页（`--page-size`），合并 `replies/top_replies/top/hots` 的根（含 rpid/uname/author_id/text/like/reply_count/ctime/root/parent/sort_mode），`merge` 以 rpid 去重；新建站点匿名访客 CookieJar，对每个 rcount>0 根按 `--child-pages`（ps20）取未签名 `/reply/reply`，保存 `bilibili-union-tree-raw.json` 和 `bilibili-union-tree-result.json`（roots/children/tree_nodes_reported/hint_coverage/complete=false），成功有根 exit0 else2。
- **不能/边界**：只匿名访客 Cookie，不读用户 Cookie；两种排序固定、根页大小由参数；**子页请求数会随正 rcount 根数放大**（没有根数 cap），所以热门帖默认成本高；子回复只按 pn，非完整深层；`complete=false`；有 `--child-delay` 秒，最小设0；无 proxy选项；零评论根可能出现原始回执 rows=1但规范化/rpid过滤后0，须看 result。
- **正确用法**（`--input`、`--output-dir` 必填；预算小例先低 pages/size）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_union_tree.py" --input BV1Q541167Qg --output-dir "$OUT\manual_union_tree" --pages 1 --page-size 3 --child-pages 1 --child-delay 0 --timeout 15
  ```
- **当前实测**：`LIVE`（零评论边界；注意原始 rows 非零但可用根0）。`CLI_HELP 2026-12-27T16:58:37+08:00` exit 0、`COMPILE` ok；实际命令用 `--input BV1nV411Q7Vb --output-dir "$OUT\28_union_tree_zero_child_budget" ...`，`LIVE 2026-12-27T17:04:25+08:00` exit2（1.528s）：`status=failed,roots_returned=0,children_returned=0,tree_nodes_reported=0,hint_coverage=null,complete=false`；raw `root_pages` 两条 HTTP200、rows=1、error=null，但无可用 rpid 根，因此未发起子页（`child_root_requests` 未在 stdout，result=False）。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_union_tree.json`。
- **常见误判**：把 raw `rows=1` 或 HTTP200 当 result有根；把每根子页都取当只有少量；把 `hint_coverage` null 当0覆盖；以为这是全树；忽略匿名访客 cookie名（b_nut/buvid3）只保存名字不保存值；用动态 id 当 `--input`（它 parse_video_id 是视频 BV/av/URL）。
- **依赖**：标准库 `http.cookiejar/urllib.request/urllib.parse/hashlib/json/time` + 本地 `research_bilibili_comments`、`_wbi_comments`、`_wbi_union`。
- **建议组合**：要根窗口用 33/29，单游标/双游标对照用15，子页更宽用 28（只视频）；动态评论用21/23/25。把 28 的原始 rows 与 result 数同时报告，避免误读空边界。

## scripts/adapters/bilibili/research_bilibili_wbi_comments.py

- **类型**：adapter / WBI 签名视频根评论。
- **能做什么**：`--input` parse BV/av/URL；取 view/nav 得混入键；`read_root_page` 对 `--mode`（2/3）、`--pages`、`--page-size` 读取 `/x/v2/reply/wbi/main`，按 `pagination_reply.next_offset` 翻页；只保留根字段（rpid/author/author_id/text/like_count/reply_count/created_at/parent/root）；写 `bilibili-wbi-raw.json`（view/nav状态/pages摘要）与 `bilibili-wbi-result.json`；成功有根 exit0 else2，`complete=false`。
- **不能/边界**：只根，不取子回复、不签名子接口；只 WBI main，不做非WBI fallback；`--mode` 单值 choice(2,3)，不是并集；页大小1–49、pages1–20、timeout5–120；无 cookie read/user；上游风控可能仍返回错误；raw 写的是 `nav_status` 与 pages而非完整响应体；不能以 `hint` 证明全量。
- **正确用法**（`--input`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_wbi_comments.py" --input BV1Q541167Qg --output-dir "$OUT\manual_wbi_comments" --pages 1 --page-size 3 --mode 3 --timeout 15
  ```
- **当前实测**：`LIVE`。`CLI_HELP 2026-12-27T16:58:37+08:00` exit 0、`COMPILE` ok；精确命令用 `$OUT\29_wbi_comments_one_page`，`LIVE 2026-12-27T17:04:27+08:00` exit0（1.56s）：`status=ok,pages_read=1,roots_returned=3`；实际前3根 rpid 2576608401/2576716945/2576884185，标题《夏娜/绯色的空》帖子统计 `reply=1703`，`complete=false`。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_wbi_comments.json`、`_out\29_wbi_comments_one_page\bilibili-wbi-result.json`。
- **常见误判**：把 `roots_returned=3` 当总数；以为自动取全部排序（单 `--mode`）；把 raw 文件当完整服务端原文（它只记录 view/nav状态/pages）；试图用它递归子评论；把 1703 hint 或 `complete=false` 忽略。
- **依赖**：标准库 urllib.parse/urllib.request/hashlib/json/time + 本地 `research_bilibili_comments`、`_wbi_core`（内部需从 #6 取 headers/api_get）。
- **建议组合**：根样本用29；双排序并集用33；需要完整分层/子页用28/15/6；搜索用31；typed动态/专栏用32（当前 nav 失败）或4专栏专用。

## scripts/adapters/bilibili/research_bilibili_wbi_core.py

- **类型**：runtime/helper 库（**无 CLI argparse、无 main**）。
- **能做什么**：导出 `MIXIN_KEY_TABLE`、`wbi_mixin_key(nav)`、`wbi_sign(params,mixin)`、`page_params(aid,mode,page_size,offset=None,reply_type=1)`、`read_root_page(aid,mode,page_size,offset,mixin,timeout,reply_type=1)`；`wbi_mixin_key` 从 nav 的 wbi_img 文件名取 img/sub 键并按排列表拼 mixin；`wbi_sign` 添加 `wts`、清 `!'()*` 字符后排序 urlencoded MD5 生成 `w_rid`；`page_params` 生成 type/oid/mode/ps/web_location=1315875 + 可选 JSON `pagination_str`；`read_root_page` 懒导入 #6 的 `api_get/error_for` 并 GET `reply/wbi/main`。
- **不能/边界**：无命令行，直接 `python wbi_core.py --help` 只导入后静默 exit0，不是 CLI帮助；导入时修改 sys.path 并加载 `_paths`（本地环境定位）；`wbi_mixin_key` 虽接受 len>=16，但 `MIXIN_KEY_TABLE` 有最大索引63，**24+24=48 chars 输入实际返回 None**（本次纯函数验证输出 null），docstring 所谓“2026-12缩短到24位已接受”与代码不符；当前真实 nav 是32+32=64，故多数 WBI CLI正常；`wbi_sign` 只对计算 hash 的 `clean` 字典滤特殊字符，**返回的 `values` 字典中原始字符未清理**（实际返回 `bad='a!b(c)d*e\''`）；`read_root_page` 有网络副作用需传正确参数。
- **正确用法**（作为库 import；无必填 CLI 参数；示例命令可复现关键纯函数）：
  ```powershell
  python -B -X utf8 -c "import sys; sys.path.insert(0,r'$S\adapters\bilibili'); import research_bilibili_wbi_core as c; nav={'data':{'wbi_img':{'img_url':'https://i0.hdslb.com/bfs/wbi/7cd084941338484aae1ad9425b84077c.png','sub_url':'https://i0.hdslb.com/bfs/wbi/4932caff0ff746eab6f01bf08b70ac45.png'}}}; m=c.wbi_mixin_key(nav); print(m, len(c.wbi_sign({'type':1,'oid':'455017605'},m)['w_rid']))"
  ```
- **当前实测**：`IMPORT_TEST` + `COMPILE`。`--help 2026-12-27T16:58:38+08:00` exit0但仅因为脚本无入口忽略参数；`COMPILE 2026-12-27T16:58:38+08:00` ok；独立纯函数验证 `2026-12-27T17:19:13+08:00` exit0：`mixin_key_32="ea1db124af3c7062474693fa704f4ff8"`（32位），`mixin_key_24=null`（输入24+24 hex），`sign_wts_type=int`、`w_rid_len=32`、`page_params_type=11`（我们传reply_type11）、`page_params_has_pagination_str=true`；完整命令/输出在回执 validations。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_wbi_core.json`、`_out\30_wbi_core_import_test\stdout.json`。
- **常见误判**：把它当可直接运行的适配器；见 `--help` exit0 以为有CLI；认为 docstring 的24字节修复已生效；把 `wbi_sign` 返回的原始参数当成都被净化（只影响 w_rid，客户端仍应自行过滤）；把 `wbi_mixin_key` 失败当 nav 无网络，不检查 key 长度。
- **依赖**：仅标准库 `hashlib/json/time/urllib.parse` + 导入时 `_paths`；`read_root_page` 延迟导入 #6。无第三方 key。
- **建议组合**：供 6/15/29/31/33/4/5 等复用签名的核心；若要独立验证签名先用本模块纯函数，再跑 6/29；不要在 22/32 的nav失败上归咎本模块（它们自身的 requests 无UA问题另计）。

## scripts/adapters/bilibili/research_bilibili_wbi_search.py

- **类型**：adapter / WBI 匿名视频搜索。
- **能做什么**：`--query` 必填，nav 取 mixin，按 `--orders`（pubdate/click/dm/stow/default 多选）、`--pages`、`--page-size` 用 WBI 签名 GET `x/web-interface/wbi/search/type?search_type=video...`；保存 `bili-search-{order}-page-{n}.json` 每页原始 JSON；按 bvid 去重合并，保留来源 order:page，抽 `plain` 标题/描述（HTML unescape 去标签）；识别 `data.v_voucher` 反爬/挑战并停该类请求，记录 `pages/stop_reason/num_results_hint/videos_returned/complete=false`；有视频 exit0 else2。
- **不能/边界**：搜索是公开视频索引，不返回评论/弹幕/正文全文；`num_results_hint` 是服务端上限（本次1000）不是全部命中；只按给定 order/pages/page_size；签名依赖 nav 公钥，无登录/Cookie；`--orders` 传多个时合并但每order各自 pages，可能大量；voucher 只记录，不绕过；搜索排序/保护/地域变动。
- **正确用法**（`--query`、`--output-dir` 必填；`--orders` 可一个或多个；ranges pages1–100、size1–50、timeout5–120）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_wbi_search.py" --query "手工" --output-dir "$OUT\manual_wbi_search" --pages 1 --page-size 3 --orders pubdate --timeout 15
  ```
- **当前实测**：`LIVE`。`CLI_HELP 2026-12-27T16:58:38+08:00` exit0、`COMPILE` ok；精确命令用输出 `$OUT\31_wbi_search_one_page_pubdate`，`LIVE 2026-12-27T17:04:28+08:00` exit0（1.49s）：`status=ok,query=手工,videos_returned=3,num_results_hint=1000,pages=1,stop_reason=cursor_window_end,complete=false`；前两条 bvid `BV1512jzzEGw`（解压拓印画…）、`BV1v12jzzE72`（雪球…）。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_wbi_search.json`。
- **常见误判**：把 `num_results_hint=1000` 当精确总数/全可翻；把多个 order 当自动全部互斥；忽略 `v_voucher` 挑战（它不会自动过验证）；把视频搜索当评论/用户搜索；输出标题去 HTML标签不等于正文语义。
- **依赖**：标准库 `urllib.parse/urllib.request`、`html.parser`、`re/json/hashlib/time` 等 + 本地 `research_bilibili_comments`、`_wbi_comments`（及 `_wbi_core`）。
- **建议组合**：用31找候选 BV→6/29/33/9/13 抓评论弹幕；需要专栏搜索不适用；根据结果里的 bvid 再调10元数据以查danmaku/BAS指针；若31命中 `v_voucher`，记录停止，换关键词/排序或降低页数，不冒充有结果。

## scripts/adapters/bilibili/research_bilibili_wbi_typed_comments.py

- **类型**：adapter / type 1/11/12 通用 WBI 根评论 + 非签子回复。
- **能做什么**：`--oid`（或别名 `--aid`）、`--type`（1视频/11动态/12文章），取 nav mixin（`requests.Session.get` 无自定义 headers），按 `--modes` 逗号（默认2,3）、`--max-pages`、`--page-size` 签名 GET `/reply/wbi/main`，存每页 `roots-m{mode}-p{n}.json`，合根并按 root rcount 决定以 `/reply/reply` 未签 `pn` 取子页存 `child-{rid}-p{n}.json`；写 `bilibili-wbi-typed-result.json`（模式统计/roots/children/nodes/hint/receipts/complete，complete 条件为达到 hint 且全部 HTTP200/code0）；有根 exit0 else2。
- **不能/边界**：当前实跑失败于 nav JSON：`mixin_key()` 调无 UA 的 `SESSION.get(nav)` 得到非JSON（requests JSONDecodeError line48），CLI 未捕获 traceback exit1，**无法完成任何请求**；即使正常也只能按类型/pages/mode，子页未加WBI、不递归更深；`complete=true` 只是匿名 hint 等式的条件；不读用户 Cookie/登录；“typed corpus closes exact public-hint”这种表述局限；`--type` choices 3类，`--oid`/`--aid` 需数字，传BV无效；无 proxy CLI。
- **正确用法**（`--oid`或`--aid`、`--output-dir` 必填；当前应先修复/等待 nav 返回 JSON；示例最小）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_wbi_typed_comments.py" --oid 411665573 --type 1 --modes 3 --max-pages 1 --page-size 3 --child-pages 1 --timeout 15 --output-dir "$OUT\manual_wbi_typed"
  ```
- **当前实测**：`LIVE` 当前环境失败。`CLI_HELP 2026-12-27T16:58:39+08:00` exit0（1.241s）、`COMPILE 2026-12-27T16:58:39+08:00` ok；实际 `LIVE 2026-12-27T17:04:30+08:00` 精确命令 `python -B -X utf8 "$S\adapters\bilibili\research_bilibili_wbi_typed_comments.py" --oid 411665573 --type 1 --modes 3 --max-pages 1 --page-size 3 --child-pages 1 --timeout 15 --output-dir "$OUT\32_typed_comments_zero_child_budget"` exit1（1.375s）：stderr 回溯 `requests.models.JSONDecodeError`→`mixin_key()` line48→`nav.json()`，无输出文件；未到达评论 API。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_wbi_typed_comments.json` 保存完整 traceback。
- **常见误判**：把代码里的类型1/11/12当自动适配任意ID；把 `--aid` 别名当可以放BV；见 `--help` 可用就以为live可用；认为子页也会签名；忽略退出码1 traceback 不是“无评论”；把 `complete=true` 绝对化。
- **依赖**：第三方 `requests`（关键失败源：nav无自定义 UA）+ 标准库 `urllib.parse/urllib.request/json/hashlib/time` + 本地 `research_bilibili_wbi_core`。
- **建议组合**：当前可用替代是 29/33（视频根）、6（视频根+自动非WBI fallback）、21/18/23（动态）；本脚本/22 要等 nav 请求修复/站点返回后再做typed树。若用于离线，可先读31搜视频再29。

## scripts/adapters/bilibili/research_bilibili_wbi_union.py

- **类型**：adapter / 视频 WBI 双排序根合并器。
- **能做什么**：`--input` parse BV/av/URL；取 view/nav；`--modes` 多值 choices 2/3（默认[3,2]）逐 mode 用 `read_root_page` 读 `--pages`、`--page-size` 的根，合并 `replies/top_replies/top/hots`（raw 行），`merge` 以 rpid 去重；写 `bilibili-wbi-union-raw.json`（view+pages）与 `bilibili-wbi-union-result.json`（per_mode_rows、roots_returned、union_gain_over_primary、comments、complete=false）；成功有 merged exit0 else2。
- **不能/边界**：只根，不子回复；只 WBI；无 Cookie/用户会话；`union_gain_over_primary` 计算是 `len(merged) - per_mode_rows[first_mode]`，而 `per_mode_rows` 统计**去重前原始行**（含top/重复），因此可出现负值（本次 -1），不是实际丢失；pages/page-size ranges1–20/1–49；没有 hint 覆盖判定；默认两种mode成本翻倍；`--modes` nargs+ int。
- **正确用法**（`--input`、`--output-dir` 必填；最小只取一种可 `--modes 3 --pages 1 --page-size 3`）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_bilibili_wbi_union.py" --input BV1Q541167Qg --output-dir "$OUT\manual_wbi_union" --pages 1 --page-size 3 --modes 3 --timeout 15
  ```
- **当前实测**：`LIVE`。`CLI_HELP 2026-12-27T16:58:40+08:00` exit0、`COMPILE 2026-12-27T16:58:40+08:00` ok；精确命令 `python -B -X utf8 "$S\adapters\bilibili\research_bilibili_wbi_union.py" --input BV1Q541167Qg --output-dir "$OUT\33_wbi_union_one_page" --pages 1 --page-size 3 --modes 3 --timeout 15`，`LIVE 2026-12-27T17:04:31+08:00` exit0（1.253s）：`status=ok,per_mode_rows={"3":4},roots_returned=3,union_gain_over_primary=-1,complete=false`；实际去重后3根（原始行4含重复/pinned口径），说明负增益是口径瑕疵不是丢数据。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_bilibili_wbi_union.json`。
- **常见误判**：把 `union_gain_over_primary` 负值当抓取少了；把 `per_mode_rows=4` 与 `roots_returned=3` 等号；只跑 mode3以为两排序合并；把 `roots_returned` 当全量；以为这是递归树。
- **依赖**：标准库 `urllib.parse/hashlib/json/time/datetime` + 本地 `research_bilibili_comments`、`_wbi_comments`、`_wbi_core`。
- **建议组合**：根比较/双排序用33+29；要子页用28/15/6；动态页用21/23；`union_gain_over_primary` 最好报告时同时给 per_mode_raw与去重roots，避免误导。

## scripts/adapters/bilibili/research_social_content.py

- **类型**：candidate adapter / 受 consent-gate 约束的 B站视频详情与热评候选读取（docstring 明示“not installed”）。
- **能做什么**：`bilibili_read()` 只针对 canonical `https://www.bilibili.com/video/BV...`；`operation=detail` GET `x/web-interface/view` 生成视频描述元数据 receipt；`operation=comments` GET `x/v2/reply?type=1&oid=<aid>&sort=2&pn=...&ps=...`，把 embedded replies 做校验并返回 `public_comment_text` receipt（含 aid/completeness/seen ids/pagination info等），每次请求前 `social.gate(state_from_db(...), run_id, question_sha256,prompt_id,platform='bilibili')` 重查当前 consent；不跟随重定向（NoRedirect），最大1MiB、无重试；CLI 输出 JSON 到 stdout（**没有 `--output-dir`**），业务被门禁/URL校验阻断时 catch 并 exit2 `status=stopped`。
- **不能/边界**：不是已安装通用适配器；必须提供真实接受状态 SQLite（community accepted、选中 bilibili、access 非 blocked，且 run/question/prompt 绑定一致）；没有该 state 不可发正常请求；comments 仅1次API、page1–2、size1–5、embedded replies不递归；detail只元数据描述（不含正文转写）；无 output-dir/无本地marker，CLI只打印；无Cookie/登录；本次用未接受态门禁，未实际访问上游。
- **正确用法**（requires active accepted run state，仅示意；不要伪造 consent state）：
  ```powershell
  python -B -X utf8 "$S\adapters\bilibili\research_social_content.py" --db "$RUN_STATE_DB" --run-id "$RUN_ID" --question-sha256 "$QUESTION_SHA256" --prompt-id "$PROMPT_ID" --url "https://www.bilibili.com/video/BV1Q541167Qg/" --operation detail --page 1 --page-size 1
  ```
- **当前实测**：`OFFLINE_GATE_TEST` / `NEEDS_RUN_STATE`。`CLI_HELP 2026-12-27T16:58:40+08:00` exit0（0.553s）、`COMPILE 2026-12-27T16:58:40+08:00` ok。实际对 `_fixtures\social_state_unaccepted.sqlite`（只读 SQLite，state={"community":{"status":"pending"}}，不伪造 accepted）执行无 `--output-dir` 的精确 CLI：exit2，stdout `{"schema":"social-bilibili-content-candidate-v1","status":"stopped","stop_route":true,"error_type":"ValueError","message":"Check current consent, binding, canonical BV and previous receipts; no request replayed."}`，无文件/无网络请求；此前带 `--output-dir` 的调用只触发 argparse `unrecognized arguments`，确认它不支持该参数。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_social_content.json`（validations 两条）。
- **常见误判**：给 `--output-dir`（会 usage error）；把 `status=stopped` 当脚本坏了（这是 consent gate 设计）；拿任意SQLite或伪造accepted状态绕过；把 `operation=detail` 当全文；把embedded replies当完整树；把 comments 的 `pagination_next="unverified_do_not_infer_from_count"` 当可递归。
- **依赖**：标准库 urllib/sqlite3/json/hashlib + 本地 `scripts/runtime/research_social_search.py`、`research_community.py`（及其SQLite state schema）。
- **建议组合**：仅在官方已建立并接受 run/consent 时使用；普通匿名审计用6/29/21/23；不要把它的候选输出当已安装运行路径。

## scripts/adapters/weibo/research_weibo_comments.py

- **类型**：adapter / 微博匿名移动端 hotflow + legacy + PC AJAX + 可选楼中楼综合。
- **能做什么**：`--post` 数字 mid 或 weibo.com/m.weibo.cn URL/短路径解析；mobile `m.weibo.cn/comments/hotflow` 按 `--pages/--limit` 读，遇到访客挑战可 `--visitor auto` 在内存用 passport genvisitor/incarnate 取匿名 visitor；可选 `--legacy-pages` 读旧 `/api/comments/show`；默认读 PC `ajax/statuses/buildComments`（`--ajax-pages` 默认200、`--flow` default both、max_id_type 0/1，匿名内存 visitor，临时网络错误按 `--retries` 最多重试），从平/嵌套envelope提取 rows；可选 `--include-replies` 走 hotFlowChild 及 PC AJAX 楼中楼，按根/页预算；输出 `weibo-comments-page-N.json`、`weibo-legacy-comments-page-N.json`、`weibo-ajax-flow-{flow}-type-{t}-page-{n}.json`、`weibo-comments-result.json`；`status ok` 有items；exit0 for ok/no_gain,2 failed；`cookie_values_persisted=false`。
- **不能/边界**：匿名窗口不等于全量，`total_hint`仅提示；Cookie（访客）只在进程内存/模块全局 `AJAX_COOKIE`，不持久化；`--pages`只控 hotflow，**默认--ajax-pages=200且flow both** 会发很多请求，需显式0或小整数；`--flow`只作用 PC AJAX；`--visitor auto`只对hotflow挑战，PC AJAX另有自身 visitor bootstrap；返回 `ok=0` 的“还没有评论”被归为无异常 no_gain（error null），不是HTTP错误；AJAX顶层 `automatic_retries=0` 但 `ajax_retries_used` 另记真实重试；`--reuse-existing`仅允许覆写新请求，不复用旧结果；`--ajax-max-id-type` choices0/1，实测只验证 mobile hotflow；没有 proxy CLI。
- **正确用法**（`--post`、`--output-dir` 必填；最小只读用 `--pages 1 --limit 3 --legacy-pages 0 --ajax-pages 0`；要 PC 窗口时另给上限）：
  ```powershell
  python -B -X utf8 "$S\adapters\weibo\research_weibo_comments.py" --post 5314042815843178 --output-dir "$OUT\manual_weibo_comments" --pages 1 --limit 3 --legacy-pages 0 --ajax-pages 0 --timeout 15
  ```
- **当前实测**：`LIVE`（先零评论后高互动）。`CLI_HELP 2026-12-27T16:58:41+08:00` exit0（0.893s）、`COMPILE` ok。先用 mid 5307220830195133 同最小参数：`LIVE 2026-12-27T17:15:16+08:00` exit0、`status=no_gain,items=0,total_hint=null`，raw `{"ok":0,"msg":"还没有人评论哦~快来抢沙发！"}`；随后换公开帖5314042815843178，实际命令 `python -B -X utf8 "$S\adapters\weibo\research_weibo_comments.py" --post 5314042815843178 --output-dir "$OUT\35_comments_minimal_direct" --pages 1 --limit 3 --legacy-pages 0 --ajax-pages 0 --timeout 15`，`LIVE 2026-12-27T17:16:37+08:00` exit0（1.273s）：`status=ok,post_id=5314042815843178,comments_returned=12,total_hint=12`（服务端一页返回12条，`--limit 3`只是上限提示但 mobile hotflow该页仍返回12），`anonymous_visitor_used=false`，只有 mobile hotflow请求，raw 45,673B。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_weibo_comments.json`、`_out\35_comments_minimal_direct\`。
- **常见误判**：忽略 `--ajax-pages` 默认值导致深爬；把 `no_gain`/error null 当脚本失败；把 `status ok` 的12条当帖所有评论（hint12本次碰巧相等，仍completefalse）；以为 `--limit 3` 必定3行（hotflow是页级非每行截断? 实测服务端返回12条且去重后全收）；把 --flow 当 hotflow 排序；把匿名visitor cookie name当用户凭据；以为 `--reuse-existing` 节省请求。
- **依赖**：纯标准库 urllib.request/urllib.error/http.cookiejar/re/html/hashlib/json/os/sys/time。
- **建议组合**：单页快速探测用 35；批量更深 PC 窗口用37（更扁平的buildComments路径）；Jina备用36；多批去重40；需会话凭据的更深抓取仅42（用户自有授权）；匿名边界测量44；它的 `ajax_reply_rows/cursor` 被38等复用。

## scripts/adapters/weibo/research_weibo_jina_hotflow.py

- **类型**：adapter / 第三方 Jina Reader 代理的微博 hotflow 备用读取。
- **能做什么**：`--post-id` 必填数字，`--max-id` 默认0，拼 `https://m.weibo.cn/comments/hotflow?id=<mid>&mid=<mid>&max_id=<...>`；调用 `runtime/research_jina_reader.fetch_reader(target, proxy, timeout)`（实际先 `https://r.jinaai.cn/`，传输级失败再 `https://r.jina.ai/`），保存Reader返回的Markdown `reader-hotflow.txt`；解析 `Markdown Content:` 后 JSON 的 `data.data` rows 成 id/root_id/author/body/created/like/reply_count；记录 `login_gate`（signin/手机APP字样）、`parsed.status`、`transport.reader/attempts/failover`，写 `weibo-jina-hotflow-result.json`，有评论 exit0 else2；`complete=false`。
- **不能/边界**：只有一页，不翻页；依赖第三方 Reader 的网络可达/限流，不是官方API保证；`target_reader_url` 字段固定写 `https://r.jina.ai/`，但本次真实 primary `r.jinaai.cn`且 `transport.final_url`/`reader`才实际来源——**输出字段有误导**；`automatic_retries=0`指不自重试同端点，但 fetch_reader 有最多2个官方端点 failover（本次0 failover）；不读cookies/tokens；没有max-id翻页或登录绕过；无API key参数；reader返回非JSON可能得到api_error而非成功。
- **正确用法**（`--post-id`、`--output-dir` 必填；可选 `--max-id`、`--proxy`、`--timeout`）：
  ```powershell
  python -B -X utf8 "$S\adapters\weibo\research_weibo_jina_hotflow.py" --post-id 5314042815843178 --max-id 0 --output-dir "$OUT\manual_jina_hotflow" --timeout 30
  ```
- **当前实测**：`LIVE`（两轮）。`CLI_HELP 2026-12-27T16:58:42+08:00` exit0（0.761s）、`COMPILE` ok。先用零评论mid 5307220830195133：`LIVE 2026-12-27T17:15:16+08:00` exit0（7.646s），`transport=fetched,parsed=api_error,comments=0`（Reader 200、`ok=0`）；换5314042815843178：精确命令同推荐用 `$OUT\36_jina_one_page`，`LIVE 2026-12-27T17:16:38+08:00` exit0（7.903s）：`transport=fetched,http_status=200,reader=https://r.jinaai.cn/,final_url=https://r.jinaai.cn/https://m.weibo.cn/comments/hotflow?...`,bytes=45811,parsed=ok,comments=12,login_gate=false,endpoint_failover_attempts=0`；未走 r.jina.ai。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_weibo_jina_hotflow.json`、`_out\36_jina_one_page\`。
- **常见误判**：看 `target_reader_url` 以为实际走了 `https://r.jina.ai`；把 transport ok 当 parsed ok（需两步）；把 Jina 一页12条当所有评论；以为零评论 `ok0` 同 #35 的 no_gain（这里 api_error exit2）；以为可翻页/绕登录。
- **依赖**：标准库 urllib/html/re/json/hashlib + `scripts/runtime/research_jina_reader.py`（r.jinaai.cn 主、r.jina.ai备；公开Reader服务，无 key 参数，可能限流；第三方可用性）。
- **建议组合**：仅在直接 35 hotflow 受 visitor challenge/网络不可达时用36作一页补充；多页/PC用35+37；对账用40；不要把36当主力深度抓取。

## scripts/adapters/weibo/research_weibo_light.py

- **类型**：adapter / 快速匿名 PC `buildComments` 评论（含离线 `--merge-from`）。
- **能做什么**：匿名通过 passport genvisitor POST/incarnate取内存 cookie（不落盘），对 `weibo.com/ajax/statuses/buildComments` 的 `is_reload`/`id`/`count`/`flow`/`max_id`/`max_id_type` 分页，支持 hot0/time1/both，兼容平或 `data:{data,max_id}` 嵌套envelope；可按 `--max-items` 停、`--empty-retries` 遇空页重试、`--start-cursor/--start-cursor-type` 续跑；`--include-replies` 对 top rcount 根按 hotFlowChild（`cid`）取有限页/根；输出 `weibo-light-result.json`（items/comment字段、flows页日志、next_cursor、reply_expansion、total_hint、stop_reason、complete=false）；`--merge-from` 离线合并多目录的 `weibo-light-result.json`（按id去重，输出 route=merge）。
- **不能/边界**：只返回当前匿名窗口，不等于total_hint；对已存在输出目录**无 consumed guard**，重跑覆盖（--merge-from也覆盖自身输出）；`--max-items` 是页后截断，**可超过N**（本次N=1却返回12条）；`--pause-seconds` 参数存在但源码未使用；`automatic_retries`固定报告3而 `call()`实际最多3次尝试（首次+2重试）；doc最后一条“nested envelope means withheld cursor”与代码不符：代码明确支持nested并从中读 `max_id`（本次成功）；`--merge-from`不验证各项post一致（只setdefault，post_id取第一源或args.post）；无proxy认证；`--pages`1–700,count10–50；需在线网络/普通访问，无凭据。
- **正确用法**（`--output-dir` 必填，`--post` 与 `--merge-from` 至少一个；最小在线例）：
  ```powershell
  python -B -X utf8 "$S\adapters\weibo\research_weibo_light.py" --post 5314042815843178 --output-dir "$OUT\manual_weibo_light" --pages 1 --count 10 --flow 1 --max-items 1 --empty-retries 0 --pause-seconds 0 --timeout 15
  ```
- **当前实测**：`LIVE`。`CLI_HELP 2026-12-27T16:58:43+08:00` exit0（0.774s）、`COMPILE` ok。对零评论5307220830195133同小参数：`LIVE 2026-12-27T17:15:24+08:00` exit2，`status=empty,comments_returned=0,total_hint=0,pages_read=1,stop_reason=empty`（仍mint visitor成功）；对5314042815843178，精确命令用 `$OUT\37_light_one_page_time_order`，`LIVE 2026-12-27T17:16:46+08:00` exit0（1.297s）：`status=ok,post_id=5314042815843178,comments_returned=12,total_hint=12,pages_read=1,stop_reason=MAX_ITEMS,automatic_retries=3,anonymous_visitor_used=true,elapsed_seconds=0.5`；`--max-items 1`仍收12条，且没包含回复。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_weibo_light.json`。
- **常见误判**：把 `comments_returned=12` 以为按 `--max-items 1`只取1；以为支持nested但doc stale说“服务器扣cursor”；相信 `automatic_retries=3`是实际重试次数（=3 attempts）；`--pause-seconds`未实际生效；`--merge-from`不检查同post，且会覆盖既有输出/不具 consumed guard；把 `stop_reason=MAX_ITEMS` 当API窗口耗尽。
- **依赖**：纯标准库 urllib.request/urllib.parse/json/re/time/hashlib。
- **建议组合**：快速匿名 PC 评论首选37（显式小`--pages/--flow`），和35互补；多批/多类型清理用40；Jina备用36；凭据深挖42；不要用37的 `--max-items` 做严格条数预算（按页超调）。

## scripts/adapters/weibo/research_weibo_pc_search.py

- **类型**：adapter / 微博 PC statuses/search 匿名搜索尝试。
- **能做什么**：`--query` 必填，`--sorts` choices default/hot/time（可多个），`--pages`；先用 `research_weibo_comments.ajax_visitor_bootstrap` 在内存建立 site-issued匿名visitor，然后每条排序用 `ajax_fetch` GET `weibo.com/ajax/statuses/search?q=...&page=...`（default不带sort，其他带）；保存每页原始 `weibo-pc-search-{sort}-page-{n}.json`；解析 `statuses` rows 成 id/text/author/author_id/created/source/reposts/comments/likes/url/sort/page，按id合并并保留sources；识别 `ok=-100` 为 `LOGIN_REQUIRED`；记录pages/total_hint/statuses_returned/stop_reason/complete=false；有statuses exit0 else2。
- **不能/边界**：当前匿名PC搜索返回 **login required**（本次实测 `ok=-100, url=login.php`）；匿名visitor不等于登录账号；`--sorts` default/hot/time 是固定 choices；`--pages`只是每sort页上限，失败即停；`--proxy`传入opener但 `ajax_fetch`源码实际用 urllib.urlopen 新连接（见 #35 注释设计），可能不使用 opener cookies/proxy；无登录Cookie；不返回评论树；`automatic_retries` none；不处理redirect follow；`complete=false`。
- **正确用法**（`--query`、`--output-dir` 必填；最小单排序单页）：
  ```powershell
  python -B -X utf8 "$S\adapters\weibo\research_weibo_pc_search.py" --query "人工智能" --output-dir "$OUT\manual_pc_search" --pages 1 --sorts default --timeout 15
  ```
- **当前实测**：`LIVE`（业务被登录挡）。`CLI_HELP 2026-12-27T16:58:44+08:00` exit0（0.65s）、`COMPILE` ok；实际命令用 `$OUT\38_pc_search_one_sort_one_page`，`LIVE 2026-12-27T17:15:25+08:00` exit2（0.998s）：`status=failed,statuses_returned=0,total_hint=null,stop_reason=LOGIN_REQUIRED,visitor_session_used=true,complete=false`；raw页 `{"ok":-100,"url":"https://weibo.com/login.php?url=https%3A%2F%2Fweibo.com%2F"}`。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_weibo_pc_search.json`。
- **常见误判**：以为匿名visitor就能搜所有PC；把 `stop_reason=LOGIN_REQUIRED` 当cookie保存失败（设计就是匿名，无登录）；把 failure exit2 当代码异常；把 raw JSON 当有statuses；以为 `--sorts` 自动切移动端；忽略 `ajax_fetch` 可能绕过opener代理/cookie。
- **依赖**：标准库 urllib.request/parse/hashlib/html/json + 本地 `research_weibo_comments`（`ajax_fetch/ajax_visitor_bootstrap`，无第三方库）。
- **建议组合**：PC搜索当前不可作匿名主路径；先用39热榜拿话题/关键词，再用41移动DOM搜索（需浏览器）或35/37按候选帖ID取评论；需要登录的PC搜索不在匿名范围，不要绕登录。

## scripts/adapters/weibo/research_weibo_public.py

- **类型**：adapter / 公共微博热搜榜快照。
- **能做什么**：`main` 匿名 GET `weibo.com/ajax/side/hotSearch`（带固定浏览器UA/Referer等），保存整JSON `weibo-hot-search-raw.json`；若HTTP200且 `ok==1`，取 `data.realtime` 前 `--limit`（1–100）生成 `items`：rank/word/note/category/hot_value/label/mid/url（`s.weibo.com/weibo?q=...`）/public_flags；输出 `weibo-public-result.json` 和 stdout；`status=ok` 有items/no_gain无items/failed HTTP/结构异常；exit0 for ok/no_gain，2 failed。
- **不能/边界**：只热搜元数据（热词/广告/标记等），不返回帖正文、评论者或评论树；`--action` 目前**唯一选择 `hot-search`**；快照随站点变化，不代表历史；`--reuse-existing`仅跳过目录 consumed 检查，仍重新请求并覆写（不是本地缓存）；异常时按 raw bytes 含 visitor/login 猜 `NEED_LOGIN`，可能误分类；无 Cookie/登录/重试/代理；`complete`字段未设；raw中包含热搜其他字段不属于 items。
- **正确用法**（`--output-dir` 必填；默认 action 即可）：
  ```powershell
  python -B -X utf8 "$S\adapters\weibo\research_weibo_public.py" --output-dir "$OUT\manual_hot_search" --limit 3 --timeout 15
  ```
- **当前实测**：`LIVE`。`CLI_HELP 2026-12-27T16:58:44+08:00` exit0（0.458s）、`COMPILE` ok；实际命令 `python -B -X utf8 "$S\adapters\weibo\research_weibo_public.py" --output-dir "$OUT\39_hot_search_limit3" --limit 3 --timeout 15`，`LIVE 2026-12-27T17:15:26+08:00` exit0（0.725s）：`status=ok,http_status=200,content_type=application/json,items=3`；first：`白小纯 没空` hot_value1529702 label热，url `https://s.weibo.com/weibo?q=...`；raw 26,097B；无登录/付费。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_weibo_public.json`、`_out\39_hot_search_limit3\`。
- **常见误判**：把热词当可读帖子或评论；以为 `--reuse-existing` 可省请求；把 `no_gain` 当错误；把热搜条目里的 rank/word 当稳定历史索引；忽略 `public_flags` 广告标记/排序变化；期待 `--action` 其他值（会 argparse invalid choice）。
- **依赖**：仅标准库 urllib.request/parse/json/hashlib/datetime；可选无外部库。
- **建议组合**：39用于发现当前热词→41浏览器移动搜索找帖子/话题，或人工/其它来源得ID→35/37读评论；不能单独完成深度研究，只能当线索层。

## scripts/adapters/weibo/research_weibo_receipt_union.py

- **类型**：tool / 离线去重合并多个微博评论JSON回执。
- **能做什么**：`--receipts`（一个或多个文件）逐个读原始 bytes并计算 sha256，load JSON；`walk` 遍历每根 `items` 的 `embedded_replies`、`child_comments`、`ajax_reply_comments`；按每个节点的 `id` 去重合并，保留第一次的字段、剥离嵌套子数组、在同id新来源追加 `sources`，同id深层子节点也作为独立节点入集并按id排序；收集每份输入回执的 `sources`（路径/原sha/flow/max_id_type/计数）；写 `weibo-union-result.json`（`status ok/failed`、`post_id`、`unique_nodes`、`roots/replies`、`total_hint`、`comments`、`complete=false`、`credential_values_persisted=false`）；有节点 exit0，否则2；`post_id` 若输入间不同抛 `ValueError("post_id_mismatch")`（未捕获，会 traceback/exit1）。
- **不能/边界**：只离线读 `items`（不是原始评论页或任意Weibo JSON）；不验证输入schema/status/是否 authenticate，只按字段id与post_id；不读 `authorized`/`is authorized`，**不应用于把42授权回执混入匿名集合**；没有原始字节重抓；按id字符串去重可能把不同对象同id视同，统一clone不保留子节点自身嵌套结构；`retrieved_at`每次变化，非完全字节级determinism；输出已存在拒绝；`total_hint`取max而非和。
- **正确用法**（`--receipts` 至少一个、`--output-dir` 必填；输入必须是本次实际已存的结果JSON）：
  ```powershell
  python -B -X utf8 "$S\adapters\weibo\research_weibo_receipt_union.py" --receipts "$OUT\35_comments_minimal_direct\weibo-comments-result.json" "$OUT\37_light_one_page_time_order\weibo-light-result.json" --output-dir "$OUT\manual_weibo_union"
  ```
- **当前实测**：`OFFLINE_TEST`。`CLI_HELP 2026-12-27T16:58:45+08:00` exit0（0.42s）、`COMPILE` ok；实际命令用输出 `$OUT\40_weibo_union_actual`，`2026-12-27T17:19:14+08:00` exit0（0.471s）：`status=ok,post_id=5314042815843178,unique_nodes=12,roots=12,replies=0,total_hint=12,complete=false`；输入为本次 LIVE #35 的 mobile hotflow receipt与 #37 buildComments receipt（同post，各12条同集合），证明去重后仍12。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_weibo_receipt_union.json`、产物 `_out\40_weibo_union_actual\weibo-union-result.json`。
- **常见误判**：把多批 `unique_nodes` 相加当去重结果；输入不同post触发 traceback；把授权回执42与匿名35/37直接混并（丢失授权口径）；以为会补请求或拉取缺失页；把 `total_hint=max` 当实际总；以为输入状态失败/空仍能恢复。
- **依赖**：仅标准库 `argparse/datetime/hashlib/json/pathlib`。
- **建议组合**：在 35/37 多轮、多sort/多type批输出后只用同匿名集合并；正式报告附每个输入路径与原SHA；授权42独立统计；没有原始items（只有Jina raw或旧custom schema）先别直接喂40。

## scripts/adapters/weibo/research_weibo_search.py

- **类型**：adapter / 微博移动网页 DOM 搜索（浏览器重）。
- **能做什么**：解析 `--query` 为 `m.weibo.cn/search?...`，先找 Node，按 `PLAYWRIGHT_NODE_MODULES` 或提取内置 `playwright-node-modules.zip` 到用户缓存；用 `cloak_exe()` 找/解包 CloakBrowser `chrome.exe`；写 `browser-bridge-stdout.json`/`stderr.txt`，以 Playwright 无头一次性任务打开移动搜索，执行 `EXTRACT_JS` 抽 article.weibo-main 的 author/text/url，再依次点击 `实时/热门/视频/图片/用户/话题` 6个 tab 等 `--tab-wait-ms` 并抽取；再拿 topic 链接（containerid=231522）最多 `--max-topics`，在另一个任务里 goto 并每秒等6s抽 `source:topic:i`；按文本前140去重，items最多500；输出 `weibo-search-result.json`（status native_results/no_results、tabs_attempted、sources计数、topic_links、items/items_returned/unique_items/complete=false），有items exit0 else2。
- **不能/边界**：不是HTTP API、依赖不稳定 DOM 类名（可能改版）；**会下载/解压大运行时到用户缓存**，超出审计允许仅写 receipts 的边界，故没有 LIVE；耗时固定：`wait-ms`默认9s + 6×`tab-wait-ms`5s + 每topic6s且 max-topics默认12 → 最少约39s，主题遍历更久；`--timeout`用于任务超时乘因子；无 consumed guard（`out.mkdir(exist_ok=True)`直接覆写 logs/result）；不登录、不复用 profile，但匿名移动页仍可能风控/登录墙分页；`items`截500但unique_items可能是原始更多，截断不等价；不返回评论。产物 `browser-bridge-*`、`weibo-search-result.json`；`--query`/`--output-dir`必填。
- **正确用法**（若运行，`--query`、`--output-dir`必填；最小也能用 `--max-topics 0` 避免第二轮，但仍6个tab）：
  ```powershell
  python -B -X utf8 "$S\adapters\weibo\research_weibo_search.py" --query "人工智能" --output-dir "$OUT\manual_weibo_search" --wait-ms 3000 --tab-wait-ms 1500 --max-topics 0 --timeout 60
  ```
- **当前实测**：`CLI_HELP_ONLY`。`CLI_HELP 2026-12-27T16:58:45+08:00` exit0（0.464s）、`COMPILE 2026-12-27T16:58:45+08:00` ok；精确命令 `python -B -X utf8 "$S\adapters\weibo\research_weibo_search.py" --help`。未 LIVE：会触发 CloakBrowser/Playwright zip 解包到用户缓存（不在允许输出目录）、多tab长等待，避免扩大写范围/耗时；回执：`_adapter-audit/receipts/A_bilibili_weibo/research_weibo_search.json`。
- **常见误判**：以为它是公开HTTP搜索可无浏览器；见 `--timeout 60` 仍以为总时长只60（多个子进程/选项卡×等待可超）；`--max-topics 0`仍走主6tabs任务；以为输出没重复就完整；把旧DOM操作失败当无搜索结果；不检查 `browser-bridge-stderr`/无marker覆写风险。
- **依赖**：标准库 subprocess/os/json/shutil/tempfile/zipfile + Node、Playwright (node_modules)、CloakBrowser浏览器（`assets/...zip` 或缓存）；可能写用户缓存。
- **建议组合**：仅作为无HTTP接口时的浏览器补充；先39热搜拿词，再41移动搜索，结果帖链接若可解析交35/37；若要轻量、无浏览器，优先39+35/37/36；不要用41替代评论抓取或深度清扫。

## scripts/adapters/weibo/research_weibo_session_deep.py

- **类型**：adapter / **需用户自有微博会话**的深评论（authorized completion）。
- **能做什么**：从环境变量 `AWR_SESSION_COOKIE` 取用户授权 Cookie（不写日志）；无cookie时写 `result.json`、`comments.json` 但只输出 `status=need_authorization,error.code=NEED_AUTHORIZATION,ok=false` exit2；有cookie则按 `--post-id`、`--family hotflow|build`、`--anchor/max_id`、`--max-id-type0/1`、`--count`、`--pages`、`--stall-limit`、`--pause-seconds`、`--timeout`，请求移动 hotflow 或 `/comments/buildComments` 带Cookie；扁/嵌套 `data.data` 展开、按id去重，写 `page-NNNN.json` 原文哈希、`result.json`（`authorized=true`、platform=weibo、post_id、anchor、endpoint_family、items/pages/files/coverage/complete条件）、`comments.json`；有items exit0 else2；所有回执标注 authorized。
- **不能/边界**：**当前没有 key 不能取数据**，不得把 `authorized=true` 误读为已认证成功（无key时也固定 true，仅模式标记）；被服务端以 ok=-100/SESSION_REJECTED 拒绝；只支持用户已授权自身会话，不应侵入他人cookie；`complete`在seen≥hint时可能true但hint非总覆盖；仅移动两族；未测试实际鉴权请求（遵守不发凭据）。`--pages`默认200且pause0.3，成本高；无proxy。
- **正确用法**（先由用户通过 `agent-wholly-reach auth set weibo` 提供自有凭据，脚本只读 `AWR_SESSION_COOKIE`；不在此伪造key）：
  ```powershell
  # 仅当用户已明确授权并已在会话环境注入 AWR_SESSION_COOKIE 时
  python -B -X utf8 "$S\adapters\weibo\research_weibo_session_deep.py" --post-id 5314042815843178 --family hotflow --max-id-type 1 --pages 1 --count 20 --timeout 15 --output-dir "$OUT\manual_authorized_weibo"
  ```
- **当前实测**：`NEEDS_CREDENTIAL`（无key探针）。`CLI_HELP 2026-12-27T16:58:46+08:00` exit0（0.407s）、`COMPILE` ok；明确 `env_unset=["AWR_SESSION_COOKIE"]` 后实际命令 `python -B -X utf8 "$S\adapters\weibo\research_weibo_session_deep.py" --post-id 5314042815843178 --pages 1 --output-dir "$OUT\42_no_key_authorization_probe"`，`LIVE/无key 2026-12-27T17:15:27+08:00` exit2（0.498s），stdout `status=need_authorization,error.code=NEED_AUTHORIZATION,ok=false`；无网络请求（items/pages空），写 `result.json` 797B和空 `comments.json`；`result.json`无关键时仍 `"authorized":true`。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_weibo_session_deep.json`。
- **常见误判**：以为 `authorized:true`=已通过认证（看 `status/error/ok`）；把无key exit2当脚本崩溃；把42输出混入匿名 #40 union（会污染匿名覆盖声明）；直接设置/伪造凭据；误以为无key会发出请求；以为空comments.json代表帖子无评论。
- **依赖**：仅标准库 urllib.request/parse/json/hashlib/os/time/datetime；运行需 `AWR_SESSION_COOKIE`（用户授权注入，非硬编码）。
- **建议组合**：仅当用户明确授权自有会话且需要超过匿名边界时运行；先以35/37/44建立匿名baseline，再用42单独统计授权增量（结果保持 authorized/NEEDS_CREDENTIAL标记）；不要用40 merges把它伪装匿名。

## scripts/adapters/weibo/research_weibo_video_media.py

- **类型**：adapter / 微博公开视频下载与全媒体读取（重）。
- **能做什么**：`--url` 提取 status_id（m.weibo.cn detail/status、weibo.com/tv/show/1034:...、weibo.com/id/status、?id= 等）；用 `research_xhs_browser` 的 CloakBrowser/Playwright 任务打开 `https://weibo.com/tv/show/1034:<id>`，页面内 `/ajax/statuses/show?id=<id>` 取公开JSON（保存 `weibo-status-show.json`、桥stdout/stderr JSON）；从 `page_info.media_info.playback_list`/旧键选适合 `--max-video-mb` 的 mp4/视频（选最大不超限），下载到 `video/source.mp4`（最多读limit）；调用本地 `research_media_full_read` 做帧、联系表、音轨/本地ASR，保存 `video/read/media-full-read-result.json`；写 `weibo-video-media-result.json`（帖子文本/作者/计数、媒体元数据、主机与sha、items含frames/transcript hash/visual_review路径、`complete=false`）；正常 exit0（即使无视频item）。
- **不能/边界**：只读公开视频，不读评论（结果 `comments.complete=false` 注释说明 comments不由该脚本读取）；无Cookie/login但启动CloakBrowser、可能解压到用户缓存；会下载大视频并跑ffmpeg/ffprobe/本地whisper，预算/耗时大；`--max-video-mb` 默认120、timeout120、wait/ms/ASR45，重；`--proxy`从HTTP(S)_PROXY环境默认传；**保存到marker的result没有顶层status**，最终stdout硬编码 `status:"ok"` 即便 `choose_video` 返回 None/items空（如 `budget_limited`/`no_public_mp4`），仅stdout不是成功保证；提取status失败时直接return2不写marker；不存完整签名URL（host/hash only）；依赖浏览器/资产；不执行OCR代替看帧。
- **正确用法**（仅当需视频媒体且能接受大流程；`--url`、`--output-dir`必填，新目录；示例小预算）：
  ```powershell
  python -B -X utf8 "$S\adapters\weibo\research_weibo_video_media.py" --url "https://m.weibo.cn/detail/5314042815843178" --output-dir "$OUT\manual_weibo_video" --max-video-mb 5 --frame-count 2 --asr-seconds 5 --wait-ms 1000 --timeout 60
  ```
- **当前实测**：`CLI_HELP_ONLY`。`CLI_HELP 2026-12-27T16:58:46+08:00` exit0（0.639s）、`COMPILE 2026-12-27T16:58:46+08:00` ok；精确帮助命令 `python -B -X utf8 "$S\adapters\weibo\research_weibo_video_media.py" --help`。未 LIVE：会启动需解包的 CloakBrowser、下载视频、写大量媒体、调用 ffmpeg/whisper/本地ASR，超出最小只读且可能写用户缓存；无视频/大文件结果不确定。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_weibo_video_media.json`。
- **常见误判**：以为 `complete=false` 只针对评论，实际还只一视频；看exit0/打印 `status ok` 就以为有视频（看 `items`/`media.selection`/`budget_limited`）；把 `weibo-status-show.json` 当所有微博媒体；以为 `max-video-mb` 约束浏览器/ASR时间；以为此脚本读评论或点赞文本；忽略无marker `status`字段。
- **依赖**：标准库 `subprocess/os/json/hashlib/urllib` + `adapters/xhs/research_xhs_browser.py`（CloakBrowser/Node/Playwright，必要时解包用户缓存）+ `scripts/runtime/research_media_full_read.py`/`research_video_ytdlp.py`（ffmpeg/ffprobe、可选本地 whisper/ASR资产）。
- **建议组合**：要微博帖子文本/评论用35/37（不要用43）；要视觉全媒体且接受重下载时再单独运行43，并只作媒体层证据（`visual_review`需view_image）；与B站媒体20是跨平台类似但不可互用其输出schema；与41的浏览器资产可共用但两次会各自缓存。

## scripts/adapters/weibo/research_weibo_visitor_boundary.py

- **类型**：adapter / 微博匿名 visitor cookie 边界诊断（curl_cffi）。
- **能做什么**：新建 `curl_cffi.requests.Session(impersonate="chrome")`，POST passport `genvisitor`、GET `visitor` 以匿名方式生成站点 visitor cookies（只记录cookie名称，不保存值）；随后以固定请求探测：mobile hotflow page1、hotflow max_id=原始max_id两型0/1、PC buildComments page1、再以page1的 max_id 发page2；保存 `hotflow-p1.json`、`hotflow-p2-type-0/1.json`、`pc-ajax-p1/p2.json`、`weibo-visitor-boundary-result.json`；`status ok/anonymous_visitor_boundary_confirmed` 仅当首hotflow有行、有max_id、所有continuation rows=0；否则status unresolved exit2；`complete=false`。
- **不能/边界**：不是评论抓取器，只是固定7请求边界探针（含passport2+hotflow首/两续+PC首/续）；无登录/用户cookie/浏览器/绕过；**`--output-dir`必须尚不存在**（`mkdir(exist_ok=False)`，先给已存在空目录会 FileExistsError traceback）；不过它先检查marker，但目录已存在但无marker仍炸；没 `--timeout` CLI（HTTP硬编码 timeout=30），`--proxy`默认环境HTTP(S)_PROXY（空字符串也可传入）；当首hotflow响应**没有max_id**时，后续 `session.get(params={"max_id": None})` 会省略参数并重取同一首页（本次两次各12行），而非真正“继续页空”；PC AJAX请求实测返回0行/33B（可能登录限制）；不能据此confirm。
- **正确用法**（`--output-dir` 必填且**全新不存在**，`--post-id`可选默认5352434046339577，示例公开id）：
  ```powershell
  python -B -X utf8 "$S\adapters\weibo\research_weibo_visitor_boundary.py" --post-id 5314042815843178 --output-dir "$OUT\manual_visitor_boundary_new"
  ```
- **当前实测**：`LIVE`（最终正确运行exit2预期unresolved）。`CLI_HELP 2026-12-27T16:58:47+08:00` exit0（2.233s）、`COMPILE` ok。第一次由测试器预创建了输出目录导致 `LIVE 2026-12-27T17:15:28+08:00` exit1（42.204s）`FileExistsError [WinError183] ...44_visitor_boundary_fixed_small`，无文件（仅证明目录要求陷阱）；清空该空目录后以不预创建方式重跑精确命令 `python -B -X utf8 "$S\adapters\weibo\research_weibo_visitor_boundary.py" --post-id 5314042815843178 --output-dir "$OUT\44_visitor_boundary_fixed_small"`，`LIVE 2026-12-27T17:16:48+08:00` exit2（2.964s）：`status=unresolved,anonymous_visitor_boundary_confirmed=false,first_rows=12,first_page.max_id_present=false,total_hint=null`，continuations `[["hotflow",0,12],["hotflow",1,12],["pc_ajax",0,0]]`；保存6个文件（5个raw JSON+result），visitor cookie names `SRF,SRT,SUB,SUBP,SVB` 仅名称。回执：`_adapter-audit/receipts/A_bilibili_weibo/research_weibo_visitor_boundary.json`、`_out\44_visitor_boundary_fixed_small\`。
- **常见误判**：把 `unresolved` 当脚本失败/无评论；把两次 hotflow continuation rows=12 当服务端真重复给新数据（实际 max_id 缺失导致请求同首页）；把 `cookie_names`（含 SUB/SUBP）当用户凭据（它们是本次匿名mint的cookie名，仅记录名）；给已存在空目录/已用输出目录；以为 `--timeout` 可设；把它当批量导出（它不返回items数组，只boundary diagnostics）。
- **依赖**：第三方 `curl_cffi`（`from curl_cffi import requests as creq`）+ 标准库 urllib.parse/json/hashlib/os/re/time。
- **建议组合**：作为匿名边界诊断与后验证据；真正采集用35/37；多批合并40；当边界Unresolved（如缺max_id/PC登录墙）需记录，不能硬称已证实；若需登录深挖只能用户授权42（独立authorized口径）。

## 覆盖统计

- **覆盖：44/44**（清单 44 行逐项对应；`covered N/44 = 44/44`，无未覆盖脚本）。
- 方式分布：`LIVE` 30 个（含预期业务失败/零评论边界的 2/21/22/23/25/27/28/32/35/36/37/38/42/44 等；其失败与空结果如实归因）；`OFFLINE_TEST` 3 个（8、12、40）；`IMPORT_TEST` 1 个（30）；`OFFLINE_GATE_TEST/NEEDS_RUN_STATE` 1 个（34）；`NEEDS_CREDENTIAL` 1 个（42，无 key 不入网）；`CLI_HELP_ONLY` 8 个（1、7、11、16、17、19、20、24、26、41、43 中计数见下）。实际去重：44 均有 `COMPILE ok + --help exit0`；其中 42 的 `--help` 仍正常但业务需凭据；脚本 30 的 `--help` 退出0仅因无CLI入口，不作为CLI可用性证据。
- 未 LIVE 原因归类：浏览器/播放器重资产与固定长等待/可能写用户缓存（1、7、11、16、17、19、20、41、43）；固定20+路由/高请求预算（1、19、24、26）；媒体大文件下载/ASR（20、43）；凭据门禁（42）；仅辅助纯函数（30）；只做离线拼接（8、12、40）；候选受 consent 状态门禁（34，gate 实测）。`--output-dir` 已消费保护适用于多数写结果脚本；8/12/37/40/41等差异已在各节注明。
- 关键源码-文档差异/误判摘要：① `wbi_core` doc 称接受缩短到24位但24 char 实际报 None，返回 params 未净化非hash输入，当前 nav 是32位；② `danmaku_segments` `--bvid`单独会用 `aid`作 `oid`，易错且 `--max-nodes`只截输出不限制120段；③ `all_layers` `--max-nodes`非下载/请求预算并启动浏览器；④ types/22/32 nav请求无适当 UA 当前 JSONDecodeError（实跑traceback）；⑤ `dynamic_pn_boundary`/`dynamic_reply_tree`未签名或 nav 失败、`dynamic_tree_full` `--input`实际按原始 oid 而非解析动态id、`complete=false`与doc“可声称完整”不同；⑥ `wbi_union union_gain_over_primary=-1`因原始行含重复pinned，不等于丢节点；⑦ Weibo `light` `--max-items 1`仍收12、`automatic_retries`固定3、`--pause-seconds`未使用、doc“nested withheld cursor”已过时；⑧ Weibo `jina_hotflow target_reader_url`写r.jina.ai而实际r.jinaai.cn；⑨ Weibo `session_deep authorized=true`无key也为true但 need_authorization；⑩ `visitor_boundary` max_id缺失会重取首页且要求不存在目录；⑪ `video_media` result无status但stdout硬编码ok；⑫ `receipt_union`不校验authorized/status，不能混并授权。
- 全部逐脚本原始证据：`_adapter-audit/receipts/A_bilibili_weibo/*.json`（每个脚本一条）及 `_adapter-audit/receipts/A_bilibili_weibo/_out/`、`_fixtures/`（明确标注 synthetic 的仅离线夹具）。本报告未改动 DRL/AWR 任何脚本或配置。
