# 抖音子回复：v2 网页端点 + 免密钥签名（1.6.234）

此前抖音匿名评论只能读到主评，`/aweme/v1/web/comment/list/reply/` 即使本地正确签名也返回 200 空正文，子回复只能从主评内嵌字段取。本轮通过联网搜索找到公开的免密钥 a_bogus 签名服务，并把请求改到 v2 端点，首次匿名取得完整的一层子回复样本。

## 路线

`scripts/research_douyin_child_replies_sfkj.py`：

1. 用插件已有的匿名 token 生成器为本次请求生成 `msToken`、`verifyFp`、`fp`（本地合成，不读取用户 Cookie/令牌/profile，不轮换身份）。
2. 一次 GET 请求公开签名服务 `https://api.sfkj.eu.cc/api/abgous`，参数为 `url_search_params`、`user_agent`、`type=reply`；服务公开说明限流 20 次/10 分钟。适配器零自动重试。
3. 在全新匿名浏览器上下文中请求 `https://www.douyin.com/aweme/v2/web/comment/list/reply/`，参数含 `item_id`、`comment_id`、`cursor`、`count`、`item_type=0`，再加签名。
4. 原始签名回执、浏览器回执和投影结果分别保存；结果中的 `msToken`、`verifyFp`、`fp`、`a_bogus` 一律写成 `<REDACTED>`。

```text
python scripts/research_douyin_child_replies_sfkj.py --video-id <id> --comment-id <cid> --output-dir <receipt-dir>
```

## 实测

测试视频 `7387714210857372940`，父评论 `7389145149521085194`（主评提示 5 条回复）。

| 端点/参数 | HTTP | `status_code` | `total` | 读取 |
| --- | --- | --- | --- | --- |
| v1 `aweme_id` + `comment_id` | 200 | null | null | 0 字节 |
| v1 `item_id` + `comment_id` | 200 | null | null | 0 字节 |
| v1 双 ID + `root_comment_id` | 200 | null | null | 0 字节 |
| **v2 `item_id` + `comment_id`** | 200 | **0** | **6** | **6 条真实子回复** |

子回复原文示例包括“可以换算，比如 10000mAh 的充电宝……对应的是 50 瓦时”“差不多 27000 左右”“瓦时是电功单位，毫安是电流单位”。父评论提示 5 条，实际返回 6 条，说明提示数只能作线索。该页 `has_more=0`，`page_complete=true`。

对其中一条子回复 `7394102147736355621` 再查一层，`status_code=0`、`total=0`、0 条，说明 v2 端点目前只揭开一层，不保证回复的回复。因此总结果仍为 `complete=false`。

适配器 SHA-256 `a5a5d93bd6e62f2f6c60c86a428804aec480efb175098c6d420c7b758205631b`。父评论回执：`signer-response.json` `485fae77b327d97fb2474a4142d539894a317200479eeffbd47f20298227ecc8`，`browser-fetch.json` `6a84c2cf923720c6285028991d840d9ef7465a8740dff3a97bcd3e28a6cdeade`，结果 `a288edad0ba9b80f8c6a3187635b69aa3450339bff2170662790ce0955de6481`。嵌套层回执结果 `3db746e25fe8c805faec886f94688ad1c502606ef5d181e6bc644527b6047e75`。

## 边界

- 第三方免密钥签名服务不是抖音官方接口；签名格式变化后需重新实测，adapter 不猜新格式。
- 仅覆盖一层子回复；回复的回复本轮返回 0。
- 所有结果 `complete=false`；`total` 是服务端提示，不能替代逐条核验。
- 不登录、不读用户 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份；本地合成的匿名字段必须从交付物中去敏。