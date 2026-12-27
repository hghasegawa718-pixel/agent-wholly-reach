# 工具职责与调用顺序（2026-12-27 整理）

> 目标：先选对层，再谈反爬；**平台专用适配器优先，通用爬虫/隐身浏览器是后备，不是默认**。DRL 347 / AWR 333 脚本，runtime 42；无付费/API-key 脚本。

## 1. 职务分层（由轻到重）

| 职务 | 工具 | 什么时候用 | 不要用于 |
|---|---|---|---|
| 1. 平台专用适配器 | `scripts/adapters/<platform>/research_*.py`、`awr.py route/find/get`、B站 WBI、贴吧 aiotieba、小红书/Instagram/抖音/视频号专用适配器 | 目标平台已知：先用该平台原生公开 API/SSR/专用解析器；能用专用就不先用通用 | 不要拿通用搜索引擎/推荐流冒充平台原生结果；不要因为一次 0 评论/失败就判死（先看目标是否有公开数据） |
| 2. 公开 HTTP/正文解析 | `research_fetch_shim.py`、`research_fetch_fallback.py`、`research_extract.py`、`research_mdream.py`、`research_public_reader.py`、`research_jina_reader.py` | 静态 HTML / 公开文章 / 需要自动换路（direct→json_state→jina→wayback→cors→browser） | `research_fetch_fallback` 有阶梯；必须看 `via/attempts`，不能把 Reader/索引自称 direct |
| 3. TLS/HTTP2 指纹 | `research_scraptool.py`（curl-cffi 梯子）、`research_curl_impersonate.py`（真实 curl 指纹）、`research_scrapling.py --mode fast` | HTTP 层正常但平台按 TLS/HTTP2/UA 指纹拒绝；不需要 JS | 三者都不执行 JS；HTTP 200 薄页/挑战页不叫成功 |
| 4. 无头 JS 渲染 | `research_browser_render.py`（先 `--check`）、`research_crawl4ai.py` | SPA/需要 JS 执行后的可见正文/Markdown；Crawl4AI 面向 Markdown 抽取 | CloakBrowser 前的一档；不要对静态页/JSON/RSS/文档启动浏览器 |
| 5. 隐身浏览器 | **`research_cloakbrowser.py`**、`research_scrapling.py --mode js/stealth`、`research_camoufox.py`（当前 live 稳定性待查） | 平台专用适配器 + HTTP/TLS + 无头渲染均失败，且目标是公开页面、确实需要 stealth Chromium 指纹/强反爬渲染时；先用 `--check/health`，记录耗时约 16s/页和回执 | 默认/首选；静态页、JSON API、文档、批量抓取、登录墙/CAPTCHA、付费墙、已有专用适配器可用的页面；**不能承诺绕过所有反爬** |
| 6. 结构化批量 | `research_scrapy.py`、`research_crawlee.py`（+ runner） | 静态 HTML 的同域列表/规则爬取、需要 `--max-pages` 限额 | 不执行 JS；不替代单页平台适配器；不是全站无界抓取 |
| 7. 样本规则学习 | `research_autoscraper.py --wanted ...` | 已有样本值/模型，页面是静态 HTML | 不能无样本自动发现；SPA/改版后会失效 |
| 8. 文档/PDF/媒体 | `research_markitdown.py`、`research_pdf_text.py`/`research_pdf_layout.py`、`research_media_full_read.py`、`research_video_ytdlp.py` | 本地文档→Markdown；文本型 CID PDF；视频取证（帧/音轨/OCR 后必须视觉/听觉复核） | MarkItDown/AutoScraper 不是 JS 浏览器；视频 complete=false 不能当看完 |
| 9. 搜索/索引兜底 | `research_search_backends.py`、`research_platform_search.py`、`research_yahoo_index.py`（helper） | 原生搜索被登录墙/2483/-104 拦截时，仅做明确标注的公开索引发现；Yahoo 仅在 360 返回空时兜底 | 第三方索引不是原生搜索；保留 `source=yahoo_public_index`/`via`；不伪造成平台全量 |
| 10. 出口/诊断 | `research_egress.py`、`research_egress_probe.py`、`research_egress_boundary.py`、`research_public_egress_route.py` | 先区分本机不可达/代理/平台墙再重试 | HTTP 403/429 是平台判定，不是本机出口坏；不要用换出口掩盖登录墙 |

## 2. CloakBrowser 使用决策（硬规则）

**只有同时满足以下条件才调用 `research_cloakbrowser.py`：**
1. 已有该平台专用适配器已尝试并记录失败/不适用（`platform_adapter_attempt`）；
2. 普通 HTTP、TLS 指纹、无头 `research_browser_render.py`/`research_crawl4ai.py` 仍未得到可读正文（不是 0 评论样本误判）；
3. 目标是**公开页面**，且确实需要真实 Chromium 指纹/强反爬 JS 渲染（不是普通静态页/JSON/RSS/文档）；
4. 无登录/CAPTCHA/付费要求，且有预算等待（实测 example.com 约 16s，`text_chars=917`）；
5. 调用后保留 `--output-dir` 内 JSON、耗时、错误；并用 `via/attempts/fallback` 记录降级链。

**不要调用：**
- 已有平台专用适配器可直接取数；
- 纯静态 HTML（用 `research_extract`/`research_mdream`/`research_markitdown`）；
- 只需 HTTP TLS 指纹（先 `research_scraptool`/`research_curl_impersonate`）；
- 普通无头渲染就够（`research_browser_render`/`research_crawl4ai`）；
- 批量/全站/多页（用结构化爬虫或平台 API）；
- 登录墙、验证码、付费墙、个人隐私页；
- 单纯因为“想绕过”而不先查平台适配器/原生 API。

### 推荐命令与替代顺序
```powershell
# 0) 健康/前置：浏览器桥/通用运行时
python scripts/runtime/research_browser_render.py --check
python scripts/runtime/research_crawl4ai.py --health
python scripts/runtime/research_cloakbrowser.py --url https://example.com --output-dir out/cloak --wait-ms 3000 --timeout 90
```
- CloakBrowser **没有 `--json`**；读取 `out/cloak/*.json`/结果文件。
- 同层备选：`research_scrapling.py --url ... --output-dir ... --mode js|stealth [--solve-cloudflare]`；`research_camoufox.py` 目前 health ok（AppData 浏览器缓存）但 live example.com 曾停挂，需复核后再当主档。
- 平台专用 > 静态/HTTP > TLS 指纹 > 无头渲染 > **CloakBrowser/Scrapling stealth** > Camoufox（若可用）；每次升级记录前一层失败原因。

## 3. 当前健康/边界快照

- `python scripts/setup_crawler_runtimes.py --check` → **8/8 OK**（firecrawl、crawl4ai、crawlee、scrapy、markitdown、Scrapling、autoscraper、curl-impersonate）；browser-use 已因需 LLM key 删除。
- LIVE：CloakBrowser example.com；Crawl4AI health/live；Scrapling `--mode fast` example.com；browser_render example；mdream 小 HTML/URL；scrapy/crawlee/curl-impersonate/scraptool/autoscraper/markitdown/lightpanda 等见 `RUNTIME_CRAWLER_GUIDE.md`。
- 条件性：Camoufox health ok 但 live 曾挂起；`research_logged_browser.py`/`research_authorized_browser.py` 需用户授权 profile；Firecrawl 本地栈需 Docker；所有第三方索引/Reader/免费导出只能做 fallback 并明确标注。
- 全量审计/平台实测：`docs/adapter-audit/{README,CAPABILITY_MATRIX,ANTI_MISTAKES,PLATFORM_LIVE_MATRIX,VERIFICATION_GAPS,CATALOG}.md` 与 `groups/`。

## 4. 三句话防呆

1. **先平台专用，后通用；先静态 HTTP，后 TLS，后无头，最后才 CloakBrowser。**
2. **`status=ok`/exit 0/health ok 不是全量或目标成功；先看 `items/comments`、`total_hint`、`has_more`、`complete`、`via/attempts`。**
3. **第三方索引、Reader、推荐流、免费导出、浏览器结果都要标注来源/边界；0 评论/空样本不能判死适配器。**

> **视频平台硬规则**：对 B站/YouTube/抖音/快手/TikTok/Instagram Reel/X/微信视频号/微博/Tumblr 等候选视频，必须尽可能实际下载本体到隔离目录并保留哈希/元数据，再做逐帧画面 + 独立音轨转写 + 字幕/评论交叉核验；只读标题/封面/评论/摘要不算看完。下载失败必须记录 URL、错误与替代通道，不能把未下载写成已看完。详见 README「视频平台取证」章节。
