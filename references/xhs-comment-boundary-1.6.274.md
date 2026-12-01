# 1.6.274 小红书评论匿名窗口边界

本轮把此前分散的 XHS 读取结果合成一个可复现的边界回执。先用公开 feed 发现带 `xsec_token` 的新鲜笔记链接，再分别读取 SSR 状态、匿名评论 API 和浏览器滚动/展开结果，并对所有文本回执做 token 脱敏。

回执：`assets/live-receipts-1.6.274/xhs-comment-boundary-1123/xhs-comment-boundary-result.json`，SHA-256 `470cc285b2e37fd754cca3edea8ef56960492c8a29e1811e6ea0bd07e6c41345`。

- SSR：公开笔记页返回 `login_shell`，没有内嵌评论节点。
- 匿名 API：第一页读到 10 个根评，`has_more=true`；第二页 0 条，并读到 29 条内嵌子回复。这是服务端给出的匿名窗口边界，不是「评论不存在」。
- 浏览器：滚动 8 步、尝试展开 8 次后仍为 10 个根评、8 条回复，页面明确显示「登录查看全部评论内容」。
- 额外探测中，服务端游标、把任一根评 ID 当作 cursor 或 `top_comment_id`、刷新响应中的 `xsec_token`、补 `xsec_source` 和调大页大小都没有产生新根评；该组合在持续请求后遇到验证码，后续冷却没有绕开，所以正式回执以已保存的 SSR/API/浏览器三路证据封口，不把验证码响应写成成功。

结论：当前匿名可读范围是 10 根 + 内嵌子回复样本；完整评论树需要用户本人会话或平台授权数据接口。结果保持 `complete=false`，不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份。
