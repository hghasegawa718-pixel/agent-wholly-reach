# Tumblr 回复窗口天花板（1.6.312）

1.6.311 把显式代理传进页内 `apiFetch` 后，同一公开帖的匿名读数从 496 notes / 230 replies 提升到 508 / 240；站点提示仍是 281。本轮继续找剩余 41 条，结论是当前接口没有匿名扩展路线。

## reblog 子节点不成立

conversation notes 里有 267 个 reblog 节点。取前 20 个 `(blog_name, post_id)` 请求 `/v2/blog/<blog>/notes?id=<reblog_post_id>&mode=replies`，20 次都返回 118 行，且首条回复文本完全相同。单独复核 `vastsigilangel/833871724677332992`：响应 `totalNotes=26135`、`totalReplies=281`，与原帖计数一致，说明接口忽略了 reblog id 并返回原帖 notes。那 2357 行是重复样本，不构成子线程，不能计入覆盖。回执 SHA-256 `c2e19a9d32ecfc1c33e2681abcaec8c356e6ba11ba9d20618299e5c9d31df6c8d`（样本）、`...`（复核）。

## 手工游标也不成立

服务端 `links.next` 在第 7 页后为空。把最后一页的 `before_timestamp` 减 1 直接请求返回 HTTP 500；`offset=240` 被忽略，返回第一页 43 行；`after_timestamp` 同样 500。因此 240 是站点当前给出的匿名窗口终点，不是分页参数选错。

汇总回执 `assets/live-receipts-1.6.312/tumblr-reply-ceiling/tumblr-reply-ceiling-result.json` SHA-256 `0ba3de5fc48f32f4e15a2f012b9892ce90289cb236aa9231facbb8c50abc2eda`。结果仍是 `complete=false`，不伪造缺失的 41 条正文。
