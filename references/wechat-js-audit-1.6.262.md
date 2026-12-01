# 微信公众号评论：线上 JS 资源级穷尽与匿名替代端点审计（1.6.262）

本轮继续锁定微信公众号。审计对象是一篇公开文章的匿名页面和它实际加载的全部前端资源，不读取用户 Cookie、登录态、令牌或浏览器 profile，不绕验证码，不轮换身份，不使用付费服务。所有结果 `complete=false`。

## 公开 JS 资源审计

从匿名文章页提取到 137 个 `res.wx.qq.com/mmbizappmsg` JS 资源，全部实际下载成功，25 个包含评论或凭据相关标记。摘要 SHA-256：`ca090b3ba55916435cf10cf425d1f58138a060e6ca76a6b550e2085e0c3ad1e6`。

关键事实：

- 线上 JS 确实有 `action:"getcommentreply"`，用于展开子回复；这不是猜测的端点。
- `joinUrl` 只在 `window.appmsg_token` 存在时追加该参数；匿名页面的 `window.appmsg_token = ""`，所以请求只能带空 token。
- `appmsg_token` 的刷新依赖 `WeixinJSBridge` 的 `doAuthCurrentUrl` / `WeixinJSBridgeAuthChanged` / `GetA8Key` 流程。普通匿名浏览器没有这个桥，因此无法生成可用 token。
- `/mp/getappmsgext` 可以用公开 `cgiDataNew` 参数匿名调用并返回 `base_resp.ret=0`，但没有评论字段、`appmsg_token` 或 Set-Cookie。摘要 SHA-256：`614519adb56ee6f5eeffbe5444b8ca868719737c6970a8a20cb3a314c4cf50d9`。

## getcommentreply 实测

按线上 JS 的参数形态调用 `getcommentreply`：

- 不带 `f=json` 时返回 2,138 字节“请在微信客户端打开”验证壳，哈希 `068d9ab18cbfcf8b5ad8370acd5d98eb6fd79f050f01896f1bf1524a160c5134`。
- 带 `f=json` 并附完整公开参数与空 token 时，返回 111 字节 `ret=-3 / no session / cookie_count=0`，哈希 `fd43e8b35d199bc7a4435a9a05fdbde0e399fcafbe89405c3fc09952973158f3`。
- 因为匿名页面没有主评论 item，也拿不到 `id`/`content_id`，子回复端点本身还缺少定位参数。

摘要 SHA-256：`653b50a85377864eeaf4487a03aae713e8b3fef0cb677dd54b43973b5d5fbdc8`。

## 服务端预加载评论

用上一版索引桥解析出的 10 个公共文章地址重新匿名抓取：9 个真实文章页都含空的 `var preload_comment_list = ''`，1 个落验证壳。没有发现服务端直接嵌入的评论 JSON。摘要 SHA-256：`f7199e312928c99acc94ab19241fde53e1327facdebb44248bd9f9b0d58fd8dd`。

## 结论

本轮把此前未覆盖的 `getcommentreply`、服务端预加载和 `getappmsgext` 三条替代路线都实测关闭。微信公众号正文和公开搜索元数据的匿名能力保留；评论仍需要微信客户端会话或用户授权的付费数据服务。这个结论只描述当前匿名条件下的接口边界，不推断登录态下的行为，也不声称平台全量覆盖。
