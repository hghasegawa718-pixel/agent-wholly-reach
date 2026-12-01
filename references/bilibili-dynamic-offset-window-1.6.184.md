# B站动态服务端游标匿名窗口（1.6.184）

此前 1.6.177 用自造 `pagination_str` JSON 只得到 20 个根评。公开 `x/v2/reply/wbi/main` 响应其实给出 `cursor.pagination_reply.next_offset`（不透明 base64 游标）；把它作为下一次 `pagination_str.offset` 的原值，就能按服务端分页继续翻页。

对动态 `411665573`（`oid=411665573`、类型 11）以 `mode=3`、`ps=20`、固定代理匿名跑 120 页预算，实际 107 页后没有下个游标而停止，读到 **1782 个唯一根评**，提示 `all_count=2125`。`mode=2` 同样跑出 1782 个根评，两集合完全相同；按评论 ID 与发版前包内文本资产对比，新增 0。说明服务端游标路线比自造 PN 参数可靠，但当前匿名上限仍是 1782/2125，剩余约 343 条不在匿名窗口内。

主窗回执 SHA-256 `6e974ebd5f4b6bb5a49827c7edd3d88a17873633131c29c8124cdd83f954e593`，`mode=2` 对照回执 `30d4f83823315db0ffb189efbcfc5c309d6390750922c12d9d6595a1490a43e9`，并集核对 `2d885bd263bbdbd0bd311be8eef88e3c28c7218a1f396baff2e5b31373dda01c`。逐页原始 JSON 在 `assets/live-receipts-1.6.184/bilibili-dynamic-offset-window/`；游标在写盘前只保留 SHA-256。

不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份、无自动重试。所有结果 `complete=false`，提示数不等于覆盖数，子回复树另算。用法：`python scripts/research_bilibili_dynamic_offset_window_1184.py --output-dir <目录> --pages 120 --proxy http://127.0.0.1:7890`。