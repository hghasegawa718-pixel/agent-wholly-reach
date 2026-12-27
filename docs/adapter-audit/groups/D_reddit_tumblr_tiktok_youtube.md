# D_reddit_tumblr_tiktok_youtube：DRL 只读适配器审计报告

审计范围：`C:\Users\hghas\.codex\skills\deep-research-loop\scripts` 下清单 `groups/D_reddit_tumblr_tiktok_youtube.txt` 的 44 个脚本（Reddit 16、TikTok 8、Tumblr 12、YouTube 8）；未改动 DRL/AWR 任何源文件。所有时间均为 `Asia/Shanghai` ISO 8601，全部取自本次审计目录下的实时/离线回执，不引用历史案例。审计期间不登录、不付费、不发写操作；挂起或超时即终止并记录 TIMEOUT。

复现准备（下文命令沿用这些变量；`--output-dir` 需指向尚未消费的新目录，多个脚本会拒绝覆盖已有结果标记）：

```powershell
$S='C:\Users\hghas\.codex\skills\deep-research-loop\scripts'
$A='C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit'
$R="$A\receipts\D_reddit_tumblr_tiktok_youtube"
$OUT="$R\_manual_out"
$env:PYTHONUTF8='1'; $env:PYTHONDONTWRITEBYTECODE='1'
```

公共基线：44/44 的 `CLI_HELP` 均为 `2026-12-27T16:57:32+08:00`–`16:57:52+08:00`、exit 0（其中 36/37 为无 argparse 帮助输出的纯导入库，仍 exit 0）；证据在 `$R/help_runs/01.json`–`44.json` 与 `$R/_help_all.txt`。其中 LIVE（真实匿名网络调用）39 条、OFFLINE_TEST（本地 CLI 离线夹具）3 条、IMPORT（库函数导入夹具）3 条、CLI_HELP 44/44；无单独 `COMPILE` 回执，`--help` 进程已验证模块可加载。所有精确命令、stdout/stderr、退出码与产物清单见 `$R/live/<tag>/receipt.json` 及配套 `stdout.txt`、`stderr.txt`、`out/`。`status=OK` 仅代表进程/采集流程成功，绝大多数采集器按设计固定 `complete=false`；`EXIT_2/EXIT_1/EXIT_4/TIMEOUT` 的具体错误以回执为准，不代表脚本安装失败。

## scripts/adapters/reddit/research_adlicio_reddit_search.py

- **类型**：adapter / Reddit 评论关键词搜索（Adlicio 公共 BFF）。
- **能做什么**：匿名 POST 站点自有公共工具接口，按 `--keyword` 与 `--scope {all,subreddit,user,post}`（可带 `--target`）取有界匹配窗口，写 `adlicio-reddit-search-result.json`。
- **不能/边界**：不读登录/Cookie/token/浏览器资料，不用付费 key；服务窗口与匹配数均受限，`complete` 恒 false，不能从返回数推断平台总量；遇网络失败/超时不自动重试。
- **正确用法**（`--keyword`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\reddit\research_adlicio_reddit_search.py" --keyword reddit --scope all --timeout 20 --output-dir "$OUT\01_adlicio_search"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:17:00+08:00`–`17:17:48+08:00`，精确命令 `python -X utf8 -B "$S\adapters\reddit\research_adlicio_reddit_search.py" --keyword reddit --scope all --timeout 20 --output-dir "$R\live\01_adlicio_search\out"`（外层超时 35s、脚本 `--timeout 20`），`status=TIMEOUT`（47.49s 后 `taskkill /T /F` 终止）；stdout `{"schema":"research-adlicio-reddit-search-v1","status":"failed","scope":"all","matches_returned":0,"error":"adlicio_http_0","service_error":null,"retry_after_ms":null}`，落盘 1 个结果文件。回执：`_adapter-audit/receipts/D_reddit_tumblr_tiktok_youtube/live/01_adlicio_search/receipt.json`；CLI_HELP：`help_runs/01.txt`。
- **常见误判**：把 TIMEOUT 当“无匹配”；把 `matches_returned` 当全站命中数；以为同一 `--scope all` 会自动带 subreddit/user 约束（需 `--scope` + `--target`）。
- **依赖**：标准库 + 公共 Adlicio BFF；可选 `--proxy`。
- **建议组合**：作为关键词补线索；拿到 post id 后转脚本 6（GQL comments）或 7（light）读树，别把本脚本当完整检索索引。

## scripts/adapters/reddit/research_reddit_adlicio.py

- **类型**：adapter / Reddit 单帖评论有界采样（Adlicio 公共 viewer）。
- **能做什么**：一次性匿名浏览器打开 viewer 公共工具页，调用其公共端点读取帖子评论样本，写 `reddit-adlicio-result.json` 与原始响应；按 `--max-comments` 截断。
- **不能/边界**：不读取/导出/保存 Cookie、token 或浏览器资料；`complete` 恒 false，样本量受 viewer 窗口限制；会启动临时无头浏览器。
- **正确用法**（`--output-dir` 必填，`--url` 或 `--post-id` 至少一个）：
  ```powershell
  python -B -X utf8 "$S\adapters\reddit\research_reddit_adlicio.py" --url "https://www.reddit.com/r/reddit/comments/17e3dmj/" --output-dir "$OUT\02_reddit_adlicio" --max-comments 5 --timeout 30
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:17:48+08:00`–`17:18:05+08:00`，精确命令 `python -X utf8 -B "$S\adapters\reddit\research_reddit_adlicio.py" --url https://www.reddit.com/r/reddit/comments/17e3dmj/ --output-dir "$R\live\02_reddit_adlicio\out" --max-comments 5 --timeout 30`，`status=OK`（17.40s）：`{"schema":"research-reddit-adlicio-v1","http_status":200,"comment_count":10,"comment_hint":20,"sha256":"92a237d5...","complete":false}`；落盘 2 文件。回执：`live/02_reddit_adlicio/receipt.json`；CLI_HELP：`help_runs/02.txt`。
- **常见误判**：`comment_count=10` 超过 `--max-comments 5` 就以为参数失效（实际是 viewer 返回窗口）；`http_status=200` 不等于完整树（hint=20、complete=false）。
- **依赖**：标准库 + 临时匿名浏览器/桥 + Adlicio 公共端点。
- **建议组合**：与 6/7/16 交叉取样；评论树优先用 6（带 parent 链接）或 16（Redlib 游标），本脚本只作一条匿名旁证。

## scripts/adapters/reddit/research_reddit_archive.py

- **类型**：adapter / Arctic Shift 公开档案单快照评论树。
- **能做什么**：按帖子 URL 或裸 post id 请求 `/api/comments/tree`，展平嵌套树、保留原始响应，写 `reddit-archive-raw.json`、`reddit-archive-result.json`。
- **不能/边界**：无 Cookie/登录；档案约滞后实时 Reddit 15 分钟，删除/未归档帖不可得；单次快照非完整实时树，`complete=false`。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\reddit\research_reddit_archive.py" --url 17e3dmj --limit 10 --timeout 15 --output-dir "$OUT\03_reddit_archive"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:18:05+08:00`–`17:18:10+08:00`，精确命令 `python -X utf8 -B "$S\adapters\reddit\research_reddit_archive.py" --url 17e3dmj --limit 10 --timeout 15 --output-dir "$R\live\03_reddit_archive\out"`，`status=EXIT_2`：`{"schema":"research-reddit-archive-v1","status":"failed","roots":0,"comments":0,"max_depth":null,"error":"http_301"}`；原始响应为 nginx `301 Moved Permanently` HTML。回执：`live/03_reddit_archive/receipt.json`；CLI_HELP：`help_runs/03.txt`。
- **常见误判**：把 `301` 当帖子不存在或参数错误（本次是 Arctic Shift 上游重定向）；把档案快照当实时完整树。
- **依赖**：标准库 + Arctic Shift 公共 API；可选 `--proxy`（无凭据）。
- **建议组合**：上游 301/500 时优先切 7（Arctic Shift + PullPush 双源）或 6（GQL）；本脚本适合需要原始树快照证据时再试。

## scripts/adapters/reddit/research_reddit_arctic_window.py

- **类型**：adapter / Arctic Shift 时间窗双向分页评论采集器。
- **能做什么**：用 `/api/comments/search` 的 `after`/`before` Unix 秒窗口双向重叠翻页，按 comment id 去重，保存每页 gzip 原始响应与 SHA-256，可用 `--union-receipt` 与既有回执合并；写 `reddit-arctic-window-result.json`、`raw_pages/*.json.gz`。
- **不能/边界**：每页服务上限 100 行；无 Cookie/登录；仅当匿名窗口并集达到公开 hint 且双向停滞且响应干净时才可能声称覆盖；档案非实时。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\reddit\research_reddit_arctic_window.py" --url 17e3dmj --batch 5 --pages 1 --timeout 10 --retries 0 --output-dir "$OUT\04_arctic_window"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:18:10+08:00`–`17:18:21+08:00`，精确命令 `python -X utf8 -B "$S\adapters\reddit\research_reddit_arctic_window.py" --url 17e3dmj --batch 5 --pages 1 --timeout 10 --retries 0 --output-dir "$R\live\04_arctic_window\out"`，`status=EXIT_2`：`{"schema":"research-reddit-arctic-window-v1","status":"failed","page_count":2,"window_rows":0,"unique_window_comments":0,"prior_comments":0,"union_unique":0,"new_ids_over_prior":0,"stop_reasons":{"initial":"empty_or_error"}}`；asc 页 `http_301`、desc 页 `http_500`（`{"data":null,"error":"Technical difficulties"}`），落盘 3 文件。回执：`live/04_arctic_window/receipt.json`；CLI_HELP：`help_runs/04.txt`。
- **常见误判**：`page_count=2` 不是取到两页评论；`--retries 0` 时单次上游错误会直接终止双向遍历；`stop_reasons.initial=empty_or_error` 不等于该帖无评论。
- **依赖**：标准库 + Arctic Shift `/api/comments/search`。
- **建议组合**：与 3/7/9 同属 Arctic Shift 家族，上游故障时一起受影响；可用 `--union-receipt` 并入 6 的 GQL 回执做差集补充，但需确认 id 规范一致。

## scripts/adapters/reddit/research_reddit_fetcher.py

- **类型**：adapter / `reddit.fetcher.sh` 授权付费接口计划器（离线优先）。
- **能做什么**：读取内置官方 AI 目录、文档与匿名 402 回执，按 6 种 `--gap` 与 `--param` 生成一次可审计 GET 计划（`plan.json`）；仅显式 `--send` 且提供 `FETCHER_REDDIT_API_KEY` 时才发单次 GET。
- **不能/边界**：**不实现自动 x402 链上支付**；无 key 时 `--send` 直接失败且不发请求；不读 Cookie/登录/浏览器资料、不做身份轮换；按文档每次调用约 $0.002。
- **正确用法**（`--gap`、`--output-dir` 必填；`--param` 可重复）：
  ```powershell
  # 离线计划（不花钱、不发请求）
  python -B -X utf8 "$S\adapters\reddit\research_reddit_fetcher.py" --gap reddit_post --param id=17e3dmj --output-dir "$OUT\05_fetcher_plan"
  # 仅在用户自备 key 并授权付费时：
  # $env:FETCHER_REDDIT_API_KEY='...'; python ... --gap reddit_post --param id=17e3dmj --send --output-dir "$OUT\05_send"
  ```
- **当前实测**：`LIVE`（离线计划与无 key 门禁两条）。① `2026-12-27T17:18:21+08:00`–`17:18:23+08:00`，精确命令 `python -X utf8 -B "$S\adapters\reddit\research_reddit_fetcher.py" --gap reddit_post --param id=17e3dmj --timeout 10 --output-dir "$R\live\05_fetcher_plan\out"`，`status=OK`：`{"schema":"research-reddit-fetcher-licensed-v1","mode":"plan","plan_status":"planned","send_status":null,"gap":"reddit_post"}`；`plan.json` 给出 `GET https://reddit.fetcher.sh/api/post/17e3dmj`、`documented_price_usd_per_call=0.002`、`automatic_x402_payment=false`。② `2026-12-27T17:18:23+08:00`–`17:18:25+08:00`，精确命令同上加 `--send`，`status=EXIT_2`：`send_status=failed`，`result.json` 为 `FETCHER_REDDIT_API_KEY_not_configured`、`attempted=false`、`No request was sent and no payment was made.`。回执：`live/05_fetcher_plan/receipt.json`、`live/05_fetcher_send_nokey/receipt.json`；CLI_HELP：`help_runs/05.txt`。
- **常见误判**：把 `--send` 当自动付费/自动补洞；以为运行脚本就会扣费（实际无 key 时未发请求）；把 `plan_status=planned` 当已取到数据。
- **依赖**：标准库 + 内置目录/402 回执；发送需用户环境变量 `FETCHER_REDDIT_API_KEY`。
- **建议组合**：仅在免费匿名路径（6/7/16 等）全部失败且用户明确授权付费时作为最后手段；与其他脚本无数据管线耦合。

## scripts/adapters/reddit/research_reddit_gql.py

- **类型**：adapter / Reddit 官方 Android 客户端匿名 GraphQL（PostComments / SearchPosts）。
- **能做什么**：内存申请应用级匿名 token，调用公开持久化 GraphQL 操作按游标翻页、按排序读取评论树或搜索帖子，保留 `cursor_sha256`、`parent_links_resolved` 等，写 `reddit-gql-result.json`；token/loid/session 头不落盘。
- **不能/边界**：无账号/用户 Cookie/付费 key；`--pages` 默认 350、`--max-nodes` 默认 40000，预算较大需手动收紧；受服务端游标策略与限流影响，`complete=false`；输出目录已消费会拒写。
- **正确用法**（`--output-dir` 必填；`--mode comments` 需 `--post-id`/`--url`，`--mode search` 需 `--query`）：
  ```powershell
  python -B -X utf8 "$S\adapters\reddit\research_reddit_gql.py" --mode comments --post-id 17e3dmj --pages 1 --max-nodes 20 --count 25 --timeout 15 --output-dir "$OUT\06_reddit_gql"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:18:25+08:00`–`17:18:27+08:00`，精确命令 `python -X utf8 -B "$S\adapters\reddit\research_reddit_gql.py" --mode comments --post-id 17e3dmj --pages 1 --max-nodes 20 --count 25 --timeout 15 --output-dir "$R\live\06_reddit_gql\out"`，`status=OK`（2.50s）：`{"schema":"research-reddit-gql-v1","status":"ok","mode":"comments","pages":1,"post_id":"17e3dmj","comment_count_hint":20,"unique_comments":19,"cursors_pending":0,"sentinel_cursors_discovered":0,"branch_cursors_discovered":0}`；结果中 `title="The US Goes \"All In\" On China Chip Controls"`、`subreddit=geopolitics`、`parent_links_resolved=16`、`complete=false`。回执：`live/06_reddit_gql/receipt.json`；CLI_HELP：`help_runs/06.txt`。
- **常见误判**：把 19/20 当完整（`complete=false`）；以为 `--sorts` 会共享 `--pages`（每个排序各得一份预算）；把内存应用 token 当用户登录态。
- **依赖**：标准库 + Reddit Android 应用级匿名 GraphQL；可选 `--proxy`。
- **建议组合**：Reddit 首选主通道；多排序/多窗口结果交脚本 12 合并去重；与 7、16 对照可发现档案滞后或镜像差异。

## scripts/adapters/reddit/research_reddit_light.py

- **类型**：adapter / 轻量 Reddit 评论读取（Arctic Shift + PullPush 双公开档案）。
- **能做什么**：按时间戳翻页并对双档案按 comment id 合并，输出简短 `items`（id/parent_id/author/text/score/created_utc/subreddit）、`comments.json`、`result.json`。
- **不能/边界**：完全匿名、无 OAuth/Cookie；只读评论不读正文；档案快照滞后且受上游状态影响；`complete=false`。
- **正确用法**（`--output-dir` 必填，`--url`/`--post-id` 至少一个）：
  ```powershell
  python -B -X utf8 "$S\adapters\reddit\research_reddit_light.py" --post-id 17e3dmj --pages 1 --limit 5 --timeout 10 --output-dir "$OUT\07_reddit_light"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:18:27+08:00`–`17:18:55+08:00`，精确命令 `python -X utf8 -B "$S\adapters\reddit\research_reddit_light.py" --post-id 17e3dmj --pages 1 --limit 5 --timeout 10 --output-dir "$R\live\07_reddit_light\out"`，`status=OK`（27.86s）：`{"schema":"research-reddit-light-v1","retrieved_at":"2026-12-27T09:18:27.976381+00:00","platform":"reddit","post_id":"17e3dmj","login_free":true,"items":[...]}`；stdout 含 5 条真实评论（如 `k69gsvv`、`k67j87g`），落盘 `comments.json`（2495B）与 `result.json`（3241B）。回执：`live/07_reddit_light/receipt.json`；CLI_HELP：`help_runs/07.txt`。
- **常见误判**：以为 `--pages 1 --limit 5` 限制到 5 秒级完成（双档案顺序请求本次耗 27.86s）；把 `login_free=true` 当完整实时树；用本脚本读帖子标题/正文（它只读评论）。
- **依赖**：标准库 + Arctic Shift、PullPush 公开 API。
- **建议组合**：在 3/4 遇 Arctic Shift 301/500 时优先用本脚本（有 PullPush 补充）；帖子正文需另配脚本 9。

## scripts/adapters/reddit/research_reddit_oauth.py

- **类型**：adapter / Reddit OAuth 身份阶梯对照与 app-only 评论读取。
- **能做什么**：`--identity anonymous` 记录匿名 403 边界对照；`--identity app` 通过 `client_credentials` 申请 app-only token 读 `oauth.reddit.com` 公开树并展平 parent 边；`--credential-env` 只指定环境变量名，值不落盘/不打印。
- **不能/边界**：`app` 需要用户自备 `REDDIT_CLIENT_ID`/`REDDIT_CLIENT_SECRET`（默认变量名）；匿名身份已知 403 边界；`user` 为保留通道且必须标 `authorized=true`，不在匿名声明内；限流保留为失败、不自动重试；私有/隔离版块不可读。
- **正确用法**（`--post-id`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\reddit\research_reddit_oauth.py" --post-id 17e3dmj --identity anonymous --limit 5 --output-dir "$OUT\08_oauth_anonymous"
  # app-only（需自备凭据，本次未执行）：
  # python -B -X utf8 "$S\adapters\reddit\research_reddit_oauth.py" --post-id 17e3dmj --identity app --limit 5 --output-dir "$OUT\08_oauth_app"
  ```
- **当前实测**：`LIVE` 两条。① `2026-12-27T17:18:55+08:00`–`17:18:58+08:00`，精确命令 `python -X utf8 -B "$S\adapters\reddit\research_reddit_oauth.py" --post-id 17e3dmj --identity anonymous --limit 5 --timeout 12 --output-dir "$R\live\08_oauth_anonymous\out"`，`status=EXIT_2`：`status=http_403`、`error.code=ANONYMOUS_BLOCKED`、`boundary_confirmed=true`、`complete=false`，并保存 `anonymous-comments.json`（189908B，challenge 页）。② `2026-12-27T17:18:58+08:00`–`17:18:58+08:00`，精确命令 `python -X utf8 -B "$S\adapters\reddit\research_reddit_oauth.py" --post-id 17e3dmj --identity app --limit 5 --timeout 12 --output-dir "$R\live\08_oauth_app_nocreds\out"`，`status=EXIT_2`：`{"ok":false,"error":{"code":"NEED_SETUP","hint":"set REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET in the environment; values are never persisted"}}`，0 产物。回执：`live/08_oauth_anonymous/receipt.json`、`live/08_oauth_app_nocreds/receipt.json`；CLI_HELP：`help_runs/08.txt`。
- **常见误判**：把 `--identity app` 当用户登录（它是应用级无用户 token）；把 `anonymous-comments.json` 189908 字节当评论正文（实为 challenge HTML）；以为匿名模式能绕过 403。
- **依赖**：标准库 + Reddit OAuth `client_credentials`；`app` 需环境变量凭据。
- **建议组合**：用于记录匿名 403 边界或用户已有自有 Reddit app 时做实时对照；匿名采集首选 6/7/16，不必为此脚本申请凭据。

## scripts/adapters/reddit/research_reddit_post_body.py

- **类型**：adapter / Reddit 帖子自身标题与 selftext 读取（Arctic Shift posts 端点）。
- **能做什么**：按 `--url` 或 `--post-id` 调 `/api/posts/ids?ids=<id>`，用 `classify_body` 给出 `body_kind`/`body_url`，写结果包 `{ok,schema,platform,post_id,items[],body_kind,body_url,post{},...}`。
- **不能/边界**：不读评论；档案约滞后 15 分钟、删除/未归档帖不可得；`selftext` 上限 20000 字符；链接帖空 selftext 是帖子形态（`body` 即链接），并非读取失败；无 Cookie/登录。
- **正确用法**（`--output-dir` 必填，`--url`/`--post-id` 至少一个）：
  ```powershell
  python -B -X utf8 "$S\adapters\reddit\research_reddit_post_body.py" --post-id 17e3dmj --output-dir "$OUT\09_post_body" --timeout 15
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:18:58+08:00`–`17:19:04+08:00`，精确命令 `python -X utf8 -B "$S\adapters\reddit\research_reddit_post_body.py" --post-id 17e3dmj --timeout 15 --output-dir "$R\live\09_post_body\out"`，`status=EXIT_1`：`{"ok":false,"schema":"research-reddit-post-body-v1","post_id":"17e3dmj","items":[],"body_kind":null,"request":{"url":"https://arctic-shift.photon-reddit.com/api/posts/ids?ids=17e3dmj","status":301,"error":"http_301"},"error":{"code":"http_301","hint":"arctic shift posts endpoint did not answer"},"complete":false}`；落盘 2 文件。回执：`live/09_post_body/receipt.json`；CLI_HELP：`help_runs/09.txt`。
- **常见误判**：把链接帖 `body_kind` 空文本当失败；把 Arctic Shift 上游 301 当 post id 错误；以为本脚本能读评论树。
- **依赖**：标准库 + Arctic Shift `/api/posts/ids`。
- **建议组合**：与评论采集器（6/7/16）配对补齐“正文 + 评论”；同属 Arctic Shift 的 3/4 故障时，本脚本也会失败，可暂以 11 的公共 reader 路径或 6 的 `title` 字段补标题。

## scripts/adapters/reddit/research_reddit_public.py

- **类型**：adapter / Reddit 普通公开 `.json` 端点有界尝试。
- **能做什么**：请求 `<permalink>/.json?raw_json=1`，保存原始响应与 SHA-256、规范化评论，遇网络安全挑战即记录为平台边界而非破解。
- **不能/边界**：不登录、不解 CAPTCHA、不自动重试；要求 URL 含完整 post slug 路径（ `/r/<sub>/comments/<id>/<slug>/`），仅读一个 JSON 列表窗口，不声称完整树；403 challenge 立即停。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\reddit\research_reddit_public.py" --url "https://www.reddit.com/r/reddit/comments/17e3dmj/x/" --limit 2 --timeout 15 --output-dir "$OUT\10b_reddit_public_slug"
  ```
- **当前实测**：`LIVE` 两条。① `2026-12-27T17:19:04+08:00`–`17:19:04+08:00`，精确命令 `python -X utf8 -B "$S\adapters\reddit\research_reddit_public.py" --url https://www.reddit.com/r/reddit/comments/17e3dmj/ --limit 2 --timeout 15 --output-dir "$R\live\10_reddit_public\out"`，`status=EXIT_2`：`{"schema":"research-reddit-public-v1","status":"failed","error":"reddit_post_path_required","automatic_retries":false}`，0 产物。② `2026-12-27T17:20:34+08:00`–`17:20:36+08:00`，精确命令 `python -X utf8 -B "$S\adapters\reddit\research_reddit_public.py" --url https://www.reddit.com/r/reddit/comments/17e3dmj/x/ --limit 2 --timeout 15 --output-dir "$R\live\10b_reddit_public_slug\out"`，`status=EXIT_2`：`http_status=403`、`error.code=NETWORK_SECURITY_CHALLENGE`、`comments_returned=0`、`fallback=public_index_or_host_visible_text`，原始 189908B challenge HTML。回执：`live/10_reddit_public/receipt.json`、`live/10b_reddit_public_slug/receipt.json`；CLI_HELP：`help_runs/10.txt`。
- **常见误判**：把省略 slug 的短 permalink 当合法输入；把 403 challenge 当空帖；以为保存的 `reddit-public-raw.txt` 含帖子 JSON。
- **依赖**：标准库 + Reddit `.json` 公共端点。
- **建议组合**：主要作为 `13` 的证据分支与匿名边界对照；实际取数改用 6/7/16。

## scripts/adapters/reddit/research_reddit_read.py

- **类型**：adapter / Reddit 公共帖子三段回退链编排器。
- **能做什么**：依次尝试 `research_reddit_public.py`（直连 JSON）、`research_reddit_archive.py`（Arctic Shift 档案）、Agent Reach 公共 web reader（正文），把每阶段回执写入 `direct-json/`、`arctic-shift-archive/` 与 `reddit-read-result.json`。
- **不能/边界**：无 Cookie/登录/token；任一阶段失败不等价于完整读取；所有阶段均失败时 `selected=null`、`route=null`，绝不标 complete；需要带 slug 的完整 permalink 才可通过第一阶段格式校验。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\reddit\research_reddit_read.py" --url "https://www.reddit.com/r/reddit/comments/17e3dmj/x/" --timeout 10 --output-dir "$OUT\11b_reddit_read_slug"
  ```
- **当前实测**：`LIVE` 两条。① `2026-12-27T17:19:04+08:00`–`17:19:07+08:00`，短 permalink，精确命令 `python -X utf8 -B "$S\adapters\reddit\research_reddit_read.py" --url https://www.reddit.com/r/reddit/comments/17e3dmj/ --timeout 10 --output-dir "$R\live\11_reddit_read\out"`，`status=EXIT_2`：`{"schema":"research-reddit-read-v1","status":"failed","route":null}`，落盘 3 文件。② `2026-12-27T17:20:36+08:00`–`17:20:48+08:00`，带 slug permalink，精确命令 `python -X utf8 -B "$S\adapters\reddit\research_reddit_read.py" --url https://www.reddit.com/r/reddit/comments/17e3dmj/x/ --timeout 10 --output-dir "$R\live\11b_reddit_read_slug\out"`，`status=EXIT_2`：`status=failed,route=null`；`reddit-read-result.json` 三阶段全败：`reddit_public_json` 403 `NETWORK_SECURITY_CHALLENGE`、`arctic_shift_archive` http_500（`{"data":null,"error":"Technical difficulties"}`）、`agent_reach_web_read` returncode=2；落盘 5 文件。回执：`live/11_reddit_read/receipt.json`、`live/11b_reddit_read_slug/receipt.json`；CLI_HELP：`help_runs/11.txt`。
- **常见误判**：以为编排器失败就完全没有证据（实际三阶段独立回执均落盘）；把 `agent_reach_web_read` 失败当本脚本 bug；短 URL 与带 slug URL 的第一阶段行为不同。
- **依赖**：脚本 10、脚本 3、Agent Reach 公共 reader；标准库。
- **建议组合**：作为诊断性组合入口；稳定取数优先 6+9（GQL 评论 + posts 正文），档案不可用时不要指望 11 的回退链自动成功。

## scripts/adapters/reddit/research_reddit_receipt_union.py

- **类型**：离线工具 / Reddit GQL 多回执确定性并集。
- **能做什么**：读取多个含 `comments` 列表的回执，去掉 `t1_`/`t3_` 前缀按 id 去重合并，保留各来源路径与 SHA-256，写 `reddit-union-result.json`。
- **不能/边界**：纯本地、不联网、无凭据；只合并输入已存在的节点，不能补齐未采集页面；输出目录出现同名标记即拒写（`output_directory_already_consumed`）；`complete=false`。
- **正确用法**（`--receipts` 一个或多个、`--output-dir` 必填；输出目录须未消费）：
  ```powershell
  python -B -X utf8 "$S\adapters\reddit\research_reddit_receipt_union.py" --receipts "$R\live\06_reddit_gql\out\reddit-gql-result.json" "$OUT\another_gql_receipt.json" --output-dir "$OUT\12_reddit_union"
  ```
- **当前实测**：`OFFLINE_TEST`，`2026-12-27T17:38:50+08:00`，精确命令 `python -X utf8 -B "$S\adapters\reddit\research_reddit_receipt_union.py" --receipts "$R\fixtures\12_reddit_a.json" "$R\fixtures\12_reddit_b.json" --output-dir "$R\live\12_reddit_receipt_union\out"`（合成夹具 `12_reddit_a.json` 2 条 + `12_reddit_b.json` 2 条、共享 `child1`），`status=OK`：`{"schema":"research-reddit-receipt-union-v1","status":"ok","post_id":"abc123","unique_comments":3,"roots":0,"replies":3,"comment_count_hint":5,"complete":false}`；`reddit-union-result.json` 中 `t1_child1` 规范化为 `child1`、`parent_id` 统一为 `root1`。回执：`live/12_reddit_receipt_union/receipt.json`；夹具：`fixtures/12_reddit_a.json`、`fixtures/12_reddit_b.json`；CLI_HELP：`help_runs/12.txt`。
- **常见误判**：以为 `roots=0` 代表把根帖丢了（合成夹具的 `parent_id` 全指向 `t3_abc123` 故全部归为 replies）；以为并集能提升完备性至 `complete=true`；拿真实 GQL 回执若字段不同需确认含 `comments` 列表。
- **依赖**：纯标准库。
- **建议组合**：接在脚本 6 多排序/多页采集之后做去重；本条实测使用合成夹具，不得表述为线上帖子并集。

## scripts/adapters/reddit/research_reddit_redlib.py

- **类型**：adapter / 公共 Redlib 镜像 DOM 评论树采集。
- **能做什么**：从官方实例列表选取镜像，用一次性非持久浏览器上下文读取公开 DOM，记录挑战/解析失败并跳过，写 `reddit-redlib-raw.json`、`reddit-redlib-result.json`。
- **不能/边界**：不登录/不读 Cookie/token/浏览器资料；遇 Anubis/验证码的镜像只记录并跳过；服务评论数仅 hint，`complete=false`；`--max-instances`/`--budget` 控制扇出（默认全部实例、无时间上限）。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\reddit\research_reddit_redlib.py" --url "https://www.reddit.com/r/reddit/comments/17e3dmj/" --timeout 12 --max-instances 1 --budget 15 --output-dir "$OUT\13_reddit_redlib"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:19:07+08:00`–`17:19:22+08:00`，精确命令 `python -X utf8 -B "$S\adapters\reddit\research_reddit_redlib.py" --url https://www.reddit.com/r/reddit/comments/17e3dmj/ --timeout 12 --max-instances 1 --budget 15 --output-dir "$R\live\13_reddit_redlib\out"`，`status=EXIT_2`：`{"schema":"research-reddit-redlib-v1","status":"failed","redlib_instances":[],"comments_returned":0,"roots":0,"children":0,"comment_count_hint":null,"complete":false,"error":null}`；`reddit-redlib-raw.json` 记录 `https://redlib.hbubli.cc` 的 `bridge_failed`（captcha=false、login_wall=false），落盘 2 文件。回执：`live/13_reddit_redlib/receipt.json`；CLI_HELP：`help_runs/13.txt`。
- **常见误判**：`error=null` 不是成功（要看 `status` 与 `instances[].error`）；`--max-instances 1` 只试 1 个镜像，失败不代表所有 Redlib 不可用；以为本脚本不启动浏览器。
- **依赖**：标准库 + 官方 Redlib 实例列表 + 匿名浏览器桥。
- **建议组合**：镜像路径失败时优先试脚本 16（显式指定单个 Redlib 实例并按游标抓取），且 16 本次实测成功。

## scripts/adapters/reddit/research_reddit_redlib_jina.py

- **类型**：adapter / 官方 Redlib 实例经 Jina Reader 的评论树读取。
- **能做什么**：获取 `redlib-org/redlib-instances` 官方列表，通过 Jina Reader 读 Redlib 页面 Markdown，按 blockquote 深度推导父子边，写实例原始文本与结果 JSON。
- **不能/边界**：不读 Cookie/token/浏览器资料、不做身份轮换；父子边由 Markdown 缩进启发式推导而非服务端 id；Jina/镜像遇到 Anubis 429 会返回挑战文本；`complete=false`。
- **正确用法**（`--path`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\reddit\research_reddit_redlib_jina.py" --path "/r/reddit/comments/17e3dmj/" --max-instances 1 --timeout 10 --output-dir "$OUT\14_redlib_jina"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:19:22+08:00`–`17:19:26+08:00`，精确命令 `python -X utf8 -B "$S\adapters\reddit\research_reddit_redlib_jina.py" --path /r/reddit/comments/17e3dmj/ --max-instances 1 --timeout 10 --output-dir "$R\live\14_redlib_jina\out"`，`status=EXIT_2`：`{"schema":"research-reddit-redlib-jina-v1","status":"failed","error":"no_readable_instance","instances_tried":1}`；`reader-redlib_catsarch_com.txt` 为 `Title: Making sure you're not a bot!` 与 `Warning: Target URL returned error 429: Too Many Requests`。回执：`live/14_redlib_jina/receipt.json`；CLI_HELP：`help_runs/14.txt`。
- **常见误判**：把 Jina 的 200 响应当成功页面（实际正文是 Anubis 挑战）；把 Markdown 引号层级当已验证服务端 parent_id；`--max-instances 1` 失败不等于官方实例列表为空。
- **依赖**：标准库 + 官方 Redlib 实例列表 + Jina Reader 公共镜像。
- **建议组合**：与 13 同属 Redlib 家族但走 Jina；本次两者均受阻，实际取数用 6 或 16。

## scripts/adapters/reddit/research_reddit_video_media.py

- **类型**：adapter / Reddit 托管视频匿名媒体全读（Arctic Shift 元数据 + v.redd.it MP4/DASH 音频 + `research_media_full_read`）。
- **能做什么**：由 Arctic Shift 帖子记录恢复视频元数据，下载匿名 v.redd.it fallback MP4 与 DASH 音频，跑强制媒体读取器产出帧、联系表、AAC、本地 ASR、`visual_review` 路径及哈希；签名 query 落盘前脱敏。
- **不能/边界**：不登录/不读 Cookie/token/浏览器资料、不绕挑战；只支持 Reddit 自托管视频（非外链 YouTube 等）；单媒体有界样本，`complete=false`；`--max-video-mb`/`--frame-count`/`--asr-seconds` 控制体积与分析预算。
- **正确用法**（`--url`、`--output-dir` 必填；`--url` 可为 URL、v.redd.it/redd.it 或 post id）：
  ```powershell
  python -B -X utf8 "$S\adapters\reddit\research_reddit_video_media.py" --url "https://www.reddit.com/r/videos/comments/17e3dmj/" --output-dir "$OUT\15_reddit_video" --max-video-mb 20 --frame-count 9 --asr-seconds 60
  ```
- **当前实测**：`LIVE` 边界探测，用非视频帖 id 与最小预算，`2026-12-27T17:19:26+08:00`–`17:19:29+08:00`，精确命令 `python -X utf8 -B "$S\adapters\reddit\research_reddit_video_media.py" --url 17e3dmj --output-dir "$R\live\15_reddit_video_boundary\out" --timeout 12 --max-video-mb 1 --frame-count 1 --asr-seconds 0`，`status=EXIT_2`：`{"schema":"research-reddit-video-media-v1","status":"failed","error":"HTTPError:HTTP Error 301: The HTTP server returned a redirect error that would lead to an infinite loop.\nThe last 30x error message was:\nMoved Permanently"}`，0 产物（在 Arctic Shift 元数据阶段即受 301 阻断，未下载视频）。回执：`live/15_reddit_video_boundary/receipt.json`；CLI_HELP：`help_runs/15.txt`。
- **常见误判**：把本条 301 当“该帖不是视频”的证明（实际元数据查询先失败）；以为脚本能读外链媒体；以为完全不下载文件（正常路径会下载 MP4 与音频并写盘）。
- **依赖**：标准库 + Arctic Shift + `scripts/runtime/research_media_full_read.py` + 可选 `--proxy`。
- **建议组合**：正文/评论用 9/6，媒体用本脚本；本次未验证视频媒体全链路成功，需在有真实 v.redd.it 帖且 Arctic Shift 可用时另行验证。

## scripts/adapters/reddit/research_redlib_cursor.py

- **类型**：adapter / 单个 Redlib 实例公开评论游标爬取。
- **能做什么**：显式指定 `--post-url`（Redlib 实例路径）按 `--max-pages` 抓取游标页、提取 comment id 并可按 `--prior-union` 与既有回执并集，写 `redlib-cursor-result.json`。
- **不能/边界**：匿名、无凭据、只走一个实例不做轮换；依赖所选 Redlib 镜像可达；`complete=false`；`--proxy` 不允许 URL 内含凭据。
- **正确用法**（`--output-dir`、`--post-url` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\reddit\research_redlib_cursor.py" --output-dir "$OUT\16_redlib_cursor" --post-url "https://redlib.zanity.net/r/reddit/comments/17e3dmj/" --max-pages 1 --timeout 10
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:19:29+08:00`–`17:19:33+08:00`，精确命令 `python -X utf8 -B "$S\adapters\reddit\research_redlib_cursor.py" --output-dir "$R\live\16_redlib_cursor\out" --post-url https://redlib.zanity.net/r/reddit/comments/17e3dmj/ --max-pages 1 --timeout 10`，`status=OK`（3.83s）：`{"result":"...\\out\\redlib-cursor-result.json","sha256":"ab7c86c0...","pages":1,"nodes":19,"new":19,"complete":false}`；结果中 `instance=https://redlib.zanity.net`、`prior_nodes=0`。回执：`live/16_redlib_cursor/receipt.json`；CLI_HELP：`help_runs/16.txt`。
- **常见误判**：把 19 nodes 当完整树（`complete=false`）；以为传 Reddit 官方 URL 也能工作（需 Redlib 实例 URL）；把 `--instance` 当自动挑选镜像（本脚本以 `--post-url` 为准）。
- **依赖**：标准库 + 指定 Redlib 实例；可选 `--proxy`、`--prior-union`。
- **建议组合**：当 13/14 的自动镜像选取失败时，手工挑可达镜像用本脚本；可与 6 的 19 条唯一评论交叉核对（本次两者同为 19）。

## scripts/adapters/tiktok/research_tiktok_adlicio.py

- **类型**：adapter / TikTok 单视频评论有界采样（Adlicio 公共 viewer）。
- **能做什么**：一次性匿名浏览器打开 viewer 工具页并调用其公共端点，按 `--url`/`--video-id` 读取评论样本，写 `tiktok-adlicio-result.json` 与原始 API 响应。
- **不能/边界**：不读/导出/保存 Cookie、token、浏览器资料；`complete=false`；viewer 返回的 `api-response.json` 可能带业务错误文本而非评论。
- **正确用法**（`--output-dir` 必填，`--url` 或 `--video-id` 至少一个）：
  ```powershell
  python -B -X utf8 "$S\adapters\tiktok\research_tiktok_adlicio.py" --url "https://www.tiktok.com/@scout2015/video/6718335390845095173" --output-dir "$OUT\17_tiktok_adlicio" --max-comments 5 --timeout 30
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:21:04+08:00`–`17:21:16+08:00`，精确命令 `python -X utf8 -B "$S\adapters\tiktok\research_tiktok_adlicio.py" --url https://www.tiktok.com/@scout2015/video/6718335390845095173 --output-dir "$R\live\17_tiktok_adlicio\out" --max-comments 5 --timeout 30`，`status=EXIT_2`：`{"schema":"research-tiktok-adlicio-v1","http_status":400,"comment_count":0,"reply_count":0,"total_hint":null,"sha256":"922b1b0f...","complete":false}`；`api-response.json` 为 `{"ok":false,"error":"Paste a TikTok video link, for example https://www.tiktok.com/@creator/video/7300000000000000000.","code":"unsupported"}`（脚本归一化为 `https://www.tiktok.com/video/<id>` 后被 viewer 拒绝），落盘 2 文件。回执：`live/17_tiktok_adlicio/receipt.json`；CLI_HELP：`help_runs/17.txt`。
- **常见误判**：`http_status=400` + `code=unsupported` 是 viewer 对归一化 URL 形态的要求，不是 video id 不存在；`comment_count=0` 不代表视频无评论。
- **依赖**：标准库 + 临时匿名浏览器/桥 + Adlicio 公共端点。
- **建议组合**：TikTok 评论优先用 20（TikWM mirror 实测 5 条成功）或 23（签名 API 实测 50 条）；本脚本当前形态不可用。

## scripts/adapters/tiktok/research_tiktok_cli.py

- **类型**：adapter / 捆绑 `tiktok-cli` 二进制的 12 模式只读封装。
- **能做什么**：`--mode {comments,discover,hashtag,posts,raw,replies,search,sound,trending,user,users,video}` + `--target`，匿名运行 documented read 命令，记录二进制 SHA-256 与 stderr 分类；签名 CDN URL/token query 写盘前裁成 `scheme://host/path`。
- **不能/边界**：不导入用户 Cookie/资料/登录态；API 平面易被 TikTok WAF 拦截，命中时 `status=walled` 并以 `stderr_category` 记录、不重试、不绕过；`--mode` 必填。
- **正确用法**（`--mode`、`--output-dir` 必填；多数模式需 `--target`）：
  ```powershell
  python -B -X utf8 "$S\adapters\tiktok\research_tiktok_cli.py" --mode video --target 6718335390845095173 --limit 3 --timeout 15 --output-dir "$OUT\18_tiktok_cli"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:21:16+08:00`–`17:21:18+08:00`，精确命令 `python -X utf8 -B "$S\adapters\tiktok\research_tiktok_cli.py" --mode video --target 6718335390845095173 --limit 3 --timeout 15 --output-dir "$R\live\18_tiktok_cli\out"`，`status=EXIT_4`：`{"schema":"research-tiktok-cli-v1","status":"walled","record_count":0,"execution":{"returncode":4,"timed_out":false,"stdout_bytes":0,"stderr_bytes":153,"stderr_category":"waf_challenge"}}`；`records.jsonl` 0 字节，落盘 2 文件。回执：`live/18_tiktok_cli/receipt.json`；CLI_HELP：`help_runs/18.txt`。
- **常见误判**：把 `record_count=0` 当视频无数据（实际 WAF walled）；把 `EXIT_4` 当脚本崩溃；以为所有 12 种 mode 都同样被封（本次仅测 `video`）。
- **依赖**：标准库 + 捆绑 `tiktok-cli` 二进制（版本 0.2.1、SHA-256 `c135de98...`）；可选 `--proxy`。
- **建议组合**：与 19 共用同一 bundled tt 二进制家族，本次两者均被 WAF/工具错误挡住；取数改用 20/21/23。

## scripts/adapters/tiktok/research_tiktok_cli_meta.py

- **类型**：adapter / 捆绑 Apache-2.0 `tt` CLI 单视频元数据读取。
- **能做什么**：显式浏览器 User-Agent + 可选代理调用 `assets/tiktok-cli-0.2.1/tt.exe`，记录二进制摘要、分类 WAF 退出码、写 `tiktok-cli-meta-result.json`/`tiktok-cli-stderr.txt`/`tiktok-cli-video.json`。
- **不能/边界**：不读用户 Cookie/登录态/token/浏览器资料；不重试、不绕过 WAF；`--url` 与 `--output-dir` 必填。
- **正确用法**：
  ```powershell
  python -B -X utf8 "$S\adapters\tiktok\research_tiktok_cli_meta.py" --url 6718335390845095173 --timeout 15 --output-dir "$OUT\19_tiktok_cli_meta"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:21:18+08:00`–`17:21:20+08:00`，精确命令 `python -X utf8 -B "$S\adapters\tiktok\research_tiktok_cli_meta.py" --url 6718335390845095173 --timeout 15 --output-dir "$R\live\19_tiktok_cli_meta\out"`，`status=EXIT_2`：`{"status":"failed","stop_reason":"tool_error","video_id":null,"result":"...\\out\\tiktok-cli-meta-result.json"}`；结果包 `exit_code=1`、`tiktok-cli-stderr.txt` 为 `ERROR | Read universal data: script blob not found.`、`tiktok-cli-video.json` 为 `[]`，落盘 3 文件。回执：`live/19_tiktok_cli_meta/receipt.json`；CLI_HELP：`help_runs/19.txt`。
- **常见误判**：把 `script blob not found` 当视频不存在或参数格式错误；把 `video_id=null` 当工具未解析 id（上游二进制自身报错）；把 `EXIT_2` 与 18 的 `EXIT_4` 混为同一 WAF 分类。
- **依赖**：标准库 + `assets/tiktok-cli-0.2.1/tt.exe`（SHA-256 `c135de98...`）。
- **建议组合**：与 18 同二进制家族；视频元数据目前改用 22（region gate 检测）与 20 的 `tikwm-detail.json`，评论用 20/23。

## scripts/adapters/tiktok/research_tiktok_comments.py

- **类型**：adapter / TikTok 公开评论采集（原生匿名 JSON API + TikWM 公共镜像 + 可选回复）。
- **能做什么**：按 `--url` 取根评论，支持 `--mirror-first`、`--pages`、`--count`、`--total-limit`、`--include-replies`、`--checkpoint`、`--start-cursor`、`--max-cursor-skips`，保留原始镜像页与 detail 元数据、覆盖度字段 `coverage`；此次成功走 `tikwm_public_mirror`。
- **不能/边界**：不读 Cookie/token/签名/浏览器资料；镜像与回复均为有界样本，`complete=false`；瞬时传输错误在预算内暂停重试而非当作评论结束。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\tiktok\research_tiktok_comments.py" --url 6718335390845095173 --output-dir "$OUT\20_tiktok_comments" --pages 1 --count 5 --total-limit 5 --timeout 10 --mirror-first
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:21:20+08:00`–`17:21:25+08:00`，精确命令 `python -X utf8 -B "$S\adapters\tiktok\research_tiktok_comments.py" --url 6718335390845095173 --output-dir "$R\live\20_tiktok_comments\out" --pages 1 --count 5 --total-limit 5 --timeout 10 --mirror-first`，`status=OK`（5.19s）：`{"schema":"research-tiktok-comments-v2","status":"ok","video_id":"6718335390845095173","comments_returned":5,"replies_returned":0,"total_hint":5692,"coverage":{"roots_returned":5,"roots_total_hint":5692,"roots_meet_platform_hint":false,"mirror_interrupted":false,"mirror_skipped_cursors":[],"resume_checkpoint":false,"reply_threads_attempted":0,"reply_threads_complete":0,"replies_returned":0,"replies_total_hint":0,"replies_meet_platform_hint":false,"complete":false}}`；`route=tikwm_public_mirror`，镜像 `detail.json` 给出 `region=US`、标题 `Scramble up ur name & I’ll try to guess it`，落盘 3 文件。回执：`live/20_tiktok_comments/receipt.json`；CLI_HELP：`help_runs/20.txt`。
- **常见误判**：`status=ok` 不等于抓完 5692 条（`complete=false`）；`--mirror-first` 表示 TikWM 优先（本次实际成功通道）；`total_hint` 是平台提示不是本次返回数。
- **依赖**：标准库 + TikWM 公共镜像 / TikTok 匿名 JSON API；可选 `--proxy`。
- **建议组合**：本脚本产物 `tiktok-comments-result.json` 可直接喂脚本 21 做回复补采；根评论还可与 23 交叉验证。

## scripts/adapters/tiktok/research_tiktok_direct_replies.py

- **类型**：adapter / TikTok 公开评论回复游标采集器。
- **能做什么**：读取脚本 20 等产出的根评论回执 `--roots`，对每根调匿名回复端点，跟随 `cursor` 直到空批/停滞/无新 id（应对 `has_more=0` 但仍有游标的情况），保留原始页与 SHA-256 回执。
- **不能/边界**：不登录/不读 Cookie/token/浏览器资料、不解 CAPTCHA、不做身份/IP 轮换；仅读 web 公开回复；计数为 hint、`complete=false`。
- **正确用法**（`--roots`、`--output-dir` 必填；`--roots` 为含根评论的结果 JSON）：
  ```powershell
  python -B -X utf8 "$S\adapters\tiktok\research_tiktok_direct_replies.py" --roots "$R\live\20_tiktok_comments\out\tiktok-comments-result.json" --output-dir "$OUT\21_tiktok_direct_replies" --max-roots 1 --max-pages 1 --timeout 10 --delay 0
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:21:50+08:00`–`17:21:51+08:00`，精确命令 `python -X utf8 -B "$S\adapters\tiktok\research_tiktok_direct_replies.py" --roots "$R\live\20_tiktok_comments\out\tiktok-comments-result.json" --output-dir "$R\live\21_tiktok_direct_replies\out" --max-roots 1 --max-pages 1 --timeout 10 --delay 0`，`status=OK`（1.38s）：`{"status":"ok","roots_targeted":1,"unique_replies":20,"pages":1,"failed_requests":0,"complete":false}`，落盘 2 文件。回执：`live/21_tiktok_direct_replies/receipt.json`；CLI_HELP：`help_runs/21.txt`。
- **常见误判**：以为 `has_more=0` 即无更多回复（本脚本正是为绕过该误判而沿游标走）；`unique_replies=20` 只针对 `--max-roots 1 --max-pages 1` 预算，不是全量；`--roots` 是回执文件路径而非根评论 id 列表。
- **依赖**：标准库 + TikTok 匿名 web 回复端点；可选无凭据 `--proxy`。
- **建议组合**：紧接脚本 20 使用；也可与脚本 23 的 `reply_roots_targeted` 结果交叉比对回复内容。

## scripts/adapters/tiktok/research_tiktok_region_gate.py

- **类型**：adapter / TikTok 出口地区封禁判别器。
- **能做什么**：对直连与可选一个显式代理各发一次请求（`--video-url`），检测最终 URL 是否 `/in/about` 或封禁文案，给出 `REGION_BLOCKED`/`LOGIN_WALL`/`OK`/`TRANSPORT` 判定，并查询出口国家，写结果 JSON 与原始 HTML。
- **不能/边界**：每路由一次请求、不重试、不轮换身份/ Cookie/浏览器资料；`REGION_BLOCKED` 是出口属性而非平台不可用；`complete=false`。
- **正确用法**（`--video-url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\tiktok\research_tiktok_region_gate.py" --video-url "https://www.tiktok.com/@scout2015/video/6718335390845095173" --timeout 12 --output-dir "$OUT\22_tiktok_region_gate"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:21:25+08:00`–`17:21:27+08:00`，精确命令 `python -X utf8 -B "$S\adapters\tiktok\research_tiktok_region_gate.py" --video-url https://www.tiktok.com/@scout2015/video/6718335390845095173 --timeout 12 --output-dir "$R\live\22_tiktok_region_gate\out"`，`status=OK`（1.77s）：`routes=[{"route":"direct","proxy":"","verdict":"OK","http":200,"bytes":1462,"file":"direct.html"}]`、`egress.direct={"status":"success","country":"Japan","countryCode":"JP","query":"154.64.226.183"}`、`verdict=OK`、`complete=false`；落盘 2 文件。回执：`live/22_tiktok_region_gate/receipt.json`；CLI_HELP：`help_runs/22.txt`。
- **常见误判**：把 `OK`（页面未命中封禁信号）当“视频正文已读到”（仅 1462 字节壳页）；把地区封禁当 TikTok 全局宕机；以为会自动尝试多个代理（只支持一个显式 `--proxy`）。
- **依赖**：标准库 + 出口 IP 地理查询；可选 `--proxy`、`--expect-region`。
- **建议组合**：在任何 TikTok 适配器失败前先跑本脚本判别出口地区；确认出口正常后再用 20/21/23 取评论。

## scripts/adapters/tiktok/research_tiktok_signed_comments.py

- **类型**：adapter / 捆绑 MIT `omkar-tiktok-scraper` 的签名 Web API 评论/回复读取。
- **能做什么**：用 curl_cffi 与固定单一代理签名 TikTok 公共 Web API，按 `--max-comment-pages`/`--no-sweep`/`--stride`/`--max-cursor`/`--empty-stop` 抓根评论，按 `--max-reply-roots`/`--max-reply-pages` 抓回复，写 `manifest.json`、`pages.ndjson`、`result.json`。
- **不能/边界**：不登录/不读 Cookie/token/浏览器资料、不解 CAPTCHA、不做身份或代理轮换；`--proxy` 默认取 `HTTPS_PROXY`/`HTTP_PROXY`，格式需 `http(s)://host:port`；所有结果为有界样本，`complete=false`。
- **正确用法**（`--video`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\tiktok\research_tiktok_signed_comments.py" --video 6718335390845095173 --output-dir "$OUT\23_tiktok_signed_comments" --country us --max-comment-pages 1 --no-sweep --max-reply-roots 1 --max-reply-pages 1
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:21:27+08:00`–`17:21:31+08:00`，精确命令 `python -X utf8 -B "$S\adapters\tiktok\research_tiktok_signed_comments.py" --video 6718335390845095173 --output-dir "$R\live\23_tiktok_signed_comments\out" --country us --max-comment-pages 1 --no-sweep --max-reply-roots 1 --max-reply-pages 1`，`status=OK`（4.15s）：`{"video_id":"6718335390845095173","root_hint":5468,"comment_pages":1,"comments_read":50,"reply_roots_targeted":1,"reply_pages":1,"replies_read":20,"comments_error":null,"reply_errors":0,"manifest_receipt_sha256":"a5e49b47..."}`；`result.json` 显示 `route=vendored-omkar-tiktok-scraper-signed-web-api`、`proxy_used=false`、`complete=false`，落盘 3 文件。回执：`live/23_tiktok_signed_comments/receipt.json`；CLI_HELP：`help_runs/23.txt`。
- **常见误判**：`comments_read=50` 远小于 `root_hint=5468` 是 `--max-comment-pages 1` 的有界结果而非全量；`--no-sweep` 切回旧 `has_more` 游标循环（默认 sweep 不同）；以为签名 API 需要用户 token（实际用站点签名与匿名 curl session）。
- **依赖**：标准库 + `assets/vendor/omkar-tiktok-scraper-1.0` + `curl_cffi`（内置 wheel 解包兜底）；可选 `--proxy`。
- **建议组合**：与 20/21 形成两条独立通道（本次签名通道 50 根 + 20 回复 vs TikWM 5 根 + 20 回复）；注意同家族 24 在未给有效代理时会直连 `0.0.0.1:80` 失败。

## scripts/adapters/tiktok/research_tiktok_signed_media.py

- **类型**：adapter / 捆绑 MIT 签名 scraper 的 TikTok 视频/元数据/字幕与强制媒体全读。
- **能做什么**：签名调用 TikTok Web API 获取 MP4 与元数据，按 `--max-mb` 选画质下载，再调用 `research_media_full_read.py` 产出帧、联系表、AAC、本地 ASR、OCR（`--ocr-languages`/`--ocr-timeout`）与 `visual_review` 路径；签名播放 URL 不落盘。
- **不能/边界**：不登录/不读 Cookie/token/浏览器资料、不绕验证码、不做代理轮换；`--proxy` 默认继承 `HTTPS_PROXY`/`HTTP_PROXY`，**若代理环境变量是无效占位（如 `0.0.0.1:80`）会在 `videos.video_id` 阶段直接抛 `TikTokUpstreamError`**；单媒体有界样本，`complete=false`。
- **正确用法**（`--video`、`--output-dir` 必填；需有效可达代理或显式清空代理环境）：
  ```powershell
  python -B -X utf8 "$S\adapters\tiktok\research_tiktok_signed_media.py" --video 6718335390845095173 --output-dir "$OUT\24_tiktok_signed_media" --country us --max-mb 20 --frame-count 6 --asr-seconds 60
  ```
- **当前实测**：`LIVE` 边界探测，精确命令 `python -X utf8 -B "$S\adapters\tiktok\research_tiktok_signed_media.py" --video 1 --output-dir "$R\live\24_tiktok_signed_media_boundary\out" --timeout 15 --max-mb 1 --frame-count 1 --asr-seconds 0`，`2026-12-27T17:21:31+08:00`–`17:21:32+08:00`，`status=EXIT_1`：stdout 空，stderr 1255B Python traceback，终点为 `tiktok.fetch.TikTokUpstreamError: request failed: ConnectionError: Failed to perform, curl: (7) Failed to connect to 0.0.0.1:80 after 2 ms: Could not connect to server.`（调用栈 `research_tiktok_signed_media.py:117 -> assets/vendor/.../tiktok/videos.py:52 -> fetch.py:444`），0 产物。回执：`live/24_tiktok_signed_media_boundary/receipt.json`、`stderr.txt`；CLI_HELP：`help_runs/24.txt`。
- **常见误判**：把 `--video 1` 的报错理解成“视频 id 1 不存在”；实际在解析 video id 的重定向阶段就因无效代理 `0.0.0.1:80` 断连；以为 23 成功就代表 24 也无需代理（23 走 `proxy_used=false` 的独立请求路径，24 直接把 `args.proxy` 注入 curl session）。
- **依赖**：标准库 + `assets/vendor/omkar-tiktok-scraper-1.0` + `curl_cffi` + `scripts/runtime/research_media_full_read.py` + 有效代理或可达直连。
- **建议组合**：评论用 23；媒体全读需先通过 22 确认出口并显式给有效无凭据 `--proxy` 后重试 24，本次未验证媒体全链路成功。

## scripts/adapters/tumblr/research_tumblr_bare_embed_boundary.py

- **类型**：adapter / Tumblr 裸 `/post/<id>` embed 边界取证。
- **能做什么**：请求 embed 壳页，记录 HTTP 状态、原始哈希、令牌脱敏副本与静态 `post_data` 缺失情况；可选 `--canonical-url` 补 oEmbed 元数据，写 `tumblr-bare-embed-boundary.json`、`oembed-canonical.json`。
- **不能/边界**：不读 Cookie/用户 token/浏览器资料；裸 post id 无匿名 canonical 解析器，embed HTML 只启动站点运行时、不含正文/评论，绝不把壳当正文；`complete=false`。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\tumblr\research_tumblr_bare_embed_boundary.py" --url 832577330595643392 --canonical-url "https://www.tumblr.com/staff/832577330595643392" --output-dir "$OUT\25_tumblr_bare_embed" --timeout 15
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:23:20+08:00`–`17:23:23+08:00`，精确命令 `python -X utf8 -B "$S\adapters\tumblr\research_tumblr_bare_embed_boundary.py" --url 832577330595643392 --canonical-url https://www.tumblr.com/staff/832577330595643392 --timeout 15 --output-dir "$R\live\25_tumblr_bare_embed\out"`，`status=OK`（2.50s）：`{"schema":"research-tumblr-bare-embed-boundary-v1","status":"boundary","barrier":"BARE_POST_ID_NEEDS_CANONICAL_OR_RUNTIME","post_id":"832577330595643392","http_status":200,"static_post_data_present":false,"complete":false}`；`oembed-canonical.json` 给出 `author_name=Tumblr Staff`，落盘 3 文件。回执：`live/25_tumblr_bare_embed/receipt.json`；CLI_HELP：`help_runs/25.txt`。
- **常见误判**：`http_status=200` 就以为拿到正文；把 oEmbed 元数据当评论/正文；以为本脚本能自动解析博客名（需 `--canonical-url` 或转脚本 34）。
- **依赖**：标准库 + Tumblr embed/oEmbed 公共端点。
- **建议组合**：作为裸 id 入口的边界证据；拿到 canonical 后转 29（SSR 正文）、32（v1 正文）、26/27（notes）或 35（回复树）。

## scripts/adapters/tumblr/research_tumblr_canonical_notes.py

- **类型**：adapter / Tumblr 转发帖 canonical 解析 + 原帖 notes 读取。
- **能做什么**：从 SSR 页的 `canonicalUrl` 解析被转发原帖的 `<blog>/<post_id>`，再调站点匿名 notes API 按 `--modes`/`--pages` 取原帖 notes（replies/conversation/likes/reblogs/all），写 SSR HTML、原始与规范化结果。
- **不能/边界**：不读 Cookie/登录态/token/浏览器资料；notes 为有界样本且会重新路由到 canonical 帖，`complete=false`；服务计数仅 hint。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\tumblr\research_tumblr_canonical_notes.py" --url "https://www.tumblr.com/staff/832577330595643392" --modes replies --pages 1 --timeout 20 --output-dir "$OUT\26_tumblr_canonical_notes"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:23:23+08:00`–`17:23:40+08:00`，精确命令 `python -X utf8 -B "$S\adapters\tumblr\research_tumblr_canonical_notes.py" --url https://www.tumblr.com/staff/832577330595643392 --modes replies --pages 1 --timeout 20 --output-dir "$R\live\26_tumblr_canonical_notes\out"`，`status=OK`（17.43s）：`{"schema":"research-tumblr-canonical-notes-v1","status":"ok","canonical_blog":"safety","canonical_post_id":"832558375726366720","canonical_changed_route":true,"notes_returned":84,"replies_returned":84,"reply_count_hint":378,"error":null}`；`canonical_url=https://www.tumblr.com/safety/832558375726366720/ao3-is-down-a-few-safety-tips`、`ssr_metrics={"notes":28574,"likes":24799,"reblogs":3397,"replies":378}`、`reply_sample_matches_hint=false`，落盘 3 文件。回执：`live/26_tumblr_canonical_notes/receipt.json`；CLI_HELP：`help_runs/26.txt`。
- **常见误判**：把返回的 84 条当请求的 `staff/832577330595643392` 帖评论（实际 canonical 已改路由到 `safety/832558375726366720` 原帖）；把 `reply_count_hint=378` 当已抓完；以为 `notes` 含嵌套 parent 边（它是扁平 notes）。
- **依赖**：标准库 + 一次性浏览器/桥（SSR fetch）+ Tumblr 匿名 notes API；可选 `--proxy`、`--blog`。
- **建议组合**：转发链场景首选本脚本而非 27（否则可能只读到转发帖的小样本）；若要真实 parent_id 树，用脚本 35 并交 33 合并。

## scripts/adapters/tumblr/research_tumblr_notes.py

- **类型**：adapter / Tumblr 站内匿名 `apiFetch` notes/replies 读取。
- **能做什么**：在公开帖子页运行站内客户端 `apiFetch`，按 `--modes`/`--pages` 沿 `links.next.href`（replies 用 `before_timestamp`、likes 用 cursor）取扁平 notes，写 `tumblr-notes-raw.json`、`tumblr-notes-result.json`。
- **不能/边界**：不读用户 Cookie/登录态/浏览器资料/API key；计数为 hint、不声称嵌套 conversation 树、`complete=false`；依赖 Node + Playwright/Chromium 桥。
- **正确用法**（`--post`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\tumblr\research_tumblr_notes.py" --post "https://www.tumblr.com/nostalgebraist/682571098666205184" --modes replies --pages 1 --timeout 20 --output-dir "$OUT\27_tumblr_notes"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:23:40+08:00`–`17:23:48+08:00`，精确命令 `python -X utf8 -B "$S\adapters\tumblr\research_tumblr_notes.py" --post https://www.tumblr.com/nostalgebraist/682571098666205184 --modes replies --pages 1 --timeout 20 --output-dir "$R\live\27_tumblr_notes\out"`，`status=OK`（7.93s）：`{"schema":"research-tumblr-notes-v1","status":"ok","blog":"nostalgebraist","post_id":"682571098666205184","notes_returned":2,"replies_returned":2,"reply_count_hint":2,"reply_sample_matches_hint":true,"error":null}`，落盘 2 文件（`tumblr-notes-result.json` 3364B、`tumblr-notes-raw.json` 2995B）。回执：`live/27_tumblr_notes/receipt.json`；CLI_HELP：`help_runs/27.txt`。
- **常见误判**：`reply_sample_matches_hint=true` 就当完整回复树（该字段只说明扁平 notes 数匹配 hint，仍不证明父子边）；转发帖用本脚本可能只读到转发自身 notes（应改用 26）；以为无需浏览器桥。
- **依赖**：标准库 + Node + Playwright/Chromium 桥 + Tumblr 站内 `apiFetch`。
- **建议组合**：与 35 的 `tumblr-thread-summary.json` 交脚本 33 做保守并集（按 author+text+整秒时间戳）；正文配 29/32。

## scripts/adapters/tumblr/research_tumblr_oembed.py

- **类型**：adapter / Tumblr 单帖 oEmbed 元数据读取。
- **能做什么**：对已知 canonical `/<blog>/<post_id>` 或 `<blog>.tumblr.com/post/<id>` 调第一方 oEmbed，返回 canonical URL、display author、embed token 等元数据并保留原始响应与 SHA-256。
- **不能/边界**：不读 Cookie/token/浏览器资料；**仅元数据**，不含正文、notes、回复；裸 `/post/<id>` 可能被 oEmbed 拒绝。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\tumblr\research_tumblr_oembed.py" --url "https://nostalgebraist.tumblr.com/post/682571098666205184" --timeout 15 --output-dir "$OUT\28_tumblr_oembed"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:23:48+08:00`–`17:23:50+08:00`，精确命令 `python -X utf8 -B "$S\adapters\tumblr\research_tumblr_oembed.py" --url https://nostalgebraist.tumblr.com/post/682571098666205184 --timeout 15 --output-dir "$R\live\28_tumblr_oembed\out"`，`status=OK`（1.67s）：`{"schema":"research-tumblr-oembed-v1","status":"ok","url_kind":"canonical","source_url":"https://www.tumblr.com/nostalgebraist/682571098666205184"}`；`oembed-response.raw` 含 `author_name="trees are harlequins, words are harlequins"`、canonical URL 带 slug `/dalle2-comments`，落盘 2 文件。回执：`live/28_tumblr_oembed/receipt.json`；CLI_HELP：`help_runs/28.txt`。
- **常见误判**：把 oEmbed 的 `html` embed 片段当正文/评论；把 `url_kind=canonical` 误认为输入就是 www canonical 形式（本次输入是 blog 子域）。
- **依赖**：标准库 + Tumblr 第一方 oEmbed 端点。
- **建议组合**：先确认 canonical URL 与作者，再交 29/32 读正文；裸 id 场景配合 25/34。

## scripts/adapters/tumblr/research_tumblr_post.py

- **类型**：adapter / Tumblr 第一方 SSR 页面单帖正文读取。
- **能做什么**：从 `___INITIAL_STATE___` 提取公开帖子对象，规范化正文块与 reblog trail；可用 `--blog` 为裸 `/post/<id>` 指定博客；记录精确路由与尝试历史，写 `tumblr-post-receipt.json`、`tumblr-post-result.json`。
- **不能/边界**：不读 Cookie/登录态/浏览器资料；遇人工验证页或 profile 回退时拒绝编造内容；SSR 内容仅为单帖快照。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\tumblr\research_tumblr_post.py" --url "https://www.tumblr.com/staff/832577330595643392" --timeout 20 --output-dir "$OUT\29_tumblr_post"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:23:50+08:00`–`17:23:51+08:00`，精确命令 `python -X utf8 -B "$S\adapters\tumblr\research_tumblr_post.py" --url https://www.tumblr.com/staff/832577330595643392 --timeout 20 --output-dir "$R\live\29_tumblr_post\out"`，`status=OK`（1.38s）：`{"schema":"research-tumblr-post-ssr-v1","status":"ok","post_id":"832577330595643392","route":"https://www.tumblr.com/staff/832577330595643392","classification":"post_read"}`；结果含 `canonical_url=https://www.tumblr.com/safety/832558375726366720/ao3-is-down-a-few-safety-tips`、标题 `AO3 is down: a few safety tips`、`metrics={"notes":28574,"likes":24799,"reblogs":3397,"replies":378}` 与正文文本，落盘 2 文件。回执：`live/29_tumblr_post/receipt.json`；CLI_HELP：`help_runs/29.txt`。
- **常见误判**：把转发帖的 SSR 正文与原帖 canonical 混为一谈（`canonical_url` 已指向 `safety` 原帖）；把 `metrics.replies=378` 当已读评论；以为裸 `/post/<id>` 无需 `--blog` 就能读正文。
- **依赖**：标准库 + Tumblr 第一方 SSR 页；可选 `--proxy`、`--blog`。
- **建议组合**：正文首选 29，验证页拦截时用 32（v1）或 31（RSS）；评论树配 26/27/35。

## scripts/adapters/tumblr/research_tumblr_post_media.py

- **类型**：adapter / Tumblr 帖图片采集与强制视觉审阅清单（临时 cloak 浏览器）。
- **能做什么**：匿名浏览器打开 canonical 帖，读取 DOM 图片源，按 `--max-images`/`--max-image-mb`/`--wait-ms` 下载并调用强制媒体读取器，产出 `visual_review` 路径与结果包。
- **不能/边界**：不读 Cookie/token/资料、不绕验证码、不做身份轮换；会启动临时浏览器；图片只是下载并生成视觉审阅清单，仍需模型真正看图；有界样本 `complete=false`。
- **正确用法**（`--url`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\tumblr\research_tumblr_post_media.py" --url "https://www.tumblr.com/staff/832577330595643392" --output-dir "$OUT\30_tumblr_post_media" --wait-ms 1000 --max-images 5 --max-image-mb 10
  ```
- **当前实测**：`LIVE` 零下载边界探测，精确命令 `python -X utf8 -B "$S\adapters\tumblr\research_tumblr_post_media.py" --url https://www.tumblr.com/staff/832577330595643392 --output-dir "$R\live\30_tumblr_post_media_nodl\out" --timeout 20 --wait-ms 1000 --max-images 0`，`2026-12-27T17:23:51+08:00`–`17:23:58+08:00`，`status=OK`（6.64s）：`{"schema":"research-tumblr-post-media-v1","status":"ok","post_id":"832577330595643392","images":0,"visual_review_paths":0,"complete":false}`；同时浏览器桥成功打开页面，`browser_title="AO3 is down: a few safety tips – Tumblr 上的 @staff"`，落盘 3 文件（`browser-bridge-stdout.json` 10103B）。回执：`live/30_tumblr_post_media_nodl/receipt.json`；CLI_HELP：`help_runs/30.txt`。
- **常见误判**：`status=ok` + `images=0` 是 `--max-images 0` 的有界结果，不是说该帖无图；浏览器桥抓到的 `post_body` 含站点导航与中文 UI 文本，不可直接当干净正文（正文以 29/32 为准）；以为本脚本自动完成图片语义判断。
- **依赖**：标准库 + cloak 浏览器桥 + `scripts/runtime/research_media_full_read.py`。
- **建议组合**：正文用 29/32，媒体用 30；本条仅验证浏览器桥与零下载门禁，真实图片下载与视觉审阅链路未在本次预算内验证。

## scripts/adapters/tumblr/research_tumblr_public.py

- **类型**：adapter / Tumblr 博客第一方公开 RSS 阅读器。
- **能做什么**：按 `--blog` 读 `<blog>.tumblr.com/rss`，可选 `--browser-fallback`（直连失败走捆绑浏览器桥）、`--reuse-existing`；写 `tumblr-rss-receipt.json`、`tumblr-rss-result.json`，含帖子正文与标签。
- **不能/边界**：不登录/无凭据；RSS 不提供 notes、完整 reblog 链或历史归档；`--browser-fallback` 会启用浏览器桥；本次 RSS 体积大（403512B XML、stdout 124838B）需注意输出规模。
- **正确用法**（`--blog`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\tumblr\research_tumblr_public.py" --blog staff --timeout 15 --browser-fallback --output-dir "$OUT\31_tumblr_public_rss"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:23:58+08:00`–`17:24:01+08:00`，精确命令 `python -X utf8 -B "$S\adapters\tumblr\research_tumblr_public.py" --blog staff --timeout 15 --browser-fallback --output-dir "$R\live\31_tumblr_public_rss\out"`，`status=OK`（3.22s）：`{"schema":"research-tumblr-public-rss-v1","status":"ok","proxy_used":false,"blog":"staff","source_url":"https://staff.tumblr.com/rss","receipt":{"status":200,"bytes_read":403512,"content_type":"text/xml; charset=utf-8","outcome":"content_read"},...}`；stdout 124838 字符含多篇帖子（首条 `id=832577330595643392`、`title="AO3 is down: a few safety tips "`），落盘 2 文件。回执：`live/31_tumblr_public_rss/receipt.json`；CLI_HELP：`help_runs/31.txt`。
- **常见误判**：把 RSS 当完整历史/评论数据源；把 `--browser-fallback` 当必然启用（直连 200 时 `proxy_used=false`、未走桥）；把 stdout 巨型 JSON 当单帖结果。
- **依赖**：标准库 + Tumblr 第一方 `/rss`；可选浏览器桥、`--proxy`。
- **建议组合**：博客级发现/时间线用 31，拿到单帖 id 后用 28/29/32 取详情；本脚本不替代 27/35 的评论读取。

## scripts/adapters/tumblr/research_tumblr_readv1.py

- **类型**：adapter / Tumblr 第一方 v1 JSONP read 端点单帖读取。
- **能做什么**：请求 `https://<blog>.tumblr.com/api/read/json?id=<post_id>&num=1`，解析 JSONP，规范化有界帖子字段（`body_html`、标题、时间戳等），写 `tumblr-readv1-result.json` 与 `v1-raw.js`。
- **不能/边界**：不登录/无 API key/Cookie/浏览器资料；SSR 验证页时的匿名回退；notes 与 tags 仅 hint，不是完整 reblog/reply 树，`complete=false`。
- **正确用法**（`--output-dir` 必填；`--url` 为 canonical `https://<blog>.tumblr.com/post/<id>`，或 `--blog` + `--post-id`）：
  ```powershell
  python -B -X utf8 "$S\adapters\tumblr\research_tumblr_readv1.py" --url "https://nostalgebraist.tumblr.com/post/682571098666205184" --timeout 15 --output-dir "$OUT\32_tumblr_readv1"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:24:01+08:00`–`17:24:03+08:00`，精确命令 `python -X utf8 -B "$S\adapters\tumblr\research_tumblr_readv1.py" --url https://nostalgebraist.tumblr.com/post/682571098666205184 --timeout 15 --output-dir "$R\live\32_tumblr_readv1\out"`，`status=OK`（1.90s）：`{"schema":"research-tumblr-readv1-v1","status":"ok","authentication":"none","cookies_read":false,"browser_profile_used":false,"captcha_solved":false,"automatic_retries":0,"pagination":{"complete":false,"reason":"one public post; notes are hints, not a reply tree"},"post_id":"682571098666205184","http_status":200}`；`endpoint=https://nostalgebraist.tumblr.com/api/read/json?id=682571098666205184&num=1`，正文标题 `dalle2 comments`，落盘 2 文件（含 `v1-raw.js` 33919B）。回执：`live/32_tumblr_readv1/receipt.json`；CLI_HELP：`help_runs/32.txt`。
- **常见误判**：输入 `https://www.tumblr.com/<blog>/<id>` 不能直接套本脚本的 blog 子域 v1 路径（需转换或给 `--blog`+`--post-id`）；把 `body_html` 中的 notes 提示当完整回复树；以为 v1 需要 API key。
- **依赖**：标准库 + Tumblr 博客子域 `/api/read/json`；可选 `--proxy`。
- **建议组合**：与 29（SSR）互为正文冗余；评论另配 27/35，元数据配 28。

## scripts/adapters/tumblr/research_tumblr_reply_union.py

- **类型**：离线工具 / Tumblr notes 与 reply-thread 双回执保守并集。
- **能做什么**：读取扁平 notes 回执（`notes[].type=="reply"`）与 thread 回执（`flat[]`），按 `author + 规范文本 + 整秒时间戳` 保守连接重叠回复，把 thread 的 `id`/`parent_id`/`depth` 补到重叠节点，记录双方 SHA-256，写 `tumblr-reply-union-result.json`。
- **不能/边界**：纯本地、不联网、无凭据；只做精确三元组匹配，文本改动或时间戳精度差异会漏配；不声称完整；输出目录已有标记即拒写。
- **正确用法**（`--notes-receipt`、`--thread-receipt`、`--output-dir` 必填；输出目录须未消费）：
  ```powershell
  python -B -X utf8 "$S\adapters\tumblr\research_tumblr_reply_union.py" --notes-receipt "$R\live\27_tumblr_notes\out\tumblr-notes-result.json" --thread-receipt "$R\live\35_tumblr_thread\out\tumblr-thread-summary.json" --output-dir "$OUT\33_tumblr_reply_union"
  ```
  （注意：27 的结果包需含 `notes` 扁平数组、35 的结果包需含 `flat` 数组；本条实测使用合成夹具验证字段契约。）
- **当前实测**：`OFFLINE_TEST`，`2026-12-27T17:38:50+08:00`，精确命令 `python -X utf8 -B "$S\adapters\tumblr\research_tumblr_reply_union.py" --notes-receipt "$R\fixtures\33_notes.json" --thread-receipt "$R\fixtures\33_thread_raw.json" --output-dir "$R\live\33_tumblr_reply_union\out"`，`status=OK`：`{"schema":"research-tumblr-reply-union-v1","status":"ok","notes_replies":4,"thread_replies":4,"overlap":1,"thread_only":3,"union_replies":6,"parent_edges_total":3,"parent_edges_resolved":2,"complete":false}`；夹具中 `Alice` 的 `" Hello there "` 与 `1700000000` 和 thread 的 `alice`/`Hello there`/`1700000000.9` 成功配为 1 条重叠，其余 `Bob`/`Carol` 文本不同未合并。回执：`live/33_tumblr_reply_union/receipt.json`；夹具：`fixtures/33_notes.json`、`fixtures/33_thread_raw.json`；CLI_HELP：`help_runs/33.txt`。
- **常见误判**：以为并集能自动合并相似措辞（实际严格精确文本匹配）；以为 `parent_edges_total=3` 都解析到并集节点（`parent_edges_resolved=2`，另一条父节点缺失）；以为可直接拿线上 27/35 结果免检查字段（须分别含 `notes` 与 `flat` 键）。
- **依赖**：纯标准库。
- **建议组合**：接在 27（广而平）+ 35（带 parent 边但样本小）之后；本条实测为合成夹具，不得表述为线上帖子并集。

## scripts/adapters/tumblr/research_tumblr_resolve.py

- **类型**：adapter / Tumblr 裸 `/post/<id>` 公共索引反查博客名。
- **能做什么**：用 `--post-id`/`--url`（可加 `--query`）查公开索引结果，提取 canonical `/<blog>/<post_id>`，再调用第一方 SSR 读取器；写 `tumblr-resolve-result.json` 与索引原始输出。
- **不能/边界**：不登录/不读 Cookie/浏览器资料；完全依赖公开索引已收录该 post id，未收录即 `blog_not_found_in_public_index`；不能破验证页。
- **正确用法**（`--output-dir` 必填，`--url`/`--post-id` 至少一个）：
  ```powershell
  python -B -X utf8 "$S\adapters\tumblr\research_tumblr_resolve.py" --post-id 832577330595643392 --query "AO3 is down" --timeout 15 --output-dir "$OUT\34_tumblr_resolve"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:24:03+08:00`–`17:24:03+08:00`，精确命令 `python -X utf8 -B "$S\adapters\tumblr\research_tumblr_resolve.py" --post-id 832577330595643392 --timeout 15 --output-dir "$R\live\34_tumblr_resolve\out"`，`status=EXIT_2`：`{"schema":"research-tumblr-resolve-v1","status":"failed","post_id":"832577330595643392","blog":null,"error":"blog_not_found_in_public_index"}`；`searches=[{"query":"832577330595643392","returncode":2,"route":null,"items":0}]`，`out/public-index/` 生成、结果包 455B。回执：`live/34_tumblr_resolve/receipt.json`；CLI_HELP：`help_runs/34.txt`。
- **常见误判**：`blog_not_found_in_public_index` 不等于帖子不存在（本次同一 id 经 29 已成功读到 SSR 正文）；不加 `--query` 仅用数字 id 检索命中率低；以为本脚本自己解析 embed 壳。
- **依赖**：标准库 + 公共索引脚本/路由 + 脚本 29。
- **建议组合**：仅作裸 id 的可选发现通道；失败时优先用已知 `--blog` 给 29/32，或先用 31 RSS/25 oEmbed 找 canonical。

## scripts/adapters/tumblr/research_tumblr_thread.py

- **类型**：adapter / Tumblr 站内匿名 `/v2/.../replies` 回复树读取（一次性浏览器上下文）。
- **能做什么**：用站点 `apiFetch` 客户端递归读取根回复与 `/replies/<replyId>` 子回复，按 `--pages`/`--max-depth`/`--max-nodes` 控制预算，保留 `parent_id` 边，写 `tumblr-thread-raw.json`、`tumblr-thread-summary.json`。
- **不能/边界**：不读用户 Cookie/token/资料/登录态；依赖一次性浏览器上下文；服务计数仅 hint、`complete=false`；使用较新的 v2 端点。
- **正确用法**（`--post`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\tumblr\research_tumblr_thread.py" --post "https://www.tumblr.com/nostalgebraist/682571098666205184" --pages 1 --max-depth 1 --max-nodes 20 --timeout 20 --output-dir "$OUT\35_tumblr_thread"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:24:03+08:00`–`17:24:11+08:00`，精确命令 `python -X utf8 -B "$S\adapters\tumblr\research_tumblr_thread.py" --post https://www.tumblr.com/nostalgebraist/682571098666205184 --pages 1 --max-depth 1 --max-nodes 20 --timeout 20 --output-dir "$R\live\35_tumblr_thread\out"`，`status=OK`（7.83s）：`{"schema":"research-tumblr-thread-v1","status":"ok","blog":"nostalgebraist","post_id":"682571098666205184","replies_returned":2,"roots":2,"children":0,"reply_count_hint":2,"error":null}`；`tumblr-thread-raw.json` 的 `flat` 含 2 个 `parent_id=null` 节点（如 `@illuminatiswag fixed, thanks!`），落盘 2 文件。回执：`live/35_tumblr_thread/receipt.json`；CLI_HELP：`help_runs/35.txt`。
- **常见误判**：`children=0` 是 `--max-depth 1` 的预算结果；把 `reply_count_hint=2` 当永远完整（其他帖可能远超预算）；以为本脚本与 27 返回同一 parent 结构（27 是扁平 notes）。
- **依赖**：标准库 + Node/Playwright 浏览器桥 + Tumblr `/v2/blog/<blog>/post/<id>/replies`；可选 `--proxy`。
- **建议组合**：与 27 输出交 33 做保守并集；本脚本提供真实 `parent_id`，27 提供较广扁平样本。

## scripts/adapters/tumblr/research_visible_tumblr.py

- **类型**：纯本地解析库（无 CLI，`--help` 静默 exit 0）/ `visible-tumblr-conversation-v1` 可见导出一致性校验。
- **能做什么**：`parse_visible_tumblr(value)` 校验并规范化调用方显式提供的浏览器可见 Tumblr 会话导出：canonical 帖子/博客 URL、reblog 标记与来源家族一致性、评论 locator 与 UI 分组无环、`coverage` 计数一致性；输出 `visible-tumblr-content-v1`。
- **不能/边界**：**无网络、无文件读取、无凭据/浏览器状态访问**；一致性检查不证明调用方真的在浏览器里看到了该页面；UI 分组永不转成 server parent_id；`media_read=False`、`complete=False`、`browser_observation_attested_by_parser=False`；无 argparse，不能按脚本 CLI 调用。
- **正确用法**（导入函数并传入已授权的内存 JSON 对象）：
  ```powershell
  python -B -X utf8 -c "import sys,json,pathlib;sys.path.insert(0,r'$S\adapters\tumblr');import research_visible_tumblr as m;r=m.parse_visible_tumblr(json.loads(pathlib.Path(r'$R\fixtures\36_visible_tumblr_valid.json').read_text(encoding='utf-8')));print(r['schema'],r['comment_items_returned'])"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T16:57:48+08:00` exit 0、stdout/stderr 均空（`help_runs/36.txt`）；`IMPORT` `2026-12-27T17:38:50+08:00`–`17:38:51+08:00`，精确命令 `python -X utf8 -B -c "import sys,json,pathlib;sys.path.insert(0,r'C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\tumblr');import research_visible_tumblr as m;value=json.loads(pathlib.Path(r'C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\D_reddit_tumblr_tiktok_youtube\fixtures\36_visible_tumblr_valid.json').read_text(encoding='utf-8'));r=m.parse_visible_tumblr(value);print(...)"`，`status=OK`：`{"schema":"visible-tumblr-content-v1","comment_items_returned":2,"complete":false,"browser_observation_attested_by_parser":false}`。输入为合成夹具 `fixtures/36_visible_tumblr_valid.json`（2334B）。回执：`live/36_visible_tumblr_parser/receipt.json`。
- **常见误判**：执行 `--help` 有输出就以为它是 CLI 采集器；把 `browser_observation_attested_by_parser=false` 当可忽略（这是防伪造核心声明）；把 `displayed_under_locator` UI 分组当服务端父子边；把夹具或可见文本当完整全量评论。
- **依赖**：纯标准库（`json`、`re`、`unicodedata`、`urllib.parse`）+ `_paths` 路径引导。
- **建议组合**：仅在调用方已有真实浏览器可见导出且需严格规范化时使用；与 27/35 的服务端 API 证据分开标注，不能互代。

## scripts/adapters/youtube/research_visible_youtube.py

- **类型**：纯本地解析库（无 CLI，`--help` 静默 exit 0）/ `visible-youtube-video-v1` 可见视频导出一致性校验。
- **能做什么**：`parse_visible_youtube(value)` 校验规范化调用方提供的浏览器可见视频导出：canonical watch URL、视频标题/作者/所选描述段落与章节顺序、所选评论 `lc` 与 UI 分组无环、`coverage` 计数一致性；输出 `visible-youtube-content-v1`。
- **不能/边界**：**无网络、无文件读取、无凭据/隐藏状态、不观看媒体、不读字幕**；`description_auto_summary_excluded` 必须为 true； UUID/`lc` 只是公开 URL 定位符不推作者或 parent_id；`complete=False`、`browser_observation_attested_by_parser=False`。
- **正确用法**（导入函数并传入已授权的内存 JSON 对象）：
  ```powershell
  python -B -X utf8 -c "import sys,json,pathlib;sys.path.insert(0,r'$S\adapters\youtube');import research_visible_youtube as m;r=m.parse_visible_youtube(json.loads(pathlib.Path(r'$R\fixtures\37_visible_youtube_valid.json').read_text(encoding='utf-8')));print(r['schema'],r['selected_comment_items'])"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T16:57:48+08:00` exit 0、无输出（`help_runs/37.txt`）；`IMPORT` `2026-12-27T17:38:51+08:00`，精确命令 `python -X utf8 -B -c "import sys,json,pathlib;sys.path.insert(0,r'C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\youtube');import research_visible_youtube as m;value=json.loads(pathlib.Path(r'C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\D_reddit_tumblr_tiktok_youtube\fixtures\37_visible_youtube_valid.json').read_text(encoding='utf-8'));r=m.parse_visible_youtube(value);print(...)"`，`status=OK`：`{"schema":"visible-youtube-content-v1","selected_comment_items":2,"complete":false,"browser_observation_attested_by_parser":false}`。输入为合成夹具 `fixtures/37_visible_youtube_valid.json`（1558B）。回执：`live/37_visible_youtube_parser/receipt.json`。
- **常见误判**：把章节标签或描述段落当“看过视频/读完字幕”；把 `lc` 当服务端 `comment_id` 或用来推作者；把 `reported_comments=99` 与 `selected_comment_items=2` 混同；以为它有采集 CLI。
- **依赖**：纯标准库 + `_paths` 路径引导。
- **建议组合**：作为人工浏览器可见证据的严格规范化入口；与 38（Innertube API）或 43（字幕）证据分栏呈现，不能互相替代。

## scripts/adapters/youtube/research_youtube_comments_api.py

- **类型**：adapter / YouTube 匿名 Innertube `next` API 评论采集器。
- **能做什么**：从普通 watch 页提取公共 web client key 与匿名 visitor id，沿评论 continuation token 抓根评论与回复；记录 `comment_count_hint`、`failed_pages`、`pending_token_count`、`stop_reason`；只有唯一评论数等于 hint 且无失败页时才 `complete=true`。
- **不能/边界**：不读用户 Cookie/登录态/浏览器资料/付费 key；隐藏评论与登录可见树不在范围；默认预算极大（`--pages 400`、`--max-comments 20000`、`--max-reply-threads 5000`），需显式收紧；输出目录已消费拒写。
- **正确用法**（`--output-dir` 必填，`--url`/`--video-id` 至少一个）：
  ```powershell
  python -B -X utf8 "$S\adapters\youtube\research_youtube_comments_api.py" --video-id dQw4w9WgXcQ --sort top --pages 1 --max-comments 10 --max-reply-threads 1 --reply-pages 1 --timeout 15 --retries 0 --output-dir "$OUT\38_youtube_comments_api"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:23:28+08:00`–`17:23:31+08:00`，精确命令 `python -X utf8 -B "$S\adapters\youtube\research_youtube_comments_api.py" --video-id dQw4w9WgXcQ --sort top --pages 1 --max-comments 10 --max-reply-threads 1 --reply-pages 1 --timeout 15 --retries 0 --output-dir "$R\live\38_youtube_comments_api\out"`，`status=OK`（3.65s）：`{"schema":"research-youtube-innertube-comments-v1","status":"ok","stop_reason":"MAX_COMMENTS","video_id":"dQw4w9WgXcQ","comment_count_hint":2464279,"unique_comments":20,"root_comments":20,"reply_comments":0,"pages":1,"transport_retries":0,"complete":false}`；`page_rows[0].reply_continuations=20`、`pending_token_count=1`，落盘 1 文件（12071B）。回执：`live/38_youtube_comments_api/receipt.json`；CLI_HELP：`help_runs/38.txt`。
- **常见误判**：`--max-comments 10` 仍返回 20 条是首续页按整批解析；`status=ok` 不等于抓完 246 万条（`complete=false`）；`reply_continuations=20` 说明有回复入口但本次 `--max-reply-threads 1`/预算未展开。
- **依赖**：标准库 + YouTube watch 页与 Innertube `next`；可选 `--proxy`。
- **建议组合**：YouTube 评论首选；需要显式 parent/child 边时用 39 或 42 交叉，并可把扁平节点交 41 做本地投影；字幕用 43。

## scripts/adapters/youtube/research_youtube_invidious_direct_tree.py

- **类型**：adapter / 公共 Invidious 实例直连评论父子树。
- **能做什么**：直接 HTTP 调 `/api/v1/comments/<id>`，沿根 continuation 与各父回复 continuation 保存显式 `parent_id` 边，记录每页 URL/状态/字节/SHA-256/raw 文件；`--instance` 可指定实例、`--pace` 控速。
- **不能/边界**：无登录/Cookie/token/浏览器资料；遇 429 或 HTML 响应停止该阶段且不重试；有界匿名样本 `complete=false`；依赖所选 Invidious 实例可用性。
- **正确用法**（`--video-id`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\youtube\research_youtube_invidious_direct_tree.py" --video-id dQw4w9WgXcQ --instance inv.nadeko.net --root-pages 0 --max-roots 5 --max-reply-pages 0 --pace 0 --timeout 10 --output-dir "$OUT\39_youtube_invidious_direct"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:23:31+08:00`–`17:23:35+08:00`，精确命令 `python -X utf8 -B "$S\adapters\youtube\research_youtube_invidious_direct_tree.py" --video-id dQw4w9WgXcQ --instance inv.nadeko.net --root-pages 0 --max-roots 5 --max-reply-pages 0 --pace 0 --timeout 10 --output-dir "$R\live\39_youtube_invidious_direct\out"`，`status=OK`（3.69s）：`{"schema":"research-youtube-invidious-direct-tree-v1","status":"ok","root_pages_fetched":1,"unique_ids":20,"reply_pages_fetched":0,"parent_child_edges":0,"root_stop_reason":"max_roots_reached","reply_stop_reason":"budget_reached","complete":false}`；`comment_count_hint=2464279`，`raw/roots-000.json` 13327B，落盘 2 文件。回执：`live/39_youtube_invidious_direct/receipt.json`；CLI_HELP：`help_runs/39.txt`。
- **常见误判**：`root_pages_fetched=1` 是首屏必需页，即使 `--root-pages 0` 也会取；`parent_child_edges=0` 因 `--max-reply-pages 0` 未抓回复（并非没有回复）；把 20 个 root 当完整。
- **依赖**：标准库 + 指定 Invidious 实例 `/api/v1/comments`；可选 `--proxy`。
- **建议组合**：与 40（Jina 包装的 Invidious）比较可用性；本次直连实例可用而 40 失败，建议优先 39；结果可与 38 的节点并集后用 41 本地投影。

## scripts/adapters/youtube/research_youtube_invidious_tree.py

- **类型**：adapter / 经 Jina Reader 的公共 Invidious 评论父子树。
- **能做什么**：通过 `https://r.jinaai.cn/` 包装请求 Invidious `/api/v1/comments/{id}` 与 `replies.continuation`/根 continuation，提取 JSON、SHA-256 化签名 token 后写 `youtube-invidious-tree-result.json`。
- **不能/边界**：无登录/Cookie/token/浏览器资料；强依赖 Jina Reader 与实例返回可解析 JSON，本次返回 200 但正文非 JSON；所有样本 `complete=false`。
- **正确用法**（`--video-id`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\youtube\research_youtube_invidious_tree.py" --video-id dQw4w9WgXcQ --root-pages 0 --max-roots 5 --max-reply-pages 0 --timeout 10 --output-dir "$OUT\40_youtube_invidious_jina"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:23:35+08:00`–`17:23:37+08:00`，精确命令 `python -X utf8 -B "$S\adapters\youtube\research_youtube_invidious_tree.py" --video-id dQw4w9WgXcQ --root-pages 0 --max-roots 5 --max-reply-pages 0 --timeout 10 --output-dir "$R\live\40_youtube_invidious_jina\out"`，`status=EXIT_2`：`{"schema":"research-youtube-invidious-tree-v1","status":"failed","error":"root_fetch_failed","root_pages":[{"page":0,"transport_status":"ok","reader":"https://r.jinaai.cn/","http_status":200,"transport_raw_sha256":"398678bd...","error":"invalid_json"}],"authentication":"none","cookies_read":false,"complete":false}`，落盘 1 文件（477B）。回执：`live/40_youtube_invidious_jina/receipt.json`；CLI_HELP：`help_runs/40.txt`。
- **常见误判**：`http_status=200`/`transport_status=ok` 不是成功（Jina 正文为 `invalid_json`）；把 Jina 通道失败当 Invidious 实例不可用（同轮 39 直连同生态成功）；以为本脚本与 39 共享相同传输路径。
- **依赖**：标准库 + Jina Reader `r.jinaai.cn` + Invidious 实例；可选 `--instance`、`--proxy`。
- **建议组合**：当 39 直连受出口限制时再试本脚本；当前实测优先 39 或 42。

## scripts/adapters/youtube/research_youtube_nested_tree.py

- **类型**：离线工具 / YouTube 并集回执的确定性父子树投影。
- **能做什么**：读取含 `comments`/`nodes` 的回执，仅用已存在的 `parent_id`/`parent` 字段重建根、边、孤儿与环，写 `youtube-nested-tree-result.json`。
- **不能/边界**：纯本地、不联网、无凭据；不按文本相似度补父链、不补缺失节点、`complete=false`；输出目录已有标记即拒写。
- **正确用法**（`--receipt`、`--output-dir` 必填；输出目录须未消费）：
  ```powershell
  python -B -X utf8 "$S\adapters\youtube\research_youtube_nested_tree.py" --receipt "$R\fixtures\41_nested_input.json" --output-dir "$OUT\41_youtube_nested_tree"
  ```
- **当前实测**：`OFFLINE_TEST`，`2026-12-27T17:38:50+08:00`，精确命令 `python -X utf8 -B "$S\adapters\youtube\research_youtube_nested_tree.py" --receipt "$R\fixtures\41_nested_input.json" --output-dir "$R\live\41_youtube_nested_tree\out"`，`status=OK`：`{"schema":"research-youtube-nested-tree-v1","status":"ok","input_nodes":10,"root_count":4,"edges":4,"orphan_count":1,"cycle_count":3,"max_depth":1,"complete":false}`；夹具含 `parent` 别名、自环、双节点环、孤儿链与陈旧 `depth=99`。回执：`live/41_youtube_nested_tree/receipt.json`；夹具：`fixtures/41_nested_input.json`；CLI_HELP：`help_runs/41.txt`。
- **常见误判**：以为 `root_count=4` 都属同一真实根（`orphan`+`orphan_child` 链与 `self`、`cycA/cycB` 环被显式隔离而非猜测挂接）；以为 `depth` 字段会被信任（脚本只用 parent 链接）；以为能给缺失节点补边。
- **依赖**：纯标准库。
- **建议组合**：接在 38/39/42 采集并去重之后做结构投影；本条实测仅合成夹具，不表示线上树完整。

## scripts/adapters/youtube/research_youtube_piped_tree.py

- **类型**：adapter / 公共 Piped API 实例评论父子树。
- **能做什么**：匿名调 `/comments/<video_id>` 与 `/nextpage/comments/<video_id>?nextpage=<token>` 抓根与回复页，签名 continuation 在内存使用、写盘前替换为 SHA-256+长度，写 `roots-000.json` 与 `youtube-piped-tree-result.json`。
- **不能/边界**：无登录/Cookie/token/浏览器资料、不绕验证码；Piped 实例与 reply token 稳定性有限；有界样本 `complete=false`。
- **正确用法**（`--video-id`、`--output-dir` 必填）：
  ```powershell
  python -B -X utf8 "$S\adapters\youtube\research_youtube_piped_tree.py" --video-id dQw4w9WgXcQ --root-pages 0 --max-roots 3 --max-reply-pages 0 --max-reply-pages-per-root 1 --pace 0 --timeout 10 --output-dir "$OUT\42_youtube_piped"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:23:37+08:00`–`17:23:41+08:00`，精确命令 `python -X utf8 -B "$S\adapters\youtube\research_youtube_piped_tree.py" --video-id dQw4w9WgXcQ --root-pages 0 --max-roots 3 --max-reply-pages 0 --max-reply-pages-per-root 1 --pace 0 --timeout 10 --output-dir "$R\live\42_youtube_piped\out"`，`status=OK`（4.42s）：`{"result":"...\\out\\youtube-piped-tree-result.json","sha256":"8c06416f...","roots":3,"reply_pages":0,"nodes":3,"unique_ids":3,"complete":false}`；结果中 `instance=api.piped.private.coffee`、`root_page_budget=0`、`root_pages_fetched=1`、`root_stop_reason=budget_reached`，落盘 2 文件（`roots-000.json` 14346B）。回执：`live/42_youtube_piped/receipt.json`；CLI_HELP：`help_runs/42.txt`。
- **常见误判**：`roots=3` 是 `--max-roots 3` 的有界结果；`--max-reply-pages 0` 导致 `reply_pages=0` 不代表无回复；把结果中的 `sha256` 当视频内容哈希（它是结果文件的哈希）。
- **依赖**：标准库 + 指定 Piped 实例；可选 `--proxy`。
- **建议组合**：与 39 构成两条独立的第三方评论树通道；若需更完整根/回复预算可放宽 `--max-roots`/`--max-reply-pages`，结果可交 41 投影。

## scripts/adapters/youtube/research_youtube_subtitle.py

- **类型**：adapter / YouTube 字幕获取（Invidious captions 优先、yt-dlp / youtube_transcript_api 回退）。
- **能做什么**：查询 `/api/v1/captions/<videoId>` 与 `?label=<label>` 取 WebVTT 并转纯文本；直接请求遇挑战页或传输错误时沿 anti-bot/yt-dlp/youtube_transcript_api 阶梯回退；支持 `--cookies-from-browser`/`--cookies-file`（仅用户显式提供时），写 `result.json`、`run-summary.json`。
- **不能/边界**：本次匿名实测未读任何浏览器 Cookie；`--cookies-from-browser`/`--cookies-file` 是可选（会读用户 cookie，涉及登录态需用户自行授权）；多实例跳过死实例；默认 `access_mode=anonymous`。
- **正确用法**（`--output-dir` 必填，`--url`/`--video-id` 至少一个）：
  ```powershell
  python -B -X utf8 "$S\adapters\youtube\research_youtube_subtitle.py" --video-id dQw4w9WgXcQ --lang en --timeout 10 --output-dir "$OUT\43_youtube_subtitle"
  ```
- **当前实测**：`LIVE`，`2026-12-27T17:23:41+08:00`–`17:23:48+08:00`，精确命令 `python -X utf8 -B "$S\adapters\youtube\research_youtube_subtitle.py" --video-id dQw4w9WgXcQ --lang en --timeout 10 --output-dir "$R\live\43_youtube_subtitle\out"`，`status=OK`（6.89s）：`{"schema":"research-youtube-subtitle-v1","ok":true,"rows_returned":1,"stop_reason":"OK","video_id":"dQw4w9WgXcQ"}`；`result.json` 为 `access_mode=anonymous`、`backend=youtube_transcript_api`、`attempts=[{"backend":"youtube_transcript_api","note":"ok"}]`、`items[0].text` 为非空英文歌词字幕文本，落盘 2 文件（均为 3193B）。回执：`live/43_youtube_subtitle/receipt.json`；CLI_HELP：`help_runs/43.txt`。
- **常见误判**：以为只走 Invidious（本次直接回退到 `youtube_transcript_api`）；以为 `--lang en` 保证英文手翻字幕（返回文本是字幕文本，未独立验证字幕类型/准确性）；把可选 `--cookies-from-browser` 当匿名路径必需项。
- **依赖**：标准库 + Invidious captions API + 回退链 `yt-dlp` / `youtube_transcript_api` / 内置 anti-bot 阶梯；可选代理与用户显式 cookie 文件。
- **建议组合**：字幕用 43；评论用 38/39/42；观看视频内容仍需媒体通道，字幕不能代替视频画面/音频核验。

## scripts/adapters/youtube/research_youtube_transcript.py

- **类型**：纯本地解析库（无 CLI 输出，`--help` 仅打印 docstring）/ 浏览器 YouTube 字幕导出有界摘录解析器。
- **能做什么**：`parse_transcript(text, source_url, ...)` 或 `extract_excerpt(path, source_url, ...)` 解析调用方显式提供的浏览器字幕导出：canonical `video_id` 与头部一致性、时间戳非递减、语言/字幕类型断言、`--allowed-root`、`from_seconds`/`to_seconds` 半开窗口、`max_segments`/`max_chars` 截断；输出 `youtube-browser-transcript-excerpt-candidate/1`。
- **不能/边界**：**纯本地、零网络、零凭据、零浏览器访问**（默认 `parse_transcript` 不读文件）；头部匹配只证明一致性，不独立证明来源真实性，也不验证字幕准确性；不提供视频时长与字幕结束时间；`complete_video_transcript_verified=false`；CLI 报错时仅打印固定诊断 JSON 并 exit 2。
- **正确用法**（导入函数传入显式文本；CLI 需用户提供已授权文件）：
  ```powershell
  python -B -X utf8 "$S\adapters\youtube\research_youtube_transcript.py" --input "$R\fixtures\44_transcript_valid.txt" --source-url "https://www.youtube.com/watch?v=dQw4w9WgXcQ" --from-seconds 0 --to-seconds 30 --expected-language en --expected-captions manual --allowed-root "$R\fixtures"
  ```
- **当前实测**：`CLI_HELP 2026-12-27T16:57:52+08:00` exit 0（`help_runs/44.txt`）；`IMPORT` `2026-12-27T17:38:51+08:00`，精确命令 `python -X utf8 -B -c "import sys,json,pathlib;sys.path.insert(0,r'C:\Users\hghas\.codex\skills\deep-research-loop\scripts\adapters\youtube');import research_youtube_transcript as t;text=pathlib.Path(r'C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\receipts\D_reddit_tumblr_tiktok_youtube\fixtures\44_transcript_valid.txt').read_text(encoding='utf-8');r=t.parse_transcript(text,'https://www.youtube.com/watch?v=dQw4w9WgXcQ',from_seconds=0,to_seconds=30,max_segments=6,max_chars=4000,expected_language='en',expected_auto_generated=False);print(...)"`，`status=OK`：`{"schema":"youtube-browser-transcript-excerpt-candidate/1","status":"excerpt_read","returned_segments":4,"truncated":true,"truncation_reasons":["requested_from_to_window"],"complete_video_transcript_verified":false,"network_calls":0}`；夹具 5 段含一对相同起始时间 `[0:00]`，窗口 `[0,30)` 命中 4 段（`[0:00]`×2、`[0:05]`、`[0:20]`）。回执：`live/44_transcript_import/receipt.json`；夹具：`fixtures/44_transcript_valid.txt`；CLI_HELP：`help_runs/44.txt`。
- **常见误判**：把 `expected_captions=manual` 当已独立核验手翻字幕（`manual_captions_independently_verified=false`）；把窗口截断当导出损坏；以为 `--input` 是 `parse_transcript` 的必填项（仅 CLI/`extract_excerpt` 读文件）。
- **依赖**：纯标准库。
- **建议组合**：仅处理调用方已有真实浏览器字幕导出；匿名在线字幕需求用 43，两者证据来源必须分开标注。

## 关键发现与证据索引

1. **本组实测可用的匿名主通道**：Reddit 用 6（GQL comments，19 unique / hint 20）、7（双档案，5 条评论）、16（Redlib 游标，19 nodes）；TikTok 用 20（TikWM mirror，5 根 / hint 5692）、21（直接回复，20 条）、22（出口判别 OK/JP）、23（签名 Web API，50 根 + 20 回复）；Tumblr 用 25/26/27/28/29/30/31/32/35（其中 26 解析 canonical 从 `staff` 转发到 `safety` 原帖并取 84 条 replies，31 RSS 403512B）；YouTube 用 38（Innertube 20 根 / hint 2464279）、39（Invidious 直连 20 根）、42（Piped 3 根）、43（`youtube_transcript_api` 成功返回字幕文本）。
2. **上游/出口边界（非脚本安装缺陷）**：Arctic Shift 家族 3/4/9/15 命中 `http_301`（另 4 的 desc 页与 11 的档案阶段为 `http_500` "Technical difficulties"）；10b/11b 命中 Reddit `403 NETWORK_SECURITY_CHALLENGE`；8 匿名命中 `403 ANONYMOUS_BLOCKED`，`--identity app` 缺 `REDDIT_CLIENT_ID`/`REDDIT_CLIENT_SECRET`；13 浏览器桥失败、14 官方 Redlib 镜像 429 Anubis；17 Adlicio viewer 400 `unsupported`；18 WAF `EXIT_4`、19 `script blob not found`；34 公共索引未收录；40 Jina Reader 200 但 `invalid_json`；1 搜索命中 `adlicio_http_0` 后外层超时被终止。
3. **易混淆的固定语义**：几乎所有采集器固定 `complete=false`，`status=OK` 只代表有界样本；36/37/44 是库/纯本地解析器，`--help` 静默或仅打印 docstring，不是采集 CLI；12/33/41 是离线合并/投影工具，本次以合成夹具验证，不得当线上数据结论。
4. **双计数与改路由陷阱**：26 的请求帖 `staff/832577330595643392` canonical 改路由到 `safety/832558375726366720`，84 条 replies 属于原帖；29 的 `metrics.replies=378` 只是 hint；20 的 `total_hint=5692`、23 的 `root_hint=5468`、38/39 的 `comment_count_hint=2464279` 均不代表已抓全；30 的 `--max-images 0` 产生 `images=0` 而非无图；41 的 `root_count=4` 包含孤儿链与环。
5. **代理/凭据门禁**：5 无 `FETCHER_REDDIT_API_KEY` 时 `--send` 明确 `attempted=false` 且未付款；24 因环境无效代理 `0.0.0.1:80` 在 `videos.video_id` 抛 `TikTokUpstreamError`，而 23 同家族以 `proxy_used=false` 成功——使用 24 前必须提供可达无凭据代理或清空代理环境；43 的 `--cookies-from-browser`/`--cookies-file` 为可选登录态入口，本次未使用。
6. **覆盖与补测**：44/44 覆盖（`CLI_HELP` 44、既有 `LIVE` 39、本轮新增 `OFFLINE_TEST` 3 + `IMPORT` 3）；新增 6 条回执位于 `$R/live/{12_reddit_receipt_union,33_tumblr_reply_union,41_youtube_nested_tree,36_visible_tumblr_parser,37_visible_youtube_parser,44_transcript_import}/`，生成器 `$R/_fill_gaps.py`，夹具 `$R/fixtures/`，公共帮助汇总 `$R/_help_all.txt`。未改动 DRL/AWR 仓库文件，未登录、未付费。

covered 44/44
