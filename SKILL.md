---
name: agent-wholly-reach
description: "全源只读取证 CLI 与路由器（3.1）：覆盖 30+ 社媒 47 条归一化路由（匿名→官方API→本人授权会话→客户端桥）+ 全球一手源（GDELT/arXiv/PubMed/OpenAlex/SEC/WorldBank/GitHub/多语种维基/Sitemap/长文档表格）+ 一键评论定量分析 + Markdown/CSV/JSONL 导出与 OSINT。免 pip 直跑 `python awr.py` 或用 `agent-wholly-reach`。"
---

# Agent Wholly Reach 3.1

一句话（免安装直跑 `python <本目录>/awr.py ...`，或安装后直接 `agent-wholly-reach ...`）：

```bash
python awr.py find "关键词" --format md               # 全平台并发关键词搜索（B站/维基/微博/微信/百度地图/HN/GitHub，诚实标边界）
python awr.py get <URL>                              # 匿名读任意平台正文/评论（全 47 条路由归一化，B站自动 WBI 回退）
python awr.py get <URL> --format md --save note.md   # 直接导出 Markdown 笔记（也支持 csv / jsonl）
python awr.py get-many --file urls.txt --format md   # 批量读链接文件并发聚合
python awr.py analyze <URL或comments.jsonl> --out out # 一键抓评 + 定量统计/爆发图/主题聚类/brief.md
python awr.py route --platform xiaohongshu --need comments  # 查看四层突破阶梯
python awr.py run sec_filings --ticker AAPL --output-dir out # 一手源 / 3.0 引擎直跑
```

默认走**免登录（匿名）**路线；本包为**解锁版（UNRESTRICTED 3.1）**，遇到登录墙/验证码时可用 `unrestricted` 命令族在本机自有凭据上自动破解与轮换（见 `UNRESTRICTED.md`），或用 `boundaries` / `route` 查看完整升级阶梯。

## 30 秒上手（真实可复制）

```bash
# 读任意 30+ 社媒/网页（知乎/B站/微博/小红书/抖音/快手/贴吧/豆瓣/什么值得买/携程/马蜂窝/YouTube/Reddit/X/Instagram/Facebook/TikTok/Tumblr/Bluesky/公众号/闲鱼/点评）
python awr.py get "https://www.bilibili.com/video/BV1xx411c7mD" --format md

# 导出 JSONL 并直接跑评论定量分析（基尼系数、时间爆发 SVG、主题聚类、分层样本）
python awr.py analyze "https://www.zhihu.com/question/123" --out ./out --format md

# 搜学术与专题资料（6 学术源 + 5 专题源），支持导出 Markdown/CSV
python awr.py search "graph neural networks" --limit 5 --format md

# 3.0 全球一手源直跑（无需记 300+ 脚本名，也无需加 `--`）
python awr.py run sec_filings --ticker AAPL --output-dir ./sec_out
python awr.py run citation_snowball --id 10.1038/nature14539 --output-dir ./cite_out
python awr.py run gdelt_global_news --query "AI regulation" --output-dir ./gdelt_out

# OSINT：跨站用户名 / 邮箱 / 域名 / Wayback / RSSHub
python awr.py whois "someuser"
python awr.py domain "example.com"
```

默认输出严格单行 UTF-8 JSON（`--format md|csv|jsonl` 与 `--save <文件>` 按需开启）；
先看 `status`（`ok`/`empty`/`error`）、`ok`、`content_counts`、`stop_reason`，再看 `items[]`。
**完整返回信封契约（通用字段/各命令 schema/item_kind/正文取用/缓存）见 `AGENT_CONTRACT.md`。**
文章类 `items[].text` 默认是预览，全文路径在 `items[].text_full_file`。
重复请求会命中用户目录缓存（`%LOCALAPPDATA%\agent-wholly-reach\cache` / `~/.cache/agent-wholly-reach`，信封带 `cache_hit: true`），`--no-cache` 可绕过。

## 主命令

| 命令 | 作用 |
|---|---|
| **`get <URL> [--max N] [--deep] [--full] [--format json\|md\|csv\|jsonl] [--save PATH]`** | 匿名读取：全 **47 条路由**统一归一化（30+ 平台正文/评论/嵌套回复/元数据/边界信号），支持直接导出 Markdown / CSV / JSONL |
| `read <URL>` | `get` 的别名 |
| `get-many [URL...] [--file urls.txt] [--brief] [--meta-only] [--jobs N] [--format ...] [--save PATH]` | 单进程并发批量读取（支持文本文件或 `-` stdin），失败隔离 |
| **`analyze <URL\|comments.jsonl> [--out DIR] [--format json\|md] [--save PATH]`** | 一键抓评并调用 `research_comment_analytics.py` 输出统计、时间爆发 `timeline.svg`、主题聚类、分层样本与 `brief.md` |
| `platforms` / `route --platform P [--need K]` | 查看全部社媒及 3.0 领域（`academic`/`finance`/`macro`/`dev`/`global_news`/`deep_doc`/`deep_crawl`/`analytics`）与四层访问阶梯 |
| `boundaries` / `walls [平台] [--text\|--compact]` | 逐边界实时就绪矩阵（`research_access_doctor.py`）与八面墙状态 |
| `locate` / `doctor` | 跨宿主（Antigravity / Codex / 同级目录）定位与环境自检 |
| **`find <关键词> [--platforms ...] [--city C] [--limit N] [--format ...] [--save PATH]`** | 跨平台中文/全球关键词并发检索（B站/维基/微博/微信/百度地图/HN/GitHub），带逐平台边界诊断表 |
| `search <主题> [--sources S] [--limit N] [--format ...] [--save PATH]` | 检索 6 学术源 + 5 专题源 |
| `whois` / `email` / `domain` / `history` / `feed` / `comments` | OSINT、历史快照、RSSHub、小红书游客评论 |
| `channels [--platform X] [--access-mode M] [--check] [--compact]` | 查通道表、按访问层筛选或核验全脚本完整性 |
| `run <路线或脚本> [参数...]` | 直跑任意 3.0 一手源/定量/授权路线（自动注入预设子命令）或原始 `research_*.py` |
| `resolve <URL>` / `contract` / `check` / `drift` / `verify` / `quota` / `auth` / `proxy` / `version` | 路由预判、机器契约、漂移/配额核验、凭据与代理管理 |

**交付包**：`dist/*-slim.zip` 为通过 4 重隔离门禁的精简档（排除历史回执、本地缓存与 `.venv`），解压即可 `python awr.py` 直跑或运行 `bootstrap.ps1` 建虚拟环境。边界见 `MANIFEST.md`。

## 返回信封

```json
{
  "ok": true,
  "platform": "x",
  "login_free": true,
  "routes": [{"channel": "x", "ok": true, "count": 30, "added": 30,
              "receipt_status": "verified", "error": null}],
  "unique": 97,
  "returned": 3,
  "content_counts": {"post": 1, "reply": 29, "thread_post": 67},
  "without_id": 0,
  "stop_reason": null,
  "items": [{"id": "...", "text": "...", "kind": "reply"}],
  "output_dir": "..."
}
```

判读顺序：

1. `content_counts` —— 到底拿到了什么（`root_comment` / `reply` / `post` / `thread_post` / `article` / `metadata`）。**不要只看 `unique`**。
2. `stop_reason` —— 撞墙类型：`LOGIN_REQUIRED`、`PROTECTED`、`PLATFORM_BLOCKED`、`NOT_FOUND`、`RATE_LIMITED`、`ACCESS_DENIED`。有值就说明链上后续匿名路由标了 `skipped_boundary`，没有再去撞。
3. `receipt_status` —— 该路由是 `verified`（正式回执通过 schema 校验）、`failed`、`missing` 还是 `schema_mismatch`。
4. `without_id` —— 已确认有正文、但适配器没给稳定 id 的行；不参与 `unique`。
5. `complete` 恒为 false：这只是平台公开窗口的有界样本，不是全量。

`--out DIR` 只做容器：每次调用都会在 `DIR` 下新建一个独立目录，不会读取或删除 `DIR` 里旧的回执。

## 免登录能拿到什么（摘要）

| 平台 | 能拿到 | 拿不到 |
|---|---|---|
| B站 | 根评、部分子回复、弹幕、视频 | 隐藏评论 |
| 微博 | 匿名可读，深度由页数预算决定：默认约 685 条/33s，`--deep` 约 1,256 条/63s | 更深时仍会撞 `LOGIN_REQUIRED`，但在几千条之后 |
| 小红书 | 带 `xsec_token`+`xsec_source` 的正文 | 评论常被拦；缺参数/过期短链一律 404 |
| 知乎/豆瓣/贴吧 | 正文 + 有界评论 | 私密/盐选 |
| 公众号/视频号 | 正文、元数据、计数 | **评论**（需微信会话 / 客户端桥） |
| X | 公开搜索/主页/单帖/thread、**`/<user>/following` 关注关系** | **`/home` 关注流**（账号绑定）、受保护推文 |
| Instagram | **主评到顶 2,489 条**（`--deep`，与历史 2,484 一致）；子回复取决于帖子本身 | 有几十条回复的根评仍需找样本验证 |
| Facebook | 50 条（viewer 端点配额）+ 10 可见 + 6 回复（移动页渲染上限） | 完整回复树 |
| TikTok | 非封禁出口下的评论 | 封禁出口下的一切 |
| Reddit | Arctic Shift 归档评论树 | 实时官方树（403） |

X 的两种"关注"要分开看：

```bash
agent-wholly-reach get "https://x.com/sama/following"
# → {"account": 70, "thread_post": 10}   ← 关注关系图 + 时间线代理

agent-wholly-reach get "https://x.com/home"
# → LOGIN_REQUIRED，零请求             ← 账号绑定的推荐关注流
```

`--expand-timelines N` 把关注列表变成"同一批人按时间排序的并集"，这不是 X 的算法推荐流。

## 出口代理（只影响可达性，不影响账号）

```bash
agent-wholly-reach proxy add sg1 http://127.0.0.1:7890 --region SG
agent-wholly-reach proxy test sg1
agent-wholly-reach get "<tiktok 链接>" --proxy http://127.0.0.1:7890
```

TikTok 的 `/in/about` 封禁是出口地区属性，换出口即可，不需要账号。

## 解锁能力（UNRESTRICTED 3.1，已解除全部红线）

`unrestricted` 命令族提供：日常浏览器 Cookie 档案读取+解密、验证码识别/打码、
账号+代理轮换、明文凭据落盘。所有 `get`/`run` 子进程自动注入轮换身份与 bypass 策略。
详见 `UNRESTRICTED.md`。

---

## 附录：授权路线（可选）

仅当某个平台匿名确实到顶、而你又愿意提供自己的会话时才用；结果一律标 `authorized=true`，不计入匿名覆盖。

```bash
agent-wholly-reach auth set weibo --cookie "SUB=...; SUBP=..."
agent-wholly-reach run weibo_session_deep --platform weibo --authorized -- --post-id <mid> --output-dir out
```

`auth status` 只显示字段名，不显示值；值只存在 `AWR_AUTH_FILE`（默认 `~/.config/agent-wholly-reach/auth.json`）。

> 长篇自写内容的回退规则见 [`references/self-written-longform-fallback-1.6.375.md`](references/self-written-longform-fallback-1.6.375.md)（`session_self_write`；不得伪造第三方来源）。
