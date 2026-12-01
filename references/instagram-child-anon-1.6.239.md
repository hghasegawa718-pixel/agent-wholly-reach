# Instagram 匿名子回复接口边界（1.6.239）

本记录修正此前“`child_comment_count` 字段不存在”的不准确描述，并保留接口级边界。

- 1.6.238 的 146 页匿名 GraphQL 原始回执中共 2474 个评论节点；每个节点都有 `child_comment_count` 字段，但 2474 个值全部为 `null`；`parent_comment_id` 也全部为 `null`；没有任何 `child_comments`、`edge_child_comment` 或等价嵌套字段。
- 本轮用同一匿名站点会话探测公开 REST 子评论端点 `GET /api/v1/media/<media_id>/comments/<comment_id>/child_comments/`，对 3 个根评论分别尝试无参数、`can_support_threading=true`、`can_support_threading=true&max_id=`。
- 9 次请求均返回 `302`，空响应体 SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`，重定向目标路径均为 `www.instagram.com/accounts/login/`。
- 结论：当前匿名 GraphQL 根评论窗口不等于子回复树；字段存在但无值，REST 子回复端点直接导向登录。完整回复树仍未取得。
- 原始回执：`assets/live-receipts-1.6.239/instagram-child-anon-16239/summary.json`，SHA-256 `0e56def8e9d5e45607b9c84012d2b4ab36ae9daacc792fac6437be8d8b1bb015`。
- 约束：无登录、无用户 Cookie/令牌、无浏览器 profile、无验证码绕过、无身份轮换、无自动重试；`complete=false`。
