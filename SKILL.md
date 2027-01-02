---
name: agent-wholly-reach
description: "只读公开内容获取与检索。用于按关键词找候选、按链接读取帖子或职位、获取公开评论与字幕、分析本地资料、导出结果，或排查 AWR 路由。平台原生优先，允许公开索引兜底并区分来源；需要研究、事实核查或正式报告时交给 deep-research-loop。"
---

# Agent Wholly Reach｜只读获取

只做链接、正文、评论、字幕和已有材料的获取；单次查阅不建研究案卷。需要研究结论或报告时转 `deep-research-loop`。

## 硬性流程
- 每个任务先跑 `python -B awr.py doctor`；`required_for` 项不通过就补齐并重跑（未通过时业务命令会被 preflight 拦）。DSH Go 宿主是 linux/arm64 rootfs。
- 选脚本先跑 `python -B capabilities/plan.py route --text "任务短句"` 或结构化 `plan`（只规划，不联网）；只执行 `next_steps`，执行前用 `show --path <script>` 核输入、依赖、验收和失败分支；`mode` 是提示，不是命令。
- `--have` 只填已观察的类型，未知需求用 `list`；同一互斥组只取一个，结果够用即停，不遍历 `choices`。
- 关键词先站内；补公开索引用 `union`/`index`，已知链接直接读；精确用户名用 `profile`；仅源站用 `direct`，未确认支持不降级。
- 每次调用用新输出目录并保留原始回执；按稳定 ID/规范 URL 去重，保留 `sources`/`field_sources`/`alternates`。交付写查询、来源、数量、限制、原链接；`complete=false` 不是全量，缺字段记未知。
- 信号：`clarify` 补对象/动作；`waiting_input` 看 `missing_options`；`manual_gap`/`recheck_required` 记缺口；普通失败用 `--failed NEED=PATH`；`blocked_by_facts` 停该对象。
- 豆瓣等平台遇到登录、验证、限流、付费：记录边界后按下方「反爬与多源调度」继续匿名 Cookie、移动端/嵌入页、公开索引/镜像、渲染等回退，保留 attempts 与失败回执；全部失败才记 `stop_reason` 并保留 partial。

## 反爬与多源调度
`PLATFORM_BLOCKED`/`LOGIN_REQUIRED`/captcha/429/空壳页不得直接放弃：记录边界后继续匿名访客 Cookie、完整头、移动/嵌入页、公开索引/镜像、渲染代理、浏览器渲染、内置爬虫、二手源；全部失败才写 `stop_reason`，保留 partial。
- `fetch_with_bypass` 失败后走 `bypass_kernel.anti_bot_fetch`，`classify_anti_bot_wall` 按墙型选链：
  - Cloudflare/Turnstile/captcha：Scrapling solve → CloakBrowser → Crawl4AI → browser render → Jina
  - DataDome/PerimeterX/Akamai：curl-impersonate → Scrapling → CloakBrowser → Crawl4AI → browser render
  - js_shell：Crawl4AI → Scrapling → CloakBrowser → browser render → Jina
  - login：curl-impersonate → Scrapling → CloakBrowser → Crawl4AI → Jina
  - 429：curl-impersonate → Jina → fetch_fallback；region：egress_route → Jina → fetch_fallback；api_signature：browser_render → Scrapling solve → CloakBrowser → Crawl4AI
- 结果写 `bypass.anti_bot`（category/plan/attempts/via/text）；按实际来源标注，不伪造成功。
- 平台自动回退、`target` 模式遇墙继续其余路由、union 单 provider Stop 不终止其余，已由调度器实现。
- 可选运行时维护：`python -B scripts/setup_antibot_runtimes.py --check` 或 `--install`（xvfb / Patchright Chromium / nodriver / scrapper-tool，清单 `references/antibot-runtime.json`）；缺失层自动降级。

## 运行时与视频
- `python -B setup_runtime.py --check`；版本看 doctor。通用运行时按当前 OS+CPU 安装，缺失不伪造成功，不静默改 PATH。
- ASR/OCR 需 ffmpeg/ffprobe/whisper-cli + 校验模型 / tesseract 语言包；Linux ARM64 whisper 在 `assets/runtime-tools/asr/whisper-linux-arm64`，Windows x64 看 [ASR 来源](assets/runtime-tools/asr/ASR-SOURCES.md)。缺依赖保留 `MISSING_DEPENDENCY`/`UNVERIFIED`。
- `yt-dlp` 用 `python -B setup_runtime.py --install-yt-dlp`；`runtime_facts` 要实测，`--have yt-dlp` 无效。搜索用 `research_youtube_video.py`，下载用 `research_video_ytdlp.py`；遇墙走多客户端、嵌入页、索引回退，全部失败才报；字幕/元数据不等于理解视频。
- 平台与资产见 [docs/runtime-platforms.md](docs/runtime-platforms.md)。

## 入口与结构
- 常用：`awr.py find ...`、`awr.py get <url> ...`、`awr.py locate`；更多见 `capabilities/SCRIPT_CATALOG.md`。
- `awr.py` → `agent_wholly_reach/`（路由/信封）→ `scripts/adapters/`（平台动作）、`scripts/runtime/`（共享组件）；`vendor/`、`assets/`、`tests/` 不参与业务选路。
- [信封与字段](AGENT_CONTRACT.md) · [来源与失败处理](docs/adapter-audit/current/workflow.md) · [逐脚本目录](capabilities/SCRIPT_CATALOG.md) · [规划器合同](capabilities/README.md) · [长文回退](references/self-written-longform-fallback-1.6.375.md)
