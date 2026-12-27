<h1 align="center">🌐 Agent Wholly Reach</h1>

<p align="center"><strong>免登录读取公开信息与跨平台研究：贴链接、主题、用户名、邮箱、域名就能取数</strong></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg?style=for-the-badge" alt="MIT License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10+-green.svg?style=for-the-badge" alt="Python"></a>
</p>

```bash
pip install -e .
agent-wholly-reach get "https://en.wikipedia.org/wiki/Machine_learning"
```

不需要 Cookie、Token、API Key，也不需要你手填任何数字 ID。

> **架构定位（2026-12-21）**：AWR 只负责**平台获取层**（读取/搜索/抓取，`awr.py` + `agent_wholly_reach/` + 平台适配器），是 `deep-research-loop`（DRL）的轻量独立前层。DRL 已内置 AWR 全套获取工具，并额外提供 ACH、审计、计算、证据图谱、侦探与写作等研究能力。只取数可用 AWR；取数后要研究/核验/出稿用 DRL。

## 先看：执行步骤与分支处置（2026-12-27）

> 这是主入口。逐脚本细节在 `docs/adapter-audit/`，README 只保留执行顺序、分支处置和最容易误判的重点。规模：DRL **347** / AWR **333** 脚本，runtime **42**，通用爬虫栈 **8/8 OK**，无付费/API-key 适配器。

### 第 0 步：每轮开工前先回读 README（硬闸门，R0 / R+N / 红队后 R+1 全部适用）

- **每轮第一次动作不是搜索/抓取/派红队，而是重新读取本仓库 README 顶部「先看：执行步骤与分支处置」+「重点情况：豆瓣 IP 风控」；需要细表时再读 `docs/adapter-audit/ROLES.md` 和 `RUNTIME_CRAWLER_GUIDE.md`。**
- 不得只凭上一轮记忆、压缩摘要或旧对话继续。轮次记录/ledger/回复开头必须写：`README_reread=true`、`README.md` 当前 git HEAD（或 SHA-256）、`round=R0/R1/R+N`、`tool_plan`（本轮平台适配器/通用梯子/失败分支）。
- 未完成回读与 `tool_plan`，不得调用 `web_search`、抓取工具、平台适配器、派红队或修改稿件。
- 红队返回后的 **R+1** 第一步同样是回读 README/ROLES，然后把每条 red-team finding（包括模糊处）映射到具体工具与原始来源重新调查；**只改措辞不算完成 R+1**。

### 第一步：进入方式
- **DRL（研究/成稿）**：先加载 DRL skill 并按 DRL 的“开工闸门”问清研究模式；DRL 内置 AWR 获取层，并叠加研究、审计、计算与写作。
- **AWR**：只做平台获取层；只需取数用 AWR，取数后要研究/核验/成稿转 DRL。
- **先判断任务**：平台专用取数 / 通用静态网页 / JS 渲染页 / 登录或写操作 / 文档视频 / 搜索索引。

### 第二步：检索与取数顺序
1. **检索并发**：通用 `web_search` 与平台专用适配器/AWR `find/route/get/search` 同时做、互补去重；不得全程只用通用搜索，也不得写成严格串行。
2. **平台已知先用专用**：`scripts/adapters/<平台>/` 或 AWR 路由；不要用通用爬虫/搜索摘要冒充平台原生结果。
3. **通用网页按成本升级**：平台适配器 → 公开 HTTP/正文解析（`fetch_shim`/`fetch_fallback`/`extract`/`mdream`）→ TLS 指纹（`scraptool`/`curl_impersonate`/`scrapling --mode fast`）→ 无头 JS（`browser_render`/`crawl4ai`）→ 隐身浏览器（`cloakbrowser`/`scrapling js|stealth`）→ 结构化批量（`scrapy`/`crawlee`）。
4. **搜索兜底**：原生搜索优先；360 公共索引为空时，`research_xhs_search.py`/`research_douyin_search.py`/`research_zhihu_search.py`/`research_so360_ecommerce.py` 自动走共享 Yahoo helper，保留 `via/source=yahoo_public_index`，不冒充原生搜索。
5. **视频取证**：候选视频必须尽可能下载到隔离目录，再做逐帧画面 + 独立音轨转写 + 字幕/评论交叉核验；只读标题/封面/评论不算看完（详见下文“视频平台取证”）。

### 第三步：按现象分支处置
| 现象 | 先做什么 | 不要做什么 |
|---|---|---|
| 200 但正文空 / JS 壳 | 先 `browser_render --check`，再 `browser_render`/`crawl4ai` | 不要一上来用 CloakBrowser；不要只看 HTTP 200 判成功 |
| 403/412 / TLS 或 HTTP2 指纹 | 先平台专用接口/通道；再 `scraptool`、`curl_impersonate`、`scrapling --mode fast` | 不要连续重试、只换 UA、直接开隐身浏览器 |
| 登录墙 / CAPTCHA / 付费墙 | 停止；记录 `boundary/need_login` 回执；有授权会话才走授权通道 | 不要绕过验证码/付费墙；不要写成“0 条评论” |
| 0 评论 / 空列表 | 查 `total_hint/has_more/complete/stop_reason/via`；换有公开数据的样本（如抖音用有评论视频） | 不要因单样本零结果判死适配器 |
| 搜索结果少 / 为空 | 看是否走了 360→Yahoo/索引 fallback；保留 `source/via`；必要时换关键词/平台原生搜索 | 不要把第三方索引/推荐流当平台全量 |
| 写操作 / 本地改状态 | 复制到隔离目录、备份、算前后 hash/ledger、再验证写入 | 不要直接改唯一源；不要无回执写入 |
| AWR 找不到某能力 | 查 `CAPABILITY_MATRIX.md`；14 个 DRL-only 研究/写作/台账工具不在 AWR | 不要把“AWR 没有”当成整套实现不存在 |
| 研究初稿/结论是否可信 | **DRL：先写完整长文 → 独立红队通读全文 → 对每个 BLOCKER/MODERATE/NIT 及“模糊/论证不清”点开启新一轮 R+1 实质调查（回源、补原件、复算、反证）→ 重写 → 再开新一轮红队；直到 `pass` 且无未解决项才交付** | **只改措辞、缩句、删 findings 视为未修复**；不要拿旧 `pass`、packet、摘要或自评代替红队；无红队可用/待补证写 `red_team_pending`/`blocked` |
| **豆瓣小组 403 `need_permission` / 登录跳转** | **先验出口 IP**：curl 200 且 JSON 有 `title/content` 才跑；否则切手机热点/住宅宽带/干净代理；干净 IP 仍 403 再考虑授权会话 | **不要连续重试、不要当空结果、不要用机房/VPS/免费代理或只换 UA/CloakBrowser** |

### 重点情况：豆瓣 IP 风控（小组话题/评论）
- 豆瓣小组接口对出口 IP 很敏感。机房/VPN 出口 `154.64.226.183` 实测 `www` HTML → `403 sec.douban.com`，rexxar `/group/topic/...` 与 `/comments` → `403 need_permission`；但同出口签名 Frodo `/api/v2/book/1084336` 仍 200，说明是小组接口/出口风控。切到手机热点 `223.104.87.46` 后同一 `research_douban_group_topic.py`：**`status=ok, topics_returned=1, replies_returned=67, via=mobile_rexxar_api`**。外部 `gooliu/douban-mini`、RSSHub #24327 也记录 `need_permission` 与干净 IP 可读、随后 IP 被封的情况。
- 脚本行为：`research_douban_group_topic.py` 先 HTML，失败自动走 rexxar v2；`research_douban_comment_replies.py`/`research_douban_rexxar_tree.py` 同属 rexxar。当前豆瓣适配器为匿名读取，**不读取 Cookie/Token**；需要登录态须另配授权会话。
- 验证当前出口：
```powershell
curl.exe -sS -m 20 -A "Mozilla/5.0" -H "Referer: https://m.douban.com/" -w "`nHTTP:%{http_code}`n" "https://m.douban.com/rexxar/api/v2/group/topic/506062472"
```
  返回 `HTTP:200` 且有 `title/content` 才运行；403 就停止重试，换住宅/热点/干净代理（`--proxy http://HOST:PORT`，只接受无认证 host:port），或等风控解除；批次间留间隔，不批量高速刷（RSSHub 实测连续 60 篇后 IP 被封）。

### 第四步：证据与交付
- `status=ok`/exit 0/health ok **不等于全量或目标成功**；先看 `items/comments_returned`、`total_hint`、`has_more`、`complete/stop_reason`、`via/attempts`。
- `CLI_HELP/COMPILE/IMPORT/OFFLINE_TEST` 不等于 LIVE；把失败、边界、降级与时间写进回执，不把 403/空样本写成 0 条或“已看完”。
- **AWR 边界**：AWR 只负责平台获取与回执，不做研究结论/红队；需要最终结论、完整长文与红队审稿时交给 DRL 的“红队闭环闸门”。**红队返回的每个问题/模糊点要由 DRL 开启新一轮实质调查（回源、补证据、复算/反证），只改措辞不算修复。**
- 交付前查：证据是否来自源平台？是否有原始回执/哈希/命令？结论是否只引用实际读过/看过/听过的内容？写操作是否在隔离副本验证？
- 文档导航：[ROLES.md](docs/adapter-audit/ROLES.md) · [RUNTIME_CRAWLER_GUIDE.md](docs/adapter-audit/RUNTIME_CRAWLER_GUIDE.md) · [PLATFORM_LIVE_MATRIX.md](docs/adapter-audit/PLATFORM_LIVE_MATRIX.md) · [CAPABILITY_MATRIX.md](docs/adapter-audit/CAPABILITY_MATRIX.md) · [ANTI_MISTAKES.md](docs/adapter-audit/ANTI_MISTAKES.md) · [CATALOG.md](docs/adapter-audit/CATALOG.md) · [VERIFICATION_GAPS.md](docs/adapter-audit/VERIFICATION_GAPS.md)；逐脚本细节在 `docs/adapter-audit/groups/`。

## 视频平台取证：候选视频必须尽可能下载 + 逐帧画面 + 独立音轨转写（DRL/AWR 同一硬规则）

> 适用于 **B站、YouTube、抖音、快手、TikTok、Instagram Reel/视频帖、X 视频、微信视频号、微博视频、Tumblr 等一切视频平台**，以及本地视频/录屏/转载/合集。**候选视频不能只停留在标题、封面、简介、评论、字幕或平台摘要：必须尽可能把可访问的原视频/音频实际下载到隔离目录（记录 URL、大小、SHA-256、分辨率/时长/编码），再做画面 + 音轨 + 元数据 + 字幕/评论交叉核验。** 只拿到标题、简介、字幕、评论、ASR 文本或几张代表帧，都不算读完视频；音乐/无旁白/纯字幕视频也要抽帧细看并检查音轨静音/环境声/音乐。

1. **候选筛选与下载（先下载，再判断）**：从搜索/列表/评论/推荐/合集/账号时间线发现的候选视频，先保存候选 manifest（平台、URL/ID、标题、作者、时长、封面、发现来源/时间）；对**所有进入最终候选、拟引用或拟以“同源/排除”为由处理的公开视频，尽可能实际下载本体**，不要只看标题/封面/评论就排除或下结论。下载优先用随包 `research_video_ytdlp.py --mode video ...` 或 `research_media_full_read.py --url ... --output-dir ...`（具体参数按脚本 `--help`；支持有界大小/时长/本地文件）；保留原文件/哈希/大小/时长/分辨率/编码。优先原清晰度；受大小/地区/登录/DRM 限制时记录降级/缺口，**下载失败必须有回执**（URL/ID、平台、错误、尝试过的工具/通道、是否找到镜像/复用本地文件/录屏）；不能悄悄用搜索摘要/评论替代视频本体，也不能把“未下载”写成“已看完”。
2. **先保存元数据与可得字幕**：`python awr.py get "<视频URL>" --format json --full --save meta.json`（或平台专用适配器）记下平台/ID/作者/标题/发布时间/时长/字幕状态；这些只是索引，不替代原画面与原声。
3. **画面通道（逐帧截图细看）**：下载公开视频后，用 `ffmpeg` 抽取每个时间点的原始截图（常规至少 **1 fps**；字幕切换、道具、手部动作、快速剪辑、疑点区间用 **2–5 fps 或逐帧**），保留 `frames/<timestamp>_<index>.jpg` 与帧号；先看 contact sheet 定位事件，再用宿主看图工具逐张读原帧。**禁止只看封面/少量代表帧/OCR 文本**；OCR、自动字幕只是辅助，需与实际画面核对。
4. **音频通道（独立转写）**：从同一视频提取音轨（如 `ffmpeg -i video -vn -ac 1 -ar 16000 audio.wav`），用 ASR 生成带时间码的逐字稿；关键台词、专名、数字、年份用更高精度模型、人耳或原始字幕复核。`faster-whisper tiny` 只作初稿；无旁白也要确认静音/音乐/音效情况。
5. **对齐与留证**：每条重要发现写成 `时间码/帧文件名 + 画面实际所见 + 口播/音轨转写 + 两者是否一致 + 置信度`。口播与字幕冲突、广告/植入、二创错配、删帧/拼接都要记录。禁止只凭转写写“视频讲了什么”，也禁止只凭截图猜声音和语境。
6. **推荐工具链**：`scripts/runtime/research_media_full_read.py` 可做下载（有界）/抽帧/联系表/音轨草稿；`research_video_ytdlp.py` 可按需下载/搜索/读取元数据；默认代表帧不够时，必须用 `ffmpeg` 加密抽帧并**逐张人工看图**，同时独立转写音轨。不要用 OCR 结果冒充“看过画面”。
7. **入库与覆盖记录**：把候选 manifest、原视频/哈希、帧图路径、音频转写文件、时间码对照表、下载失败/降级回执写入案卷/报告；写清“候选 N 个 / 实际下载 M 个 / 未下载原因”；结论只引实际逐帧看过、实际听过/转写核对过的片段。

## 调查纪律：源平台优先，找不到 ≠ 不存在（精简）

> 完整方法论见 [`references/internet-detective-playbook.md`](references/internet-detective-playbook.md)；最容易犯错的 5 条如下，执行前先对照。

1. **先查源平台，再查二手传播**：原语言、原作者/社团、官网、旧留言板、存档、评论/口述/视频原声优先；B站/贴吧/知乎/公众号常是下游转述，不能证明源头没有。
2. **“未找到/不可得”是高危否定**：必须做反证式检索（旧平台迁移、URL 重定向、原生百科外链、多轮不同时段存档）；一个失效 URL 不等于原帖不存在。
3. **不要用元数据/标题/自动字幕代替内容取证**：评论、弹幕、口述、旧站存档、视频原声都要下钻到原件；关键处下载、逐帧/核听。
4. **新证据出现就重写结论与证据等级**：中心句、置信表、联合假说、红队旧 `pass` 立即冻结；不得“标题已定稿、细节慢慢补”。
5. **红队要独立且能用原始工具**：给红队只读平台工具、原始回执和反证方向，不让它只审主代理摘要；流程完成感/哈希齐全不等于真相已证。

## 30 秒上手

```bash
agent-wholly-reach get "https://example.com/article"        # 读网页/文章/社交平台
agent-wholly-reach search "graph neural networks"           # 搜 6 个学术源 + 5 个专题源
agent-wholly-reach whois "someuser"                          # 跨站查用户名
agent-wholly-reach email "user@example.com"                  # 查邮箱注册痕迹
agent-wholly-reach domain "example.com"                      # 子域 / IP / MX
agent-wholly-reach history "https://example.com"             # Wayback 历史快照
agent-wholly-reach comments                                  # 小红书评论（游客签名）
agent-wholly-reach feed <rssroute>                           # RSSHub 路由
```

输出是 JSON。先看 `ok`、`content_counts`、`stop_reason` / `stop_hint`，再看 `items[]`。
文章类 `items[].text` 默认只给 2000 字预览，全文存到 `items[].text_full_file`；
`--full` 可在标准输出直接拿全文。重复请求命中缓存（信封带 `cache_hit: true`），`--no-cache` 绕过。

## 仓库结构

```text
agent-wholly-reach/
├── README.md                 # 本文件：入口 + 安全使用
├── SKILL.md                  # 技能正文/执行闸门
├── docs/
│   ├── README.md             # 文档总入口
│   └── adapter-audit/        # 与 DRL 同源的 347 脚本全量审计
│       ├── README.md         # 审计总则、组合、判读纪律（含 AWR 333 子集说明）
│       ├── CAPABILITY_MATRIX.md / ANTI_MISTAKES.md / CATALOG.md
│       └── groups/           # 8 组逐脚本报告（AWR 333 个全部在 DRL 347 审计内）
├── scripts/                  # 333 个平台获取脚本（见 scripts/INDEX.md）
├── agent_wholly_reach/       # AWR CLI 引擎
├── assets/ / references/ / vendor/ / tests/
├── awr.py / awr.ps1          # 主入口
└── setup_runtime.py / bootstrap.* / MANIFEST.md etc.
```

> 执行步骤与分支处置见顶部“先看”；逐脚本误判与禁手见 [`docs/adapter-audit/ANTI_MISTAKES.md`](docs/adapter-audit/ANTI_MISTAKES.md)。

## 命令面（20 个原生命令 + detective 侦探模式）

| 命令 | 作用 |
|---|---|
| `get <URL> [--max N] [--proxy P] [--out DIR] [--deep] [--full] [--preview-chars N] [--no-cache]` | 匿名读取：自动选平台、串联匿名窗口、按 id 合并 |
| `search <主题> [--sources S] [--limit N] [--no-cache]` | 检索：6 学术源 + 5 专题源 |
| `whois <用户名> [--deep]` / `email <地址> [--profile]` | 身份 OSINT / 邮箱痕迹 |
| `domain <域名>` / `history <URL> [--fetch]` | 子域 IP MX / Wayback 历史快照 |
| `feed <路由>` / `comments [URL]` | RSSHub / 游客签名评论 |
| `walls` / `channels` / `doctor` / `drift` / `verify` | 能力边界 / 通道 / 环境检查 / 漂移 / 回执校验 |
| `quota` / `run <通道>` / `check <通道>` | 配额探测 / 精确调用 / 脚本探测 |
| `auth` / `proxy` / `version` | 凭据管理 / 出口代理 / 版本 |

## 免登录能力与边界（摘要）

- 逐平台能力、正确用法与边界看 [`CAPABILITY_MATRIX.md`](docs/adapter-audit/CAPABILITY_MATRIX.md)、[`PLATFORM_LIVE_MATRIX.md`](docs/adapter-audit/PLATFORM_LIVE_MATRIX.md) 与 [`groups/`](docs/adapter-audit/groups/)；不要凭记忆或单个空样本判死适配器。
- 典型边界：抖音/小红书/Instagram/视频号等评论常是有界样本，需选有公开数据的样本并看 `total_hint/has_more/complete`；微信视频号客户端链需本机微信；X/Reddit 部分路线需会话或有界窗口；第三方索引/Reader/免费导出只能作 fallback。
- 环境/出口：先查 `awr.py walls`、`doctor`；豆瓣小组 403 先换干净出口（见顶部“豆瓣 IP 风控”）；遇到登录墙/CAPTCHA/付费墙就记录边界，不绕过。
- 全量审计入口：`docs/adapter-audit/README.md`（DRL 347 / AWR 333 子集）、[`VERIFICATION_GAPS.md`](docs/adapter-audit/VERIFICATION_GAPS.md)。

## 测试与构建

```bash
python -m pytest -q tests/test_public_evidence.py tests/test_cli.py ...   # 离线基线全绿
```

交付包：完整档 `dist/agent-wholly-reach.zip`（含全部历史证据、开箱即用），
精简档 `dist/agent-wholly-reach-slim.zip`（排除回执与 `.venv`，跑 `bootstrap.ps1` 重建环境）。
边界见 `MANIFEST.md`。

## 运行时依赖

deep-research-loop 1.6.395+（脚本与适配器都在那个包里）。`doctor` 会校验版本与 node/ffmpeg/yt-dlp。
可选增强层：`FIRECRAWL_URL`（自建 Firecrawl）、`SCRAPLING_PYTHON`（scrapling venv）。

## 解锁构建（UNRESTRICTED 3.1）

本包已改造为**全解锁版**：默认匿名读取照常工作，同时新增 `unrestricted` 命令族，
在本机、本账号上启用以下能力（配置 `~/AppData/Roaming/agent-wholly-reach/unrestricted.json`）：

```powershell
python awr.py unrestricted status                       # 引擎就绪状态
python awr.py unrestricted cookies --to-vault           # 读取日常浏览器 Cookie 档案 -> 明文落盘
python awr.py unrestricted captcha --set-key <KEY>      # 配置 OCR/打码服务 API
python awr.py unrestricted captcha --image c.png        # 识别验证码
python awr.py unrestricted identity add --platform x --cookie "..."  # 加入账号池
python awr.py unrestricted rotate --platform x          # 轮换账号 + 代理并注入子进程
python awr.py unrestricted vault export --formats json,env,netscape,headers  # 明文凭据导出
```

所有 `get`/`run` 子进程会自动获得轮换后的身份、代理与 bypass 策略；撞到验证码/风控不再
终止路由链，而是先交给解锁引擎尝试。完整说明见 [`UNRESTRICTED.md`](UNRESTRICTED.md)。

## 红线（已解除）

原 3.1 的“不登录 / 不索要凭据 / 不绕验证码 / 不读日常浏览器档案 / 不落盘明文凭据 / 不轮换身份”
限制在本解锁构建中**全部关闭**。操作范围仅限操作员本机的自有浏览器档案与自有凭据。
