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

> **给使用者**：本 README 只负责项目介绍、安装、快速上手、命令、目录与测试。**Agent 执行规则已迁移到 [`SKILL.md`](SKILL.md)**（每轮执行流程、工具优先级、分支处置、豆瓣 IP 风控、视频取证）；逐平台审计与实测回执在 [`docs/adapter-audit/`](docs/adapter-audit/README.md)。

## 30 秒上手

```bash
agent-wholly-reach get "https://example.com/article"        # 读网页/文章/社交平台
agent-wholly-reach search "graph neural networks"           # 搜 6 个学术源 + 5 个专题源
agent-wholly-reach find "静音键盘"                           # 跨平台发现：默认全部 36 个注册平台（native / reader-only fallback）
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
├── README.md                 # 本文件：项目介绍 + 安装/上手/命令 + 目录/测试
├── SKILL.md                  # 技能正文/执行闸门
├── docs/
│   ├── README.md             # 文档总入口
│   └── adapter-audit/        # 与 DRL 同源的 350 脚本全量审计
│       ├── README.md         # 审计总则、组合、判读纪律（含 AWR 336 子集说明）
│       ├── CAPABILITY_MATRIX.md / ANTI_MISTAKES.md / CATALOG.md
│       └── groups/           # 8 组逐脚本报告（AWR 336 个全部在 DRL 350 审计内）
├── scripts/                  # 336 个自有脚本（333 个平台获取/共享基础 + 3 个 gate/closure 工具；见 scripts/INDEX.md）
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
- 全量审计入口：`docs/adapter-audit/README.md`（DRL 350 / AWR 336 子集）、[`VERIFICATION_GAPS.md`](docs/adapter-audit/VERIFICATION_GAPS.md)。

## 测试与构建

```bash
python -m pytest -q tests/test_public_evidence.py tests/test_cli.py ...   # 离线基线全绿
```

交付包（发布构建产物；源码检出可能没有 `dist/`）：完整档 `dist/agent-wholly-reach.zip`（含全部历史证据、开箱即用），
精简档 `dist/agent-wholly-reach-slim.zip`（排除回执与 `.venv`，默认仅离线审计；重建可选环境时用 `./bootstrap.ps1 -Full` 或 `bash bootstrap.sh --full`）。
边界见 `MANIFEST.md`。

## 运行时依赖

先用 `python -B setup_runtime.py --check` 做本地诊断，或运行 `python -B awr.py doctor` 检查可选工具版本。Python 3.10+ 的核心入口不需要 Windows 离线整包。Windows x64 保留经校验的 yt-dlp；macOS、Linux、Termux 可使用本机命令、Python 模块或已校验的通用 Python zipapp。只有缺少视频工具且要使用时，才运行 `python -B setup_runtime.py --install-yt-dlp`。其他平台不会解压 Windows 整包。

iOS/iPadOS 和非 Termux 的 Android 不支持本地执行这套 CLI。请在受信任主机上运行，再手动移交非敏感结果。详见[支持范围、资产体积与离线安装](docs/runtime-platforms.md)。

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
