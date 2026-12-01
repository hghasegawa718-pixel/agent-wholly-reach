# X 搜索 RSS 再扩窗至 98（1.6.188）

此前 429/404 的 `from:GoogleDeepMind` 在本轮恢复：`from:GoogleDeepMind` 与 `from:GoogleDeepMind lang:en` 两种写法都返回 HTTP 200 与 20 条 RSS 状态，二者是同一组 20 个 ID；`from:MetaAI` 仍为 HTTP_ERROR（限流/拒绝）。本轮回执 SHA-256 `89112010c0deb336101949e1b01e56bca62eae9a658e1205212c202d623fe341`。

用确定性并集工具把本轮与 1.6.180、1.6.185 两份回执合并，增量依次为 58、20、20，**唯一状态达到 98**，并集回执 SHA-256 `52b485e5378896b801811318741d3f1f1fa4531a76eb0185e97a6af2155967d8`。这仍是第三方镜像的有界窗口，每次约 20 条、无分页游标扩展，不声称完整 X 搜索。

不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份、无自动重试；所有结果 `complete=false`。