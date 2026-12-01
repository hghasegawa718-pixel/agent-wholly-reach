# 大众点评 / 美团点评匿名评论边界复核（1.6.340）

旧版边界来自 1.6.177。本轮按同一店铺 `1000293082` 重新联网搜索并实测了搜索结果给出的新 AJAX 路径、移动端 review_all、PC 页面、mapi 公开端点和 Jina 阅读器，同时取回一份独立公开技能的实现说明。结论仍是匿名不可读，`boundary_confirmed=true`、`complete=false`。

## 实测入口

| 入口 | 观察 | 说明 |
| --- | --- | --- |
| `www.dianping.com/ajax/json/shopFront/searchPageReview` | HTTP 404，7,634 字节统一 404 页 | 搜索结果给出的路径当前不存在 |
| `www.dianping.com/ajax/json/shopDynamic/allReview` | HTTP 404 | 同为当前不存在的 AJAX 路径 |
| `www.dianping.com/ajax/bizrev/reviewlist` | HTTP 404 | 旧端点仍不存在 |
| `m.dianping.com/shop/1000293082/review_all` | HTTP 200 但 JSON `code=406` | 正文是 `verify.meituan.com` 验证 URL；HTTP 状态不能当成功 |
| `mapi.dianping.com/mapi/review/outsideshopreviewlist.bin` | HTTP 403 | OpenResty 拒绝 |
| `mapi.dianping.com/mapi/shop/reviews` | HTTP 200 但 `code=50001` | `no matched api config found` |
| Jina 读 `m.dianping.com/.../review_all` | 终态 `verify.meituan.com` | 公共阅读器同样遇到验证页 |
| `www.dianping.com/shop/<id>/review_all` | HTTP 200 | 是 APP 下载外壳，没有评论节点 |

原始字节、状态、哈希和重定向终态在 `assets/live-receipts-1.6.340/dianping-review-boundary-1760/recheck/`。复核脚本 `scripts/research_dianping_boundary_recheck.py` 只做一次显式代理下的普通 GET，不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份、不自动重试。判定同时看 HTTP 状态和响应体 `code`，避免 200+406 被误记为可读。

## 工具调查

公开仓库 [WICKII/dianping-reviews-skill](https://github.com/WICKII/dianping-reviews-skill) 的 `SKILL.md`、`references/dianping-endpoints.md` 与 `scripts/harvest.mjs` 已随回执保存。其说明明确：网页只展示 3–5 条试看，`outsideshopreviewlist.bin` 返回的 `shopuuidencrypt` 是会话绑定短期 token，完整 H5 列表按 14 条滚动加载，采集器要求用户扫码登录并使用登录态会话和浏览器签名。另一个开源项目同样要求 Cookie。这些是第三方实现说明，不代替我方接口级证据；两者指向同一结论。

## 结论

在“不登录、不读 Cookie、不绕验证码、不轮换身份”的前提下，店铺评分、榜单与推荐标签等元数据可继续由既有适配器读取；点评正文没有匿名可用端点。搜索摘要、试看条数和验证页都不能写成点评原文或完整覆盖。原始清单 [manifest.json](assets/live-receipts-1.6.340/dianping-review-boundary-1760/manifest.json) 的 SHA-256 是 `11c4de5829702726ea25f82d92e90da3a46ed58cea0a57af31c613edf26b3a96`。
