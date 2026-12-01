# 1.6.283 B站动态匿名路线边界补充

本版把 1.6.270/1.6.281 之后仍可检查的匿名路线走完，目标只有一个：确认动态 `1256741885056122905`（oid `411665573`，type 11）的 `all_count=2125` 与可见根节点之间的差额，究竟是某个参数没选对，还是站点级 `guest_limit`。

## 新增回执

`assets/live-receipts-1.6.283/bilibili-anonymous-route-boundary/bilibili-anonymous-route-boundary-result.json`，SHA-256 `531e0bf64ceb88e966e05720b85b65b2f113ff6a17632ffe6be549195b6de19e`。适配器 `scripts/research_bilibili_anonymous_route_boundary_1683.py` 只发只读匿名请求，同目录保存每个变体的原始响应。

## 新增结果

- **完整窗口 rcount 统计**：mode=3 走完 71 页得到 1782 个唯一根评，所有根评 `rcount` 之和为 1，即根评加可见子评只有 1783 个节点。`all_count=2125` 与已读根评相差 343，与 `rcount` 统计一起说明差额不是"漏翻了几页子回复"。
- **mode=0**：此前只测过 mode=2/3/4/5/6。mode=0 返回 `code=0` 和 30 条节点，但完整窗口仍是 1782 个唯一根评，与 mode=3 集合相同，排除默认排序分支里存在额外节点。
- **WBI main 的 next 数字分页**：1.6.281 只测过非 WBI 主接口，返回 -352。本版对 WBI 主接口显式传 `next=0/2/71/72/100`，均为 `code=0`；`next=72` 起返回 0 条节点，确认数字分页同样在 71 页到顶。
- **pagination_str 扩展字段**：在 offset 之外加入 `direction=2`、`seek_rpid`，返回的仍是同一窗口内的节点；沿着带 direction 的游标走完 70 页，新增节点 0 个。
- **WBI 楼中楼端点**：`/x/v2/reply/wbi/reply` 返回 HTTP 404；非 WBI 的 `/x/v2/reply/reply` 返回 `code=0` 和 1 个子回复，与 rcount 统计一致。此前没有单独测试过 WBI 版楼中楼。

## 结论

上述路线没有一条越过匿名窗口。结合 1.6.270 的同源浏览器 `guest_limit=true` 与"登录后查看 2000+ 条评论"遮罩、1.6.281 的 type/plat/mode/搜索/旧版接口穷尽，本动态未读的 343 个根节点是服务端登录墙关闭的部分，不是插件参数、排序、类型或分页选择造成的。

`hint=2125` 只作覆盖线索；回执固定记录 `max_anonymous_roots=1782`、`complete=false`。全程不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份、不付费调用。