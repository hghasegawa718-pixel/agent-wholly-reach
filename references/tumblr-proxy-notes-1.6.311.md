# Tumblr 浏览器 notes 代理传播（1.6.311）

本轮改查 Tumblr。此前 `research_tumblr_notes.py --pages 50` 的复核记录是页面直连 `net::ERR_CONNECTION_TIMED_OUT`；这台机器上公开帖页直连被重置，而用户已配置的本地代理能返回 HTTP 200 规范页。

## 真实适配器缺口

`research_tumblr_canonical_notes.py` 的 `--proxy` 原来只传给 SSR 抓取；`run_browser()` 生成的 Playwright 任务没有 `proxy` 字段，因此页面内的 `tumblr.apiFetch` 仍走直连。`research_tumblr_notes.py` 连 `--proxy` 参数都没有。这是适配器漏传，不是站点拒绝。

现在两个入口都把同一个显式代理传给非持久化浏览器：`run_browser(..., proxy)` 只在提供代理时向任务加 `proxy.server`，浏览器配置与页面内 API 使用同一条用户已配置路由。没有读取用户 Cookie、令牌或浏览器 profile，没有轮换身份，没有绕验证码。

## 实测读数

匿名浏览器打开 reblog 页 `https://www.tumblr.com/staff/832577330595643392`，SSR canonical 指向 `safety/832558375726366720`。

- 直接适配器：`notes_returned=508`、`replies_returned=240`、`reply_count_hint=281`、`reply_sample_matches_hint=false`。回执 SHA-256 `cc63ce2a1d54242099970ce47ec13e6aa7d87091efef2912e924e1804662d6a0`。
- canonical 适配器：同样 508 / 240，提示 281。回执 SHA-256 `debc508ff385c77f1630ac638d73fae043a4e522f0764f43cb03290c60d1d337`。SSR 正文 SHA-256 `b9a3412c3686dfdf1f65f09bf901c6b2113538ca2734e5cff32b499feb1df827`，notes 原始响应 SHA-256 `2126b3e6a5e9d559859f53aa8f23da2f78e4a2822c421f0b9b8ce3cf8b8f0d7b`。
- 旧记录是 496 notes / 230 replies；本次在同一公开帖上把窗口扩大了 12 / 10 条。
- replies 模式沿服务端 `links.next` 走到第 7 页时 `next` 为空，页面累计 240 条 reply；conversation 模式 508 条 notes（267 reblog、240 reply、1 posted）。提示 281 仍未读满，剩余部分没有匿名可读证据。

因此结果仍是 `complete=false` 的有界公开 notes，不把提示数写成覆盖数，也不补写缺失的 41 条回复正文。汇总回执 `assets/live-receipts-1.6.311/tumblr-proxy-notes/tumblr-proxy-notes-result.json` SHA-256 `d7692a7e44dd33d4f6f16c7021622d8c60118077bbaacee73972d9f13222a81f`。
