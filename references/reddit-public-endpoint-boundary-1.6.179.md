# Reddit 公开 JSON 端点边界（1.6.179）

对测试帖 `1xtzyoo` 的固定代理匿名请求各一次，保存原始响应与 SHA-256；不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份。

| 入口 | HTTP | 字节 | SHA-256 | 结果 |
| --- | --- | --- | --- | --- |
| `www.reddit.com/comments/<id>.json` | 403 | 189908 | `13bcba13bd1bad5aace04e8a76880b710337a8d595224967e874401832cc203c` | 网络安全拒绝正文 |
| `api.reddit.com/comments/<id>` | 403 | 189908 | 同上 | 网络安全拒绝正文 |
| `old.reddit.com/comments/<id>.json` | 200 | 342126 | `ae75c6b81667193838b246c85062a55563f67d6940c346f00a7a22615ead8614` | 返回 Reddit 页面外壳，不是评论 JSON |
| `www.reddit.com/svc/shreddit/comments/<id>` | 403 | 189908 | 同上 | 网络安全拒绝正文 |

同一出口下，匿名 GQL 归档窗口仍是公开评论的主要来源；上述四个端点不产生可核验评论正文。完整字节在 `assets/live-receipts-1.6.179/reddit-public-endpoints/`。`complete=false`，403 或页面外壳只说明接口边界，不证明讨论不存在。