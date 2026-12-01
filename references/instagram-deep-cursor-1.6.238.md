# Instagram 匿名评论深游标窗口（1.6.238）

此前 `research_instagram_public_graphql.py` 的 `comments()` 写死 30 页预算，把适配器自己的预算误当成服务端游标终点。公开登录态 GraphQL `PolarisLoggedOutDesktopWWWPostCommentsPaginationQuery` 的 `page_info.has_next_page` 在第 30 页仍为 true，同一会话继续请求可拿到新评论。

1.6.238 为 comments 增加显式 `--pages`（默认 160）与 `--limit`（默认 5000），并记录真实 `stop_reason`（`empty_page` / `cursor_exhausted` / `repeated_cursor` / `page_budget` / `item_budget`）。线上实测 `https://www.instagram.com/p/DfajF1zvsbl/`：146 页、2474 条唯一评论，最后一页空批次后停止，`stop_reason=empty_page`、`cursor_exhausted=true`。此前同帖匿名并集约 2462 条，本路线多 12 条；固定 30 页时只有 120 条。

正式回执 `assets/live-receipts-1.6.238/instagram-deep-comments-16238-v3/`，结果 SHA-256 `58e39410cacf5a21d6513be17d7f6e794ae17666a293cd8a4d7e0024c2d8e037`。脚本 SHA-256 1.6.238 为 `0cdf799fad807d256f675c66bdff036eafcfddc97dec3eac6af99d17bfadb233`，1.6.239 修正限制文本后为 `5ce32c802fb3a4d5e55f9aa61d62b6a34355475a8cc5425a755b8eb4882635e0`。早期 v1/v2 回执把停止原因写成 `page_budget`，已被 v3 取代，仅保留作修订记录。

站点签发的匿名页面值只在内存中生成和使用，不写入结果或回执；图片/视频等媒体仍走强制下载与读取适配器。登录会话、完整子回复树、私密帖子均不在范围，所有结果 `complete=false`。
