# 通用爬虫工具矩阵（DRL / AWR 通用；2026-12-26 整理，2026-12-27 当前审计补充）

> 机器可读版本（工具→上游 commit→runtime→adapter→上游入口覆盖状态）见 [`crawler-toolchain.json`](./crawler-toolchain.json)。
>
> 本文件是 DRL 与 AWR 共用参考。`vendor/` 为本地运行时（gitignored，随 Release/本地安装分发）；适配器在 `scripts/runtime/`（tracked，`sync_roots.py` 同步到两个 skill）。上游源码浅克隆在 `vendor/upstream/<repo>`，只作源码对照与部署参考，**不**直接导入主进程。

## 1. 本次整理前插件已有的通用抓取/提取/反爬层

| 层 | 已有工具（适配器/运行时） | 说明 |
|---|---|---|
| 纯 HTTP/HTML 提取 | `research_fetch_shim.py`、`research_extract.py`（trafilatura + readability）、`research_generic_article.py`、`research_mdream.py`（mdream 2.2.1 Node→Markdown） | 轻量静态页；不执行 JS |
| TLS/HTTP 指纹模拟 | `research_scraptool.py`（scrapper-tool 4.7.1 / curl_cffi 0.17.x 指纹梯子） | HTTP 层，无 JS |
| 浏览器抓取/渲染 | `research_crawl4ai.py`（crawl4ai 0.9.6 + patchright + Chromium）、`research_browser_render.py`、`research_camoufox.py`（可选安装）、`research_lightpanda.py`（WSL）、`research_browser_use.py`（browser-use 1.0.12，LLM key 可选/必需视任务） | 执行 JS；各有环境前置 |
| 反爬/隐身 | `research_scrapling.py`（Scrapling 0.5.1，可选 venv）、`research_cloakbrowser.py`（CloakBrowser venv）、`research_browser_use.py`、`research_cloakbrowser` 等 | 先看 `--health`/环境；不是所有都零配置可用 |
| 文档转换 | `research_deep_doc.py` 的 `markitdown_view`（此前只做可选 import，依赖全局包） | 本次接入 vendored MarkItDown |
| 托管/自建服务客户端 | `scripts/adapters/misc/research_firecrawl.py`（`/v2/scrape` REST 客户端，默认 `http://127.0.0.1:3002`）+ `firecrawl_local_stack.py` | 本地 Docker 自托管栈可一键启停（预构建镜像，仅绑定127.0.0.1） |
| 社交平台专用 | `scripts/adapters/<平台>/research_*.py`（B站 WBI、贴吧 aiotieba、Niconico、YouTube、知乎、小红书、微博…） | 不属于通用爬虫，平台规则优先 |

## 2. 9 个网页爬虫项目的整合结果（全部已 pull + 去重接入）

| # | 截图项目（GitHub） | 源码克隆 commit | 本地运行时/二进制 | 适配器/入口 | 状态与边界 |
|---|---|---|---|---|---|
| 1 | firecrawl/firecrawl（AGPL-3.0） | `f9f78beab42ab2d645514b072b978137822a5146` | 源码 `vendor/upstream/firecrawl`；**本地 Docker 自托管**：`firecrawl_local_stack.py --start`（预构建 GHCR 镜像 + 本地代理配置；已实测 `/v2/scrape` 成功） | `scripts/adapters/misc/research_firecrawl.py` → `awr.py run firecrawl --health` / `--url ... --output-dir ...` | 已有 REST 客户端；本次补 `--health`+源码克隆。服务未启动时 health 返回 `ok:false` 与启动提示；不把源码当运行库 |
| 2 | unclecode/crawl4ai（Apache-2.0） | `ae5bf8403c68688cd2893b5890d32d4dda7cfb19`（upstream 0.9.7） | 已装 `vendor/runtime/crawl4ai` + `runtime/extract`（crawl4ai 0.9.6，patchright/Chromium） | `research_crawl4ai.py`、`research_browser_use.py` | **已存在**，复用既有 runtime；本次只克隆 upstream 源码作对照，避免重复安装 |
| 3 | browser-use/browser-use（MIT） | `9eee74e3a830a59669f2e5a0cb1212a02389196d` | 已装 1.0.12 于 `vendor/runtime/crawl4ai`；Chromium 已有 | `research_browser_use.py` | **已存在**；`--health` 可见 `llm_ready`，无 LLM key 时任务需 key（`OPENAI_API_KEY`/`ANTHROPIC_API_KEY`/`GOOGLE_API_KEY` 或 `--api-key`） |
| 4 | apify/crawlee（Apache-2.0） | `81539a7ade3174a7101273198fc6b5ebf79b92e4` | `vendor/node/crawlee`（crawlee 4.0.2，CheerioCrawler；Node ≥22.15） | `research_crawlee.py` + `research_crawlee_runner.mjs` | **新增**；HTTP/HTML + 同域爬取；无浏览器/JS 执行（CheerioCrawler），不冒充 Playwright/Puppeteer |
| 5 | scrapy/scrapy（BSD-3-Clause） | `5a327c210739f002b1ab422f1d1a4b332df826a3` | `vendor/runtime/scrapy/Lib/site-packages`（Scrapy 2.20.0，隔离运行时） | `research_scrapy.py`（子进程 Spider） | **新增**；静态 HTML/HTTP，支持 `--max-pages` 同域限额；不执行 JS |
| 6 | microsoft/markitdown（MIT） | `3ad018d01cdd2227f8e0942c18b199df547503b5` | `vendor/runtime/markitdown/Lib/site-packages`（markitdown 0.1.10 + docx/pptx/xlsx/pdf/outlook） | `research_markitdown.py`；`research_deep_doc.py` 已优先加载该 runtime | **新增**；本地文档/URL → Markdown；非 JS 浏览器；URL转换受 MarkItDown 自身抓取能力限制 |
| 7 | D4Vinci/Scrapling（BSD-3-Clause） | `5ada7ab81b4e82423b78b95f71a716182730f8b8`（upstream 0.5.4） | 已装 `vendor/runtime/scrapling` 0.5.1（+patchright/playwright） | `research_scrapling.py` | **已存在**；复用既有 runtime，源码只作对照；stealth/Cloudflare可选、较慢 |
| 8 | alirezamika/autoscraper（MIT） | `68a818158c673bf320a8569da10a8b979c1d23fe` | `vendor/runtime/autoscraper/Lib/site-packages`（1.1.14；deps 复用 runtime/extract） | `research_autoscraper.py` | **新增**；需样本（`--wanted`）或已保存模型（`--model-in`）；静态 HTML，不执行 JS |
| 9 | lwthiker/curl-impersonate（MIT） | `822dbefe42e077fb9f3f16eaf0eca24944e5aadc`（v0.6.x 源码） | `vendor/tools/curl-impersonate`（curl-impersonate.exe 2.5.0 + `curl_chrome*.bat`；Windows 二进制来自维护 fork `lexiforest/curl-impersonate` v2.5.0，因 lwthiker release 无 win 资产） | `research_curl_impersonate.py` | **新增**；Raw TLS/HTTP2 指纹模拟；无 JS；URL 通过临时 curl config 传入避免 `&` 被 cmd 解释；`--profile` 可选 `chrome136` 等 |

> 上游源码目录：`vendor/upstream/{firecrawl,crawl4ai,browser-use,crawlee,scrapy,markitdown,Scrapling,autoscraper,curl-impersonate}`。`vendor/upstream/*` 全部为 `--depth 1` 克隆；完整 commit 可在各自 `git rev-parse HEAD` 复核。AWR 本地通过目录 junction 复用 DRL 的新增 vendor 子目录（upstream/tools/新 runtime/node/crawlee），不重复占盘；独立打包时需把对应 vendor 一并打包或运行 provisioning。

## 3. 适配器与调用速查（DRL 根或 `python awr.py run <name>`）

```bash
# 1 firecrawl（本地 Docker 服务：先启动，再探测/抓取）
python scripts/runtime/firecrawl_local_stack.py --start
python scripts/adapters/misc/research_firecrawl.py --health
python scripts/adapters/misc/research_firecrawl.py --url https://example.com --output-dir out --base http://127.0.0.1:3002
# 2 crawl4ai / 3 browser-use / 7 Scrapling（既有）
python scripts/runtime/research_crawl4ai.py https://example.com --json
python scripts/runtime/research_browser_use.py --health
# Scrapling 既有适配器无 --health 参数；用 --url/--output-dir 运行，或按 docstring 设置 SCRAPLING_PYTHON venv 后测试真实页面
# 4 Crawlee（CheerioCrawler）
python scripts/runtime/research_crawlee.py --health
python scripts/runtime/research_crawlee.py https://example.com --max-pages 2 --json --output-dir out
# 5 Scrapy
python scripts/runtime/research_scrapy.py --health
python scripts/runtime/research_scrapy.py https://example.com --max-pages 2 --json --output-dir out
# 6 MarkItDown
python scripts/runtime/research_markitdown.py --health
python scripts/runtime/research_markitdown.py --file report.pdf --output-dir out --json
python scripts/runtime/research_markitdown.py --url https://example.com --json
# 8 AutoScraper
python scripts/runtime/research_autoscraper.py --health
python scripts/runtime/research_autoscraper.py --url https://example.com --wanted "Example Domain" --json
# 9 curl-impersonate
python scripts/runtime/research_curl_impersonate.py --health
python scripts/runtime/research_curl_impersonate.py "https://example.com/?a=1&b=2" --profile chrome136 --json
```

AWR 同源脚本（同步后）：

```bash
python awr.py run crawlee https://example.com --json
python awr.py run scrapy https://example.com --json
python awr.py run markitdown --file report.pdf --output-dir out --json
python awr.py run autoscraper --url https://example.com --wanted "Example Domain" --json
python awr.py run curl_impersonate https://example.com --json
python awr.py run firecrawl_stack --start --json
python awr.py run firecrawl --health
```

（`awr.py run` 的 3.0 自带路由按名字发现 `scripts/**/research_<name>.py`；新适配器均放在同步的 scripts 目录，因此无需改 AWR registry 即可被 `run` 找到。）
### 3.1 上游原生 CLI 透传（不漏脚本，也不重写爬取逻辑）

除上述统一 adapter 外，上游自带的 console 入口也可原样调用（隔离 runtime，不重复实现）：

```bash
python scripts/runtime/research_upstream_cli.py --list
python scripts/runtime/research_upstream_cli.py scrapy --help
python scripts/runtime/research_upstream_cli.py markitdown --help
python scripts/runtime/research_upstream_cli.py scrapling --help
python scripts/runtime/research_upstream_cli.py browser-use --help
python scripts/runtime/research_upstream_cli.py crawl4ai --help
python scripts/runtime/research_upstream_cli.py crawlee --help
# AWR
python awr.py run upstream_cli crawl4ai --help
```

覆盖：Scrapy CLI、MarkItDown CLI、Scrapling CLI、browser-use CLI、Crawl4AI `crwl` CLI、Crawlee CLI（脚手架/运行）；Firecrawl 由本地 Docker stack helper + REST adapter 覆盖，AutoScraper 无 console 入口，curl-impersonate 全 wrapper/profile 已由 `research_curl_impersonate.py --profile` 支持。上游维护/云/MCP/SDK 类入口不重复包壳，覆盖账见 `crawler-toolchain.json`。

## 4. 工具分层与选择顺序（按需，不重复）

1. **静态/轻量**：`research_extract.py` / `research_mdream.py` / `research_fetch_shim.py`。
2. **HTTP 指纹/反爬**：`research_scraptool.py`（curl_cffi）→ `research_curl_impersonate.py`（真实浏览器 TLS/HTTP2 指纹；仅 HTTP）→ `research_firecrawl.py`（若有自建服务）。
3. **HTML 规则框架**：`research_autoscraper.py`（有样本文本时）、`research_scrapy.py` / `research_crawlee.py`（结构化规则、队列/同域限量、纯 HTML）。
4. **JS/浏览器/隐身**：`research_crawl4ai.py` → `research_scrapling.py` → `research_cloakbrowser.py` → `research_camoufox.py` / `research_lightpanda.py`（视环境）；`research_browser_use.py` 需 LLM 做交互任务。
5. **文档**：`research_markitdown.py`（文档转 Markdown）。
6. **平台专用适配器仍优先于通用层**（B站/贴吧/Niconico/YouTube 等）；通用层是补充广度与反爬网。

> 反复原则：同一个抓取任务优先选择最轻、可复核的一层；不要因为"都装了"就对所有页面跑浏览器/反爬；也不要把 `--health` 或静态 HTTP 成功冒充 JS 页面或登录后内容。第三方工具的许可证（AGPL-3.0 firecrawl、MIT/Apache/BSD 其余）保留在各自 `vendor/upstream/<repo>/LICENSE`。

> Firecrawl 本地自托管说明（本机实测）：Docker Desktop + `vendor/deploy/firecrawl` 由 `scripts/runtime/firecrawl_local_stack.py` 生成；在当前 fake-IP/TUN DNS 环境，脚本默认让容器经 `http://host.docker.internal:7890` 主机代理访问公网并设置 `ALLOW_LOCAL_WEBHOOKS=true`；API 仅绑定 `127.0.0.1:3002`。若你的网络不需要上游代理，`--proxy ""` 可关闭。

---

## 5. 2026-12-27 全量审计后的当前状态、整合顺序与防呆

> 逐脚本最新字段见 [`docs/adapter-audit/groups/H_runtime.md`](../docs/adapter-audit/groups/H_runtime.md) 与 [`docs/adapter-audit/RUNTIME_CRAWLER_GUIDE.md`](../docs/adapter-audit/RUNTIME_CRAWLER_GUIDE.md)。本节记录当前本机实际状态，不把旧版注释/历史回执当当前成功。

### 5.1 健康与实测快照

- `python -X utf8 scripts/setup_crawler_runtimes.py --check` → **9/9 OK**（firecrawl、crawl4ai、browser-use、crawlee、scrapy、markitdown、Scrapling、autoscraper、curl-impersonate 的 upstream/adapter/runtime/commit 均匹配）。
- **当前可用路径**：`research_cloakbrowser.py` LIVE example.com（text_chars=917，约 16s）；`research_crawl4ai.py --health` ok；`research_scrapling.py --mode fast` LIVE example.com ok（自动用 vendor runtime，text_chars=172）；`research_browser_render.py --check` ok + example.com live ok；`research_crawlee.py` health + example.com live ok；`research_scrapy.py --health` ok；`research_curl_impersonate.py` health + live ok；`research_scraptool.py --health` ok；`research_autoscraper.py` health + example.com 1 row；`research_markitdown.py` health + 离线 txt ok；`research_lightpanda.py` health + live content ok；`research_fetch_shim.py` example.com live ok；Firecrawl 本地栈 `/status` HTTP 200（127.0.0.1:3002）。
- **需条件/暂不可用**：`research_browser_use.py` health ok 但 `llm_ready=false`（需 OPENAI/ANTHROPIC/GOOGLE key，未付费）；`research_camoufox.py` package 在但 browser=null（`--install` 约 2.4GB，未执行）；`research_mdream.py` 离线 `--html` 30s timeout（先别放主链路）；`research_scrapling.py` 的 `js/stealth/solve-cloudflare` 本次仅 fast 为 LIVE，其余未冒充。
- **本轮修复**：`research_fetch_fallback.py` 补 `import os`，`--no-proxy-retry` 不再 NameError（example.com 200/171 chars；pytest 19 passed）；`research_browser_render.py` 补 `--json` 兼容参数（`--check --json` 与 `URL --json` 复测 ok）。已同步 DRL/AWR。

### 5.2 最短组合（按实际能力整合）

1. 静态页：`research_fetch_shim.py URL --want text --json`（direct 成功）→ `research_extract.py` 清洗；不要为静态页直接上隐身浏览器。
2. TLS/HTTP2 指纹（无 JS）：`research_scraptool.py` → `research_curl_impersonate.py --profile ...` → `research_scrapling.py --mode fast`。
3. JS 渲染：`research_browser_render.py --check` → `URL --wait-ms 1500 --json` → `research_crawl4ai.py URL --json`（Markdown）→ `research_scrapling.py --mode js/stealth` → `research_cloakbrowser.py --url ... --output-dir ...`；一层失败再升一层，保留 via/attempts。
4. 静态结构化/同域限额：`research_scrapy.py URL --max-pages N --json` 或 `research_crawlee.py URL --max-pages N --json`；需 JS 再换浏览器档。
5. 文档：`research_markitdown.py --file ... --output-dir ... --json`；CID 文本 PDF 用 `research_pdf_text.py`/`research_pdf_layout.py`；扫描件/密集表格另做视觉/OCR，不硬说成功。
6. 诊断出口：`research_egress.py --detect` / `--url URL` → `research_egress_probe.py --target name=URL` → `research_egress_boundary.py`；传输层失败才换出口，HTTP 403/429 不是“本机不可达”。
7. 视频：`research_media_full_read.py`/`research_video_ytdlp.py` 产帧/音轨/OCR 只是材料，complete=false，必须视觉/听觉复核。

### 5.3 本轮发现的调用坑（README/guide 已同步）

- `--health`/`--check`/`--list` 不是通用参数：`research_scrapling.py` 无 `--health`；`research_upstream_cli.py` 只有 `--list`；`research_fetch_fallback.py` 无 `--health`；先 `--help`。
- `research_cloakbrowser.py` **没有 `--json`**，结果写 `--output-dir` 内 JSON；`research_browser_render.py` 已补兼容 `--json`。
- `research_camoufox.py --health` exit 1 是浏览器本体未安装（browser=null），不是平台封禁；`research_browser_use.py --health ok` 但 `llm_ready=false` 时不能跑任务。
- `research_markitdown.py` 不是 JS 浏览器；`research_mdream.py` 离线 timeout 前应优先 `research_extract.py`/`research_markitdown.py`。
- **平台视频媒体适配器路径修复**：12 个 `scripts/adapters/*/research_*media*.py` 的 READER 原指向不存在的同目录 `research_media_full_read.py`；统一改为 `_ROOT / "runtime" / "research_media_full_read.py"` 并同步 AWR；修复后 Instagram video media 实测 `status=ok, bytes=4,225,980, frames=2, visual_review_paths=3`。
- `research_public_index.py` 无 argparse CLI（模块 `search_index(...)`/内部 worker）；不要当普通命令；`research_public_reader.py` 本轮仅 COMPILE，当次使用需再跑存回执。

