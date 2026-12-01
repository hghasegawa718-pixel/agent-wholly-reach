# 公开阅读器与 X 新句柄边界（1.6.189）

本轮用固定代理、一次性 GET 复核六条公开入口，原始正文与 SHA-256 入包；不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份、无自动重试。

| 入口 | 结果 | SHA-256（前 12） |
| --- | --- | --- |
| Jina 读 Tumblr 裸 `/post/<id>` | 404 Not found | `9793293780a7` |
| Jina 读豆瓣话题根路径 | 页面不存在 404 | `c1c25be3b162` |
| Jina 读知乎问题 | 跳安全验证 | `c57870e9b6bb` |
| Nitter `from:Google` | 429 | `56f42bc7e81f` |
| Nitter `from:NVIDIA` | 429 | `81922de2bd24` |
| Nitter `from:DeepMind` | 404（此前一次为 429） | `830044a0ae99` |

完整回执 `7dd183b5fc825622333524e33479eecdf9c079c945d9217f5eaecc0b4c6fa324`。公开阅读器没有绕过这些站点的验证或缺失页面；X 新句柄在限流与 404 间波动，按接口边界记录，不推断内容不存在。所有结果 `complete=false`。