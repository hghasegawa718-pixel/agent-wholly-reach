# Nitter 按能力就绪与新鲜度探测（1.6.223）

背景：2026-11-22 的 nitter.netbub.com 搜索 RSS 回执曾被记为 `PARSE_ERROR`。原始正文其实是 Gandalf 挑战页（`Gandalf is checking your connection`、`Protected by Gandalf`、Cloudflare challenge 脚本），所以正确分类是 `BOT_CHECK`。同一主机的公开时间线 RSS 仍可返回新鲜条目；这说明实例健康不能按主机一次性判断，必须按 timeline / search / status 分别探测。

本轮联网搜索没有找到可用的现成实例目录或通用绕过工具，因此按公开接口实测：用本地代理 `http://127.0.0.1:7890`，RSS 使用公开 feed-reader UA `Miniflux/2.0.42 (+https://miniflux.app)`，HTML 沿用普通浏览器 UA；每个候选每个能力只请求一次，保存原始字节和 SHA-256。时间线 canary 为 `@Reuters`，搜索 canary 为 `OpenAI`，要求最新 `pubDate` 不超过 24 小时；挑战、验证码、429、403、空正文和过期 canary 都不选。

## 本轮结果

| 能力 | 健康的匿名公开窗口 |
|---|---|
| timeline RSS | nitter.meowing.monster, nitter.mizuki.st, shitter.thepixora.com, nitter.netbub.com, nitter.jaydenha.uk, nitter.kareem.one |
| search RSS | nitter.meowing.monster, nitter.mizuki.st, nitter.mie.foundation, shitter.thepixora.com |

`nitter.netbub.com` 的时间线新鲜，但搜索稳定返回 Gandalf 挑战页，已记录为 `BOT_CHECK` 且没有绕行。`nitter.jaydenha.uk` 搜索 429，`nitter.kareem.one` 搜索 404，`nitter.mie.foundation` 时间线可用但搜索在另一次探测中 SSL EOF；这些都不写成可用搜索实例。

自动选路实测使用 `research_nitter_public.py --instance auto --format rss --mode search --query OpenAI`，选中 `nitter.meowing.monster`，读到 28 个唯一状态 ID，`stop_reason=END_OF_PUBLIC_WINDOW`，`complete=false`。探测回执又分别执行了一次 capability probe，因此 auto 运行的发现回执与独立的 14 次候选探测回执哈希不同。

## 原始回执

- 独立探测汇总：`assets/live-receipts-1.6.223/nitter-readiness-1223/result.json`，SHA-256 `0b0e48d473510ba9678aaeedf60af7b52a7d2fce35571fa511310bdf2dc9f468`。
- auto 搜索结果：`assets/live-receipts-1.6.223/nitter-auto-search-1223/result.json`，SHA-256 `1276164faa85ae89d3b090170a6798fd7bb65d82b2ad6e517ca7ef5d98fb542f`。
- auto 搜索的选路回执：`assets/live-receipts-1.6.223/nitter-auto-search-1223/instance-discovery/result.json`，SHA-256 `712f018550f7d4882a21f2093aed2762e66b9a4faac95196c646af23c5167a70`。
- netbub 搜索边界：`assets/live-receipts-1.6.223/nitter-netbub-search-boundary-1223/result.json`，SHA-256 `39edcd96375749dc0a613ee3cd3b39b7c65c23314ab04442a8133338c750553b`；原始挑战页 SHA-256 `7eb00365ab5f3d5b5992423af7ee3f165f727ae38b7796290ebce5e7b1bc3cb7`。
- 每个候选的原始 XML/HTML 和逐次 JSON 回执均在同一 assets 目录。

## 边界

一次 canary 通过不能证明任意未来查询、单个状态页或任意出口都可用；本轮没有读取登录态、Cookie、令牌、浏览器 profile，也没有绕验证码或轮换身份。所有结果仍为 `complete=false`，搜索条数只是当前公开窗口的样本。挑战正文只作为接口级证据，不作为站点私有逻辑或可用凭据。
