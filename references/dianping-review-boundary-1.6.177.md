# 大众点评公开点评端点边界（1.6.177）

`research_dianping_review_boundary.py` 对上榜商家 `1000293082`（上海）匿名请求五个公开入口。固定代理、浏览器 TLS 模拟、无 Cookie/令牌、不绕验证码、不轮换身份，单个请求不重试。

| 入口 | HTTP | 字节 | SHA-256（前 12） | 结果 |
| --- | --- | --- | --- | --- |
| `m.dianping.com/shop/<id>/review_all` | 200 | 11129 | `48b3ba807c02` | 验证外壳，0 条点评正文 |
| `m.dianping.com/ajax/reviewlist` | 200 | 2776 | `142debb46440` | 空壳，0 条点评正文 |
| `www.dianping.com/ajax/bizrev/reviewlist` | 404 | 7622 | `63fca1a775d0` | 端点不存在 |
| `mapi.dianping.com/mapi/shop/reviews` | 200 | 409 | `922a994a6fa7` | `code=50001` 无匹配 API 配置 |
| `mapi.dianping.com/mapi/review/outsidesiftedreviewlist.bin` | 403 | 552 | `ba06358e6842` | OpenResty 直接拒绝 |

公开索引可给店铺名、榜单位置、分数和推荐标签，但这五个入口没有返回可核验的点评正文；此前的浏览器场景也只看到 `outsidesiftedreviewlist` 请求与「暂无评价」。完整哈希、头部样本和逐项状态在 `assets/live-receipts-1.6.177/dianping-review-boundary/`。样本 `complete=false`，不把提示数或搜索摘要当作点评原文。

