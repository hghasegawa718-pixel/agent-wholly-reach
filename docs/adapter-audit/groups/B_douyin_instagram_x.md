# B_douyin_instagram_x：DRL 只读适配器审计报告

审计范围：`C:\Users\hghas\.codex\skills\deep-research-loop\scripts` 下清单 `groups/B_douyin_instagram_x.txt` 的 48 个脚本（Douyin 14、Instagram 18、X 16）。只读审计，未改动 DRL/AWR 仓库文件；未登录、未付费、未下载音视频正片。所有时间均为 Asia/Shanghai ISO 8601（`+08:00`）。

本报告直接整理 `_adapter-audit/receipts/B_douyin_instagram_x/` 中当前这一轮（2026-12-27T17:03–17:23+08:00）的实测回执与源码，不引用任何历史案例，也不重复跑已成功的验证。回执生成脚本为 `receipts/B_douyin_instagram_x/_validate.py`；其完整运行日志为 `_meta_run.log`（UTF-16LE），逐脚本元数据索引为 `_meta_index.json` / `_runtime_index.json`，LIVE/OFFLINE 产物在 `artifacts/<slug>/<test_id>/`。

复现公共变量（下文命令沿用）：

```powershell
$S='C:\Users\hghas\.codex\skills\deep-research-loop\scripts'
$R='C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\B_douyin_instagram_x'
$OUT="$R\artifacts\manual"
$env:PYTHONUTF8='1'; $env:PYTHONDONTWRITEBYTECODE='1'
```

公共基线回执（48/48）：

- **COMPILE**：48/48 `OK`，`2026-12-27T17:03:01+08:00`–`2026-12-27T17:04:25+08:00`；47 个 `.py` 用 `python.exe -X utf8 -c "import pathlib,sys; p=pathlib.Path(sys.argv[1]); compile(p.read_bytes(),str(p),'exec'); print('COMPILE_OK',p.name)" <script>`，`.mjs` 用 `C:\nvm4w\nodejs\node.EXE --check <script>`。回执 `_adapter-audit/receipts/B_douyin_instagram_x/<slug>/_compile.json`。
- **IMPORT**：47/47 `.py` `OK`，`2026-12-27T17:03:01+08:00`–`2026-12-27T17:04:25+08:00`；精确命令 `python.exe -X utf8 -c "import importlib.util,sys,pathlib; p=pathlib.Path(sys.argv[1]); sys.path.insert(0,str(p.parent)); sp=importlib.util.spec_from_file_location('audit_import_'+p.stem,p); m=importlib.util.module_from_spec(sp); sys.modules[sp.name]=m; sp.loader.exec_module(m); print('IMPORT_OK',p.name,m.__name__)" <script>`。回执 `<slug>/_import.json`。
- **CLI_HELP**：47/47 `.py` `OK`，`2026-12-27T17:03:02+08:00`–`2026-12-27T17:04:27+08:00`；精确命令 `python.exe -X utf8 <script> --help`。回执 `<slug>/_help.json`。

下文每节“当前实测”先给该脚本专属的 LIVE/OFFLINE_TEST 精确命令、时间、status 与输出，再以 `CLI_HELP / IMPORT / COMPILE` 标注公共基线（时间取该脚本 `<slug>/_help.json` 等的 `started_at`），并列出全部回执路径。**`CLI_HELP/IMPORT/COMPILE` 成功只证明 CLI 与模块可加载，不证明上游业务成功。**本轮 LIVE 的统一匿名验证样本：Douyin 视频 `7694940173372575014`（央视新闻，评论 `total_hint=106`）、Instagram 帖子 `DfajF1zvsbl`、X 账号 `OpenAI` / 帖子 `20`；本地代理 `http://127.0.0.1:7890`；`PYTHONDONTWRITEBYTECODE=1` 保证 DRL 目录不写 `.pyc`。

---

## scripts/adapters/douyin/research_douyin_abogus.py

- **类型**：adapter / 离线优先的 Douyin `a_bogus` 签名器 + 深翻页评论适配器（默认 plan-only）。
- **能做什么**：用本地生成的匿名访客字段派生 `a_bogus` 签名，生成 `/comment/list/` 翻页计划；带 `--send` 时经匿名浏览器桥抓取签名后的公开评论列表；写 `plan.json`、`signed-urls.json`，以及发送后的评论回执。帮助文本声称曾用 cursor 0..80 取回 91 条唯一真实根评论（历史说明，非本轮实测）。
- **不能/边界**：默认不发网络请求，必须显式 `--send`；`/comment/list/reply/` 即使签名正确也返回 0 字节，子回复仅保留内嵌样本（`complete=false`）；不读用户 Cookie/登录态/资料，不解验证码、不轮换身份、不自动重试。
- **正确用法**（`--video`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\douyin\research_douyin_abogus.py" --video 7694940173372575014 --max-pages 1 --count 5 --output-dir "$OUT\abogus_plan"
  # 真正抓取再加 --send
  ```
- **当前实测**：`OFFLINE_TEST OK`，`2026-12-27T17:18:55+08:00`（0.769s）；精确命令 `python.exe -X utf8 "$S\adapters\douyin\research_douyin_abogus.py" --video 7694940173372575014 --max-pages 1 --count 5 --output-dir "$R\artifacts\douyin__research_douyin_abogus\plan"`；关键输出 `{"mode": "plan", "page_count": 1, "output_dir": "...\\artifacts\\douyin__research_douyin_abogus\\plan"}`；落盘 `plan.json`、`signed-urls.json`（1122 字节）。`CLI_HELP 2026-12-27T17:03:02+08:00` / `IMPORT 2026-12-27T17:03:01+08:00` / `COMPILE 2026-12-27T17:03:01+08:00` 均 `OK`。回执：`_adapter-audit/receipts/B_douyin_instagram_x/douyin__research_douyin_abogus/plan.json`、`_help.json`、`_import.json`、`_compile.json`，产物 `artifacts/douyin__research_douyin_abogus/plan/plan.json`、`signed-urls.json`。
- **常见误判**：把 plan 模式当成已经抓到评论；把帮助文本里的历史验证数字当本轮实测；以为它能读完整子回复树；误以为 `--send` 可绕开回复端点 0 字节边界。
- **依赖**：Python 标准库 + 本目录 `_paths`、`_safe_extract`；调用匿名浏览器桥（`assets/browser-bridge/pw.mjs`、Node/Playwright，可能解包到用户缓存）；`requests`。
- **建议组合**：先 plan 检查签名 URL，再 `--send` 与 `research_douyin_comments.py` 双窗口对照；子回复改走 `research_douyin_child_replies_sfkj.py` / `research_douyin_complete_reply_tree.py`。

## scripts/adapters/douyin/research_douyin_browser_api.py

- **类型**：adapter / 同源页面自身 fetch 读取 Douyin 公开评论。
- **能做什么**：临时无头浏览器打开公开视频页，由 `douyin.com` 页面内 JS 使用站点自身会话与请求上下文调用公开 comment-list 接口；输出 `douyin-browser-api-result.json`，含 `comments_returned`、`replies_returned`、`total_hint`、`complete=false` 及桥 stdout/stderr。
- **不能/边界**：不读取、导出、复用任何 Cookie/token/登录态/浏览器资料；不声称独立 reply 端点可用，回复仅为有界内嵌样本；`--pages`/`--count` 受站点原生页大小约束。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\douyin\research_douyin_browser_api.py" --url https://www.douyin.com/video/7694940173372575014 --pages 1 --count 5 --wait-ms 1000 --timeout 30000 --proxy http://127.0.0.1:7890 --output-dir "$OUT\browser_api"
  ```
- **当前实测**：`LIVE OK`，`2026-12-27T17:18:56+08:00`（13.125s）；精确命令同推荐（`--output-dir "$R\artifacts\douyin__research_douyin_browser_api\live"`）；关键输出 `{"schema": "research-douyin-browser-api-v1", "status": "ok", "video_id": "7694940173372575014", "comments_returned": 5, "replies_returned": 0, "total_hint": 106, "complete": false}`。`CLI_HELP 2026-12-27T17:03:03+08:00` / `IMPORT 2026-12-27T17:03:02+08:00` / `COMPILE 2026-12-27T17:03:02+08:00` 均 `OK`。回执：`_adapter-audit/receipts/B_douyin_instagram_x/douyin__research_douyin_browser_api/live.json` 及 `_help.json`、`_import.json`、`_compile.json`；产物 `artifacts/douyin__research_douyin_browser_api/live/douyin-browser-api-result.json`。
- **常见误判**：把 `total_hint=106` 当实际抓到 106 条；把 `replies_returned=0` 解读为“视频没有回复”；以为它是原生独立回复 API；把“页面自身会话”误当成“读取了用户 Cookie”。
- **依赖**：标准库 + `_paths`、`research_xhs_browser`；Node/Playwright 匿名浏览器桥；`requests`。
- **建议组合**：与 `research_douyin_comments.py`（双源合并文本）和 `research_douyin_native_scroll.py`（页面签名流）互为对照；回复树用 v2 签名家族。

## scripts/adapters/douyin/research_douyin_child_replies_sfkj.py

- **类型**：adapter / 单根子回复分页（keyless 公共 sfkj `a_bogus` 签名 v2 web reply 端点）。
- **能做什么**：针对给定 `--video-id` + `--comment-id`，本地合成匿名访客字段、签名 v2 `/comment/list/reply/` 并在新匿名浏览器上下文取回一页；输出 `douyin-child-replies-result.json`、`browser-fetch.json`、`signer-response.json`，含 `service_status_code`、`total_hint`、`item_count`、`page_complete`。
- **不能/边界**：每次只取一页/一个根；不读用户 Cookie/token/资料，不解验证码、不轮换身份、不自动重试；旧 v1 reply 端点空 body 问题不在本脚本解决范围，整体结果仍标 `complete=false`。
- **正确用法**（`--video-id`、`--comment-id`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\douyin\research_douyin_child_replies_sfkj.py" --video-id 7694940173372575014 --comment-id 7694942048407601939 --cursor 0 --count 5 --max-items 20 --timeout 15 --output-dir "$OUT\child_sfkj"
  ```
- **当前实测**：`LIVE OK`，`2026-12-27T17:18:26+08:00`（14.031s）；精确命令同推荐（`--output-dir "$R\artifacts\douyin__research_douyin_child_replies_sfkj\live"`）；关键输出 `{"schema": "research-douyin-child-replies-sfkj-v1", "service_status_code": 0, "total_hint": 1, "item_count": 1, "page_complete": true, "complete": false}`。`CLI_HELP 2026-12-27T17:03:05+08:00` / `IMPORT 2026-12-27T17:03:03+08:00` / `COMPILE 2026-12-27T17:03:03+08:00` 均 `OK`。回执：`_adapter-audit/receipts/B_douyin_instagram_x/douyin__research_douyin_child_replies_sfkj/live.json` 及元数据回执；产物 `artifacts/douyin__research_douyin_child_replies_sfkj/live/`。
- **常见误判**：`page_complete=true` 不等于整棵树完整（顶层 `complete=false`）；把 `item_count=1` 当评论量上限；误把 v2 成功推广到 v1 端点；忽略 `--comment-id` 必须是根评论 cid 而非子回复 cid。
- **依赖**：`requests` + 本目录 `research_douyin_abogus` 的签名组件 + `_paths` + 匿名浏览器桥。
- **建议组合**：是 `research_douyin_reply_tree_sfkj.py` 与 `research_douyin_complete_reply_tree.py` 的底层单页工具；根 cid 从 `research_douyin_comments.py` 获取。

## scripts/adapters/douyin/research_douyin_comments.py

- **类型**：adapter / Douyin 公开根评论窗口核心（网页 comment-list + 旧 H5 文本双源按 cid 合并）。
- **能做什么**：解析视频 URL/数字 ID；匿名浏览器同时读取结构化游标接口与旧 H5 可读中文文本，按评论 id 合并；输出 `douyin-comments-result.json`、`legacy-comments.json`、`web-comments-raw.txt`、`browser-bridge-stdout.json`，含 `status`、`comments[]`、`pagination.total_hint/has_more/cursor`、`replies="not_read"`、`complete=false`。游标返回给下一窗口 `--cursor`。
- **不能/边界**：`--count` 仅 1–50/窗口，窗口可重叠且单次返回可能大于请求数；`total_hint` 是平台提示而非唯一可检索总数；只取根评论 + 内嵌回复预览，不读完整回复树；需要 AWR 浏览器桥（Node/Playwright），缺失会报错而非返回空成功；真正 0 评论视频返回 `no_comments/empty` 不代表工具损坏；Douyin 关键词搜索是另一个登录门禁端点（`status_code=2483`）。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\douyin\research_douyin_comments.py" --url https://www.douyin.com/video/7694940173372575014 --cursor 0 --count 50 --timeout 80 --proxy http://127.0.0.1:7890 --output-dir "$OUT\comments_cursor0"
  # 续页：取上一份 pagination.cursor，例如 --cursor 10
  ```
- **当前实测**：`LIVE OK` ×2 + 一次 `TIMEOUT`（挂起即终止）。
  1) `2026-12-27T17:16:52+08:00`（20.301s）：`python.exe -X utf8 "$S\adapters\douyin\research_douyin_comments.py" --url https://www.douyin.com/video/7694940173372575014 --cursor 0 --count 10 --timeout 20 --proxy http://127.0.0.1:7890 --output-dir "$R\artifacts\douyin__research_douyin_comments\live"`，`status=OK`，输出 `{"schema": "research-douyin-comments-v1", "status": "ok", "returned": 10, "total_hint": 106, "replies": "not_read"}`；产物 `pagination={"total_hint":106,"has_more":1,"cursor":10,"returned":10,"complete":false}`，确有多条中文真实评论（如 `7694942048407601939`「这束光！赋予了灵魂[赞]」）。
  2) `2026-12-27T17:18:11+08:00`（14.884s）：同命令改 `--cursor 10`、输出目录 `live_cursor10`，`status=OK`，`{"returned": 19, "total_hint": 106, "replies": "not_read"}`，`pagination.cursor=20,has_more=1`。**这证实 `--cursor` 是真实可用的游标推进，不是死参数。**
  3) `2026-12-27T17:15:21+08:00`（61.206s，`--timeout 30`）：`status=TIMEOUT`，`subprocess.TimeoutExpired: Command '[...\\assets\\browser-bridge\\pw.mjs]' timed out after 60 seconds`（桥外层 `args.timeout * 2`）；随后提高外部预算/降低窗口即成功，说明这是桥启动超时而非能力缺失。
  `CLI_HELP 2026-12-27T17:03:07+08:00` / `IMPORT 2026-12-27T17:03:06+08:00` / `COMPILE 2026-12-27T17:03:06+08:00` 均 `OK`。回执：`_adapter-audit/receipts/B_douyin_instagram_x/douyin__research_douyin_comments/live.json`、`live_cursor10.json`、`live_timeout_inner60.json` 与元数据回执；产物 `artifacts/douyin__research_douyin_comments/live/`、`live_cursor10/`。
- **常见误判**：把 0 评论样本判死工具（帮助文本明确要求用有评论的公开视频如 `7694940173372575014` 验证，本轮实测有 106 提示、真实中文评论）；把 `TIMEOUT` 当功能不可用（需保证桥 2×timeout 的预算）；把 `returned=19 > count=10` 当成 bug（双源合并与窗口重叠）；把 `total_hint=106` 当全量保证；以 `replies="not_read"` 断言无回复。
- **依赖**：标准库 + `_paths`、`research_douyin_video`、`requests`；Node/Playwright 匿名浏览器桥。
- **建议组合**：**多页自动续页用 `research_douyin_comments_pages.py`**（它内部正是以 `--cursor` 逐页调用本脚本并合并；本轮 `--count 5 --max-pages 1` 实测 10 条唯一评论、`cursor_next=5`，与手动 `--cursor 0` / `--cursor 10` 的结果共同证明游标组合有效，窗口可重叠，应按 cid 去重）；根 cid 交子回复家族，详情交 `research_douyin_detail.py`。

## scripts/adapters/douyin/research_douyin_comments_pages.py

- **类型**：tool / Douyin 多窗口评论自动翻页与合并器（包装 `research_douyin_comments.py`）。
- **能做什么**：以 `cursor=0` 起逐页调用上一层脚本，传 `--cursor`/`--count`/`--timeout`，按 cid 去重合并；写 `douyin-comments-pages-result.json` 与每页子目录 `page_<n>_cursor_<c>/douyin-comments-result.json`；遇 `has_more=0`、游标缺失/不推进、空页或 `--max-pages` 停止，记录 `stop_reason`。
- **不能/边界**：不传 `--proxy` 给子脚本（环境代理需另行配置）；不读子回复；`--count` 内部夹取 1–50；窗口重叠导致 `unique_comments` 可能低于 `total_hint`；`complete=false` 恒定；与 `research_douyin_comments.py` 的 `--cursor` 手动模式是同一游标协议，不是另一套 API。
- **正确用法**（`--url`、`--output-dir` 必填；`--count` 1–50、`--max-pages` 默认 6、`--timeout` 默认 75）：
  ```powershell
  python -B -X utf8 "$S\adapters\douyin\research_douyin_comments_pages.py" --url https://www.douyin.com/video/7694940173372575014 --count 50 --max-pages 3 --timeout 80 --output-dir "$OUT\comments_pages"
  ```
- **当前实测**：`LIVE OK`，`2026-12-27T17:19:10+08:00`（18.284s）；精确命令 `python.exe -X utf8 "$S\adapters\douyin\research_douyin_comments_pages.py" --url https://www.douyin.com/video/7694940173372575014 --count 5 --max-pages 1 --timeout 20 --output-dir "$R\artifacts\douyin__research_douyin_comments_pages\live"`；关键输出 `{"schema": "research-douyin-comments-pages-v1", "status": "ok", "pages_fetched": 1, "unique_comments": 10, "total_hint": 106, "stop_reason": "MAX_PAGES"}`；`pages[0]={"cursor_in":0,"returned":10,"new_unique":10,"has_more":1,"cursor_next":5}`，`comments` 含 10 条真实中文评论。`CLI_HELP 2026-12-27T17:03:08+08:00` / `IMPORT 2026-12-27T17:03:07+08:00` / `COMPILE 2026-12-27T17:03:07+08:00` 均 `OK`。回执：`_adapter-audit/receipts/B_douyin_instagram_x/douyin__research_douyin_comments_pages/live.json` 与元数据回执；产物 `artifacts/douyin__research_douyin_comments_pages/live/douyin-comments-pages-result.json`、`page_1_cursor_0/`。
- **常见误判**：把 `--count 5` 当返回 5 条（实测返回 10 条、去重后 10 条）；把 `stop_reason=MAX_PAGES` 当抓取结束或 `has_more=0`；以为它读子回复；把 `total_hint=106` 当最终唯一数；忽略单层超时会致 `status=partial/failed`。
- **依赖**：Python 标准库 + 同目录 `research_douyin_comments.py`（由其间接依赖 Node/Playwright 浏览器桥）。
- **建议组合**：这是 `research_douyin_comments.py --cursor/--count` 的推荐多页封装；与手动 `live`（cursor 0→10）和 `live_cursor10`（cursor 10→20）对照可确认 `cursor_next=5/10/20` 正常推进且窗口重叠需按 cid 去重；拿到根 cid 后接 `research_douyin_reply_tree_sfkj.py` 或 `research_douyin_complete_reply_tree.py`。

## scripts/adapters/douyin/research_douyin_complete_reply_tree.py

- **类型**：adapter / 基于 v2 web reply 端点重建完整 Douyin 根回复子树。
- **能做什么**：读取有界数量根评论，逐个通过已封装 keyless 签名器取该根的完整嵌套子树，按 `reply_to_reply_id` 重建父子边，并以 `comment_reply_total` 校验每根覆盖；输出 `douyin-complete-reply-tree-result.json` 及每根 `root-<cid>/` 证据；可输出 `complete=true`（按根覆盖核验）。
- **不能/边界**：`--max-roots` 限制根数量，未覆盖的根不算；不读用户 Cookie/token/资料，不绕验证码、不轮换身份、不自动重试；只证明被取到的根的子树覆盖，不能宣称整视频所有评论/回复完整。
- **正确用法**（`--video-id`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\douyin\research_douyin_complete_reply_tree.py" --video-id 7694940173372575014 --max-roots 1 --timeout 20 --output-dir "$OUT\complete_reply_tree"
  ```
- **当前实测**：`LIVE OK`，`2026-12-27T17:19:34+08:00`（27.135s）；精确命令同推荐（`--output-dir "$R\artifacts\douyin__research_douyin_complete_reply_tree\live"`）；关键输出 `{"schema": "research-douyin-complete-reply-tree-v1", "status": "ok", "summary": {"roots_fetched": 1, "hinted_replies": 1, "nodes_rebuilt": 1, "roots_fully_covered": 1, "max_depth": 1, "orphan_nodes": 0}, "complete": true}`，结果 SHA-256 `e35177d0ccae71dc8d09f0b03db4a4b3f76c517f982a051d8e06cd2d85296b8c`。`CLI_HELP 2026-12-27T17:03:09+08:00` / `IMPORT 2026-12-27T17:03:08+08:00` / `COMPILE 2026-12-27T17:03:08+08:00` 均 `OK`。回执：`_adapter-audit/receipts/B_douyin_instagram_x/douyin__research_douyin_complete_reply_tree/live.json` 及元数据回执；产物 `artifacts/douyin__research_douyin_complete_reply_tree/live/`。
- **常见误判**：把 `complete=true` 当成整视频所有回复完整（条件仅针对 `--max-roots` 覆盖的根与 `comment_reply_total`）；把子回复 cid 当新根继续请求（v2 响应已含全子树，`reply_to_reply_id` 指明父子）；忽略 `roots_fully_covered` 与 `orphan_nodes` 的核验作用；把旧 v1 空 body 结论套用到 v2。
- **依赖**：标准库 + `_paths` + `research_douyin_abogus`、`research_douyin_child_replies_sfkj` 签名逻辑 + 浏览器桥。
- **建议组合**：先由 `research_douyin_comments.py` / `comments_pages.py` 选根，再用本脚本按根重建；与 `research_douyin_reply_tree_sfkj.py`（孙节点逐次探测）对照可区分“子树一次返回”与“逐层探测”的证据强度。

## scripts/adapters/douyin/research_douyin_detail.py

- **类型**：adapter / 匿名 Douyin 视频/笔记详情文本（CloakBrowser + iesdouyin 分享路由回退）。
- **能做什么**：按 `--url` 或 `--id`/`--kind` 读取公开视频/笔记的标题描述、作者、作者统计（粉丝/获赞总数）与发布时间；默认先走 `iesdouyin_share_router` 轻量路由（`--no-share` 可禁用），输出 `douyin-detail-result.json`。
- **不能/边界**：不声称读取完整评论（评论仍受「登录后查看更多评论」限制）；`--wait-ms`/`--timeout` 影响浏览器渲染等待；某些页面可能需 CloakBrowser 隐身渲染。
- **正确用法**（`--output-dir` 必填，`--url` 或 `--id` 至少一个；`--kind {video,note}`）：
  ```powershell
  python -B -X utf8 "$S\adapters\douyin\research_douyin_detail.py" --id 7694940173372575014 --kind video --wait-ms 1000 --timeout 20 --output-dir "$OUT\detail"
  ```
- **当前实测**：`LIVE OK`，`2026-12-27T17:19:28+08:00`（1.452s）；精确命令同推荐（`--output-dir "$R\artifacts\douyin__research_douyin_detail\live"`）；关键输出 `{"schema": "research-douyin-detail-v1", "status": "ok", "method": "iesdouyin_share_router", "id": "7694940173372575014", "author": "央视新闻", "publish_time": "2026-10-10 15:37:57"}`。`CLI_HELP 2026-12-27T17:03:11+08:00` / `IMPORT 2026-12-27T17:03:11+08:00` / `COMPILE 2026-12-27T17:03:11+08:00` 均 `OK`。回执：`_adapter-audit/receipts/B_douyin_instagram_x/douyin__research_douyin_detail/live.json` 及元数据回执；产物 `artifacts/douyin__research_douyin_detail/live/douyin-detail-result.json`。
- **常见误判**：把详情读取成功当成评论可读；把 `method=iesdouyin_share_router` 当成浏览器渲染结果；以为 `--no-share` 只影响缓存；把作者获赞总数当该视频点赞数。
- **依赖**：标准库 + `requests` + CloakBrowser/隐身浏览器栈（按需）。
- **建议组合**：先用本脚本确认视频作者/发布时间与 ID 有效，再交给 `research_douyin_comments.py` / `comments_pages.py` 及回复树脚本。

## scripts/adapters/douyin/research_douyin_native_scroll.py

- **类型**：adapter / 页面自身签名请求流 + 原生滚动捕获 Douyin 评论。
- **能做什么**：临时非持久浏览器加载公开视频页并滚动站点路由容器，记录页面自发 signed `comment/list` 请求 URL/状态/公开响应体；保留内嵌回复；输出 `douyin-native-scroll-raw.json`、`douyin-native-scroll-result.json`（`pages_read`、`comments_returned`、`comment_count_hint`、`login_cover_present`、`complete=false`）。
- **不能/边界**：不读 Cookie/token/登录态/资料；观察到回复展开按钮但因匿名登录遮罩不点击，回复仅内嵌样本；`--steps` 控制滚动步数，结果有界。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\douyin\research_douyin_native_scroll.py" --url https://www.douyin.com/video/7694940173372575014 --steps 1 --timeout 60 --proxy http://127.0.0.1:7890 --output-dir "$OUT\native_scroll"
  ```
- **当前实测**：`LIVE OK`，`2026-12-27T17:20:02+08:00`（11.173s）；精确命令同推荐（`--output-dir "$R\artifacts\douyin__research_douyin_native_scroll\live"`）；关键输出 `{"schema": "research-douyin-native-scroll-v1", "status": "ok", "pages_read": 1, "comments_returned": 5, "comment_count_hint": 106, "login_cover_present": true, "complete": false, "error": null}`。`CLI_HELP 2026-12-27T17:03:12+08:00` / `IMPORT 2026-12-27T17:03:12+08:00` / `COMPILE 2026-12-27T17:03:11+08:00` 均 `OK`。回执：`_adapter-audit/receipts/B_douyin_instagram_x/douyin__research_douyin_native_scroll/live.json` 及元数据回执；产物 `artifacts/douyin__research_douyin_native_scroll/live/`。
- **常见误判**：`login_cover_present=true` 被误读为完全抓不到评论（本轮仍取回 5 条）；把 `comment_count_hint=106` 当已取回数；认为它会点击展开回复；把 `pages_read=1` 当完整翻页。
- **依赖**：标准库 + `_paths` + `research_tumblr_notes`（`bridge_path`、`file_sha256`、`node_executable`、`_node_modules`）→ Node/Playwright 浏览器桥。
- **建议组合**：作为“页面自发请求”旁证与 `research_douyin_browser_api.py`（主动同源 fetch）、`research_douyin_comments.py`（双源合并）三路对照；完整回复仍需 v2 签名家族。

## scripts/adapters/douyin/research_douyin_reply_boundary.py

- **类型**：adapter / Douyin 回复端点边界证据采样器（旧 v1 变体探测）。
- **能做什么**：从匿名 `a_bogus` 签名 comment-list 响应中挑选 `reply_comment_total` 最大的根，随后在新匿名浏览器上下文对多种 reply 端点/参数变体各发一次签名请求，保留空 HTTP 200 body 作接口证据；输出 `douyin-reply-boundary-result.json`、`reply-variants.json`，`complete=false` 恒定。
- **不能/边界**：只记录边界，不构造/虚构子回复树；不读 Cookie/token/资料、不绕验证码、不轮换身份、不改退出码；本轮 6 个变体全部 `status=200,len=0`，正说明旧变体边界。
- **正确用法**（`--video-id`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\douyin\research_douyin_reply_boundary.py" --video-id 7694940173372575014 --timeout 20 --proxy http://127.0.0.1:7890 --output-dir "$OUT\reply_boundary"
  ```
- **当前实测**：`LIVE OK`，`2026-12-27T17:20:13+08:00`（14.897s）；精确命令同推荐（`--output-dir "$R\artifacts\douyin__research_douyin_reply_boundary\live"`）；关键输出 `root_status=200`，选中 `cid=7694942182126945078`（`n=1`）；`variants` 中 `item_id`、`aweme_id`、`both_ids`、`root_comment_id`、`count_50`、`no_item_type` 均 `{"status": 200, "len": 0, "status_code": null, "comments": 0}`。`CLI_HELP 2026-12-27T17:03:13+08:00` / `IMPORT 2026-12-27T17:03:13+08:00` / `COMPILE 2026-12-27T17:03:13+08:00` 均 `OK`。回执：`_adapter-audit/receipts/B_douyin_instagram_x/douyin__research_douyin_reply_boundary/live.json` 及元数据回执；产物 `artifacts/douyin__research_douyin_reply_boundary/live/`。
- **常见误判**：把 6 个空 200 变体误判为“整个 Douyin 回复都读不到”（v2 端点已由 `child_replies_sfkj` / `complete_reply_tree` 读通）；把 `n=1` 当最大回复量普遍规律；把本脚本当子回复抓取器。
- **依赖**：标准库 + `_paths` + `research_douyin_abogus` 签名组件 + 浏览器桥。
- **建议组合**：作为“v1 边界证据”与 `research_douyin_reply_gate.py`（UI 点击门禁）、`research_douyin_child_replies_sfkj.py`（v2 成功路径）三者连读，能完整解释历史误判来源。

## scripts/adapters/douyin/research_douyin_reply_gate.py

- **类型**：adapter / 匿名 Douyin 回复展开按钮门禁证据。
- **能做什么**：新非持久浏览器打开公开视频，分别以桥物理点击与 DOM 点击尝试 `comment-reply-expand-btn`，统计是否触发 `comment/list/reply` 请求；输出 `douyin-reply-gate-result.json`（`main_comment_requests`、`reply_requests`、`physical_click_ok`、`dom_click`、`complete=false`），URL 查询值不落盘。
- **不能/边界**：不读 Cookie/token/header/资料；只记录门禁事实，不绕过登录遮罩；每次结果有界。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\douyin\research_douyin_reply_gate.py" --url https://www.douyin.com/video/7694940173372575014 --timeout 20 --proxy http://127.0.0.1:7890 --output-dir "$OUT\reply_gate"
  ```
- **当前实测**：`LIVE OK`，`2026-12-27T17:20:28+08:00`（43.262s）；精确命令同推荐（`--output-dir "$R\artifacts\douyin__research_douyin_reply_gate\live"`）；关键输出 `{"schema": "research-douyin-reply-gate-v1", "main_comment_requests": 3, "reply_requests": 0, "physical_click_ok": false, "dom_click": "clicked:6", "complete": false}`。`CLI_HELP 2026-12-27T17:03:15+08:00` / `IMPORT 2026-12-27T17:03:14+08:00` / `COMPILE 2026-12-27T17:03:14+08:00` 均 `OK`。回执：`_adapter-audit/receipts/B_douyin_instagram_x/douyin__research_douyin_reply_gate/live.json` 及元数据回执；产物 `artifacts/douyin__research_douyin_reply_gate/live/douyin-reply-gate-result.json`。
- **常见误判**：`dom_click="clicked:6"` 被误当成成功展开回复（`reply_requests=0`、`physical_click_ok=false` 才是关键）；把 UI 门禁结论外推为 v2 端点不可用；把 `main_comment_requests=3` 当抓到 3 条评论。
- **依赖**：标准库 + `_paths` + `research_tumblr_notes` 浏览器桥。
- **建议组合**：与 `research_douyin_reply_boundary.py` 一同用于解释“UI 无法展开 ≠ 公开 v2 接口不可读”，实际取回复走 `research_douyin_complete_reply_tree.py`。

## scripts/adapters/douyin/research_douyin_reply_tree_sfkj.py

- **类型**：adapter / 单根两级 Douyin 匿名回复树闭合器（keyless 签名路由）。
- **能做什么**：取指定 `--parent-comment-id` 的子回复首页，再对每个孙节点探测一次；当根页已完整读完且每个孙节点均为干净空页时，将两层公开回复树标为 `complete=true`；输出 `douyin-reply-tree-result.json` 及 `root/`、`nested-*` 子证据。
- **不能/边界**：只闭合一个父评论的两级树；依赖孙探测返回空页作为终止条件，若孙节点仍有回复则需换用 v2 子树重建器；不读用户 Cookie/token/资料、不绕验证码、不轮换身份。
- **正确用法**（`--video-id`、`--parent-comment-id`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\douyin\research_douyin_reply_tree_sfkj.py" --video-id 7694940173372575014 --parent-comment-id 7694942048407601939 --count 5 --max-items 20 --timeout 15 --proxy http://127.0.0.1:7890 --output-dir "$OUT\reply_tree_sfkj"
  ```
- **当前实测**：`LIVE OK`，`2026-12-27T17:21:18+08:00`（24.842s）；精确命令同推荐（`--output-dir "$R\artifacts\douyin__research_douyin_reply_tree_sfkj\live"`）；输出三段 JSON：根子页 `{"service_status_code":0,"total_hint":1,"item_count":1,"page_complete":true,"complete":false}`、孙探测 `{"total_hint":0,"item_count":0,"page_complete":true,"complete":false}`、最终 `{"schema":"research-douyin-reply-tree-sfkj-v1","root_items":1,"root_total_hint":1,"grandchildren_checked":1,"tree_nodes":1,"complete":true}`。`CLI_HELP 2026-12-27T17:03:18+08:00` / `IMPORT 2026-12-27T17:03:15+08:00` / `COMPILE 2026-12-27T17:03:15+08:00` 均 `OK`。回执：`_adapter-audit/receipts/B_douyin_instagram_x/douyin__research_douyin_reply_tree_sfkj/live.json` 及元数据回执；产物 `artifacts/douyin__research_douyin_reply_tree_sfkj/live/`。
- **常见误判**：`complete=true` 只针对该父评论的已探测两级（孙节点空页），不是全视频回复全集；把 `tree_nodes=1` 当所有根评论的回复总数；把 `--parent-comment-id` 填成视频 ID；忽略子页 `complete=false` 与最终 `complete=true` 是不同层级的标记。
- **依赖**：标准库 + `_paths` + `research_douyin_child_replies_sfkj` + 匿名浏览器桥。
- **建议组合**：与 `research_douyin_complete_reply_tree.py`（按 `reply_to_reply_id` 重建整棵子树）互补；先用 `research_douyin_comments.py` 取父评论 cid。

## scripts/adapters/douyin/research_douyin_search.py

- **类型**：adapter / Douyin 公开索引发现（360 搜索第三方 fallback，非站内搜索）。
- **能做什么**：以 `site:douyin.com` 查询 360 公开索引，抽取 `/video/`、`/note/`、`/shipin/` 链接并去重写 `douyin-search-result.json`（`status`、`items_returned`）。
- **不能/边界**：Douyin 自身签名搜索端点对匿名返回 `status_code=2483 请先登录，再继续搜索吧`，搜索页是登录遮罩，本脚本明确是第三方索引回退；索引结果受搜索词与引擎收录影响，本轮 `--query OpenAI` 返回空；需要 `bs4` 解析 HTML。
- **正确用法**（`--query`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\douyin\research_douyin_search.py" --query "OpenAI" --limit 3 --timeout 15 --output-dir "$OUT\search"
  ```
- **当前实测**：`LIVE EXIT_2`，`2026-12-27T17:21:44+08:00`（1.141s）；精确命令 `python.exe -X utf8 "$S\adapters\douyin\research_douyin_search.py" --query OpenAI --limit 3 --timeout 15 --output-dir "$R\artifacts\douyin__research_douyin_search\live"`；关键输出 `{"schema": "research-douyin-search-v1", "status": "empty", "items_returned": 0}`，无 stderr。`CLI_HELP 2026-12-27T17:03:21+08:00` / `IMPORT 2026-12-27T17:03:20+08:00` / `COMPILE 2026-12-27T17:03:20+08:00` 均 `OK`。回执：`_adapter-audit/receipts/B_douyin_instagram_x/douyin__research_douyin_search/live.json` 及元数据回执；产物 `artifacts/douyin__research_douyin_search/live/douyin-search-result.json`（`status=empty`）。
- **常见误判**：把 `status=empty, items_returned=0` 判定为脚本崩溃（exit 2 表示“无命中”，不是异常）；把它当 Douyin 原生搜索能力；换中文热词即可得结果，不应凭单个英文查询否定所有索引发现；与 0 评论样本同理，不能凭空结果判死工具。
- **依赖**：标准库 `urllib.request`、`re`、`hashlib` + `bs4`（BeautifulSoup）。
- **建议组合**：仅用于从第三方索引发现视频 URL，随后交 `research_douyin_detail.py` 验证实体、再交评论/回复链；不要把它与评论接口混淆。

## scripts/adapters/douyin/research_douyin_video.py

- **类型**：adapter / 匿名浏览器捕获 Douyin 公开 mp4 源并带硬字节上限下载。
- **能做什么**：临时浏览器渲染视频页，捕获签名的 mp4 源，用 `--max-bytes` 硬上限下载，输出 `douyin-video-result.json`（`status`、`bytes`、`login_required`、`media` 等）。
- **不能/边界**：yt-dlp 的 Douyin detail API 需新鲜签名 Cookie，故走浏览器媒体 URL；无用户 Cookie/登录，遇到登录遮罩或媒体源未就绪时 `status=failed, bytes=0`（本轮 `--max-bytes 1` 更使下载被硬限）；`--wait-ms` 不足时 `login_required=false`，等待 9000ms 后出现 `login_required=true`；审计为避免下载正片始终将上限设为 1 字节。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\douyin\research_douyin_video.py" --url https://www.douyin.com/video/7694940173372575014 --proxy http://127.0.0.1:7890 --max-bytes 10000000 --wait-ms 9000 --timeout 30 --output-dir "$OUT\video"
  ```
- **当前实测**：`LIVE EXIT_2` ×2（均因 `--max-bytes 1` 的有界下载策略）。
  1) `2026-12-27T17:22:20+08:00`（14.918s）：精确命令 `python.exe -X utf8 "$S\adapters\douyin\research_douyin_video.py" --url https://www.douyin.com/video/7694940173372575014 --proxy http://127.0.0.1:7890 --max-bytes 1 --wait-ms 9000 --timeout 30 --output-dir "$R\artifacts\douyin__research_douyin_video\live_cap1"`，`status=EXIT_2`，输出 `{"schema": "research-douyin-video-v1", "status": "failed", "bytes": 0, "login_required": true}`，`video.mp4` 为 0 字节。
  2) `2026-12-27T17:21:45+08:00`（4.845s）：同命令 `--wait-ms 1000 --timeout 20`、输出目录 `live_cap1_shortwait`，`status=EXIT_2`，`{"status": "failed", "bytes": 0, "login_required": false}`。
  `CLI_HELP 2026-12-27T17:03:22+08:00` / `IMPORT 2026-12-27T17:03:21+08:00` / `COMPILE 2026-12-27T17:03:21+08:00` 均 `OK`。回执：`_adapter-audit/receipts/B_douyin_instagram_x/douyin__research_douyin_video/live_cap1.json`、`live_cap1_shortwait.json` 及元数据回执；产物 `artifacts/douyin__research_douyin_video/live_cap1/`。
- **常见误判**：把 `--max-bytes 1` 导致的失败当成“视频完全不可下载”；把短等待的 `login_required=false` 当长等待的 `true` 矛盾（阈值/遮罩出现时机不同）；把 `login_required=true` 当已读用户 Cookie；把本脚本用于评论区读取（它明确标记评论登录门禁）。
- **依赖**：标准库 + `_paths`、`_safe_extract`、`research_agent_reach_setup`、`requests`；Node/Playwright 浏览器桥及可能解包到用户缓存的浏览器运行时。
- **建议组合**：作为 `research_douyin_video_media.py` 的底层下载器；文字/评论另走 `detail` + `comments` 家族。

## scripts/adapters/douyin/research_douyin_video_media.py

- **类型**：adapter / Douyin 视频媒体全读封装（下载 + 帧/音轨/本地 ASR）。
- **能做什么**：调用 `research_douyin_video.py` 下载有界视频到 `video/`，再调用 `research_media_full_read.py` 做帧、联系表、AAC 音频、本地 ASR 和流元数据，输出 `douyin-video-media-result.json`。
- **不能/边界**：源码中 `READER=HERE/'research_media_full_read.py'` 指向**本目录不存在的文件**（实际阅读器在 `scripts/adapters/instagram/research_media_full_read.py` 或脚本搜索路径中的同名模块，需核实）；默认 `--max-bytes 80000000`，LIVE 若不限字节会下载整段媒体，故审计用 1 字节上限；下载失败即 `video_download_failed:<stderr>` 退出 1；`complete=false`，视觉语义仍需模型审阅。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\douyin\research_douyin_video_media.py" --url https://www.douyin.com/video/7694940173372575014 --proxy http://127.0.0.1:7890 --max-bytes 20000000 --wait-ms 9000 --timeout 30 --frame-count 6 --asr-seconds 30 --output-dir "$OUT\video_media"
  ```
- **当前实测**：`LIVE EXIT_1`，`2026-12-27T17:21:50+08:00`（4.984s）；精确命令 `python.exe -X utf8 "$S\adapters\douyin\research_douyin_video_media.py" --url https://www.douyin.com/video/7694940173372575014 --proxy http://127.0.0.1:7890 --max-bytes 1 --wait-ms 1000 --timeout 20 --frame-count 1 --asr-seconds 1 --output-dir "$R\artifacts\douyin__research_douyin_video_media\live_cap1"`；stderr `video_download_failed:`（底层 `douyin-video-result.json` 为 `status=failed,bytes=0`）。`CLI_HELP 2026-12-27T17:03:23+08:00` / `IMPORT 2026-12-27T17:03:22+08:00` / `COMPILE 2026-12-27T17:03:22+08:00` 均 `OK`。回执：`_adapter-audit/receipts/B_douyin_instagram_x/douyin__research_douyin_video_media/live_cap1.json` 及元数据回执；产物 `artifacts/douyin__research_douyin_video_media/live_cap1/video/douyin-video-result.json`。
- **常见误判**：把 1 字节上限的 `video_download_failed` 当解析器崩溃；以为阅读器一定存在于 douyin 目录（源码硬编码相对路径需核实）；把 `frame-count/asr-seconds` 当下载字节预算；把抽帧/ASR 结果当完整语义结论（`complete=false`）。
- **依赖**：标准库 + `_paths` + 同目录 `research_douyin_video.py` + `research_media_full_read.py`（本地 READER 路径缺失风险）+ 浏览器桥。
- **建议组合**：先单独验证 `research_douyin_video.py` 能拿到媒体文件，再用本脚本做全读；纯文本评论不要走媒体链。

## scripts/adapters/instagram/instagram_anon_pagination.mjs

- **类型**：Node helper / Instagram 匿名 GraphQL 评论分页桥（Playwright + Edge）。
- **能做什么**：启动无头 Edge 打开 `/p/<shortcode>/`，从 SSR `__bbox`/脚本抽取 `comments_connection`、`media_id` 与 `end_cursor`，捕获页面自身 GraphQL 请求模板，然后在页内以 `PolarisLoggedOutDesktopWWWPostCommentsPaginationQuery`（doc_id `29066632289630283`）按 `end_cursor` 逐页请求 `first: 24`，写 `browser-summary.json` 与 `raw/page-NNN.json`。
- **不能/边界**：不是 Python CLI，无 `--help`；位置参数固定为 `[node_modules, outdir, shortcode, maxpages, proxy, wait_ms]`；硬编码 Edge 路径 `C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe`；`child_count`/`parent_id` 为 `null`，不保证子回复；`complete=false`；依赖页面仍发出可复用的 GraphQL 模板与 SSR cursor，否则以 `NO_GRAPHQL_TEMPLATE`/`NO_MEDIA_ID`/`NO_SSR_CURSOR` 失败。
- **正确用法**（直接 Node 调用；参数顺序不可变）：
  ```powershell
  node "$S\adapters\instagram\instagram_anon_pagination.mjs" "C:\Users\hghas\AppData\Local\deep-research-loop\cache\playwright-modules\node_modules" "$OUT\ig_anon" DfajF1zvsbl 3 "http://127.0.0.1:7890" 5000
  ```
- **当前实测**：`LIVE OK`，`2026-12-27T17:22:51+08:00`（9.328s）；精确命令 `C:\nvm4w\nodejs\node.EXE "$S\adapters\instagram\instagram_anon_pagination.mjs" "C:\Users\hghas\AppData\Local\deep-research-loop\cache\playwright-modules\node_modules" "$R\artifacts\instagram__instagram_anon_pagination\live" DfajF1zvsbl 1 http://127.0.0.1:7890 5000`；关键输出 `{"status":"ok","media_id":"4024683550010689253","pages":1,"unique":14,"stop":"MAX_PAGES"}`；`browser-summary.json` 显示 SSR 9 条 + GraphQL 14 条、`has_next_page=true`、`end_cursor_present=true`、`no_user_login=true`、`no_cookie_file_read=true`、`complete=false`。`COMPILE 2026-12-27T17:03:23+08:00`（`node --check`）`OK`。回执：`_adapter-audit/receipts/B_douyin_instagram_x/instagram__instagram_anon_pagination/live.json`、`_compile.json`；产物 `artifacts/instagram__instagram_anon_pagination/live/browser-summary.json`、`raw/page-000.json`。
- **常见误判**：把它当带 `--help` 的 Python 适配器；把 `stop=MAX_PAGES` 当已读完（本轮 `has_next_page=true`）；把 14 条 GraphQL 评论与 9 条 SSR 评论相加当 23 条唯一（需按 pk 去重）；以为它是子回复读取器（本轮 `child_count=null`）；忽略硬编码 Edge 路径与 `node_modules` 位置参数。
- **依赖**：Node.js + Playwright（`node_modules` 由 argv[2] 提供）+ Edge 浏览器 + 匿名无 Cookie 会话；标准库 `node:fs`/`node:path`。
- **建议组合**：与 `research_instagram_anon_comments.py`、`research_instagram_current_docids.py` 对照匿名 GraphQL 路线；与 `research_instagram_http_comments.py`（SSR 首屏 9 条）组合可覆盖 SSR + 游标分页两层证据。

## scripts/adapters/instagram/research_instagram_adlicio.py

- **类型**：adapter / 通过公开 viewer 读取 Instagram 有界公开评论与回复样本。
- **能做什么**：新非持久匿名浏览器打开 viewer 公共工具页，由页面自身公共端点按 post URL 取评论，输出 `instagram-adlicio-result.json`（`http_status`、`comment_count`、`reply_count`、`total_hint`、`sha256`、`complete=false`）。
- **不能/边界**：有界样本，永远 `complete=false`；`total_hint` 是平台提示（本轮 15363，实际仅取 98 评论 + 38 回复）；浏览器自有普通站点会话，适配器不读/导出/存 Cookie/token/资料。
- **正确用法**（`--url` 或 `--shortcode`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\instagram\research_instagram_adlicio.py" --url https://www.instagram.com/p/DfajF1zvsbl/ --max-comments 5 --timeout 30 --output-dir "$OUT\ig_adlicio"
  ```
- **当前实测**：`LIVE OK`，`2026-12-27T17:23:07+08:00`（41.158s）；精确命令同推荐（`--output-dir "$R\artifacts\instagram__research_instagram_adlicio\live"`）；关键输出 `{"schema": "research-instagram-adlicio-v1", "http_status": 200, "comment_count": 98, "reply_count": 38, "total_hint": 15363, "sha256": "90de1728bb85cae7f411da949c0fef0e4bc7b4c4f891b8af515c664b9807fca7", "complete": false}`，原始 `api-response.json` 28088 字节。`CLI_HELP 2026-12-27T17:03:24+08:00` / `IMPORT 2026-12-27T17:03:24+08:00` / `COMPILE 2026-12-27T17:03:24+08:00` 均 `OK`。回执：`_adapter-audit/receipts/B_douyin_instagram_x/instagram__research_instagram_adlicio/live.json` 及元数据回执；产物 `artifacts/instagram__research_instagram_adlicio/live/`。
- **常见误判**：`--max-comments 5` 被当成硬上限（实测返回 98 评论 + 38 回复，viewer 按自身批次返回）；把 `total_hint=15363` 当已抓数量或全集；把 `reply_count=38` 当全部子回复；把 viewer 自有会话当读取用户 Cookie。
- **依赖**：标准库 + `_paths`、`research_tumblr_notes` 浏览器桥（Node/Playwright）。
- **建议组合**：同一帖子的评论/回复多源对照可选本脚本 + `research_instagram_http_comments.py` + `instagram_anon_pagination.mjs`；注意三者的计数口径不同，按 id 去重。

## scripts/adapters/instagram/research_instagram_anon_comments.py

- **类型**：adapter / Instagram 匿名 Relay 游标分页评论读取。
- **能做什么**：新非持久浏览器打开公开帖，内存复制页面自动生成的匿名 GraphQL 请求元数据，沿公开 comments cursor 翻页（`--max-pages`），输出有界匿名窗口与 SHA-256 回执，恒 `complete=false`；不写任何凭据值。
- **不能/边界**：不读用户 Cookie/token/文件/资料，不绕验证码、不轮换身份；页面元数据缺失或登录墙时失败；`--wait-ms` 影响页面就绪；仅根评论窗口，不承诺完整回复树。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\instagram\research_instagram_anon_comments.py" --url https://www.instagram.com/p/DfajF1zvsbl/ --max-pages 2 --wait-ms 5000 --proxy http://127.0.0.1:7890 --output-dir "$OUT\ig_anon_comments"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:03:26+08:00` / `IMPORT 2026-12-27T17:03:25+08:00` / `COMPILE 2026-12-27T17:03:25+08:00` 均 `OK`；未单独 LIVE（同条的匿名 Relay 游标分页已由 `instagram_anon_pagination.mjs` 在 `2026-12-27T17:22:51+08:00` 实测取回 14 条 GraphQL 评论 + 9 条 SSR 评论）。精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\instagram\research_instagram_anon_comments.py" --help`。回执：`_adapter-audit/receipts/B_douyin_instagram_x/instagram__research_instagram_anon_comments/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把“内存复制页面匿名 GraphQL 元数据”误认为导出 token；把 `complete=false` 的有界窗口当成全量评论；把 CLI_HELP 通过当成该匿名 Relay 路线本轮业务成功（本轮业务证据来自同系的 `.mjs` 实测）；以为 `--max-pages` 可突破平台游标终止。
- **依赖**：标准库 + `_paths` + `research_xhs_browser`（`PW_MJS`、`_node_exe`、`_node_modules`）→ Node/Playwright 浏览器桥。
- **建议组合**：与 `instagram_anon_pagination.mjs`、`research_instagram_current_docids.py`（doc_id 发现）配合；SSR 首屏可补 `research_instagram_http_comments.py`。

## scripts/adapters/instagram/research_instagram_comment_union.py

- **类型**：tool / 离线合并匿名 Instagram 评论回执（按 comment id 去重）。
- **能做什么**：读取 `--anon-receipt`、`--igwatcher-receipt` 及可选 `--jina-receipt` 三路已保存回执，按评论 id 合并去重并写带 SHA-256 的 union 结果，不联网。
- **不能/边界**：纯离线，依赖三路回执的既定结构；不验证三份回执是否属于同一帖子；合并后仍是有界并集，`complete=false`；三路皆无凭据读取但也不补足缺失来源。
- **正确用法**（`--anon-receipt`、`--igwatcher-receipt`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\instagram\research_instagram_comment_union.py" --anon-receipt "$R\artifacts\instagram__instagram_http_comments\live\instagram-http-comments-result.json" --igwatcher-receipt "<igwatcher-receipt.json>" --jina-receipt "<jina-receipt.json>" --output-dir "$OUT\ig_comment_union"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:03:28+08:00` / `IMPORT 2026-12-27T17:03:28+08:00` / `COMPILE 2026-12-27T17:03:27+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\instagram\research_instagram_comment_union.py" --help`。未另跑离线合并：`_validate.py` 已为其规划合成夹具（`fixtures/ig_anon.json`、`ig_igwatcher.json`、`ig_jina.json`）但未执行；本轮不重复补跑。回执：`_adapter-audit/receipts/B_douyin_instagram_x/instagram__research_instagram_comment_union/_help.json`、`_import.json`、`_compile.json`，夹具 `fixtures/`。
- **常见误判**：把离线并集当成新抓取；把不同帖子的回执混并；把并集计数当全量评论；以为它会自动调用上游抓取器或补齐回复树。
- **依赖**：Python 标准库 + `_paths`。
- **建议组合**：在匿名评论、IgWatcher 回复、Jina 可见样本各自产出后做证据归一；与 `research_instagram_toolzer_union.py`（ToolzerHub + prior union）区分输入格式。

## scripts/adapters/instagram/research_instagram_current_docids.py

- **类型**：adapter / 当前 Instagram 公开评论 GraphQL `doc_id` 发现器。
- **能做什么**：加载内置 `assets/instagram-loggedout-1.6.154/instagram_scraper.py` 的匿名会话，GET 公开帖页面，从 CDN `rsrc.php` JS 包中正则提取 `__d("<name>_instagramRelayOperation",...,"(\d+)")`，输出 doc_id 映射、响应元数据与 SHA-256；只保留静态标识符与哈希，不保存 token。
- **不能/边界**：`--max-bundles` 限制扫描包数，可能漏掉靠后的 doc_id；不抓评论正文；不读用户 Cookie/资料，不解挑战、不轮换身份、不付费。
- **正确用法**（`--output-dir` 必填；`--post` 短代码、`--proxy`、`--max-bundles`、`--parent-comment-id` 可选）：
  ```powershell
  python -B -X utf8 "$S\adapters\instagram\research_instagram_current_docids.py" --post DfajF1zvsbl --proxy http://127.0.0.1:7890 --max-bundles 2 --output-dir "$OUT\ig_docids"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:03:29+08:00` / `IMPORT 2026-12-27T17:03:29+08:00` / `COMPILE 2026-12-27T17:03:28+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\instagram\research_instagram_current_docids.py" --help`。未 LIVE（本轮-doc_id 已由 `instagram_anon_pagination.mjs` 的 `browser-summary.json` 实证为 `29066632289630283` / `PolarisLoggedOutDesktopWWWPostCommentsPaginationQuery`，不重复跑）。回执：`_adapter-audit/receipts/B_douyin_instagram_x/instagram__research_instagram_current_docids/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把 doc_id 发现当评论抓取；把 `--max-bundles 2` 当全站扫描；将 doc_id 视为长期不变常量（站点 JS 更新会变，故需本器刷新）；忽略它依赖内置 vendor 资产存在。
- **依赖**：标准库 + `_paths` + `assets/instagram-loggedout-1.6.154/instagram_scraper.py`（经 `importlib.util` 加载）。
- **建议组合**：当 `instagram_anon_pagination.mjs` 或 `research_instagram_loggedout_comments.py` 因 doc_id 过期失败时，先跑本脚本更新标识符；不替代实际评论读取。

## scripts/adapters/instagram/research_instagram_embed.py

- **类型**：adapter / Instagram 匿名 embed 页面公开元数据读取。
- **能做什么**：GET 第一方公开 embed HTML，提取帖子身份、owner、媒体类型和媒体预览，写 `instagram-embed-result.json` 与 `instagram-embed-captioned.html`；当普通帖子页或 yt-dlp 失败时提供轻量元数据兜底。
- **不能/边界**：不暴露完整评论或回复树；无登录/Cookie/资料/token；签名 URL 类值不落盘；仅 embed 页面可见字段。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\instagram\research_instagram_embed.py" --url https://www.instagram.com/p/DfajF1zvsbl/ --proxy http://127.0.0.1:7890 --timeout 15 --output-dir "$OUT\ig_embed"
  ```
- **当前实测**：`LIVE OK`，`2026-12-27T17:23:00+08:00`（3.676s）；精确命令同推荐（`--output-dir "$R\artifacts\instagram__research_instagram_embed\live"`）；关键输出 `{"schema": "research-instagram-embed-v1", "status": "ok", "shortcode": "DfajF1zvsbl", "owner": "instagram"}`，落盘 HTML 155202 字节。`CLI_HELP 2026-12-27T17:03:30+08:00` / `IMPORT 2026-12-27T17:03:30+08:00` / `COMPILE 2026-12-27T17:03:29+08:00` 均 `OK`。回执：`_adapter-audit/receipts/B_douyin_instagram_x/instagram__research_instagram_embed/live.json` 及元数据回执；产物 `artifacts/instagram__research_instagram_embed/live/`。
- **常见误判**：把 `owner="instagram"` 误认为帖子作者用户名（embed 页面 owner 字段口径需结合正文核验）；把 embed 元数据成功当评论可读；把 captioned HTML 当完整帖子页快照。
- **依赖**：Python 标准库（`html`、`re`、`json`、`hashlib`）+ `_paths`。
- **建议组合**：作为帖子身份/媒体类型兜底，与 `research_instagram_profile.py`、`research_instagram_http_comments.py` 组合；视频原片走 `research_instagram_video_media.py`（也利用 embed 页）。

## scripts/adapters/instagram/research_instagram_http_comments.py

- **类型**：adapter / 纯 HTTP 读取登出态 Instagram 帖子 SSR `comments_connection`。
- **能做什么**：带普通浏览器请求头、无凭据 GET 公开帖页，从 Relay `__bbox` JSON 脚本抽取服务端渲染的评论节点与 `page_info` cursor，输出 `instagram-http-comments-result.json` 与 `instagram-post.html`（819795 字节）；无浏览器开销。
- **不能/边界**：GraphQL 分页对登出态返回登录壳，因此结果恒为首屏有界样本、`complete=false`；不读 Cookie/token/登录态/资料；`--proxy` 可选。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\instagram\research_instagram_http_comments.py" --url https://www.instagram.com/p/DfajF1zvsbl/ --proxy http://127.0.0.1:7890 --timeout 15 --output-dir "$OUT\ig_http_comments"
  ```
- **当前实测**：`LIVE OK`，`2026-12-27T17:23:04+08:00`（2.809s）；精确命令同推荐（`--output-dir "$R\artifacts\instagram__research_instagram_http_comments\live"`）；关键输出 `{"schema": "research-instagram-http-comments-v1", "status": "ok", "shortcode": "DfajF1zvsbl", "http_status": 200, "comments_returned": 9, "complete": false}`。`CLI_HELP 2026-12-27T17:03:32+08:00` / `IMPORT 2026-12-27T17:03:31+08:00` / `COMPILE 2026-12-27T17:03:31+08:00` 均 `OK`。回执：`_adapter-audit/receipts/B_douyin_instagram_x/instagram__research_instagram_http_comments/live.json` 及元数据回执；产物 `artifacts/instagram__research_instagram_http_comments/live/`。
- **常见误判**：把 9 条 SSR 评论当全量或以为它支持 `--pages`；把它与 `research_instagram_ssr_comments.py`（浏览器版 SSR）混为完全同一实现（同取 `__bbox`，但一个纯 HTTP、一个启动浏览器）；毫无凭据 ≠ 能翻页。
- **依赖**：标准库 + `_paths` + `requests`。
- **建议组合**：轻量首屏取证首选；与 `instagram_anon_pagination.mjs`（同轮 SSR 9 条 + GraphQL 14 条互证）及 `research_instagram_ssr_comments.py` 对照。

## scripts/adapters/instagram/research_instagram_igwatcher_replies.py

- **类型**：adapter / 经 IgWatcher 公共 widget API 读取 Instagram 评论与子回复。
- **能做什么**：站点自身登出态 widget 签发短期公共 page token 并签名同源读取；适配器在内存使用该 token，支持 `--pages`、`--max-reply-roots`、`--reply-pages`、`--pause-seconds`，默认仅输出 plan（无 `--send` 时 `network_calls=0`），带 `--send` 才发请求；输出有界评论与子回复，计数仅提示。
- **不能/边界**：必须显式 `--send` 才联网；不用用户登录/Cookie/浏览器资料/验证码/Turnstile；结果有界且计数为 hints，不声称全量或完整树。
- **正确用法**（`--url`、`--output-dir` 必填；真正抓取需 `--send`）：
  ```powershell
  python -B -X utf8 "$S\adapters\instagram\research_instagram_igwatcher_replies.py" --url https://www.instagram.com/p/DfajF1zvsbl/ --proxy http://127.0.0.1:7890 --timeout 12 --pages 1 --max-reply-roots 1 --reply-pages 1 --pause-seconds 0 --send --output-dir "$OUT\ig_igwatcher"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:03:34+08:00` / `IMPORT 2026-12-27T17:03:33+08:00` / `COMPILE 2026-12-27T17:03:33+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\instagram\research_instagram_igwatcher_replies.py" --help`。`_validate.py` 规划了 `plan`（无 `--send`）与 `live`（带 `--send`）两项，但本轮未留下对应执行回执；按“不重复跑已成功验证、只补缺口”的要求，这里只报告元数据基线，未补跑。回执：`_adapter-audit/receipts/B_douyin_instagram_x/instagram__research_instagram_igwatcher_replies/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：不加 `--send` 却以为已经联网抓取（源码在无 `--send` 时返回 `note="Add --send to perform one anonymous public read."` 且 `network_calls=0`）；把短期公共 page token 当用户 token 泄露；把 `reply_count` hints 当完整回复树；把 `--max-reply-roots` 当总回复条数。
- **依赖**：Python 标准库 + `_paths`（无第三方浏览器桥要求，走 widget API）。
- **建议组合**：是 Instagram 匿名子回复的重要路线（区别于 `research_instagram_session_replies.py` 的用户会话路线）；其回执可作为 `research_instagram_comment_union.py` 的 `--igwatcher-receipt` 输入。

## scripts/adapters/instagram/research_instagram_jina_comments.py

- **类型**：adapter / 经 Jina Reader 读取 Instagram 公开帖可见评论样本。
- **能做什么**：匿名调用 Jina reader 渲染帖子页，解析可见评论并提供 `--extra-sorts` 合并 most-recent/oldest 两种渲染（按评论 id 去重）；存储前剥离签名 CDN 查询串与图片行，输出有界样本，恒非完整树。
- **不能/边界**：依赖 `research_jina_reader` 及 Jina 服务可用性；返回的是渲染后可见样本，可能受登录墙/限流影响；不读用户 Cookie/资料；评论 id 为公开 permalink id。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\instagram\research_instagram_jina_comments.py" --url https://www.instagram.com/p/DfajF1zvsbl/ --proxy http://127.0.0.1:7890 --extra-sorts --timeout 20 --output-dir "$OUT\ig_jina"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:03:35+08:00` / `IMPORT 2026-12-27T17:03:35+08:00` / `COMPILE 2026-12-27T17:03:35+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\instagram\research_instagram_jina_comments.py" --help`。`_validate.py` 规划了 LIVE，但本轮未留下执行回执；报告只记当前元数据基线，不重复补跑。回执：`_adapter-audit/receipts/B_douyin_instagram_x/instagram__research_instagram_jina_comments/_help.json`、`_import.json`、`_compile.json`，夹具 `fixtures/ig_jina.json`。
- **常见误判**：把 Jina 可见文本当全量评论或结构化游标结果；以为 `--extra-sorts` 能绕开登录墙（它只是合并两种公开排序渲染）；把 permalink id 与 GraphQL pk 混用；忽略第三方 reader 服务波动。
- **依赖**：标准库 + `_paths` + `research_jina_reader` + Jina Reader 服务 + 可选代理。
- **建议组合**：作为多源兜底，输出可作为 `research_instagram_comment_union.py --jina-receipt`；与匿名 Relay / HTTP SSR 路线按评论 id 对照去重。

## scripts/adapters/instagram/research_instagram_loggedout_comments.py

- **类型**：adapter / 全新登出态 Instagram 会话评论游标分页（内置 MIT `instagram_scraper`）。
- **能做什么**：动态加载 `assets/instagram-loggedout-1.6.154/instagram_scraper.py`，以 `Instagram(proxy=...)` 建立全新匿名访客会话，内存提取站点签发的 page token，沿站内登出态 GraphQL 评论游标取根评论；每次 GraphQL 响应留存 `receipts`（name/route/first/edges/has_next_page/cursor_sha256/response_sha256），输出 `instagram-loggedout-comments-result.json`（`comments_returned`、`pages`、`limit`、`complete=false`）。
- **不能/边界**：`--limit` 范围 1–5000，默认 100，**是按多页游标累计的最大根评论数而非页数上限**；`--post` 支持 `/p/`、`/reel/`、`/reels/` URL 或短代码；`--proxy` 必须 `http(s)://host:port` 且不含凭据；只取根评论，不请求子回复（payload 中 `reply_count=0` 不是全局证明）；不读用户 Cookie/token/资料，不解挑战，不轮换身份；输出目录已有结果标记即 `output_directory_already_consumed` exit 2；无 `--timeout` 参数，外层需自设超时（挂起即终止记 TIMEOUT）。
- **正确用法**（`--post`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\instagram\research_instagram_loggedout_comments.py" --post DfajF1zvsbl --limit 20 --proxy http://127.0.0.1:7890 --output-dir "$OUT\ig_loggedout"
  # 多页：--limit 200 或更高，脚本内部沿 page_info.end_cursor 翻页，receipts[].pages 记录页数
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:03:37+08:00` / `IMPORT 2026-12-27T17:03:37+08:00` / `COMPILE 2026-12-27T17:03:36+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\instagram\research_instagram_loggedout_comments.py" --help`。`_validate.py` 规划了 `--post DfajF1zvsbl --limit 20 --proxy http://127.0.0.1:7890`（60s 外部上限），但本轮未留下该 LIVE 回执；因此关于多页 `--limit` 的判定以源码为准（`client.comments(shortcode, limit)` 内部按 `page_info.has_next_page`/`end_cursor` 循环至达到 `limit` 或游标耗尽，不是只抓一页），不把未执行的计划当实测。回执：`_adapter-audit/receipts/B_douyin_instagram_x/instagram__research_instagram_loggedout_comments/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：**把 `--limit` 当页数或只取一页**（源码明确是“maximum root comments (1-5000)”，通过 `traced_graphql` 逐页累积 `receipts`，故 `--limit` 增大即会跨多页取数）；把 `pages` 字段当失败或空页证据；把 `reply_count=0` 当无子回复；把 0 评论帖子判死工具（应换有评论的 `DfajF1zvsbl` 等样本）；把全新访客会话的站点签发 token 误当读取用户凭据；无 `--timeout` 时挂起应终止记超时。
- **依赖**：Python 标准库 + `_paths` + `assets/instagram-loggedout-1.6.154/instagram_scraper.py`（动态 importlib 加载）+ 可选匿名代理。
- **建议组合**：与 `research_instagram_toolzer_union.py`（同一 vendor 家族的并集器）、`research_instagram_public_graphql.py`（curl_cffi 版 ToolzerHub 路由）、`instagram_anon_pagination.mjs`（Playwright 版 GraphQL 游标）互为同帖多源对照；子回复须另走 `research_instagram_igwatcher_replies.py` 或授权会话脚本。

## scripts/adapters/instagram/research_instagram_profile.py

- **类型**：adapter / CloakBrowser 匿名 Instagram 公开资料元数据。
- **能做什么**：隐身 Chromium 加载公开资料页，投影 title、显示名、粉丝/关注数与 bio，输出 `instagram-profile-result.json`；规避 AgentReach 上游 `opencli profile` 的 `UPSTREAM_BROKEN: User not found`。
- **不能/边界**：明确不声称精确入驻日期（“About this account” 的 Date joined/country/former usernames 需登录态或授权 API 如 DataXAPI `instagram.users.history.get`）；不读用户 Cookie/资料；隐身浏览器可能解包缓存。
- **正确用法**（`--username`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\instagram\research_instagram_profile.py" --username openai --timeout 45 --output-dir "$OUT\ig_profile"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:03:38+08:00` / `IMPORT 2026-12-27T17:03:38+08:00` / `COMPILE 2026-12-27T17:03:37+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\instagram\research_instagram_profile.py" --help`。`_validate.py` 规划了 `--username openai --timeout 45` 的 LIVE，但本轮未留下该回执；此处只记元数据基线。回执：`_adapter-audit/receipts/B_douyin_instagram_x/instagram__research_instagram_profile/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把粉丝/关注投影当精确入驻日期或历史用户名证据；把上游 `UPSTREAM_BROKEN` 当账号不存在；以为完全不需要浏览器；把 `CLI_HELP OK` 当本轮业务成功。
- **依赖**：标准库 + `cloakbrowser` 隐身浏览器栈 + `tempfile`。
- **建议组合**：与 `research_instagram_public_posts.py`（公开帖列表）组合做账号画像；帖子级身份再用 `research_instagram_embed.py` 校验。

## scripts/adapters/instagram/research_instagram_public_graphql.py

- **类型**：adapter / 匿名公共 Instagram GraphQL 读取器（comments / post / search，ToolzerHub MIT 单文件路线）。
- **能做什么**：基于 `curl_cffi` 与内置 vendored 实现，仅用站点在匿名首页签发的内存值，支持 `--mode {comments,post,search}`、`--limit`、`--pages`、`--proxy`、`--timeout`，可选 `--read-media` 与媒体阅读预算参数；输出有界公开样本，`complete=false`，凭据值不落盘。
- **不能/边界**：不读用户 Cookie/浏览器资料，不登录；`--pages` 是最大匿名评论页数上限，端点可能提前结束；`--read-media` 打开媒体下载与 ASR，会显著放大预算；所有结果恒为有界样本。
- **正确用法**（`--mode`、`--target`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\instagram\research_instagram_public_graphql.py" --mode comments --target DfajF1zvsbl --limit 20 --pages 1 --proxy http://127.0.0.1:7890 --timeout 20 --output-dir "$OUT\ig_public_gql"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:03:42+08:00` / `IMPORT 2026-12-27T17:03:39+08:00` / `COMPILE 2026-12-27T17:03:38+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\instagram\research_instagram_public_graphql.py" --help`。`_validate.py` 规划了上述 `--mode comments --target DfajF1zvsbl --limit 20 --pages 1` LIVE，本轮未留下执行回执；报告不虚构业务结果。回执：`_adapter-audit/receipts/B_douyin_instagram_x/instagram__research_instagram_public_graphql/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把 `--limit`/`--pages` 当全量抓取保证；把 `--mode search` 当 Instagram 原生搜索（匿名搜索通常仍受登录墙）；把 `--read-media` 当默认轻量行为；把 `curl_cffi` 内存匿名值当读取用户 Cookie。
- **依赖**：`curl_cffi`（vendored 于插件旁）+ Python 标准库 + `_paths` + 可选媒体阅读器（仅 `--read-media`）。
- **建议组合**：与 `research_instagram_loggedout_comments.py`（同 ToolzerHub/instagram_scraper 家族）、`research_instagram_toolzer_union.py`（结果并集）成链；纯元数据时用 `--mode post` 而不开媒体。

## scripts/adapters/instagram/research_instagram_public_posts.py

- **类型**：adapter / IgWatcher 签名公共 API 读取 Instagram 用户公开帖列表。
- **能做什么**：使用 IgWatcher 公共 widget 自行签发的匿名 page token（仅内存，不落盘），按 `--username`、`--limit`、`--pages` 读取公开帖子样本；不读取 Instagram 登录/Cookie/资料，不声称评论树完整。
- **不能/边界**：有界公开样本；依赖 IgWatcher widget 可用性；只提供帖子列表与基本元数据，不替代评论/回复读取器。
- **正确用法**（`--username`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\instagram\research_instagram_public_posts.py" --username openai --limit 3 --pages 1 --proxy http://127.0.0.1:7890 --timeout 15 --output-dir "$OUT\ig_public_posts"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:03:45+08:00` / `IMPORT 2026-12-27T17:03:44+08:00` / `COMPILE 2026-12-27T17:03:44+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\instagram\research_instagram_public_posts.py" --help`。`_validate.py` 规划了 `--username openai --limit 3 --pages 1` LIVE，本轮未留下执行回执；只记元数据基线。回执：`_adapter-audit/receipts/B_douyin_instagram_x/instagram__research_instagram_public_posts/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把 widget 匿名 token 当用户会话凭据；把 `--limit 3` 当全量帖子数；以为它同时抓评论树；把三个公开源（profile/posts/comments）混成一个接口。
- **依赖**：Python 标准库 + `_paths`（IgWatcher 公共 API，经 urllib/HTTP）。
- **建议组合**：与 `research_instagram_profile.py` 组成账号层；拿到短代码后交 `research_instagram_http_comments.py` / `research_instagram_loggedout_comments.py` / `research_instagram_igwatcher_replies.py`。

## scripts/adapters/instagram/research_instagram_search.py

- **类型**：adapter / Instagram 公开索引发现（Yahoo Search 第三方 fallback）。
- **能做什么**：以 `site:instagram.com <query>` 查询 Yahoo 公开索引，解码重定向链接，区分账号主页 `/<handle>/` 与帖子 `/p/`、`/reel/`；`--accounts-only` 只保留账号；输出发现结果，明确非 Instagram 原生搜索。
- **不能/边界**：Instagram 原生账号搜索需会话（AgentReach 上游 `UPSTREAM_BROKEN`）；结果受 Yahoo 收录影响，可能为空；依赖 `bs4`、`requests`。
- **正确用法**（`--query`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\instagram\research_instagram_search.py" --query "OpenAI" --accounts-only --limit 3 --timeout 15 --output-dir "$OUT\ig_search"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:03:48+08:00` / `IMPORT 2026-12-27T17:03:47+08:00` / `COMPILE 2026-12-27T17:03:47+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\instagram\research_instagram_search.py" --help`。`_validate.py` 规划了上述 LIVE，本轮未留下执行回执；只记元数据基线。回执：`_adapter-audit/receipts/B_douyin_instagram_x/instagram__research_instagram_search/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把 Yahoo 索引结果当 Instagram 站内实时搜索；把空命中判死工具；把重定向解码后的链接当未验证的账号事实（需再查 profile）。
- **依赖**：标准库 `urllib.parse`、`re` + `bs4` + `requests`。
- **建议组合**：发现账号 → `research_instagram_profile.py` / `public_posts.py`；发现帖子 → `research_instagram_embed.py` / 评论链。

## scripts/adapters/instagram/research_instagram_session_replies.py

- **类型**：adapter / 使用用户本人授权会话的 Instagram 子评论分页器（需凭据，本审计不登录）。
- **能做什么**：读取环境变量 `AWR_SESSION_COOKIE`（仅在内存，不写盘），调用 `GET /api/v1/media/<media_id>/comments/<comment_id>/child_comments/?can_support_threading=true&permalink_enabled=false&min_id=<cursor>`（含 `X-IG-App-ID: 936619743392459`），按根逐页取子回复、按 id 去重并标记 `authorized=true`。
- **不能/边界**：**需要用户自己的会话 Cookie**，无凭据时直接门禁退出且不发网络请求；源码注释明确指出匿名态在 REST 子评论端点 302 至 `/accounts/login/`、多个 Relay doc_id 返回 `1675002 Unauthorized logged out query`；匿名根评论也收敛于约 2474–2484 条上限。会话值绝不写盘。
- **正确用法**（`--media-id`、`--output-dir` 必填；需先由用户自行提供会话环境）：
  ```powershell
  # 本审计禁止登录，仅展示语法；无 AWR_SESSION_COOKIE 时会门禁退出
  python -B -X utf8 "$S\adapters\instagram\research_instagram_session_replies.py" --media-id 123456789 --root-comment 456789 --pages-per-root 1 --timeout 5 --output-dir "$OUT\ig_session_replies"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:03:50+08:00` / `IMPORT 2026-12-27T17:03:49+08:00` / `COMPILE 2026-12-27T17:03:48+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\instagram\research_instagram_session_replies.py" --help`。`_validate.py` 规划了 `noauth` 门禁验证（显式移除 `AWR_SESSION_COOKIE`，仅用合成 ID，不发网络），但本轮未留下该回执；按“不登录”要求未补跑授权 LIVE。回执：`_adapter-audit/receipts/B_douyin_instagram_x/instagram__research_instagram_session_replies/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把本脚本当匿名工具（源码明确 `authorized=true` 且依赖 `AWR_SESSION_COOKIE`）；用匿名态去跑它并误判为脚本损坏；把其授权结果标成匿名证据；把匿名根评论上限 2474–2484 当精确平台保证。
- **依赖**：Python 标准库 `urllib.request` + `_paths` + 用户会话环境变量 `AWR_SESSION_COOKIE`（本审计不提供）。
- **建议组合**：仅在用户明确授权自身会话时作为匿名子回复路线（IgWatcher / Jina）的补证；所有匿名报告必须把两类证据分开标注。

## scripts/adapters/instagram/research_instagram_ssr_comments.py

- **类型**：adapter / 浏览器读取登出态 Instagram 帖子 SSR `__bbox` 评论。
- **能做什么**：新非持久浏览器打开公开帖，解析服务端渲染的 `comments_connection` 节点并保存 `page_info` cursor；不读 Cookie/token/资料；输出有界 SSR 首屏样本，恒 `complete=false`。
- **不能/边界**：独立 `/api/v1` 与 GraphQL 评论端点对登出态仍是登录边界；`--wait-ms`/`--timeout-ms` 影响 SSR 就绪；与纯 HTTP 版 `research_instagram_http_comments.py` 同源但实现路径不同（浏览器 vs 请求）。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\instagram\research_instagram_ssr_comments.py" --url https://www.instagram.com/p/DfajF1zvsbl/ --proxy http://127.0.0.1:7890 --wait-ms 5000 --timeout-ms 30000 --output-dir "$OUT\ig_ssr"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:03:52+08:00` / `IMPORT 2026-12-27T17:03:51+08:00` / `COMPILE 2026-12-27T17:03:51+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\instagram\research_instagram_ssr_comments.py" --help`。`_validate.py` 规划了 LIVE，本轮未留下执行回执；同轮 SSR 证据由 `research_instagram_http_comments.py`（9 条）与 `instagram_anon_pagination.mjs`（SSR 9 条）提供，不重复补跑。回执：`_adapter-audit/receipts/B_douyin_instagram_x/instagram__research_instagram_ssr_comments/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把 SSR 首屏当完整评论树；以为浏览器版能翻 GraphQL 游标（游标仍需匿名 Relay 路线）；把 `page_info.end_cursor` 存在当作已翻页；与纯 HTTP 版混淆实现差异。
- **依赖**：标准库 + `_paths` + `research_xhs_browser`（`PW_MJS`、`_node_exe`、`_node_modules`）→ Node/Playwright 浏览器桥。
- **建议组合**：纯 HTTP 足够时优先 `research_instagram_http_comments.py`；需要浏览器渲染证据或 SSR 与 Relay 对照时再用本脚本 + `instagram_anon_pagination.mjs`。

## scripts/adapters/instagram/research_instagram_toolzer_union.py

- **类型**：tool / 离线合并 ToolzerHub 评论窗口与既有 Instagram union 回执。
- **能做什么**：两种模式——`--shortcode`/`--limit`/`--proxy`/`--scraper` 触发内置 `instagram_scraper.py` 新鲜抓取，或 `--comments` 复用已有 ToolzerHub 评论 JSON；再与必填 `--prior-union` 做去重并集，输出带哈希的 union 结果。
- **不能/边界**：`--prior-union` 必填，缺之则 argparse 报错；复用模式不联网；不校验输入是否同帖；并集仍是有界样本；`--scraper` 需指向存在的 bundled `instagram_scraper.py`。
- **正确用法**（`--prior-union`、`--output-dir` 必填；二选一 `--comments` 或 `--shortcode`）：
  ```powershell
  python -B -X utf8 "$S\adapters\instagram\research_instagram_toolzer_union.py" --comments "$R\fixtures\toolzer_comments.json" --prior-union "$R\fixtures\toolzer_prior_union.json" --output-dir "$OUT\ig_toolzer_union"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:03:54+08:00` / `IMPORT 2026-12-27T17:03:53+08:00` / `COMPILE 2026-12-27T17:03:53+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\instagram\research_instagram_toolzer_union.py" --help`。`_validate.py` 规划了复用模式离线夹具测试（`fixtures/toolzer_comments.json`、`fixtures/toolzer_prior_union.json`）但未留下执行回执；报告仅记元数据与夹具，不补跑。回执：`_adapter-audit/receipts/B_douyin_instagram_x/instagram__research_instagram_toolzer_union/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：以为 `--prior-union` 可省；把 `--comments` 复用模式当新鲜抓取；把两个不同帖子的回执并集；把并集结果当完整评论全集。
- **依赖**：Python 标准库 + `_paths` + 可选 `assets/instagram-loggedout-1.6.154/instagram_scraper.py`（仅新鲜抓取模式）。
- **建议组合**：与 `research_instagram_loggedout_comments.py`、`research_instagram_public_graphql.py` 同家族串联，做增量去重并集；跨源（anon/IgWatcher/Jina）并集用 `research_instagram_comment_union.py`。

## scripts/adapters/instagram/research_instagram_video_media.py

- **类型**：adapter / Instagram 公开 Reel/帖子视频匿名全读（embed → CDN → 帧/音轨/本地 ASR）。
- **能做什么**：从第一方公开 embed HTML 的 relay 数据解析签名 CDN 视频 URL，经匿名代理下载 mp4，保留原字节并调用强制媒体阅读器生成帧、联系表、AAC 音频、本地 ASR 与流元数据；签名 URL 值不落盘（仅 host/path/SHA-256），`complete=false`，视觉语义需模型审阅。
- **不能/边界**：`READER=HERE/"research_media_full_read.py"` 与 `douyin`/`x` 媒体脚本同样指向本目录文件（需核实该阅读器实际路径是否可解析）；`--max-filesize-mb` 默认较大，一口气读取可达 60MB，审计不跑真实下载；无登录/Cookie/资料/验证码/身份轮换。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\instagram\research_instagram_video_media.py" --url https://www.instagram.com/reel/<SHORTCODE>/ --proxy http://127.0.0.1:7890 --timeout 60 --max-filesize-mb 20 --frame-count 6 --asr-seconds 30 --output-dir "$OUT\ig_video_media"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:03:56+08:00` / `IMPORT 2026-12-27T17:03:55+08:00` / `COMPILE 2026-12-27T17:03:55+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\instagram\research_instagram_video_media.py" --help`。`_validate.py` 规划的是 `OFFLINE_TEST`（`_offline_examples.py ig_video_media`）仅做解析器/路径静态检查，未留下执行回执；基于审计预算未跑媒体下载。回执：`_adapter-audit/receipts/B_douyin_instagram_x/instagram__research_instagram_video_media/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把 embed 元数据成功当视频文件可用；忽略 60MB 单读预算与本地 READER 路径；把 ASR 文本当完整视觉结论；把签名的 CDN URL 当可长期复用的公开链接。
- **依赖**：标准库 `urllib.request`（代理）、`_paths` + `research_media_full_read.py` + 子进程/ffmpeg 等媒体栈。
- **建议组合**：与 `research_instagram_embed.py`（embed 元数据）配合；若只需帖子身份/文本评论，用 embed + HTTP SSR 即可，避免媒体下载。

## scripts/adapters/x/research_anon_tweet.py

- **类型**：adapter / anonTweet 公共 BFF API 匿名读取 X/Instagram（`search`、`replies`、`list`、`ig` 四模式）。
- **能做什么**：无 Cookie/token/资料调用 anonTweet 公共 BFF，按服务返回的 `nextCursor` 翻页（`--pages`、`--cursor`），输出有界样本，恒 `complete=true` 不声称。
- **不能/边界**：依赖第三方 BFF 可用性与限制；`--mode` 必填；默认无代理，可选 `--proxy`；样本有界，不保证完整线程或全量搜索；`--identifier` 与模式参数的对应需按源码/回执核对。
- **正确用法**（`--mode`、`--output-dir` 必填；`search` 用 `--query`）：
  ```powershell
  python -B -X utf8 "$S\adapters\x\research_anon_tweet.py" --mode search --query OpenAI --pages 1 --proxy http://127.0.0.1:7890 --timeout 15 --output-dir "$OUT\anon_tweet"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:04:00+08:00` / `IMPORT 2026-12-27T17:03:58+08:00` / `COMPILE 2026-12-27T17:03:58+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\x\research_anon_tweet.py" --help`。`_validate.py` 规划了 `--mode search --query OpenAI --pages 1` LIVE，本轮未留下执行回执；报告只记元数据基线。回执：`_adapter-audit/receipts/B_douyin_instagram_x/x__research_anon_tweet/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把第三方 BFF 当 X 官方接口；把有界样本当全量搜索/完整回复树；以为 `--mode ig` 是 Instagram 官方接口；把 `CLI_HELP OK` 当该 BFF 本轮可达。
- **依赖**：Python 标准库 `urllib.request` + `_paths` + anonTweet 公共 BFF + 可选代理。
- **建议组合**：与 X 的 Nitter 家族、FxTwitter 家族互为旁证；`replies` 模式可与 `research_x_twitterviewer.py` 对照。

## scripts/adapters/x/research_nitter_instances.py

- **类型**：adapter / Nitter 匿名实例可用性探测（兼 `pick_instance()` 供 `research_nitter_public.py --instance auto` 使用）。
- **能做什么**：对一小组公开候选实例各发一次无凭据 GET，保存原始响应与 SHA-256 回执；仅当公开 RSS 路由返回 HTTP 200 且至少有一条可解析公开 status 才判可用；403/429/机器人检查/空 feed/传输失败均作为边界证据记录，不绕过不重试。
- **不能/边界**：候选集较小，可能全部失效；`--instances` 可指定逗号分隔裸主机名；`--insecure-tls` 仅用于本地拦截代理并写进回执；不读 Cookie/token/资料。
- **正确用法**（`--output-dir` 必填，`--handle` 或 `--query` 提供 canary）：
  ```powershell
  python -B -X utf8 "$S\adapters\x\research_nitter_instances.py" --handle OpenAI --instances nitter.mie.foundation --proxy http://127.0.0.1:7890 --timeout 12 --output-dir "$OUT\nitter_instances"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:04:02+08:00` / `IMPORT 2026-12-27T17:04:01+08:00` / `COMPILE 2026-12-27T17:04:01+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\x\research_nitter_instances.py" --help`。`_validate.py` 规划了上述 LIVE，本轮未留下执行回执；只记元数据基线。回执：`_adapter-audit/receipts/B_douyin_instagram_x/x__research_nitter_instances/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把 403/429/空 feed 当脚本故障（这是设计上的边界证据）；忽略“timeline 可用不等于 search/status 可用”（需 `research_nitter_readiness.py` 逐能力探测）；把候选实例列表当永久可用清单。
- **依赖**：Python 标准库 `urllib.parse` + `_paths` + `research_nitter_public` 的 `pick_instance()` 关系 + 可选代理。
- **建议组合**：先本脚本或 `research_nitter_readiness.py` 选实例，再交 `research_nitter_public.py` / `research_nitter_search_rss_1180.py` / `research_x_list_public.py` / `research_x_following_public.py`。

## scripts/adapters/x/research_nitter_public.py

- **类型**：adapter / 匿名 Nitter 镜像公开 X 页面读取（timeline / search / status，HTML 或 RSS）。
- **能做什么**：从 Nitter 公共 HTML/RSS 读取 timeline、search、status，沿站点“Load more”公开游标翻页（`--pages`、`--page-delay`），保存原始响应与 SHA-256；`--instance auto` 可调用 `pick_instance()`；RSS 默认 feed-reader UA、HTML 用浏览器 UA；机器人检查/限流/区域跳转立即停止并记录边界。
- **不能/边界**：默认实例 `nitter.mie.foundation`，镜像稳定性有限；不读 Cookie/token/资料，不绕 403/429/挑战；结果恒 `complete=false`（镜像无法证明隐藏/删除不存在）；`--insecure-tls` 仅用于本地拦截代理。
- **正确用法**（`--mode`、`--output-dir` 必填；`timeline` 用 `--handle`）：
  ```powershell
  python -B -X utf8 "$S\adapters\x\research_nitter_public.py" --mode timeline --handle OpenAI --instance nitter.mie.foundation --format rss --pages 1 --proxy http://127.0.0.1:7890 --timeout 12 --output-dir "$OUT\nitter_public"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:04:03+08:00` / `IMPORT 2026-12-27T17:04:03+08:00` / `COMPILE 2026-12-27T17:04:03+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\x\research_nitter_public.py" --help`。`_validate.py` 规划了上述 LIVE，本轮未留下执行回执；帮助文本中的 2026-11-18 数字属于历史说明，本报告不作为本轮实测引用。回执：`_adapter-audit/receipts/B_douyin_instagram_x/x__research_nitter_public/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把镜像 403/429/挑战当可绕过的解析错误；把单个实例成功推广到所有 X 数据完整；忽略 RSS 与 HTML 的 UA 差异；把帮助文本历史达标数字当本轮结果；`--mode status` 对应 `--post-id`/`--status-url`，与 `--handle` 不混用。
- **依赖**：Python 标准库 `xml.etree`、`ssl`、`html` + `_paths` + `research_nitter_readiness` + 可选代理。
- **建议组合**：与 `research_nitter_readiness.py`（能力级预检）、`research_nitter_instances.py`（实例发现）、`research_nitter_rss_union.py`（多份 RSS 并集）成链。

## scripts/adapters/x/research_nitter_readiness.py

- **类型**：adapter / Nitter 逐能力匿名就绪探测器（带新鲜度 canary）。
- **能做什么**：独立探测每个能力（timeline/search/status 等），RSS 用公共 feed-reader UA、HTML 用浏览器 UA，把挑战页识别为 `BOT_CHECK` 而非解析错误，并要求新鲜度 canary 才选用实例；逐次探测保存原始字节与 SHA-256。
- **不能/边界**：`--capabilities`、`--output-dir` 必填；`--no-canary` 会放弃新鲜度保证；`--max-age-hours` 控制时效阈值；不读 Cookie/token/资料，不绕挑战。
- **正确用法**（`--output-dir` 必填，`--capabilities` 建议明确）：
  ```powershell
  python -B -X utf8 "$S\adapters\x\research_nitter_readiness.py" --capabilities timeline --instances nitter.mie.foundation --handle OpenAI --response-format rss --proxy http://127.0.0.1:7890 --timeout 12 --output-dir "$OUT\nitter_readiness"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:04:05+08:00` / `IMPORT 2026-12-27T17:04:04+08:00` / `COMPILE 2026-12-27T17:04:04+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\x\research_nitter_readiness.py" --help`。`_validate.py` 规划了上述 LIVE，本轮未留下执行回执；只记元数据基线。回执：`_adapter-audit/receipts/B_douyin_instagram_x/x__research_nitter_readiness/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把 timeline 通过当成 search/status 也可用（本脚本存在意义就是反例）；把挑战页当 XML/HTML 解析 bug；用 `--no-canary` 后仍声称“最新”；把 `BOT_CHECK` 当可自动绕过项。
- **依赖**：Python 标准库 `email.utils`、`urllib.parse` + `_paths` + `research_nitter_public` 的候选集/解析逻辑 + 可选代理。
- **建议组合**：所有 Nitter 系脚本（`research_nitter_public.py`、`research_nitter_search_rss_1180.py`、`research_x_list_public.py`、`research_x_following_public.py`）的前置能力门禁。

## scripts/adapters/x/research_nitter_rss_union.py

- **类型**：tool / 离线确定性合并 Nitter 搜索 RSS 回执。
- **能做什么**：读取多个已保存的 `research_nitter_search_rss_v1` 回执（`--receipts` 可多次传），按 status id 去重、保留来源并写 SHA-256 绑定的并集结果；完全不联网、不读凭据。
- **不能/边界**：输入必须是匹配结构的已有 RSS 回执；不验证时间一致性或同查询语义；并集仍是有界样本，不升级为全量声明。
- **正确用法**（`--receipts` 至少 1 个、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\x\research_nitter_rss_union.py" --receipts "$R\fixtures\nitter_a.json" "$R\fixtures\nitter_b.json" --label B_union --output-dir "$OUT\nitter_rss_union"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:04:07+08:00` / `IMPORT 2026-12-27T17:04:06+08:00` / `COMPILE 2026-12-27T17:04:06+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\x\research_nitter_rss_union.py" --help`。`_validate.py` 规划了离线夹具并集（`fixtures/nitter_a.json`、`nitter_b.json`），但未留下执行回执；按当前 receipts 只记元数据基线。回执：`_adapter-audit/receipts/B_douyin_instagram_x/x__research_nitter_rss_union/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把离线并集当新抓取；合并不同 schema 的回执；把去重后计数当 X 全量；忽略 `--label` 只用于溯源标记。
- **依赖**：Python 标准库 + `_paths`。
- **建议组合**：接在 `research_nitter_search_rss_1180.py` 多轮/多查询输出之后做证据合成。

## scripts/adapters/x/research_nitter_search_rss_1180.py

- **类型**：adapter / 匿名 Nitter 搜索 RSS 公开 X 结果读取（固定出口，单 GET/查询形状）。
- **能做什么**：按 `--instance`、`--queries`（`|` 分隔多个查询形状）依次 GET 公开搜索 RSS，保存原始 XML 与 SHA-256，按 status id 去重；`--ua-family`、`--pause-seconds`、`--insecure-tls` 可调；不绕验证码/不重试/不轮换身份；结果恒 `complete=false`。
- **不能/边界**：搜索 RSS 路由常被 Gandalf/Anubis/Cloudflare 挑战挡住（即便 timeline 可用）；依赖实例与固定出口；每个查询一次 GET，无自动重试；不读凭据。
- **正确用法**（`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\x\research_nitter_search_rss_1180.py" --instance nitter.mie.foundation --queries "from:OpenAI" --pause-seconds 0 --timeout 12 --proxy http://127.0.0.1:7890 --output-dir "$OUT\nitter_search_rss"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:04:08+08:00` / `IMPORT 2026-12-27T17:04:07+08:00` / `COMPILE 2026-12-27T17:04:07+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\x\research_nitter_search_rss_1180.py" --help`。`_validate.py` 规划了上述 LIVE，本轮未留下执行回执；只记元数据基线。回执：`_adapter-audit/receipts/B_douyin_instagram_x/x__research_nitter_search_rss_1180/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：因 timeline 可用就断言搜索 RSS 必可用；把挑战页当“0 条结果”；把单次 XML 当全量搜索；忽略 `--queries` 是 `|` 分隔的查询形状而非空格分词。
- **依赖**：Python 标准库 + `_paths` + `research_nitter_public`、`research_nitter_readiness` 的解析/UA 辅助 + 可选代理。
- **建议组合**：前置 `research_nitter_readiness.py --capabilities search`，多轮结果交 `research_nitter_rss_union.py`；也可与 `research_x_public.py --mode search` 对照。

## scripts/adapters/x/research_x_adlicio_profile.py

- **类型**：adapter / 通过公开 viewer 读取 X 用户资料有界样本。
- **能做什么**：新非持久匿名浏览器打开 viewer 公共工具页，页面自身公共端点按 `--handle`/`--url` 取公开资料样本；输出 `complete=false`，不读/导出/存 Cookie/token/资料。
- **不能/边界**：有界样本，计数为提示；依赖 viewer 页面可用；无登录/付费 API；与 Instagram 版 `research_instagram_adlicio.py` 是不同脚本但同一 viewer 家族。
- **正确用法**（`--url` 或 `--handle`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\x\research_x_adlicio_profile.py" --handle OpenAI --max-posts 5 --timeout 30 --output-dir "$OUT\x_adlicio_profile"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:04:11+08:00` / `IMPORT 2026-12-27T17:04:09+08:00` / `COMPILE 2026-12-27T17:04:09+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\x\research_x_adlicio_profile.py" --help`。`_validate.py` 规划了上述 LIVE，本轮未留下执行回执；只记元数据基线。回执：`_adapter-audit/receipts/B_douyin_instagram_x/x__research_x_adlicio_profile/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把 `--max-posts 5` 当硬上限或全量；把 viewer 自身站点会话当读取用户 Cookie；把资料样本当完整时间线。
- **依赖**：标准库 + `_paths`、`research_tumblr_notes` 浏览器桥（Node/Playwright）。
- **建议组合**：与 `research_x_guest_gql.py --mode timeline`、`research_x_syndication_timeline.py` 对照公开资料/时间线。

## scripts/adapters/x/research_x_cli.py

- **类型**：adapter / 封装本地 `x-cli` 二进制的匿名 X 读取（仅 tier 0 syndication/oEmbed 与 tier 1 站点签发 guest GraphQL）。
- **能做什么**：`--mode {replies,thread,timeline,tweet,user}`，代理仅通过本进程环境传递且不写入回执；绝不导入会话 Cookie，绝不调用 `auth`/`search`/`home`/`followers`/`following`/`bookmarks` 或任何写命令；保存哈希与结果。
- **不能/边界**：依赖 `assets/x-cli/x.exe` 与 `manifest.json` 存在；不支持搜索/关注流/书签；`--guest` 决定是否走 guest GraphQL；`--limit`/`--timeout` 有界；输出上限 16MB stdout/64KB stderr。
- **正确用法**（`--mode`、`--output-dir` 必填；`timeline` 用 `--handle`）：
  ```powershell
  python -B -X utf8 "$S\adapters\x\research_x_cli.py" --mode timeline --handle OpenAI --guest --limit 3 --timeout 20 --proxy http://127.0.0.1:7890 --output-dir "$OUT\x_cli"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:04:14+08:00` / `IMPORT 2026-12-27T17:04:13+08:00` / `COMPILE 2026-12-27T17:04:13+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\x\research_x_cli.py" --help`。`_validate.py` 规划了上述 LIVE，本轮未留下执行回执；只记元数据基线。回执：`_adapter-audit/receipts/B_douyin_instagram_x/x__research_x_cli/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把 `x-cli` 的全部子命令当作本适配器可用（本适配器白名单仅 tier0/tier1 五模式）；以为 `--mode search` 可用；把 `--guest` 当导入用户会话；忽略二进制资产路径依赖。
- **依赖**：标准库 + `_paths` + `assets/x-cli/x.exe`、`manifest.json` + 可选代理。
- **建议组合**：与 `research_x_guest_gql.py`（同样 guest GraphQL 路线）、`research_x_syndication_timeline.py`（tier 0）对照；搜索改走 Nitter/FxTwitter 家族。

## scripts/adapters/x/research_x_following_public.py

- **类型**：adapter / 经 Nitter 读取公开 X 关注图谱并可选重建时间线。
- **能做什么**：读取公开 `/<user>/following`（非登录态关注账号图谱，含显示名与 bio），`--following-pages` 沿 show-more 游标翻页；`--expand-timelines N` 取前 N 个被关注账号的最新公开帖按时间归并（不是 X 的账号排序 Following 流）；`--resume-expansions` 续跑失败账号；`--expand-pause` 缓解 Nitter 429；实例会探测，只报能应答者。
- **不能/边界**：X 自身 Following 时间线是账号作用域，匿名不可读；本脚本明确提供“图谱 + 按同一群体的时间归并”替代而非等价；回复展开过多易触发 Nitter `http_429`；不读 Cookie/token/账号。
- **正确用法**（`--target`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\x\research_x_following_public.py" --target OpenAI --expand-timelines 0 --following-pages 1 --timeout 8 --proxy http://127.0.0.1:7890 --output-dir "$OUT\x_following_public"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:04:16+08:00` / `IMPORT 2026-12-27T17:04:15+08:00` / `COMPILE 2026-12-27T17:04:15+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\x\research_x_following_public.py" --help`。`_validate.py` 规划了上述 LIVE，本轮未留下执行回执；只记元数据基线。回执：`_adapter-audit/receipts/B_douyin_instagram_x/x__research_x_following_public/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把归并时间线当 X 的 `/home` 排序流；把 `--expand-timelines 0` 当出错；忽略 `--expand-pause` 与 429 的关系；把 Nitter 图谱当 X 官方 API 全量关注列表。
- **依赖**：Python 标准库 `urllib.error`/`urllib.parse` + `_paths` + Nitter 镜像 + 可选代理。
- **建议组合**：与 `research_nitter_readiness.py` 先确认实例可用；`--resume-expansions` 用于长列表断点补采；公开 List 替代流可用 `research_x_list_public.py`。

## scripts/adapters/x/research_x_guest_gql.py

- **类型**：adapter / X 匿名 guest GraphQL 公开资料时间线/单帖读取。
- **能做什么**：`--mode {timeline,tweet}`，站点签发 guest token 与公共 web bearer 仅存内存、不写回执；`--pages`、`--count` 分页；无账号/用户 Cookie/付费 API key。
- **不能/边界**：仅公开 profile timeline 与 tweet；X 的 `SearchTimeline` 与登录态 Following 流仍在登录墙后；guest token 失效需重跑而非绕验证码；不读凭据。
- **正确用法**（`--output-dir` 必填，`timeline` 用 `--handle`）：
  ```powershell
  python -B -X utf8 "$S\adapters\x\research_x_guest_gql.py" --mode timeline --handle OpenAI --pages 1 --count 20 --proxy http://127.0.0.1:7890 --timeout 15 --output-dir "$OUT\x_guest_gql"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:04:17+08:00` / `IMPORT 2026-12-27T17:04:17+08:00` / `COMPILE 2026-12-27T17:04:16+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\x\research_x_guest_gql.py" --help`。`_validate.py` 规划了 `--mode tweet --post-id 20` LIVE，本轮未留下执行回执；只记元数据基线。回执：`_adapter-audit/receipts/B_douyin_instagram_x/x__research_x_guest_gql/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：`--mode timeline --query ...` 以为能搜索（搜索被登录挡）；把内存 guest token 当用户 token；把 guest GraphQL 成功当可 read following/home；把 `--pages` 当全量保证。
- **依赖**：Python 标准库 `urllib.error` + `_paths` + 站点匿名 guest token 端点 + 可选代理。
- **建议组合**：与 `research_x_cli.py --guest`、`research_x_syndication_timeline.py` 对照公开时间线；搜索/关注图谱转 Nitter 家族。

## scripts/adapters/x/research_x_list_public.py

- **类型**：adapter / 公开 X List 时间线匿名读取（Nitter `/i/lists/<id>` HTML 与 RSS）。
- **能做什么**：以公开 List ID/URL 读取 `/i/lists/<id>` 与 `/i/lists/<id>/rss`，`--max-items` 截断，输出带 `<guid>`=tweet id、`<dc:creator>`=作者、`<pubDate>`=时间的公开列表时间线；帮助文本将其定位为匿名 follow-stream 近似替代（列表所有者已筛选账号，公开可读）。
- **不能/边界**：`/@name/lists` 不被 Nitter 支持，只接受 `/i/lists/<id>`；需要已知公开列表 ID（本轮审计候选 `2054086475990684084` 来自公开 web 索引）；3 实例 × 3 尝试可能耗尽短超时；不读 Cookie/账号。
- **正确用法**（`--list`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\x\research_x_list_public.py" --list 2054086475990684084 --max-items 3 --timeout 5 --proxy http://127.0.0.1:7890 --output-dir "$OUT\x_list_public"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:04:19+08:00` / `IMPORT 2026-12-27T17:04:18+08:00` / `COMPILE 2026-12-27T17:04:18+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\x\research_x_list_public.py" --help`。`_validate.py` 规划了上述有界 LIVE（60s 上限），本轮未留下执行回执；帮助文本中 101/98/95 条为历史测量，不作为本轮实测。回执：`_adapter-audit/receipts/B_douyin_instagram_x/x__research_x_list_public/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：传 `@handle/lists` 路径（Nitter 不支持）；把公开 List 当某账号的个性化 `/home`；忽略实例探测的超时放大；把历史 101 条当本轮结果。
- **依赖**：Python 标准库 `urllib.error`/`urllib.parse` + `_paths` + Nitter 镜像 + 可选代理。
- **建议组合**：与 `research_x_following_public.py` 同为“匿名替代流”两条路线；先跑 `research_nitter_readiness.py` 确认实例。

## scripts/adapters/x/research_x_public.py

- **类型**：adapter / FxTwitter 多模式匿名公开 X 读取器（`conversation`、`search`、`status`、`syndication`、`thread`、`timeline`、`trends`、`users`）。
- **能做什么**：`--mode` 八选一，`--output-dir` 必填；支持 `--query`、`--handle`、`--post-id`、`--feed`、`--ranking`、`--count`、`--cursor`、`--pages`（沿 FxTwitter timeline/conversation 游标翻页，默认 20）、`--timeout`、`--proxy`、`--reuse-existing`；输出 `x-public-result.json` 与 SHA-256 证据。
- **不能/边界**：无内置模式说明（帮助文本只有参数列表），需按模式配齐对应参数；依赖 FxTwitter 公共端点与代理稳定性；`--reuse-existing` 需结合输出目录状态理解；匿名有界，不声称完整树。
- **正确用法**（`--mode`、`--output-dir` 必填；`status` 用 `--post-id`）：
  ```powershell
  python -B -X utf8 "$S\adapters\x\research_x_public.py" --mode status --post-id 20 --count 1 --pages 1 --timeout 15 --proxy http://127.0.0.1:7890 --output-dir "$OUT\x_public"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:04:21+08:00` / `IMPORT 2026-12-27T17:04:21+08:00` / `COMPILE 2026-12-27T17:04:21+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\x\research_x_public.py" --help`。`_validate.py` 规划了上述 LIVE，本轮未留下执行回执；只记元数据基线。回执：`_adapter-audit/receipts/B_douyin_instagram_x/x__research_x_public/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：`--mode search` 不提供 `--query` 或 `--mode timeline` 不提供 `--handle`；把 `--pages 20` 默认当已翻 20 页；把 `--reuse-existing` 当读取旧缓存（需核实该标志行为）；把所有模式当同一 JSON schema。
- **依赖**：标准库 + `_paths` + `subprocess`（内部调用 FxTwitter 读取组件）+ 可选代理。
- **建议组合**：`status`/`conversation` 与 `research_x_syndication_timeline.py`、`research_x_twitterviewer.py` 对照；视频媒体走 `research_x_video_media.py`（同 FxTwitter 家族）。

## scripts/adapters/x/research_x_syndication_timeline.py

- **类型**：adapter / X 匿名 syndication embed 公开资料时间线。
- **能做什么**：调用站点常规公开小组件端点，返回有界完整公开帖窗口与互动计数；不读 Cookie/token/资料/账号；输出 `x-syndication-timeline-result.json`，不声称完整覆盖。
- **不能/边界**：仅嵌入小组件可见窗口；无搜索/关注流；`--screen-name` 必填；有界样本。
- **正确用法**（`--screen-name`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\x\research_x_syndication_timeline.py" --screen-name OpenAI --proxy http://127.0.0.1:7890 --timeout 12 --output-dir "$OUT\x_syndication"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:04:23+08:00` / `IMPORT 2026-12-27T17:04:23+08:00` / `COMPILE 2026-12-27T17:04:22+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\x\research_x_syndication_timeline.py" --help`。`_validate.py` 规划了上述 LIVE，本轮未留下执行回执；只记元数据基线。回执：`_adapter-audit/receipts/B_douyin_instagram_x/x__research_x_syndication_timeline/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把小组件窗口当账号全量时间线；与 `research_x_public.py --mode syndication` 混为完全同一实现（不同入口）；以为 `--screen-name` 可传 `@` 前缀（通常需裸 handle）。
- **依赖**：Python 标准库 `html.unescape`、`urllib.request` + `_paths` + 可选代理。
- **建议组合**：与 `research_x_guest_gql.py --mode timeline`、`research_x_cli.py --mode timeline` 做三路公开时间线互证。

## scripts/adapters/x/research_x_twitterviewer.py

- **类型**：adapter / 匿名 TwitterViewer API 读取 X 对话回复、时间线、搜索。
- **能做什么**：`--mode {replies,timeline,search}`，credential-free GET 公共线程端点，内存翻页站点游标且不写回执，支持丰富筛选（`--all/--phrase/--any/--none/--tags/--from/--to/--mention/--since/--until/--lang/--min-replies/--min-likes/--min-reposts/--media/--verified/--exclude-replies/--include-reposts/--search-sorts`、`--sorts`、`--pages`）；不导入 Cookie/登录态/资料/token；样本恒 `complete=false`。
- **不能/边界**：依赖第三方 viewer 可用性；游标不落盘所以不能断点续跑；筛选参数多且模式相关（`replies` 用 `--post`/`--url`，`timeline` 用 `--handle`，`search` 用词过滤），错配会报错或空结果；不声称完整树。
- **正确用法**（`--output-dir` 必填；`replies` 用 `--post`）：
  ```powershell
  python -B -X utf8 "$S\adapters\x\research_x_twitterviewer.py" --mode replies --post 20 --sorts recent --pages 1 --timeout 15 --proxy http://127.0.0.1:7890 --output-dir "$OUT\x_twitterviewer"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:04:24+08:00` / `IMPORT 2026-12-27T17:04:23+08:00` / `COMPILE 2026-12-27T17:04:23+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\x\research_x_twitterviewer.py" --help`。`_validate.py` 规划了上述 LIVE，本轮未留下执行回执；只记元数据基线。回执：`_adapter-audit/receipts/B_douyin_instagram_x/x__research_x_twitterviewer/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把 `--sorts` 与 `--search-sorts` 混用；以为游标落盘可续页；把 viewer 可见回复树当全量；把 `--mode search` 当 X 官方搜索。
- **依赖**：标准库 + `_paths` + `requests` + TwitterViewer 公共 API + 可选代理。
- **建议组合**：`--mode replies` 与 `research_x_public.py --mode conversation`、`research_x_xcrap.py --mode replies` 对照；`--mode search` 与 Nitter RSS 对照。

## scripts/adapters/x/research_x_video_media.py

- **类型**：adapter / 通过 FxTwitter 状态 JSON 匿名读取 X 帖子视频（下载 + 帧/音轨/本地 ASR）。
- **能做什么**：从 `https://api.fxtwitter.com/status/<id>` 提取公开 mp4 变体，下载并调用强制媒体阅读器生成帧、联系表、AAC 音频、本地 ASR 与元数据；签名/令牌类值不写结果，保留原始 FxTwitter JSON 与 SHA-256；`complete=false`。
- **不能/边界**：`READER=HERE/"research_media_full_read.py"` 指向本目录文件（需核实路径可解析）；无 `--max-bytes` 参数，仅 `--max-width` 选择变体，可能下载较大文件；无登录/Cookie/资料/验证码/身份轮换；语义审阅仍需模型完成。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\x\research_x_video_media.py" --url "https://x.com/jack/status/20" --proxy http://127.0.0.1:7890 --timeout 60 --max-width 1280 --frame-count 6 --asr-seconds 30 --output-dir "$OUT\x_video_media"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:04:25+08:00` / `IMPORT 2026-12-27T17:04:24+08:00` / `COMPILE 2026-12-27T17:04:24+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\x\research_x_video_media.py" --help`。`_validate.py` 的是 `OFFLINE_TEST`（`_offline_examples.py x_video_media`：纯解析器/选择器检查 + READER 路径存在性），未留下执行回执；基于预算未跑视频下载。回执：`_adapter-audit/receipts/B_douyin_instagram_x/x__research_x_video_media/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：把 `--max-width` 当下载字节上限；把 FxTwitter JSON 成功当媒体文件必可下；忽略本地 READER 路径；把 ASR/抽帧当完整语义结论；把非视频帖子当必有 mp4 变体。
- **依赖**：Python 标准库 `urllib.request` + `_paths` + `research_media_full_read.py` + FxTwitter 公共端点 + 可选代理。
- **建议组合**：先由 `research_x_public.py --mode status` 或 `research_x_twitterviewer.py` 确认帖子含视频，再跑本脚本；纯文本对话不要走媒体链。

## scripts/adapters/x/research_x_xcrap.py

- **类型**：adapter / XCrap keyless 公共 API 匿名有界 X 读取（tweet/replies/thread/search/user_tweets/auto）。
- **能做什么**：单次普通 HTTPS GET，保存原始字节、哈希与限流响应头；`--mode`、`--query`/`--url`/`--handle`、时间范围、排序、`--cursor`、`--count`、`--max-tweets`、`--exclude-replies`、`--media-only`、`--max-items`、`--timeout`；不用账号/Cookie/token/资料，不自动重试，不声明完整树。
- **不能/边界**：无 `--proxy` 参数（Python `requests` 仅可通过标准 `HTTP(S)_PROXY` 环境变量走代理）；单次 GET 无重试，限流即记录边界；有界样本；`--mode` 与参数需匹配。
- **正确用法**（`--output-dir` 必填；`tweet` 用 `--url`）：
  ```powershell
  $env:HTTPS_PROXY='http://127.0.0.1:7890'; $env:HTTP_PROXY='http://127.0.0.1:7890'
  python -B -X utf8 "$S\adapters\x\research_x_xcrap.py" --mode tweet --url "https://x.com/jack/status/20" --max-items 1 --timeout 15 --output-dir "$OUT\x_xcrap"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T17:04:27+08:00` / `IMPORT 2026-12-27T17:04:25+08:00` / `COMPILE 2026-12-27T17:04:25+08:00` 均 `OK`；精确 CLI_HELP 命令 `python.exe -X utf8 "$S\adapters\x\research_x_xcrap.py" --help`。`_validate.py` 规划了经 `HTTP(S)_PROXY` 环境变量的 LIVE，本轮未留下执行回执；只记元数据基线。回执：`_adapter-audit/receipts/B_douyin_instagram_x/x__research_x_xcrap/_help.json`、`_import.json`、`_compile.json`。
- **常见误判**：直接传 `--proxy`（argparse 不识别，须设环境变量）；把限流头当可自动重试信号；把原始字节保存当完整线程；把 `--mode auto` 的推断结果当显式指定模式。
- **依赖**：`requests` + Python 标准库 + `_paths` + XCrap keyless 公共 API + 可选 `HTTP(S)_PROXY` 环境变量。
- **建议组合**：与 `research_x_public.py`、`research_x_twitterviewer.py` 对照同一 status/thread；本轮不重复跑已规划的 LIVE。

---

## 关键发现与判定摘要

1. **48/48 静态基线全绿**：COMPILE 48/48、IMPORT 47/47、CLI_HELP 47/47（`.mjs` 为 `node --check`），时间集中在 `2026-12-27T17:03:01`–`17:04:28+08:00`；回执目录逐脚本 stem 覆盖 48/48。
2. **Douyin 评论游标组合已验证**：`research_douyin_comments.py` 的 `--cursor 0 --count 10` 得 10 条、`pagination.cursor=10,has_more=1`；`--cursor 10 --count 10` 得 19 条、`cursor=20,has_more=1`（均 `total_hint=106`），与 `research_douyin_comments_pages.py` 内部逐页 `--cursor` 调用（`cursor_in=0` → `cursor_next=5`，10 条唯一评论）共同证明游标有效且窗口会重叠，须按 cid 去重。0 评论样本不能判死工具；本轮有真实中文评论与 106 提示可证。`--timeout 30` 的早期 `TIMEOUT` 是浏览器桥 60s 上限触发，调预算后成功。
3. **Douyin 回复“不可读”是历史误判**：旧 v1 端点 6 个变体均空 200（`research_douyin_reply_boundary.py`）、UI 点击不触发 reply RPC（`reply_gate.py`：`reply_requests=0`），但 v2 keyless 签名端点实测可用：`child_replies_sfkj.py` `service_status_code=0,item_count=1`；`reply_tree_sfkj.py` 与 `complete_reply_tree.py` 均给出 `complete=true`（后者 `roots_fully_covered=1,orphan_nodes=0`，按根覆盖核验，非全视频全量）。
4. **Instagram 匿名评论多路线有实测**：`instagram_anon_pagination.mjs` LIVE 得 14 条 GraphQL 评论（SSR 9 条，`doc_id=29066632289630283`，`has_next_page=true`），`research_instagram_http_comments.py` 纯 HTTP SSR 9 条，`research_instagram_adlicio.py` 98 评论 + 38 回复（`total_hint=15363`），`research_instagram_embed.py` 元数据 OK。**`research_instagram_loggedout_comments.py` 的多页由源码确认**：`--limit` 是根评论条数上限 1–5000，`client.comments(shortcode, limit)` 沿 `page_info.end_cursor` 循环，每次 GraphQL 页写一条 `receipts`，因此 `--limit 20` 不是“只取一页”；未留本轮 LIVE 回执，不把计划当实测，也不以 0 评论判死工具。
5. **静态/资产风险**：`research_douyin_video_media.py`、`research_instagram_video_media.py`、`research_x_video_media.py` 均把 `READER` 硬编码为各自 `HERE/research_media_full_read.py`（需核实实际存在性）；浏览器桥脚本可能解包浏览器资产到用户缓存；`research_instagram_session_replies.py` 明确依赖用户会话 `AWR_SESSION_COOKIE`，是唯一需要凭据的脚本，本审计未登录。
6. **未执行的计划验证不冒充实测**：X 家族与部分 Instagram 家族仅留下 `COMPILE/IMPORT/CLI_HELP` 元数据回执；`_validate.py` 的 live/offline 计划未产生对应执行文件。按“不重复跑已成功验证、只补缺口、挂起即终止记超时”的原则，本报告明确区分当前实测与基线，未引用历史案例数字作为本轮结论。

covered 48/48
