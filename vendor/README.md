# vendor 依赖关系图（DRL / AWR 自包含版；2026-12-30 清理）

> 本文件是 vendor 结构的权威说明。运行期只使用随 skill 分发的 Python 包、Node 包与二进制；**不要求 Docker、WSL2、系统 Node、系统 gallery-dl、联网拉镜像或运行时安装**。工具清单见 [references/crawler-toolchain.md](../references/crawler-toolchain.md)。

## 一、目录（清理后的运行结构）

```
vendor/
├── runtime/                        Python 运行时（放进 sys.path 或隔离子进程）
│   ├── crawl4ai/Lib/site-packages/ Crawl4AI 0.9.6 + scrapper-tool 4.7.1 等依赖闭包
│   │                               （含 patchright、litellm 等；未使用的 browser-use/camoufox 仅可能作为传递依赖存在，不是活跃适配器）
│   ├── extract/Lib/site-packages/  trafilatura + markdown-this + readability 等
│   ├── scrapling/                 Scrapling 0.5.1 + playwright/patchright driver（含随包 node.exe）
│   ├── scrapy/Lib/site-packages/  Scrapy 2.20.0 隔离运行时
│   ├── markitdown/Lib/site-packages/ MarkItDown 0.1.10 + docx/pptx/xlsx/pdf/outlook
│   ├── autoscraper/Lib/site-packages/ AutoScraper 1.1.14（复用 extract 依赖）
│   └── osint/                     sherlock/maigret/holehe/openosint 等 OSINT runtime
├── browser/
│   └── chromium/                  Chromium（chrome.exe）供 Crawl4AI/浏览器档使用
├── node/
│   ├── mdream/package/            mdream 2.2.1 + win32-x64-msvc native binding
│   └── crawlee/                   Crawlee 4.0.2（CheerioCrawler）；复用 vendor 内 playwright driver 的 node.exe
├── tools/
│   └── curl-impersonate/          curl-impersonate 2.5.0 win x86_64 + curl_chrome*.bat
├── pw-browsers/                   playwright/patchright 布局 junction（适配器首跑自建）
└── upstream/                      可选源码对照（不直接导入；见下）
```

**2026-12-30 已删除**：`browser/lightpanda/`（WSL2 ELF）、`deploy/firecrawl/`（Docker Compose）、`upstream/firecrawl/`、`upstream/browser-use/`（已废弃源码残骸）。对应适配器与安装模式同步移除，见 crawler-toolchain 文档。

## 二、适配器 ↔ vendor 依赖矩阵

| 适配器（scripts/runtime/） | 运行依赖（全部随 skill） | 备注 |
|---|---|---|
| `research_extract.py` | runtime/extract | 纯 Python 正文提取 |
| `research_mdream.py` | node/mdream + vendor 内 node.exe | 不依赖系统 Node；旧审计曾超时，使用前实测 |
| `research_scraptool.py` | runtime/crawl4ai + extract + scrapling | curl_cffi TLS 指纹梯子 |
| `research_crawl4ai.py` | runtime/crawl4ai + browser/chromium + pw-browsers | CDP JS 渲染→Markdown，无需 LLM key |
| `research_scrapling.py` | runtime/scrapling（自动回退） | fast/js 等由随包 runtime；不要求外部 venv |
| `research_browser_render.py` | runtime/scrapling/crawl4ai 中 Playwright/Patchright + chromium | 无头浏览器 |
| `research_scrapy.py` | runtime/scrapy | 隔离 Spider；静态 HTML |
| `research_crawlee.py` + runner | node/crawlee + vendor node.exe | CheerioCrawler；静态 HTML |
| `research_markitdown.py` | runtime/markitdown | 文档→Markdown；非 JS 浏览器 |
| `research_autoscraper.py` | runtime/autoscraper + runtime/extract | 需样本/模型 |
| `research_curl_impersonate.py` | tools/curl-impersonate | 原生 curl 指纹；无 JS |
| `research_media_full_read.py` / `research_video_ytdlp.py` | `assets/runtime-tools/{yt-dlp.exe,asr,ocr}` + `assets/agent-reach/runtime-tools` 内随包归档 | 不依赖系统 ffmpeg/ASR；OCR/ASR 只作辅助，`complete=false` |
| `research_cloakbrowser.py` | skill `assets/agent-reach/` 自带 wheelhouse 与浏览器归档；`research_agent_reach_setup.py` 用 `--no-index` 离线安装并解包自带浏览器到 `~/.agent-reach/tools/cloakbrowser/venv` | 不要求系统预装；适配器默认查同一路径，`CLOAKBROWSER_PYTHON` 可覆盖 |

已移除：Firecrawl（Docker）、Lightpanda（WSL2）、Camoufox 适配器（外部 2.4GB 下载）、gallery-dl（系统可执行文件）、browser-use（LLM key）。Crawl4AI 传递依赖目录内的包不删除，也不注册为独立能力。

## 三、sys.path / 浏览器契约

1. 适配器自行把随包 runtime 加入 `sys.path` 或隔离子进程 `PYTHONPATH`；主进程无需全局安装。
2. `runtime/crawl4ai` 与 `runtime/scrapling` 各自封装 patchright/playwright，不要互相覆盖版本；新适配器先测导入隔离。
3. Chromium 解析顺序：本 skill `vendor/browser/chromium` → 兄弟 skill 的 path（共享部署时）；单装 AWR 时随包复制或 junction。
4. Crawl4AI 用 `subprocess` 启 chromium `--remote-debugging-port` → `/json/version` → `mode=cdp`，不用 headless-shell。`pw-browsers` junction 缺失时由适配器重建。
5. Node 包调用优先随包 `node.exe`；不要假设系统 PATH 有 Node/npm。

## 四、2026-12-30 精简与历史

- 删除 Firecrawl 上游源码 36.2 MiB、Lightpanda 74.2 MiB、browser-use 源码 4.6 MiB、deploy/firecrawl 生成物；删除 5 个非自包含适配器脚本及 Firecrawl generic/查询路由。
- `scripts/setup_crawler_runtimes.py` 仅做离线 7/7 自检，不再提供 `--install`；不下载、不 clone、不调 pip/npm/git。
- **未删除** `runtime/crawl4ai` 依赖闭包中的 camoufox/camoucore 等第三方包，也未动 `%LOCALAPPDATA%` 用户缓存或 Docker 外部资产。
- 历史精简记录（2026-12-14 去重、移 archive 等）保留在 git 历史及 `_adapter-audit`，不再把旧 `browser-use`/`lightpanda`/`camoufox` 当活跃工具。

## 五、维护规则

1. 新运行层必须随发布包自包含；不得新增 Docker/WSL/系统服务/外部大文件下载作为运行时前提。
2. 纯 Python → `runtime/<name>/Lib/site-packages`；浏览器 → `browser/<name>`；JS → `node/<name>`；独立 CLI → `tools/<name>`。
3. 适配器提供 `--health`、`--json`，缺依赖时明确报 `NEED_SETUP`，不得自动联网安装。
4. AWR/DRL 共有适配器必须同时维护；改完运行 `python scripts/sync_roots.py --check`、`setup_crawler_runtimes.py --check --json` 与相关 pytest。
5. 上游 `vendor/upstream/<name>`（清理后 crawl4ai/crawlee/scrapy/markitdown/Scrapling/autoscraper/curl-impersonate）仅供源码对照/许可证，不是运行依赖，也不是安装目标。
