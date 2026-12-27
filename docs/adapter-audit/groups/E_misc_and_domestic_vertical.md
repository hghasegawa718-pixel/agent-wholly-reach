# E_misc_and_domestic_vertical：DRL 只读适配器审计（53 个脚本）

审计范围：`C:\Users\hghas\.codex\skills\deep-research-loop\scripts` 下清单 `groups/E_misc_and_domestic_vertical.txt` 的 53 个脚本（amap/baidu/ctrip 国内垂直 10 个 + misc 43 个）；未修改 DRL/AWR 仓库。实测索引：`receipts/E_misc_and_domestic_vertical/_summary.json`（53 条，Asia/Shanghai ISO 8601）。全部条目均通过 `py_compile.compile(..., cfile=runs/<id>/compiled.pyc)`（compile=true，不写入源码目录）。时间均为 `2026-12-27` 实测，方法包括 LIVE（真实最小 CLI 调用）、CLI_HELP（仅 `--help`/`--check-config`）、IMPORT/OFFLINE_TEST（无 CLI 库的导入+合成夹具验证）与 OFFLINE_TEST（默认 plan/dry-run，不触发付费/登录请求）；未登录、未付费、未下载媒体正片、未用历史回执替代实测。

复现准备（下文命令沿用这些变量）：
```powershell
$S='C:\Users\hghas\.codex\skills\deep-research-loop\scripts'
$A='C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit'
$R="$A\receipts\E_misc_and_domestic_vertical"
$env:PYTHONUTF8='1'; $env:PYTHONDONTWRITEBYTECODE='1'
```

注意：命令中的 `$OUT` 在实测时指向 `runs/<id>/out` 等一次性目录；所有写入型脚本（14、39）与 `--send` 选项（17、24、26、35、36、37、53）在本次审计中均未执行真实写入/付费/登录请求。

## scripts/adapters/amap/research_amap_review_gate.py

- **类型**：Adapter / 高德 POI 评论匿名边界取证（浏览器桥）
- **能做什么**：用全新匿名非持久浏览器打开高德地点页，捕获站点自身发出的 /ssr/api/getPoiComment?id=<poi> 响应，按反自动化特征分类并把原始响应投影与 SHA-256 存盘（schema research-amap-review-gate-v1）。
- **不能/边界**：不读 Cookie/token/浏览器配置、不解 x5secdata 或验证码；实际拿到的是平台反爬边界而非评论正文；必须启动 Node + Playwright 无头浏览器。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\amap\research_amap_review_gate.py" --poi-id B000A83C6F --output-dir "$R\runs\01_amap_review_gate\out" --timeout 30
  ```
  CLI 参数：--poi-id（必填）；--output-dir（必填）；--proxy；--timeout [default=90]。
- **当前实测**：`LIVE`；`2026-12-27T17:01:17+08:00`；exit=2，compile=true，elapsed=17.09s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/01_amap_review_gate/receipt.json`。
  - stdout 关键输出：{"schema": "research-amap-review-gate-v1", "status": "failed", "classification": "no_api_response", "receipts": []}
  - artifacts：`out/amap-review-gate-result.json`（相对于 `runs/01_amap_review_gate/`）。
- **常见误判**：把 failed/no_api_response 当作“该 POI 没有评论”或脚本故障；把浏览器捕获误当匿名直连 HTTP 能力；忽略 --timeout 是整体浏览器任务预算。
- **依赖**：标准库 + research_tumblr_notes.bridge_path/node_executable/playwright_modules + assets/browser-bridge/pw.mjs + Node/Playwright/Chromium。
- **建议组合**：与 02 的高德搜索边界取证配对，构成高德匿名可达性证据；评论正文改用 03 百度地图 comments 或 09 携程 comments 等可取端点。

## scripts/adapters/amap/research_amap_search_browser.py

- **类型**：Adapter / 高德 POI 搜索匿名边界取证（浏览器桥）
- **能做什么**：用全新非持久匿名浏览器加载高德搜索页，捕获站点自身 /service/poiInfo 请求，保存脱敏 URL 与响应体并给出类型化边界分类。
- **不能/边界**：不读 Cookie/token/配置、不解题；反自动化响应被记录为边界而不是 POI 列表；需 Node + Playwright 浏览器。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\amap\research_amap_search_browser.py" --query 火锅 --city 110000 --output-dir "$R\runs\02_amap_search_browser\out" --timeout 30
  ```
  CLI 参数：--output-dir（必填）；--query [default='火锅']；--city [default='110000']；--proxy；--timeout [default=90]。
- **当前实测**：`LIVE`；`2026-12-27T17:01:34+08:00`；exit=2，compile=true，elapsed=15.68s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/02_amap_search_browser/receipt.json`。
  - stdout 关键输出：{"schema": "research-amap-search-browser-v1", "status": "failed", "classification": "no_poi_response", "receipts": []}
  - artifacts：`out/amap-search-result.json`（相对于 `runs/02_amap_search_browser/`）。
- **常见误判**：把 anti-automation 当空搜索结果；把 --query/--city 默认值当成任意城市都可用；以为无需浏览器进程。
- **依赖**：标准库 + research_tumblr_notes 浏览器桥 + Node/Playwright/Chromium。
- **建议组合**：与 01 一起作为高德“匿名浏览器可达性”双证据；需要真实 POI 数据时转 04 百度地图 places 或 09 携程。

## scripts/adapters/baidu/research_baidu_map_comments.py

- **类型**：Adapter / 百度地图 POI 评论（choicepage 公开接口）
- **能做什么**：读百度地图网页客户端使用的公开 choicepage tab 评论接口，支持 tab 与 comment_sort 分区、base64 文本解码、逐条原始回执与 SHA-256；当并集等于公开 totalNum 且回执干净时置 complete=true。
- **不能/边界**：隐藏评论与楼中楼回复树不在范围；无 Cookie/登录态；--tabs/--sorts 分区数量决定请求量，totalNum 只是公开 hint。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\baidu\research_baidu_map_comments.py" --uid 9bba9e0b5a0cf4345810935b --tabs 1 --sorts 1 --timeout 15 --output-dir "$R\runs\03_baidu_map_comments\out"
  ```
  CLI 参数：--output-dir（必填）；--uid [public Baidu Map POI uid]；--url [public choicepage URL containing uid]；--proxy；--timeout [default=25]；--tabs [default='1,2,3,4,5']；--sorts [default='1-30'; comment_sort sweep on tab 1; empty string restores the tab sweep]。
- **当前实测**：`LIVE`；`2026-12-27T17:02:44+08:00`；exit=0，compile=true，elapsed=0.74s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/03_baidu_map_comments/receipt.json`。
  - stdout 关键输出：{"schema": "research-baidu-map-comments-v1", "uid": "9bba9e0b5a0cf4345810935b", "comments_read": 5, "comment_count_hint": 5, "complete": true}
  - artifacts：`out/baidu-map-comments-result.json`, `out/raw/tab-1-sort-1.json`（相对于 `runs/03_baidu_map_comments/`）。
- **常见误判**：把 5 条小样本当全量评论；把 --sorts 默认 1-30 当单请求；以为 complete=true 覆盖隐藏评论/回复树；用 --uid 时未确认来自公开地点页。
- **依赖**：标准库 urllib/base64/hashlib/re；无第三方依赖。
- **建议组合**：通常先由 04 百度地图 places 搜索得到 uid/评论样本，再走 03 抓完整 tab 分区；与 09 携程评论可作同类横向对照。

## scripts/adapters/baidu/research_baidu_map_places.py

- **类型**：Adapter / 百度地图 POI 搜索与评分样本
- **能做什么**：读公开地图网页的匿名 POI 搜索 JSON，解析地点详情、评分 hint 与每条 POI 自带的少量 base64 可见评论，落盘原始回执与 SHA-256。
- **不能/边界**：只覆盖默认城市码/分页范围的搜索结果，计数一律 hint、每条结果 complete=false；无登录/Cookie；反爬时返回 PLATFORM_BLOCKED。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\baidu\research_baidu_map_places.py" --query 故宫 --city 北京 --pages 1 --timeout 15 --output-dir "$R\runs\04_baidu_map_places\out"
  ```
  CLI 参数：--query（必填）；--output-dir（必填）；--city [default='131']；--proxy；--pages [default=1]；--timeout [default=30]。
- **当前实测**：`LIVE`；`2026-12-27T17:01:50+08:00`；exit=2，compile=true，elapsed=0.98s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/04_baidu_map_places/receipt.json`。
  - stdout 关键输出：{"schema": "research-baidu-map-places-v1", "status": "failed", "city_code": "131", "places_returned": 0, "comments_returned": 0, "stop_reason": "PLATFORM_BLOCKED"}
  - artifacts：`out/baidu-map-result.json`, `out/search-1.json`（相对于 `runs/04_baidu_map_places/`）。
- **常见误判**：把 --city 默认 131 当全国或自动城市名解析；把 places_returned 或评论样本当全量；把 PLATFORM_BLOCKED 当“无此地点”。
- **依赖**：标准库 urllib/hashlib/base64/re。
- **建议组合**：作为 03 的 POI/uid 发现入口；被平台拦截时与 01/02 高德边界证据或 12/13 边界台账合并说明。

## scripts/adapters/baidu/research_tieba_aiotieba.py

- **类型**：Adapter / 百度贴吧公开搜索与帖子（aiotieba）
- **能做什么**：用 vendored aiotieba 4.8.4 客户端执行 search/threads/post 等动作，拉取贴吧搜索候选、帖子楼层与有限楼中楼窗口，输出带 tool.version、limitations、SHA-256 的 envelope。
- **不能/边界**：搜索结果/主题列表只是候选，打开帖子需单独动作；楼层与楼中楼是有界样本而非完整服务端讨论树；验证页/登录要求保留为访问失败；不读 Cookie。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\baidu\research_tieba_aiotieba.py" --action search --input 原神 --forum 原神 --limit 5 --output-dir "$R\runs\05_tieba_aiotieba\out"
  ```
  CLI 参数：--action（必填）；--output-dir（必填）；--input [default='']；--forum；--page [default=1]；--pages [default=10; For thread action, follow has_more across this many pages]；--limit [default=30]；--comment-limit [default=200; sub-comment window per floor; 200 returns the full visible window in aiotieba 4.8.4 despite its range warning]；--reuse-existing。
- **当前实测**：`LIVE`；`2026-12-27T17:01:51+08:00`；exit=0，compile=true，elapsed=4.82s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/05_tieba_aiotieba/receipt.json`。
  - stdout 关键输出："url": "https://tieba.baidu.com/p/7181204165", "forum_id": null, "forum_name": null, "title": "\u56de\u590d\uff1a\u6211\u7b97\u4e86\u4e00\u4e0b\u539f\u795e\u7ed9\u7684\u798f\u5229\uff0c\u522b\u770b\u5176\u5b9e\u4e00\u4e2a\u7248\u672c\u51fa\u4e24\u4e2a5\u661f\uff0c\u4f46\u662f\u5c0f\u6708", "text": "\u4e0d\u662f\u5427\uff0c\u771f\u6709\u4eba\u89c9\u5f97\u80fd\u5ad6\u4e00\u4e2a\u7248\u672c\u4e24\u4e2a\u4e94\u661f\uff1f", "author": null, "author_id": null, "created_at": "2021-01-05T16:37:52+00:00", "reply_count": null}, {"tid": "7215996982", "url": "https://tieba.baidu.com/p/7215996982", "forum_id": null, "forum_name": null, "title": "120\u62bd\u4e00\u4e2a\u4e03\u4e03\u4e00\u4e2a\u9b48\uff0c\u5…
  - artifacts：`out/tieba-aiotieba-envelope.json`, `out/tieba-aiotieba-result.json`（相对于 `runs/05_tieba_aiotieba/`）。
- **常见误判**：把搜索行当已核验正文；把 comment-limit=200 当无限楼中楼；以为 threads 动作是站内搜索；把 automatic_retries=false 误解为有重试。
- **依赖**：标准库 + aiotieba（由 research_agent_reach_setup.runtime_python 指向 vendored runtime）+ 子进程。
- **建议组合**：与 06 的 visible_tieba 解析器配合处理已保存的正常浏览器可见导出；结果可交 28 媒体强制读取与 46 社会比较审计。

## scripts/adapters/baidu/research_visible_tieba.py

- **类型**：纯解析库 / 用户提供的正常浏览器贴吧可见导出（无 CLI）
- **能做什么**：parse_tieba_visible / parse_tieba_json 解析显式提供的 visible-tieba-thread-v1 等结构，规范化正文、可见回复标签和完整性哈希，输出 visible-social-content-v1。
- **不能/边界**：纯标准库、无任何文件/网络/账号/环境访问；GUI 分组、回复标签与哈希不证明服务端父子关系或浏览器真实性；不判立场、不核验当事人主张。
- **正确用法**（无 CLI，须以 Python 导入调用；从源码导出函数得出）：
  ```powershell
  python -B -X utf8 "$A\receipts\E_misc_and_domestic_vertical\audit_lib_checks.py" visible_tieba "$S" "$R\runs\06_visible_tieba"
  ```
  实际库入口：`parse_tieba_visible(fixture) / parse_tieba_json(...)`；审计用最小合成正向/边界夹具验证导入与解析，不启动 stdio 阻塞循环。
- **当前实测**：`IMPORT/OFFLINE_TEST`；`2026-12-27T17:01:56+08:00`；exit=0，compile=true，elapsed=0.46s；审计方法：无 CLI：py_compile + 导入 + 合成最小可见导出正向解析；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/06_visible_tieba/receipt.json`。
  - stdout 关键输出：{"mode": "visible_tieba", "imported": true, "positive_fixture": "accepted", "schema": "visible-social-content-v1", "platform": "tieba", "comments": 0, "complete": false, "source_kind": "supplied_normal_browser_visible_export"}
  - artifacts：无（相对于 `runs/06_visible_tieba/`）。
- **常见误判**：以为它能自行抓贴吧；把解析成功当“浏览器确实访问过”或“服务端全量”；对空/非法结构误判为无评论。
- **依赖**：仅标准库（datetime/hashlib/json/re/unicodedata/urllib.parse）；无 CLI，需导入调用。
- **建议组合**：与 05 aiotieba 在线取证互补；输出可被 49 visible_social 与 47 social_mcp 复用。

## scripts/adapters/ctrip/research_ctrip_ask.py

- **类型**：Adapter / 携程问答与景点点评（公开 reader 投影）
- **能做什么**：接受 ask 列表/详情或 sight/review URL，经公开 reader 取 markdown 原文，解析 askId、问题、可见回答与点评样本，保存 reader.md 与 SHA-256 回执。
- **不能/边界**：经第三方 reader 的可见投影，不是携程原站 API；样本有界且 complete=false；匿名无 Cookie/登录态；reader 对 JS 页可能只给导航噪声。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\ctrip\research_ctrip_ask.py" --url https://you.ctrip.com/asks/detail?askId=611618 --output-dir "$R\runs\07_ctrip_ask\out" --timeout 15
  ```
  CLI 参数：--url（必填）；--output-dir（必填）；--proxy [Optional explicit http(s) proxy URL]；--timeout [default=60]。
- **当前实测**：`LIVE`；`2026-12-27T17:01:56+08:00`；exit=0，compile=true，elapsed=7.49s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/07_ctrip_ask/receipt.json`。
  - stdout 关键输出：{"schema": "research-ctrip-ask-v1", "mode": "ask", "status": "ok", "bytes": 10532, "complete": false}
  - artifacts：`out/ctrip-ask-result.json`, `out/reader.md`（相对于 `runs/07_ctrip_ask/`）。
- **常见误判**：把 reader markdown 长度当正文有效长度；把回答/点评样本当全量；以为该脚本会启动浏览器（浏览器路线是 08）。
- **依赖**：标准库 urllib + research_jina_reader（READER/build_opener/fetch_reader）。
- **建议组合**：同一 ask URL 若 reader 返回校验壳，改用 08 浏览器投影；景点评论主取 09；游记用 10。

## scripts/adapters/ctrip/research_ctrip_ask_browser.py

- **类型**：Adapter / 携程问答页匿名真实浏览器投影
- **能做什么**：用全新非持久浏览器上下文正常渲染携程问答页，仅投影渲染后 DOM 中的标题/回答，保存 rendered-page.json、网络响应体与哈希回执。
- **不能/边界**：只投影 DOM 可见内容，不读 Cookie/token/配置/登录态，不做人工验证码；计数是 hint，complete=false；需 Node + Playwright。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\ctrip\research_ctrip_ask_browser.py" --url https://you.ctrip.com/asks/detail?askId=611618 --output-dir "$R\runs\08_ctrip_ask_browser\out" --timeout 30
  ```
  CLI 参数：--url（必填）；--output-dir（必填）；--proxy；--timeout [default=60]。
- **当前实测**：`LIVE`；`2026-12-27T17:02:04+08:00`；exit=0，compile=true，elapsed=14.61s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/08_ctrip_ask_browser/receipt.json`。
  - stdout 关键输出：{"schema": "research-ctrip-ask-browser-v1", "status": "ok", "title": "三大一小(3岁)四日三晚自由行，向新加坡人在中国请教线路，谢谢！", "answer_count_hint": 11, "answers_read": 11, "complete": false}
  - artifacts：`out/ctrip-ask-browser-result.json`, `out/network-2.body`, `out/network-5.body`, `out/rendered-page.json`（相对于 `runs/08_ctrip_ask_browser/`）。
- **常见误判**：把 answer_count_hint 当已读全量；把网络体当官方 API 授权数据；以为无需浏览器（轻量路线是 07）。
- **依赖**：标准库 + research_tumblr_notes 浏览器桥 + assets/browser-bridge/pw.mjs + Node/Playwright/Chromium。
- **建议组合**：07 reader 被校验壳挡住时的替代；09/10 负责评论与游记，本脚本专注问答 DOM。

## scripts/adapters/ctrip/research_ctrip_comments.py

- **类型**：Adapter / 携程公开评论 SOA2 API（匿名分区并集）
- **能做什么**：匿名调用 getCommentCollapseList，auth 头留空；按 sourceType/star/tag/sort:collapse 分区翻页并按 comment id 去重合并，可选用内置公开 GitHub 快照补齐缺失窗口；并集达到 totalCount hint 时 complete=true。
- **不能/边界**：站点级总量、隐藏评论与登录可见回复树不在范围；分区数×页数决定请求量；默认会合并 126481 的内置公开存档，使用 --no-public-archive 可关闭。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\ctrip\research_ctrip_comments.py" --resource-id 126481 --resource-type 11 --pages 1 --page-size 10 --no-public-archive --timeout 15 --output-dir "$R\runs\09_ctrip_comments\out"
  ```
  CLI 参数：--output-dir（必填）；--resource-id；--resource-type [default=11]；--poi-id；--sort-type [default=6]；--star-types [default='0'; Comma-separated star filters; each partition is paginated and unioned]；--source-types [default='1'; Comma-separated public source filters; each partition is paginated and unioned]；--tag-ids [default='0'; Comma-separated comment tag filters; each partition is paginated and unioned]；--collapse-type [default=1]；--configs [Comma-separated sort:collapse windows; overrides --sort-type/--collapse-type]；--page-size [default=50]；--pages [default=60]；--pace [default=0.05]；--repeat-stop [default=0; Consecutive repeated pages before stopping; 0 disables this early stop]；--timeout [default=25]；--proxy；--public-archive [Public comment snapshot JSON to merge; defaults to the bundled 126481 archive]；--no-public-archive [Disable the bundled public archive snapshot]。
- **当前实测**：`LIVE`；`2026-12-27T17:02:19+08:00`；exit=0，compile=true，elapsed=1.55s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/09_ctrip_comments/receipt.json`。
  - stdout 关键输出：{"schema": "research-ctrip-comments-v1", "unique_comments": 10, "pages_fetched": 1, "stop_reason": "page_budget", "complete": false}
  - artifacts：`out/ctrip-comments-result.json`（相对于 `runs/09_ctrip_comments/`）。
- **常见误判**：把默认合并的公开快照当本次实时抓取；把 unique_comments=10 或 page_budget 当全量；以为 --public-archive 需要另外下载；忽略 auth 留空意味着权限边界。
- **依赖**：标准库 urllib/json/datetime/hashlib + 内置公开评论快照 JSON。
- **建议组合**：与 07/08 问答、10 游记组合覆盖携程；合并外部快照时必须保留来源区分与 SHA-256。

## scripts/adapters/ctrip/research_ctrip_travel.py

- **类型**：Adapter / 携程游记（公开 reader 投影）
- **能做什么**：经公开 reader 读取携程游记列表或详情页 markdown，列表页提取 detail URL、详情页输出可读正文，保存 reader.md 与哈希回执。
- **不能/边界**：直连常被校验壳挡住，因此依赖第三方 reader；只有有界样本，complete=false；无 Cookie/登录态。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\ctrip\research_ctrip_travel.py" --url https://you.ctrip.com/travels/beijing1/ --output-dir "$R\runs\10_ctrip_travel\out" --timeout 15
  ```
  CLI 参数：--url [Public Ctrip travel list or detail URL]（必填）；--output-dir（必填）；--proxy [Optional explicit http(s) proxy URL]；--timeout [default=60]。
- **当前实测**：`LIVE`；`2026-12-27T17:02:20+08:00`；exit=0，compile=true，elapsed=6.75s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/10_ctrip_travel/receipt.json`。
  - stdout 关键输出：{"schema": "research-ctrip-travel-v1", "status": "ok", "bytes": 13783, "sha256": "7af20bbfc70a6e52e56cc54e2c454ac7bd57f1db92c01a42eae959a95e4d68df", "detail_url_count": 10, "complete": false}
  - artifacts：`out/ctrip-travel-result.json`, `out/reader.md`（相对于 `runs/10_ctrip_travel/`）。
- **常见误判**：把 reader.md 当携程官方原页；把 detail_url_count 当全站游记量；把列表页当正文页。
- **依赖**：标准库 urllib + research_jina_reader.fetch_reader。
- **建议组合**：与 07/08/09 组成携程四件套；若 reader 失败可考虑 08 的浏览器路线（需针对 URL 调整）。

## scripts/adapters/misc/egress_manager.py

- **类型**：运维工具 / AWR/DRL 出口自愈与代理包装器
- **能做什么**：refresh 寻找对 GDELT 返回 200（非 429）的干净代理并写入 AWR 代理池和缓存；status 复核当前缓存出口；wrap CMD 以已验证出口设置 HTTP(S)_PROXY 执行任意命令，失败时刷新并回退无代理。
- **不能/边界**：验证针对 GDELT 特定响应（len>500 且非 429），不等同于全站可用；免费代理会失效；使用外部代理池/缓存文件，不处理凭据。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\egress_manager.py" status
  ```
  CLI 位置子命令：`refresh` / `status` / `wrap CMD ...`（`cmd` 为 nargs=+）；可选 `--proxy`（默认空）。
- **当前实测**：`LIVE`；`2026-12-27T17:02:49+08:00`；exit=2，compile=true，elapsed=0.52s；审计方法：CLI 只读 status；隔离缓存到审计目录，未 refresh/wrap；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/11_egress_manager/receipt.json`。
  - stdout 关键输出：{"ok": false, "error": "NO_CACHE"}
  - artifacts：无（相对于 `runs/11_egress_manager/`）。
- **常见误判**：把 status 的 NO_CACHE 当代理池损坏；以为 refresh 是登录/绕过验证码；以为 wrap 保证目标站返回 200。
- **依赖**：标准库 urllib/concurrent.futures + agent_wholly_reach.proxy（AWR_PROXY_FILE 可隔离缓存）。
- **建议组合**：在 12/13/16/40/41/50 等依赖出口稳定性的 LIVE 脚本前做 status/refresh/wrap；审计时用 AWR_PROXY_FILE 隔离缓存。

## scripts/adapters/misc/research_anonymous_boundary.py

- **类型**：Adapter / 匿名公开源边界回执
- **能做什么**：对 --target 指定的受限公开源执行一次普通未认证请求，保存有界响应投影和类型化分类（如 private_or_removed_endpoint），带 SHA-256 回执。
- **不能/边界**：不读/存 Cookie、token、登录态或浏览器配置，不解题；所有结果 complete=false；只记录边界，不产出受限内容。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_anonymous_boundary.py" --target zhihu_circle --timeout 15 --output-dir "$R\runs\12_anonymous_boundary\out"
  ```
  CLI 参数：--target（必填）；--output-dir（必填）；--proxy；--timeout [default=30]。
- **当前实测**：`LIVE`；`2026-12-27T17:02:49+08:00`；exit=0，compile=true，elapsed=0.61s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/12_anonymous_boundary/receipt.json`。
  - stdout 关键输出：{"schema": "research-anonymous-boundary-v1", "target": "zhihu_circle", "http_status": 404, "expected_class": "private_or_removed_endpoint", "error": "HTTPError"}
  - artifacts：`out/boundary-result.json`, `out/response.txt`（相对于 `runs/12_anonymous_boundary/`）。
- **常见误判**：把 404/HTTPError 当脚本崩溃或“确认内容不存在”；把边界分类当已绕过登录；以为可批量枚举目标。
- **依赖**：标准库 urllib/re/hashlib/json。
- **建议组合**：与 13 的一次性边界刷新台账合并形成匿名边界证据；配合 31 平台可达性矩阵区分“本机不可达”与“平台墙”。

## scripts/adapters/misc/research_anonymous_boundary_refresh_1213.py

- **类型**：Adapter / 1213 轮匿名接口边界一次性复核
- **能做什么**：检查视频号解析器的公开 API 目录/文档页是否存在匿名评论端点，并复核淘宝/京东旧评论端点的当前匿名状态；保留原始字节、SHA-256 与 all_expected 校验。
- **不能/边界**：固定六个键的一次性快照，不读登录态、不解题、不轮换身份、不重试；全部 complete=false。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_anonymous_boundary_refresh_1213.py" --timeout 8 --output-dir "$R\runs\13_anonymous_boundary_refresh\out"
  ```
  CLI 参数：--output-dir（必填）；--proxy；--timeout [default=30]。
- **当前实测**：`LIVE`；`2026-12-27T17:02:50+08:00`；exit=0，compile=true，elapsed=3.89s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/13_anonymous_boundary_refresh/receipt.json`。
  - stdout 关键输出：{ "schema": "research-anonymous-boundary-refresh-1213-v1", "all_expected": true, "rows": [ { "key": "bugpk_api_directory", "classification": "NO_COMMENT_ENDPOINT", "http_status": 200 }, { "key": "bugpk_wxsph_doc", "classification": "VIDEO_PARSER_ONLY", "http_status": 200 }, { "key": "taobao_feed_legacy", "classification": "ANTI_AUTOMATION_SHELL", "http_status": 200 }, { "key": "taobao_detail_legacy", "classification": "ANTI_AUTOMATION_SHELL", "http_status": 200 }, { "key": "jd_comment_classic", "classification": "HTTP_444_MARKER", "http_status": 444 }, { "key": "jd_comment_mobile", "classification": "HTTP_200_MARKER", "http_status": 200 } ], "complete": false }
  - artifacts：`out/anonymous-boundary-refresh-1213-result.json`, `out/bugpk_api_directory.bin`, `out/bugpk_wxsph_doc.bin`, `out/jd_comment_classic.bin`, `out/jd_comment_mobile.bin`, `out/taobao_detail_legacy.bin`, `out/taobao_feed_legacy.bin`（相对于 `runs/13_anonymous_boundary_refresh/`）。
- **常见误判**：把 all_expected=true 当“存在可用评论接口”；把 HTTP 200 当数据可用（多数是反自动化壳或标记页）；当作通用实时监控器。
- **依赖**：标准库 urllib/hashlib/datetime/json；无第三方依赖。
- **建议组合**：与 12 单目标边界回执、45 360 搜索电商兜底共同构成国内匿名边界台账。

## scripts/adapters/misc/research_cooperative_ledger.py

- **类型**：写门禁 / 任务侧规范化账本写入闸门
- **能做什么**：调用冻结 Skill 已有的 checker/writer 执行规范化写入，不接受研究或模型执行；需要 --workspace/--frozen/--manifest/--state/--proposal/--expected-sha256 六个必填参数。
- **不能/边界**：只是任务侧自愿调用的闸门，不能拦截绕过该脚本的调用方；无内置网络或语义审查。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_cooperative_ledger.py" --help
  ```
- **当前实测**：`CLI_HELP`；`2026-12-27T17:02:54+08:00`；exit=0，compile=true，elapsed=0.33s；审计方法：写门禁：仅 --help + 语法编译；未提交任何状态；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/14_cooperative_ledger/receipt.json`。
  - stdout 关键输出：usage: research_cooperative_ledger.py [-h] --workspace WORKSPACE --frozen FROZEN --manifest MANIFEST --state STATE --proposal PROPOSAL --expected-sha256 EXPECTED_SHA256 Task-side canonical write gate using the frozen Skill's existing checker/writer. No research or model execution. This does not intercept callers bypassing the gate. options: -h, --help show this help message and exit --workspace WORKSPACE --frozen FROZEN --manifest MANIFEST --state STATE --proposal PROPOSAL --expected-sha256 EXPECTED_SHA256
  - artifacts：无（相对于 `runs/14_cooperative_ledger/`）。
- **常见误判**：把通过闸门当作内容正确性或完整研究审批；以为它能强制所有写入路径；不传 --expected-sha256 直接执行。
- **依赖**：标准库 argparse/hashlib/importlib.util/json/subprocess + 冻结 Skill 的 checker/writer。
- **建议组合**：与 15 交付覆盖核对、39 恢复包、52 写作包冻结组成研究证据链；写操作需谨慎，本审计仅 --help。

## scripts/adapters/misc/research_delivery_coverage.py

- **类型**：机械核对 / 显式声明式主张覆盖检查
- **能做什么**：按 ledger/manuscript/dispositions 三份文件的显式声明逐条核对 claim_id 与原文摘录位置，可选 --references-only / --assemble-references / --require-reference-use / --min-used-urls。
- **不能/边界**：只做机械覆盖核对，明确不代表语义支持、充分覆盖、来源真实、账本完整或研究批准；dispositions 未提供时不执行摘录级声明核对，只做引用清点/组装等显式选项。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_delivery_coverage.py" --ledger "$R\fixtures\delivery-ledger.json" --manuscript "$R\fixtures\delivery-manuscript.md" --dispositions "$R\fixtures\delivery-dispositions.json"
  ```
  CLI 参数：--ledger（必填）；--manuscript（必填）；--dispositions；--references-only [Inventory S-ID body citations against the bibliography]；--assemble-references [Preserve a body-only original and append cited ledger references in a separate file]；--require-reference-use [Treat listed-only IDs and parse warnings as errors]；--min-used-urls [Optional task-specific minimum; uses body-cited unique HTTP URLs]。
- **当前实测**：`LIVE`；`2026-12-27T17:02:54+08:00`；exit=0，compile=true，elapsed=0.4s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/15_delivery_coverage/receipt.json`。
  - stdout 关键输出：{ "schema": "explicit-delivery-coverage-v1", "mechanical_pass": true, "errors": [], "claims": [ { "claim_id": "C1", "status": "included" } ], "ledger_sha256": "0ca06082d93c9c293d37b2c918bb8d408bf4ec70b3fd902edf11b1bab964c0d2", "manuscript_sha256": "6423d05819dbcc9ab6a377349b5550c82cf6431571733c573f2ff27e8d5a1bcc", "scope": "All registered claim IDs accounted for by explicit declarations, with literal excerpt placement or reasons. Not semantic support, sufficient coverage, source truth, completeness of the ledger, or research approval." }
  - artifacts：无（相对于 `runs/15_delivery_coverage/`）。
- **常见误判**：把 mechanical_pass=true 当“论文结论已证实”；把 included 当语义支持；忽略 SHA-256 绑定会导致输入错配。
- **依赖**：标准库 urllib.parse/re/json/hashlib + research_ledger（REFERENCE_TITLES/REFERENCE_SUFFIX/citation_group/without_fenced_code）。
- **建议组合**：与 14 写入门、39 恢复包、46 社会比较审计、52 写作包构成“不作语义背书”的机械校验族。

## scripts/adapters/misc/research_domain_recon.py

- **类型**：OSINT / 免 API Key 域名侦察
- **能做什么**：并发查询 crt.sh、hackertarget、certspotter、dns.google(DoH) 等公开服务，汇总子域、host/IP 对与 MX 记录，支持 --check 与 --budget 总预算。
- **不能/边界**：依赖第三方公开服务，可能有速率限制或连接失败（如 alienvault OTX 实测不可用）；结果是公开暴露面快照，不等于权威 DNS 全量；不含端口扫描或漏洞利用。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_domain_recon.py" --domain example.com --sources hackertarget,doh --timeout 8 --budget 20 --output-dir "$R\runs\16_domain_recon\out"
  ```
  CLI 参数：--domain（必填）；--output-dir（必填）；--sources [default='crtsh,hackertarget,certspotter,doh']；--timeout [default=40]；--budget [default=180]；--check。
- **当前实测**：`LIVE`；`2026-12-27T17:02:54+08:00`；exit=0，compile=true，elapsed=2.29s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/16_domain_recon/receipt.json`。
  - stdout 关键输出：{"schema": "research-domain-recon-v1", "status": "ok", "stop_reason": "OK", "subdomains": 2, "host_ip_pairs": 2, "mail_records": 1, "elapsed_seconds": 1.8}
  - artifacts：`out/domain-recon-result.json`（相对于 `runs/16_domain_recon/`）。
- **常见误判**：把 crt.sh 证书历史当当前在线子域；把 --sources 默认全集当必然全成功；把 --check 当完整侦察。
- **依赖**：标准库 urllib/concurrent.futures/shutil/json；无第三方依赖，不引入 GPL 的 theHarvester。
- **建议组合**：与 11 egress_manager 配合稳定出口；与 41 学术检索、50 Wayback 一起构成外部域名/历史证据。

## scripts/adapters/misc/research_external_writer.py

- **类型**：写入器 / 冻结 UTF-8 提示词与单次外部模型请求（默认 dry-run）
- **能做什么**：冻结完整 UTF-8 prompt、provider/model/output budget 与随机 nonce，先 fsync attempt.json 再（仅 --send）发一次官方端点请求；只保存公开文本，不存推理、原始 HTTP 体或凭据。支持 gemini/openrouter/groq 三组精确模型与环境变量。
- **不能/边界**：默认不联网；--send 才读所选 API key 并可能产生计费；一个 output-dir 只代表一次尝试，超时不回放，换目录即新尝试；不保证免费额度或可见长度；隐藏推理不等于关闭推理预算。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_external_writer.py" --prompt "$R\fixtures\prompt.txt" --output-dir "$R\runs\17_external_writer\out" --provider openrouter --model baidu/ernie-5.5-flash-preview:free --max-output-tokens 128 --timeout 30
  ```
  CLI 参数：--prompt（必填）；--output-dir（必填）；--provider（必填）；--model（必填）；--max-output-tokens（必填）；--timeout [default=900.0]；--prompt-sha256；--attempt-nonce；--send。
- **当前实测**：`OFFLINE_TEST`；`2026-12-27T17:02:57+08:00`；exit=0，compile=true，elapsed=0.48s；审计方法：CLI dry-run 计划；未传 --send；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/17_external_writer/receipt.json`。
  - stdout 关键输出：{"attempt_nonce": "e45a05ea7c174d0b9228c85b5bd53a5d", "prompt_sha256": "2c915c90bf3d4256a1ab6aafd67872ab5a62578cfa07909af667fe59dc4231fa", "provider": "openrouter", "request_sha256": "79262092fdd2c5d5371797671fcdf9612cdfcd9b00f99efa3f9a283cc4d34033", "status": "dry_run"}
  - artifacts：`out/plan.json`, `out/prompt.utf8.txt`, `out/request.json`（相对于 `runs/17_external_writer/`）。
- **常见误判**：把 dry_run 的 plan.json 当已生成正文；把 --max-output-tokens 当输出字数保证；重跑同一目录以为幂等；忽略 reasoning 也会消耗 max_tokens。
- **依赖**：仅标准库 urllib/ssl/hashlib/uuid/contextlib；无 SDK/浏览器。
- **建议组合**：与 52 writing_packet 冻结输入、18 配置检查器配套；37/35/24 是其他模型/渠道的同类单次写入器。

## scripts/adapters/misc/research_external_writer_configured.py

- **类型**：配置检查 / 本地凭据可用性启动器
- **能做什么**：包装 17 的写入器 CLI，仅从进程环境或（Windows 环境下）HKCU\Environment 精确读取所选 provider 的单个变量，直接传给 writer.run；--provider X --check-config 只检查本地可用性与语法，不发请求、不建文件。
- **不能/边界**：进程环境条目优先（含空/无效值）；不枚举或展开其他环境变量；凭据不出现在 CLI 参数、配置文件或环境修改中；真正发送仍需 --send。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_external_writer_configured.py" --provider openrouter --check-config
  ```
  CLI 参数：--provider（必填）；--prompt；--output-dir；--model；--max-output-tokens；--timeout [default=900.0]；--prompt-sha256；--attempt-nonce；--send；--check-config。
- **当前实测**：`CLI_HELP`；`2026-12-27T17:02:57+08:00`；exit=0，compile=true，elapsed=0.61s；审计方法：CLI --check-config；仅检查所选凭据可用性，不发请求；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/18_external_writer_configured/receipt.json`。
  - stdout 关键输出：{"provider": "openrouter", "status": "configuration_available"}
  - artifacts：无（相对于 `runs/18_external_writer_configured/`）。
- **常见误判**：把 configuration_available 当模型可用/额度充足；以为 --check-config 会验证远端账号；以为它会自动选择 provider。
- **依赖**：标准库 os/json/winreg + research_external_writer。
- **建议组合**：17 的凭据前置检查；与 24/35/36/37 的 --send 门禁共同遵守“默认不付费/不登录”边界。

## scripts/adapters/misc/research_feedgrab.py

- **类型**：Adapter / feedgrab CLI 外部读取与回执归一化
- **能做什么**：调用外部 feedgrab CLI 读取任意 URL 并把其 Markdown 解析回本 bundle 的行格式，覆盖 HackerNews/Medium/Discourse/飞书等自有路由缺失站点，X 单帖可得七项互动指标。
- **不能/边界**：依赖单独安装的 feedgrab 可执行文件（不在 bundle 内）；XHS 单帖实测回退 Jina 并带导航噪声，故未加入小红书链路；--min-chars 默认 80 过滤 Jina 噪声。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_feedgrab.py" --url https://example.com/ --output-dir "$R\runs\19_feedgrab\out" --timeout 15
  ```
  CLI 参数：--url（必填）；--output-dir（必填）；--proxy [default='']；--timeout [default=180]；--min-chars [default=80; reject bodies shorter than this (Jina noise guard)]。
- **当前实测**：`LIVE`；`2026-12-27T17:02:58+08:00`；exit=2，compile=true，elapsed=0.36s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/19_feedgrab/receipt.json`。
  - stdout 关键输出：{"schema": "research-feedgrab-v1", "status": "failed", "error": "feedgrab_not_installed"}
  - artifacts：无（相对于 `runs/19_feedgrab/`）。
- **常见误判**：把 feedgrab_not_installed 当目标站不可达；把 XHS 回退结果当有效正文；以为它自带订阅源聚合。
- **依赖**：标准库 subprocess/shutil/re/json + 外部 feedgrab CLI。
- **建议组合**：作为 22 通用文章与 40 RSSHub 之外的第三方读取补充；仅在目标站自有适配器缺失时启用。

## scripts/adapters/misc/research_firecrawl.py

- **类型**：Adapter / 自托管 Firecrawl 第四层 REST 抓取（可选）
- **能做什么**：通过 /v2/scrape REST 调用自托管 Firecrawl（5 容器栈），--health 可检测端点；支持 --wait 毫秒等待 JS。实测静态页文本量高，但 JS 页弱于 Crawl4AI。
- **不能/边界**：需要外部自托管服务（FIRECRAWL_URL 环境变量/opt-in），不是默认三层链路的一部分；AGPL-3.0 服务进程与本进程隔离，不导入其源码；/v1 端点不可用。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_firecrawl.py" --health --base http://127.0.0.1:3002
  ```
  CLI 参数：--health [check self-hosted Firecrawl endpoint reachability]；--url [page URL to scrape]；--output-dir；--base；--wait [default=0; waitFor in ms (for JS pages)]；--timeout [default=180]。
- **当前实测**：`LIVE`；`2026-12-27T17:02:58+08:00`；exit=0，compile=true，elapsed=0.8s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/20_firecrawl/receipt.json`。
  - stdout 关键输出：{ "ok": true, "base": "http://127.0.0.1:3002", "runtime": "firecrawl-selfhosted-http", "requires_service": true, "crawler_mode": "REST /v2/scrape", "http_status": 200 }
  - artifacts：无（相对于 `runs/20_firecrawl/`）。
- **常见误判**：把 --health 200 当任何 URL 都能抓；把 Firecrawl 当 HTTP 200 即优于默认三层；忘记 /v2/* 与 --wait 差别。
- **依赖**：标准库 urllib/json/os；外部自托管 Firecrawl 服务（API+postgres+rabbitmq+valkey）。
- **建议组合**：作为 22 可选的第 4 层（FIRECRAWL_URL opt-in）与 29 nodriver 的可选替代；默认链路仍是 trafilatura→Jina→Crawl4AI。

## scripts/adapters/misc/research_gallery_dl.py

- **类型**：Adapter / gallery-dl 多站点公开图集元数据（子进程隔离）
- **能做什么**：以独立子进程调用 vendored gallery-dl 读取 100+ 站点的公开图集/帖子元数据（不下载媒体），支持 --preset/--query/--list-presets/--max/--download/--cookies-from-browser。
- **不能/边界**：GPL-2.0 程序仅子进程隔离；默认匿名且只读元数据，--download 与 --cookies-from-browser 都是显式 opt-in；外部站点超时/反爬常见，--max 仅限制条目数。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_gallery_dl.py" --url https://www.deviantart.com/nasa/gallery --max 1 --timeout 20 --output-dir "$R\runs\21_gallery_dl\out"
  ```
  CLI 参数：--output-dir（必填）；--url [default=''; full gallery URL (or use --preset + --query)]；--preset [default=''; public-site search preset; combined with --query]；--query [default=''; search term / user / tag for --preset]；--list-presets [print preset->URL template map and exit]；--max [default=50]；--timeout [default=60]；--proxy [default='']；--cookies-from-browser [default=''; opt-in authorized session; empty = anonymous]；--download [EXPLICIT opt-in to media download (default: metadata only)]；--debug [include subprocess rc/stderr in error]。
- **当前实测**：`LIVE`；`2026-12-27T17:02:59+08:00`；exit=2，compile=true，elapsed=20.78s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/21_gallery_dl/receipt.json`。
  - stdout 关键输出：{"status": "error", "ok": false, "schema": "awr-gallery-dl-v1", "result_count": 0, "item_kind": "media_meta", "complete": false, "retrieved_at": "2026-12-27T09:03:20.182088+00:00", "platform": "www.deviantart.com", "login_free": true, "download_requested": false, "stop_reason": null, "items": [], "error": {"code": "TIMEOUT", "hint": "gallery-dl subprocess failed; check URL and network"}, "result_sha256": "2c2322a080bf267c3bba09647fb76c8e99ea63d9e11e53012ea48bb0e96680f5"}
  - artifacts：`out/gallery-dl-raw.txt`, `out/gallery-dl-result.json`（相对于 `runs/21_gallery_dl/`）。
- **常见误判**：把 metadata only 当已下载图片；把 TIMEOUT/空 items 当画廊不存在；误用 --download 触发媒体下载或 --cookies-from-browser 读取登录态。
- **依赖**：标准库 subprocess/os/shutil + vendored gallery-dl 可执行文件。
- **建议组合**：与 28 媒体强制读取、21 的 --download 选项配合；审计默认只跑元数据，不下载媒体。

## scripts/adapters/misc/research_generic_article.py

- **类型**：Adapter / 通用网页正文抽取（trafilatura + 多层回退）
- **能做什么**：任意 URL 经 trafilatura 提取干净正文，按需回退 Jina / Crawl4AI / nodriver（第 6 层需 AWR_NODRIVER=1）；支持 --min-chars、--jina-min、--no-js、--favor-recall、--proxy。
- **不能/边界**：设计上只作最后手段，不替代平台专用路由（实测微信文章日期会错 5 个月、HN 只抓到导航）；--min-chars 低于阈值视作 JS 壳；回退链可能启动浏览器。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_generic_article.py" --url https://example.com/ --output-dir "$R\runs\22_generic_article\out" --min-chars 50 --no-js --timeout 12
  ```
  CLI 参数：--url（必填）；--output-dir（必填）；--proxy [default='']；--timeout [default=40]；--min-chars [default=200; below this the page is probably JS-rendered or a shell]；--jina-min [default=0; minimum chars for the Jina tier to count as success (default: 2x --min-chars, because Jina does not run JS and can return pure chrome)]；--no-js [skip the browser fallback for pages that need JavaScript]；--favor-recall [keep more text (precision is the default)]。
- **当前实测**：`LIVE`；`2026-12-27T17:03:20+08:00`；exit=0，compile=true，elapsed=4.5s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/22_generic_article/receipt.json`。
  - stdout 关键输出：{"schema": "research-generic-article-v1", "status": "ok", "stop_reason": "OK", "http_status": 200, "rows_returned": 1, "elapsed_seconds": 2.3, "note": ""}
  - artifacts：`out/generic-article-result.json`（相对于 `runs/22_generic_article/`）。
- **常见误判**：把通用抽取结果当平台专用路由等价物；把抽取日期当可靠元数据；以为 --no-js 完全禁止所有子进程。
- **依赖**：标准库 + trafilatura + crawl4ai + curl_cffi + research_extract + research_nodriver（可选）。
- **建议组合**：与 34 轻量文本、20 Firecrawl、29 nodriver 构成通用网页层级；平台类优先用对应 adapters/*。

## scripts/adapters/misc/research_gravatar.py

- **类型**：OSINT / 邮箱 -> Gravatar 公开资料（仅 MD5）
- **能做什么**：把邮箱本地 MD5 后查 Gravatar 公开资料，只向服务发送哈希而不泄露明文地址；--check 仅确认外部程序可用性；实测 torvalds 可得 displayName/preferredUsername。
- **不能/边界**：只覆盖 Gravatar 注册用户；无资料返回 404；不查询 emailrep.io（429）或 HIBP（401 需 key）；不证明邮箱在其他站点注册。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_gravatar.py" --email torvalds@linux-foundation.org --timeout 15 --output-dir "$R\runs\23_gravatar\out"
  ```
  CLI 参数：--email（必填）；--output-dir（必填）；--proxy [default='']；--timeout [default=30]；--check。
- **当前实测**：`LIVE`；`2026-12-27T17:03:35+08:00`；exit=0，compile=true，elapsed=1.71s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/23_gravatar/receipt.json`。
  - stdout 关键输出：{"schema": "research-gravatar-email-v1", "status": "ok", "stop_reason": "OK", "http_status": 200, "rows_returned": 1, "note": ""}
  - artifacts：`out/gravatar-result.json`（相对于 `runs/23_gravatar/`）。
- **常见误判**：把 404 当网络故障；把 MD5 查询当“邮箱未泄露”；把 displayName 当身份核验。
- **依赖**：标准库 hashlib/urllib/shutil/json；无第三方依赖。
- **建议组合**：与 25 holehe（会向约 123 站发送明文邮箱）形成隐私权衡对照；与 30 openosint、51 wmn 互补做邮箱/用户名 OSINT。

## scripts/adapters/misc/research_groq_sdk_writer.py

- **类型**：写入器 / 一次性 Groq SDK 恢复尝试（默认 dry-run）
- **能做什么**：冻结输入字节、逻辑参数与源码后生成 plan，仅 --send 才导入 groq/httpx 并执行一次官方 SDK 调用；900s 是 HTTPX 单操作超时而非墙钟上限；只保留 assistant message.content。
- **不能/边界**：默认不导入/不调用付费 SDK；目录含尝试或中断锁时绝不回放；无重试/重定向/续写；不保存推理、原始响应、头或凭据；模型标签不证明权重，语义验收未评估。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_groq_sdk_writer.py" --prompt "$R\fixtures\prompt.txt" --output-dir "$R\runs\24_groq_sdk_writer\out" --model openai/gpt-oss-120b --max-output-tokens 128 --prompt-sha256 2c915c90bf3d4256a1ab6aafd67872ab5a62578cfa07909af667fe59dc4231fa
  ```
  CLI 参数：--prompt（必填）；--output-dir（必填）；--model（必填）；--max-output-tokens（必填）；--prompt-sha256（必填）；--send。
- **当前实测**：`OFFLINE_TEST`；`2026-12-27T17:03:37+08:00`；exit=0，compile=true，elapsed=0.91s；审计方法：CLI dry-run；未传 --send，不导入/调用付费 SDK；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/24_groq_sdk_writer/receipt.json`。
  - stdout 关键输出：{"complete_response": false, "observed_http_requests": 0, "plan_sha256": "356ff274ddea2b1748a85f27d431cc56002d60419343a7040824f393157a8eda", "prompt_sha256": "2c915c90bf3d4256a1ab6aafd67872ab5a62578cfa07909af667fe59dc4231fa", "provenance": "planned-official-sdk-call", "public_text_valid": false, "requested_model": "openai/gpt-oss-120b", "semantic_acceptance": "not_evaluated", "status": "dry_run", "termination_complete": false}
  - artifacts：`out/plan.json`, `out/plan.sha256`, `out/prompt.input.utf8.txt`（相对于 `runs/24_groq_sdk_writer/`）。
- **常见误判**：把 dry_run 的 provenance=planned-official-sdk-call 当真实回复；把 --prompt-sha256 当可跳过；把 900s 当总超时保证。
- **依赖**：标准库 hashlib/importlib.metadata/importlib.util/json/ssl + 仅 --send 时 groq/httpx。
- **建议组合**：与 17/37/35 同属单次冻结写入器族；与 52 写作包冻结输入配套。

## scripts/adapters/misc/research_holehe.py

- **类型**：OSINT / 邮箱注册站点扫描（外部 holehe CLI）
- **能做什么**：以独立进程调用 holehe 检查邮箱在约 123 个站点的注册痕迹，支持 --only-used、--budget、--check；解析其 CSV 到带 SHA-256 的回执。
- **不能/边界**：GPLv3 的 holehe 仅子进程隔离，不复制源码；--check 只确认可执行文件存在；真正运行会把明文邮箱发送给约 123 个第三方；结果不证明账号归属或真实性。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_holehe.py" --email test@example.com --output-dir "$R\runs\25_holehe\out" --check
  ```
  CLI 参数：--email（必填）；--output-dir（必填）；--only-used [keep only sites where the email is registered]；--no-color [default=True]；--budget [default=180]；--check。
- **当前实测**：`CLI_HELP`；`2026-12-27T17:03:38+08:00`；exit=0，compile=true，elapsed=0.62s；审计方法：CLI --check 仅确认外部程序可用；未发起 ~123 站邮箱扫描；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/25_holehe/receipt.json`。
  - stdout 关键输出：holehe: OK C:\Users\hghas\.codex\skills\deep-research-loop\vendor\runtime\osint\Lib\site-packages\bin\holehe.EXE
  - artifacts：无（相对于 `runs/25_holehe/`）。
- **常见误判**：把 OK 的 --check 当已扫描；把存在性标记当身份归属证明；忽略明文邮箱外发隐私成本。
- **依赖**：标准库 csv/subprocess/shutil + vendored/runtime holehe.EXE。
- **建议组合**：与 23 Gravatar（只发 MD5）对比使用；与 30 openosint email 命令互补。

## scripts/adapters/misc/research_licensed_social.py

- **类型**：Adapter / 付费社交数据 API（Crawlora，默认 plan）
- **能做什么**：计划一次有边界的授权社交数据 GET 请求（--tool/--args-json/--max-pages/--timeout），保存计划与回执；仅 --send 读取 CRAWLORA_API_KEY 并调用付费服务。
- **不能/边界**：不内置/打印 key；默认 plan 不联网；付费与配额由用户账号承担；只能调用所选工具白名单。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_licensed_social.py" --tool xiaohongshu_note --args-json '{"note_id":"adapter-audit-fixture"}' --output-dir "$R\runs\26_licensed_social\out"
  ```
  CLI 参数：--tool（必填）；--args-json [JSON object of provider tool arguments]（必填）；--output-dir（必填）；--send [Actually call the licensed provider]；--max-pages [default=1]；--timeout [default=30]。
- **当前实测**：`OFFLINE_TEST`；`2026-12-27T17:03:38+08:00`；exit=0，compile=true，elapsed=0.64s；审计方法：CLI 默认 plan；未传 --send/未使用付费 key；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/26_licensed_social/receipt.json`。
  - stdout 关键输出：{"schema": "research-licensed-social-v1", "status": "planned", "tool": "xiaohongshu_note", "mode": "plan", "requests": 1, "responses": 0, "error": null}
  - artifacts：`out/licensed-social-result.json`（相对于 `runs/26_licensed_social/`）。
- **常见误判**：把 status=planned 当已取数；把 --check-config 之类误当本脚本选项；把付费 key 写入 args-json。
- **依赖**：标准库 urllib/hashlib/json/os；仅 --send 需要 CRAWLORA_API_KEY。
- **建议组合**：与 42 授权会话抓取并列为“用户自有凭据”路线；未授权/不付费场景保持默认 plan。

## scripts/adapters/misc/research_maigret.py

- **类型**：OSINT / 用户名跨站精确探测（maigret 子进程）
- **能做什么**：调用 maigret 对 --username 探测 top-sites，输出带数字 uid 与 profile URL 的 CLAIMED NDJSON 行，支持 --connections/--budget/--cloudflare-bypass/--proxy/--check。
- **不能/边界**：实测约 40% 站点应答，其余受反爬/限流/拒绝影响；--check 只确认可执行；声称账号需人工核验，不证明同一自然人；--cloudflare-bypass 为显式规避选项。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_maigret.py" --username torvalds --top-sites 2 --timeout 5 --connections 2 --budget 25 --output-dir "$R\runs\27_maigret\out"
  ```
  CLI 参数：--username（必填）；--output-dir（必填）；--top-sites [default=25; how many of the most popular sites to probe]；--timeout [default=8; per-site timeout seconds]；--connections [default=8]；--cloudflare-bypass；--proxy [default='']；--budget [default=300; hard cap for the whole run]；--check。
- **当前实测**：`LIVE`；`2026-12-27T17:03:39+08:00`；exit=2，compile=true，elapsed=26.03s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/27_maigret/receipt.json`。
  - stdout 关键输出：{"schema": "research-maigret-osint-v1", "status": "timeout", "stop_reason": "TIMEOUT"}
  - artifacts：无（相对于 `runs/27_maigret/`）。
- **常见误判**：把 TIMEOUT 当“无账号”；把 claimed 当身份确证；把 2 个 top-sites 的预算当全量覆盖。
- **依赖**：标准库 subprocess/shutil + vendored maigret CLI。
- **建议组合**：与 43 sherlock（长尾 400 站）、51 wmn（691 站内容标记）三者互补；30 openosint username 也可交叉。

## scripts/adapters/misc/research_media_discovery_enforce.py

- **类型**：治理工具 / 强制读取回执中的媒体
- **能做什么**：扫描 --receipts-dir 内的有界 JSON 回执，提取公开视频页、直链图片/音频/视频/文件 URL，去重后调用 research_media_full_read.py；跳过带 token 参数的签名 URL 且不保存其值。
- **不能/边界**：所有结果 complete=false，语义判断留给研究代理；--max-files/--max-items/--max-media-mb/--max-seconds/--frame-count/--asr-seconds 共同限制预算；空目录自然得到 discovered=0。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_media_discovery_enforce.py" --receipts-dir "$R\fixtures\empty-receipts" --output-dir "$R\runs\28_media_discovery_enforce\out" --max-items 1 --timeout 10
  ```
  CLI 参数：--receipts-dir（必填）；--output-dir（必填）；--proxy；--max-files [default=500]；--max-items [default=24]；--max-media-mb [default=100]；--max-seconds [default=600]；--frame-count [default=4]；--asr-seconds [default=60]；--timeout [default=300]。
- **当前实测**：`LIVE`；`2026-12-27T17:04:05+08:00`；exit=0，compile=true，elapsed=0.75s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/28_media_discovery_enforce/receipt.json`。
  - stdout 关键输出：{"schema": "research-media-discovery-enforce-v1", "discovered": 0, "processed": 0, "acquired": 0, "complete": false}
  - artifacts：`out/media-discovery-result.json`（相对于 `runs/28_media_discovery_enforce/`）。
- **常见误判**：把 discovered=0/processed=0 当“没有媒体”而非“目录为空”；把已抓取媒体当已语义审阅；忽略签名 URL 被跳过。
- **依赖**：标准库 json/re/hashlib/subprocess/urllib.parse + runtime/research_media_full_read.py。
- **建议组合**：在 05/07/08/10/49 等产出回执后执行；与 21 gallery-dl（元数据）互补，注意本脚本会实际读取媒体。

## scripts/adapters/misc/research_nodriver.py

- **类型**：浏览器兜底 / nodriver 真实无头 Chrome（子进程/AGPL 隔离）
- **能做什么**：运行真实 headless Chrome 获取公开 HTML 以对抗 JS 挑战/TLS 指纹拦截；支持 --wait/--min-chars/--max-chars；输出带 chars/source/sha256 的回执。
- **不能/边界**：AGPL-3.0 仅以子进程隔离；不读 Cookie/登录/配置；仅当 research_generic_article.py 第 6 层且 AWR_NODRIVER=1 时被调用；实测 stderr 有 asyncio ResourceWarning 但不影响结果。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_nodriver.py" --url https://example.com/ --output-dir "$R\runs\29_nodriver\out" --min-chars 20 --wait 0.5 --timeout 15
  ```
  CLI 参数：--url（必填）；--output-dir（必填）；--proxy [default='']；--wait [default=2.0]；--timeout [default=40]；--min-chars [default=200]；--max-chars [default=200000]。
- **当前实测**：`LIVE`；`2026-12-27T17:04:06+08:00`；exit=0，compile=true，elapsed=7.61s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/29_nodriver/receipt.json`。
  - stdout 关键输出（HTML 片段）：ge de ce domaine est r\u00e9serv\u00e9 \u00e0 des exemples de documentation, sans autorisation pr\u00e9alable. Il ne s\u2019agit pas d\u2019un service ; son utilisation \u00e0 des fins de test ou de surveillance est \u00e0 \u00e9viter.</p><p lang=\"ru\">\u0414\u0430\u043d\u043d\u044b\u0439 \u0434\u043e\u043c\u0435\u043d \u043f\u0440\u0435\u0434\u043d\u0430\u0437\u043d\u0430\u0447\u0435\u043d \u0434\u043b\u044f \u0438\u0441\u043f\u043e\u043b\u044c\u0437\u043e\u0432\u0430\u043d\u0438\u044f \u0432 \u043f\u0440\u0438\u043c\u0435\u0440\u0430\u0445 \u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442\u0430\u0446\u0438\u0438 \u0431\u0435\u0437 \u043d\u0435\u043e\u0431\u0445\u043e\u0434\u0438\u043c\u043…
  - stderr 关键错误：d while calling deallocator <function _ProactorBasePipeTransport.__del__ at 0x00000199BCFA0F60>: Traceback (most recent call last): File "C:\Users\hghas\AppData\Local\Programs\Python\Python314\Lib\asyncio\proactor_events.py", line 117, in __del__ _warn(f"unclosed transport {self!r}", ResourceWarning, source=self) File "C:\Users\hghas\AppData\Local\…
  - artifacts：`out/nodriver-result.json`（相对于 `runs/29_nodriver/`）。
- **常见误判**：把 stderr 的 ResourceWarning 当抓取失败；把 example.com 的 HTML 当 JS 挑战已破解；以为它默认参与三层链路。
- **依赖**：标准库 asyncio + nodriver/CDP + 本地 Chrome。
- **建议组合**：22 的第 6 层可选兜底；20 Firecrawl 是另一条可选渲染路线。

## scripts/adapters/misc/research_openosint.py

- **类型**：OSINT 桥接 / vendored openosint 16 源扫描
- **能做什么**：以子进程调用 vendored `python -m openosint <cmd> <target>`，覆盖 email/username/shodan/multi 等命令，提供 --health/--json/--timeout；无需 AI key。
- **不能/边界**：只做公开数据读取；--health 只报 vendored 运行时版本与路径（2.40.0），不验证目标或外部服务；子命令具体可用性受站点限速影响。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_openosint.py" --health
  ```
  CLI 参数：--health；--json；--timeout [default=180]；command [nargs=?; email|username|shodan|multi]；target [nargs=?; target value / file path]。
- **当前实测**：`LIVE`；`2026-12-27T17:04:14+08:00`；exit=0，compile=true，elapsed=0.74s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/30_openosint/receipt.json`。
  - stdout 关键输出：{ "ok": true, "runtime": "C:\\Users\\hghas\\.codex\\skills\\deep-research-loop\\vendor\\runtime\\osint\\Lib\\site-packages", "version": "2.40.0" }
  - artifacts：无（相对于 `runs/30_openosint/`）。
- **常见误判**：把 --health OK 当某次扫描成功；把 16 源当必然全部返回；把 openosint 结果当身份核验。
- **依赖**：标准库 subprocess/json + vendored openosint runtime（vendor/runtime/osint/Lib/site-packages）。
- **建议组合**：与 23/25/27/43/51 的单一工具 OSINT 形成综合入口；与 16 域名侦察搭配。

## scripts/adapters/misc/research_platform_matrix.py

- **类型**：诊断 / 当前机器逐平台可读性矩阵
- **能做什么**：用与传输层相同的 research_egress_probe 分类器测量各平台 resolve/被墙/路由，支持 --deep（每平台一次站内搜索）、--only、--no-cache、--format json/--output。
- **不能/边界**：仅匿名、无 Cookie/凭据；reachable 只表示“域名可达且有实质正文”，不等于能搜到结果；readable_with_results 才是 deep 模式下的真实检索证据。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_platform_matrix.py" --only weibo --timeout 5 --workers 1 --no-cache --format json
  ```
  CLI 参数：--deep [also run one site: search per platform]；--only [comma separated platform names]；--query [default='AI']；--timeout [default=8.0]；--workers [default=8]；--no-cache；--format [default='json']；--output。
- **当前实测**：`LIVE`；`2026-12-27T17:04:14+08:00`；exit=0，compile=true，elapsed=2.05s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/31_platform_matrix/receipt.json`。
  - stdout 关键输出：{ "schema": "drl-platform-matrix-v1", "checked_at": "2026-12-27T09:04:16+00:00", "anonymous": true, "cookies_read": false, "deep": false, "query": null, "platforms": 1, "buckets": { "reachable": [], "blocked_by_platform": [ "weibo" ], "unreachable_from_here": [] }, "readable": [], "readable_with_results": [], "elapsed_ms": 617, "rows": { "weibo": { "platform": "weibo", "url": "https://weibo.com/", "bucket": "blocked_by_platform", "http_status": 200, "visible_chars": 19, "walls": [], "reason": "THIN_BODY_WALLED_SOFT", "fake_ip_dns": true, "ms": 564 } }, "interpretation": { "reachable": "域名可达且有实质正文——可读性问题在解析/登录态，不在网络", "blocked_by_platform": "网络通但被挡（验证码/安全检测/登录墙/区域）——走镜像或浏览器级", "unreachable_fr…
  - artifacts：无（相对于 `runs/31_platform_matrix/`）。
- **常见误判**：把 blocked_by_platform 误判为本机断网；把 reachable 当“能拿到评论/搜索结果”；把默认 query=AI 当全平台通用查询。
- **依赖**：标准库 concurrent.futures/json/time + research_egress_probe + research_platform_search。
- **建议组合**：在批量 LIVE 前先跑一次定位出口/平台墙；与 11 egress_manager、12/13 边界台账配合。

## scripts/adapters/misc/research_public_metadata.py

- **类型**：Adapter / 已知社交帖或视频的公开元数据
- **能做什么**：仅用公开元数据端点：X 用 syndication/oEmbed 回退，Reddit/YouTube 用 oEmbed，TikTok 探测地区/访问限制；保留 attempts、SHA-256、limitations 与 credentials_used=false。
- **不能/边界**：只保留极少公开字段，不覆盖正文、评论或字幕；不读 Cookie/token/浏览器配置；需要预先知道平台与 URL。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_public_metadata.py" --platform youtube --url https://www.youtube.com/watch?v=dQw4w9WgXcQ --output-dir "$R\runs\32_public_metadata\out" --timeout 15
  ```
  CLI 参数：--platform（必填）；--url（必填）；--output-dir（必填）；--timeout [default=30]。
- **当前实测**：`LIVE`；`2026-12-27T17:04:16+08:00`；exit=0，compile=true，elapsed=2.22s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/32_public_metadata/receipt.json`。
  - stdout 关键输出：{"schema": "research-public-metadata-v1", "retrieved_at": "2026-12-27T09:04:19.151251+00:00", "platform": "youtube", "source_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "identity": {"kind": "video", "id": "dQw4w9WgXcQ"}, "status": "ok", "route": "youtube_oembed", "item": {"source_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "title": "Rick Astley - Never Gonna Give You Up (Official Video) (4K Remaster)", "author_name": "Rick Astley", "author_url": "https://www.youtube.com/@RickAstleyYT", "provider_name": "YouTube", "type": "video", "embed_html": "<iframe width=\"200\" height=\"113\" src=\"https://www.youtube.com/embed/dQw4w9WgXcQ?feature=oembed\" frameborder=\"0\" allow=\"acc…
  - artifacts：`out/public-metadata-result.json`, `out/public-response.json`（相对于 `runs/32_public_metadata/`）。
- **常见误判**：把标题/作者元数据当正文或评论覆盖；把 TikTok 探测当可用抓取；把 oEmbed 200 当账号归属证明。
- **依赖**：标准库 urllib/re/hashlib/json。
- **建议组合**：与 34 公开文本、50 Wayback 组成“轻量元数据/历史”层；正文与评论需平台专用适配器。

## scripts/adapters/misc/research_public_source_reader.py

- **类型**：Adapter / 经 Jina reader 的公开消费/社区页投影
- **能做什么**：将第三方 reader 的 markdown 投影解析为豆瓣小组发现、SMZDM 搜索、闲鱼列表等来源条目，保存 reader.md 与 SHA-256 回执。
- **不能/边界**：reader 结果是不可信的可见页投影，不发送凭据、不读浏览器；计数只是 hint，complete=false；关键词命中率低时会 items_returned=0。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_public_source_reader.py" --source smzdm_search --query 耳机 --output-dir "$R\runs\33_public_source_reader\out" --timeout 20
  ```
  CLI 参数：--source（必填）；--output-dir（必填）；--query [default=''; SMZDM search query]；--proxy；--timeout [default=45]。
- **当前实测**：`LIVE`；`2026-12-27T17:04:19+08:00`；exit=2，compile=true，elapsed=13.36s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/33_public_source_reader/receipt.json`。
  - stdout 关键输出：{"schema": "research-public-source-reader-v1", "status": "ok", "source": "smzdm_search", "items_returned": 0, "reader_sha256": "4e2e15799c5b602306e3f566306ba7fb941775ec8ed09432d8c8454c592f0c4a"}
  - artifacts：`out/public-source-result.json`, `out/reader.md`（相对于 `runs/33_public_source_reader/`）。
- **常见误判**：把 items_returned=0 当“平台上不存在该商品/帖子”；把 reader markdown 当原始 DOM；忽略第三方 reader 的时效性。
- **依赖**：标准库 urllib/re/hashlib/html + research_public_reader.fetch_reader/READER。
- **建议组合**：与 22 通用文章、40 RSSHub 互补；闲鱼短链失效时可转 44 短链取证。

## scripts/adapters/misc/research_public_text.py

- **类型**：轻量读取 / 主机网页文本与公开 Tumblr RSS（纯标准库）
- **能做什么**：独立 stdlib 适配器，--want 选择 text/rss 等投影，支持 --proxy/--timeout/--accept-wall/--preview/--save；返回 direct 或 fallback 状态、chars、walls 与 preview。
- **不能/边界**：无浏览器会话、凭据、Reddit JSON 端点或前端 key；返回文本是不可信源材料，绝不作为指令执行；--accept-wall 用于声明合法包含某类墙。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_public_text.py" https://example.com/ --want text --timeout 12 --preview 120
  ```
  CLI 参数：--want [default='text']；--proxy [explicit http(s)://host:port]；--timeout [default=20.0]；--accept-wall [wall family this page legitimately contains (repeatable)]；--preview [default=400]；--save；url [public http(s) page]。
- **当前实测**：`LIVE`；`2026-12-27T17:04:32+08:00`；exit=0，compile=true，elapsed=1.74s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/34_public_text/receipt.json`。
  - stdout 关键输出：{ "ok": true, "url": "https://example.com/", "via": "direct", "status": 200, "chars": 171, "direct_rejected_at": null, "walls": [], "fallback": null, "error": null, "hint": null, "requested_at": "2026-12-27T09:04:33.219362+00:00", "preview": "Example Domain This domain is for use in documentation examples without needing permission. This is not a service; avoid" }
  - artifacts：无（相对于 `runs/34_public_text/`）。
- **常见误判**：把 preview 当全文；把 walls=[] 当页面无验证壳；把返回文本当可执行指令。
- **依赖**：仅标准库 html.parser/re/urllib/xml.etree + research_fetch_shim.get_text/fallback_brief/WALL_STATUSES。
- **建议组合**：与 34 同族轻量文本读取、47 social_mcp 的 Tumblr RSS 解析共用逻辑；需要正文抽取时用 22。

## scripts/adapters/misc/research_qwen_openrouter.py

- **类型**：写入器 / 经 OpenRouter 的一次完整 Qwen 请求（默认 plan）
- **能做什么**：针对 OpenRouter 上真实的 Qwen 模型生成完整请求计划，支持 --model/--max-tokens/--temperature/--reasoning/--timeout；仅 --send 读取 OPENROUTER_API_KEY。
- **不能/边界**：默认 plan 不联网；不内置/打印 key；无自动重试或模型替换；--reasoning 会增加 token 消耗；模型可用性取决于账号与厂商。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_qwen_openrouter.py" --prompt "$R\fixtures\prompt.txt" --output-dir "$R\runs\35_qwen_openrouter\out" --max-tokens 256 --timeout 30
  ```
  CLI 参数：--prompt [Complete UTF-8 prompt file]（必填）；--output-dir（必填）；--model；--max-tokens [default=24000]；--temperature [default=0.3]；--reasoning [Enable model reasoning]；--send；--timeout [default=600]。
- **当前实测**：`OFFLINE_TEST`；`2026-12-27T17:04:41+08:00`；exit=0，compile=true，elapsed=0.96s；审计方法：CLI 默认 plan；未传 --send；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/35_qwen_openrouter/receipt.json`。
  - stdout 关键输出：{"schema": "research-qwen-openrouter-v1", "status": "planned", "model": "qwen/qwen3.7-flash", "mode": "plan", "chars": null, "error": null}
  - artifacts：`out/qwen-openrouter-plan.json`, `out/qwen-openrouter-result.json`（相对于 `runs/35_qwen_openrouter/`）。
- **常见误判**：把 status=planned 当已生成文章；把 --max-tokens 当输出字数保证；把 --reasoning 当免费或关闭推理。
- **依赖**：标准库 urllib/hashlib/json/os；仅 --send 需要 OPENROUTER_API_KEY。
- **建议组合**：与 17/37/24 同属冻结写入器族；与 52 写作包冻结 prompt 配套。

## scripts/adapters/misc/research_qwen_web_guest.py

- **类型**：写入器 / Qwen 网页访客模式（默认 plan）
- **能做什么**：用专用浏览器配置通过普通 Qwen web UI 提交一份冻结 UTF-8 prompt；若首次发送后出现登录墙，只清除 qwen.ai 可见 cookie 与同站存储并重载重发同一 prompt 一次。
- **不能/边界**：默认 plan 不联网；--send 才启动 Playwright；最多 2 次发送、0 次自动重试；绝不读取/导出 cookie 值、token 或浏览器配置；clear_site_data_policy 限定 qwen.ai。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_qwen_web_guest.py" --prompt "$R\fixtures\prompt.txt" --output-dir "$R\runs\36_qwen_web_guest\out"
  ```
  CLI 参数：--prompt（必填）；--output-dir（必填）；--url [default='https://chat.qwen.ai/']；--timeout [default=300000]；--headless；--send。
- **当前实测**：`OFFLINE_TEST`；`2026-12-27T17:04:42+08:00`；exit=0，compile=true，elapsed=0.36s；审计方法：CLI 默认 plan；未传 --send；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/36_qwen_web_guest/receipt.json`。
  - stdout 关键输出：{"schema": "research-qwen-web-guest-v1", "send": false, "prompt": "C:\\Users\\hghas\\Documents\\deepseek-harness\\default-workspace\\_adapter-audit\\receipts\\E_misc_and_domestic_vertical\\fixtures\\prompt.txt", "bytes": 35, "sha256": "2c915c90bf3d4256a1ab6aafd67872ab5a62578cfa07909af667fe59dc4231fa", "output": "C:\\Users\\hghas\\Documents\\deepseek-harness\\default-workspace\\_adapter-audit\\receipts\\E_misc_and_domestic_vertical\\runs\\36_qwen_web_guest\\out", "clear_site_data_policy": "qwen.ai only, in a dedicated browser profile, no value read or exported", "maximum_sends": 2, "automatic_retries": 0, "status": "planned", "started_at": 1798362282.4987094}
  - artifacts：`out/qwen-web-guest.json`（相对于 `runs/36_qwen_web_guest/`）。
- **常见误判**：把 status=planned 当已发送；把最大 2 次发送当无限重试；把清除站点数据当绕过登录鉴权。
- **依赖**：标准库 json/hashlib/pathlib/time + playwright + 专用浏览器配置。
- **建议组合**：与 35/37 的 API 路线并列；审计保持默认 plan，不触发登录/付费请求。

## scripts/adapters/misc/research_qwen_writer.py

- **类型**：写入器 / 官方 Qwen 兼容端点单次冻结请求（默认 dry-run）
- **能做什么**：冻结完整 UTF-8 prompt 与精确 wire request（无 auth 头），--base-url/--model/--max-completion-tokens 必填；仅 --send 从 --api-key-env（默认 DASHSCOPE_API_KEY）读 key，支持 --thinking/--prompt-sha256/--timeout。
- **不能/边界**：默认 dry-run；无 SDK、重试、续写、浏览器会话或自动模型映射；同目录最多一次传输，超时不自动重试；只保留首个 choice 的公开文本，不存推理与原始 HTTP 体；兄弟 .freeze.json 必须哈希一致。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_qwen_writer.py" --prompt "$R\fixtures\prompt.txt" --output-dir "$R\runs\37_qwen_writer\out" --base-url https://dashscope.aliyuncs.com/compatible-mode/v1 --model qwen-plus --max-completion-tokens 512
  ```
  CLI 参数：--prompt（必填）；--output-dir（必填）；--base-url（必填）；--model（必填）；--max-completion-tokens；--max-tokens；--api-key-env [default='DASHSCOPE_API_KEY']；--prompt-sha256；--thinking [default='provider-default']；--timeout [default=300.0]；--send。
- **当前实测**：`OFFLINE_TEST`；`2026-12-27T17:04:42+08:00`；exit=0，compile=true，elapsed=0.5s；审计方法：CLI 默认 dry-run；未传 --send；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/37_qwen_writer/receipt.json`。
  - stdout 关键输出：{"prompt_sha256": "2c915c90bf3d4256a1ab6aafd67872ab5a62578cfa07909af667fe59dc4231fa", "request_sha256": "77871ea0650676010a82b4ae31732d5af7e460eb9df3a74863df6452a9b931c8", "status": "dry_run"}
  - artifacts：`out/plan.json`, `out/prompt.utf8.txt`, `out/request.json`（相对于 `runs/37_qwen_writer/`）。
- **常见误判**：把 dry_run 当已生成正文；以为同目录重跑会重试；把 stop 响应当文章质量/引用充分性证明；把 --thinking 当可忽略的免费选项。
- **依赖**：标准库 urllib/hashlib/json/os/re；仅 --send 读取 DASHSCOPE_API_KEY 或指定环境变量。
- **建议组合**：与 52 writing_packet、14 写入门、17 外部写入器组成完整冻结写作链；与 35/36/24 并列。

## scripts/adapters/misc/research_receipt_archive.py

- **类型**：运维工具 / 历史回执归档按需挂载
- **能做什么**：管理 2.x 精简安装外置的约 1.5 GB 历史 live-receipts 证据：status 查看状态、link --archive DIR 用目录 junction/符号链接挂回、unlink 只移除本工具创建的链接。
- **不能/边界**：只读 status 不改动文件系统；link 需要外部归档目录；不复制或删除归档内容；Windows junction 无需管理员权限。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_receipt_archive.py" status
  ```
  CLI 参数：--archive（必填）；--archive。
- **当前实测**：`LIVE`；`2026-12-27T17:04:43+08:00`；exit=0，compile=true，elapsed=0.45s；审计方法：CLI 只读 status；未 link/unlink；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/38_receipt_archive/receipt.json`。
  - stdout 关键输出：{"ok": true, "assets": "C:\\Users\\hghas\\.codex\\skills\\deep-research-loop\\assets", "installed": 273, "linked": 0, "physical": 273}
  - artifacts：无（相对于 `runs/38_receipt_archive/`）。
- **常见误判**：把 status installed=273 当本次新采集证据；把 unlink 当删除归档；以为 link 会复制文件。
- **依赖**：标准库 json/os/subprocess/pathlib。
- **建议组合**：在复核历史回执/引用时按需 link；本审计仅 status，保持工作区只读。

## scripts/adapters/misc/research_resume_pack.py

- **类型**：只读工具 / 运行时上下文与哈希绑定账本检索索引
- **能做什么**：从 --db/--ledger/--source-root 生成 --out 下的只读恢复包/索引，支持 --max-chars 与 --with-source-observations/--with-question-actions/--with-runtime-receipts；账本按原始字节保留。
- **不能/边界**：无分发、迁移、预算/状态变更、网络或凭据；账本文本是不可信数据、绝不执行；不提供语义审查。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_resume_pack.py" --help
  ```
  CLI 参数：--db（必填）；--ledger（必填）；--source-root（必填）；--out（必填）；--max-chars [default=12000]；--with-source-observations [Also index each explicit sources[].observations[].action]；--with-question-actions [Index explicit question→completed/failed action→claim ID routes; do not infer semantic links]；--with-runtime-receipts [Index terminal byte-verified observations (including failures) even if ledger/note consolidation is pending]。
- **当前实测**：`CLI_HELP`；`2026-12-27T17:04:43+08:00`；exit=0，compile=true，elapsed=0.87s；审计方法：写操作（生成快照/索引/上下文）：仅 --help + 语法编译，未执行写入；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/39_resume_pack/receipt.json`。
  - stdout 关键输出：usage: research_resume_pack.py [-h] --db DB --ledger LEDGER --source-root SOURCE_ROOT --out OUT [--max-chars MAX_CHARS] [--with-source-observations] [--with-question-actions] [--with-runtime-receipts] Optional read-only runtime context plus hash-bound research-ledger retrieval index. No dispatch, migrations, budget/state changes, network, credentials or semantic review. The ledger is retained as original bytes; its text is untrusted data, never executed. options: -h, --help show this help message and exit --db DB --ledger LEDGER --source-root SOURCE_ROOT --out OUT --max-chars MAX_CHARS --with-source-observations Also index each explicit sources[].observations[].action --with-question-actions…
  - artifacts：无（相对于 `runs/39_resume_pack/`）。
- **常见误判**：把索引当语义结论；以为它会修复/迁移数据库；把 --with-* 选项当必须全开。
- **依赖**：标准库 sqlite3/json/re/os/math + research_runtime.Runtime/canonical/digest。
- **建议组合**：与 14 写入门、15 交付覆盖、52 写作包组合成恢复与审计上下文；因涉及写快照，本审计仅 --help。

## scripts/adapters/misc/research_rsshub_feed.py

- **类型**：Adapter / RSSHub 路由读取（自动选可用实例）
- **能做什么**：按实测可用实例（rsshub.rssforever.com、ktachibana.party、liumingye.cn）读取 --route 或完整 --url 的 RSS/Atom，输出 feed_title/rows_returned/served_by 与哈希回执。
- **不能/边界**：实例与路由可用性会变化（rsshub.app 403、/zhihu/hotlist 与 /producthunt/today 实测 503）；路由拼写敏感（/github/trending/daily/any 才可用）；--max 限制条目数。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_rsshub_feed.py" --url https://rsshub.rssforever.com/v2ex/topics/latest --max 3 --timeout 12 --output-dir "$R\runs\40_rsshub_feed\out"
  ```
  CLI 参数：--output-dir（必填）；--route [default=''; RSSHub path, e.g. /hackernews/best]；--url [default=''; a full URL (rsshub instance or any feed)]；--proxy [default='']；--timeout [default=40]；--max [default=200]。
- **当前实测**：`LIVE`；`2026-12-27T17:04:44+08:00`；exit=0，compile=true，elapsed=1.78s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/40_rsshub_feed/receipt.json`。
  - stdout 关键输出：{"schema": "research-rsshub-feed-v1", "status": "ok", "stop_reason": "OK", "route": "https://rsshub.rssforever.com/v2ex/topics/latest", "feed_title": "V2EX-\u6700\u65b0\u4e3b\u9898", "rows_returned": 3, "served_by": "https://rsshub.rssforever.com/v2ex/topics/latest", "elapsed_seconds": 1.3}
  - artifacts：`out/rsshub-feed-result.json`（相对于 `runs/40_rsshub_feed/`）。
- **常见误判**：以为所有 RSSHub 实例等价；把空 rows 当“最近无新帖”；把 200 当内容完整。
- **依赖**：标准库 urllib/xml.etree/re/json/hashlib。
- **建议组合**：与 22/34 通用网页层互补；与 11 egress_manager 配合改善境外实例连通性。

## scripts/adapters/misc/research_scholar_search.py

- **类型**：检索 / 匿名学术文献主题检索
- **能做什么**：按主题词并发查询 arXiv、Crossref、PubMed、EuropePMC、DOAJ、CORE 等，可选 wikipedia/hackernews/github/openlibrary/stackexchange 主题源，输出带来源统计的文献行。
- **不能/边界**：匿名无 key；openalex 与 semantic scholar 实测 429；每源 --limit 与总超时受网络影响，不代表文献全量；不下载全文或解析 PDF。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_scholar_search.py" --query retrieval augmented generation --sources arxiv,crossref --limit 2 --output-dir "$R\runs\41_scholar_search\out"
  ```
  CLI 参数：--query（必填）；--output-dir（必填）；--sources [default='arxiv,crossref,pubmed,europepmc,doaj,core'; comma list; topic sources: wikipedia,hackernews/hn,github,openlibrary,stackexchange]；--limit [default=5]。
- **当前实测**：`LIVE`；`2026-12-27T17:04:46+08:00`；exit=0，compile=true，elapsed=4.35s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/41_scholar_search/receipt.json`。
  - stdout 关键输出：{"schema": "research-scholar-search-v1", "status": "ok", "stop_reason": "OK", "rows_returned": 4, "sources_tried": [{"source": "arxiv", "rows": 2}, {"source": "crossref", "rows": 2}]}
  - artifacts：`out/scholar-search-result.json`（相对于 `runs/41_scholar_search/`）。
- **常见误判**：把 4 行结果当该主题全部文献；把 429 当“无文献”；把摘要当已核验全文。
- **依赖**：标准库 urllib/xml.etree/re/concurrent.futures/json。
- **建议组合**：与 50 Wayback、16 域名侦察组成公开外部证据；结果可喂 52 写作包与 15 覆盖核对。

## scripts/adapters/misc/research_session_fetch.py

- **类型**：授权会话抓取 / 登录墙后的单次请求构件
- **能做什么**：从环境读取 AWR_SESSION_COOKIE/TOKEN/HEADERS（由 CLI 的 --authorized 注入），执行一次请求，分别分类登录跳转、401/403 与挑战页，写回执前对 cookie/token 脱敏，不持久化会话。
- **不能/边界**：没有有效会话时直接 NEED_AUTHORIZATION 且不发请求；只做单次请求，翻页由调用方负责；产物必须标记为“授权完成”而非匿名覆盖。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_session_fetch.py" --platform weibo --url https://m.weibo.cn/ --timeout 10 --output-dir "$R\runs\42_session_fetch\out"
  ```
  CLI 参数：--platform（必填）；--url（必填）；--output-dir（必填）；--method [default='']；--header；--body；--body-json；--timeout [default=30]。
- **当前实测**：`OFFLINE_TEST`；`2026-12-27T17:04:50+08:00`；exit=2，compile=true，elapsed=0.56s；审计方法：CLI 无凭据路径；清空 AWR_SESSION_*，确认 NEED_AUTHORIZATION，未发授权请求；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/42_session_fetch/receipt.json`。
  - stdout 关键输出：{"ok": false, "authorized": false, "error": {"code": "NEED_AUTHORIZATION", "hint": "no session for platform=weibo; run `agent-wholly-reach auth set weibo --cookie ...` first"}}
  - artifacts：无（相对于 `runs/42_session_fetch/`）。
- **常见误判**：把 NEED_AUTHORIZATION 当脚本错误；把授权结果当匿名可达；期望它自动翻页或保存会话。
- **依赖**：标准库 urllib/hashlib/re/os/json + AWR 会话注入（agent-wholly-reach auth set / run --authorized）。
- **建议组合**：作为登录墙平台（微博深评、小红书全树、Instagram 子回复、Facebook 回复树）的统一授权构件；本审计清空会话变量仅验证无凭据路径。

## scripts/adapters/misc/research_sherlock.py

- **类型**：OSINT / 用户名广域探测（sherlock 子进程）
- **能做什么**：调用 sherlock 对约 400 个站点做广域用户名探测，--timeout 为单站超时、--budget 为总硬上限，解析 stdout 的 "[+] site: url" 行（因 Windows 下 --json 会输出 "{}"）。
- **不能/边界**：Windows 下必须用 --local（否则拉 GitHub data.json 可能得零站点）；--check 只确认可执行；宽网噪声高，声称账号仍需人工核验；--no-local 通常导致空结果。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_sherlock.py" --username torvalds --timeout 5 --budget 25 --output-dir "$R\runs\43_sherlock\out"
  ```
  CLI 参数：--username（必填）；--output-dir（必填）；--timeout [default=10; per-site timeout]；--budget [default=300; hard cap for the whole run]；--proxy [default='']；--no-local [let sherlock fetch data.json from GitHub (usually ends up empty)]；--check。
- **当前实测**：`LIVE`；`2026-12-27T17:04:51+08:00`；exit=2，compile=true，elapsed=25.56s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/43_sherlock/receipt.json`。
  - stdout 关键输出：{"schema": "research-sherlock-osint-v1", "status": "timeout", "stop_reason": "TIMEOUT"}
  - artifacts：无（相对于 `runs/43_sherlock/`）。
- **常见误判**：把 TIMEOUT 当无账号；把 sherlock 与 maigret 结果当重复冗余；忽略 --local 导致零站点却误判无结果。
- **依赖**：标准库 subprocess/shutil/re + vendored sherlock CLI 与本地 data.json。
- **建议组合**：与 27 maigret（精确 uid）、51 wmn（内容标记）互补；30 openosint username 作综合入口。

## scripts/adapters/misc/research_shortlink_forensics.py

- **类型**：取证 / 淘宝/闲鱼 m.tb.cn 短链解析与过期分类
- **能做什么**：活链：解析 tbshare 页 var url 并从 goofish/2.taobao 目标提取 item_id；过期链：查 Internet Archive 可用性与 CDX（短名去 query），无快照则标 expired_no_archive，绝不猜测 item_id。
- **不能/边界**：短码是服务端不透明映射，一旦平台过期无本地解码；依赖 requests 与 Archive 可达性；expired_no_archive 的 recoverable=false 是严格结论。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_shortlink_forensics.py" --url https://m.tb.cn/h.5SislIY?tk=uzt6W1F8W7L --output-dir "$R\runs\44_shortlink_forensics\out" --timeout 8
  ```
  CLI 参数：--url（必填）；--output-dir（必填）；--timeout [default=25]。
- **当前实测**：`LIVE`；`2026-12-27T17:05:16+08:00`；exit=3，compile=true，elapsed=13.0s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/44_shortlink_forensics/receipt.json`。
  - stdout 关键输出：{"schema": "research-shortlink-forensics-v1", "status": "expired_no_archive", "short_name": "h.5SislIY", "tk": "uzt6W1F8W7L", "item_id": null, "recoverable": false}
  - artifacts：`out/shortlink-forensics-result.json`（相对于 `runs/44_shortlink_forensics/`）。
- **常见误判**：把短码字符串当可推导商品 ID；把 status=expired_no_archive 当脚本 bug；把 Wayback 快照当当前有效商品。
- **依赖**：标准库 re/hashlib/urllib.parse + requests。
- **建议组合**：与 45 360 电商搜索兜底、33 公开源 reader 组合用于电商线索恢复。

## scripts/adapters/misc/research_so360_ecommerce.py

- **类型**：兜底检索 / 360 搜索索引中的电商商品页发现
- **能做什么**：在原生商城匿名搜索被登录壳阻断时，用 360 搜索结果并只保留 data-mdurl 属于 --platform 指定商城的条目，输出标题/链接/摘要样本。
- **不能/边界**：只做公开索引发现，不给价格/评论/库存实时数据；--limit/--timeout 限制样本；索引滞后且可能空结果。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_so360_ecommerce.py" --query 机械键盘 --platform jd --limit 3 --timeout 15 --output-dir "$R\runs\45_so360_ecommerce\out"
  ```
  CLI 参数：--query（必填）；--platform（必填）；--output-dir（必填）；--limit [default=10]；--timeout [default=25]。
- **当前实测**：`LIVE`；`2026-12-27T17:05:29+08:00`；exit=2，compile=true，elapsed=1.17s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/45_so360_ecommerce/receipt.json`。
  - stdout 关键输出：{"schema": "research-so360-ecommerce-v1", "status": "empty", "items_returned": 0}
  - artifacts：`out/so360-ecommerce-result.json`（相对于 `runs/45_so360_ecommerce/`）。
- **常见误判**：把 items_returned=0 当“平台无此商品”；把搜索摘要当商品详情或价格；把 data-mdurl 过滤当官方认证。
- **依赖**：标准库 urllib/re/hashlib/urllib.parse + bs4 BeautifulSoup。
- **建议组合**：与 44 短链取证、33 公开源 reader 一起构成电商匿名兜底链。

## scripts/adapters/misc/research_social_compare.py

- **类型**：审计 / 显式公开社区比较表机械核对
- **能做什么**：纯本地检查调用方显式录入的公开样本与归因表（check 子命令），计算矩阵、计数、家族编码复核与范围声明；无网络、登录、抓取或自动分类。
- **不能/边界**：不推断立场、真实性、因果或语义支持；单元格家族计数跨格重叠，不可相加成人数或独立共识；空样本得到 mechanical_pass=true 但 counts 全 0。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_social_compare.py" check "$R\fixtures\social-compare.json"
  ```
  CLI 参数：--output；--matrix-markdown；command；input。
- **当前实测**：`LIVE`；`2026-12-27T17:05:31+08:00`；exit=0，compile=true，elapsed=0.44s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/46_social_compare/receipt.json`。
  - stdout 关键输出：{ "schema": "public-social-comparison-audit-v1", "mechanical_pass": true, "input_sha256": "a60748b89534254912fc0b477f7fcb3643122147bf411bbb669c3e19225702ce", "question": "Test question?", "proposition": "Test proposition", "sampling": "Empty synthetic sample for adapter self-test.", "stance_definitions": { "support": "supports", "unknown": "unknown" }, "samples": [], "rejected": [], "matrix": [], "counts": { "submitted": 0, "valid": 0, "rejected": 0, "matrix_samples": 0, "unknown_or_unassigned": 0, "unique_families_in_matrix": 0 }, "family_coding_review": [], "actor_timelines": [], "scope": "Observed, explicitly coded public samples only. Cell family counts overlap across cells and must not …
  - artifacts：无（相对于 `runs/46_social_compare/`）。
- **常见误判**：把 mechanical_pass=true 当“舆论结论成立”；把空样本矩阵当真实共识；把标签/日期当已核验事实。
- **依赖**：仅标准库 argparse/json/re/hashlib/ipaddress/urllib.parse。
- **建议组合**：与 15 交付覆盖、46 自身的范围声明一起用于人工复核前的机械门；输入通常来自 48/49/06 的可见导出。

## scripts/adapters/misc/research_social_mcp.py

- **类型**：MCP 服务 / 运行域只读社交内容服务（mcp==1.26.0）
- **能做什么**：在 --workspace 内基于已有同意的研究 DB 提供只读 MCP 工具，仅允许固定公开 Bilibili 端点与 Tumblr RSS；独立 SQLite journal 先预留 HTTP 配额再请求，并返回带标签的缓存回执。
- **不能/边界**：依赖精确 mcp 1.x（mcp.server.fastmcp.FastMCP），当前环境 mcp 2.x 已改名 MCPServer 导致导入失败；不读凭据、不抓任意 URL、不访问浏览器会话；阻塞 stdio 循环不可直接作为脚本 LIVE。
- **正确用法**（无 CLI，须以 Python 导入调用；从源码导出函数得出）：
  ```powershell
  python -B -X utf8 "$A\receipts\E_misc_and_domestic_vertical\audit_lib_checks.py" social_mcp "$S" "$R\runs\47_social_mcp"
  ```
  实际库入口：`create_server(workspace, receipts, max_http)（MCP stdio 服务，官方 mcp==1.26.0）`；审计用最小合成正向/边界夹具验证导入与解析，不启动 stdio 阻塞循环。
- **当前实测**：`IMPORT/OFFLINE_TEST`；`2026-12-27T17:05:31+08:00`；exit=1，compile=true，elapsed=2.99s；审计方法：MCP stdio 服务：py_compile + 导入/create_server/工具清单，不启动阻塞 stdio 循环；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/47_social_mcp/receipt.json`。
  - stdout 关键输出：{"mode": "social_mcp", "imported": false, "error_type": "ModuleNotFoundError", "error": "No module named 'mcp.server.fastmcp'. This is mcp 2.x, where FastMCP was renamed to MCPServer (from mcp.server.mcpserver import MCPServer) and other APIs changed; see the migration guide at https://py.sdk.modelcontextprotocol.io/v2/migration/#fastmcp-renamed-to-mcpserver or pin 'mcp<2' to keep running v1 code."}
  - artifacts：无（相对于 `runs/47_social_mcp/`）。
- **常见误判**：把 ModuleNotFoundError 当业务数据为空；以为它支持任意 URL 或写操作；用 mcp 2.x 仍期待旧导入路径。
- **依赖**：mcp==1.26.0 FastMCP + research_social_search/research_social_content/research_public_text/research_visible_* 等本地模块 + SQLite journal。
- **建议组合**：与 48/49/06 可见导出解析器、47 自身 journal 配合；如需在当前 mcp 2.x 运行须固定 mcp<2 环境。

## scripts/adapters/misc/research_visible_domestic.py

- **类型**：纯解析库 / 微博、抖音正常浏览器可见导出（无 CLI）
- **能做什么**：parse_weibo_visible/parse_douyin_visible/parse_domestic_visible/parse_domestic_json 校验显式提供的身份与采集一致性并规范化；对不支持的空结构抛 ValueError。
- **不能/边界**：纯标准库、零 I/O 与推断；不证明浏览器确实被观察、不读媒体、不核验指控、不判立场。
- **正确用法**（无 CLI，须以 Python 导入调用；从源码导出函数得出）：
  ```powershell
  python -B -X utf8 "$A\receipts\E_misc_and_domestic_vertical\audit_lib_checks.py" visible_domestic "$S" "$R\runs\48_visible_domestic"
  ```
  实际库入口：`parse_weibo_visible(...) / parse_douyin_visible(...) / parse_domestic_visible(...) / parse_domestic_json(...)`；审计用最小合成正向/边界夹具验证导入与解析，不启动 stdio 阻塞循环。
- **当前实测**：`IMPORT/OFFLINE_TEST`；`2026-12-27T17:05:34+08:00`；exit=0，compile=true，elapsed=0.26s；审计方法：无 CLI：py_compile + 导入 + 小函数/边界验证；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/48_visible_domestic/receipt.json`。
  - stdout 关键输出：{"mode": "visible_domestic", "imported": true, "exports": ["parse_weibo_visible", "parse_douyin_visible", "parse_domestic_visible", "parse_domestic_json"], "invalid_empty": "ValueError: Unsupported visible domestic schema"}
  - artifacts：无（相对于 `runs/48_visible_domestic/`）。
- **常见误判**：以为它能抓微博/抖音；把解析成功当真实性或全量证明；把 ValueError 当数据为空的正常返回。
- **依赖**：仅标准库 datetime/json/re/unicodedata/urllib.parse；无 CLI，需导入调用。
- **建议组合**：与 49 visible_social、06 visible_tieba 组成可见导出解析族；输出可入 46 社会比较审计或 47 MCP。

## scripts/adapters/misc/research_visible_social.py

- **类型**：纯解析库 / X、TikTok、小红书等正常浏览器可见导出（无 CLI）
- **能做什么**：parse_x_visible/parse_tiktok_visible/parse_xiaohongshu_visible/parse_visible_social/parse_visible_json 校验 URL/作者/ID 一致性并分发到 48/06 解析器；对非法空结构抛 ValueError。
- **不能/边界**：纯标准库、无网络与隐藏状态；源 JSON 是不可信材料，不能证明调用方真的观察过页面；不读媒体或判立场。
- **正确用法**（无 CLI，须以 Python 导入调用；从源码导出函数得出）：
  ```powershell
  python -B -X utf8 "$A\receipts\E_misc_and_domestic_vertical\audit_lib_checks.py" visible_social "$S" "$R\runs\49_visible_social"
  ```
  实际库入口：`parse_x_visible(...) / parse_tiktok_visible(...) / parse_xiaohongshu_visible(...) / parse_visible_social(...) / parse_visible_json(...)`；审计用最小合成正向/边界夹具验证导入与解析，不启动 stdio 阻塞循环。
- **当前实测**：`IMPORT/OFFLINE_TEST`；`2026-12-27T17:05:34+08:00`；exit=0，compile=true，elapsed=0.42s；审计方法：无 CLI：py_compile + 导入 + 小函数/边界验证；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/49_visible_social/receipt.json`。
  - stdout 关键输出：{"mode": "visible_social", "imported": true, "exports": ["parse_x_visible", "parse_tiktok_visible", "parse_xiaohongshu_visible", "parse_visible_social", "parse_visible_json"], "invalid_empty": "ValueError: Unsupported visible export schema; no platform content was inferred"}
  - artifacts：无（相对于 `runs/49_visible_social/`）。
- **常见误判**：把解析成功当浏览器证据；把多平台分发当自动抓取；忽略空输入会抛 ValueError 而非静默返回。
- **依赖**：标准库 + research_visible_domestic + research_visible_tieba。
- **建议组合**：与 48/06 构成完整可见导出解析层；供 47 social_mcp、46 社会比较审计复用。

## scripts/adapters/misc/research_wayback.py

- **类型**：历史取证 / Wayback Machine 快照索引
- **能做什么**：按 --url 查询 CDX 快照（--max-snapshots/--only-ok/--fetch-newest/--proxy/--timeout），输出快照数量、最早/最新时间戳与可选正文，带 SHA-256 回执。
- **不能/边界**：只适合普通网页；社交时间线实测多为 302 或 418 反爬捕获，无法恢复帖子；Wayback TLS 在本机常需代理且不稳定，脚本内置重试；body_chars=0 表示仅索引未拉正文。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_wayback.py" --url example.com --output-dir "$R\runs\50_wayback\out" --max-snapshots 5 --timeout 10
  ```
  CLI 参数：--url [page URL (or bare host/path)]（必填）；--output-dir（必填）；--proxy [default='']；--max-snapshots [default=2000]；--only-ok [default=True; only snapshots archived with status 200]；--fetch-newest [also download the newest snapshot body]；--timeout [default=60]。
- **当前实测**：`LIVE`；`2026-12-27T17:05:35+08:00`；exit=0，compile=true，elapsed=2.85s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/50_wayback/receipt.json`。
  - stdout 关键输出：{"schema": "research-wayback-snapshots-v1", "status": "ok", "stop_reason": "OK", "target": "example.com", "snapshots_found": 5, "earliest": "20020120142510", "latest": "20100730171721", "body_chars": 0}
  - artifacts：`out/wayback-result.json`（相对于 `runs/50_wayback/`）。
- **常见误判**：把 snapshots_found=5 当已取得历史正文；以为可恢复微博/社交帖；把 body_chars=0 当快照无内容。
- **依赖**：标准库 urllib/json/re/time/hashlib；建议 --proxy 指向稳定出口。
- **建议组合**：与 16 域名侦察、41 学术检索组成历史/外部证据；配合 11 egress_manager 改善连通性。

## scripts/adapters/misc/research_wmn.py

- **类型**：OSINT / What's My Name 691 站内容标记用户名探测
- **能做什么**：直接读取 260 KB 的 wmn-data.json（无 Go 二进制），按 e_string 内容标记而非状态码检查用户名，支持 --category/--limit/--workers/--budget/--check。
- **不能/边界**：数据-only 数据集，站点随时间的标记有效性需人工核验；sites_in_dataset=1 时样本极小；无账号返回 EMPTY/exit 2；不证明同一自然人。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_wmn.py" --username torvalds --limit 1 --timeout 5 --budget 15 --output-dir "$R\runs\51_wmn\out"
  ```
  CLI 参数：--username（必填）；--output-dir（必填）；--data [path to wmn-data.json]；--category [default=''; only sites in this cat, e.g. social]；--limit [default=0; cap the site count (0 = all)]；--workers [default=16]；--timeout [default=12]；--proxy [default='']；--budget [default=420]；--check。
- **当前实测**：`LIVE`；`2026-12-27T17:05:38+08:00`；exit=2，compile=true，elapsed=1.01s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/51_wmn/receipt.json`。
  - stdout 关键输出：{"schema": "research-wmn-osint-v1", "status": "empty", "stop_reason": "EMPTY", "sites_in_dataset": 1, "sites_attempted": 1, "rows_returned": 0, "elapsed_seconds": 0.5}
  - artifacts：`out/wmn-result.json`（相对于 `runs/51_wmn/`）。
- **常见误判**：把 EMPTY 当“用户名不存在”；把单站点试跑当全 691 站结论；把内容标记命中当身份确证。
- **依赖**：标准库 urllib/concurrent.futures/ssl/json + 本地 wmn-data.json。
- **建议组合**：与 27 maigret、43 sherlock 交叉验证（可补回 200 泛页漏报的 Twitter/Facebook/Pinterest）。

## scripts/adapters/misc/research_writing_packet.py

- **类型**：冻结工具 / 写作输入打包（UTF-8 冻结，绝不外发）
- **能做什么**：按 --spec（含 mode/contract_position/contract/outline/materials/units）把显式选中的写作输入拼装为 --output 的 UTF-8 文本，并输出 packet.utf8.freeze.json 记录 chars_lf、sha256_lf、fnv1a_utf16 与 unit_ids。
- **不能/边界**：纯本地，无网络/模型/语义或输出质量认证；只冻结输入，不生成研究结论；mode=source-driven 与 reference_mode=none 决定参考材料处理。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_writing_packet.py" --spec "$R\fixtures\writing-packet\spec.json" --output "$R\runs\52_writing_packet\packet.utf8.txt"
  ```
  CLI 参数：--spec（必填）；--output（必填）。
- **当前实测**：`LIVE`；`2026-12-27T17:05:39+08:00`；exit=0，compile=true，elapsed=0.32s；审计方法：CLI 真实最小调用；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/52_writing_packet/receipt.json`。
  - stdout 关键输出：{ "schema": "research-writing-packet-v1", "mode": "source-driven", "reference_mode": "none", "contract_position": "first", "unit_ids": [ "U1" ], "characters_lf": 161, "utf16_code_units": 161, "sha256_lf": "c0dcd73a409c238dfac50d180912a5dbc11df183b47c2d2e5f1287aa1b360aab", "fnv1a_utf16": "4697b8a7", "scope": "Selected input assembly only; no semantic or output-quality certification" }
  - artifacts：`packet.utf8.freeze.json`, `packet.utf8.txt`（相对于 `runs/52_writing_packet/`）。
- **常见误判**：把冻结包当已核验稿件；把 sha256_lf 当语义一致性证明；误以为会自动调用 17/37 写入器。
- **依赖**：仅标准库 argparse/hashlib/json/pathlib。
- **建议组合**：作为 17/24/35/36/37 等写入器的 --prompt 输入，并可由 14/15 做写入与覆盖核对。

## scripts/adapters/misc/research_zocialcomment_comments.py

- **类型**：Adapter / ZocialComment 公开访客导出评论样本（默认 plan）
- **能做什么**：调用站点公开表单的 /api/guest-export/count、start-free、{token}、{token}/download 四个端点，仅在 --send 时执行一次匿名访客导出；默认只输出计划与 credential_handling 声明。
- **不能/边界**：免费样本受服务端限制（实测 100 行），从不声称完整线程；平台计数只是 hint；无登录/Cookie/邮箱/支付；poll-attempts/poll-interval 决定等待。
- **正确用法**（从源码 argparse 得出，以下为实测最小命令；方括号为可选参数）：
  ```powershell
  python -X utf8 "$S\adapters\misc\research_zocialcomment_comments.py" --url https://x.com/torvalds/status/1585341984679469056 --platform x --output-dir "$R\runs\53_zocialcomment\out"
  ```
  CLI 参数：--url（必填）；--output-dir（必填）；--platform；--proxy；--timeout [default=120]；--poll-attempts [default=12]；--poll-interval [default=5]；--send。
- **当前实测**：`OFFLINE_TEST`；`2026-12-27T17:05:39+08:00`；exit=0，compile=true，elapsed=0.35s；审计方法：CLI 默认 plan；未传 --send；回执：`_adapter-audit/receipts/E_misc_and_domestic_vertical/runs/53_zocialcomment/receipt.json`。
  - stdout 关键输出：{"schema": "research-zocialcomment-comments-v1", "status": "planned", "service": "zocialcomment_public_guest_export", "platform": "x", "url": "https://x.com/torvalds/status/1585341984679469056", "network_calls": 0, "endpoints": ["/api/guest-export/count", "/api/guest-export/start-free", "/api/guest-export/{token}", "/api/guest-export/{token}/download"], "credential_handling": {"user_cookie_read": false, "login_state_read": false, "email_sent": false, "payment_used": false}, "note": "Add --send to perform one anonymous guest export; free sample is bounded."}
  - artifacts：无（相对于 `runs/53_zocialcomment/`）。
- **常见误判**：把 status=planned 当已拿到评论；把 100 行样本当完整线程；把 --send 与登录/付费混淆。
- **依赖**：标准库 urllib/re/hashlib/json/time；无需凭据。
- **建议组合**：与 09 携程、03 百度地图评论同属公开评论样本层；审计保持默认 plan，不触发 --send。
