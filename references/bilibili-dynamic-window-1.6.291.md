# B站动态评论访客会话复核 1.6.291

此前 1782/2125 的动态评论差额可能来自匿名窗口参数或访客状态。1.6.291 用同一动态
`1256741885056122905`（oid `411665573`，type 11）复核了两种公开匿名请求形状：

- 裸 WBI 请求继续沿服务端游标走到第 71 页，本轮读到 **1783** 个唯一 ID，提示仍是
  2125；与 1.6.288 的 1782 相差 1，说明可见窗口本身有轻微波动。
- 正常访问首页后，站点公开下发的匿名访客标识在内存里保持，同一 WBI 查询只返回 1 页、
  4 个唯一 ID（含置顶），`cursor.is_end=true` 且 `pagination_reply` 为空。访客模式 2
  也只返回 1 个唯一 ID。访客会话把接口切到热门窗口，不能用于扩展评论覆盖。
- 非 JSON 响应保留原始字节并记为 `non_json_response`，不再让适配器崩溃；不做自动重试。
- 评论搜索端点 `x/v2/reply/search` 在四个真实关键词、裸请求和访客会话下都返回 HTTP 404。

回执 `assets/live-receipts-1.6.291/bilibili-dynamic-window-recheck/dynamic-window-recheck-result.json`
SHA-256 `88e0ee4f8b646676c9b42c274c6dd0d3884b45c173465aa99b140f51aa8aa9a2`；
边界汇总 `assets/live-receipts-1.6.291/bilibili-dynamic-window-boundary/dynamic-window-boundary-result.json`
SHA-256 `f5a17d3b1b719af3d2c0c74a155ea1ffee52af280e7fa8a23a771dd774dcb551`。

结论：在“不登录、不读用户 Cookie/令牌、不绕验证码、不轮换身份”的约束下，
动态评论差额仍是服务端登录/折叠边界。裸请求长游标与访客热门窗口是两种互补的
有界样本，不能合并成所谓全量树；结果继续标 `complete=false`。
