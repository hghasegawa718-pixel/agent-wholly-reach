# 1.6.363 微信公众号评论：空 token 槽位复核

此前同一篇文章 `hz9JXtJeUPRfUGzfD-pZuA` 的评论接口只记录过 `ret=-3 no session`。本轮先把 26 方法 Scrapling 关卡跑通，再从公开文章 HTML 里确认 `pass_ticket` 和 `appmsg_token` 只是页面脚本的空槽位：匿名 `/s/<id>` 地址没有携带这两项值，页面里 `window.appmsg_token` 也是空串。

新增 `research_wechat_comment_token_variants.py`：提取文章公开标识后，向 `mp/appmsg_comment?action=getcomment` 发两种普通查询形状，分别显式带上空的 `pass_ticket`/`appmsg_token` 加 `scene`，以及加空的 `sessionid`。两种都返回 `ret=-3`、`errmsg=no session`、`cookie_count=0`、0 条评论。令牌值没有落盘，只保留响应哈希。

同时扫描文章引用的评论 JS bundle（SHA-256 `608815da…` 与 `06f2910d…`），只找到 `/mp/appmsg_comment` 下的 `getcomment`、`getidentitylist`、`report_nps` 等动作，没有另一个匿名评论入口。

回执在 `assets/live-receipts-1.6.363/wechat-comment-token-boundary-1795/manifest.json`。结论：`boundary_confirmed=true`、`complete=false`。不登录、不读取 Cookie/令牌/profile、不绕验证码、不轮换身份。
