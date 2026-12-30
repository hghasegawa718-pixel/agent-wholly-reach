# 通用爬虫工具矩阵（DRL / AWR；自包含 7 工具版，2026-12-30）

> 机器可读版本见 [`crawler-toolchain.json`](./crawler-toolchain.json)。本文件与 AWR 副本同步。
>
> 准入原则：运行所需代码与二进制随 skill 分发，用 Python/Node 直接调用或只做本机 HTTP；**不接受** Docker、WSL2、运行时 `pip/npm/git` 安装、联网下载大模型、依赖系统碰巧装好的第三方 CLI 或付费/API-key 服务。harness 的联网/读写/子进程能力不算额外运行时依赖。

## 1. 保留的 7 个通用工具

| # | 工具 | 随包运行层 | 适配器 | 能力/边界 |
|---|---|---|---|---|
| 1 | Crawl4AI 0.9.6 | `vendor/runtime/crawl4ai` + `vendor/browser/chromium` + `vendor/pw-browsers` | `scripts/runtime/research_crawl4ai.py` | JS 渲染→Markdown；CDP 模式；抽取本身无需 LLM key |
| 2 | Crawlee 4.0.2 | `vendor/node/crawlee`；Node 优先用 `vendor/**/node.exe`（playwright/patchright driver 随包） | `research_crawlee.py` + `research_crawlee_runner.mjs` | CheerioCrawler 静态 HTML/同域限量；不执行 JS |
| 3 | Scrapy 2.20.0 | `vendor/runtime/scrapy/Lib/site-packages` | `research_scrapy.py` | 隔离子进程静态 Spider/同域限量；不执行 JS |
| 4 | MarkItDown 0.1.10 | `vendor/runtime/markitdown/Lib/site-packages` | `research_markitdown.py`；`research_deep_doc.py` 优先加载 | 本地文档/URL→Markdown；不是 JS 浏览器 |
| 5 | Scrapling 0.5.1 | `vendor/runtime/scrapling`（含 patchright/playwright driver） | `research_scrapling.py` | `--mode fast` 等由随包 runtime 自动回退；不把 fast 冒充 JS；可选外部 `SCRAPLING_PYTHON` 不是支持前提 |
| 6 | AutoScraper 1.1.14 | `vendor/runtime/autoscraper/Lib/site-packages`，依赖复用 `runtime/extract` | `research_autoscraper.py` | 需 `--wanted` 样本或模型；静态 HTML |
| 7 | curl-impersonate 2.5.0 | `vendor/tools/curl-impersonate/curl-impersonate.exe` + wrappers | `research_curl_impersonate.py` | 裸 TLS/HTTP2 指纹梯子；无 JS；Windows x86_64 |

第三方许可证保留在各自 runtime dist-info / `vendor/upstream/<repo>/LICENSE`；上游克隆只是源码对照，不被运行进程导入。

## 2. 已移除的非自包含项（2026-12-30）

| 移除项 | 原因 |
|---|---|
| Firecrawl 自托管栈：`firecrawl_local_stack.py`、`research_firecrawl.py`、`vendor/upstream/firecrawl`、`vendor/deploy/firecrawl` | 依赖 Docker Desktop+Compose+5 个外部 image/容器与宿主代理；不是默认抓取链 |
| Lightpanda：`research_lightpanda.py`、`vendor/browser/lightpanda` | 依赖 WSL2 发行版执行 Linux ELF |
| Camoufox 适配器：`research_camoufox.py` | 浏览器本体不在包内，`--install` 需联网下载约 2.4GB，且旧审计实测页面挂起；仅移除适配器，Crawl4AI vendored 依赖闭包里的 `camoufox`/`camoucore` Python 包保留 |
| gallery-dl：`research_gallery_dl.py`、AWR `gallery_dl_meta` 渠道 | 包内并无 `gallery_dl`，源码依赖系统 `gallery-dl` 或另行 pip 安装 |
| browser-use 上游源码残骸：`vendor/upstream/browser-use` | 适配器此前因需 LLM key 已删，只清残留源码 |
| `setup_crawler_runtimes.py --install` 及 git/pip/npm/下载代码 | 只保留离线只读自检；工具从 8 降为 7 |

`research_generic_article.py` 的 Firecrawl 可选分支、AWR `firecrawl`/`firecrawl_stack` 路由、`url_router` 的 firecrawl bucket 均已一并删除。历史 `_adapter-audit` 回执保留作历史证据，不再代表当前可用工具。

## 3. 调用速查

```bash
python scripts/setup_crawler_runtimes.py --check --json   # 7/7 OK，纯离线，无安装动作

python scripts/runtime/research_crawl4ai.py --health
python scripts/runtime/research_crawl4ai.py <url> --json --output-dir out
python scripts/runtime/research_crawlee.py --health
python scripts/runtime/research_crawlee.py <url> --max-pages 2 --json
python scripts/runtime/research_scrapy.py --health
python scripts/runtime/research_scrapy.py <url> --max-pages 2 --json --output-dir out
python scripts/runtime/research_markitdown.py --health
python scripts/runtime/research_markitdown.py --file report.pdf --json --output-dir out
python scripts/runtime/research_scrapling.py --url <url> --output-dir out --mode fast
python scripts/runtime/research_autoscraper.py --url <url> --wanted "Example Domain" --json
python scripts/runtime/research_curl_impersonate.py --health
python scripts/runtime/research_curl_impersonate.py "<url>" --profile chrome136 --json

# 上游自带 CLI 的隔离子进程透传（仅随包工具）
python scripts/runtime/research_upstream_cli.py --list
```

AWR `run` 只保留 `crawl4ai`、`crawlee`、`scrapy`、`markitdown`、`autoscraper`、`curl_impersonate`、`upstream_cli` 等可用别名；Firecrawl 两别名已删除。

## 4. 选择顺序

1. **轻量 HTTP**：`research_fetch_shim.py` / `research_fetch_fallback.py` / `research_extract.py`；harness 自带 `web_search`/`web_fetch` 可用时优先利用。
2. **TLS/HTTP2 指纹**：`research_scraptool.py`（curl_cffi）→ `research_curl_impersonate.py` → `research_scrapling.py --mode fast`。
3. **JS/无头浏览器**：`research_browser_render.py` → `research_crawl4ai.py` → `research_scrapling.py --mode js/stealth`；CloakBrowser 使用 skill 随包 `assets/agent-reach` 安装的本地 runtime（本轮未删除）。
4. **静态结构化**：`research_autoscraper.py`、`research_scrapy.py`、`research_crawlee.py`。
5. **文档**：`research_markitdown.py`；CID PDF 用纯标准库 `research_pdf_text.py`/`research_pdf_layout.py`。
6. **视频/音频**：`research_video_ytdlp.py`、`research_media_full_read.py` 使用 `assets/runtime-tools` 与 `assets/agent-reach/runtime-tools` 内随包的 yt-dlp/ASR/OCR/ffmpeg 归档；下载/抽帧只是材料，`complete=false`，必须视觉/听觉复核。

`--health`/`--check` 只证明 runtime 就绪，不证明目标页面或平台可读。第三方索引/Reader/镜像只能作为 marked fallback，不能冒充原生取证。
