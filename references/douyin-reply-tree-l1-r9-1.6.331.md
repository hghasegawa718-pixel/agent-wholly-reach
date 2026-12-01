# 抖音另一父评论的两层公开回复树闭合（1.6.331）

视频 `7387714210857372940`、父评论 `7388519399630717723`。复用 1.6.327 的两层树闭合适配器：根回复 9/9、`has_more=0`，9 个子回复的下一层窗口全部 HTTP 200、`status_code=0`、提示 0、返回 0、`has_more=0`，因此 `complete=true`，树节点 9。

视频本体和画面属于同一视频，媒体回执仍见 `assets/live-receipts-1.6.327/douyin-video-review-1728/`，不重复下载。闭合只针对该父评论下的两层公开树。

回执：`assets/live-receipts-1.6.331/douyin-reply-tree-l1-r9/closure.json`，SHA-256 见同目录 `manifest.json`。
