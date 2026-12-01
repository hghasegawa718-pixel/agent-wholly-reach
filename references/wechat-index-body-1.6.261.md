# 微信公众号与搜一搜匿名索引正文桥及评论硬边界（1.6.261）

本轮只调查微信公众号与微信搜一搜。全部请求匿名进行：不读取用户 Cookie、令牌、浏览器 profile，不绕验证码，不轮换身份，不使用付费调用。结果均为有界样本，`complete=false`。

## 已封装的新正文路线

`scripts/research_wechat_index_body.py` 把两条公开索引接起来：搜狗微信给出标题、摘要、账号和时间；百度普通 `site:mp.weixin.qq.com` 索引给出可解析的跳转，落到真实公众号文章后读取 `#js_content` 正文。搜狗 `/link` 的临时 token 和百度跳转参数只留在内存，写盘前统一 redact。

实测查询“人工智能”：搜狗 1 页读 10 条元数据；百度 1 页解析 10 条真实公众号链接；其中 8 篇读到正文（0–28,736 字符不等）。结果 SHA-256：`21205a55f347bdca4b864ba4b8a232874726ab2524887bd6babd60b240a9ce5f`。原始回执在 `assets/live-receipts-1.6.261/wechat-index-body-1661/`。

这条路线补足了“搜一搜命中后读正文”的能力，但它是第三方索引桥，不保证全量覆盖；新发或未收录标题可能缺席。

## 搜狗 /link 的参数边界

搜狗结果页脚注 JS 会给 `/link?url=...` 追加 `k` 和 `h`。按站点自身规则构造后，请求返回 200 的 JS interstitial，逐段拼出真实的 `mp.weixin.qq.com/s?src=11&timestamp=...&signature=...&new=1` 地址；未再跳 `antispider`。这说明旧边界“签名链接直接跳验证页”需要细分。

但是用该签名地址匿名取正文时，落点是 `/mp/wappoc_appmsgcaptcha`，`#js_content` 为空。桌面、iPhone 和 MicroMessenger UA 都得到同一验证壳。仅能确认 interstitial 可揭示签名 URL，不能据此取得正文；正文仍走上面的百度索引桥。结果 SHA-256：`b6a55e0c300d91ab86f98783729fe139440ec5a6428482170bd7264779068a38`，redact 后的原始 interstitial 同目录保存。

## 评论接口的硬边界

对 `mp/appmsg_comment` 的 `getcomment`、`getsegment`、`getextracomment`、`getidentitylist` 以及带 `__biz/appmsgid/idx/limit/scene` 的组合各发一次匿名请求，六种响应都是同一个 111 字节 JSON：`ret=-3`、`errmsg=no session`、`cookie_count=0`。统一摘要 SHA-256：`7a14a9929e921a36db48d2183bb0667999661d1cd4327c483448507587711995`，原始 `no-session.json` SHA-256：`fd43e8b35d199bc7a4435a9a05fdbde0e399fcafbe89405c3fc09952973158f3`。

公开 Jina Reader 对该 `getcomment` 地址返回 `Title: Verify` 与 `Open link in Weixin.`，摘要 SHA-256：`04565c7e8672cab229c6b5a0bf6fe4c3bb7abd52937a56ccbfd1482c528d5df9`。

联网复核的开源实现同样显示评论读取需要微信客户端会话：`wnma3mz/wechat_articles_spider` 的 `ArticlesInfo` 构造函数接收 cookie 与 `appmsg_token`；`iBigQiang/feedgrab` 在页面上下文里用 `credentials:'include'` 调用同一接口，并明确把 `ret=-3` 归为需要微信客户端登录态。本轮不读取或打包这些凭据。

结论：公众号正文与公开搜索元数据已经能匿名获取；文章评论仍是需要微信客户端会话的接口级边界。付费数据服务候选存在，但没有用户 Key 和付费授权，本轮不调用。

## 实测边界

- 视频、图片、音频和文件：本项调查未遇到需要先下载媒体才能理解的公众号材料；遇到时仍按全局规则实际读取媒体。
- 所有结果 `complete=false`；正文样本和搜索结果数不等于平台全量。
