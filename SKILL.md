---
name: agent-wholly-reach
description: "全源只读取证 CLI 与路由器（3.1）：覆盖 30+ 社媒 47 条归一化路由（匿名→官方API→本人授权会话→客户端桥）+ 全球一手源（GDELT/arXiv/PubMed/OpenAlex/SEC/WorldBank/GitHub/多语种维基/Sitemap/长文档表格）+ 一键评论定量分析 + Markdown/CSV/JSONL 导出与 OSINT。免 pip 直跑 `python awr.py` 或用 `agent-wholly-reach`。每轮开工（含红队R+1取证请求）必须先回读SKILL.md执行流程与工具优先级。"
---

# Agent Wholly Reach 3.1

一句话（免安装直跑 `python <本目录>/awr.py ...`，或安装后直接 `agent-wholly-reach ...`）：

```bash
python awr.py find "关键词" --format md               # 全平台并发关键词搜索（B站/维基/微博/微信/百度地图/HN/GitHub，诚实标边界）
python awr.py get <URL>                              # 匿名读任意平台正文/评论（全 47 条路由归一化，B站自动 WBI 回退）
python awr.py get <URL> --format md --save note.md   # 直接导出 Markdown 笔记（也支持 csv / jsonl）
python awr.py get-many --file urls.txt --format md   # 批量读链接文件并发聚合
python awr.py analyze <URL或comments.jsonl> --out out # 一键抓评 + 定量统计/爆发图/主题聚类/brief.md
python awr.py route --platform xiaohongshu --need comments  # 查看五层访问阶梯
python awr.py run sec_filings --ticker AAPL --output-dir out # 一手源 / 3.0 引擎直跑
```

## 独立运行（CLI、Claude Code、Codex）

AWR 可直接用 Python 运行，无需安装 DRL 或启动 MCP 服务。以本技能根目录为基准，从任意目录运行 `python /path/to/agent-wholly-reach/awr.py locate`；检查 `standalone_ready`、`using_bundled_scripts` 和 `scripts_root`。`found` 仅表示发现可选的 DRL，值为 false 不是独立运行失败。`route --platform weibo --need comments` 和 `channels --check --access-mode anonymous` 为离线自检；前者列出路由，后者检查脚本是否随包安装，不证明联网成功。

脚本优先级：显式 `AWR_SKILL_DIR` → 显式 `DEEP_RESEARCH_LOOP_SKILL_DIR` → 随包 `scripts/` → 可选配套 DRL。两个变量指向技能根目录，不是 `scripts/`。使用 Claude Code 时部署在 `.claude/skills/agent-wholly-reach/`，Codex 项目可用 `.agents/skills/agent-wholly-reach/`；均保留 `awr.py`、`agent_wholly_reach/`、`scripts/` 和所用适配器的资源。单独执行 CLI 不依赖以上目录名。

## 范围与通用 enforcement 降级（harness 无关）
- **AWR 只做证据获取层**：产出原始回执/正文/评论/视频帧等证据，不自行做研究结论、不自行判定红队 pass/closure、不产出最终研究 accepted。需要研究/核验/成稿时转 DRL。
- **AWR 不是交付 guard**：AWR 没有 gateway present guard 时，其输出只能是证据/草稿，不得标 `accepted`、`host-enforced` 或 `fail-closed`。若与 DRL 同用，最终交付的 `enforcement_level` 由 DRL gateway/宿主 adapter 决定（`host-enforced | gateway-enforced | advisory`），AWR 不提升等级。
- **通用降级**：无可阻止 present/export 的宿主 hook → 不得称 host-enforced；仅能经受控 gateway/MCP/沙箱导出时才是 gateway-enforced；只有可选 CLI/工具且 agent 可任意写文件/读签名 key 时为 advisory，输出只能 `unattested_draft`。Gateway 的 state/receipts/signing key 必须在 workspace 外（`DRL_GATEWAY_HOME` 或宿主配置），AWR 不复制策略、不默认假定任何特定 harness。
- 下文出现的“DRL 红队闭环/closure/status/closure-delivery 必须 ok”只适用于 **DRL case 把 AWR 当取证后端时**；AWR standalone 用户只按证据回执与失败/边界披露执行。

## 每轮执行流程与分支处置（Agent 主规则，2026-12-27）

> 当前脚本范围看 `python capabilities/plan.py audit`；历史审计在 `docs/adapter-audit/`，不以旧数量或历史成功率代表当前能力。下列按需规则优先于旧的无条件调用说明。

### 完整脚本分类与路由工作流

全量脚本由 `capabilities/registry.json` 逐路径登记，`capabilities/SCRIPT_CATALOG.md` 自动生成完整索引。`candidate` 才进入 `next_steps`；`manual/review/diagnostic` 分别为审卡、边界和故障说明；`support/internal/maintenance` 必须由父入口、控制器或维护流程调用。不要根据文件名批量点脚本。

运行顺序：`audit` → `list` → 按 `platform/object/need/have` 调 `plan` → 缺输入时补已观察事实 → 查看第一候选的 `input_modes/outputs/dependencies/exclude_facts/failure_branches` → 执行对应业务入口 → 留原始回执 → 按 `verify` 检查 → 用 `check` 计算仍未满足 need。`first/choices` 是推荐，不是执行日志；`next_steps` 只放无上游缺口、未被排除的候选，并把同脚本的多项需求折成一项。相同 `exclusive_group` 同批只执行首选；替代路径仅在前一路明确失败且未触发 boundary 时重规划。

- `waiting_input` 补对应模式的输入；`manual_gap` 留缺口；`blocked_by_facts` 停止该对象的网络 lane；`recheck_required` 先核代码版本、合同和回执。输入缺失不得靠猜，空结果不得外推全量，partial 不得标 complete。
- boundary 事实（登录/验证码/拒绝/限流/付费墙等）阻止联网候选；`local_only=true` 的本地解析、统计、比较、合并可对已保存的原件继续处理，但输出不证明远端来源。
- `exclusive_group` 是同一对象、同一 need 的替代器选择；不同来源的独立证据不互斥。可见候选需求按 DAG 分批；合并器必须绑定上游 receipt 和相同 object ID，不能把 partial 合并说成完整。
- `outputs` 与 `verify` 是产物要求；CLI help、health、exit 0、公共索引命中和完整字段都不等于业务取证通过。访问或运行失败用逐卡 failure branch 记录，不自动扩预算、换身份或把失败记成 0。
- 新增/重命名/删除脚本、更新合同、修改能力代码后依次运行 `python -B capabilities/plan.py audit`、`python -B capabilities/plan.py catalog --catalog-check`、本仓测试及 `python -B scripts/sync_roots.py --check`（AWR 在可用 DRL 根下运行）。共享脚本先统一源并同步，再显式更新两仓各自 registry 的哈希。

### 每轮按证据缺口选型（离线计划，不是执行证明）

**先规划、再执行，不逐个询问脚本。** 先把目标标成平台、对象、证据需求、输入现状、访问边界和范围/请求预算。以 `plan` 输出的第一候选为单对象最小路线；除非各 lane 独立或一个候选能合并多个 need，不把全部替代器同时发起。公开搜索任务在无边界时并行互补“通用搜索”和“平台原生搜索”；结果去重后逐条回源，索引命中不算正文。已知 401/403/429、验证码、登录墙或付费墙后，受阻对象设对应 `--have` 边界事实并结束其网络 lane；不靠换浏览器/代理/身份继续访问。无边界时，通用页按输入分流：已保存 HTML → `extract` 正文或 `mdream` Markdown；显式 URL 清单 + 预算 → `public_fetch_batch`（逐 URL 记结果）；一个公开入口 + 同域链接 + 页数预算 → Crawlee 静态遍历，Crawlee 未装而 Scrapy 可用才用 Scrapy；只有证据表明正文须 JS 执行且普通浏览器就绪时 → Crawl4AI 单页渲染；字段抽取 → AutoScraper（显式 URL + 示例值学习规则，或 URL + 已保存模型复用）。先查 `show` 中 `input_modes`/`dependencies`，确认运行时。`page-budget` 不等于硬网络请求上限；要求计入全部重试/跳转时加 `hard-request-cap` 并保留缺口。具体逐脚本合同见 [全量脚本索引](SCRIPT_CATALOG.md)；角色、顺序、输出合并、失败分支见 [调度合同](capabilities/README.md)。

**通用边界事实**：`access-denied`、`http-401`、`http-403`、`http-429`、`captcha`、`login-required`、`rate-limited`、`paywall` 阻止候选继续联网。边界只阻止依赖新网络的候选；有 `local_only=true` 的输入检查、解析、分析、比较和归档仍可对已有原件执行，输出不得宣称远端已重新验证。

**本地物证交接**：`python awr.py artifact package.json --need comments --object-url URL` 生成回执。支持 `comments`、`roots`、`replies`、`subtitles`、`frames`、`audio`。可用 `--verify-receipt-sha256` 和 `--package-out` 从既有评论分析回执转换出物证包。DRL 在 `investigate.plan.sources[].local_needs` 中声明所需类型，使用主角色 `artifact_submit(task_id, batch_id, object_url, need, raw_b64, receipt)` 递交。工作台重读原件并复算观察值，`ground` 和 `review_request` 再检查。`scope=local` 表示来源为调用者提交的本地材料；公网正文由工作台独立获取。

**本地评论样本需留证时**：`python awr.py analyze comments.jsonl --out results --require-evidence sample`。输入逐行含稳定 `id` 与非空 `text`，同一平台 ID 的内容冲突须先核对。单独保存 `receipt_sha256`；用 `python awr.py analyze <回执路径> --verify-receipt-sha256 <原摘要>` 复核。`execution` 是分析进程信息，`coverage` 是规划器字段检查，`partial` 限本地语料；不能证明平台采集、全量或送审通过。

1. 先完成本轮规则回读。把目标拆成平台、对象类型、证据类型、时间范围和预算。每一项单独验收，不因某一路成功而关闭其他需求。
2. 以技能根为工作目录。先 `python capabilities/plan.py list` 查看可选需求；再按对象运行 `python capabilities/plan.py plan --platform bilibili --object video --need roots danmaku --have url cid`（示例）。只传已有输入的**类型名**，不传实际地址、身份或凭据。将结果纳入本轮 `tool_plan`，详见[调度合同](capabilities/README.md)。
3. `candidate` 只表示该项有匹配候选。按 `next_steps` 安排本批，勿把全部 `first` 当成可并行任务；`check` 后按 `blocked_by` 补上游。互补来源并行，依赖上游回执的合并、统计后置。同类已满足即停，交叉验证仍须独立来源。`waiting_input` 先补输入，`manual_gap` 显示未覆盖，`recheck_required` 先复核版本和业务合同。历史帮助、健康检查、索引命中都不是本轮原件。
4. 记录目标、脚本版本、来源、定位、实际数量、范围、停止原因和缺口。使用 `check` 做字段预检；未命中、截断、登录或验证页面不可写成零条或全部完成。访问受限时停止该路径，不自动切换会话、身份或规避验证。规划器不执行脚本、不授予权限、不放行交付。
5. AWR 只返回证据及边界。原文、评论、推荐、归档和媒体分开交接，不作 DRL 送审与交付判断。

### 第 0 步：每轮开工前先回读 SKILL.md（硬闸门，R0 / R+N / 红队后 R+1 全部适用）

- **每轮第一次动作不是搜索/抓取/派红队，而是重新读取本文件 `SKILL.md` 的「每轮执行流程与分支处置」+「重点情况：豆瓣 IP 风控」；需要细表时再读 `docs/adapter-audit/ROLES.md` 和 `RUNTIME_CRAWLER_GUIDE.md`。**
- 不得只凭上一轮记忆、压缩摘要或旧对话继续。轮次记录/ledger/回复开头必须写：`SKILL_REREAD=true`、`SKILL.md` 当前 git HEAD（或 SHA-256）、`round=R0/R1/R+N`、`tool_plan`（本轮平台适配器/通用梯子/失败分支）。
- 未完成回读与 `tool_plan`，不得调用 `web_search`、抓取工具、平台适配器、派红队或修改稿件。
- 红队返回后的 **R+1** 第一步同样是回读 SKILL.md/ROLES，然后把每条 red-team finding（包括模糊处）映射到具体工具与原始来源重新调查；**只改措辞不算完成 R+1**。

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
| AWR 找不到某能力 | 查 `CAPABILITY_MATRIX.md`；以当前两仓能力登记为准，DRL 专用工具不在 AWR | 不要把“AWR 没有”当成整套实现不存在 |
| 研究初稿/结论是否可信（仅 DRL case） | **DRL：先写完整长文 → 独立红队通读全文 → 对每个 BLOCKER/MODERATE/MINOR_EVIDENCE/EDITORIAL 及“模糊/论证不清”点开启新一轮 R+1 实质调查（回源、补原件、复算、反证）→ 重写 → 再开新一轮红队；直到 canonical `verdict=pass`、blocking findings 全部关闭、closure/status/closure-delivery 全部 ok，且 open EDITORIAL/限制已披露才可交付** | **只改措辞、缩句、删 findings 视为未修复**；不要拿旧 `pass`、packet、摘要或自评代替红队；无红队可用/待补证写 `red_team_pending`/`blocked` |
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
- **DRL case 的红队闭环（仅 DRL 使用 AWR 时；AWR standalone 不执行）**：证据充分 → 先写完整长文 → 交独立红队通读全文 → **红队返回后，每个 BLOCKER/MODERATE/MINOR_EVIDENCE/EDITORIAL 以及任何“表述模糊/论证不清/证据薄弱”之处，都必须开启新一轮 R+1 调查**：回源、补原件、查存档/API、复算、反向检索或找相反来源，新增/修订回执与证据卡，再重写长文、派新一轮红队。**只改措辞、缩句、换软词或删 findings = 未修复**；质疑不成立也要给证据性反证；找不到新证据就保留缺口并标 `red_team_pending`/`blocked`。直到 canonical `verdict=pass`、blocking findings 全部关闭、closure/status/closure-delivery 全部 ok，且 open EDITORIAL/限制已披露才可交付；新原件或中心级反例使旧 `pass` 立即失效。详见下方“红队闭环闸门”。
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

## 通用爬虫工具矩阵（自包含 7 工具；外部服务/安装依赖已移除）

- 调用：`python awr.py run scrapy <url> --json`、`run crawlee <url> --json`、`run markitdown --file <doc> --json`、`run autoscraper --url <url> --wanted "<text>" --json`、`run curl_impersonate <url> --json`。各适配器 `--health`/`--json`，静态 HTML 框架不执行 JS；需要浏览器渲染请走 crawl4ai/Scrapling/CloakBrowser。
- 完整 commit/许可证/分层/命令见 [references/crawler-toolchain.md](references/crawler-toolchain.md)，vendor 结构见 `vendor/README.md`，自检 `python scripts/setup_crawler_runtimes.py --check`。


## 主命令

| 命令 | 作用 |
|---|---|
| **`get <URL> [--max N] [--deep] [--full] [--subtitle] [--no-bypass] [--format json\|md\|csv\|jsonl] [--save PATH]`** | 匿名读取：全 **47 条路由**统一归一化，**默认走六级传输链**（direct→页内 JSON 状态→jina→wayback→cors→bing cache）绕安全检测/JS 壳，`--subtitle` 取字幕，`bypass.attempts` 记录逐级结果 |

> **jina 的国内源**：jina.ai 在大陆存在 DNS 污染，本 skill 的 jina 档**已内置国内镜像 `r.jinaai.cn` 为首选、官方 `r.jina.ai/` 为回退**（见 `research_jina_reader.py`）。调用方无需手动换源，`via=jina_reader` 时它已经先试过国内镜像。
| `read <URL>` | `get` 的别名 |
| `get-many [URL...] [--file urls.txt] [--brief] [--meta-only] [--jobs N] [--format ...] [--save PATH]` | 单进程并发批量读取（支持文本文件或 `-` stdin），失败隔离 |
| **`analyze <URL\|comments.jsonl> [--out DIR] [--format json\|md] [--save PATH]`** | 一键抓评并调用 `research_comment_analytics.py` 输出统计、时间爆发 `timeline.svg`、主题聚类、分层样本与 `brief.md` |
| `platforms [--probe [all\|平台名]]` / `route --platform P [--need K]` | 查看全部社媒及 3.0 领域与五层访问阶梯；`--probe` 实测刷新"当下哪些平台真能读"（缓存 1h） |
| `boundaries` / `walls [平台] [--text\|--compact]` | 逐边界实时就绪矩阵（`research_access_doctor.py`）与八面墙状态 |
| `locate` / `doctor` | 跨宿主（Antigravity / Codex / 同级目录）定位与环境自检 |
| **`find <关键词> [--platforms ...] [--filter-junk] [--city C] [--limit N] [--format ...] [--save PATH]`** | 跨平台中文/全球关键词并发检索（**30+ 平台**，含 zhihu/xiaohongshu/douyin/wechat/weibo/bilibili/tieba/douban/youtube/reddit/x/github/hn…），默认不过滤；加 `--filter-junk` 才剔除引流与推广垃圾（`quality.dropped_as_junk` 如实报出），带逐平台边界诊断与 `fallback_chain` |
| `search <主题> [--sources S] [--limit N] [--format ...] [--save PATH]` | 检索 6 学术源 + 5 专题源 |
| `whois` / `email` / `domain` / `history` / `feed` / `comments` | OSINT、历史快照、RSSHub、小红书游客评论 |
| `channels [--platform X] [--access-mode M] [--check] [--compact]` | 查通道表、按访问层筛选或核验全脚本完整性 |
| `run <路线或脚本> [参数...]` | 直跑任意 3.0 一手源/定量/授权路线（自动注入预设子命令）或原始 `research_*.py` |
| `resolve <URL>` / `contract` / `check` / `drift` / `verify` / `quota` / `auth` / `proxy` / `version` | 路由预判、机器契约、漂移/配额核验、凭据与代理管理 |

**交付包（发布构建产物；源码检出可能没有 `dist/`）**：若发布包含 `dist/*-slim.zip`，它是通过 4 重隔离门禁的精简档（排除历史回执、本地缓存与 `.venv`），解压即可 `python awr.py` 直跑或运行 `bootstrap.ps1` 建虚拟环境。边界见 `MANIFEST.md`。

### AWR `find` 跨平台发现：默认全平台（2026-12-27）

- `awr.py find <query>` 默认等价于 `--platforms all`，覆盖 `available_platforms()` 的 **全部 36 个注册平台**；`auto/all/matrix` 不再只跑旧的 5 个默认或 11 个 builtin/http。
- **26 个原生分支**（21 个既有 + 新增 `amap`/`youtube`/`x`/`tiktok`/`xueqiu`；`tmall` 为 taobao 别名）走平台专用/公开接口：`amap`→POI 搜索、`youtube`→yt-dlp search、`x`→anonTweet search、`tiktok`→TikTok CLI（缺 binary/walled 则降级）、`xueqiu`→股票搜索；其余既有分支见 `cli._FIND_BUILTIN`/`_FIND_HTTP_SEARCH`。
- **10 个 reader-only 平台**（`boss,ctrip,douban,facebook,fliggy,kuaishou,linkedin,mafengwo,qq_channel,tumblr`）没有原生匿名关键词接口：先用 reader/DDG，再用 **Yahoo public index**、再用 **Bing public index** 做 `site:` 限定检索；`adapter=false, reader_only=true, fallback_used=yahoo_public_index|bing_public_index`，不冒充原生搜索。
- 任一平台无命中且公共索引 200 无结果 → `status=empty, stop_reason=EMPTY`；原生硬错误（如 `PROVIDER_WALL`）保留；不再静默 `ADAPTER_MISSING`。
- `platforms_summary[].adapter` 只在有原生 find 分支时为 true；`fallback_used` 仅在 reader/Yahoo/Bing 实际命中时填；每个平台都有一条 summary，不得把某平台漏掉。
- 实测 `find "静音键盘" --platforms all`：36/36 平台均进入 summary；Yahoo/Bing 兜底可返回 `ctrip/boss/douban/facebook/fliggy/kuaishou/linkedin/mafengwo/tumblr` 等站点结果；`tiktok` 原生 walled 后会继续公共索引兜底。

## 反墙：平台不可读 / 不可达时怎么走（3.2）

墙上失败不是"内容不存在"。每条链路都会返回 `bypass.attempts`（逐级结果）与 `fallback_chain`（下一步可试什么），
**看不到正文时先看这两处，别急着换平台**。判定表与实测矩阵另见 `../deep-research-loop/references/anti-wall-3.2.md`（DRL skill）。

```bash
# 1. 先问：是平台封我，还是我这台机到不了？(DNS/TCP/TLS/HTTP 四段 + 三桶分类)
python awr.py doctor                        # 逐边界就绪矩阵（含出口可达性）
python awr.py walls --text                  # 八面墙的当下状态与建议动作
python awr.py platforms --probe all         # 实测刷新平台可读矩阵（缓存 1h）

# 2. 检索：平台不再只有 7 个；默认不过滤，--filter-junk 才剔除引流垃圾
python awr.py find "AI副业 亏钱 劝退" --platforms bilibili,zhihu,xiaohongshu,douyin
python awr.py find "..." --platforms wechat,weibo --filter-junk   # boolean flag; default no filtering

# 3. 正文：六级传输链（direct→json_state→jina→wayback→cors→bing cache）
python awr.py get "https://36kr.com/" --format md      # 被安全检测挡时自动走 jina，正文进 documents[].text_full_file
python awr.py get "<B站视频>" --subtitle               # 字幕：player/v2 → 无字幕时如实标 no_subtitle
python awr.py get "<URL>" --no-bypass                  # 只要原始直连结果时
```

规则：

1. **`200` 不等于读到了**：36氪直连返回 200 但只有 54 字"安全检测"页，会被判 `WALL_SECURITY_CHECK` 并继续换路；
   `documents[].chars` / `visible_chars` 才是"真拿到多少字"。
2. **平台名不再写死**：`--platforms` 接受 30+ 平台（含 `zhihu`/`xiaohongshu`/`douyin`/`kuaishou`/`tieba`/`douban`/`smzdm`/`ctrip`/`mafengwo`/`youtube`/`reddit`/`x`/`instagram`/`facebook`/`tiktok`/`tumblr`/`bluesky`/`xianyu`/`dianping`/`qq_channel`/`podcast`/`linkedin`/`boss`；
   `twitter` 是 `x` 的别名）。写错时 `BAD_INPUT` 会回 **可用清单 + 最近邻建议**，不是一句"只接受 bilibili,…"。
3. **`PLATFORM_BLOCKED` / `LOGIN_REQUIRED` 之后必有 `fallback_chain`**：公众号走 正文直取 → mp_article → 百度站内 → 搜狗微信；
   微博走 `m.weibo.cn` → public → visitor cookie；小红书要 `xsec_token`；抖音走分享页免签路径。按链试，别直接放弃。
4. **不可达与封禁分开记账**：`UNREACHABLE_DNS/TLS/CONNECT/TIMEOUT` 是本机/出口问题（换代理、换域名形态），
   `WALL_*` / `PLATFORM_BLOCKED` 才是平台问题（换镜像、换端）。旧的"一律 PLATFORM_BLOCKED"已废弃。
5. **代理 fake-IP 会被误判成 SSRF**：DNS 返回 `198.18.x.x` 时某些抓取工具会报 "benchmarking range"——
   那是本机代理特征，不是网站封你；`doctor` 会标 `fake_ip_dns`。
6. **垃圾过滤是默认开的**：B 站搜"AI副业 亏钱 劝退"会混进"日入上千""看广告赚米"与 `fk.*` 推广外链，
   `quality.junk/kept/junk_ratio/examples` 会如实报出被剔除的条目与理由（可审计，不是静默删除）。
7. **Windows**：用 `.\awr.ps1 <命令>`（内部 `chcp 65001` + `PYTHONUTF8=1`），避免中文平台名与摘要乱码。
8. **匿名到底后自动往上升一层**（`get`/`get-many`，默认开，`--no-escalate` 可关）：
   `L0 anonymous` → `L1 anon_cookie`（自己 GET 首页拿 visitor/guest cookie 后重放，仍算匿名）→
   `L2 browser_profile`（只读本机浏览器档案解密，改记 `access_mode=authorized_session`、**不计入匿名覆盖**）→
   `L3 authorized`（`awr auth set <platform> --cookie ...`，默认不自动跑）→ `L4 client_bridge`（视频号）→ `L5 human`。
   信封里给 `escalation{won_at,attempts,next,access_mode,counts_as_anonymous}`；`cookie_names_only` 只记名字，
   **绝不落 cookie 值**。网络层 `UNREACHABLE_*` 不触发升级（换会话治不了 DNS/TLS 问题，会直接给出口建议）。
   `--max-escalation {0,1,2,3}` 控制上限。
9. **端点表是实测的，不是猜的**：`agent_wholly_reach/platform_endpoints.py` 收录 10 平台 60 级端点，
   每级带 `level / method / headers / needs / returns / source / checked_at / confidence`，
   `confidence` 三档 `verified`（当天真打通并看到数据，共 **25** 级）/ `likely` / `hypothesis`，
   另有 `dead:true` 标记已确认下线的端点（如 nitter 全实例）。用 `probe_endpoint()` 可现场复测。
   **看到 `hypothesis` 就别当成"能读"**——那是待验证假设。
10. **签名墙：让页面自己签**（`--sign-replay {auto,on,off}`，默认 `auto`）。抖音 `a_bogus`、小红书 `x-s`、
   知乎 `x-zse-96` 都由页面 JS 现算，纯 Python 复刻会随版本失效。做法是本地无头浏览器打开页面，
   **截页面自己发出的 XHR**（`agent_wholly_reach/sign_replay.py`），信封里给 `sign_replay{mode,ok,reason,status,rows,productive}`。
   实测：抖音视频页截到 5 条真评论；小红书自铸 `X-s/X-t` 被真接口接受（`system/config` 200 `code:0`）；
   知乎被 302 到 `account/unhuman`，XHR 根本不发出——那时只能上会话。
   `AWR_NO_SIGN_REPLAY=1` 全局关闭（不启浏览器）。`productive:false` 表示截到了 JSON 但没有正文行（可能是埋点请求）。
11. **免签名的 App 端接口优先**：有些平台的 Web 接口在风控网关后面，App 接口不在。抖音就是例子——
   `aweme/v1/web/aweme/detail/` 403 `ArgusSecurityPlugin`，而 `api5-normal-c-hl.amemv.com/aweme/v1/feed/?aweme_id=..&aid=1128`
   **免 Cookie 免签名**返回 200/459 KB、7 条 aweme 带完整 `desc`/`author`/`statistics`。走 `plain_api.douyin_detail()`，
   信封给 `plain_api{matched,recommended_count}`——App feed 会顺带返回推荐流，`matched` 区分目标与邻居。
12. **每平台有自己的可读部分**：知乎问答正文是 40362（IP/设备级，cookie/UA/header 全部排除过），
   但**日报 API 与答案评论可读**；小红书**正文可读**（`xsec_token` 就在 `/explore` SSR 里，每次 26–33 条，
   且必须带 `Accept-Encoding: gzip` 否则被 302 到 `/login`），**评论必须 `web_session`**。
   信封给 `platform_reader{reader,ok,rows,reason}`，别因为正文失败就说"整站不可读"。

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

上表的"拿不到"是**匿名层的上限**，不是终点：`get` 会按六级链继续换路（页内 JSON 状态 → jina → wayback → CORS），
失败后才用 `stop_reason` + `fallback_chain` 告诉你下一步该走哪层（`authorized_session` / `official_api` / `user_client_bridge` / `licensed_service`）。
`docs` 类长文会进 `documents[].text_full_file`（`items[]` 为空是正常的：文章不是评论条目）。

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

`auth status` 只显示字段名，不显示值；值只存在 `AWR_AUTH_FILE`。未设置时：`XDG_CONFIG_HOME` 存在则用 `$XDG_CONFIG_HOME/agent-wholly-reach/auth.json`；Windows 有 `APPDATA` 则用 `%APPDATA%\agent-wholly-reach\auth.json`；否则 `~/.config/agent-wholly-reach/auth.json`。

> 长篇自写内容的回退规则见 [`references/self-written-longform-fallback-1.6.375.md`](references/self-written-longform-fallback-1.6.375.md)（`session_self_write`；不得伪造第三方来源）。

## 读正文与读评论：两条 lane，`read` 都跑

`read <URL>` 按 URL 形状把请求分到两条 lane，**两条都跑，结果合并**：body lane 取页面正文，
comment lane 取评论/回复/弹幕。评论是舆情语料，不是可有可无的附带品。

### body lane（实时路由表，22 个 bucket；另有 3 个 generic fallback：`scrapling`/`feedgrab`/`wayback`）

| 平台 | 适配器 |
|---|---|
| 通用网页 | `generic_article` · `nodriver` · `rsshub_feed` |
| B站 | `bilibili_article` · `bilibili_article_media` · `bilibili_article_wbi_tree` |
| 知乎问题页 | `zhihu_question`（stealth 浏览器）· `zhihu_question_answer_corpus` |
| 知乎专栏 | `zhuanlan.zhihu.com` 走通用阶梯 |
| 小红书 | `xhs_ssr_note` · `xhs_ssr_state` |
| 公众号 | `wechat_mp_article`（正文常被墙，见下方防呆） |
| GitHub | `github` |
| V2EX | `v2ex` |
| 雪球 | `xueqiu`（quote/search/hot 一体；`xueqiu_quote` 已合并删除） |
| YouTube | `youtube_subtitle`（`youtube_transcript_api`，轮换 innertube 客户端） |
| Reddit | `reddit_post_body`（`www` 是 JS 壳，`old.reddit.com` 才有正文） |
| Tumblr | `tumblr_post` |
| 抖音 | `douyin_video`（`v.douyin.com` 短链自动展开到 `iesdouyin.com`） |
| 大众点评 | `dianping_rank` |
| Bluesky | `bluesky_public` |

### comment lane（实时路由表，26 个 host）

| 平台 | 适配器 |
|---|---|
| Reddit | `reddit_light` · `reddit_redlib` · `reddit_archive` · `reddit_arctic_window` · `reddit_gql` |
| 知乎 | `zhihu_answer_comments`（Tardis 端点已并入，自动 fallback）· `zhihu_article_comments` · `zhihu_question_hot_comments` |
| 小红书 | `xhs_api` · `xhs_browser` · `xhs_comments_guest` · `xhs_dom_full` · `xhs_rednote_comments` · `xhs_comment_boundary` |
| 抖音 | `douyin_comments` · `douyin_browser_api` · `douyin_complete_reply_tree` · `douyin_video` |
| 快手 | `kuaishou_amagi_comments` · `kuaishou_dom_comments` · `kuaishou_h5_photo` · `kuaishou_sub_gate` |
| TikTok | `tiktok_comments` |
| Instagram | `instagram_anon_comments` · `instagram_igwatcher_replies` · `instagram_public_graphql` |
| Facebook | `facebook_adlicio` · `facebook_mobile_replies` · `facebook_comment_plugin_boundary` · `facebook_permalink_comments` |
| YouTube | `youtube_comments_api` |
| B站 | `bilibili_danmaku_xml` · `bilibili_bas_package` |
| 公众号 | `wechat_mp_comments` · `wechat_comment_token_variants` |
| QQ频道 | `qq_channel_comments` · `qq_channel_replies` |
| 大众点评 | `dianping_rank` |
| 什么值得买 | `smzdm_comments` |
| 百度地图 | `baidu_map_comments` |
| Tumblr | `tumblr_canonical_notes` · `tumblr_bare_embed_boundary` |
| Bluesky | `bluesky_public` |
| 授权会话 | `authorized_browser` · `session_fetch` · `official_api` |

### 第三条 lane：id 参数适配器（URL → 参数，21 条规则）

`x.com/<handle>` → `x_public --handle`、`weibo.com/<uid>/<post-id>` → `--post-id`、
`mafengwo/ctrip/amap` 的 poi id、bilibili BV/av/动态、douyin/youtube 视频 id、
douban topic、instagram shortcode 等，规则在 `url_router._URL_ID_RULES`。
导航路径（`x.com/explore`、`x.com/home`）被 `RESERVED_X_PATHS` 排除，不会当 handle。

## 平台可读性全景（2026-12-12 实测，28 平台）

| 状态 | 平台 |
|---|---|
| **正文完整（22）** | github / v2ex / xueqiu / bilibili / youtube / zhihu问题页 / 知乎专栏 / weibo / 小红书 / 抖音 / 快手 / facebook / instagram / tumblr / smzdm / 大众点评 / 百度地图 / rsshub / QQ频道 / bluesky / reddit / douyin短链 |
| **仅评论（4）** | douban小组 / redd.it短链 / tiktok / x.com |
| **读不到（2）** | **tieba**（`WALL_CAPTCHA`：403 body 即「百度安全验证」，换 IP 无用）；**公众号正文**（`WALL_SECURITY_CHECK`：六种方式全试过，curl_cffi Chrome 指纹都被服务端 501 拒绝；Wayback 存档可兜底） |

已知上限：知乎问题页匿名只下发 **3 个答案**（页面自称 565 个，DOM 硬限制，滚动到死也不加载）；
tiktok 单页 50 条；x.com 单页 20 条。拿到 3 个答案≠适配器坏，是平台边界。

## 防呆：先读这十条，能省一半排查时间

1. **`--budget` 别低于 90**，`read` 建议 120。cloakbrowser 单次约 26-48 s，budget 太小会把可用适配器误判成 TIMEOUT。
2. **`ok: true` 不等于没撞墙**：`stop_reason` 记录的是传输链撞到的边界（如 `RATE_LIMITED`），
   `ok`/`items` 记录的是有没有拿到数据。两者并存是设计（部分数据 + 命名边界）。判断成败只看 `ok` + `items`。
3. **`200` 不等于读到**：微信正文、36氪都会返回 200 + 验证页；`documents[].chars`/`visible_chars` 才是真字数。
   403 也不等于没读到：知乎问题页文档请求 403，但浏览器渲染后有完整答案（看 `items`，别看状态码）。
4. **tieba / 公众号正文是硬墙**：`WALL_CAPTCHA` / `WALL_SECURITY_CHECK` = 平台拒绝本客户端，换代理无用。
   不要循环重试同一 URL；直接换数据源（Wayback、搜索转述、别的平台）。
5. **短链自动展开**：`b23.tv`、`v.douyin.com`、`redd.it`、`xhslink` 都会先解析再路由。贴短链进 `read` 即可，别手动找真实 id。
6. **已合并/已删除的适配器别再点名**：`xueqiu_quote`→`xueqiu`、`zhihu_comments`→`zhihu_answer_comments`、
   WBI 签名三套合一为 `research_bilibili_wbi_core.py`（改签名逻辑只改这一处）。
   历史探针（`*_probe_*`、`*_boundary_*`、`*_gate_*` + 数字后缀）已按轮次清理，`run` 点名前先 `ls scripts/`。
7. **`EGRESS_BLOCKED` 才换代理**，`WALL_*` 换镜像/换路。两者已在 bypass 链路按 body 内容区分（gzip 解压后判墙）。
8. **知乎问题页 3 个答案是上限不是故障**：想拿更多只有登录态（`z_c0`）；专栏和热评匿名仍可读。
9. **Windows 用 `.wr.ps1`**（内置 `chcp 65001` + `PYTHONUTF8=1`）；AWR 命令用命令行 flags，JSON 输出重定向到文件，别用 PS heredoc。
10. **跑测试不联网**：`AWR_BYPASS=0`、`AWR_NO_ESCALATE=1`（DRL 侧 `DRL_NO_EGRESS_RETRY=1`），全量绿才是改动的通行证。

## 两个具体的坑（实测确认）

**reddit**：`www.reddit.com` 对所有 URL 形状只回 8,413 字符的 JS 壳（2026-10-30 起），
`old.reddit.com` 才服务端渲染 340 KB 正文；`redd.it/<id>` 短链先展开到 `/comments/<id>`。

**知乎问题页**：body lane 的 `zhihu_question`（stealth 浏览器）成功时，同 lane 的
`zhihu_question_answer_corpus` 会被短路（`lane_already_satisfied`，0 ms）——那不是它坏了，
是 lane 已满足，别再回头修它。

完整适配器清单（docstring + 能力标签）见 `references/awr-adapters-full.md`。
路由表实时数据用 `python awr.py channels --check` 核验。



## 抓取七档决策链（拿到任何 URL 先读这段）

> 目标：**用最低成本拿到最高保真内容**。每档有明确的触发条件和升级信号，禁止跳档乱试。

| # | 档位 | 命令（scripts/runtime/） | 何时用 | 升级信号 |
|---|---|---|---|---|
| 1 | stdlib | `research_fetch_shim.py <url>` | 静态 HTML，无风控 | 正文空/只有壳 |
| 2 | **mdream** | `research_mdream.py <url>` | 要 LLM 友好 Markdown，最快 | 需要去导航/去样板 |
| 3 | **trafilatura** | `research_extract.py <url>` | 要「正文级」提取（去导航/广告/页脚） | 403/Cloudflare 页 |
| 4 | **curl-cffi 梯子** | `research_scraptool.py <url>` | 有 TLS/UA 指纹风控（403/412） | 需要执行 JS |
| 5 | **crawl4ai** | `research_crawl4ai.py <url>` | 页面必须 JS 渲染（SPA/懒加载） | 被指纹识别/挑战页 |
| 6 | **cloakbrowser** | `scripts/access/research_authorized_browser.py` | 重反检测（登录墙前最后一档） | 需要交互操作 |
| 7 | **OSINT 侦探** | `scripts/adapters/misc/research_openosint.py username|email|shodan <t>` | 需要跨站身份/邮箱/IP 情报 | 深度画像→`research_maigret.py` |

**每档统一信封**：`--json` 输出 `{"ok": bool, "content"/"markdown": str, "error": str|null}`。
**NEED_SETUP 不是失败**——是「这档没配好」，按提示装完重试同档，或降一档继续。

### NEED_SETUP 对照表

| 提示 | 一条命令修复 |
|---|---|
| `vendored chromium not found` | 从另一 skill 复制 `vendor/browser/chromium`（AWR 单装时） |
| `mdream: node/mdream 缺失` | 重新解包插件（vendor/node/mdream + playwright driver 的 node.exe） |
| `junction creation failed` | 删 `vendor/pw-browsers` 整个目录后重跑（适配器自动重建） |

### 抓取层自检（遇到任何抓取问题先跑）

```bash
python scripts/runtime/research_extract.py --html -   # 管道自测：有输出=第 2/3 档正常
python scripts/runtime/research_crawl4ai.py --health     # chromium+patchright 状态
```

## 八条工程防呆（踩过的坑，别再踩）

0. **中文参数必须用 `.\awr.ps1`**：裸 `python awr.py ... "中文"` 在 Windows 可能受控制台编码影响。AWR 的全部命令在 PowerShell 里一律走 `./awr.ps1`（如 `./awr.ps1 find "关键词" --format md`）；若在 DRL skill 目录下运行 DRL 的研究命令，才使用 DRL 自己的 `drl.ps1`。


1. **cp314t wheel 陷阱**：PyPI 的 free-threaded wheel（`cp314-cp314t-win_amd64`）在标准 Python 3.14 上**加载即炸**（numpy 实测）。装包只认 `cp314-cp314-win_amd64` 或 `py3-none-any`。
2. **pip 解析依赖用闭包**：`pip install <pkg> --target <dir> -i https://pypi.tuna.tsinghua.edu.cn/simple`——手工剥洋葱会漏 20+ 间接依赖（crawl4ai 实测 113 包）。
3. **PyPI 官方源 SSL 会断流**：所有下载脚本带 ≥8 次重试 + 大小校验；大文件用镜像。
4. **crawl4ai 浏览器启动**：**不要**用 `executable_path`（0.9.6 已删）或 `chrome_channel`（仍找 headless-shell）——用 **CDP 模式**（适配器已封装：自启 chromium `--remote-debugging-port` → `/json/version` → `browser_mode="cdp"`）。
5. **patchright 浏览器布局**：需要 `vendor/pw-browsers/chromium-1248/chrome-win64/chrome.exe` 的 junction——适配器 `pw_browsers_layout()` 首跑自建，**打包时 junction 被跳过是正常的**。
6. **改适配器内容会破坏 hash 锁定测试**：跑测试拿 `E - expected / E + actual` 对，把测试里的旧 sha256 写回；**不要**改 fixture hash（那是取证证据）。
7. **sync 规则**：`../deep-research-loop/scripts/sync_roots.py --check`（在 DRL skill 目录下运行 `python ../deep-research-loop/scripts/sync_roots.py --check`） 必须报 `no drift`；新增适配器要手动复制到 AWR（sync 只同步两边都有的同名文件）。

## vendor 结构速查

```
vendor/
├── runtime/{crawl4ai,extract,scrapling}   三个 Python 栈（sys.path 顺序见 vendor/README.md）
├── browser/chromium                      浏览器二进制
├── node/mdream/                           JS 包（用 vendor 内 node.exe 跑）
└── pw-browsers/                           playwright junction 层（自建）
```

**改 vendor 前必读 `vendor/README.md`**（依赖矩阵 + 加新工具规则）。



## 侦探模式（OSINT 公开信息调查）

> 完整方法论在 `../deep-research-loop/references/osint-playbook.md`（DRL skill 的 OSINT playbook）（目标类型 → 工具链 → 证据格式 → 报告结构）。
> 这里只放 agent 上手用的速查。

### 工具矩阵（vendor/runtime/osint 已随包分发，零安装）

| 目标 | 命令 | 覆盖 |
|---|---|---|
| username | `research_openosint.py username <handle>` | 78+ 站点一次性扫（sherlock 引擎） |
| username（深度） | `research_maigret.py --username <handle> --output-dir <dir>` | 3000+ 站点 + profile 解析 |
| username（快扫） | `research_sherlock.py --username <handle> --output-dir <dir>` | 400+ 站点（122 命中实测） |
| email | `research_openosint.py email <addr>` | 注册枚举 + 泄露面 |
| email | `research_holehe.py --email <addr> --output-dir <dir>` | 站点注册检测 |
| email（头像） | `research_gravatar.py` | Gravatar 资料 |
| domain/IP | `research_openosint.py shodan <ip>` | Shodan/VT/DNS 面 |
| domain | `research_domain_recon.py`（或 `awr.py domain <name>`） | 子域枚举、主机/IP、MX 记录（无 API key；不是注册人 WHOIS） |
| 批量 | `research_openosint.py multi <targets.txt>` | 多目标扫描 |

### 侦探三原则（必须遵守）

1. **证据链而非结论**：每条断言挂 来源URL + 时间 + 置信度 + 复现命令。
2. **负面证据入账**：查过没命中的源也要记录（boundary receipts）。
3. **交叉验证**：单工具命中=线索；≥2 独立来源一致=事实。

### 防误判三条（每次报告前自检）

- Sherlock/Maigret 命中必须**正文二次验证**（软 404 假阳性是常态）
- WHOIS 隐私保护 ≠ 无注册人
- 同名不同人：常见姓名必须 ≥2 条独立特征交叉

### OSINT runtime 说明

`vendor/runtime/osint`（132 包）= sherlock-project + maigret + holehe + openosint 2.40
（16 工具 + MCP server）。适配器自动把 vendor 的 `bin/` 与 `PYTHONPATH` 注入子进程，
**系统不需要装任何 OSINT 工具**。

## 互联网侦探：失传媒体与物证溯源（《互联网大冒险》蒸馏）

> **AI Agent 防呆**：进入侦探模式先读 [`references/red-team-failure-case.md`](references/red-team-failure-case.md) 与完整方法论 [`references/internet-detective-playbook.md`](references/internet-detective-playbook.md)；研读报告见工作区 `bili-detective/互联网大冒险-侦探方法研读.md`。
> 完整方法论、六路取证与七案拆解见 `references/internet-detective-playbook.md`；研读报告见工作区 `bili-detective/互联网大冒险-侦探方法研读.md`。
> 适用：网图/表情包母本、老广告曲/罐头音乐、古早小游戏隐藏内容、禁曲都市传说、老论坛帖、老照片地点的"最早出处 / 真正作者 / 原始母本"考据。

**循环**：R0 写成可检验问题与时间锚点 → R1 固定物证（哈希/元数据/快照）→ R2 立互斥假说 → R3 沿载体找未二压母本 → R4 六路取证（物证/档案/谱系/现实/人/否定证据）→ R5 ≥2 条独立证据同向才升高置信 → R6 结案（含"查无 / 数据已灭失"）→ R7 有新证据就换源纠错。

**新增 `detective` 工具**（脚本 `scripts/engine/research_provenance_trace.py`，标准库优先；图片比对需 Pillow、音视频元数据需 ffprobe，缺了自动降级；DRL 的 `scripts/` 为唯一源，本侧为同步副本）：

```bash
python awr.py run detective inspect SAMPLE      # 哈希/魔数/EXIF/调色板/GIF帧时长/编码器标签/ZIP目录/URL与软件signals
python awr.py run detective compare MASTER CAND # 字节一致 + dHash/aHash + 直方图交集 + 32×32均差 → verdict
python awr.py run detective wayback URL --prefix --from 2000 --to 2012 --all   # CDX抓取时间线 + digest内容版本簇
python awr.py run detective add --evidence case/evidence.jsonl --claim "..." --confidence high --source ... --method ...
python awr.py run detective report --evidence case/evidence.jsonl --out case/report.md
python awr.py run detective sources --query wayback   # 平台/资源地图：这个线索历史上在哪个平台、怎么拿到的
```

读取层照常用 `awr.ps1 get <URL>`（B 站视频、旧帖快照、新闻/博客）；`inspect` 与 `compare` 是本地物证鉴定，`wayback` 是唯一联网的档案考古子命令（`sources` 为本地查询）。

**平台与资源地图（回看 7 期 1080p 画面 + OCR 字幕核对，`RESOURCE_MAP` 59 条；详细见手册 §八–§十一）**：遇到新线索先跑 `detective sources --query <线索>`，每条给出 `use / access / cases / caveat`。核心通道：QQ音乐·网易云·百度百科·百度知道·贴吧·豆瓣·微博·小红书·B站·YouTube（公开页/API）→ Wayback/CDX 存档原文（用 `web.archive.org/web/<ts>id_/<原URL>` + view-source）→ Internet Archive·DiscMaster（Celebration Sounds ISO、400+ SF2 老音源）→ GitHub（FFmpeg commits、adl-piano-midi、ComMU-code 等 MIDI 仓）·Hugging Face（Pub-Piano-MIDI-Dataset、MidiCaps）→ Pangle 官网/renderer_v1.js+固定 CDN（`curl.exe -sI` 看 Last-Modified/ETag）、10 款编曲 App 的 APK → AcoustID API+fpcalc、AudioTag.info、MidiShow → 自写 PowerShell/Node/Python 脚本（verify_early_dates.js、audit_10_mobile_apps.js、inspect_mp3_hex.py、compare_00_and_21_textures.py、fpcalc 批量扫描）→ 图寻·Google Maps·韩国国家遗产厅名录·公园旧官网/韩国报纸旧库/KBS → 评论区、观众私信、原作者发帖、公开征集。**获取方式的边界**：关停/清空（Egloos 2023-06-16、MOP 2021 停发帖+里屋 2014 数据全丢、韩国老图床）只能靠最后快照或硬盘收藏；AcoustID 本地 fpcalc + 官方试用 key lookup 可用（正式需注册；当前 results=[]）；AudioTag 网页要人机验证/API 要 active key（ShazamIO 替代已通）；图片/视频/ISO/APK/数据集体量见手册 §九。

**2026-12-20 实测复现（手册 §十二；原始回执 `bili-detective/repro/probes.jsonl`）**：✅ QQ音乐 `smartbox_new.fcg`、网易云搜索 API、MusicBrainz API、GitHub FFmpeg commit `bc35df2`、Hugging Face Pub-Piano、DiscMaster（`/search?q=Celebration+Sounds` → `/browse/27595/Celebration%20Sounds.iso/pc/sounds/aiff/hallowen` 列出 `scarsong.aif` 2m2s）、IA `metadata/CelebrationSounds`（ISO 475,590,656 B）、Wayback 4399/Kongregate/Egloos 快照、Google Maps、Wikipedia API、yt-dlp 搜索均实测 200。🟡 百度百科直连 403 → `awr.ps1 get` 或 `r.jinaai.cn`（`Suspense opening` 由 AWR get 取到 2022 Wayback 快照）；百度贴吧直连 403 → AWR get 可读；百度知道/微博直连弱 → 搜索快照。🟡 巴哈姆特单帖可经 `r.jinaai.cn/https://forum.gamer.com.tw/G2.php?bsn=12259%26sn=4306` 读（内层 & 要编码为 %26；首页 www.gamer.com.tw 仍 CAPTCHA）；直连 forum.gamer.com.tw TLS 失败、Wayback availability 空；MidiShow 经 CloakBrowser `--wait-ms 30000` 实测通过（root/search 真内容，等 10s 只有“请稍候…”；判读要看 title/text_chars）；Pangle CDN 仍 200 但已变为 272,970 B / Last-Modified 2026-12-18（视频的 2022-08-08/289,965 B 已非当前值），旧音频需旧 APK/存档；Flash8 的 Wayback 条目页当前空/404 → 用 DiscMaster 替代。`detective wayback` 已加 3 次重试退避。通用回退：`drl.py websearch`（bing_cn 实测可用）、`awr.ps1 get`、`r.jinaai.cn/<URL>`。

**Cloudflare 保护页优先走 CloakBrowser（最强）再试 Scrapling**：① `python scripts/runtime/research_cloakbrowser.py --url <URL> --output-dir <DIR> --wait-ms 30000 --timeout 150` —— 实测 MidiShow root/search 在等足 30s 后通过挑战（title 真实、text 3,542/4,245 字）；wait-ms 10000 只有“请稍候…”65 字；必须检查 title/text_chars。② `python scripts/runtime/research_scrapling.py --url <URL> --output-dir <DIR> --mode stealth --solve-cloudflare --timeout 180`（fast 模式只是 TLS 指纹）—— 实测 MidiShow 仍停“请稍候…安全验证”、APKPure 超时、APKCombo 搜索页仍挑战。即使 exit=0/status=ok，也必须看标题与正文是否为真内容，否则如实记 CAPTCHA 边界；APKPure 页面仍被拦可用 `d.apkpure.com` 直链。

**贴吧访问（2026-12-20 实测，防呆）**：`awr.py get https://tieba.baidu.com/f?kw=...` 与 `/f/search/res?...` 均为 `WALL_CAPTCHA`；不要据此判整个贴吧不可读。列吧首页/吧内搜索用随 skill 自带的 aiotieba 4.8.4 适配器：`python scripts/adapters/baidu/research_tieba_aiotieba.py --action threads --forum 失传媒体 --page 1 --limit 20 --output-dir <DIR>`；`--action search --forum 失传媒体 --input "求" --page 1 --limit 30 --output-dir <DIR>`。输出 `tieba-aiotieba-result.json` 的 `items[].tid/title/reply_count`；再用 `awr.py get https://tieba.baidu.com/p/<tid> --format json --budget 120 --max 250 --full --no-cache --save out.json` 读楼层。多数 `/p/` 帖可读但不保证；`status=ok` 只表示拿到候选/列表，不等于问题已解决；不要声称贴吧反爬“完全解决”。

**判读纪律（最先踩的坑）**：

1. 平台歌手/标题/百科/AI 答案都可能是二手污染（`Flash 8` 是素材站不是歌手；改名重传 + 新建词条的"作者"可完全虚构）。
2. 先验证最顺耳的假说：找能杀死它的时间线、资产或发行日期矛盾。
3. 二手转码的"电子包浆"会毁掉音色/色深/EXIF——找母本（原始 WAV、640×480 母图、官方原包）并用哈希确认样本一致。
4. 区分：创作时间 ≠ 上传时间 ≠ 编码器版本时间窗 ≠ 成为梗的时间；上传者 ≠ 搬运站 ≠ 版权方 ≠ 作者。
5. 否定与失败要入账：`8851 张 0 命中`、`16 万首 0 命中`、`原站图 404 / 平台关停` 都是证据；承认"败北"并公开悬赏，优于编故事。
6. 评论区是线索不是证据；收到新证据就该换源纠错。

## 调查纪律：源平台优先，找不到 ≠ 不存在（精简）

> 完整方法论见 [`references/internet-detective-playbook.md`](references/internet-detective-playbook.md)；最容易犯错的 5 条如下，执行前先对照。

1. **先查源平台，再查二手传播**：原语言、原作者/社团、官网、旧留言板、存档、评论/口述/视频原声优先；B站/贴吧/知乎/公众号常是下游转述，不能证明源头没有。
2. **“未找到/不可得”是高危否定**：必须做反证式检索（旧平台迁移、URL 重定向、原生百科外链、多轮不同时段存档）；一个失效 URL 不等于原帖不存在。
3. **不要用元数据/标题/自动字幕代替内容取证**：评论、弹幕、口述、旧站存档、视频原声都要下钻到原件；关键处下载、逐帧/核听。
4. **新证据出现就重写结论与证据等级**：中心句、置信表、联合假说、红队旧 `pass` 立即冻结；不得“标题已定稿、细节慢慢补”。
5. **红队要独立且能用原始工具**：给红队只读平台工具、原始回执和反证方向，不让它只审主代理摘要；流程完成感/哈希齐全不等于真相已证。

## 目录结构（一眼看懂每层是什么）

| 路径 | 是什么 | 谁在用 |
|---|---|---|
| `awr.py` / `awr.ps1` | 命令入口（Windows 用 ps1，内置 UTF-8 修正） | 你 |
| `SKILL.md` | 本文件：用法 + 防呆 | 你 |
| `AGENT_CONTRACT.md` | 返回信封契约（schema/item_kind/缓存） | 你（读结果前看） |
| `agent_wholly_reach/` | **主包**：cli / url_router / bypass_kernel / registry / channels / evidence | 运行时 |
| `scripts/` | 随包脚本，数量以当前登记为准 | 路由按名 subprocess 调用 |
| `tests/` | 1072 个离线测试（`pytest --collect-only -q` 收集口径；不联网） | 改代码后跑 |
| `references/` | 证据/边界/历史报告 | 排查时看 |
| `assets/` | 运行时工具 + live-receipts 历史凭证快照（打包时排除） | 运行时 |
| `vendor/` | 内置运行时：cloakbrowser（含 Chromium）、scrapling、curl_cffi | 无 pip 也能跑 |
| `MANIFEST.md` / `README.md` / `UNRESTRICTED.md` / `CHANGELOG.md` | 交付/人类/解锁层/历史 | 人 |
| `pyproject.toml` / `requirements*.txt` | Python 打包 | 安装 |

**改代码的规则**：适配器改动在 `deep-research-loop/scripts/` 做（唯一源），然后
在 AWR skill 目录运行 `python ../deep-research-loop/scripts/sync_roots.py`（或进入 DRL skill 目录运行 `python scripts/sync_roots.py`）同步到 AWR；AWR 独有的（`agent_wholly_reach/` 包、SKILL.md、
references/）直接在 AWR 改。改完跑两个 skill 的全量测试。
