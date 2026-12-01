# 视频号新鲜 web feed 入口与直接 CGI 复核（1.6.391）

继续遵守：不登录、不读取 Cookie/令牌/浏览器 profile、不要求用户操作、不绕验证码、不轮换身份、不改系统代理或证书。

从匿名 `get_feed_info` 的当前响应取 `dynamicExportId` 与 `commentScene`，构造新鲜的 `/web/pages/feed?eid=...&context_id=...&entrance_id=1019`。对这条 URL 跑 Scrapling 78 方法全量关卡，`gate_passed=true`、`missing=[]`；但所有实际取页方法都 302 到 `support.weixin.qq.com/update/`，正文是“当前微信版本较低，无法使用该功能”，没有评论节点或评论行。旧入口并非因为 context 过期才失败，新鲜入口同样跳更新页。

另一个路由 `/finder-preview/pages/feed?eid=...` 能加载，但同源 `get_feed_info` 返回 `errMsg.type=2` 与“此内容暂时无法播放”，也没有评论行。

直接向 `channels.weixin.qq.com/cgi-bin/micromsg-bin/pc_findergetcommentdetail` 和 `pc_finderinit` POST 原始 req_json 或带 `h5AuthToken` 的包装体，都返回 `Cannot POST`。这与桥接证据一致：原生评论 CGI 走微信客户端长连接，不是公开网站上的 HTTP 端点。

结论：`comments=[]`、`complete=false`。回执见 `work/ten-questions/q5/receipts/wechat-channels-fresh-route-gate-1.6.391/receipt.json`，关联 Scrapling 关卡、预览路由渲染和直接 CGI 探测原件。
