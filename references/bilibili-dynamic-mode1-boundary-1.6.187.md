# B站动态 mode=1 游标边界确认（1.6.187）

1.6.184 用服务端 `next_offset` 在 `mode=3` 与 `mode=2` 各读到 1782 个唯一根评，两集合相同。文档还列出 `mode=1`（热度+时间），此前只用自造 PN 参数测过。本轮用同一公开游标适配器、同一动态 `411665573`、120 页预算匿名跑 `mode=1`：实际 107 页、无下个游标停止，仍是 **1782 个唯一根评**，与 mode 2/3 完全相同，新增 0，提示 2125 不变。

回执 SHA-256 `cbf7df21fe1e3a0c10ed0600327cff2e2eb7fd7bdb846f17fd9e8113591fd2fd`，原件在 `assets/live-receipts-1.6.187/bilibili-dynamic-mode1-boundary/`。不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份、无自动重试；`complete=false`，提示数不等于覆盖数，剩余约 343 条根评仍不在匿名窗口内。