# 携程独立回复端点复核（1.6.172）

1.6.171 已从 `getCommentCollapseList` 读到 4494 条唯一点评，但独立回复树仍未取得。本轮在固定匿名代理下继续搜索公开接口，并对候选端点逐一实测，请求头保持空 `auth`，不登录、不读 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份。

回执 SHA-256 `67bd8d229eed1e49503ac1b3bf457ad99289c3ae65a9df3ee149c8be7483b2f8` 记录 10 个端点变体：`getCommentListByResourceId`、`GetCommentList`、`getCommentList`、`getCommentReplyList`、`getReplyList` 以及带 `commentId` 或 `needReplyInfo` 的 `getCommentCollapseList` 变体均返回 HTTP 403（`code=11010`）；酒店服务下的两个 10280 端点返回 404。`GetCommentListAndHotTagList` 返回 HTTP 200，但 `CommentResult` 为空并带参数错误。

同一回执另记 5 组参数名变体（`businessId`、`resourceId`、`id`、`poiId`、`businessId+commentId`）。五组都是 HTTP 200、`CommentResult` 空、错误信息为“参数为空”；没有取得回复列表。结论：当前匿名可达的仍只有主评响应中内嵌的少量 `replyInfo`，独立回复树边界保持不变，所有样本 `complete=false`。
