# 1.6.371 抖音匿名回复树窗口闭合

账本 `douyin_child_replies` 的视频 `7387714210857372940` 本轮用 `research_douyin_complete_reply_tree.py --max-roots 20` 扩展了 1.6.285 的单根闭合方案。

## 实测

- 匿名根评窗口返回 50 条根评，其中 17 条声明有回复。
- 对这 17 条根评逐根通过已封装的免密钥签名服务请求 v2 `comment/list/reply/`，按 `reply_to_reply_id` 重建父子边。
- 结果：提示回复 39、重建节点 39、**17/17 根完整覆盖**，最大深度 4，orphan 节点 2；`complete=true`。回执 `assets/live-receipts-1.6.371/douyin-tree-window-1838/douyin-complete-reply-tree-result.json`，SHA-256 `5693edf2c13ac22692cdb430799aa63d5eb7356d80a221d71a812d4467b74c11`。
- 与 1.6.285 的 5 根、26/28 节点、4/5 完整相比，本轮覆盖显著扩大，并消除了根级缺口。

## 判定与范围

`complete=true` 指**当前 50 条匿名根评窗口内所有带回复的父评论子树已经按各自服务端提示闭合**。视频提示 152 条根评，窗口外根评及其回复未读，不能把该 complete 外推成整个视频全量。第三方免密钥签名服务是外部基础设施，不是抖音官方认证。全程不登录、不读用户 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份；无自动重试。
