# 浏览器适配器代理传播审计（1.6.314）

此前 Tumblr notes 与 Reddit Redlib 都因代理没进浏览器而误判为不可达。本轮把所有使用 `pw.mjs` 的适配器逐一审计，补上剩余三处：`research_bilibili_danmaku_segments.py` 的 `run_browser()`、`research_bilibili_all_layers.py` 的调用、`research_tumblr_thread.py` 的 `--proxy`。

三个改动都只在显式提供 `--proxy` 时把同一个代理写进一次性非持久化浏览器任务；不读取 Cookie、令牌或浏览器 profile，不轮换身份。调用方保持无代理时的三参数兼容。

## 实测

- Tumblr thread：`safety/832558375726366720` 直连被重置；代理下读到 **86 条回复**（50 根 + 36 子），提示 281，受 `--max-nodes 300` 与页面树约束，`complete=false`。回执 SHA-256 `a511ed2b6bf50800bc28426cc0fff6ab76de2a0a03aebcb7eedae3364cf6760a`。
- B站全层弹幕：`BV12VNceDE4R` 经代理读到 9600 XML 行、5338 段文本、2 条互动命令；提示 10971 不是覆盖数，`complete=false`。回执 SHA-256 `6646f188bd5e29913b9bd7c90b51db73a73ca0fd0fd8e16ea6c7d5f977e73ea3`。

汇总回执 `assets/live-receipts-1.6.314/proxy-browser-audit/proxy-browser-audit-result.json` SHA-256 `a4664bd3a0d756f320ccbaff6fe952acff85ced5c6c24f62abf457a7dd1094a1`。这是适配器可达性修复，不改变各平台的覆盖边界。
