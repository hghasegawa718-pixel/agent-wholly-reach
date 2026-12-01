# 微信公众号文章评论匿名边界（1.6.336）

适用于微信公众平台文章的**评论正文**。已知文章正文、搜狗/百度索引标题摘要路径仍由既有适配器覆盖，本页只记录评论的匿名边界。

## 本轮实测

- 匿名请求 `https://mp.weixin.qq.com/s/...` 正文返回 HTTP 200；静态 HTML 标识符是 `${window.biz}` 等运行时变量，匿名页面不含可用的 `__biz/appmsgid/comment_id`。
- 用公开标识符直接请求 `mp.weixin.qq.com/mp/appmsg_comment` 的 `getcomment`、`getcomment&scene=0`、`getcommentreply`、`list` 四种 action，全部返回同一个验证页，正文为「请在微信客户端打开链接」；响应 SHA-256 `068d9ab…c5134`。
- Wayback CDX 匿名可用（`wayback_cdx_status=200`），索引到 101 条记录，其中包含 `uin/key/pass_ticket` 为空的历史 `getcomment` URL；但取回快照正文全部 HTTP 404，无法得到评论 JSON。
- Common Crawl `CC-MAIN-2026-30` 索引 HTTP 504；archive.ph SSL EOF；TimeTravel HTTP 502。
- 联网搜索复核：可引用的评论导出工具都要求抓包凭据或公众号后台扫码登录，没有匿名公开评论接口；此前 `1.6.263` 的第三方 README 证据与本轮结论一致。

## 结论

`boundary_confirmed=true`，`complete=false`。当前匿名窗口内既不能读现行评论接口，也不能从公开归档取回历史评论正文。公开提示的评论数不能当作已读条数。此页不说明登录态浏览器内的接口行为，也不声称所有归档都不存在；只说明本轮这些匿名入口均失败并保留原始回执与 SHA-256。

原始回执：`assets/live-receipts-1.6.336/wechat-comment-wayback-boundary-1737/manifest.json`。
