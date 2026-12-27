# 爬虫 / 浏览器 / 抓取运行时整合指南（2026-12-27）

> 适用：DRL 与 AWR 共有的 `scripts/runtime/` 42 个脚本、以及 `scripts/adapters/misc/research_firecrawl.py` 本地自托管入口。依据 `docs/adapter-audit/groups/H_runtime.md`（42/42 当前实测）与本轮补充实测；不是历史能力承诺，页面/网络/上游变化需重新跑当次回执。AWR 只含同一批 runtime 平台获取脚本。

## 0. 当前健康快照（先看这个再选工具）

- `python -X utf8 scripts/setup_crawler_runtimes.py --check` → **9/9 OK**：firecrawl、crawl4ai、browser-use、crawlee、scrapy、markitdown、Scrapling、autoscraper、curl-impersonate 的 upstream/adapter/runtime/commit 全部 matched。
- **已验证可用**：`research_cloakbrowser.py` LIVE example.com（text_chars=917，约 16s）；`research_crawl4ai.py --health` ok（约 9.3s）；`research_scrapling.py --mode fast` LIVE example.com（status=ok，text_chars=172，自动使用 vendor/runtime/scrapling）；`research_browser_render.py --check` ok、LIVE example.com ok；`research_crawlee.py` health + example.com live ok；`research_scrapy.py --health` ok；`research_curl_impersonate.py` health + live ok；`research_scraptool.py --health` ok；`research_autoscraper.py` health + example.com 1 row；`research_markitdown.py` health + 离线 txt ok；`research_lightpanda.py` health ok + live content ok；`research_autoscraper`；`research_fetch_shim.py` example.com live ok；Firecrawl 本地栈 `/status` HTTP 200 @127.0.0.1:3002。
- **需条件/当前未就绪**：`research_browser_use.py` health ok 但 `llm_ready=false`（需 OPENAI/ANTHROPIC/GOOGLE key，本审计未付费）；`research_camoufox.py` package 有但 browser=null，抓取 exit 1 `NEED_SETUP`（`--install` 约 2.4GB，未执行）；`research_mdream.py` `--html` 离线 30s timeout（先不要放主链路）；`research_scrapling.py` 的 `--mode js/stealth`、`--solve-cloudflare` 本次只做 fast live，不把它们写成已实测成功。
- **本轮修复**：`research_fetch_fallback.py` 补齐 `import os`，`--no-proxy-retry` 路径不再 `NameError`（实测 example.com direct 200/171 chars；相关 pytest 19 passed）；`research_browser_render.py` 补 `--json` 兼容参数（输出原本就是 JSON；`--check --json` 与 `URL --json` 均已复测）。这两条已在 DRL 与 AWR 同步。


## 0.1 2026-12-27 补充修复：平台视频媒体适配器路径

- 首轮补测 `research_instagram_video_media.py` 发现 `READER = HERE / "research_media_full_read.py"` 指向不存在的 adapter 同目录文件；已将 **12 个平台视频媒体适配器**统一改为 `_ROOT / "runtime" / "research_media_full_read.py"` 并同步 AWR。
- 修复后复测 `research_instagram_video_media.py --url https://www.instagram.com/p/DeCPVhERA8e/ --output-dir ... --timeout 60 --frame-count 2 --asr-seconds 0`：`status=ok, bytes=4,225,980, frames=2, visual_review_paths=3, complete=false`。
- `research_instagram_igwatcher_replies.py` 默认只 plan；加 `--send` 实测 `status=ok, comments_returned=15, replies_returned=4, stop_reason=cursor_exhausted`（样本有界、complete=false）。
- 逐项验证缺口见 [`VERIFICATION_GAPS.md`](VERIFICATION_GAPS.md)。

## 1. 按需求选层（优先最轻、可复核）

| 需求 | 首选 | 升级/备选 | 不要误用 |
|---|---|---|---|
| 静态 HTML 正文/可读 Markdown | `research_extract.py`（health ok；trafilatura/readability） | `research_mdream.py`（当前 timeout 暂缓）；`research_markitdown.py`（文档/URL 转换） | 不要为静态页直接启动 CloakBrowser/Crawl4AI |
| 同一个 URL 需要自动换路 | `research_fetch_shim.py`（保留原请求，墙/5xx 才转 `research_fetch_fallback.fetch`） | `research_fetch_fallback.py`（direct→json_state→jina→wayback→cors→browser） | 必须看 `via/attempts/fallback`，不能用 fallback 冒充原生 |
| TLS/HTTP2 指纹（无 JS） | `research_scraptool.py`（curl-cffi IMPERSONATE_LADDER） | `research_curl_impersonate.py`（真实 curl 多 profile）→ `research_scrapling.py --mode fast` | 三者都不执行 JS；HTTP 200 薄正文不等于成功 |
| JS 渲染/浏览器正文 | `research_browser_render.py`（Playwright/Patchright，先 `--check`） | `research_crawl4ai.py`（Markdown 抽取）→ `research_scrapling.py --mode js/stealth` → `research_cloakbrowser.py` | CloakBrowser 耗时约 16s；不能把 example.com 成功说成突破所有反爬 |
| 强隐身/CF 挑战 | `research_cloakbrowser.py`（独立 venv，匿名） | `research_scrapling.py --solve-cloudflare`（可达百秒）→ `research_camoufox.py`（未装本体，需先 --install） | 不要在没有凭据/桥时声称已过登录墙；CF 挑战非必然成功 |
| 交互式/需要点击表单 | `research_browser_use.py`（需 LLM key；health 的 llm_ready 为准） | `research_upstream_cli.py browser-use ...`（原样透传，无统一回执） | 没有 key 返回 NEED_SETUP，不是站点故障；LLM 结果需复核 |
| 结构化批量/同域有限跟随 | `research_scrapy.py` 或 `research_crawlee.py`（CheerioCrawler，静态 HTML） | 需要 JS 时改用 crawl4ai/browser_render/cloak | 两者都不执行 JS；`--max-pages` 默认 1；不是全站抓取 |
| 样本学习字段规则 | `research_autoscraper.py --wanted "样本"` | 产物模型 `--save-model` / `--model-in` | 必须有样本/模型；不执行 JS；rules=1 ≠ 整页覆盖 |
| 本地文档→Markdown | `research_markitdown.py --file ...`（health 0.1.10） | `research_extract.py`（网页正文）；`research_pdf_text.py`/`research_pdf_layout.py`（CID PDF，仅文本型/行式） | MarkItDown 不是 JS 浏览器；PDF 夹具无文本会 exit 1 不代表脚本坏 |
| Jina/公共 Reader | `research_public_reader.py --url ... --output-dir ...`（内部 `research_jina_reader.py`） | `research_fetch_fallback.py` 的 jina_reader rung；`research_fetch_shim` 兜底 | `research_jina_reader.py` 无 CLI；HTTPError（429）不自动切备用镜像 |
| 批量公开 URL | `research_public_fetch_batch.py --config cfg.json --outdir out` | `research_fetch_fallback.py` 逐条更重阶梯 | 只看 `index.json`，exit 0 不代表每个 URL 200/有正文 |
| 出口/墙诊断 | `research_egress.py --detect` / `--url URL` | `research_egress_probe.py --target name=URL` → `research_egress_boundary.py` → `research_public_egress_route.py` | 只对传输层失败换出口；HTTP 403/429 是平台判定，不是本机不可达；fake-IP 198.18/15 不是站点 bug |
| 搜索/发现 | `research_search_backends.py search QUERY`（18 provider） | `research_platform_search.py --platform ... --query ...`（29 平台，审计中只 bilibili 实测 native 20） | 结果有索引/排名偏置；fallback 不是原生；`research_public_index.py` 无普通 CLI |
| 视频/媒体取证 | `research_media_full_read.py --url ... --output-dir ...`（下载有界+抽帧/OCR） | `research_video_ytdlp.py --mode ...`（搜索/下载/元数据/评论） | `complete=false`；OCR 只是补充；必须像 B站硬规则那样看帧/听音频，不能用标题或 ASR 当看完 |
| Firecrawl 本地自托管 | `python scripts/runtime/firecrawl_local_stack.py --status --json` → 必要时 `--start` | `scripts/adapters/misc/research_firecrawl.py --health` / `--url ... --output-dir ... --base http://127.0.0.1:3002` | 仅 127.0.0.1；Docker 未起时 health 失败不是平台封锁；不要对外暴露端口 |
| 用户授权登录页 | `research_logged_browser.py --profile-dir ... --url ... --output-dir ...` | 先用平台专用授权适配器；匿名层结果分开记 | 非匿名档；不读/打印 cookie/token；不得把登录态结果算匿名覆盖 |

## 2. 推荐组合（最短可复现链路）

1. **普通网页**：`research_fetch_shim.py URL --want text --json` → 若 `via=direct` 成功，交给 `research_extract.py`；若 `via` 是 jina/wayback/cors/browser，保留回执中的 `via/attempts/fallback`，不要写成 direct 成功。
2. **静态但直接请求被 TLS 指纹拦**：`research_scraptool.py URL --json` → 失败再 `research_curl_impersonate.py URL --profile chrome136 --json` → 再 `research_scrapling.py --mode fast`。
3. **SPA/JS 渲染**：`research_browser_render.py URL --wait-ms 1500 --timeout 30 --json`（先 `--check`）→ 需要 Markdown 用 `research_crawl4ai.py URL --json` → 需要隐身再 `research_cloakbrowser.py --url URL --output-dir out --wait-ms 3000`；始终保留每层回执，不要用最后一层冒充前层。
4. **明确同域列表抓取**：先 `research_scrapy.py URL --max-pages 2 --json --output-dir out` 或 `research_crawlee.py URL --max-pages 2 --json --output-dir out`；需要 JS 再升级浏览器档。
5. **本地文档/PDF**：`research_markitdown.py --file report.docx --output-dir out --json`；文本型 CID PDF 用 `research_pdf_text.py --input x.pdf --json`，行式版式再用 `research_pdf_layout.py --input x.pdf --json`；扫描图/密集财务表必须换 OCR/视觉/人工，不要强说成功。
6. **出口异常先诊断**：`research_egress.py --detect` → `research_egress_probe.py --target example=https://example.com` → 必要时 `research_egress_boundary.py --case-name ... --url ... --output-dir ...`；再决定是否走平台专用适配器/代理，不要先连续跑浏览器。

## 3. 常见误判（防呆）

1. **`--health`/`--check`/`--list` 不是通用 flag**：`research_scrapling.py` 没有 `--health`，`research_upstream_cli.py` 只有 `--list`，`research_fetch_fallback.py` 没有 `--health`；先 `--help`，按脚本原生入口调用。
2. **`--health` ok ≠ 目标页可读**：它只说明 runtime/浏览器/包就绪。Camoufox health 失败是 `browser=null` 未安装；browser-use health ok 但 `llm_ready=false` 仍不能跑任务；CloakBrowser example.com 成功不代表任意平台可过。
3. **`--json` 不是所有脚本都有**：`research_browser_render.py` 本轮已补兼容 `--json`；`research_cloakbrowser.py` 没有 `--json`，结果落在 `--output-dir` 的 JSON 文件里；以 `--help` 为准。
4. **`status=ok`/exit 0 只看信封不够**：看正文 `text_chars/chars`、`items/rows_returned`、`complete`、`blocked_assets`、`attempts/via`、`stop_reason`。0 字不代表页面无内容（可能 `--precision`、资源阻断、墙页或渲染失败）。
5. **不要重复叠浏览器**：先静态→TLS→普通无头→Crawl4AI/Cloak→Scrapling stealth→Camoufox（若安装）；每次升级记录前一层失败原因/回执，不要一上来 4 个浏览器并发。
6. **第三方/镜像/索引是 fallback**：Jina/Reader、Wayback、CORS、公开搜索索引、Firecrawl 都保留 `via`/`limitations`，不能冒充平台原生或完整评论树。
7. **凭据/付费**：browser-use 需 `OPENAI_API_KEY`/`ANTHROPIC_API_KEY`/`GOOGLE_API_KEY` 或 `--api-key`；MarkItDown 无需 key；Firecrawl 本地栈需 Docker；没有 key/服务时只做 health/plan，不发付费请求。
8. **登录态隔离**：`research_logged_browser.py` 只在用户明确授权下使用，结果标授权/非匿名；不要把它的成功计入匿名覆盖。
9. **媒体完整性**：`research_media_full_read.py` / `research_video_ytdlp.py` 的下载/抽帧/OCR 只是取证材料，`complete=false`；必须视觉复核/独立音轨核听后再下结论。
10. **`research_public_index.py` 不是普通 CLI**：模块导出 `search_index(...)` 或内部 worker 三位置参数；不要把它当 `--help` CLI 或搜索引擎全量枚举。

## 4. 全部 runtime 脚本逐项索引（42/42；详见 groups/H_runtime.md）

| 脚本 | 类型/能力 | 当前实测状态（摘要） |
|---|---|---|
| `scripts/runtime/_safe_extract.py` | Python 共享库模块（无 CLI 入口，ZipSlip 防护解压助手） — 提供 user_cache_dir()、validate_zip_members()、safe_extract_zip()：在用户缓存目录下创建隔离临时目录，逐成员校验 zip 条目路径，拒绝 ../ 等逃逸路径，并提供 ready_marker 已就绪快捷返回，供脚本安全解压外部下载的 zip 运行时。 | OFFLINE_TEST |
| `scripts/runtime/firecrawl_local_stack.py` | Python 本机 Docker Compose 运维 CLI（localhost:3002 自托管 Firecrawl） — 把 vendor/upstream/firecrawl/docker-compose.yaml 改写为本地 GHCR 镜像、低资源并发配置，仅启动 /v2/scrape 所需服务（api + playwright-service + redis + rabbitmq + nuq-postgres），提供 --start/--stop/--status/--p | LIVE status: HTTP 200 @127.0.0.1:3002 |
| `scripts/runtime/research_autoscraper.py` | Python AutoScraper 规则学习适配器 CLI（静态 HTML） — 用 --wanted 提供的字面样本值在静态 HTML 上学习选择器规则，输出匹配值、规则数与可复用模型 JSON（--save-model/--output-dir）；--model-in 可在相似页面复用已学规则；含 --health 检查 vendored autoscraper 1.1.14。 | HEALTH ok; LIVE example.com 1 row |
| `scripts/runtime/research_boundary_refresh_1197.py` | Python 一次性边界复测脚本 CLI（固定用例集） — 复现 turn 1197 的接口级边界：4 个 X handle 的匿名 GET、1 个 Bilibili 动态反向 WBI 签名请求、1 个随包 yt-dlp 的 TikTok 元数据读取；保留原始响应体与 SHA-256，输出分类与 all_expected/complete 判定。 | LIVE |
| `scripts/runtime/research_browser_render.py` | Python 无头浏览器渲染 CLI — Playwright/Patchright Chromium 执行 JS、提取正文/标题/价格样式/cookie_count；支持 --check/--wait-ms/--wait-selector/--patchright/--save/--preview/--json | LIVE（修复后 --json 兼容 flag 生效） |
| `scripts/runtime/research_browser_use.py` | Python browser-use LLM 驱动浏览器代理桥接 CLI（可选付费/密钥档） — 以自然语言 task 驱动 vendored browser-use 1.0（CDP 连接随包 Chromium），完成交互式抓取；--health 报告运行时、Chromium、llm_ready 与版本；无 LLM key 时返回 NEED_SETUP；--api-key 可临时覆盖且不落盘。 | HEALTH ok/llm_ready=false（需 LLM key） |
| `scripts/runtime/research_camoufox.py` | Python Camoufox/camoucat Firefox 反检测浏览器桥接 CLI（可选档） — 检查 vendored camoucore/camoucat 包与浏览器本体是否就绪（--health），提供 --install 调用 camoucat fetch 按需下载约 2.4GB 的 Firefox 反检测浏览器，并对 URL 执行 --json 抓取；定位为 Chromium 系隐身档（cloakbrowser/crawl4ai）受阻后的 Fi | HEALTH fail（浏览器未安装 NEED_SETUP） |
| `scripts/runtime/research_cloakbrowser.py` | Python CloakBrowser 隐身 Chromium 适配器 CLI（子进程隔离） — 在独立 venv 中调用 CloakBrowser v0.6.3（源码级指纹补丁 + 可选 HumanConfig 行为层），抓取 URL 并写 schema=research-cloakbrowser-v1 的结果 JSON（title/text/html_len/items/auth=cookies_read:false）；可选 --wait-ms、-- | LIVE example.com ok（text_chars=917, ~16s） |
| `scripts/runtime/research_crawl4ai.py` | Python Crawl4AI vendored 浏览器 Markdown 抽取 CLI — 用 vendor/runtime/crawl4ai（crawl4ai 0.9 + patchright）与 vendor/browser/chromium/chrome.exe 渲染 JS 页面并输出 LLM 友好的 Markdown/JSON 信封；--health 校验运行时与 Chromium；支持 --wait-for CSS 选择器、--timeo | HEALTH ok（抽取不需 LLM key） |
| `scripts/runtime/research_crawlee.py` | Python Crawlee 4 适配器 CLI（CheerioCrawler 静态 HTTP/HTML 有限同域跟随） — 通过 vendor/node/crawlee 与 Node >=22.15 调用 research_crawlee_runner.mjs（CheerioCrawler），抓取单页或按 --max-pages 有限同域跟随，输出 schema=research-crawlee-v1 的标题/文本/HTML 长度与 limitations；--health 报告 | HEALTH ok; LIVE example.com ok |
| `scripts/runtime/research_crawlee_runner.mjs` | Node.js ESM 子进程执行器（由 research_crawlee.py 调用，非人工首选入口） — 读取 process.argv 的 (url, maxPagesS, timeoutS, outPath) 与环境变量 CRAWLEE_ENTRY，动态 import CheerioCrawler，按 maxRequestsPerCrawl 有界抓取并同域 enqueueLinks，写 {rows,error,finish_reason} JSON；出错时  | OFFLINE_TEST |
| `scripts/runtime/research_curl_impersonate.py` | Python curl-impersonate TLS/HTTP2 指纹伪装适配器 CLI — 调用 vendor/tools/curl-impersonate 的 curl-impersonate.exe（v2.5.0，BoringSSL/HTTP2/HTTP3），支持 Chrome/Edge/Firefox/Safari/Tor 多档 --profile；通过临时 curl --config 传递 URL 避免 shell 解释 &；输出 sche | HEALTH ok; LIVE example.com ok |
| `scripts/runtime/research_egress.py` | Python 出口代理发现与直连/代理对比模块 + CLI — 从环境变量、WinINet 注册表、已知本地端口（7890/7891/10809/8080/1080）探测代理，提供 describe()/detect_proxy()/classify_error()/should_retry()/open_with_egress()/fetch_once()；--detect 输出策略与代理来源；--url 对比直连与代 | LIVE |
| `scripts/runtime/research_egress_boundary.py` | Python 有界匿名出口取证 CLI（单次 GET + SHA-256） — 对调用方指定的单个 URL 发一次普通 GET，保存原始响应体与 HTTP/错误分类、SHA-256、case_name；生成 schema=research-egress-boundary-v1 的 JSON 与 probe-1.bin；显式记录 automatic_retries=0、authentication=none、cookies_read=fa | LIVE |
| `scripts/runtime/research_egress_probe.py` | Python 出口可达性探针 CLI（区分本机不可达与平台拦截） — 对内置/自定义目标做 DNS/TCP/TLS/HTTP 分层探测与墙指纹识别，输出 reachable / blocked_by_platform / unreachable_from_here / walled_soft 分类、fake-IP 提示、egress_used 与解释字典；支持 --target name=URL、--only、--worker | LIVE |
| `scripts/runtime/research_extract.py` | Python 可读性正文抽取 CLI（trafilatura + markdown-this） — 离线优先：--html 文件/'-' stdin 或 URL 输入，输出干净 Markdown/纯文本，支持 --format md|text、--json、--precision/--recall、--health、--timeout；--health 校验 trafilatura 与 readability 模块可用。 | LIVE |
| `scripts/runtime/research_fetch_fallback.py` | Python 多阶梯匿名抓取 CLI/库 — direct→json_state→jina→wayback→cors→browser_render/cloakbrowser 阶梯；记录 attempts；本机 --no-proxy-retry 缺失 import os 已修复并复测 example.com 200/171字 | LIVE（已修复 import os；no-proxy-retry 测试通过） |
| `scripts/runtime/research_fetch_shim.py` | Python 透明换路抓取垫片 CLI/库（get_text / fallback_brief） — 保留调用方原始请求（同 UA/Referer/proxy/method/字节上限），仅当该请求被墙指纹/412/HTTP-200 错误信封判定不可读时，把同一 URL 交给 research_fetch_fallback.fetch 阶梯；返回 via/attempts/direct_rejected_at/fallback/egress_used/prev | LIVE |
| `scripts/runtime/research_jina_reader.py` | Python 共享库模块（无 CLI；Jina Reader 公共镜像传输） — 提供 PRIMARY_READER=https://r.jinaai.cn/、FALLBACK_READERS=['https://r.jina.ai/']、build_opener(proxy)、transport_error_class(err)、fetch_reader(url, ...)；中国镜像优先，仅传输层失败切备用端点，不重试同一端点，并在回执 | OFFLINE_TEST |
| `scripts/runtime/research_lightpanda.py` | Python Lightpanda（Zig 轻量无头浏览器）WSL2 桥接 CLI — 通过 WSL2 运行 vendor/browser/lightpanda/lightpanda-linux-x86_64，把 CDP/HTTP 端口自动转发到 localhost，以远低于 Chromium 的成本渲染公开页并输出 Markdown；--health 检查 WSL 与二进制，--install-hints 打印一次性 WSL 安装命令，支持  | HEALTH ok; LIVE example.com content ok |
| `scripts/runtime/research_logged_browser.py` | Python 用户授权持久化浏览器读取 CLI（非匿名档） — 在本地已有持久化浏览器 profile 中打开用户授权页面，支持 --profile-dir、--proxy、--wait-ms、--click（可重复）、--click-wait-ms、--scroll-steps/--scroll-ms、--headed；仅驱动 profile 并保存可见文本与 SHA-256 回执，不读取/打印/持久化 cookie  | CLI_HELP |
| `scripts/runtime/research_markitdown.py` | Python Microsoft MarkItDown 文档转 Markdown CLI（隔离子进程） — 把本地 PDF/DOCX/PPTX/XLSX/HTML/CSV/JSON/TXT/XML 或单个 URL 转为 Markdown，写 schema=research-markitdown-v1 结果并可选 --output-dir 保存 document.markitdown.md；--health 校验 vendored markitdown 0.1.10 | HEALTH ok; offline txt ok |
| `scripts/runtime/research_mdream.py` | Python mdream（Rust 核心）HTML→Markdown 高速转换 CLI — 经随包 Node 与原生绑定调用 mdream，支持 URL 抓取或 --html 本地文件/'-' stdin，输出 --preset minimal|default、--format md|text 与 --json；主打 LLM token 效率与零系统 Node 依赖。 | OFFLINE timeout（--html 30s 超时，暂勿作为主链路） |
| `scripts/runtime/research_media_full_read.py` | Python 全量媒体取证 CLI（yt-dlp + ffprobe/ffmpeg + OCR + 视觉复核清单） — 按显式大小/时长上限下载公开视频或用 --local-file 重读已保留字节，抽取流元数据、代表帧、联系表、音频与字幕，输出 schema=research-media-full-read-v1 的 visual_review 路径清单与 complete=false；配合随包 Tesseract 5.5.3 做 OCR（eng+chi_sim，psm 6 | OFFLINE_TEST |
| `scripts/runtime/research_pdf_layout.py` | Python PDF 版面重建 CLI（Tm/TD 坐标行重组，仅行式 PDF） — 基于 research_pdf_text.py 的 CMap 解析，用 Tm/TD 文本矩阵按同 y 聚行、x 间距切分，试图把坐标排版的 PDF 还原为可读行；支持 --input URL/路径与 --json。 | OFFLINE_TEST |
| `scripts/runtime/research_pdf_text.py` | Python CID/Identity-H PDF 文本抽取 CLI（纯标准库） — 针对巨潮/财经与政策 PDF 的 /Encoding /Identity-H + /ToUnicode CMap + 十六进制 <0401>Tj 文本，用标准库解析 CMap 并映射 CID→UTF-16BE，输出 {ok,source,pages,chars,text,fonts,cmap_entries,extractor}；支持本地路径或 URL、-- | OFFLINE_TEST |
| `scripts/runtime/research_platform_search.py` | Python 社区平台公开搜索 CLI（29 平台，匿名 + 换路阶梯） — 对 29 个社区/电商/地图平台按 --platform/--query 做匿名公开搜索，区分 native_results/fallback/no_result/login 边界；保持各平台原客户端为首跳，仅在墙/5xx/传输错误时把同 URL 交给 research_fetch_shim.get_text，回执记录 route/fallback_via/ | LIVE |
| `scripts/runtime/research_public_browser.py` | Python 公开社媒页面浏览器桥接 CLI（平台主机白名单守卫） — 用外部 Node 浏览器脚本（可通过 --browser-script 或 RESEARCH_PUBLIC_BROWSER_SCRIPT 指定）读取 8 个公开社媒平台页面，支持 --platform、--url、--output-dir、--wait-ms、--scrolls、--text-limit、--timeout、--node、--reuse-ex | LIVE |
| `scripts/runtime/research_public_egress_route.py` | Python 公开 URL 直连/代理路由探测 CLI（匿名哈希回执） — 对公开 URL 分别尝试直连与调用方提供的匿名本地代理，比较 status/bytes/latency bucket/SHA-256 并选 selected_route；只持久化状态、字节数、延迟桶与哈希，代理端点本身仅存哈希不写明文；输出 schema=research-public-egress-route-v1。 | LIVE |
| `scripts/runtime/research_public_fetch_batch.py` | Python 公开 URL 批量抓取 CLI（纯标准库、哈希回执） — 读取 JSON 配置数组 [{name,url,headers?}]，逐条匿名 GET 并把正文、文本、index.json（fetched_at/status/final_url/content_type/bytes/sha256/text_chars）写入 --outdir；支持 --proxy/--timeout；实测 count=1, ok=1。 | OFFLINE_TEST |
| `scripts/runtime/research_public_index.py` | Python 共享库模块（无 argparse CLI；匿名 Agent Reach Exa 站点索引） — interpreter_path() 定位 agent-reach runtime Python 或 uv tool 解释器；search_provider(query,timeout,proxy) 调 WebChannel()._exa_search；search_index(domain,allowed_domains,query,timeout,pro | COMPILE only（无普通 CLI，模块/worker 协议） |
| `scripts/runtime/research_public_reader.py` | Python 公开页面第三方 Reader 读取 CLI（Jina + 匿名换路兜底） — --url/--output-dir 必填，通过 research_jina_reader.fetch_reader 从 Jina 公共镜像读取公开页并保留 Markdown 与 SHA-256 回执；两个官方端点均失败时再用 research_fetch_shim 做匿名直连/归档兜底，并在回执记录 transport / fallback.via；支持  | COMPILE only（本轮未 LIVE） |
| `scripts/runtime/research_rea_proxy_capture.py` | Python REA 浏览器场景代理 CDP 准备 CLI — 为 REA launch 模式补充显式代理：启动短生命周期 Edge（--proxy-server + 自选 CDP 端口 + 全新临时 profile），打开目标 URL 并输出 rea.capture_browser_scenario 所需 connect 参数；validate_proxy() 仅接受 http(s) 代理，find_edge() 定位 | COMPILE |
| `scripts/runtime/research_runtime.py` | Python 持久化研究调度器 CLI/状态机（SQLite，无网络抓取/凭据） — Durable research dispatcher：init/writer-preflight/writer-fallback/writer-setup/gap/enqueue/action-schema/begin/finish/uncertain/isolate-uncertain-read/quarantine-queued/note/commun | COMPILE |
| `scripts/runtime/research_scrapling.py` | Python Scrapling 0.5.1 可选隐身/Cloudflare 适配器 CLI（隔离 venv） — Scrapling 0.5.1：fast/js/stealth、--impersonate、--solve-cloudflare；隔离 venv 或 vendor runtime；无 --health 参数 | LIVE fast（vendor runtime 自动回退；本次实测 example.com text_chars=172） |
| `scripts/runtime/research_scrapling_gate.py` | Python Scrapling 全方法强制门禁 CLI（平台研究项完整性证明） — 对给定 item/url 依次跑 mcp_phase、runtime_phase、cli_phase，覆盖 Scrapling 0.5.1 全部方法类并记录 attempted/policy_skipped/not_applicable/error，写 scrapling-gate-manifest.json（method_count、statuses、mi | COMPILE |
| `scripts/runtime/research_scraptool.py` | Python scrapper-tool（curl-cffi TLS 指纹阶梯）适配器 CLI — 封装 vendored scrapper_tool 的 http.vendor_client 与 IMPERSONATE_LADDER，按 --timeout/--max-bytes 发起带 TLS 指纹轮换的抓取；--json 输出 body/vendor/hops，--no-ladder 仅用首个 vendor，--health 校验运行时就绪。 | HEALTH ok |
| `scripts/runtime/research_scrapy.py` | Python Scrapy 隔离子进程抓取适配器 CLI（单 URL + 有界同域跟随） — 在 vendor/runtime/scrapy/Lib/site-packages 的隔离子进程中运行通用 Spider，捕获每页 status/title/text/HTML 长度，支持 --max-pages、--timeout、--output-dir、--json、--health，并可通过 awr.py run scrapy 调用。 | HEALTH ok |
| `scripts/runtime/research_search_backends.py` | Python 18 后端网页搜索调度器 CLI + 库（纯标准库，失败原因分类） — 维护 ddg_lite/ddg_html/searxng/bing_cn/mojeek/brave/baidu/baidu_news/sogou/so360/yandex/google_news_rss/bing_news_rss/wiki_api/marginalia/hn_algolia/github_api/arxiv_api 共 18 个 provi | COMPILE |
| `scripts/runtime/research_social_search.py` | Python 社媒搜索规划 + 三个窄公开元数据 API 读取 CLI（SQLite 状态门控） — 提供 plan/filter-results/read-public 子命令：基于 SQLite 研究状态构建每平台搜索计划（--terms/--focus/--stage discovery|expand），按平台索引域过滤候选结果，并对 bilibili view API、youtube oembed、x oembed 做单次匿名元数据读取，输出 soc | COMPILE |
| `scripts/runtime/research_upstream_cli.py` | Python 上游原生 CLI 透传桥接 CLI — 不重实现适配逻辑，直接把参数原样传给 vendored 上游控制台入口：scrapy、markitdown、scrapling、browser-use、crawl4ai（crwl）、crawlee；--list 列出可用工具；stdin/stdout/stderr 继承，退出码即上游进程退出码；别名 browser_use/browseruse/crwl/s | COMPILE |
| `scripts/runtime/research_video_ytdlp.py` | Python yt-dlp 视频搜索/下载与公开帖元数据读取 CLI（有界回退） — 搜索或下载 YouTube/Bilibili 视频，读取 TikTok/Instagram/Douyin 公开帖元数据，并接受 Facebook 公开视频/reel/watch URL 作为有界媒体读取；支持 --mode、--platform、--url、--search-query、--limit、--quality、--max-filesize、--m | COMPILE only（本轮未 LIVE） |

> 完整每脚本字段（正确用法、边界、依赖、建议组合、原始回执路径）见 [`groups/H_runtime.md`](groups/H_runtime.md)。
