# 1.6.362 Instagram 子评论 operation 的匿名权限边界

从公开帖子页面引用的 591 个 bundle URL 中扫描到 5 个评论相关 operation，其中一个是新的 `PolarisFeedCommentsDialogQuery`（doc_id `39109337345379630`）。此前 1.6.359 的主评窗口用的是 `PolarisLoggedOutDesktopWWWPostCommentsPaginationQuery`，子回复只由 IgWatcher 公开组件提供 5 条。

本轮在 Scrapling 26 方法关卡通过后，先直接执行这个新 operation，返回 1675002 `Unauthorized logged out query.`；再用全新登出页面自身的请求元数据重放同一个 operation，仍是 HTTP 200 但 `error_code=1675002`，0 条评论。这说明该 operation 对登出态关闭，不是请求形状或页内会话没带上的问题。

回执在 `assets/live-receipts-1.6.362/instagram-child-docid-1794/manifest.json`。含代理端点的原回执只留原件 SHA-256，包内副本已脱敏。结论保持 `complete=false`：匿名主评 2484 条、IgWatcher 子回复 5 条，更深层回复仍不可匿名读取。没有登录、Cookie、令牌、浏览器 profile，也没有验证码处理或身份轮换。
