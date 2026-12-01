# 1.6.286 YouTube 回复层级复核

健康记录里"回复从 info.json 摊平，不保留父子层级"只适用于 yt-dlp `info.json` 路线。`scripts/research_youtube_comments_api.py` 的 Innertube 路线本来就保留 `parent_id` 和 `depth`，本版用实测回执固化这个事实。

## 实测

视频 `dQw4w9WgXcQ`，通过本机代理出口匿名请求（不登录、不读 Cookie/令牌/profile）：提示 2,462,479，本轮预算读到 50 条唯一评论，其中根评 20 条 `depth=0`、回复 30 条 `depth=1` 且全部带 `parent_id`。4 页、0 次自动重试。

回执：`assets/live-receipts-1.6.286/yt-hierarchy-proxy/youtube-innertube-result.json`。

## 结论

- 需要精确父子层级时，用 `research_youtube_comments_api.py` 的 Innertube 路线，再用 `research_youtube_nested_tree.py` 投影；不要用 yt-dlp `info.json` 的摊平评论。
- 直连本轮出现 `transport_error_URLError`，显式代理后成功；这是当前出口状态，不代表站点登录墙。
- 50 条仍是有界样本，`complete=false`；提示数不是已读条数。