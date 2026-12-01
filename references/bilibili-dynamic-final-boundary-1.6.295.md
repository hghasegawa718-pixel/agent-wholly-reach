# B站动态评论匿名窗口最终边界（1.6.295）

本轮仍只做 B站，针对上一版保留的 `anonymous_ceiling_confirmed=false` 补做接口级证据，不再把「提示数大于读数」直接当成匿名上限。

目标动态 `1256741885056122905`（oid `411665573`，评论类型 11）的原始复核显示：热门与时间两种服务端游标各走完 71 页，集合完全相同，都是 1783 个 rpid；两条游标分别以 `no_next_offset` 和 `is_end` 正常终止。服务端 `reply/subject/description` 与游标里的 `all_count=2125` 只是计数提示。

本轮新增 16 种匿名请求形状，全部没有带回旧集合之外的节点：

- `type=17` 配动态 id 或 oid 均返回 `code=-404`；
- 去掉 `web_location/plat`、省略 `mode`、`mode=0/1`、`ps=20/49/50`、首页带 `pagination_str={"offset":""}` 都仍是同一批 rpid；
- 旧版 `x/v2/reply/main` 加签名或不签名都返回 `code=-352`。

嵌套层此前已经用 `x/v2/reply/reply` 展开过：1783 个根节点里只有 1 个根节点有子回复，实际带回 1 个子节点，无法用「提示数包含回复」解释 342 条差额。公开架构说明指出 B站评论计数采用冗余字段，并发读写下可能偏大或偏小；公开抓取文档同样说明显示数可能包含匿名分页不返回的内容。因此把 `all_count` 当覆盖数是错误的，但不能反过来声称剩余 342 条已被读到。

原始回执：`assets/live-receipts-1.6.295/bilibili-dynamic-final-boundary/bilibili-dynamic-final-boundary-result.json` SHA-256 `b29be0493be86f381c46490f77d49392d6acc45b78ebd84397f586f488f240b4`；其中逐项保存了 16 次探测的摘要、旧复核回执和嵌套树回执的哈希。

结论：匿名公开可读窗口就是 1783 个根节点 + 1 个子节点，两条服务端游标都已走完，替代请求形状增量为 0。按当前“不登录、不读 Cookie/令牌/browser profile、不绕验证码、不轮换身份、不付费”的约束，B站动态评论这一项以接口级证据关闭，仍标 `complete=false`，不把提示数当覆盖，也不声称全量回复树。

## 1.6.300 可见性复核

2026-11-23 对同一动态 `1256741885056122905`（oid `411665573`）重新匿名请求 WBI 根评论：热门和最新两种模式都是 HTTP 200、`code=0`，但 `replies` 和 `top_replies` 都是 0，`is_end=true`；此前两种模式各 71 页的 1783 个 rpid 是历史读数，不能当成当前可读窗口。另一个动态 `415253806` 同期两种模式各读到 11 条根评论，说明动态接口整体仍可用，变化只针对该目标。原始回执 `assets/live-receipts-1.6.300/bilibili-dynamic-visibility-recheck/dynamic-visibility-recheck-result.json`。

这条记录不改变历史回执的真实性，也不把当前 0 条写成全量；它说明匿名可见窗口会随站点状态变化，任何历史覆盖数都必须在研究当轮复核。
