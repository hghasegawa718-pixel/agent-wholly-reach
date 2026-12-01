# 快手公开评论提示数闭合（1.6.332）

作品 `3x939pzdn2kawvw`。公开 amagi H5 回执给出 `commentCount=51`，其中根评论 34 行、子评论 17 行，提示数正好等于服务返回的行数；两个根 ID（`1195955593395`、`1195582797843`）各出现两次，是热评与普通行的字段变体。去重后 32 根 + 17 子 = 49 个唯一评论节点，与 51 行差 2，差额完全由重复 ID 解释。游标为 `no_more`；独立的 GraphQL `teslaCommentList` / `teslaSubCommentList` 窗口同样耗尽且没有带来新 ID。

同一作品的视频已经实际下载并逐帧审读，见 `assets/live-receipts-1.6.252/kuaishou-video-1652/`，因此媒体条件一并满足。该条目标记 `complete=true`，范围是这条作品的匿名公开动作行；隐藏、删除或登录后才可见的内容不在范围内。

回执：`assets/live-receipts-1.6.332/kuaishou-comment-closure-1733/`，SHA-256 见同目录 `manifest.json`。
