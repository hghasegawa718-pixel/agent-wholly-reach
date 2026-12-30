# 爬虫 / 浏览器 / 抓取运行时指南（自包含版；2026-12-30 清理后）

> 适用 DRL/AWR `scripts/runtime/`。本页取代 2026-12-27 版中 Firecrawl/Lightpanda/Camoufox 的推荐。旧实测回执仍在 `_adapter-audit/receipts/`，属于历史证据；本页只列当前仍随 skill 分发的路径。历史逐脚本字段见 `groups/H_runtime.md`（该文件是旧快照，已删除脚本的条目不再有效）。

## 0. 当前规则与自检

- 只用随 skill 的 Python/Node runtime、二进制、wheel、模型，或 harness 工具/网络；运行期不安装、不拉镜像、不依赖 Docker/WSL/系统第三方 CLI。
- `python scripts/setup_crawler_runtimes.py --check --json` → 预期 **7/7 OK**，`mode=offline-check-only`，无 git/pip/npm/网络动作。
- 当前 7 工具：Crawl4AI、Crawlee、Scrapy、MarkItDown、Scrapling、AutoScraper、curl-impersonate。详细令牌/命令见 [references/crawler-toolchain.md](../../references/crawler-toolchain.md)。
- **已移除**：Firecrawl 自托管栈（Docker）、Lightpanda（WSL2）、Camoufox 适配器（外部 2.4GB 下载、旧实测挂起）、gallery-dl（声称 vendored 实为系统可执行文件）。generic_article 的 Firecrawl 分支、AWR firecrawl 别名/url router、setup installer 一并移除。Crawl4AI runtime 包闭包内的第三方 camoufox/camoucore 保留。

## 1. 按需求选层（保留的工具）

| 需求 | 首选/备选 | 边界 |
|---|---|---|
| 静态网页正文 | `research_fetch_shim.py`、`research_fetch_fallback.py`、`research_extract.py`、harness `web_fetch` | direct/jina/wayback 等 `via` 必须保留；第三方 Reader 只是 fallback |
| LLM 友好 Markdown | `research_mdream.py`、`research_markitdown.py` | mdream 曾超时，使用前实测；MarkItDown 不做 JS |
| TLS/HTTP2 指纹 | `research_scraptool.py` → `research_curl_impersonate.py` → `research_scrapling.py --mode fast` | 三者均不执行 JS |
| 普通无头 JS 渲染 | `research_browser_render.py` → `research_crawl4ai.py` → `research_scrapling.py --mode js/stealth` | 随包 Chromium/runtime；必须验证实际正文，不信 exit=0 |
| 隐身 Chromium（可选） | `research_cloakbrowser.py` | 仅当随包 `assets/agent-reach` 本地 runtime 已就绪；结果是匿名、非全站保证 |
| 静态结构化/同域限量 | `research_scrapy.py`、`research_crawlee.py` | Cheerio/Spider，不执行 JS；`--max-pages` 有界 |
| 样本学习字段 | `research_autoscraper.py --wanted ...` | 必须有样本/模型；页面需静态 HTML |
| 本地文档→Markdown | `research_markitdown.py --file ... --output-dir ... --json` | PDF 型文本亦可用纯标准库 `research_pdf_text.py`/`research_pdf_layout.py` |
| 视频/媒体取证 | `research_video_ytdlp.py`、`research_media_full_read.py`，平台视频媒体适配器 | 依随包 `assets/runtime-tools` 与 `assets/agent-reach/runtime-tools` 的 yt-dlp/ASR/OCR/ffmpeg 归档；产物 `complete=false`，必须视觉/听觉复核 |
| 搜索/索引/出口诊断 | `research_search_backends.py`、`research_platform_search.py`、`research_egress*.py`、`research_public_reader.py` | harness 搜索与平台原生优先；索引/Reader 标注 fallback，403 不是本机不可达 |

## 2. 最短链路

1. harness `web_search`/`web_fetch` 可用先用；平台页面按 DRL SKILL 先平台专用适配器。
2. 普通静态页：`research_fetch_shim.py URL --want text --json`；失败看 `via/attempts`，需要正文清洗再 `research_extract.py`。
3. 直接请求被 TLS 指纹拦：`research_scraptool.py` → `research_curl_impersonate.py --profile chrome136 --json` → `research_scrapling.py --mode fast`。
4. SPA/JS：`research_browser_render.py --check` → URL 渲染；需要 Markdown 用 `research_crawl4ai.py URL --json`；仅确需隐身且随包 runtime 可用时走 `research_cloakbrowser.py`。
5. 同域列表：`research_scrapy.py URL --max-pages 2 --json --output-dir out` 或 `research_crawlee.py URL --max-pages 2 --json`。
6. 文档：`research_markitdown.py --health` → `--file report.docx --output-dir out --json`；扫描件/密集表另做视觉复核，不硬说成功。
7. 媒体：先用随包 yt-dlp 下载有界原始媒体并留哈希/元数据，再抽帧/OCR/音轨 ASR；自动结果只作辅助，最终需逐帧看、独立听/核，`complete=false`。

## 3. AWR `run` 可用别名（保留）

`crawl4ai`、`crawlee`、`scrapy`、`markitdown`、`autoscraper`、`curl_impersonate`、`scrapling`、`cloakbrowser`、`scraptool`、`upstream_cli`。已删除 `firecrawl`、`firecrawl_stack`；AWR generic 路由不再有 firecrawl bucket，自动发现不再有 gallery_dl_meta。

## 4. 常见误判

- `--health`/`--check` 成功只说明 runtime 就绪，不代表目标页可读或 JS 已渲染；看正文 `chars/items/rows/complete/stop_reason`。
- `research_cloakbrowser.py` 没有 `--json`，结果写到 `--output-dir` 的内 JSON；`research_scrapling.py` 无 `--health`；先读各自 `--help`。
- `research_generic_article.py` 当前 fallback 为 Jina → Crawl4AI → Scrapling → nodriver；没有任何 Firecrawl/FIRECRAWL_URL 分支。
- README/上游源码目录中的 Dockerfile、旧回执、历史 experiments 只是历史材料，不是活跃运行要求；不要把第三方 vendored 源码文档当依赖。
- 公开只读、匿名优先；需要用户授权 profile 的工具按原边界使用，不能把授权结果自称匿名覆盖。
