# Reddit 匿名 Arctic 时间窗复核（1.6.257）

不登录，不读取 Cookie/令牌/浏览器 profile，不绕验证码，不轮换身份，不调用付费接口；所有结果 `complete=false`。

对公开帖 `1xtzyoo`，以上一轮 9072 条并集为基线，再跑 Arctic Shift `/api/comments/search` 的双向时间戳窗口。17 页、1500 行窗口记录、1288 个窗口唯一 ID，仅新增 1 条唯一评论，并集达到 9073 条；公开提示数 9165 只作覆盖线索。把 1.6.80、1.6.81、1.6.160、1.6.161 与本次回执机械合并后仍是 9073 条，说明匿名归档窗口已经收敛。

新增第二个公开帖 `1y10ss6`（r/worldnews，提示 3961 条评论）的独立匿名窗口：30 页、2800 行窗口记录、2574 个唯一评论 ID，`complete=false`。这证明同一适配器可用于其他公开帖，但归档快照仍不是实时全量树。

## 回执

- `assets/live-receipts-1.6.257/reddit-arctic-window-1657/reddit-arctic-window-result.json` SHA-256 `b07325100a7a5cb778958895db5a8c0bee22c066af610099089c760991b9d416`
- `assets/live-receipts-1.6.257/reddit-arctic-1y10ss6-1657/reddit-arctic-window-result.json` SHA-256 `d888ba04297b62440b8f99c732dc8a98bed5ba3fc30611c642c94a66d0daedd4`
- `assets/live-receipts-1.6.257/reddit-union-all-1657/reddit-union-result.json` SHA-256 `a2bbb0a537fced2963805212cc56ed07255a695be39f5675cffdbc2a5e1701cb`
