# Facebook 匿名评论插件边界（1.6.147）

本页记录一次针对 Facebook 旧版 social comments plugin 的匿名接口复核。目的：确认在**不登录、不读 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份**的前提下，插件端点能否补充完整评论树。结论：**不能**，只留下接口级边界证据；已有 Adlicio / ZocialComment 有界样本路线不变，仍是一部分样本而非全量。

## 实测方法

`scripts/research_facebook_comment_plugin_boundary.py --output-dir <目录> --proxy http://127.0.0.1:7890`

对公开帖子 `https://www.facebook.com/NASA/posts/1587860636042640` 只发两个 GET：

1. `https://graph.facebook.com/comments/?ids=<encoded-post-url>`
2. `https://www.facebook.com/plugins/comments.php?href=<encoded-post-url>&locale=en_US`

代理只是一个显式匿名出口，不带凭据、不切换身份。没有读取登录态，没有提交任何表单。

## 线上回执

回执目录：`assets/live-receipts-1.6.147/facebook-comment-plugin-boundary/`

| 项 | Graph comments | Comments plugin |
| --- | --- | --- |
| HTTP | 400 | 200 |
| 最终 URL | graph.facebook.com/comments | `www.facebook.com/plugins/feedback.php` |
| 原始字节 | 142 | 19,753 |
| 原始 SHA-256 | `e5b9334584bcbfcc39e3278a0ca3c651828552aedc932b83bb37895005235044` | `aa4124050ca44cfeb124c2132e81e858d84b03b48096b762eb5b8007f5910616` |
| 脱敏后字节 | 142 | 19,633 |
| 脱敏后 SHA-256 | `e5b9334584bcbfcc39e3278a0ca3c651828552aedc932b83bb37895005235044` | `0ed261241e7dd2ca9963d027ce5c233b3ef366798e9c5ca8a8ecde6743b71878` |
| 脱敏替换数 | 0 | 14 |
| 评论正文标记 | 无 | 0 |

插件页标记：`no_cookies:1`、`XCommentsPluginController`、`no_js` 同时成立，`comment_text`/`comment_body`/`commentmessage` 均为 0。独立匿名 Chromium 渲染复核：302 到 `feedback.php`，正文 class 为 `no_svg no_js`，DOM 文本长度 0，iframe 0，评论节点 0，网络事件只有文档和 CSS，没有评论 API 请求。

原始 HTML 含站点签发的 `ajaxpipe_token`、`ServerNonce`、`device_id`、`LSD token` 等值。适配器在写盘前把它们替换为 `[REDACTED]`，只落盘脱敏正文和原始/脱敏双 SHA-256；不要把未脱敏 HTML 放进交付包。

## 结论与边界

- `available=false`、`complete=false`、`comments=[]`，没有把 200 状态或 19 KB 外壳误记成评论列表。
- Graph 端点无 token 返回 400，插件外壳不提供评论正文。这一结论只覆盖上述两个匿名入口；不推断其他授权服务的可用性。
- 本页**不声称** Meta 的下线政策、日期或替代产品；只记录本轮实际请求与响应。
- 官方插件文档仅作为参考链接：https://developers.facebook.com/docs/plugins/
