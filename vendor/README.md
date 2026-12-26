# vendor 依赖关系图（两个 skill 通用）

> 2026-12-14 重组；2026-12-26 增补 9 工具网页爬虫栈。本文件是 vendor 目录的唯一权威说明——**改 vendor 结构必须先改这里**。完整清单/调用见 [references/crawler-toolchain.md](../references/crawler-toolchain.md)。

## 一、目录树

```
vendor/
├── runtime/                        Python 运行时（放进 sys.path 或隔离子进程）
│   ├── crawl4ai/Lib/site-packages/ 170 包：crawl4ai 0.9.6 + scrapper-tool 4.7.1
│   │                              + browser-use 1.0.12 + camoucat 0.5 的完整依赖闭包
│   │                              （numpy/pillow/pydantic/litellm/patchright/tiktoken…）
│   ├── extract/Lib/site-packages/  20 包：trafilatura 2.4 + markdown-this + readability
│   ├── scrapling/                 scrapling 0.5.1 本体 + playwright 1.64 + patchright
│   ├── scrapy/Lib/site-packages/  Scrapy 2.20.0 隔离运行时（Twisted/lxml/parsel 等，子进程）
│   ├── markitdown/Lib/site-packages/ MarkItDown 0.1.10 + docx/pptx/xlsx/pdf/outlook 转换依赖（子进程）
│   ├── autoscraper/Lib/site-packages/ AutoScraper 1.1.14（仅包，复用 extract 的 requests/bs4/lxml）
│   └── osint/                     sherlock + maigret + holehe + openosint（132 包，
│                                  16 工具 + MCP；适配器自动注入 bin/PYTHONPATH）
│                                  （顶层即 site-packages，无 Lib/ 包装）
├── browser/                       浏览器二进制
│   ├── chromium/                  Chromium 146（cloakbrowser 构建，chrome.exe 536MB）
│   ├── lightpanda/                lightpanda-linux-x86_64（74MB ELF，WSL2 执行）
│   └── camoucat/                  Camoufox Firefox（可选：research_camoufox.py --install）
├── node/
│   ├── mdream/package/            mdream 2.2.1（JS 包 + win32-x64-msvc native binding）
│   └── crawlee/                   Crawlee 4.0.2 npm 运行时（CheerioCrawler；Node ≥22.15）
├── tools/                         通用 CLI 二进制（2026-12-26）
│   └── curl-impersonate/          curl-impersonate 2.5.0 win x86_64 + curl_chrome*.bat
│                                  （Windows 二进制来自 lexiforest/curl-impersonate；源码克隆为 lwthiker）
├── deploy/firecrawl/              本地 Docker Compose 部署（firecrawl_local_stack.py 生成；仅 127.0.0.1:3002）
├── upstream/                      9 个网页爬取 GitHub 仓库的 --depth 1 源码对照（firecrawl/crawl4ai/
│                                  browser-use/crawlee/scrapy/markitdown/Scrapling/
│                                  autoscraper/curl-impersonate；不直接导入）
└── pw-browsers/                   playwright 布局 junction 层（crawl4ai 适配器首跑自建）
```

## 二、适配器 ↔ vendor 依赖矩阵

| 适配器（scripts/runtime/） | runtime/crawl4ai | runtime/extract | runtime/scrapling | browser/chromium | browser/lightpanda | node/mdream | 备注 |
|---|---|---|---|---|---|---|---|
| `research_extract.py` | — | ✅ | ✅(lxml) | — | — | — | 纯 Python 提取 |
| `research_mdream.py` | — | — | —(node) | — | — | ✅ | 用 vendor 内 node.exe |
| `research_scraptool.py` | ✅ | ✅ | ✅ | — | — | — | curl-cffi 指纹梯子 |
| `research_crawl4ai.py` | ✅ | ✅ | ✅ | ✅ | — | — | CDP 模式，patchright 引擎 |
| `research_browser_use.py` | ✅ | ✅ | ✅ | ✅ | — | — | 需 LLM key（NEED_SETUP 否则） |
| `research_camoufox.py` | ✅ | ✅ | ✅ | — | — | — | 浏览器本体按需 `--install` |
| `research_lightpanda.py` | — | — | — | — | ✅ | — | WSL2 + ELF |
| `research_scrapy.py` | — | — | — | — | — | runtime/scrapy | Scrapy 2.20.0 隔离 Spider，HTML/HTTP |
| `research_crawlee.py` (+`_runner.mjs`) | — | — | — | — | — | runtime/node/crawlee | crawlee 4.0.2 CheerioCrawler；Node ≥22.15 |
| `research_markitdown.py` | — | — | — | — | — | runtime/markitdown | MarkItDown 0.1.10 文档→Markdown；无 JS |
| `research_autoscraper.py` | — | ✅(deps) | — | — | — | runtime/autoscraper | AutoScraper 1.1.14 需样本/模型 |
| `research_curl_impersonate.py` | — | — | — | — | — | tools/curl-impersonate | curl-impersonate 2.5.0 CLI 指纹；仅 HTTP |

## 三、sys.path 契约（所有适配器必须遵守）

1. **顺序**：`runtime/crawl4ai` → `runtime/extract` → `runtime/scrapling` → `runtime/scrapling`（顶层）
2. **scrapling 特殊**：`vendor/runtime/scrapling` 直接加入（没有 `Lib/site-packages` 层）
3. **playwright/patchright 唯一性**：
   - `runtime/crawl4ai` 里**只有 patchright**（crawl4ai 0.9 默认引擎）
   - `runtime/scrapling` 里是 `playwright 1.64 + patchright`
   - **不要**在任一 runtime 里再放第二个 playwright（2026-12-14 删除了重复份，省 232MB）
4. **chromium 解析顺序**（adapters 内置）：本 skill `vendor/browser/chromium` → 兄弟 skill 的 `vendor/browser/chromium`（AWR 单装时走 fallback）

## 四、浏览器启动三条路径（按适配器）

| 适配器 | 引擎 | 启动方式 |
|---|---|---|
| crawl4ai | patchright | `subprocess` 启动 chromium `--headless=new --remote-debugging-port=<随机>` → 轮询 `/json/version` → CDP 连接（**不用 headless-shell**） |
| browser-use | patchright | `Browser(executable_path=chromium)` |
| camoufox | camoucat | `camoucat fetch` 下载到 `browser/camoucat`，`CAMOUCAT_PATH` 指向它 |
| lightpanda | WSL | `wsl -d <distro> -- /mnt/c/.../lightpanda fetch <url> --dump markdown`（冷启动自动重试一次） |

## 五、精简记录（2026-12-14）

| 动作 | 节省 |
|---|---|
| 删 crawl4ai-runtime 内重复 playwright（保留 patchright） | 232MB（两 skill 合计） |
| 删 AWR vendor/cloakbrowser-chromium（DRL fallback 接管） | 536MB |
| 删 __pycache__/.chm/包内 tests+docs | 492MB |
| live-receipts 证据压成 archive（移出 skill） | 2.8GB → 1.9GB zip |
| 删 scrapper-runtime（与 crawl4ai-runtime 同闭包重复） | 1.4GB |

## 六、加新工具的规则（防呆）

1. **先查 Windows/Py3.14 wheel**：`cp314-cp314-win_amd64` 优先；`cp314t`（free-threaded）**在标准解释器上加载会炸**（numpy 实测），只有纯 Python 包可以容忍
2. **依赖解析用 pip 闭包**：`pip install <pkg> --target <tmp> -i 清华镜像`（比手工剥洋葱快 10 倍；PyPI 官方源在本机 SSL 会间歇断流，脚本要带 8 次重试）
3. **放哪**：
   - 纯 Python 栈 → `runtime/<name>/Lib/site-packages`
   - 浏览器二进制 → `browser/<name>`
   - JS 包 → `node/<name>`
4. **适配器必须**：`--health`（JSON）+ `--json`（信封）+ NEED_SETUP 提示（缺依赖时给一条可复制的安装命令）
5. **同步 AWR**：适配器复制一份，runtime 目录复制一份（或 junction），`sync_roots.py --check` 必须 no drift
6. **hash 锁定测试**：改适配器内容会让 tests 里的 sha256 断言失效——跑测试拿 `- expected/+ actual` 对，写回测试常量


## 七、2026-12-26 网页爬虫栈增补（9 工具全覆盖）

- 上游克隆：`vendor/upstream/<name>` 共 10 个（见 [references/crawler-toolchain.md](../references/crawler-toolchain.md) 的 commit/license/状态表）。
- 新增适配器/服务脚本（均在 `scripts/runtime/`，由 `scripts/sync_roots.py` 同步到 AWR）：`research_scrapy.py`、`research_crawlee.py`+`research_crawlee_runner.mjs`、`research_markitdown.py`、`research_autoscraper.py`、`research_curl_impersonate.py`、`firecrawl_local_stack.py`；`research_deep_doc.py` 的 `markitdown_view` 已优先使用 vendored MarkItDown；既有 `research_firecrawl.py` 补 `--health`。
- 已存在并复用、不重复安装：crawl4ai（0.9.6）、browser-use（1.0.12）、Scrapling（0.5.1）、curl_cffi（经 scrapper-tool/`research_scraptool.py`）。Firecrawl 由 REST 客户端 `research_firecrawl.py` + `scripts/runtime/firecrawl_local_stack.py` 管理本地 Docker 栈；2026-12-26 已启动并实测 `/v2/scrape` 返回 `example.com` Markdown（958 chars）。
- AWR 本地新增 vendor 子目录用 junction 指向 DRL canonical（`upstream/`、`tools/`、`runtime/{scrapy,markitdown,autoscraper}`、`node/crawlee`），避免重复占盘；独立打包 AWR 时应复制这些目录或运行 `scripts/setup_crawler_runtimes.py --install`。
- 校验：`python scripts/setup_crawler_runtimes.py --check`（9/9 OK）。
- 上游完整 CLI 透传：`python scripts/runtime/research_upstream_cli.py --list`（Scrapy/MarkItDown/Scrapling/browser-use/Crawl4AI crwl/Crawlee CLI）。
