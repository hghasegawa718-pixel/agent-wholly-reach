# 1.6.275 快手评论匿名上限复核

此前两条匿名路线（tesla GraphQL 与 amagi H5 签名）在同一公开作品上合并得到 49 节点、32 根评，接口提示 51 根。本版新增 `scripts/research_kuaishou_comment_ceiling.py`，一次运行重新取得两路回执、执行并集并输出上限摘要，避免旧回执被误当成当前状态。

回执：`assets/live-receipts-1.6.275/kuaishou-comment-ceiling-1123/kuaishou-comment-ceiling-result.json`，SHA-256 `75437caecd9df12bbd8b4448a56fb1b925fffb9601226e7fa8cd04ed434e353e`。本轮 root hint 51，tesla 25 根 + 7 子、amagi 32 根 + 17 子，并集 49 节点（32 根 + 17 子）。amagi 请求量从旧的 100 提升到 500 后读数不变，说明这不是单次请求条数不足。

`visionCommentList` 仍需验证码，不重试、不解aptcha；结果保持 `complete=false`。提示数与匿名可读集合的差额不能写成已读正文，完整树仍需要登录态或授权数据接口。全程未登录、未读取 Cookie/令牌/profile、未轮换身份。
