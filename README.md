<h1 align="center">🌐 Agent Wholly Reach (v3.1.0)</h1>

<p align="center">
  <strong>全源取证 CLI 与 AI Agent 技能路由器：覆盖 30+ 社媒（47 条归一化路由）+ 全球一手信源 + 一键评论定量分析 + OSINT</strong>
</p>

<p align="center">
  <a href="https://github.com/hghasegawa718-pixel/agent-wholly-reach/actions/workflows/ci.yml"><img src="https://github.com/hghasegawa718-pixel/agent-wholly-reach/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/hghasegawa718-pixel/agent-wholly-reach/releases"><img src="https://img.shields.io/github/v/release/hghasegawa718-pixel/agent-wholly-reach?style=flat-square" alt="Release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg?style=flat-square" alt="MIT License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB.svg?style=flat-square" alt="Python 3.10+"></a>
  <a href="SKILL.md"><img src="https://img.shields.io/badge/Agent_Skill-v3.1.0-10B981.svg?style=flat-square" alt="Agent Skill 3.1.0"></a>
</p>

`agent-wholly-reach` 既可作为 **AI Agent 技能（Skill）** 安装到 Codex、Claude Code、Antigravity、Cursor 等宿主中按需唤醒，也可直接作为零安装命令行工具（`python awr.py ...` 或 `agent-wholly-reach ...`）独立运行。

---

## 核心特性（3.1.0）

- **30+ 社媒平台 · 47 条归一化路由**：覆盖知乎、B站、微博、小红书、抖音、快手、贴吧、豆瓣、什么值得买、携程、马蜂窝、公众号、视频号、闲鱼、大众点评、YouTube、Reddit、X (Twitter)、Instagram、Facebook、TikTok、Tumblr、Bluesky 等正文、评论树与媒体元数据。
- **多层级突破阶梯 + 本机解锁引擎（UNRESTRICTED 3.1）**：默认免登录（`anonymous`）直读，支持按 `anonymous → unrestricted → official_api → authorized_session → user_client_bridge → licensed_service` 阶梯自动或显式升级（本机自有凭据/Cookie 解密、身份与代理轮换、验证码识别详见 [`UNRESTRICTED.md`](UNRESTRICTED.md)）。
- **全球高密度一手信源直连**：内置 SEC EDGAR（10-K/10-Q/XBRL）、OpenAlex 双向引文滚雪球与 Crossref 撤稿核查、GDELT 全球多语种新闻、arXiv、PubMed、WorldBank 宏观序列、GitHub 源码/Issue 考古、多语种维基参考文献、全站 Sitemap 发现与长文档表格无损抽取。
- **一键抓评 + 定量统计管线**：`awr.py analyze <URL|comments.jsonl>` 自动完成评论抓取、基尼系数计算、时间爆发点检测（`timeline.svg`）、中英主题聚类、去偏分层抽样与 `brief.md` 简报生成。
- **严格 Agent 信封契约 + 实用导出**：默认输出严格单行 UTF-8 JSON（完整 schema 见 [`AGENT_CONTRACT.md`](AGENT_CONTRACT.md)），同时支持 `--format md|csv|jsonl` 与 `--save <文件>` 直接导出。

---

## 安装指南

### 1. 作为 AI Agent Skill 安装

```bash
# 方式 A：通过 Agent Skills CLI 安装（推荐）
npx skills add hghasegawa718-pixel/agent-wholly-reach

# 方式 B：直接克隆到对应宿主的技能目录
# Codex:
git clone https://github.com/hghasegawa718-pixel/agent-wholly-reach.git ~/.codex/skills/agent-wholly-reach
# 通用 .agents / Claude Code / 工作区技能:
git clone https://github.com/hghasegawa718-pixel/agent-wholly-reach.git ~/.agents/skills/agent-wholly-reach
# Antigravity 全局技能:
git clone https://github.com/hghasegawa718-pixel/agent-wholly-reach.git ~/.gemini/config/skills/agent-wholly-reach
```

> **双核协同（可选推荐）**：与同级目录或同宿主安装的 [`deep-research-loop`](https://github.com/hghasegawa718-pixel/deep-research-loop)（3.1.0+）配合使用时，`awr.py locate` 与 `doctor` 会自动识别双核环境；未安装时本仓库自带的 `scripts/` 亦可独立工作。

### 2. Python 环境初始化（可选，支持免 pip 直跑）

基础标准库路由可直接运行 `python awr.py <command>`。如需创建完整虚拟环境并注册 `agent-wholly-reach` / `awr` 全局命令：

```powershell
# Windows PowerShell（加 -CoreOnly 仅装核心依赖，加 -SkipTests 跳过自检）
powershell -ExecutionPolicy Bypass -File .\bootstrap.ps1
```

```bash
# Linux / macOS
bash ./bootstrap.sh
```

### 3. 拉取离线二进制运行时包（GitHub Releases，按需）

为避免触发 GitHub 单文件 100 MB 限制并保持仓库秒级克隆，Windows 预编译二进制工具链（离线 Whisper ASR 语音模型、Tesseract OCR、`yt-dlp.exe`、`scrapling-runtime` 浏览器驱动、`curl_cffi` 二进制扩展等）独立发布在 **GitHub Releases (`v3.1.0`)** 的 `agent-wholly-reach-runtime-win-x64-v3.1.0.zip` 中：

```bash
# 查看当前本地运行时文件就绪状态
python setup_runtime.py --check

# 从 GitHub Releases 自动下载、SHA-256 校验并无损解压到仓库对应目录
python setup_runtime.py   # 默认直连 hghasegawa718-pixel/agent-wholly-reach Releases（也可传 --repo 覆盖）

# 或者指定已下载到本地的 Release zip 包离线校验解压
python setup_runtime.py --from-file ./agent-wholly-reach-runtime-win-x64-v3.1.0.zip
```

> 解压后的二进制路径已预置在 `.gitignore` 中，不会污染 `git status`。

---

## 30 秒快速上手

```bash
# 1. 全平台并发关键词检索（B站/维基/微博/微信/百度地图/HN/GitHub，诚实标注边界）
python awr.py find "具身智能" --format md

# 2. 免登录读取任意 30+ 社媒帖子/文章/评论并导出 Markdown 或 JSONL
python awr.py get "https://www.bilibili.com/video/BV1xx411c7mD" --format md --save note.md
python awr.py get "https://weibo.com/2803301701/Oz8aB1cDe" --format jsonl --save comments.jsonl

# 3. 批量并发读取链接清单（支持 # 注释与 - 标准输入）
python awr.py get-many --file urls.txt --format md --save digest.md

# 4. 一键抓评 + 定量分析（基尼系数、爆发时间线 SVG、主题聚类、分层样本、brief.md）
python awr.py analyze "https://www.zhihu.com/question/123" --out ./out --format md

# 5. 学术与专题联合检索（6 学术源 + 5 专题源）
python awr.py search "graph neural networks" --limit 5 --format md

# 6. 全球一手信源直跑（无需加 `--`）
python awr.py run sec_filings --ticker AAPL --output-dir ./sec_out
python awr.py run citation_snowball --id 10.1038/nature14539 --output-dir ./cite_out
python awr.py run gdelt_global_news --query "AI regulation" --output-dir ./gdelt_out

# 7. OSINT 调查与路由诊断
python awr.py whois "someuser"
python awr.py domain "example.com"
python awr.py route --platform xiaohongshu --need comments
python awr.py boundaries
```

---

## 命令总览

| 命令 | 说明 |
|---|---|
| `get <URL>` / `read <URL>` | 匿名优先读取 30+ 平台正文/评论/回复/元数据，支持 `--deep`、`--full`、`--format json\|md\|csv\|jsonl`、`--save` |
| `get-many [URL...] [--file F]` | 单进程并发批量读取与失败隔离聚合 |
| `find <关键词>` | 多平台并发社媒/内容关键词检索，输出统一 `awr-find-v1` 与逐平台边界摘要 |
| `analyze <URL\|jsonl> [--out DIR]` | 一键抓评并调用 `research_comment_analytics.py` 生成统计、SVG 时间线与 `brief.md` |
| `search <主题>` | 跨 6 个学术源 + 5 个专题源联合检索，默认带 400 字摘要预览 |
| `platforms` / `route` | 查看全部支持平台、一手源领域及四层访问升级路线 |
| `boundaries` / `walls` / `channels` | 实时边界就绪矩阵、八面墙状态（支持 `--text`/`--compact`）与 210+ 通道列表 |
| `run <通道>` / `check <通道>` / `resolve <URL>` | 直接调用底层适配器（支持透传参数）、通道探活、零网络开销 URL 路由解析 |
| `whois` / `email` / `domain` / `history` / `feed` | 跨站用户名枚举、邮箱注册痕迹、子域/MX 解析、Wayback 历史快照、RSSHub 订阅 |
| `comments` | 小红书游客签名评论读取快捷入口 |
| `auth` / `proxy` / `verify` / `quota` / `drift` | 授权凭据管理、出口代理配置、会话实测校验、配额评估、接口漂移追踪 |
| `unrestricted ...` | 本机解锁引擎命令族：`status` / `config` / `cookies` / `captcha` / `identity` / `rotate` / `vault`（详见 [`UNRESTRICTED.md`](UNRESTRICTED.md)） |
| `locate` / `doctor` / `contract` / `version` | 跨宿主目录定位、运行环境自检、机器可读返回契约、版本信息 |

---

## 仓库目录结构

```text
agent-wholly-reach/
├── SKILL.md                  # Agent Skill 入口定义与工作流指令
├── AGENT_CONTRACT.md         # 严格单行 JSON 返回信封契约与 schema 规范
├── UNRESTRICTED.md           # 3.1 本机解锁引擎配置与命令说明
├── MANIFEST.md               # Git 轻量仓库与 GitHub Releases 运行时分包清单
├── awr.py                    # 免 pip 零安装直跑入口
├── setup_runtime.py          # GitHub Releases 离线运行时包自动下载/校验/解压工具
├── bootstrap.ps1 / .sh       # Windows / Linux / macOS 虚拟环境一键构建脚本
├── agent_wholly_reach/       # 核心 CLI、路由注册表、归一化证据投影与导出器
├── scripts/                  # 全量底层采集、一手源、定量分析与验真适配器脚本
├── references/               # 平台边界实测笔记与方法论参考文档
├── vendor/redcrack/          # 纯 Python 签名辅助模块
├── assets/                   # 轻量桥接脚本（pw.mjs、douyin-abogus 等）与元数据清单
└── tests/                    # 离线回归测试套件（自动跳过未安装的回执与可选二进制）
```

---

## 测试

```bash
# 直接运行离线测试套件（未安装 Release 二进制包时自动跳过二进制专属用例；解压后全量执行）
python -m pytest -q
```

详细交付边界说明见 [`MANIFEST.md`](MANIFEST.md)，历史集成记录见 [`缝合记录.md`](缝合记录.md)。

## License

[MIT License](LICENSE)
