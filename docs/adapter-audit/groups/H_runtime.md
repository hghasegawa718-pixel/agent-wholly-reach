# H_runtime 脚本审计（42/42）

范围：清单 `groups/H_runtime.txt` 的 42 个 runtime 脚本（源码根 `C:\Users\hghas\.codex\skills\deep-research-loop\scripts\runtime`）。
当前实测仅取 `receipts/H_runtime/` 现有回执（`*.py.json`/`*.mjs.json`、`runs/`、`work/`、`checks/`、`pyc/`）；时间均为 Asia/Shanghai ISO。
其中 30 个脚本有逐脚本 JSON 运行回执，12 个脚本无单独 JSON/runs/checks 运行输出，按其当前 `pyc/` 编译回执记为 COMPILE，并在“当前实测”中明确未做 CLI/网络测试。未引用历史审计结论；未修改 DRL/AWR 仓库；未发付费/登录请求。

> **2026-12-27 后续修复记录**：`research_fetch_fallback.py` 已补齐 `import os`，`--no-proxy-retry` 实测通过（example.com 200/171 chars；相关 pytest 19 passed）；`research_browser_render.py` 已补 `--json` 兼容参数（`--check --json` 与 `URL --json` 复测 ok）。下面原审计记录中的 `research_fetch_fallback` os 缺陷与 `research_browser_render` 缺 `--json` 为修复前状态，现已修复。

> **2026-12-27 补充补测/修复（2）**：12 个平台视频媒体适配器的 `research_media_full_read.py` READER 路径由不存在的 `HERE/...` 修正为 `_ROOT / "runtime" / "research_media_full_read.py"`；修复后 `research_instagram_video_media.py` LIVE 成功（bytes=4,225,980，frames=2，visual_review_paths=3，complete=false）；`research_instagram_igwatcher_replies.py --send` LIVE：status=ok，comments_returned=15，replies_returned=4，stop_reason=cursor_exhausted。另补测 `research_crawl4ai/scrapy/scraptool/public_reader/markitdown/search_backends/upstream_cli/video_ytdlp` 均已在 `VERIFICATION_GAPS.md` 记录 LIVE 回执。

## scripts/runtime/_safe_extract.py

- 类型：Python 共享库模块（无 CLI 入口，ZipSlip 防护解压助手）
- 能做什么：提供 user_cache_dir()、validate_zip_members()、safe_extract_zip()：在用户缓存目录下创建隔离临时目录，逐成员校验 zip 条目路径，拒绝 ../ 等逃逸路径，并提供 ready_marker 已就绪快捷返回，供脚本安全解压外部下载的 zip 运行时。
- 不能/边界：无命令行接口；只处理 zip 格式，不校验归档内容签名或哈希；不负责下载、也不验证解压后的可执行代码安全性；依赖调用方传入的 ready_marker 判断复用。
- 正确用法（argparse/入口）：模块导入：from _safe_extract import safe_extract_zip, validate_zip_members；safe_extract_zip(zip_path, dest, ready_marker='...') 返回已解析目标目录。被 research_platform_search、research_public_index、research_boundary_refresh_1197 等按名导入。
- 当前实测：
  - 方式 COMPILE/IMPORT/OFFLINE_TEST｜时间 2026-12-27T17:00:33+08:00（Asia/Shanghai）｜命令 `python -X utf8 receipts/H_runtime/checks/check_safe_extract.py`｜status=exit 0（timed_out=false）
    关键输出/错误：{"py_compile": "ok", "import": "ok", "bad_member_result": "unsafe_zip_member:../escape.txt", "bad_rejected": true, "good_extracted_text": "safe-extract-ok", "returned_dest_matches": true, "marker_shortcut_matches": true}
    回执路径：receipts/H_runtime/_safe_extract.py.json；receipts/H_runtime/runs/_safe_extract.py/helper_compile_import_zip/stdout.log；receipts/H_runtime/runs/_safe_extract.py/helper_compile_import_zip/stderr.log
  - 补充证据：receipts/H_runtime/checks/check_safe_extract.py；receipts/H_runtime/pyc/_safe_extract.pyc（py_compile/import 与离线断言同一回执内）
- 常见误判：误当成独立 CLI 或通用解压器；把 validate_zip_members 的拒绝当成下载失败；以为它会自动校验 zip 内文件哈希；把 ready_marker 存在当作内容完整性证明。
- 依赖：Python 标准库 pathlib/os/secrets/shutil/tempfile/time/zipfile；同目录 _paths.py；调用方需先下载 zip。
- 建议组合：与 research_agent_reach_setup.py 的资产校验、research_platform_search.py / research_public_index.py 的 zip 运行时解压配合；解压前先由上游核对 SHA-256。

## scripts/runtime/firecrawl_local_stack.py

- 类型：Python 本机 Docker Compose 运维 CLI（localhost:3002 自托管 Firecrawl）
- 能做什么：把 vendor/upstream/firecrawl/docker-compose.yaml 改写为本地 GHCR 镜像、低资源并发配置，仅启动 /v2/scrape 所需服务（api + playwright-service + redis + rabbitmq + nuq-postgres），提供 --start/--stop/--status/--pull/--proxy/--json；可探测 127.0.0.1:3002 的 HTTP 状态与容器列表。
- 不能/边界：仅本机 127.0.0.1 绑定，不对外提供抓取服务；需要 Docker Desktop + Compose + 镜像；--pull 会拉大镜像（慢且需网络）；proxy 默认值针对 fake-IP/TUN 环境，若本机无 7890 代理须显式 --proxy ''；不解决平台登录或验证码。
- 正确用法（argparse/入口）：python scripts/runtime/firecrawl_local_stack.py --start [--proxy ""] | --status [--json] | --stop | --pull；环境变量 FIRECRAWL_DOCKER_PROXY 可覆盖代理。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:00:33+08:00 → 2026-12-27T17:00:34+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/firecrawl_local_stack.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: firecrawl_local_stack.py [-h] [--start] [--stop] [--status] [--pull] |                                 [--proxy PROXY] [--json] | Manage the optional local Firecrawl self-hosted API stack (Docker Compose, localhost:3002). | This turns the upstream firecrawl/firecrawl docker-compose.yaml into 
    回执路径：receipts/H_runtime/firecrawl_local_stack.py.json；receipts/H_runtime/runs/firecrawl_local_stack.py/help/stdout.log；receipts/H_runtime/runs/firecrawl_local_stack.py/help/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:00:34+08:00 → 2026-12-27T17:00:36+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/firecrawl_local_stack.py --status --json`｜status=exit 0（timed_out=false）
    关键输出/错误：docker=DockerDesktop, compose=true, http.ok=true/http_status=200/base=http://127.0.0.1:3002, containers_rc=0, ok=true；stderr 含 PROXY_PASSWORD/SEARXNG_* 未设置警告
    回执路径：receipts/H_runtime/firecrawl_local_stack.py.json；receipts/H_runtime/runs/firecrawl_local_stack.py/status_json/stdout.log；receipts/H_runtime/runs/firecrawl_local_stack.py/status_json/stderr.log
- 常见误判：把 --status 成功当成任意公网页面都能抓；把容器 up 当成平台未封锁；忽略 stderr 中未设置 PROXY_PASSWORD/SEARXNG_* 的 Compose 警告而误判服务故障；对外暴露 3002 端口。
- 依赖：Docker Desktop、docker compose、vendor/deploy/firecrawl/docker-compose.yml、vendor/upstream/firecrawl；仅标准库 argparse/json/subprocess/urllib/shutil/pathlib/time。
- 建议组合：作为 research_fetch_fallback.py 之外的本地渲染后端备选；先 --status 确认，再决策是否 --start；可与 research_egress.py 的出口探测配合定位 Playwright 容器网络问题。

## scripts/runtime/research_autoscraper.py

- 类型：Python AutoScraper 规则学习适配器 CLI（静态 HTML）
- 能做什么：用 --wanted 提供的字面样本值在静态 HTML 上学习选择器规则，输出匹配值、规则数与可复用模型 JSON（--save-model/--output-dir）；--model-in 可在相似页面复用已学规则；含 --health 检查 vendored autoscraper 1.1.14。
- 不能/边界：必须有样本值或已有模型，不能无样本自动发现字段；不执行 JavaScript，SPA/渲染页不可见；DOM 改版后规则失效；不是搜索引擎，也不保证跨页面泛化。
- 正确用法（argparse/入口）：python scripts/runtime/research_autoscraper.py --url URL --wanted '样本1' [--wanted '样本2'] [--model-in M] [--save-model M] [--output-dir DIR] [--json] [--timeout S]；python ... --health。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:00:36+08:00 → 2026-12-27T17:00:37+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_autoscraper.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_autoscraper.py [-h] [--url URL] [--health] [--json] |                                [--wanted WANTED] [--model-in MODEL_IN] |                                [--save-model SAVE_MODEL] |                                [--output-dir OUTPUT_DIR] [--timeout TIMEOUT]
    回执路径：receipts/H_runtime/research_autoscraper.py.json；receipts/H_runtime/runs/research_autoscraper.py/help/stdout.log；receipts/H_runtime/runs/research_autoscraper.py/help/stderr.log
  - 方式 OFFLINE_TEST｜时间 2026-12-27T17:00:37+08:00 → 2026-12-27T17:00:38+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_autoscraper.py --health`｜status=exit 0（timed_out=false）
    关键输出/错误：{ "ok": true, "runtime": "C:\\Users\\hghas\\.codex\\skills\\deep-research-loop\\vendor\\runtime\\autoscraper\\Lib\\site-packages", "version": "1.1.14" }
    回执路径：receipts/H_runtime/research_autoscraper.py.json；receipts/H_runtime/runs/research_autoscraper.py/health/stdout.log；receipts/H_runtime/runs/research_autoscraper.py/health/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:01:52+08:00 → 2026-12-27T17:01:54+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_autoscraper.py --url https://example.com/ --wanted "Example Domain" --output-dir receipts/H_runtime/work/autoscraper_example --json --timeout 15`｜status=exit 0（timed_out=false）
    关键输出/错误：schema=research-autoscraper-v1, status=ok, rules=1, rows_returned=1, model_out=.../work/autoscraper_example/autoscraper-model.json
    回执路径：receipts/H_runtime/research_autoscraper.py.json；receipts/H_runtime/runs/research_autoscraper.py/example_com/stdout.log；receipts/H_runtime/runs/research_autoscraper.py/example_com/stderr.log
  产物回执：receipts/H_runtime/work/autoscraper_example/autoscraper-model.json; receipts/H_runtime/work/autoscraper_example/autoscraper-result.json
- 常见误判：把 values_exact 拼接出的长串当成一个独立字段；把 rules=1 误认为已覆盖整页；在有 JS 渲染的页面上把 0 结果归因于平台封禁；把 --health=ok 等同于规则可用。
- 依赖：vendor/runtime/autoscraper/Lib/site-packages（autoscraper 1.1.14）+ vendor/runtime/extract/Lib/site-packages 共享依赖（requests/bs4）；标准库 argparse/json/importlib。
- 建议组合：先用 research_extract.py 或 research_fetch_shim.py 拿到稳定 HTML，再用样本学习规则；规则模型可交给 research_scrapy.py / research_crawlee.py 风格的批量抓取流程复用；与 research_markitdown.py 做文本结果对照。

## scripts/runtime/research_boundary_refresh_1197.py

- 类型：Python 一次性边界复测脚本 CLI（固定用例集）
- 能做什么：复现 turn 1197 的接口级边界：4 个 X handle 的匿名 GET、1 个 Bilibili 动态反向 WBI 签名请求、1 个随包 yt-dlp 的 TikTok 元数据读取；保留原始响应体与 SHA-256，输出分类与 all_expected/complete 判定。
- 不能/边界：用例集硬编码、只适合复核该历史边界，不是通用采集器；无登录/cookie/token/浏览器 profile/验证码绕过/身份轮换/重试；所有用例 complete=false，502/API_ERROR/COMMENTS_ZERO 等只代表当时出口与接口状态，不能推断平台永久封锁。
- 正确用法（argparse/入口）：python scripts/runtime/research_boundary_refresh_1197.py --output-dir DIR [--proxy PROXY] [--timeout S]；输出 boundary-refresh-1197-result.json 与原始 *.bin。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:00:38+08:00 → 2026-12-27T17:00:40+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_boundary_refresh_1197.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_boundary_refresh_1197.py [-h] [--proxy PROXY] |                                          [--timeout TIMEOUT] |                                          --output-dir OUTPUT_DIR | One-shot interface-level boundaries observed in turn 1197. Fresh GETs for four
    回执路径：receipts/H_runtime/research_boundary_refresh_1197.py.json；receipts/H_runtime/runs/research_boundary_refresh_1197.py/help/stdout.log；receipts/H_runtime/runs/research_boundary_refresh_1197.py/help/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:00:40+08:00 → 2026-12-27T17:00:52+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_boundary_refresh_1197.py --proxy "" --timeout 3 --output-dir receipts/H_runtime/work/boundary_refresh_actual`｜status=exit 2（timed_out=false）
    关键输出/错误：schema=research-boundary-refresh-1197-v1, all_expected=false, complete=false；x_meta/x_google/x_apple/x_qwen=502 UNCLASSIFIED, bilibili_reverse_cursor=API_ERROR, tiktok_ytdlp_comments=COMMENTS_ZERO(http_status=0)
    回执路径：receipts/H_runtime/research_boundary_refresh_1197.py.json；receipts/H_runtime/runs/research_boundary_refresh_1197.py/live_bound_probe/stdout.log；receipts/H_runtime/runs/research_boundary_refresh_1197.py/live_bound_probe/stderr.log
  产物回执：receipts/H_runtime/work/boundary_refresh_actual/boundary-refresh-1197-result.json; receipts/H_runtime/work/boundary_refresh_actual/tiktok_ytdlp/7304809083817774382.info.json
- 常见误判：把 all_expected=false 当成脚本坏掉；把 502 UNCLASSIFIED 当成 X 平台封号；把 tiktok_ytdlp_comments=COMMENTS_ZERO 当成无评论；把 --proxy '' 直连结果推广到代理出口。
- 依赖：标准库 + 同目录 _paths.py、research_bilibili_comments.py、research_bilibili_wbi_comments.py、research_video_ytdlp.py（yt-dlp 随包运行时）；出参目录需可写。
- 建议组合：与 research_egress_probe.py / research_egress_boundary.py 联合解释出口与平台边界；与 research_video_ytdlp.py 对 TikTok 元数据结果做二次核验。

## scripts/runtime/research_browser_render.py

- 类型：Python 无头浏览器渲染适配器 CLI（最后一级匿名渲染）
- 能做什么：用 vendored Playwright/Patchright Chromium 执行页面 JS，读取可见文本、标题、价格样式字段与 cookie 计数；默认阻止图片/字体/媒体并匿名只读；支持 --check、--wait-ms、--wait-selector、--patchright、--no-block-assets、--no-scroll、--proxy、--save、--preview。输出 JSON 信封含 ok/via/ms/chars/blocked_assets。
- 不能/边界：没有 --json 参数（usage 文档提到 --json 但实际 argparse 未定义，传了会 exit 2）；默认不提供登录态，不点击/不输入；阻塞静态资源导致部分图片文字不可见；渲染耗时高于纯 HTTP（实测约 5.4 s）；不绕过验证码。
- 正确用法（argparse/入口）：python scripts/runtime/research_browser_render.py URL [--wait-ms 1500] [--wait-selector CSS] [--patchright] [--no-scroll] [--no-block-assets] [--proxy P] [--save out.txt] [--preview N]；python ... --check。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:00:52+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_browser_render.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_browser_render.py [-h] [--check] [--wait-ms WAIT_MS] |                                   [--wait-selector WAIT_SELECTOR] |                                   [--timeout TIMEOUT] [--patchright] |                                   [--no-block-assets] [--no-scroll]
    回执路径：receipts/H_runtime/research_browser_render.py.json；receipts/H_runtime/runs/research_browser_render.py/help/stdout.log；receipts/H_runtime/runs/research_browser_render.py/help/stderr.log
  - 方式 CLI_HELP｜时间 2026-12-27T17:00:52+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_browser_render.py --check`｜status=exit 0（timed_out=false）
    关键输出/错误：{"playwright": true, "patchright": true, "chromium": ["chromium-1194","chromium-1248","chromium-1255","chromium_headless_shell-1194"], "cache": "C:\\Users\\hghas\\AppData\\Local\\ms-playwright"}
    回执路径：receipts/H_runtime/research_browser_render.py.json；receipts/H_runtime/runs/research_browser_render.py/check/stdout.log；receipts/H_runtime/runs/research_browser_render.py/check/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:01:54+08:00 → 2026-12-27T17:01:55+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_browser_render.py https://example.com/ --json --wait-ms 100 --timeout 15 --no-scroll --preview 200`｜status=exit 2（timed_out=false）
    关键输出/错误：stderr: research_browser_render.py: error: unrecognized arguments: --json（实际 argparse 未定义 --json）
    回执路径：receipts/H_runtime/research_browser_render.py.json；receipts/H_runtime/runs/research_browser_render.py/example_com/stdout.log；receipts/H_runtime/runs/research_browser_render.py/example_com/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:02:33+08:00 → 2026-12-27T17:02:39+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_browser_render.py https://example.com/ --wait-ms 100 --timeout 15 --no-scroll --preview 200`｜status=exit 0（timed_out=false）
    关键输出/错误：{"ok": true, "via": "browser_render", "title": "Example Domain", "chars": 917, "ms": 5436, "engine": "playwright", "blocked_assets": true, "cookie_count": 0}
    回执路径：receipts/H_runtime/research_browser_render.py.json；receipts/H_runtime/runs/research_browser_render.py/example_com_without_json/stdout.log；receipts/H_runtime/runs/research_browser_render.py/example_com_without_json/stderr.log
- 常见误判：照 help 文本加 --json 导致 unrecognized arguments；把 --check 成功（playwright/patchright/chromium 就绪）当成目标页可渲染；把 cookie_count=0 误读为已登录；把默认阻断资源导致的缺字当页面本身没有内容。
- 依赖：vendored playwright/patchright 与 ms-playwright Chromium 缓存、_paths.py、research_egress_probe.py；标准库 argparse/json/re/pathlib。
- 建议组合：作为 research_fetch_fallback.py 与 research_fetch_shim.py 的浏览器级 rung；与 research_crawl4ai.py / research_cloakbrowser.py 比较渲染与指纹强度；先 --check 再做抓取。

## scripts/runtime/research_browser_use.py

- 类型：Python browser-use LLM 驱动浏览器代理桥接 CLI（可选付费/密钥档）
- 能做什么：以自然语言 task 驱动 vendored browser-use 1.0（CDP 连接随包 Chromium），完成交互式抓取；--health 报告运行时、Chromium、llm_ready 与版本；无 LLM key 时返回 NEED_SETUP；--api-key 可临时覆盖且不落盘。
- 不能/边界：必须提供 OPENAI_API_KEY / ANTHROPIC_API_KEY / GOOGLE_API_KEY 之一或 --api-key 才会执行任务；本轮审计未执行任何付费/登录请求；--max-steps 有界；结果受 LLM 判断影响，需复核；不保存密钥。
- 正确用法（argparse/入口）：python scripts/runtime/research_browser_use.py '任务描述' --url URL [--json] [--max-steps N] [--api-key KEY]；python ... --health。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:00:52+08:00 → 2026-12-27T17:00:53+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_browser_use.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_browser_use.py [-h] [--url URL] [--health] [--json] |                                [--api-key API_KEY] [--max-steps MAX_STEPS] |                                [task] | browser-use bridge: LLM-driven browser agent for interactive scraping tasks.
    回执路径：receipts/H_runtime/research_browser_use.py.json；receipts/H_runtime/runs/research_browser_use.py/help/stdout.log；receipts/H_runtime/runs/research_browser_use.py/help/stderr.log
  - 方式 OFFLINE_TEST｜时间 2026-12-27T17:00:53+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_browser_use.py --health`｜status=exit 0（timed_out=false）
    关键输出/错误：{"ok": true, "runtime": ".../vendor/runtime/crawl4ai", "chromium": ".../vendor/browser/chromium/chrome.exe", "llm_ready": false, "browser_use_version": "1.0.12"}
    回执路径：receipts/H_runtime/research_browser_use.py.json；receipts/H_runtime/runs/research_browser_use.py/health/stdout.log；receipts/H_runtime/runs/research_browser_use.py/health/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:01:54+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_browser_use.py "Return the page title" --url https://example.com/ --json --max-steps 1`｜status=exit 1（timed_out=false）
    关键输出/错误：{"ok": false, "error": "NEED_SETUP", "hint": "需要 LLM key：设置 OPENAI_API_KEY / ANTHROPIC_API_KEY / GOOGLE_API_KEY 之一（--api-key 也可）"}
    回执路径：receipts/H_runtime/research_browser_use.py.json；receipts/H_runtime/runs/research_browser_use.py/no_key_task/stdout.log；receipts/H_runtime/runs/research_browser_use.py/no_key_task/stderr.log
- 常见误判：把 --health ok=true（llm_ready=false）当成可直接跑任务；把 NEED_SETUP 误判为浏览器或平台故障；以为不配 key 也能驱动 LLM；把 --api-key 推测为会写入配置。
- 依赖：vendor/runtime/crawl4ai（browser-use 1.0.12）、vendor/browser/chromium/chrome.exe、环境变量 OPENAI_API_KEY/ANTHROPIC_API_KEY/GOOGLE_API_KEY、BROWSER_USE_MODEL；标准库 argparse/json/os/pathlib。
- 建议组合：放在 research_browser_render.py / research_crawl4ai.py 之后处理必须交互的页面；与 research_upstream_cli.py browser-use 入口共享同一 vendored 运行时；有密钥时先 --health 再运行。

## scripts/runtime/research_camoufox.py

- 类型：Python Camoufox/camoucat Firefox 反检测浏览器桥接 CLI（可选档）
- 能做什么：检查 vendored camoucore/camoucat 包与浏览器本体是否就绪（--health），提供 --install 调用 camoucat fetch 按需下载约 2.4GB 的 Firefox 反检测浏览器，并对 URL 执行 --json 抓取；定位为 Chromium 系隐身档（cloakbrowser/crawl4ai）受阻后的 Firefox 指纹轮换备选。
- 不能/边界：当前浏览器本体未安装（browser=null），--health 与抓取均 exit 1 并提示 NEED_SETUP；--install 下载体积大、耗时且需网络，本轮审计未执行安装；CAMOUCAT_PATH 可覆盖工具路径；不读登录态/不绕过验证码。
- 正确用法（argparse/入口）：python scripts/runtime/research_camoufox.py --health | --install | URL [--json] [--timeout S]；环境变量 CAMOUCAT_PATH。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:00:53+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_camoufox.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_camoufox.py [-h] [--health] [--install] [--json] |                             [--timeout TIMEOUT] |                             [url] | Camoufox/camoucat bridge: the Firefox-based anti-detect browser, optional tier.
    回执路径：receipts/H_runtime/research_camoufox.py.json；receipts/H_runtime/runs/research_camoufox.py/help/stdout.log；receipts/H_runtime/runs/research_camoufox.py/help/stderr.log
  - 方式 OFFLINE_TEST｜时间 2026-12-27T17:00:53+08:00 → 2026-12-27T17:01:00+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_camoufox.py --health`｜status=exit 1（timed_out=false）
    关键输出/错误：{"ok": false, "browser": null, "hint": "Camoufox 浏览器本体未安装：运行 `python research_camoufox.py --install`（下载 ~2.4GB）"}
    回执路径：receipts/H_runtime/research_camoufox.py.json；receipts/H_runtime/runs/research_camoufox.py/health/stdout.log；receipts/H_runtime/runs/research_camoufox.py/health/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:01:55+08:00 → 2026-12-27T17:01:59+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_camoufox.py https://example.com/ --json --timeout 5`｜status=exit 1（timed_out=false）
    关键输出/错误：{"ok": false, "error": null, "hint": "Camoufox 浏览器本体未安装：运行 `python research_camoufox.py --install`（下载 ~2.4GB）"}
    回执路径：receipts/H_runtime/research_camoufox.py.json；receipts/H_runtime/runs/research_camoufox.py/example_com_attempt/stdout.log；receipts/H_runtime/runs/research_camoufox.py/example_com_attempt/stderr.log
- 常见误判：把 health 中 package 字段显示成 <module ...> 当成版本号或安装成功；把 exit 1 当成平台封锁而非本地浏览器未安装；以为 --health 会自动触发下载；将 --install 当作轻量操作。
- 依赖：vendor/runtime/crawl4ai/Lib/site-packages/camoucore/camoucat、camoucat fetch 下载的浏览器本体（~2.4GB）、CAMOUCAT_PATH；标准库 argparse/json/subprocess/pathlib。
- 建议组合：仅在 research_cloakbrowser.py / research_crawl4ai.py 等 Chromium 隐身档失败后考虑；启用前先 --health，再决定是否在隔离环境执行 --install；与 research_scrapling.py 的 stealth 档对比成本。

## scripts/runtime/research_cloakbrowser.py

- 类型：Python CloakBrowser 隐身 Chromium 适配器 CLI（子进程隔离）
- 能做什么：在独立 venv 中调用 CloakBrowser v0.6.3（源码级指纹补丁 + 可选 HumanConfig 行为层），抓取 URL 并写 schema=research-cloakbrowser-v1 的结果 JSON（title/text/html_len/items/auth=cookies_read:false）；可选 --wait-ms、--proxy、--timeout。
- 不能/边界：依赖 CLOAKBROWSER_PYTHON 或 ~/.agent-reach/tools/cloakbrowser/venv 中的独立 venv 与 Chromium，默认链不导入该包；never 读取用户 cookie/token/profile，不登录；耗时较高（实测 ~16 s）；不是万能绕过，仍可能遇到平台挑战。
- 正确用法（argparse/入口）：python scripts/runtime/research_cloakbrowser.py --url URL --output-dir DIR [--wait-ms 3000] [--proxy P] [--timeout S]；环境变量 CLOAKBROWSER_PYTHON。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:01:00+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_cloakbrowser.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_cloakbrowser.py [-h] --url URL --output-dir OUTPUT_DIR |                                 [--wait-ms WAIT_MS] [--proxy PROXY] |                                 [--timeout TIMEOUT] | CloakBrowser adapter — stealth Chromium that passes bot detection.
    回执路径：receipts/H_runtime/research_cloakbrowser.py.json；receipts/H_runtime/runs/research_cloakbrowser.py/help/stdout.log；receipts/H_runtime/runs/research_cloakbrowser.py/help/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:01:00+08:00 → 2026-12-27T17:01:16+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_cloakbrowser.py --url https://example.com/ --output-dir receipts/H_runtime/work/cloak_example --wait-ms 500 --timeout 20`｜status=exit 0（timed_out=false）
    关键输出/错误：{"schema": "research-cloakbrowser-v1", "status": "ok", "stop_reason": "OK", "target": "https://example.com/", "text_chars": 917, "note": ""}
    回执路径：receipts/H_runtime/research_cloakbrowser.py.json；receipts/H_runtime/runs/research_cloakbrowser.py/example_com_attempt/stdout.log；receipts/H_runtime/runs/research_cloakbrowser.py/example_com_attempt/stderr.log
  产物回执：receipts/H_runtime/work/cloak_example/cloakbrowser-result.json
- 常见误判：把 example.com 的 status=ok 解读为已突破所有反爬；把 exit 0 但没有 --json 参数当成静默失败（结果落在 output-dir）；把 venv 缺失误判为站点封禁；把 text_chars=917 当正文长度而非多语言全文。
- 依赖：CLOAKBROWSER_PYTHON 或 ~/.agent-reach/tools/cloakbrowser/venv/Scripts/python.exe（POSIX bin/python）、CloakBrowser v0.6.3 Chromium；_paths.py + 标准库 argparse/subprocess/tempfile。
- 建议组合：作为 research_fetch_fallback.py 浏览器阶梯的高强度 rung；与 research_browser_render.py（普通无头）、research_crawl4ai.py（Markdown 抽取）按成本递进；结果可与 research_fetch_shim.py 的 fallback.via 对照。

## scripts/runtime/research_crawl4ai.py

- 类型：Python Crawl4AI vendored 浏览器 Markdown 抽取 CLI
- 能做什么：用 vendor/runtime/crawl4ai（crawl4ai 0.9 + patchright）与 vendor/browser/chromium/chrome.exe 渲染 JS 页面并输出 LLM 友好的 Markdown/JSON 信封；--health 校验运行时与 Chromium；支持 --wait-for CSS 选择器、--timeout、--no-js；可选 LLM 功能需另行提供 key，但抽取本身无需 key。
- 不能/边界：只做一次性页面渲染与抽取，不做登录、cookie/token/profile 读取；耗时较长（实测 health 约 9.3 s）；--no-js 退化为静态；临界反爬场景仍需 cloakbrowser/scrapling，不能保证 100% 抽取成功。
- 正确用法（argparse/入口）：python scripts/runtime/research_crawl4ai.py URL [--json] [--wait-for CSS] [--timeout S] [--no-js]；python ... --health。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:01:16+08:00 → 2026-12-27T17:01:17+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_crawl4ai.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_crawl4ai.py [-h] [--health] [--json] [--timeout TIMEOUT] |                             [--wait-for WAIT_FOR] [--no-js] |                             [url] | Crawl4AI vendor tier: LLM-optimized Markdown extraction with a real browser.
    回执路径：receipts/H_runtime/research_crawl4ai.py.json；receipts/H_runtime/runs/research_crawl4ai.py/help/stdout.log；receipts/H_runtime/runs/research_crawl4ai.py/help/stderr.log
  - 方式 OFFLINE_TEST｜时间 2026-12-27T17:01:17+08:00 → 2026-12-27T17:01:26+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_crawl4ai.py --health`｜status=exit 0（timed_out=false）
    关键输出/错误：ok=true, chromium=.../vendor/browser/chromium/chrome.exe, runtime=.../vendor/runtime/crawl4ai, crawl4ai_version=<module 'crawl4ai.__version__' ...>
    回执路径：receipts/H_runtime/research_crawl4ai.py.json；receipts/H_runtime/runs/research_crawl4ai.py/health/stdout.log；receipts/H_runtime/runs/research_crawl4ai.py/health/stderr.log
- 常见误判：把 crawl4ai_version 输出为 <module 'crawl4ai.__version__' ...> 当成报错；把 --health ok 等同于目标 URL 已抓通；以为需要 LLM key 才能抽取；把 --no-js 与渲染页混淆。
- 依赖：vendor/runtime/crawl4ai/Lib/site-packages、vendor/browser/chromium/chrome.exe、patchright；标准库 argparse/asyncio/subprocess/tempfile/urllib。
- 建议组合：与 research_browser_render.py 形成 Markdown 抽取对；与 research_scrapling.py 的 TLS/Cloudflare 档互补；作为 research_fetch_fallback.py 的浏览器 rung 候选。

## scripts/runtime/research_crawlee.py

- 类型：Python Crawlee 4 适配器 CLI（CheerioCrawler 静态 HTTP/HTML 有限同域跟随）
- 能做什么：通过 vendor/node/crawlee 与 Node >=22.15 调用 research_crawlee_runner.mjs（CheerioCrawler），抓取单页或按 --max-pages 有限同域跟随，输出 schema=research-crawlee-v1 的标题/文本/HTML 长度与 limitations；--health 报告 Crawlee 4.0.2、Node 版本与入口。
- 不能/边界：只做静态 HTTP + Cheerio DOM 解析，不执行 JS，SPA 需浏览器档；默认 --max-pages=1 仅抓给定 URL；无登录会话/代理轮换；无回执里记录的 25 s 耗时包含 Node 启动/ crawling 与超时重试。
- 正确用法（argparse/入口）：python scripts/runtime/research_crawlee.py URL [--url URL] [--max-pages N] [--timeout S] [--output-dir DIR] [--json]；python ... --health；也可 python awr.py run crawlee URL --json。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:01:26+08:00 → 2026-12-27T17:01:27+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_crawlee.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_crawlee.py [-h] [--url URL_OPT] [--health] [--json] |                            [--output-dir OUTPUT_DIR] [--max-pages MAX_PAGES] |                            [--timeout TIMEOUT] |                            [url_pos]
    回执路径：receipts/H_runtime/research_crawlee.py.json；receipts/H_runtime/runs/research_crawlee.py/help/stdout.log；receipts/H_runtime/runs/research_crawlee.py/help/stderr.log
  - 方式 OFFLINE_TEST｜时间 2026-12-27T17:01:27+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_crawlee.py --health`｜status=exit 0（timed_out=false）
    关键输出/错误：{ "ok": true, "runtime": "C:\\Users\\hghas\\.codex\\skills\\deep-research-loop\\vendor\\node\\crawlee\\node_modules\\crawlee", "crawlee_version": "4.0.2", "node": "C:\\nvm4w\\nodejs\\node.EXE", "node_version": "v22.23.5", "node_min": ">=22.15.0", "entry": "C:\\Users\\hghas\\.codex\\skills\\deep-research-loop\\vendor\\node\\crawlee\\node_modules\\crawlee\\index.js", "optional_br…
    回执路径：receipts/H_runtime/research_crawlee.py.json；receipts/H_runtime/runs/research_crawlee.py/health/stdout.log；receipts/H_runtime/runs/research_crawlee.py/health/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:01:59+08:00 → 2026-12-27T17:02:24+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_crawlee.py https://example.com/ --max-pages 1 --timeout 10 --output-dir receipts/H_runtime/work/crawlee_example --json`｜status=exit 0（timed_out=false）
    关键输出/错误：{"schema": "research-crawlee-v1", "status": "ok", "crawler": "CheerioCrawler", "crawlee_version": "4.0.2", "text_chars": 156, "rows_returned": 1, "stop_reason": "OK"}
    回执路径：receipts/H_runtime/research_crawlee.py.json；receipts/H_runtime/runs/research_crawlee.py/example_com/stdout.log；receipts/H_runtime/runs/research_crawlee.py/example_com/stderr.log
  产物回执：receipts/H_runtime/work/crawlee_example/crawlee-result.json
- 常见误判：以为 Crawlee 一定带浏览器渲染；把 --max-pages 默认 1 当成整站抓取；把 Node 健康状态当成页面可读证明；把 limitations 中的静态限制忽略。
- 依赖：vendor/node/crawlee/node_modules/crawlee（4.0.2）、Node >=22.15.0（实测 v22.23.5）、research_crawlee_runner.mjs、CRAWLEE_ENTRY 环境变量；标准库 argparse/subprocess/tempfile。
- 建议组合：与 research_scrapy.py 同属结构化静态爬取的轻量档；需要 JS 时切 research_crawl4ai.py / research_cloakbrowser.py；与 research_upstream_cli.py crawlee 入口共享运行时。

## scripts/runtime/research_crawlee_runner.mjs

- 类型：Node.js ESM 子进程执行器（由 research_crawlee.py 调用，非人工首选入口）
- 能做什么：读取 process.argv 的 (url, maxPagesS, timeoutS, outPath) 与环境变量 CRAWLEE_ENTRY，动态 import CheerioCrawler，按 maxRequestsPerCrawl 有界抓取并同域 enqueueLinks，写 {rows,error,finish_reason} JSON；出错时 exitCode=1。
- 不能/边界：缺少 CRAWLEE_ENTRY 直接抛 'CRAWLEE_ENTRY not set' 并写 ERROR 文件（实测 exit 1），不会自行定位 vendor 包；只支持 CheerioCrawler，不渲染 JS；正文截断 200000 字符；不由用户直接运行。
- 正确用法（argparse/入口）：由 research_crawlee.py 通过 CRAWLEE_ENTRY=<vendor/node/crawlee/node_modules/crawlee/index.js> 调用：node research_crawlee_runner.mjs URL MAX_PAGES TIMEOUT OUT.json；node --check 仅做语法检查。
- 当前实测：
  - 方式 COMPILE｜时间 2026-12-27T17:01:27+08:00（Asia/Shanghai）｜命令 `node --check scripts/runtime/research_crawlee_runner.mjs`｜status=exit 0（timed_out=false）
    关键输出/错误：
    回执路径：receipts/H_runtime/research_crawlee_runner.mjs.json；receipts/H_runtime/runs/research_crawlee_runner.mjs/node_check/stdout.log；receipts/H_runtime/runs/research_crawlee_runner.mjs/node_check/stderr.log
  - 方式 OFFLINE_TEST｜时间 2026-12-27T17:01:27+08:00（Asia/Shanghai）｜命令 `node scripts/runtime/research_crawlee_runner.mjs https://example.com/ 1 2 missing-entry-output.json`｜status=exit 1（timed_out=false）
    关键输出/错误：stdout/stderr 为空；runs/research_crawlee_runner.mjs/missing_entry_negative/missing-entry-output.json = {"rows":[],"error":"Error: CRAWLEE_ENTRY not set","finish_reason":"ERROR"}
    回执路径：receipts/H_runtime/research_crawlee_runner.mjs.json；receipts/H_runtime/runs/research_crawlee_runner.mjs/missing_entry_negative/stdout.log；receipts/H_runtime/runs/research_crawlee_runner.mjs/missing_entry_negative/stderr.log
  产物回执：receipts/H_runtime/runs/research_crawlee_runner.mjs/missing_entry_negative/missing-entry-output.json
- 常见误判：直接 node 运行并误报脚本损坏（实际缺 CRAWLEE_ENTRY）；把 node --check 通过当成运行时可用；把 finish_reason=ERROR 当作一定来自目标站点；忽略 outPath 必须可写。
- 依赖：Node.js（>=22.15）、vendor/node/crawlee/node_modules/crawlee、CRAWLEE_ENTRY 环境变量；Node 内置 fs/url 模块。
- 建议组合：只与 research_crawlee.py 配套；调试时先看 research_crawlee.py --health 与 CRAWLEE_ENTRY，再查 runner 输出 JSON。

## scripts/runtime/research_curl_impersonate.py

- 类型：Python curl-impersonate TLS/HTTP2 指纹伪装适配器 CLI
- 能做什么：调用 vendor/tools/curl-impersonate 的 curl-impersonate.exe（v2.5.0，BoringSSL/HTTP2/HTTP3），支持 Chrome/Edge/Firefox/Safari/Tor 多档 --profile；通过临时 curl --config 传递 URL 避免 shell 解释 &；输出 schema=research-curl-impersonate-v1，含 HTTP 状态、content_type、文本与 limitations；--health 列出全部 profile。
- 不能/边界：纯 HTTP 层，不执行 JavaScript、无 cookie jar/登录态，仅公开页；--max-bytes 限制体积；Windows wrapper profile 与浏览器版本强相关，某些 profile 被拒需换档；不做验证码绕过。
- 正确用法（argparse/入口）：python scripts/runtime/research_curl_impersonate.py URL [--profile chrome136] [--timeout S] [--max-bytes N] [--output-dir DIR] [--json]；python ... --health。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:01:27+08:00 → 2026-12-27T17:01:28+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_curl_impersonate.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_curl_impersonate.py [-h] [--url URL_OPT] [--profile PROFILE] |                                     [--timeout TIMEOUT] |                                     [--max-bytes MAX_BYTES] [--health] |                                     [--json] [--output-dir OUTPUT_DIR]
    回执路径：receipts/H_runtime/research_curl_impersonate.py.json；receipts/H_runtime/runs/research_curl_impersonate.py/help/stdout.log；receipts/H_runtime/runs/research_curl_impersonate.py/help/stderr.log
  - 方式 OFFLINE_TEST｜时间 2026-12-27T17:01:28+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_curl_impersonate.py --health`｜status=exit 0（timed_out=false）
    关键输出/错误：ok=true, version=curl 8.23.0-IMPERSONATE v2.5.0, profiles 含 chrome100..chrome154/firefox133..160/safari153..270/tor145 等, js=false
    回执路径：receipts/H_runtime/research_curl_impersonate.py.json；receipts/H_runtime/runs/research_curl_impersonate.py/health/stdout.log；receipts/H_runtime/runs/research_curl_impersonate.py/health/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:02:24+08:00 → 2026-12-27T17:02:26+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_curl_impersonate.py https://example.com/ --profile chrome136 --timeout 10 --max-bytes 100000 --output-dir receipts/H_runtime/work/curl_example --json`｜status=exit 0（timed_out=false）
    关键输出/错误：{"schema": "research-curl-impersonate-v1", "retrieved_at": "2026-12-27T09:02:26.408974+00:00", "status": "ok", "runtime": "C:\\Users\\hghas\\.codex\\skills\\deep-research-loop\\vendor\\tools\\curl-impersonate", "version": "curl 8.23.0-IMPERSONATE (Windows) libcurl/8.23.0-IMPERSONATE BoringSSL zlib/1.4 brotli/1.2.1 zstd/1.6.0 c-ares/1.34.9 WinIDN nghttp2/1.63.0 ngtcp2/1.20.0 ngh…
    回执路径：receipts/H_runtime/research_curl_impersonate.py.json；receipts/H_runtime/runs/research_curl_impersonate.py/example_com/stdout.log；receipts/H_runtime/runs/research_curl_impersonate.py/example_com/stderr.log
  产物回执：receipts/H_runtime/work/curl_example/curl-impersonate-result.json
- 常见误判：把 TLS 指纹伪装等同于浏览器渲染；把 --health profiles 列表当成所有 profile 均可用；把 HTTP 200 薄正文当可读结果；用 --profile 失败后直接断定平台封禁。
- 依赖：vendor/tools/curl-impersonate/curl-impersonate.exe（curl 8.23.0-IMPERSONATE v2.5.0）、vendor/runtime/extract/Lib/site-packages（bs4）；标准库 argparse/subprocess/tempfile。
- 建议组合：介于 research_egress.py（出口）与 research_scraptool.py（curl-cffi 阶梯）/ research_browser_render.py（JS 渲染）之间；被 research_platform_search.py 作为 _curl_site 调用。

## scripts/runtime/research_egress.py

- 类型：Python 出口代理发现与直连/代理对比模块 + CLI
- 能做什么：从环境变量、WinINet 注册表、已知本地端口（7890/7891/10809/8080/1080）探测代理，提供 describe()/detect_proxy()/classify_error()/should_retry()/open_with_egress()/fetch_once()；--detect 输出策略与代理来源；--url 对比直连与代理结果，只在传输层失败（ssl/eof/reset/timeout/dns）时换出口重试。
- 不能/边界：只对传输层失败重试；对端已返回 HTTP 403/429/503 等平台判定不换出口；--url 以匿名 GET 为主，不做登录/验证码；fake-IP/TUN 环境下直连可能被 SSRF 防护误拒，需结合 research_egress_probe.py 解释；被 DRL_NO_EGRESS_RETRY 控制关闭重试。
- 正确用法（argparse/入口）：python scripts/runtime/research_egress.py --detect [--proxy P] [--timeout S]；python ... --url URL [--proxy P] [--timeout S]；库调用 import research_egress as e; e.open_with_egress(...)。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:01:28+08:00 → 2026-12-27T17:01:29+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_egress.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_egress.py [-h] [--detect] [--url URL] [--proxy PROXY] |                           [--timeout TIMEOUT] | Egress proxy discovery / direct-vs-proxy check | options:
    回执路径：receipts/H_runtime/research_egress.py.json；receipts/H_runtime/runs/research_egress.py/help/stdout.log；receipts/H_runtime/runs/research_egress.py/help/stderr.log
  - 方式 OFFLINE_TEST｜时间 2026-12-27T17:01:29+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_egress.py --detect`｜status=exit 0（timed_out=false）
    关键输出/错误：schema=research-egress-v1, retry_enabled=true, proxy=http://127.0.0.1:7890(proxy_source=wininet), egress_label=proxy:7890, retry_on=[ssl,eof,reset,timeout,dns]
    回执路径：receipts/H_runtime/research_egress.py.json；receipts/H_runtime/runs/research_egress.py/detect/stdout.log；receipts/H_runtime/runs/research_egress.py/detect/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:01:30+08:00 → 2026-12-27T17:01:31+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_egress.py --url https://example.com/ --timeout 8`｜status=exit 0（timed_out=false）
    关键输出/错误：ok=true, status=200, egress=direct, direct_status=200, retry_skipped=direct_answered_http, bytes=577, attempts=1(561ms)
    回执路径：receipts/H_runtime/research_egress.py.json；receipts/H_runtime/runs/research_egress.py/example_com/stdout.log；receipts/H_runtime/runs/research_egress.py/example_com/stderr.log
- 常见误判：把 --detect 的 proxy_source=wininet 当成所有请求都走代理（实测 example.com 直连 200 并 skip retry）；把 403/429 归因于出口 IP 并盲目换代理；把 transport retry 当成平台绕过。
- 依赖：Python 标准库 urllib/socket/winreg/re/os/pathlib + _paths.py；无第三方包、无 vendor 依赖。
- 建议组合：作为 research_egress_probe.py、research_fetch_fallback.py、research_fetch_shim.py、research_egress_boundary.py、research_public_egress_route.py 的底层出口判断；与 research_egress_probe.py 联合区分 unreachable_from_here 与 blocked_by_platform。

## scripts/runtime/research_egress_boundary.py

- 类型：Python 有界匿名出口取证 CLI（单次 GET + SHA-256）
- 能做什么：对调用方指定的单个 URL 发一次普通 GET，保存原始响应体与 HTTP/错误分类、SHA-256、case_name；生成 schema=research-egress-boundary-v1 的 JSON 与 probe-1.bin；显式记录 automatic_retries=0、authentication=none、cookies_read=false、complete=false。
- 不能/边界：不携带凭据/cookie/token/浏览器 profile，不自动重试、不绕过挑战；超时或报错只说明当时该出口状态，不是平台永久不可达的证据；单 URL 一次取证，不是抓取器。
- 正确用法（argparse/入口）：python scripts/runtime/research_egress_boundary.py --case-name NAME --url URL --output-dir DIR [--timeout S]；输出 egress-boundary-result.json 与 probe-N.bin。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:01:31+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_egress_boundary.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_egress_boundary.py [-h] --case-name CASE_NAME --url URL --output-dir OUTPUT_DIR [--timeout TIMEOUT]
    回执路径：receipts/H_runtime/research_egress_boundary.py.json；receipts/H_runtime/runs/research_egress_boundary.py/help/stdout.log；receipts/H_runtime/runs/research_egress_boundary.py/help/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:01:31+08:00 → 2026-12-27T17:01:33+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_egress_boundary.py --case-name audit-probe --url https://example.com/ --output-dir receipts/H_runtime/work/egress_boundary_example --timeout 8`｜status=exit 0（timed_out=false）
    关键输出/错误：{"schema": "research-egress-boundary-v1", "case_name": "audit-probe", "checks": 1, "statuses": [200]}；work/.../egress-boundary-result.json automatic_retries=0, cookies_read=false, complete=false
    回执路径：receipts/H_runtime/research_egress_boundary.py.json；receipts/H_runtime/runs/research_egress_boundary.py/example_com/stdout.log；receipts/H_runtime/runs/research_egress_boundary.py/example_com/stderr.log
  产物回执：receipts/H_runtime/work/egress_boundary_example/egress-boundary-result.json; receipts/H_runtime/work/egress_boundary_example/probe-1.bin
- 常见误判：把 status=ok 当成页面内容完整可读；把 complete=false 当成脚本失败；把自动重试计数 0 归因于网络正常；把单次 502/超时直接写成平台封禁结论。
- 依赖：Python 标准库 argparse/urllib/hashlib/datetime/pathlib + _paths.py；无第三方依赖。
- 建议组合：与 research_egress_probe.py（多目标分类）、research_public_egress_route.py（直连/代理路由哈希）组成匿名出口证据链；结果可作为 research_boundary_refresh_1197.py 的补充说明。

## scripts/runtime/research_egress_probe.py

- 类型：Python 出口可达性探针 CLI（区分本机不可达与平台拦截）
- 能做什么：对内置/自定义目标做 DNS/TCP/TLS/HTTP 分层探测与墙指纹识别，输出 reachable / blocked_by_platform / unreachable_from_here / walled_soft 分类、fake-IP 提示、egress_used 与解释字典；支持 --target name=URL、--only、--workers、--proxy、--no-proxy-retry、--output。
- 不能/边界：仅匿名 GET，不读凭据；默认内置目标集，随意 --only 只能缩小范围；fake-IP（198.18/15）会让带 SSRF 防护的抓取工具报 benchmarking range，这是本机代理特征而非平台封锁；代理重试仅针对传输层失败。
- 正确用法（argparse/入口）：python scripts/runtime/research_egress_probe.py [--target name=URL] [--only a,b] [--timeout S] [--workers N] [--proxy P] [--no-proxy-retry] [--output report.json]。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:03:00+08:00 → 2026-12-27T17:03:01+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_egress_probe.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_egress_probe.py [-h] [--target TARGET] [--only ONLY] |                                 [--timeout TIMEOUT] [--workers WORKERS] |                                 [--proxy PROXY] [--no-proxy-retry] |                                 [--output OUTPUT]
    回执路径：receipts/H_runtime/research_egress_probe.py.json；receipts/H_runtime/runs/research_egress_probe.py/help/stdout.log；receipts/H_runtime/runs/research_egress_probe.py/help/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:03:01+08:00 → 2026-12-27T17:03:03+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_egress_probe.py --target example=https://example.com/ --only example --timeout 8 --workers 1 --no-proxy-retry --output receipts/H_runtime/work/egress_probe_example/report.json`｜status=exit 0（timed_out=false）
    关键输出/错误：schema=research-egress-probe-v1, anonymous_only=true, credentials_read=false, buckets.reachable=["example"], http_status=200, tls=TLSv1.3, visible_chars=171, fake_ip_dns=true(198.18.0.183)
    回执路径：receipts/H_runtime/research_egress_probe.py.json；receipts/H_runtime/runs/research_egress_probe.py/example_com/stdout.log；receipts/H_runtime/runs/research_egress_probe.py/example_com/stderr.log
  产物回执：receipts/H_runtime/work/egress_probe_example/report.json
- 常见误判：把 reachable=[example] 推广到所有平台；把 fake_ip_dns=true 的 198.18 解析当成目标真实 IP；把 walled_soft/200 薄正文当成成功抓取；把 DNS_FAIL 写成平台封禁。
- 依赖：Python 标准库 urllib/socket/ssl/concurrent/re/json/pathlib + _paths.py、research_egress.py；无第三方包。
- 建议组合：排障第一步：先跑本探针定位出口/平台层，再用 research_fetch_fallback.py / research_fetch_shim.py 选读取阶梯，最后由 research_egress_boundary.py 留取证。

## scripts/runtime/research_extract.py

- 类型：Python 可读性正文抽取 CLI（trafilatura + markdown-this）
- 能做什么：离线优先：--html 文件/'-' stdin 或 URL 输入，输出干净 Markdown/纯文本，支持 --format md|text、--json、--precision/--recall、--health、--timeout；--health 校验 trafilatura 与 readability 模块可用。
- 不能/边界：不执行页面 JS，不读 cookie/凭据；只做正文可读性抽取，表格/评论等结构化数据可能丢失；--precision 默认偏保守，可能输出空正文（实测离线 stdin exit 0 但 chars=0）；URL 抓取是简单 GET，不含代理重试阶梯。
- 正确用法（argparse/入口）：python scripts/runtime/research_extract.py URL | --html FILE_OR_DASH [--format md|text] [--json] [--precision|--recall] [--timeout S]；python ... --health。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:03:03+08:00 → 2026-12-27T17:03:04+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_extract.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_extract.py [-h] [--html HTML] [--format {md,text}] [--json] |                            [--health] [--timeout TIMEOUT] [--precision] |                            [--recall] |                            [url]
    回执路径：receipts/H_runtime/research_extract.py.json；receipts/H_runtime/runs/research_extract.py/help/stdout.log；receipts/H_runtime/runs/research_extract.py/help/stderr.log
  - 方式 OFFLINE_TEST｜时间 2026-12-27T17:03:04+08:00 → 2026-12-27T17:03:05+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_extract.py --health`｜status=exit 0（timed_out=false）
    关键输出/错误：{ "ok": true, "deps": [ { "module": "trafilatura", "ok": true }, { "module": "readability", "ok": true } ], "hint": null }
    回执路径：receipts/H_runtime/research_extract.py.json；receipts/H_runtime/runs/research_extract.py/health/stdout.log；receipts/H_runtime/runs/research_extract.py/health/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:03:05+08:00 → 2026-12-27T17:03:06+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_extract.py --html - --format md --json`｜status=exit 0（timed_out=false）
    关键输出/错误：{"ok": true, "error": null, "title": "", "content": "", "chars": 0}
    回执路径：receipts/H_runtime/research_extract.py.json；receipts/H_runtime/runs/research_extract.py/offline_stdin/stdout.log；receipts/H_runtime/runs/research_extract.py/offline_stdin/stderr.log
- 常见误判：把 exit 0 + chars=0 当成运行成功且页面无正文（实际样本 HTML 含正文，可能是 stdin 读取/抽取条件未命中）；把 --health ok 等同于任意 URL 可抽；把可读性抽取当成完整评论树或数值表格抽取。
- 依赖：vendor/runtime/extract（trafilatura、markdown_this、readability、charset_normalizer）；仅标准库 argparse/json/pathlib/urllib。
- 建议组合：与 research_mdream.py（纯 HTML→Markdown 快转换）、research_markitdown.py（文档格式）互补；作为 research_fetch_shim.py 之后的正文清洗层；需要 JS 时切 research_crawl4ai.py。

## scripts/runtime/research_fetch_fallback.py

- 类型：Python 多阶梯匿名抓取 CLI/库（direct→json_state→jina→wayback→cors→browser）
- 能做什么：按 direct、json_state（__INITIAL_STATE__/__NEXT_DATA__/__NUXT__/JSON-LD）、jina_reader、wayback、cors_proxy、browser_render/cloakbrowser 阶梯逐层尝试，记录每级 attempts；--want text|html、--prefer text|price、--browser auto|on|off、--no-jina/--no-wayback/--no-cors/--no-proxy-retry、--save、--preview。
- 不能/边界：当前 CLI 存在明确缺陷：--no-proxy-retry 分支在 main() 中引用未导入的 os，触发 NameError: name 'os' is not defined（实测 exit 1），因此带该参数的 CLI 路径不可用；阶梯仍为匿名，不读凭据；browser 阶梯耗时较长，外部第三方 reader 可能失败。
- 正确用法（argparse/入口）：python scripts/runtime/research_fetch_fallback.py URL [--want text|html] [--prefer text|price] [--browser auto|on|off] [--timeout S] [--proxy P] [--save OUT] [--preview N]；库调用 from research_fetch_fallback import fetch。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:03:06+08:00 → 2026-12-27T17:03:07+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_fetch_fallback.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_fetch_fallback.py [-h] [--want {text,html}] |                                   [--timeout TIMEOUT] [--no-jina] |                                   [--no-wayback] [--no-cors] |                                   [--browser {auto,on,off}]
    回执路径：receipts/H_runtime/research_fetch_fallback.py.json；receipts/H_runtime/runs/research_fetch_fallback.py/help/stdout.log；receipts/H_runtime/runs/research_fetch_fallback.py/help/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:03:07+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_fetch_fallback.py https://example.com/ --want text --timeout 8 --no-jina --no-wayback --no-cors --browser off --no-proxy-retry --preview 300`｜status=exit 1（timed_out=false）
    关键输出/错误：stderr: NameError: name 'os' is not defined（research_fetch_fallback.py:658, os.environ["DRL_NO_EGRESS_RETRY"]="1"）
    回执路径：receipts/H_runtime/research_fetch_fallback.py.json；receipts/H_runtime/runs/research_fetch_fallback.py/example_com/stdout.log；receipts/H_runtime/runs/research_fetch_fallback.py/example_com/stderr.log
- 常见误判：把 --no-proxy-retry 的 NameError 误判为网络/站点故障；把 help 中的 --want json 当作 argparse 合法选项（实际 choices 仅 text/html）；把 direct 200 薄正文当成功；忽略 attempts 导致静默换路。
- 依赖：_paths.py、research_browser_render.py、research_cloakbrowser.py、research_egress.py、research_egress_probe.py、research_jina_reader.py、research_pdf_text.py；Python 标准库 urllib/ssl/re/tempfile；浏览器档依赖 Playwright/CloakBrowser。
- 建议组合：作为 research_fetch_shim.py 的下游阶梯；修复 os 导入后才能可靠使用 CLI 的 --no-proxy-retry；与 research_platform_search.py 的 fallback.via 口径保持一致。

## scripts/runtime/research_fetch_shim.py

- 类型：Python 透明换路抓取垫片 CLI/库（get_text / fallback_brief）
- 能做什么：保留调用方原始请求（同 UA/Referer/proxy/method/字节上限），仅当该请求被墙指纹/412/HTTP-200 错误信封判定不可读时，把同一 URL 交给 research_fetch_fallback.fetch 阶梯；返回 via/attempts/direct_rejected_at/fallback/egress_used/preview，杜绝静默换路；CLI 支持 --want text|html|json、--api、--accept-wall、--save、--preview、--no-proxy-retry。
- 不能/边界：阶梯能力受 research_fetch_fallback.py 限制（其中 CLI 的 os 未导入缺陷会影响同参数路径）；只做匿名请求，不读 cookie/凭据；若 accept-wall 放宽，可能把墙页当正常文本返回；调用方需把 fallback.via 写入自身回执。
- 正确用法（argparse/入口）：python scripts/runtime/research_fetch_shim.py URL [--want text|html|json] [--api] [--accept-wall W] [--timeout S] [--proxy P] [--no-proxy-retry] [--preview N] [--save OUT]；库调用 get_text(url, ...)。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:03:07+08:00 → 2026-12-27T17:03:08+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_fetch_shim.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_fetch_shim.py [-h] [--want {text,html,json}] [--api] |                               [--accept-wall ACCEPT_WALL] [--timeout TIMEOUT] |                               [--proxy PROXY] [--no-proxy-retry] |                               [--preview PREVIEW] [--save SAVE]
    回执路径：receipts/H_runtime/research_fetch_shim.py.json；receipts/H_runtime/runs/research_fetch_shim.py/help/stdout.log；receipts/H_runtime/runs/research_fetch_shim.py/help/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:03:08+08:00 → 2026-12-27T17:03:10+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_fetch_shim.py https://example.com/ --want text --timeout 8 --no-proxy-retry --preview 300`｜status=exit 0（timed_out=false）
    关键输出/错误：{"ok": true, "via": "direct", "status": 200, "chars": 171, "walls": [], "attempts": ["direct"], "fallback": null, "elapsed_ms": 531}
    回执路径：receipts/H_runtime/research_fetch_shim.py.json；receipts/H_runtime/runs/research_fetch_shim.py/example_com/stdout.log；receipts/H_runtime/runs/research_fetch_shim.py/example_com/stderr.log
- 常见误判：把 via=direct 解读为站点无反爬（只是本次请求可读）；把 attempts=['direct'] 与 fallback=null 当成阶梯已执行；忽略 direct_rejected_at 与 walls 字段；把垫片当成绕过登录态的工具。
- 依赖：_paths.py、research_egress.py、research_egress_probe.py、research_fetch_fallback.py；Python 标准库 urllib/json/pathlib/time。
- 建议组合：被 research_platform_search.py、research_public_reader.py 等适配器复用；与 research_fetch_fallback.py 是上下游关系；与 research_egress_probe.py 配合解释不可读原因。

## scripts/runtime/research_jina_reader.py

- 类型：Python 共享库模块（无 CLI；Jina Reader 公共镜像传输）
- 能做什么：提供 PRIMARY_READER=https://r.jinaai.cn/、FALLBACK_READERS=['https://r.jina.ai/']、build_opener(proxy)、transport_error_class(err)、fetch_reader(url, ...)；中国镜像优先，仅传输层失败切备用端点，不重试同一端点，并在回执记录端点与错误类别。
- 不能/边界：无命令行入口；仅匿名 GET，不发送凭据/cookie/token/浏览器态；HTTPError（如 429）不属于 transport_error_class（实测 http_error_failover=null），即平台 HTTP 错误不切备用；不解决付费 Reader 配额。
- 正确用法（argparse/入口）：模块导入：from research_jina_reader import fetch_reader, build_opener, transport_error_class；被 research_fetch_fallback.py / research_public_reader.py 调用。
- 当前实测：
  - 方式 COMPILE/IMPORT/OFFLINE_TEST｜时间 2026-12-27T17:03:10+08:00（Asia/Shanghai）｜命令 `python -X utf8 receipts/H_runtime/checks/check_jina_reader.py`｜status=exit 0（timed_out=false）
    关键输出/错误：{"py_compile": "ok", "import": "ok", "primary": "https://r.jinaai.cn/", "fallback": ["https://r.jina.ai/"], "http_error_failover": null, "timeout_failover_class": "TimeoutError", "dns_failover_class": "OSError", "opener_without_proxy": "OpenerDirector", "opener_with_proxy": "OpenerDirector"}
    回执路径：receipts/H_runtime/research_jina_reader.py.json；receipts/H_runtime/runs/research_jina_reader.py/helper_compile_import/stdout.log；receipts/H_runtime/runs/research_jina_reader.py/helper_compile_import/stderr.log
  - 补充证据：receipts/H_runtime/checks/check_jina_reader.py；receipts/H_runtime/pyc/research_jina_reader.pyc（py_compile/import 与离线断言同一回执内）
- 常见误判：把 --help 当入口；把 429 当成会自动切备用镜像（实测不会）；把 DNS/超时错误类直接等同于 HTTP 状态；忽略代理 opener 的影响。
- 依赖：Python 标准库 urllib/socket/ssl/pathlib + _paths.py；无第三方包。
- 建议组合：与 research_public_reader.py（完整读取回执）、research_fetch_fallback.py（jina_reader 阶梯）配套；国内 DNS 污染场景下优先保留 r.jinaai.cn。

## scripts/runtime/research_lightpanda.py

- 类型：Python Lightpanda（Zig 轻量无头浏览器）WSL2 桥接 CLI
- 能做什么：通过 WSL2 运行 vendor/browser/lightpanda/lightpanda-linux-x86_64，把 CDP/HTTP 端口自动转发到 localhost，以远低于 Chromium 的成本渲染公开页并输出 Markdown；--health 检查 WSL 与二进制，--install-hints 打印一次性 WSL 安装命令，支持 --json/--timeout/--wait-ms。
- 不能/边界：依赖本机已安装 WSL2 发行版（实测 docker-desktop、Debian）；不读 cookie/token/profile，不登录；不同发行版/网络下 --timeout 5 可能因启动开销偏紧（实测总耗时 10.4 s 仍成功）；不绕过复杂验证码。
- 正确用法（argparse/入口）：python scripts/runtime/research_lightpanda.py URL [--json] [--timeout S] [--wait-ms MS]；python ... --health | --install-hints。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:03:10+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_lightpanda.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_lightpanda.py [-h] [--health] [--install-hints] [--json] |                               [--timeout TIMEOUT] [--wait-ms WAIT_MS] |                               [url] | Lightpanda bridge: run the vendored Linux binary inside WSL2 and fetch pages
    回执路径：receipts/H_runtime/research_lightpanda.py.json；receipts/H_runtime/runs/research_lightpanda.py/help/stdout.log；receipts/H_runtime/runs/research_lightpanda.py/help/stderr.log
  - 方式 OFFLINE_TEST｜时间 2026-12-27T17:03:10+08:00 → 2026-12-27T17:03:11+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_lightpanda.py --health --json`｜status=exit 0（timed_out=false）
    关键输出/错误：{ "ok": true, "wsl": true, "distros": [ "docker-desktop", "Debian" ], "binary": "C:\\Users\\hghas\\.codex\\skills\\deep-research-loop\\vendor\\browser\\lightpanda\\lightpanda-linux-x86_64", "hint": null }
    回执路径：receipts/H_runtime/research_lightpanda.py.json；receipts/H_runtime/runs/research_lightpanda.py/health_json/stdout.log；receipts/H_runtime/runs/research_lightpanda.py/health_json/stderr.log
  - 方式 OFFLINE_TEST｜时间 2026-12-27T17:03:11+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_lightpanda.py --install-hints`｜status=exit 0（timed_out=false）
    关键输出/错误：WSL 安装（一次性）：管理员 PowerShell ->  wsl --install  （重启） | 发行版建议：wsl --install -d Debian | 之后本脚本自动用 vendor 内二进制，无需在 WSL 内装任何东西。
    回执路径：receipts/H_runtime/research_lightpanda.py.json；receipts/H_runtime/runs/research_lightpanda.py/install_hints/stdout.log；receipts/H_runtime/runs/research_lightpanda.py/install_hints/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:03:11+08:00 → 2026-12-27T17:03:22+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_lightpanda.py https://example.com/ --json --timeout 5`｜status=exit 0（timed_out=false）
    关键输出/错误：ok=true, chars=957, content=example.com 多语言正文；总耗时 10410ms（--timeout 5）
    回执路径：receipts/H_runtime/research_lightpanda.py.json；receipts/H_runtime/runs/research_lightpanda.py/example_com_attempt/stdout.log；receipts/H_runtime/runs/research_lightpanda.py/example_com_attempt/stderr.log
- 常见误判：把 --health ok 当成 WSL 内已安装 Lightpanda（实际只用 vendor Linux ELF）；把 --install-hints 当作已执行安装；把无 JS/cookie 当成登录态抓取；把多语种 example.com 文本误当作目标页正文。
- 依赖：WSL2（wsl.exe distro 列表）、vendor/browser/lightpanda/lightpanda-linux-x86_64；Python 标准库 argparse/json/subprocess/os/pathlib。
- 建议组合：作为 research_browser_render.py / research_crawl4ai.py 的轻量渲染替代；适合仅需轻量 JS 执行的公开页；与 research_fetch_fallback.py 的浏览器阶梯按成本择优。

## scripts/runtime/research_logged_browser.py

- 类型：Python 用户授权持久化浏览器读取 CLI（非匿名档）
- 能做什么：在本地已有持久化浏览器 profile 中打开用户授权页面，支持 --profile-dir、--proxy、--wait-ms、--click（可重复）、--click-wait-ms、--scroll-steps/--scroll-ms、--headed；仅驱动 profile 并保存可见文本与 SHA-256 回执，不读取/打印/持久化 cookie 值、token 或凭据。
- 不能/边界：前提为用户已明确授权使用 cookie/登录态；当前回执仅 --help，未执行任何登录/授权页面抓取；不承诺隐藏/删除回复完整；输出不是匿名证据，不得计入匿名覆盖；需要本地持久化浏览器 profile 与相应驱动脚本 research_xhs_browser.py。
- 正确用法（argparse/入口）：python scripts/runtime/research_logged_browser.py --url URL --output-dir DIR [--profile-dir DIR] [--proxy P] [--wait-ms MS] [--click CSS] [--scroll-steps N] [--scroll-ms MS] [--timeout S] [--headed]。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:03:22+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_logged_browser.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_logged_browser.py [-h] --url URL --output-dir OUTPUT_DIR |                                   [--proxy PROXY] [--profile-dir PROFILE_DIR] |                                   [--wait-ms WAIT_MS] [--click CLICK] |                                   [--click-wait-ms CLICK_WAIT_MS]
    回执路径：receipts/H_runtime/research_logged_browser.py.json；receipts/H_runtime/runs/research_logged_browser.py/help/stdout.log；receipts/H_runtime/runs/research_logged_browser.py/help/stderr.log
- 常见误判：把 --help 成功当成已授权/可抓；把‘不读取 cookie 值’误解为不使用登录态；把授权会话结果混入匿名覆盖统计；以为 --click 可绕过验证码。
- 依赖：_paths.py、research_xhs_browser.py、本地持久化浏览器 profile 与浏览器驱动；Python 标准库 argparse/datetime/hashlib/json/os/pathlib/subprocess。
- 建议组合：与 access/research_authorized_browser.py（G 组）同属授权会话层；仅在匿名阶梯（research_fetch_shim.py/research_public_browser.py）明确失败且用户授权时启用，回执须标注 access_mode。

## scripts/runtime/research_markitdown.py

- 类型：Python Microsoft MarkItDown 文档转 Markdown CLI（隔离子进程）
- 能做什么：把本地 PDF/DOCX/PPTX/XLSX/HTML/CSV/JSON/TXT/XML 或单个 URL 转为 Markdown，写 schema=research-markitdown-v1 结果并可选 --output-dir 保存 document.markitdown.md；--health 校验 vendored markitdown 0.1.10。
- 不能/边界：不是 JS 浏览器，不执行页面 JS、不做反爬绕过；URL 转换走 MarkItDown 自身 fetcher，复杂站点可能失败；隔离子进程运行，转换耗时与文件大小相关（离线小 txt 实测 13.4 s）；不支持登录态。
- 正确用法（argparse/入口）：python scripts/runtime/research_markitdown.py --file PATH | --url URL | target_pos [--output-dir DIR] [--json]；python ... --health。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:03:22+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_markitdown.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_markitdown.py [-h] [--file FILE] [--url URL] [--health] |                               [--json] [--output-dir OUTPUT_DIR] |                               [target_pos] | MarkItDown adapter - convert local documents or one URL to Markdown via Microsoft MarkItDown.
    回执路径：receipts/H_runtime/research_markitdown.py.json；receipts/H_runtime/runs/research_markitdown.py/help/stdout.log；receipts/H_runtime/runs/research_markitdown.py/help/stderr.log
  - 方式 OFFLINE_TEST｜时间 2026-12-27T17:03:22+08:00 → 2026-12-27T17:03:23+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_markitdown.py --health`｜status=exit 0（timed_out=false）
    关键输出/错误：{ "ok": true, "runtime": "C:\\Users\\hghas\\.codex\\skills\\deep-research-loop\\vendor\\runtime\\markitdown\\Lib\\site-packages", "markitdown_version": "0.1.10" }
    回执路径：receipts/H_runtime/research_markitdown.py.json；receipts/H_runtime/runs/research_markitdown.py/health/stdout.log；receipts/H_runtime/runs/research_markitdown.py/health/stderr.log
  - 方式 OFFLINE_TEST｜时间 2026-12-27T17:03:23+08:00 → 2026-12-27T17:03:37+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_markitdown.py --file receipts/H_runtime/fixtures/sample.txt --output-dir receipts/H_runtime/work/markitdown_sample --json`｜status=exit 0（timed_out=false）
    关键输出/错误：schema=research-markitdown-v1, status=ok, markitdown_version=0.1.10, text_chars=70, rows_returned=1, stop_reason=OK
    回执路径：receipts/H_runtime/research_markitdown.py.json；receipts/H_runtime/runs/research_markitdown.py/offline_txt/stdout.log；receipts/H_runtime/runs/research_markitdown.py/offline_txt/stderr.log
  产物回执：receipts/H_runtime/work/markitdown_sample/document.markitdown.md; receipts/H_runtime/work/markitdown_sample/markitdown-result.json
- 常见误判：把 --health ok 当成任意 URL 可读；把 MarkItDown 当浏览器渲染器；把转换耗时 13 s 解读为网络请求失败（离线文件也会慢）；把 text_chars=70 当作全文完整度证明。
- 依赖：vendor/runtime/markitdown/Lib/site-packages（markitdown 0.1.10）、PYTHONPATH 子进程环境；标准库 argparse/subprocess/tempfile/json/datetime。
- 建议组合：与 research_pdf_text.py（CID PDF 专用）、research_extract.py（网页正文）、research_mdream.py（HTML 快转）按输入类型分工；本地文档分析首选本脚本。

## scripts/runtime/research_mdream.py

- 类型：Python mdream（Rust 核心）HTML→Markdown 高速转换 CLI
- 能做什么：经随包 Node 与原生绑定调用 mdream，支持 URL 抓取或 --html 本地文件/'-' stdin，输出 --preset minimal|default、--format md|text 与 --json；主打 LLM token 效率与零系统 Node 依赖。
- 不能/边界：离线 HTML 转换在当前回执中 30 s 超时（timeout，stdout/stderr 均空），表明该路径在本机不可用或原生绑定启动/执行卡住；不执行 JS、不读登录态；URL 路径是普通 GET，缺代理重试阶梯；输出有 --json 但离线失败未产出信封。
- 正确用法（argparse/入口）：python scripts/runtime/research_mdream.py URL | --html FILE_OR_DASH [--preset minimal|default] [--format md|text] [--json] [--timeout S]。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:03:37+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_mdream.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_mdream.py [-h] [--html HTML] [--json] |                           [--preset {minimal,default}] [--format {md,text}] |                           [--timeout TIMEOUT] |                           [url]
    回执路径：receipts/H_runtime/research_mdream.py.json；receipts/H_runtime/runs/research_mdream.py/help/stdout.log；receipts/H_runtime/runs/research_mdream.py/help/stderr.log
  - 方式 OFFLINE_TEST｜时间 2026-12-27T17:03:37+08:00 → 2026-12-27T17:04:08+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_mdream.py --html receipts/H_runtime/fixtures/sample.html --json --preset default --format text`｜status=timeout（timed_out=true）
    关键输出/错误：stdout/stderr 均为空；进程 30 s 超时被终止（timeout=true，duration_ms=31154）
    回执路径：receipts/H_runtime/research_mdream.py.json；receipts/H_runtime/runs/research_mdream.py/offline_html/stdout.log；receipts/H_runtime/runs/research_mdream.py/offline_html/stderr.log
- 常见误判：把 --help ok 当成 mdream 原生绑定可用；把 timeout 归因为样本 HTML 内容问题或站点封锁（实际 --html 离线路径也卡住）；把 preset 当反爬强度；把零系统 Node 依赖误解为无需 Node（用的是 vendor 内 Node）。
- 依赖：vendor/node/mdream（随包 Node + Rust 原生绑定）；Python 标准库 argparse/json/subprocess/urllib/pathlib。
- 建议组合：在确认 --html 离线路径可用前，应优先 research_extract.py 或 research_markitdown.py；若需要极快 HTML→Markdown，可先在隔离环境排查 MDREAM 绑定再接入 research_fetch_shim.py 之后。

## scripts/runtime/research_media_full_read.py

- 类型：Python 全量媒体取证 CLI（yt-dlp + ffprobe/ffmpeg + OCR + 视觉复核清单）
- 能做什么：按显式大小/时长上限下载公开视频或用 --local-file 重读已保留字节，抽取流元数据、代表帧、联系表、音频与字幕，输出 schema=research-media-full-read-v1 的 visual_review 路径清单与 complete=false；配合随包 Tesseract 5.5.3 做 OCR（eng+chi_sim，psm 6）作为补充。
- 不能/边界：结果保持 complete=false：帧/音频语义必须由研究代理调用 view_image/听译完成，OCR 不可当结论；匿名、无登录/cookie/token/验证码绕过；--asr-seconds 0 不做音频转写；示例 probe.png 仅 68 字节故 OCR 文本为空。
- 正确用法（argparse/入口）：python scripts/runtime/research_media_full_read.py --url URL --output-dir DIR [--local-file PATH] [--proxy P] [--max-filesize-mb N] [--max-duration-seconds N] [--frame-count N] [--asr-seconds N] [--ocr-languages LANG] [--ocr-timeout S] [--timeout S]。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:04:08+08:00 → 2026-12-27T17:04:09+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_media_full_read.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_media_full_read.py [-h] --url URL --output-dir OUTPUT_DIR |                                    [--proxy PROXY] |                                    [--max-filesize-mb MAX_FILESIZE_MB] |                                    [--max-duration-seconds MAX_DURATION_SECONDS]
    回执路径：receipts/H_runtime/research_media_full_read.py.json；receipts/H_runtime/runs/research_media_full_read.py/help/stdout.log；receipts/H_runtime/runs/research_media_full_read.py/help/stderr.log
  - 方式 OFFLINE_TEST｜时间 2026-12-27T17:04:09+08:00 → 2026-12-27T17:04:15+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_media_full_read.py --url https://example.invalid/probe.png --local-file receipts/H_runtime/fixtures/probe.png --output-dir receipts/H_runtime/work/media_image_sample --frame-count 1 --asr-seconds 0 --ocr-timeout 5 --timeout 10`｜status=exit 0（timed_out=false）
    关键输出/错误：schema=research-media-full-read-v1, ok=true, media_type=image, bytes=68, ocr_status=ok, visual_review_images=1, complete=false（work/.../ocr-image.txt 为 0 字节）
    回执路径：receipts/H_runtime/research_media_full_read.py.json；receipts/H_runtime/runs/research_media_full_read.py/local_png/stdout.log；receipts/H_runtime/runs/research_media_full_read.py/local_png/stderr.log
  产物回执：receipts/H_runtime/work/media_image_sample/media-full-read-result.json; receipts/H_runtime/work/media_image_sample/image-view.png; receipts/H_runtime/work/media_image_sample/ocr-image.txt
- 常见误判：把 ocr_status=ok 当成图片内容已理解（实际文本 0 字节且 complete=false）；把 ok=true 当成媒体语义审核完成；把 --local-file 允许覆盖 URL 下载误解为会发起外部请求；把示例图空 OCR 当成 OCR 引擎故障。
- 依赖：_paths.py、research_agent_reach_setup.py、research_video_ytdlp.py、随包 yt-dlp/ffmpeg/ffprobe/Tesseract 5.5.3；Python 标准库 argparse/subprocess/hashlib/json/math/re。
- 建议组合：与 research_video_ytdlp.py（媒体获取与元数据）串联；输出 visual_review 路径交给多模态模型复核；与 research_boundary_refresh_1197.py 的 TikTok yt-dlp 元数据读取对照。

## scripts/runtime/research_pdf_layout.py

- 类型：Python PDF 版面重建 CLI（Tm/TD 坐标行重组，仅行式 PDF）
- 能做什么：基于 research_pdf_text.py 的 CMap 解析，用 Tm/TD 文本矩阵按同 y 聚行、x 间距切分，试图把坐标排版的 PDF 还原为可读行；支持 --input URL/路径与 --json。
- 不能/边界：明确不适用于密集财务表格（help 记载 cninfo 2026-11-13 Q3 报告实测列混排、输出不可用）；当前 CID 夹具无文本运行，返回 ok=false, error=no_text_runs, cmap_entries=4（exit 1）；仅标准库，不渲染图片型 PDF。
- 正确用法（argparse/入口）：python scripts/runtime/research_pdf_layout.py --input PDF_URL_OR_PATH [--json]；输出 JSON 含 ok/source/error/cmap_entries。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:04:15+08:00 → 2026-12-27T17:04:16+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_pdf_layout.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_pdf_layout.py [-h] --input INPUT [--json] | Rebuild PDF text layout from Tm/TD positions -- for **line-oriented** PDFs only. | The flat extraction (research_pdf_text) turns a financial table into |     营业收入2198293528.16061805022.4
    回执路径：receipts/H_runtime/research_pdf_layout.py.json；receipts/H_runtime/runs/research_pdf_layout.py/help/stdout.log；receipts/H_runtime/runs/research_pdf_layout.py/help/stderr.log
  - 方式 OFFLINE_TEST｜时间 2026-12-27T17:04:16+08:00 → 2026-12-27T17:04:17+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_pdf_layout.py --input receipts/H_runtime/fixtures/sample-cid.pdf --json`｜status=exit 1（timed_out=false）
    关键输出/错误：{"ok": false, "source": ".../sample-cid.pdf", "error": "no_text_runs", "cmap_entries": 4}
    回执路径：receipts/H_runtime/research_pdf_layout.py.json；receipts/H_runtime/runs/research_pdf_layout.py/cid_fixture/stdout.log；receipts/H_runtime/runs/research_pdf_layout.py/cid_fixture/stderr.log
- 常见误判：把 no_text_runs 当成脚本损坏或 PDF 损坏（夹具仅有 CMap 而无文本操作符）；把行式重建结果用于密集财务表格并直接引用短百分比；把 exit 1 当成所有 PDF 都不可读。
- 依赖：Python 标准库 argparse/re/zlib/urllib + _paths.py、research_pdf_text.py；无第三方 PDF 库。
- 建议组合：先跑 research_pdf_text.py 判断有无 text_operators；行式报告用本脚本，密集表格坚持扁平抽取并对齐长数字、避免引用贴列短百分比；图像型 PDF 转 research_media_full_read.py OCR。

## scripts/runtime/research_pdf_text.py

- 类型：Python CID/Identity-H PDF 文本抽取 CLI（纯标准库）
- 能做什么：针对巨潮/财经与政策 PDF 的 /Encoding /Identity-H + /ToUnicode CMap + 十六进制 <0401>Tj 文本，用标准库解析 CMap 并映射 CID→UTF-16BE，输出 {ok,source,pages,chars,text,fonts,cmap_entries,extractor}；支持本地路径或 URL、--max-bytes、--json。
- 不能/边界：只处理文本型 CID PDF；当前 sample-cid.pdf 夹具 text_operators=0、pages=0、chars=0（exit 1，ok=false），证明仅有 CMap 不足以产出正文；不处理扫描图片/加密 PDF；不做列版式重建。
- 正确用法（argparse/入口）：python scripts/runtime/research_pdf_text.py --input PDF_URL_OR_PATH [--max-bytes N] [--json]。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:04:17+08:00 → 2026-12-27T17:04:18+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_pdf_text.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_pdf_text.py [-h] --input INPUT [--max-bytes MAX_BYTES] |                             [--json] | Extract text from CID-font PDFs using only the standard library. | Why this exists: financial reports and policy PDFs from cninfo / 巨潮 set
    回执路径：receipts/H_runtime/research_pdf_text.py.json；receipts/H_runtime/runs/research_pdf_text.py/help/stdout.log；receipts/H_runtime/runs/research_pdf_text.py/help/stderr.log
  - 方式 OFFLINE_TEST｜时间 2026-12-27T17:04:18+08:00 → 2026-12-27T17:04:19+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_pdf_text.py --input receipts/H_runtime/fixtures/sample-cid.pdf --json`｜status=exit 1（timed_out=false）
    关键输出/错误：{"ok": false, "pages": 0, "chars": 0, "text": "", "fonts": ["AuditCID"], "cmap_entries": 4, "cmap_objects": [6], "text_operators": 0, "extractor": "stdlib-identity-h", "bytes": 793}
    回执路径：receipts/H_runtime/research_pdf_text.py.json；receipts/H_runtime/runs/research_pdf_text.py/cid_fixture/stdout.log；receipts/H_runtime/runs/research_pdf_text.py/cid_fixture/stderr.log
- 常见误判：把 cmap_entries=4 误认为已成功抽取文本（实际 0 text_operators）；用 naive (literal) Tj 正则判 PDF 不可读；把 pypdf 空串结论当工具生态限制；把 exit 1 泛化为所有 PDF 失败。
- 依赖：Python 标准库 argparse/re/zlib/ssl/urllib/pathlib + _paths.py；无 pypdf 等第三方库。
- 建议组合：与 research_pdf_layout.py 配套（本脚本是扁平基线）；被 research_fetch_fallback.py 引用供 PDF 文本兜底；与 research_markitdown.py 对照抽取质量。

## scripts/runtime/research_platform_search.py

- 类型：Python 社区平台公开搜索 CLI（29 平台，匿名 + 换路阶梯）
- 能做什么：对 29 个社区/电商/地图平台按 --platform/--query 做匿名公开搜索，区分 native_results/fallback/no_result/login 边界；保持各平台原客户端为首跳，仅在墙/5xx/传输错误时把同 URL 交给 research_fetch_shim.get_text，回执记录 route/fallback_via/failure_layer；支持 --proxy/--timeout/--output-dir。
- 不能/边界：不使用凭据、cookie、浏览器 profile，不写入平台；搜索结果受公开索引排名偏置，非全量扫描；不同平台路由脆弱，fallback 可能给出非原生结果；当前仅 bilibili 一条实测通过，其余平台不能据此推断可用。
- 正确用法（argparse/入口）：python scripts/runtime/research_platform_search.py --platform bilibili --query '关键词' --output-dir DIR [--proxy P] [--timeout S]；输出 platform-search-result.json。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:04:19+08:00 → 2026-12-27T17:04:20+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_platform_search.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_platform_search.py [-h] |                                    --platform {douyin,xiaohongshu,tieba,bilibili,weibo,x,youtube,tiktok,tumblr,instagram,facebook,reddit,wechat_official,wechat_channels,kuaishou,bilibili_dynamic,bilibili_article,bilibili_danmaku,zhihu,douban_group,qq_channel
    回执路径：receipts/H_runtime/research_platform_search.py.json；receipts/H_runtime/runs/research_platform_search.py/help/stdout.log；receipts/H_runtime/runs/research_platform_search.py/help/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:04:20+08:00 → 2026-12-27T17:04:23+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_platform_search.py --platform bilibili --query 人工智能 --output-dir receipts/H_runtime/work/platform_search_bili --timeout 8`｜status=exit 0（timed_out=false）
    关键输出/错误：schema=research-platform-search-v1, platform=bilibili, status=native_results, items=20, route=bilibili-web-search-api, fallback_via=null, failure_layer=null
    回执路径：receipts/H_runtime/research_platform_search.py.json；receipts/H_runtime/runs/research_platform_search.py/bilibili_probe/stdout.log；receipts/H_runtime/runs/research_platform_search.py/bilibili_probe/stderr.log
  产物回执：receipts/H_runtime/work/platform_search_bili/platform-search-result.json
- 常见误判：把 bilibili 的 native_results/20 条推广到全部 29 平台；把 fallback_via 非空当成原生搜索结果；把 no_result/login 边界当本机网络故障；忽略 sample_bias 与 out_of_scope_count。
- 依赖：_paths.py、_safe_extract.py、research_community.py、research_fetch_shim.py、research_public_index.py、research_search_backends.py、curl_cffi/requests（vendored）、urllib；标准库 argparse/hashlib/json/tempfile/zipfile。
- 建议组合：与 research_public_index.py（Exa 站点索引）、research_search_backends.py（通用网页搜索）、research_public_browser.py（公开页渲染）构成发现层；先 research_egress_probe.py 排除出口问题。

## scripts/runtime/research_public_browser.py

- 类型：Python 公开社媒页面浏览器桥接 CLI（平台主机白名单守卫）
- 能做什么：用外部 Node 浏览器脚本（可通过 --browser-script 或 RESEARCH_PUBLIC_BROWSER_SCRIPT 指定）读取 8 个公开社媒平台页面，支持 --platform、--url、--output-dir、--wait-ms、--scrolls、--text-limit、--timeout、--node、--reuse-existing、--proxy；强制校验 URL 主机与所选平台匹配，输出 schema=research-public-browser-v1。
- 不能/边界：主机不匹配时立即 exit 2（url_host_does_not_match_platform, automatic_retries=false），不做自动重试；仅 8 个平台；需要 Agent Reach 浏览器脚本/Node 运行时，且公开页无登录态；文本可能被 --text-limit 截断。
- 正确用法（argparse/入口）：python scripts/runtime/research_public_browser.py --platform {douyin,facebook,instagram,tieba,tiktok,tumblr,weibo,xiaohongshu} --url PLATFORM_URL --output-dir DIR [--wait-ms MS] [--scrolls N] [--text-limit N] [--timeout MS] [--node PATH] [--browser-script PATH] [--reuse-existing] [--proxy P]。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:04:23+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_public_browser.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_public_browser.py [-h] |                                   --platform {douyin,facebook,instagram,tieba,tiktok,tumblr,weibo,xiaohongshu} |                                   --url URL --output-dir OUTPUT_DIR |                                   [--wait-ms WAIT_MS] [--scrolls SCROLLS]
    回执路径：receipts/H_runtime/research_public_browser.py.json；receipts/H_runtime/runs/research_public_browser.py/help/stdout.log；receipts/H_runtime/runs/research_public_browser.py/help/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:04:23+08:00 → 2026-12-27T17:04:24+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_public_browser.py --platform weibo --url https://example.com/ --output-dir receipts/H_runtime/work/public_browser_guard --wait-ms 0 --timeout 5000`｜status=exit 2（timed_out=false）
    关键输出/错误：{"schema": "research-public-browser-v1", "status": "failed", "error": "url_host_does_not_match_platform", "automatic_retries": false}
    回执路径：receipts/H_runtime/research_public_browser.py.json；receipts/H_runtime/runs/research_public_browser.py/host_guard/stdout.log；receipts/H_runtime/runs/research_public_browser.py/host_guard/stderr.log
- 常见误判：把 example.com 触发的 host_guard exit 2 误判为浏览器或平台封锁；把 --timeout 5000 当作秒（源码/调用按毫秒口径）；以为 --reuse-existing 会导入登录态；把 text-limit 截断当页面无内容。
- 依赖：_paths.py、research_agent_reach_setup.py、Node 与 RESEARCH_PUBLIC_BROWSER_SCRIPT/--browser-script 指向的公开浏览器脚本；标准库 argparse/hashlib/shutil/subprocess/urllib。
- 建议组合：与 research_platform_search.py 的搜索结果 URL 串联（需同平台主机）；需要登录态时改用 access/research_authorized_browser.py 或 research_logged_browser.py，但需标注授权模式。

## scripts/runtime/research_public_egress_route.py

- 类型：Python 公开 URL 直连/代理路由探测 CLI（匿名哈希回执）
- 能做什么：对公开 URL 分别尝试直连与调用方提供的匿名本地代理，比较 status/bytes/latency bucket/SHA-256 并选 selected_route；只持久化状态、字节数、延迟桶与哈希，代理端点本身仅存哈希不写明文；输出 schema=research-public-egress-route-v1。
- 不能/边界：不读 cookie/token/浏览器 profile，不解验证码、不轮换身份；未传 --proxy 则 proxy_status=null、selected_route=direct（实测）；选出的路由是出口配置建议，需由平台适配器自己应用；不证明页面内容可读。
- 正确用法（argparse/入口）：python scripts/runtime/research_public_egress_route.py --url URL --output-dir DIR [--proxy http(s)://host:port] [--timeout S]；输出 egress-route.json。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:04:24+08:00 → 2026-12-27T17:04:25+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_public_egress_route.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_public_egress_route.py [-h] --url URL [--proxy PROXY] |                                        [--timeout TIMEOUT] |                                        --output-dir OUTPUT_DIR | Probe direct and optional local anonymous proxy routes for public URLs. The
    回执路径：receipts/H_runtime/research_public_egress_route.py.json；receipts/H_runtime/runs/research_public_egress_route.py/help/stdout.log；receipts/H_runtime/runs/research_public_egress_route.py/help/stderr.log
  - 方式 LIVE｜时间 2026-12-27T17:04:25+08:00 → 2026-12-27T17:04:26+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_public_egress_route.py --url https://example.com/ --output-dir receipts/H_runtime/work/public_egress_example --timeout 8`｜status=exit 0（timed_out=false）
    关键输出/错误：{"schema": "research-public-egress-route-v1", "url": "https://example.com/", "direct_status": 200, "proxy_status": null, "selected_route": "direct"}
    回执路径：receipts/H_runtime/research_public_egress_route.py.json；receipts/H_runtime/runs/research_public_egress_route.py/example_com/stdout.log；receipts/H_runtime/runs/research_public_egress_route.py/example_com/stderr.log
  产物回执：receipts/H_runtime/work/public_egress_example/egress-route.json
- 常见误判：把 selected_route=direct 解读为代理不可用；把 direct_status=200 当成页面正文可读；把代理端点哈希当成可复原代理地址；把本工具当成抓取器或绕过器。
- 依赖：_paths.py + Python 标准库 argparse/urllib/hashlib/datetime/json/pathlib/time；无第三方依赖。
- 建议组合：与 research_egress.py --detect / research_egress_probe.py 做出口判别，再把选定 --proxy 传给 research_platform_search.py / research_public_browser.py / research_public_fetch_batch.py。

## scripts/runtime/research_public_fetch_batch.py

- 类型：Python 公开 URL 批量抓取 CLI（纯标准库、哈希回执）
- 能做什么：读取 JSON 配置数组 [{name,url,headers?}]，逐条匿名 GET 并把正文、文本、index.json（fetched_at/status/final_url/content_type/bytes/sha256/text_chars）写入 --outdir；支持 --proxy/--timeout；实测 count=1, ok=1。
- 不能/边界：无 cookie/登录态、无重试阶梯、无 JS 渲染、无验证码绕过；不做并发控制；HTTP 状态非 200 或内容为零仍取决于配置与写入逻辑，需检查 index.json 而非只看进程退出码；headers 由配置显式提供。
- 正确用法（argparse/入口）：python scripts/runtime/research_public_fetch_batch.py --config CONFIG.json --outdir DIR [--proxy P] [--timeout S]；CONFIG 为 [{"name":"example","url":"https://example.com/"}]。
- 当前实测：
  - 方式 CLI_HELP｜时间 2026-12-27T17:04:26+08:00 → 2026-12-27T17:04:27+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_public_fetch_batch.py --help`｜status=exit 0（timed_out=false）
    关键输出/错误：usage: research_public_fetch_batch.py [-h] --config CONFIG --outdir OUTDIR |                                       [--proxy PROXY] [--timeout TIMEOUT] | Batch fetch public URLs into hashed receipts (stdlib only; no cookies/login). | options:
    回执路径：receipts/H_runtime/research_public_fetch_batch.py.json；receipts/H_runtime/runs/research_public_fetch_batch.py/help/stdout.log；receipts/H_runtime/runs/research_public_fetch_batch.py/help/stderr.log
  - 方式 OFFLINE_TEST｜时间 2026-12-27T17:04:27+08:00 → 2026-12-27T17:04:28+08:00（Asia/Shanghai）｜命令 `python -X utf8 scripts/runtime/research_public_fetch_batch.py --config receipts/H_runtime/fixtures/probe-config.json --outdir receipts/H_runtime/work/public_batch_example --timeout 8`｜status=exit 0（timed_out=false）
    关键输出/错误：{"count": 1, "ok": 1}；work/public_batch_example/index.json status=200, bytes=577, text_chars=171
    回执路径：receipts/H_runtime/research_public_fetch_batch.py.json；receipts/H_runtime/runs/research_public_fetch_batch.py/example_com/stdout.log；receipts/H_runtime/runs/research_public_fetch_batch.py/example_com/stderr.log
  产物回执：receipts/H_runtime/work/public_batch_example/index.json; receipts/H_runtime/work/public_batch_example/example.html; receipts/H_runtime/work/public_batch_example/example.txt
- 常见误判：把 count=1, ok=1 当成批内所有条目正文完整；把 index.json 的 sha256 当内容语义校验；以为自动继承 research_egress.py 的代理重试或 research_fetch_shim.py 的换路；把 headers 当成 cookie 注入点。
- 依赖：_paths.py + Python 标准库 argparse/urllib/hashlib/html/json/pathlib/re/datetime；无第三方依赖。
- 建议组合：适合批量取公开静态页面后交给 research_extract.py / research_markitdown.py / research_pdf_text.py；遇到墙时单条切 research_fetch_shim.py。

## scripts/runtime/research_public_index.py

- 类型：Python 共享库模块（无 argparse CLI；匿名 Agent Reach Exa 站点索引）
- 能做什么：interpreter_path() 定位 agent-reach runtime Python 或 uv tool 解释器；search_provider(query,timeout,proxy) 调 WebChannel()._exa_search；search_index(domain,allowed_domains,query,timeout,proxy=None) 以子进程方式执行自身 __main__ 索引 worker，按 allowed_domains 过滤 URL，返回 public_index_results/no_results/blocked 与 sample_bias；不记录 CLI 健康状态。
- 不能/边界：无 argparse 入口（__main__ 需 3 个位置参数 query/timeout/proxy，属内部 worker 协议）；缺解释器时返回 blocked/agent_reach_runtime_missing/failure_layer=local_tool；Exa 索引有排名偏置，不是完整站点扫描；失败层区分 local_tool/index_provider/transport。
- 正确用法（argparse/入口）：模块导入：from research_public_index import search_index；search_index('example.com', ('example.com',), 'audit', 1)。worker 形式：python research_public_index.py '<query>' <timeout> '<proxy>'。
- 当前实测：
  - 方式 COMPILE｜时间 2026-12-27T17:53:57+08:00（Asia/Shanghai）｜命令 `py_compile.compile(research_public_index.py, cfile=receipts/H_runtime/pyc/research_public_index.pyc, doraise=True)`｜status=exit 0，compiled
    关键输出/错误：OK（语法编译通过；本脚本无单独 JSON / runs / checks 运行回执，未执行任何 CLI、网络或安装动作）
    回执路径：receipts/H_runtime/pyc/research_public_index.pyc；receipts/H_runtime/pyc/COMPILE_RECEIPT.txt
- 常见误判：把无解释器 blocked 当成站点封禁；把 Exa 排名列表当全量 URL 枚举；把子进程 worker 的位置参数当普通 CLI；把 sample_bias 忽略后作完备性断言。
- 依赖：_paths.py、research_agent_reach_setup.runtime_python、agent_reach.channels.web.WebChannel、uv（回退）、Python 标准库 subprocess/pathlib/shutil/urllib。
- 建议组合：被 research_platform_search.py 作为公开索引发现层；与 research_search_backends.py（18 后端网页搜索）互补；先确保 research_agent_reach_setup.py 的 runtime_python 存在。

## scripts/runtime/research_public_reader.py

- 类型：Python 公开页面第三方 Reader 读取 CLI（Jina + 匿名换路兜底）
- 能做什么：--url/--output-dir 必填，通过 research_jina_reader.fetch_reader 从 Jina 公共镜像读取公开页并保留 Markdown 与 SHA-256 回执；两个官方端点均失败时再用 research_fetch_shim 做匿名直连/归档兜底，并在回执记录 transport / fallback.via；支持 --proxy/--timeout。
- 不能/边界：只做单次匿名读取，不读 cookie/token/profile、不发送凭据；Facebook permalink 文本仅启发式采样，绝不宣称完整评论/回复树；第三方 Reader 有配额/限流风险；不主动重试同一端点。
- 正确用法（argparse/入口）：python scripts/runtime/research_public_reader.py --url URL --output-dir DIR [--proxy P] [--timeout S]。
- 当前实测：
  - 方式 COMPILE｜时间 2026-12-27T17:53:58+08:00（Asia/Shanghai）｜命令 `py_compile.compile(research_public_reader.py, cfile=receipts/H_runtime/pyc/research_public_reader.pyc, doraise=True)`｜status=exit 0，compiled
    关键输出/错误：OK（语法编译通过；本脚本无单独 JSON / runs / checks 运行回执，未执行任何 CLI、网络或安装动作）
    回执路径：receipts/H_runtime/pyc/research_public_reader.pyc；receipts/H_runtime/pyc/COMPILE_RECEIPT.txt
- 常见误判：把 Reader 返回的 Markdown 当成平台完整评论树；把 fallback.via 非空当原生 Jina 成功；把 429 当会自动切备用镜像（research_jina_reader 仅传输层 failover）；用本工具读取登录态内容。
- 依赖：_paths.py、research_jina_reader.py、research_fetch_shim.py；Python 标准库 argparse/urllib/hashlib/re/datetime/pathlib。
- 建议组合：作为 research_fetch_fallback.py 的 jina_reader rung 的独立取证入口；与 research_egress_probe.py 配合区分本机不可达与第三方 Reader 限流。

## scripts/runtime/research_rea_proxy_capture.py

- 类型：Python REA 浏览器场景代理 CDP 准备 CLI
- 能做什么：为 REA launch 模式补充显式代理：启动短生命周期 Edge（--proxy-server + 自选 CDP 端口 + 全新临时 profile），打开目标 URL 并输出 rea.capture_browser_scenario 所需 connect 参数；validate_proxy() 仅接受 http(s) 代理，find_edge() 定位 Edge；不读任何浏览器登录态。
- 不能/边界：调用方负责在结束后终止 Edge 进程；--proxy、--url、--profile-dir 必填；不支持 socks5（validate_proxy 抛 ValueError）；REA 启动模式本身不读代理环境变量，本脚本是显式补丁；本轮仅有 check 脚本静态逻辑而无成功启动回执。
- 正确用法（argparse/入口）：python scripts/runtime/research_rea_proxy_capture.py --proxy http(s)://host:port --url URL --profile-dir DIR [--cdp-port 9333] [--edge PATH] [--wait-seconds 4.0]；输出连接参数供 rea.capture_browser_scenario 使用。
- 当前实测：
  - 方式 COMPILE｜时间 2026-12-27T17:53:58+08:00（Asia/Shanghai）｜命令 `py_compile.compile(research_rea_proxy_capture.py, cfile=receipts/H_runtime/pyc/research_rea_proxy_capture.pyc, doraise=True)`｜status=exit 0，compiled
    关键输出/错误：OK（语法编译通过；本脚本无单独 JSON / runs / checks 运行回执，未执行任何 CLI、网络或安装动作）
    回执路径：receipts/H_runtime/pyc/research_rea_proxy_capture.pyc；receipts/H_runtime/pyc/COMPILE_RECEIPT.txt
- 常见误判：把 --profile-dir 误认为会导入用户现有 cookie（实际用全新临时 profile）；传 socks5:// 后误判为网络不通；把脚本当成完整 REA 捕获器（它只准备 CDP 目标）；忘记关闭 Edge 导致残留进程。
- 依赖：_paths.py、本机 Microsoft Edge 可执行文件、HTTP(S) 代理、Python 标准库 argparse/subprocess/urllib/json/re/shutil/time。
- 建议组合：与 REA 的 capture_browser_scenario 及 research_egress.py / research_public_egress_route.py 选出的 HTTP 代理配套；只在需要 REA 浏览器场景时启用。

## scripts/runtime/research_runtime.py

- 类型：Python 持久化研究调度器 CLI/状态机（SQLite，无网络抓取/凭据）
- 能做什么：Durable research dispatcher：init/writer-preflight/writer-fallback/writer-setup/gap/enqueue/action-schema/begin/finish/uncertain/isolate-uncertain-read/quarantine-queued/note/community-*/lead-*/override-stall/resolve/gap-observation/context/compress/drain 等大量子命令；以 SQLite 管理问题、预算、行动 token、证据 SHA-256、社区覆盖与审阅证明；本地读取器执行，其他工具走 begin/finish。
- 不能/边界：不做任何模型/API 凭据读取、后台进程、网页抓取或任意代码执行；claims/evidence 语义与审阅证明由研究员负责；子命令与参数极多，本轮仅做语法编译，无端到端状态机回执；需理解 begin/finish token 与 expected-result-sha256/bytes 约束。
- 正确用法（argparse/入口）：python scripts/runtime/research_runtime.py [--db PATH] <SUBCOMMAND> ...；例：init --question Q --budget 40、begin、finish --id ID --token T --result-file F --outcome useful|no_gain|failed --summary S、context、drain；action-schema --kind KIND 可查各行动模式。
- 当前实测：
  - 方式 COMPILE｜时间 2026-12-27T17:53:58+08:00（Asia/Shanghai）｜命令 `py_compile.compile(research_runtime.py, cfile=receipts/H_runtime/pyc/research_runtime.pyc, doraise=True)`｜status=exit 0，compiled
    关键输出/错误：OK（语法编译通过；本脚本无单独 JSON / runs / checks 运行回执，未执行任何 CLI、网络或安装动作）
    回执路径：receipts/H_runtime/pyc/research_runtime.pyc；receipts/H_runtime/pyc/COMPILE_RECEIPT.txt
- 常见误判：把 --check-only 当成全量校验通过；把本脚本当作抓取器/浏览器调度器；忽略 finish 的 token 与 expected-result-sha256 导致状态拒绝；把 writer-preflight 当成实际模型调用。
- 依赖：Python 标准库 argparse/sqlite3/json/hashlib/os/pathlib/time/uuid + _paths.py、research_community.py、research_community_coverage.py、research_frontier.py；环境变量 QWEN_NATIVE_ROUTE_CONFIG。
- 建议组合：作为上层研究流程状态机，串联 research_social_search.py（plan/filter-results 共享 --db/--run-id/--question-sha256/--prompt-id）与各采集适配器回执；所有抓取结果以 SHA-256 形式登记。

## scripts/runtime/research_scrapling.py

- 类型：Python Scrapling 0.5.1 可选隐身/Cloudflare 适配器 CLI（隔离 venv）
- 能做什么：通过 SCRAPLING_PYTHON 指向的隔离 venv 调用 Scrapling 0.5.1，支持 --mode fast|js|stealth、--impersonate chrome|edge|safari_ios|chrome_android、--solve-cloudflare、--proxy、--timeout、--output-dir；用 TLS 指纹伪装/隐身浏览器与 Cloudflare Turnstile 求解扩展 trafilatura→Jina→Crawl4AI 链。
- 不能/边界：默认链不安装 scrapling，缺 SCRAPLING_PYTHON/venv 时不可用；--solve-cloudflare 耗时可近百秒（源码注释 2026-11-29 实测 99s）；不读 cookie/token/profile，不登录；本轮仅编译校验，无运行回执；调用子进程隔离，不在主进程 import。
- 正确用法（argparse/入口）：python scripts/runtime/research_scrapling.py --url URL --output-dir DIR [--mode fast|js|stealth] [--impersonate chrome] [--solve-cloudflare] [--proxy P] [--python PATH] [--timeout S]；环境变量 SCRAPLING_PYTHON。
- 当前实测：
  - 方式 COMPILE｜时间 2026-12-27T17:53:58+08:00（Asia/Shanghai）｜命令 `py_compile.compile(research_scrapling.py, cfile=receipts/H_runtime/pyc/research_scrapling.pyc, doraise=True)`｜status=exit 0，compiled
    关键输出/错误：OK（语法编译通过；本脚本无单独 JSON / runs / checks 运行回执，未执行任何 CLI、网络或安装动作）
    回执路径：receipts/H_runtime/pyc/research_scrapling.pyc；receipts/H_runtime/pyc/COMPILE_RECEIPT.txt
- 常见误判：把源码注释中的历史实测值当本轮实测结果；把 --mode fast 当成浏览器 JS 渲染；把 --solve-cloudflare 当成必然成功；忽略独立 venv 依赖而误报缺包。
- 依赖：SCRAPLING_PYTHON 指向的 venv（scrapling[fetchers] + patchright 浏览器）、_paths.py；Python 标准库 argparse/subprocess/tempfile/datetime/json/os/pathlib。
- 建议组合：与 research_scrapling_gate.py（强制全方法门禁）、research_scraptool.py（curl-cffi 轻量指纹）、research_cloakbrowser.py（隐身 Chromium）按成本与强度递进；配置前先核对 venv 与 SCRAPLING_PYTHON。

## scripts/runtime/research_scrapling_gate.py

- 类型：Python Scrapling 全方法强制门禁 CLI（平台研究项完整性证明）
- 能做什么：对给定 item/url 依次跑 mcp_phase、runtime_phase、cli_phase，覆盖 Scrapling 0.5.1 全部方法类并记录 attempted/policy_skipped/not_applicable/error，写 scrapling-gate-manifest.json（method_count、statuses、missing_methods、gate_passed、policy、saved_files）；支持 --offline-fixture/--skip-browser/--executable-path/--mcp-timeout/--selector/--pattern。
- 不能/边界：硬性门禁：平台项只有在 manifest 写出且 gate_passed 后才可标 complete 或 boundary_confirmed；不读 cookie/token/请求头/浏览器 profile，不解验证码、不轮换身份；只持久化有界摘要与 SHA-256；本轮仅编译校验，无门禁运行回执。
- 正确用法（argparse/入口）：python scripts/runtime/research_scrapling_gate.py --item ITEM --url URL --output-dir DIR [--selector CSS] [--pattern RE] [--proxy P] [--executable-path PATH] [--offline-fixture PATH] [--skip-browser] [--timeout S] [--mcp-timeout S]。
- 当前实测：
  - 方式 COMPILE｜时间 2026-12-27T17:53:58+08:00（Asia/Shanghai）｜命令 `py_compile.compile(research_scrapling_gate.py, cfile=receipts/H_runtime/pyc/research_scrapling_gate.pyc, doraise=True)`｜status=exit 0，compiled
    关键输出/错误：OK（语法编译通过；本脚本无单独 JSON / runs / checks 运行回执，未执行任何 CLI、网络或安装动作）
    回执路径：receipts/H_runtime/pyc/research_scrapling_gate.pyc；receipts/H_runtime/pyc/COMPILE_RECEIPT.txt
- 常见误判：把 --skip-browser 或 --offline-fixture 的通过当成完整线上门禁；把 policy_skipped 误当作方法失败或成功；把 gate_passed=false 当成站点必然封禁；忽略 missing_methods 的具体清单。
- 依赖：scrapling 0.5.1、_paths.py、MCP/CLI 运行时与可选独立解释器（CONDA_PREFIX/PYTHONPATH）；Python 标准库 argparse/asyncio/base64/hashlib/json/pathlib/subprocess/threading。
- 建议组合：与 research_scrapling.py 共用 venv/解释器；作为平台研究项标 complete 前的强制检查，配合 research_egress_probe.py 与 research_social_search.py 的状态登记。

## scripts/runtime/research_scraptool.py

- 类型：Python scrapper-tool（curl-cffi TLS 指纹阶梯）适配器 CLI
- 能做什么：封装 vendored scrapper_tool 的 http.vendor_client 与 IMPERSONATE_LADDER，按 --timeout/--max-bytes 发起带 TLS 指纹轮换的抓取；--json 输出 body/vendor/hops，--no-ladder 仅用首个 vendor，--health 校验运行时就绪。
- 不能/边界：仅 HTTP TLS 指纹层，不执行 JS、不读 cookie/token/profile；阶梯跳数受 IMPERSONATE_LADDER 与 --max-bytes 限制；本轮仅编译校验，无运行回执；依赖 vendored 运行时路径（crawl4ai/extract/scrapling/browseruse-runtime site-packages）存在。
- 正确用法（argparse/入口）：python scripts/runtime/research_scraptool.py URL [--json] [--timeout S] [--max-bytes N] [--no-ladder]；python ... --health。
- 当前实测：
  - 方式 COMPILE｜时间 2026-12-27T17:53:59+08:00（Asia/Shanghai）｜命令 `py_compile.compile(research_scraptool.py, cfile=receipts/H_runtime/pyc/research_scraptool.pyc, doraise=True)`｜status=exit 0，compiled
    关键输出/错误：OK（语法编译通过；本脚本无单独 JSON / runs / checks 运行回执，未执行任何 CLI、网络或安装动作）
    回执路径：receipts/H_runtime/pyc/research_scraptool.pyc；receipts/H_runtime/pyc/COMPILE_RECEIPT.txt
- 常见误判：把 TLS 指纹轮换当浏览器渲染或登录态；把 --no-ladder 的成功当成阶梯全部可用；把 --health 就绪等同于目标页可读；忽略 hops 导致误判首跳失败原因。
- 依赖：vendored scrapper_tool（runtime/crawl4ai、runtime/extract、runtime/scrapling、browseruse-runtime 的 Lib/site-packages）；Python 标准库 argparse/asyncio/json/pathlib。
- 建议组合：位于 research_curl_impersonate.py（单 profile）与 research_scrapling.py（隐身浏览器）之间；作为 research_fetch_fallback.py 之外的轻量指纹备选。

## scripts/runtime/research_scrapy.py

- 类型：Python Scrapy 隔离子进程抓取适配器 CLI（单 URL + 有界同域跟随）
- 能做什么：在 vendor/runtime/scrapy/Lib/site-packages 的隔离子进程中运行通用 Spider，捕获每页 status/title/text/HTML 长度，支持 --max-pages、--timeout、--output-dir、--json、--health，并可通过 awr.py run scrapy 调用。
- 不能/边界：不执行 JS，不做反爬/登录态；--max-pages 默认 1；健壮性依赖 Scrapy 子进程与 PYTHONPATH 环境；本轮仅编译校验，无运行回执；耗时与站点链接发现/超时有关。
- 正确用法（argparse/入口）：python scripts/runtime/research_scrapy.py URL [--url URL] [--max-pages N] [--timeout S] [--output-dir DIR] [--json]；python ... --health；python awr.py run scrapy URL --json。
- 当前实测：
  - 方式 COMPILE｜时间 2026-12-27T17:53:59+08:00（Asia/Shanghai）｜命令 `py_compile.compile(research_scrapy.py, cfile=receipts/H_runtime/pyc/research_scrapy.pyc, doraise=True)`｜status=exit 0，compiled
    关键输出/错误：OK（语法编译通过；本脚本无单独 JSON / runs / checks 运行回执，未执行任何 CLI、网络或安装动作）
    回执路径：receipts/H_runtime/pyc/research_scrapy.pyc；receipts/H_runtime/pyc/COMPILE_RECEIPT.txt
- 常见误判：以为 Scrapy 会自动渲染 JS；把 --health ok 当成目标页可抓；把 --max-pages 1 当整站爬取；忽略隔离子进程环境导致误判 import 失败。
- 依赖：vendor/runtime/scrapy/Lib/site-packages（isolated subprocess）、PYTHONPATH、_paths.py；Python 标准库 argparse/subprocess/tempfile/json/datetime/os。
- 建议组合：与 research_crawlee.py 同属静态结构化爬取档；与 research_upstream_cli.py scrapy 入口共享运行时；动态页切 research_crawl4ai.py。

## scripts/runtime/research_search_backends.py

- 类型：Python 18 后端网页搜索调度器 CLI + 库（纯标准库，失败原因分类）
- 能做什么：维护 ddg_lite/ddg_html/searxng/bing_cn/mojeek/brave/baidu/baidu_news/sogou/so360/yandex/google_news_rss/bing_news_rss/wiki_api/marginalia/hn_algolia/github_api/arxiv_api 共 18 个 provider；支持 search/probe 子命令、--backend/--only/--skip/--order/--parallel-probe/--cache-dir/--ttl/--no-cache/--save/--format/--proxy/--limit；把失败归为 HTTP_402_BALANCE、CAPTCHA、RATE_LIMIT、AUTH、IRRELEVANT、EMPTY、PARSE_FAIL、NETWORK、TIMEOUT、SSRF_BLOCKED，并做相关性校验与健康持久化。
- 不能/边界：纯 stdlib 公开端点，无付费 API key；部分 provider 在中国出口下长期被墙或 429（源码注释标注 verified-good 与 unverified/tail）；缓存默认 TTL 3600s；--insecure 会关闭 TLS 校验；本轮仅编译校验，无运行回执；PROVIDER_BASE_OVERRIDE 是测试注入点。
- 正确用法（argparse/入口）：python scripts/runtime/research_search_backends.py '查询词' [--backend bing_cn] [--format md|json] [--only ddg_lite,searxng] [--skip brave] [--parallel-probe] [--limit 20] [--save out.json]；python ... probe [--format table]；库调用 rsb.search('q', limit=10) / rsb.probe([...])。
- 当前实测：
  - 方式 COMPILE｜时间 2026-12-27T17:53:59+08:00（Asia/Shanghai）｜命令 `py_compile.compile(research_search_backends.py, cfile=receipts/H_runtime/pyc/research_search_backends.pyc, doraise=True)`｜status=exit 0，compiled
    关键输出/错误：OK（语法编译通过；本脚本无单独 JSON / runs / checks 运行回执，未执行任何 CLI、网络或安装动作）
    回执路径：receipts/H_runtime/pyc/research_search_backends.pyc；receipts/H_runtime/pyc/COMPILE_RECEIPT.txt
- 常见误判：把 18 providers 当成全部稳定可用；把 HTTP_402_BALANCE 当成查询无结果；把相关性校验关闭（--no-relevance-check）后命中的重写答案当有效证据；忽略缓存 TTL 导致误判实时性；把 probe 成功当 search 成功。
- 依赖：_paths.py + Python 标准库 urllib/http.client/html.parser/gzip/hashlib/json/re/concurrent.futures/ssl；环境变量 DRL_SEARX_BUDGET、GH_TOKEN/GITHUB_TOKEN、LOCALAPPDATA/XDG_CACHE_HOME；无第三方包。
- 建议组合：作为通用网页发现层与 research_platform_search.py（社区平台）、research_public_index.py（Exa 站点索引）并行互补；先 probe 再按优先级 search，必要时与 research_egress.py --detect 联查出口。

## scripts/runtime/research_social_search.py

- 类型：Python 社媒搜索规划 + 三个窄公开元数据 API 读取 CLI（SQLite 状态门控）
- 能做什么：提供 plan/filter-results/read-public 子命令：基于 SQLite 研究状态构建每平台搜索计划（--terms/--focus/--stage discovery|expand），按平台索引域过滤候选结果，并对 bilibili view API、youtube oembed、x oembed 做单次匿名元数据读取，输出 social-public-read-v1 回执（SHA-256/comments=not_requested/transcript=not_requested）。
- 不能/边界：不读凭据、不导入浏览器会话、不自动跟随重定向、不重试、不执行社交写入；plan 只规划不派发工具；read-public 需与 --db/--run-id/--question-sha256/--prompt-id 对应并通过 gate；只支持三个窄元数据端点，不提供评论树；本轮仅编译校验，无运行回执。
- 正确用法（argparse/入口）：python scripts/runtime/research_social_search.py --db DB --run-id RID --question-sha256 SHA --prompt-id PID plan --terms T [--focus F] [--stage discovery|expand] | filter-results --platform P --input FILE | read-public --url URL。
- 当前实测：
  - 方式 COMPILE｜时间 2026-12-27T17:53:59+08:00（Asia/Shanghai）｜命令 `py_compile.compile(research_social_search.py, cfile=receipts/H_runtime/pyc/research_social_search.pyc, doraise=True)`｜status=exit 0，compiled
    关键输出/错误：OK（语法编译通过；本脚本无单独 JSON / runs / checks 运行回执，未执行任何 CLI、网络或安装动作）
    回执路径：receipts/H_runtime/pyc/research_social_search.pyc；receipts/H_runtime/pyc/COMPILE_RECEIPT.txt
- 常见误判：把 plan 当成已派发搜索；把 read-public 的 video_metadata 当成完整评论/字幕证据；把 redirect_not_followed/api_rejected 当本机网络故障；忽略 gate 与 run_id/question_sha256 一致性要求。
- 依赖：_paths.py、research_community.py、SQLite 数据库（与 research_runtime.py 共享字段）；Python 标准库 argparse/sqlite3/hashlib/html.parser/re/time/urllib。
- 建议组合：与 research_runtime.py 共用 --db/--run-id/--question-sha256/--prompt-id 状态；规划结果交给 research_platform_search.py 实际搜集，元数据回执登记回 research_runtime.py。

## scripts/runtime/research_upstream_cli.py

- 类型：Python 上游原生 CLI 透传桥接 CLI
- 能做什么：不重实现适配逻辑，直接把参数原样传给 vendored 上游控制台入口：scrapy、markitdown、scrapling、browser-use、crawl4ai（crwl）、crawlee；--list 列出可用工具；stdin/stdout/stderr 继承，退出码即上游进程退出码；别名 browser_use/browseruse/crwl/scrapling。
- 不能/边界：不产出统一 JSON 回执，也不做代理重试/墙检测/凭据隔离（完全继承上游行为）；若对应 vendor 路径缺失则 resolve 返回 None；环境变量 PYTHONPATH 由桥接注入；本轮仅编译校验，无运行回执。
- 正确用法（argparse/入口）：python scripts/runtime/research_upstream_cli.py --list；python ... scrapy fetch URL；python ... markitdown file.pdf -o out.md；python ... Scrapling extract get URL --help；python ... crawl4ai --help；也可 python awr.py run upstream_cli crawl4ai --help。
- 当前实测：
  - 方式 COMPILE｜时间 2026-12-27T17:53:59+08:00（Asia/Shanghai）｜命令 `py_compile.compile(research_upstream_cli.py, cfile=receipts/H_runtime/pyc/research_upstream_cli.pyc, doraise=True)`｜status=exit 0，compiled
    关键输出/错误：OK（语法编译通过；本脚本无单独 JSON / runs / checks 运行回执，未执行任何 CLI、网络或安装动作）
    回执路径：receipts/H_runtime/pyc/research_upstream_cli.pyc；receipts/H_runtime/pyc/COMPILE_RECEIPT.txt
- 常见误判：把本桥接当成带统一回执的适配器；以为 --list 会实际调用上游 --help；把上游退出码/凭证行为归责于桥接；把别名当独立工具。
- 依赖：vendor/runtime/{scrapy,markitdown,crawl4ai,extract,scrapling}/Lib/site-packages、vendor/node/crawlee/node_modules/crawlee/cli.js、Node、PYTHONPATH；Python 标准库 argparse/json/os/shutil/subprocess/pathlib。
- 建议组合：在 research_<tool>.py 聚焦适配器无法覆盖上游子命令时使用；与 research_scrapy.py/research_markitdown.py/research_scrapling.py/research_browser_use.py/research_crawl4ai.py/research_crawlee.py 共享同一 vendored 运行时。

## scripts/runtime/research_video_ytdlp.py

- 类型：Python yt-dlp 视频搜索/下载与公开帖元数据读取 CLI（有界回退）
- 能做什么：搜索或下载 YouTube/Bilibili 视频，读取 TikTok/Instagram/Douyin 公开帖元数据，并接受 Facebook 公开视频/reel/watch URL 作为有界媒体读取；支持 --mode、--platform、--url、--search-query、--limit、--quality、--max-filesize、--max-duration-seconds、--section-start/--section-end、--comment-limit 及线程/回复深度参数、--proxy、--cookies-browser、--reuse-existing、--yt-dlp/--ffprobe；原始媒体、字幕、info JSON 与 digest 报告集中写入 --output-dir。
- 不能/边界：仅公开检索；从不自动安装 yt-dlp、从不跟随播放列表、不读浏览器 cookies 除非调用方显式指定 --cookies-browser；--max-filesize 默认 500M、--max-duration-seconds 默认 14400、--timeout 默认 1800；需外部 yt-dlp/ffprobe 可执行；本轮仅编译校验，无运行回执。
- 正确用法（argparse/入口）：python scripts/runtime/research_video_ytdlp.py --output-dir DIR (--url URL | --search-query Q) [--mode ...] [--platform ...] [--limit 5] [--quality best] [--max-filesize 500M] [--max-duration-seconds 14400] [--proxy P] [--reuse-existing] [--yt-dlp PATH] [--ffprobe PATH]。
- 当前实测：
  - 方式 COMPILE｜时间 2026-12-27T17:54:00+08:00（Asia/Shanghai）｜命令 `py_compile.compile(research_video_ytdlp.py, cfile=receipts/H_runtime/pyc/research_video_ytdlp.pyc, doraise=True)`｜status=exit 0，compiled
    关键输出/错误：OK（语法编译通过；本脚本无单独 JSON / runs / checks 运行回执，未执行任何 CLI、网络或安装动作）
    回执路径：receipts/H_runtime/pyc/research_video_ytdlp.pyc；receipts/H_runtime/pyc/COMPILE_RECEIPT.txt
- 常见误判：把默认不读 cookies 误解为可自动抓登录内容；把 --cookies-browser 当成匿名证据；忽略播放列表不跟随与大小/时长上限导致误判‘无结果’；把未安装 yt-dlp 当平台封锁。
- 依赖：yt-dlp 可执行（default_ytdlp_executable() 查找）、ffprobe、_paths.py、research_agent_reach_setup.py；Python 标准库 argparse/hashlib/json/os/pathlib/re/shutil/subprocess/time/urllib。
- 建议组合：与 research_media_full_read.py（帧/OCR/视觉复核）串联；被 research_boundary_refresh_1197.py 调用读取 TikTok 元数据；与 research_egress.py 的代理重试/--proxy 配合定位出口问题。
