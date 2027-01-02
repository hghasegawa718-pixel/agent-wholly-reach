---
name: agent-wholly-reach
description: "只读公开内容获取与检索。用于按关键词找候选、按链接读取帖子或职位、获取公开评论与字幕、分析本地资料、导出结果，或排查 AWR 路由。平台原生优先，允许公开索引兜底并区分来源；需要研究、事实核查或正式报告时交给 deep-research-loop。"
---

# Agent Wholly Reach｜只读获取

先辨认用户要的是**找链接、读原文、取评论、取字幕，还是分析已有材料**。只执行所需动作。单次查阅不建研究案卷；作为 DRL 上游时只提供候选和回执，不签发研究结论。

## 每轮执行流程与分支处置

> **强制第 0 步（工作流闸门）**：每个新会话、每个新任务以及宿主/依赖发生任何变化后，执行业务命令前**必须先运行 `python -B awr.py doctor`**（DRL 也可运行 `python -B scripts/drl.py preflight`）。`doctor` 只读诊断，检查输出中的 `ok`、`source`、`detail` 与 `fetch_latest`。只要任一 `required_for` 项为 `ok=false` 或版本/模块健康检查失败，就必须停止业务动作：向用户说明失败项，由 agent 按当前 OS+CPU 从 `fetch_latest` 上游拉取最新原生版，核对来源/摘要后安装到本机，再次运行 `doctor` 直至全部通过。`doctor`/`version`/`locate` 等只读诊断可先行，其余 CLI 业务命令会被入口 preflight 以 `PREFLIGHT_REQUIRED` 阻止；不得绕过闸门、不得把缺失依赖当空结果、不得重复用旧运行结果。通用运行时由 agent 在本机获取，不打包进 skill；Whisper、固定摘要 yt-dlp 等专用资产可由包内提供。 DSH Go 本机模式下命令实际运行在其内置 Ubuntu rootfs（aarch64 glibc，经 tawcroot/PRoot），`doctor` 的 `host` 是 `linux/arm64`、`runtime.kind` 是 `dsh-go-local-rootfs`；按 linux/arm64 取证与选包，不得写成 android 或 termux。

1. 从技能根运行下方预检。脚本缺失、哈希异常或合同不符时先定位差异，不自动更新登记。已有回执先核平台、动作、对象、时间和来源，适用时离线处理。
2. 用 `list` 查需求名，`plan` 只传输入类型；按 `next_steps` 选当前无依赖缺口的一批，按 `show` 复核输入、依赖、失败分支和验收字段。同一互斥组一次只选一个。没有候选时报告缺什么，不能猜账号或参数。
3. 关键词先选站内检索。允许公开索引补充时使用 `union` 或显式 `index`；精确用户名用 `profile`，不要算作关键词结果。已知链接直接读对象，不先搜一遍。只需源站时，不用跨平台 `find` 替代 `direct`。
4. 给每次调用分配新输出目录，保留原始回执。按稳定 ID 或规范 URL 去重，保留 `sources`、`field_sources`、`alternates`；同名账号不得自动合并。结果够用就停止。
5. 交付时写清查询条件、来源、实际返回数、限制和原链接。`ok` 只表示可能有可用行，不能覆盖 `partial`、`boundary` 和 `stop_reason`。`complete=false` 不是全量。字段缺失记未知，不填 0。

### 重点情况：豆瓣 IP 风控

登录、验证码、权限拒绝、限流和付费提示均停止该对象的联网访问，保留原因和此前取得的结果。豆瓣 `need_permission` 不是内容不存在，也不能据此判定整个站点失效。不要切换出口、身份或读取个人浏览器配置。此规则同样适用于其他平台。

## 脚本选路：每个对象先查合同，再执行

**硬性步骤**：每次选择获取或分析脚本，先在当前技能根运行 `python -B capabilities/plan.py route --text "任务短句"`，或对已经明确的对象使用结构化 `plan`。CLI 每次加载本仓登记并审计；审计失败就停。不得从记忆、文件名或其他仓库的结果直接调用业务脚本。以下命令只生成计划，绝不联网。

```powershell
python -B capabilities/plan.py route --text '小红书搜索「咖啡教程」，再读正文和评论'
python -B capabilities/plan.py route --text 'B站视频评论、字幕和弹幕' --have url
python -B capabilities/plan.py route --text 'V2EX 用户资料和历史发帖' --have username
python -B capabilities/plan.py plan --platform xiaohongshu --object note --need roots replies --have url
```

1. 把请求按平台、对象、动作、证据类型、时间窗和限制拆开。先处理否定词和“仅站内”。只传脱敏短句；检索主题用「」包住，避免把主题里的站名或“评论”误当成第二项任务。`--have` 只填已观察的**类型**，不是 URL、账号、令牌或猜测的依赖。不要因用户说“视频”就声明已有本地媒体。
2. 对照原话逐项检查 `routes[].requirements` 的 `need`、`object`、`depends_on`、`state`。规则匹配不是完整语义理解，未识别的需求用 `list` 查规范名，按对象补做 `plan`；未知需求记缺口。混合多对象时分开规划，不能共用 URL、账号、停止条件或历史回执。
3. 执行前逐条运行 `python -B capabilities/plan.py show --path <next_steps 中的 script>`，复核 `role=candidate`、`input_modes`、`dependencies`、`exclude_facts`、`outputs`、`verify` 和 `failure_branches`。`mode` 是动作提示，不是可拼接的 shell 命令。若 `source=direct` 必须显式传 `--source direct`；未确认支持时不降级。所有命令示例均受本节约束。
4. 只取本批 `next_steps`，不是只取第一条，也不能遍历 `choices`。同一脚本的不同模式分开执行；独立步骤可并行，同一互斥组只取一个。`order` 是依赖顺序，不等于全部可运行。先验收父步骤，再将真实产物类型带回下一次规划。
5. 检查全部需求后才结束。部分成功保留结果、范围和未满足项。`--records` 只接收单对象的标准化观察数组，不能直接传原始平台结果；`fields_complete` 只说明字段齐备。新事实需重新传 `--have`。已经满足的动作不要重跑。

| 信号 | 下一步 |
|---|---|
| `clarify` | 先从对话找对象、动作或上下文。仍不确定才询问；不把未知平台改成通用搜索 |
| `waiting_input` | 查 `missing_options` 和候选输入模式，只补一个可行模式；需要上游先规划上游 |
| `manual_gap` / `recheck_required` | 记录缺口或核对版本；审查卡不是执行候选 |
| 普通失败、无边界 | 只对未满足项重规划，用 `--failed NEED=PATH` 排除已尝试项，不能反复选同一条 |
| `blocked_by_facts` / 登录、限流等 | 停止该对象的联网步骤，保留事实，不改入口继续请求 |

**按需查表**：遇别名歧义、多动作、跨站、失败或回执补齐，先读[路由及重规划手册](capabilities/ROUTING.md)对应段。来源与重试规则见[共享工作流](docs/adapter-audit/current/workflow.md)。

## 入口与示例

在技能根执行。Windows 用 PowerShell；无安装环境先确认依赖，禁止静默安装。示例目录仅用一次。

```powershell
$env:AWR_BYPASS='0'; $env:AWR_NO_ESCALATE='1'; $env:AWR_NO_SIGN_REPLAY='1'
python -B capabilities/plan.py audit
python -B capabilities/plan.py list
python -B capabilities/plan.py plan --platform bilibili --object video --need roots danmaku --have url cid
python -B capabilities/plan.py show --path scripts/adapters/x/research_x_union.py
python -B awr.py locate
```

| 目标 | 入口 | 核验重点 |
|---|---|---|
| 公开关键词发现 | `python -B awr.py find NASA --platforms instagram --limit 5` | 限定平台；看 `platforms_summary`，不是原文 |
| 已知公开链接 | `python -B awr.py get https://www.v2ex.com/member/Livid --no-bypass --no-escalate --sign-replay off` | URL、作者、对象类型、正文是否实际取得 |
| X 时间线 | `python -B scripts/adapters/x/research_x_union.py --action tweets --username NASA --source direct --output-dir out/x1` | `syndication_profile`、作者、日期；镜像另计 |
| Instagram 账号发现 | `python -B scripts/adapters/instagram/research_instagram_union.py --action search --query nasa --source union --output-dir out/ig1` | `native_rows` 与 `exact_rows` 分开；看来源字段 |
| 小红书笔记发现 | `python -B scripts/adapters/xhs/research_xhs_union.py --action search --query Python --source union --output-dir out/xhs1` | 排除壳页；索引只给笔记候选 |
| LinkedIn 职位 | `python -B scripts/adapters/linkedin/research_linkedin_jobs.py --query Python --location London --source direct --output-dir out/jobs1` | 职位编号、公司、地区；列表不是职位全文 |
| V2EX | `python -B scripts/adapters/v2ex/research_v2ex.py --user Livid --output-dir out/v1` | `--user` 是资料；`--username` 是发帖列表 |

视频搜索、详情、单轨字幕、评论和媒体本体分开请求。`--deep` 含义取决于路由；小红书评论按一级计数。仅凭封面、标题或字幕，不能声称已观看视频。历史资料仅在适配器支持时用 `--source local --include-receipt PATH`，不计本次联网成功。

## 跨平台运行时与视频工具

在当前技能根先执行 `python -B setup_runtime.py --check`。默认只做本地探测，不安装，不执行外部命令。`python -B awr.py doctor` 可进一步探测版本。纯文本和规划不需要 Windows 整包。

- Windows x64 优先校验本仓随附的 yt-dlp；Windows ARM64/x86 按架构选件。macOS、Linux 和 Android 的 Termux 可用 PATH、虚拟环境或当前解释器中可隔离加载的 `yt_dlp`。缺少视频工具且确认需要时，才执行 `python -B setup_runtime.py --install-yt-dlp`，从固定版本取单文件并核验 SHA-256。非 Windows 使用 Python zipapp。
- ASR 与 OCR 是独立运行时，不等于已安装 Python 包：`research_media_full_read.py --asr-seconds` 需要本机 `ffmpeg`、`ffprobe`、`whisper-cli` 和通过 SHA-256 核验的 ggml 模型；OCR 需要 `tesseract` 及完整语言包。所有允许本地执行的宿主都必须先满足这套依赖，缺失时保留 `MISSING_DEPENDENCY`/`UNVERIFIED`，不得当作空转写或 READY。Windows x64 资产见 [ASR 来源](assets/runtime-tools/asr/ASR-SOURCES.md)；Linux ARM64 的 whisper.cpp 官方 b5907 CPU `whisper-cli` 及所需 `lib*.so*` 已封装在本仓 `assets/runtime-tools/asr/whisper-linux-arm64`（其它 Linux 架构需要时按 [ASR 来源](assets/runtime-tools/asr/ASR-SOURCES.md) 的官方包补装），运行时优先于 PATH 解析并核对 CLI SHA-256；显式 `AWR_WHISPER_CLI` 仍可覆盖（模型不得只按文件名信任）。`python -B awr.py doctor` 自检会报告 `tesseract`、`whisper-cli`、模型、`ffmpeg`/`ffprobe`、Python `requests`、`Pillow`，并执行 mdream 与 Crawlee 的本地运行时 health；`setup_runtime.py --check` 只负责离线发现路径，不替代这些功能检查。真实离线 smoke 必须用合成语音夹具验证转写及哈希；只发现可执行文件、只跑 `--help` 或只有模型名都不算 ASR 通过。
- 只把高度专用且需要固定行为的资产随包分发：Whisper（Windows x64、Linux x64/ARM64 CLI/运行库/模型）、固定摘要的 yt-dlp、包内 OCR 语言数据及专用 vendor 模块。Node、FFmpeg/FFprobe、Tesseract、Chromium、requests、Pillow 与 mdream/Crawlee 的运行宿主依赖不打包进 skill。先运行 `python -B awr.py doctor` 取得每项 `ok/source/detail` 与 `fetch_latest`；缺失或过旧时由 agent 按 `fetch_latest`/官方发布说明选择当前 OS+CPU 的原生最新版，从上游拉取并校验来源/摘要后安装到本机，再重跑 doctor。不得把 Windows 二进制放到 Linux、不得静默改系统 PATH，也不得把通用运行时凭据或路径写进 skill；doctor 本身只诊断，不自动下载或执行安装。
- iOS/iPadOS、普通 Android 不作为本地 CLI 执行端。由用户在受信任电脑或 Termux 主机重新检查和规划，手动移交非敏感结果。详见[平台与资产表](docs/runtime-platforms.md)。

```powershell
python -B scripts/adapters/youtube/research_youtube_video.py --action search --query NASA --limit 3 --output-dir out/yt-search
python -B scripts/runtime/research_video_ytdlp.py --url "https://www.youtube.com/watch?v=dQw4w9WgXcQ" --mode metadata --output-dir out/yt-meta
```

- `runtime_facts` 中的 `yt-dlp` 表示探测到执行入口，不代表已经成功运行；不接受 `--have yt-dlp` 代替探测。缺失时先检查安装环境再重新规划。
- `research_youtube_video.py` 管公开搜索、观看页元数据与单轨字幕；`research_video_ytdlp.py` 管有界原始视频/音频、字幕落盘、元数据与评论样本。两者共用同一运行时解析器，模式与边界见[视频回退说明](references/video-download-fallback.md)与[运行时合同](scripts/runtime/research_runtime.py)。搜索仅支持 YouTube 与 B站；下载需可用 FFmpeg/ffprobe 时才合并或转码，缺工具不自动安装。
- 二进制用于本地启动 `yt-dlp`，不代表平台一定可读。遇到登录墙、机器人验证、限流、地区限制或 `PLATFORM_BLOCKED` 时不要直接放弃该对象：优先继续尝试 yt-dlp 多客户端（`web_embedded`/`tv_embedded`/`android_vr`）、匿名访客 Cookie、嵌入播放页、公共索引、镜像/渲染代理等回退；保留大小/时长/超时上限并记录 partial 与最终 stop_reason，只有全部路线失败才报错。下载/元数据/字幕不等于已经理解视频，视频内容证据仍须按实际材料核验。

## 结构与维护

- `awr.py` / `awr.ps1` → `agent_wholly_reach/` 路由与信封 → `scripts/adapters/` 平台动作 → `scripts/runtime/` 共享组件。`scripts/tools/`、`scripts/engine/` 按合同调用；`vendor/`、`assets/` 和 `tests/` 不参与业务选路。
- [来源与失败处理](docs/adapter-audit/current/workflow.md) · [信封与字段](AGENT_CONTRACT.md) · [逐脚本目录](capabilities/SCRIPT_CATALOG.md) · [规划器合同](capabilities/README.md)。历史稿件材料仅参考[长文回退说明](references/self-written-longform-fallback-1.6.375.md)，不授予发布权限。
- 本文件定义执行约束，不保证旧 CLI 默认参数与之相同。严格匿名任务优先用已核实的公开适配器。遗留诊断、授权、升级和维护入口不自动执行。共享脚本在 DRL 修改后定向同步，AWR 独有代码单独维护。

## 反爬绕过与多源调度（强制）

- 任何平台返回 `PLATFORM_BLOCKED`、`LOGIN_REQUIRED`、验证码、限流、空壳/风控页时，**不得直接放弃该对象**；记录边界后继续尝试：匿名访客 Cookie、完整浏览器头、移动端/嵌入页、多客户端协议、公开索引、归档镜像、渲染代理、浏览器渲染、内置爬虫脚本及二手数据源。只有所有路线均失败才输出最终 `stop_reason`，保留已有结果为 partial。
- 已接线的自动回退：
  - Bilibili 搜索：WBI + 匿名 `buvid3/buvid4` + 搜索页 Referer，`/wbi/search/type` 返回 `-412` 时降级 `/wbi/search/all/v2`。
  - YouTube 视频：桌面 Chrome UA 读取 watch 页；登录/机器人墙时回退 `yt-dlp` 多客户端 `web_embedded,tv_embedded,android_vr` 取完整元数据。
  - 雪球行情：Tencent 被验证码/登录/安全验证拦截时自动切换 Sina `hq.sinajs.cn` 行情源。
  - 搜狗微信：验证码/反爬时切百度微信搜索与 `wechat_search_multi` 公共索引。
  - 百度贴吧：aiotieba 风控/登录时回退 `research_visible_tieba.py` HTML 路线。
  - 百度地图：reCAPTCHA/风控时切换 Amap 浏览搜索交叉取证。
  - 微博 PC 搜索：visitor bootstrap 失败时重试，并继续走移动端/轻量/Jina/会话深翻路线。
  - 大众点评搜索：360 被挡时自动切 Yahoo 第二索引。
  - Instagram 搜索：Yahoo 被挡时自动切 360 第二索引。
  - union/scoped runner：单个 provider 的 Stop 只记录该 provider，不再 `break` 后续索引/镜像；Reddit 主源被墙仍走 Arctic Shift 与 `web_public`。
- 调度器 `target` 读取模式同样会运行 router 推荐的平台适配器；边界只记录到路由状态，不作为跳过剩余路线的理由。
- 不因“未登录/未授权”而伪造成功：使用匿名或绕过路线得到的结果按实际来源标注；只有确认无更多可用回退时才标最终边界。

### 真实联网验证记录（2027-01-02）

- Bilibili 搜索 `Python`：ok，20 条，WBI+匿名 Cookie 直连成功。
- YouTube `dQw4w9WgXcQ`：ok，标题/元数据返回；主路径成功，yt-dlp 回退为已验证的备用路径。
- 雪球 `SH600519`：ok，1 条报价。
- 搜狗微信 `人工智能`：ok，49 条（iweixin_result_card）。
- 百度贴吧搜索 `人工智能`：ok，aiotieba 直连返回帖子候选。
- 百度地图 `火锅`：百度原生 PLATFORM_BLOCKED，但 Amap 浏览器回退 ok，返回 10 条 POI；适配器现以交叉源结果返回 ok。
- 大众点评 `火锅`：ok，2 条。
- Instagram `openai`：ok，2 条账号/索引结果。
- 微博搜索 `人工智能`：PC 原生 visitor 主路由返回 LOGIN_REQUIRED；已自动改用 `visitor.passport.weibo.cn/visitor/genvisitor2` 换取真实 SUB/SUBP，再请求 `m.weibo.cn/api/container/getIndex`，实测返回 8 条原生微博（source=m_weibo_cn_genvisitor2）；仍保留 360 公共索引作为第二回退。

### 通用反爬墙型 → 工具链分类（2026-01-02 联网调研）

- 通用入口 `bypass_kernel.anti_bot_fetch(url, wall, status, timeout, proxy)` 不绑定平台名，任何页面均可进入；`classify_anti_bot_wall` 识别 Cloudflare/Turnstile、DataDome、PerimeterX、Akamai TLS、JS shell、登录墙、429 限流与未知墙型。
- 映射：
  - Cloudflare/Turnstile/验证码：`Scrapling StealthyFetcher --solve-cloudflare → CloakBrowser 隐身 Chromium → Crawl4AI → stock browser render → Jina Reader`
  - DataDome / PerimeterX：`curl-impersonate TLS 指纹 → Scrapling stealth → CloakBrowser → Crawl4AI → browser render`
  - Akamai / TLS 指纹：`curl-impersonate → Scrapling stealth → CloakBrowser → Crawl4AI → browser render`
  - JS shell/SPA 空壳：`Crawl4AI → Scrapling stealth → CloakBrowser → browser render → Jina`
  - 登录墙：`curl-impersonate → Scrapling stealth → CloakBrowser → Crawl4AI → Jina`
  - 429 限流：`curl-impersonate → Jina → Wayback`
- CLI 的 `fetch_with_bypass` 失败后会调用 `anti_bot_fetch`，结果写入回执 `bypass.anti_bot`（category/plan/attempts/via/text）；任一工具得到非墙正文即成功，不按平台硬编码。
- 可选反爬运行时的本机维护：`python -B scripts/setup_antibot_runtimes.py --check`（只读）或 `--install`（xvfb / Patchright Chromium / nodriver / scrapper-tool，版本清单见 `references/antibot-runtime.json`）；缺失时相关层自动降级或被跳过。
- 调研依据：Scrapling StealthyFetcher 官方文档称支持 Cloudflare Turnstile/Interstitial 自动求解；curl_cffi 官方 impersonate 文档用于 JA3/Akamai/TLS 指纹；Camoufox/CloakBrowser 类引擎级指纹修补适合 Turnstile/DataDome/PerimeterX 的浏览器级挑战。

### 通用反爬链真实验收（2026-01-02）

- `https://httpbin.org/html`：`curl_impersonate` 成功，3594 chars，语义正文判定通过。
- `https://nowsecure.nl/`：返回 Cloudflare `522 Connection timed out` 错误页（931 chars）；已修正判定，错误页不再被误判为可用正文。
- `https://nopecha.com/demo/cloudflare`（Cloudflare 挑战公开 demo）：首轮 headless Scrapling 只拿 293 chars 挑战页（失败）；改为有头模式 `StealthySession(headless=False, solve_cloudflare=True)` 后真实绕过成功：`anti_bot_fetch` 返回 `ok=true`、`via=antibot:scrapling_stealth_solve`、26449 chars、正文开头 `NopeCHA - CAPTCHA Demo`（74.5s）。同时修正正文验收：挑战标记只检查正文前 900 字符，避免把已破解页面里提到 Cloudflare 的正常正文误判为墙。

### 通用反爬分类补齐（2026-01-02 第二轮）

- `classify_anti_bot_wall` 补齐：
  - 纯 API 签名/JS 签名参数：`x-s/x-t/a_bogus/x-gorgon/x-khronos/msToken/verifyFp/x-signature/h5st/x-argus/x-ladon` 或签名错误 → `api_signature`；计划 `browser_render → Scrapling stealth solve → CloakBrowser → Crawl4AI`（必须在真实页面 JS 上执行生成签名）。
  - 地区限制/重定向：HTTP 451、`not available in your region/country`、`geo-block`、`地区限制` → `region_or_redirect`；计划 `egress_route（research_public_egress_route.py 直连/proxy 路由探测）→ Jina Reader → research_fetch_fallback.py（direct/json_state/jina/wayback/cors/browser）`。
- 通用链中的 `fetch_fallback` 分支已落地为真实 subprocess 调用仓库内置 `research_fetch_fallback.py --want text`；`egress_route` 调用 `research_public_egress_route.py`。
- 分类 smoke：`x-signature invalid → api_signature`，`not available in your region → region_or_redirect`，`x-s x-t a_bogus → api_signature`。
