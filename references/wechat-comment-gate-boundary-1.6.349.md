# 微信公众号评论：全方法关卡后的新鲜匿名边界（1.6.349）

同一篇文章 `hz9JXtJeUPRfUGzfD-pZuA` 按 [必试关卡](scrapling-mandatory-gate-1.6.346.md) 重跑，26 个方法均有状态，`gate_passed=true`。

- 文章正文 HTTP 200，约 4.93 MB，可读。
- 点击评论控件后，站点自身发出的 `mp/appmsg_comment?action=getcomment` 响应体为 `ret=-3, errmsg=no session, cookie_count=0`；没有评论正文。
- 指纹 Fetcher 的一次请求被导向 `mp/wappoc_appmsgcaptcha` 真人验证页，按策略不绕验证。
- 关卡已修正为按 `--pattern` 选择匹配的站点请求，避免误读 JS 资源响应；这次直接读到 `getcomment` 的响应。

结论：`boundary_confirmed=true`、`complete=false`。公开汇总文章中的读者留言属于替代语料，不是该文章评论接口。回执：`assets/live-receipts-1.6.349/wechat-gate-1781/manifest.json`。
