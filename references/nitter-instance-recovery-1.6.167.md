# Nitter 实例复核（1.6.167）

按 Nitter Wiki 原始清单重新探测 11 个实例，`nitter.kareem.one` 的 `/OpenAI/rss` 返回 HTTP 200 与 20 条公开时间线项目；`nitter.tiekoetter.com` 的 RSS 为 200 但空正文；其余仍为 403、410、429、451、SSL EOF 或不可达。实例清单回执 SHA-256 见 `assets/live-receipts-1.6.167/nitter-kareem-1177/nitter-instances-1177.json`。现有自动选实例名单已包含 `nitter.kareem.one`，无需改代码。

用现有 `research_nitter_public.py --instance nitter.kareem.one --format rss` 实测 OpenAI 时间线：20 条唯一状态，较 1.6.146 的 17 条时间线多 6 个 ID；再与包内全部既有资产逐字节核对，只有 `2123899406550528422` 是此前未出现过的状态 ID。汇总回执 SHA-256 `3e384d067083a5ef09b33fc6479c9474bdeb22965dce4bbe7d0e5f37d9c5d4f9`，时间线回执也在同目录。

同一实例的搜索 RSS 返回 503（0 条），单帖 HTML 返回 `ACCESS_DENIED`（0 条），没有扩大 conversation 覆盖。HTML 时间线对 kareem 返回 403，tiekoetter 和 nitter.net 的 HTML 页面不含状态节点。所有结果 `complete=false`，不登录、不读 Cookie/令牌/profile、不绕验证码、不换出口；Nitter 是第三方前端，实例随时可能失效。
