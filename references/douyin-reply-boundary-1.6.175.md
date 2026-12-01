# 1.6.175 抖音子回复端点复核

`research_douyin_reply_boundary.py` 先在同一个匿名浏览器里读取本地 `a_bogus` 签名的公开根评论列表，按 `reply_comment_total` 选出当前真实存在的根评论，再对 `comment/list/reply/` 发六种签名参数变体。没有读 Cookie、令牌或浏览器 profile，没有解验证码，也没有换出口或身份。

实测视频 `7387714210857372940`：根评论列表 HTTP 200、提示 152 条、本页 20 条；选中的根评论 `7389145149521085194` 自带 `reply_comment_total=5`，正文为“不懂就问，100瓦时是多少毫安？”。六个变体分别是 `item_id`、`aweme_id`、两者同时、`root_comment_id`、`count=50`、去掉 `item_type`，全部返回 HTTP 200 但响应体 0 字节，`status_code` 与 `comments` 均为空。原始观察与 SHA-256 保存在 `assets/live-receipts-1.6.175/douyin-reply-boundary-1187/`。

这比旧记录更强：旧测试可能使用过期 CID，本轮从同一匿名根列表现取一个明确报告 5 条回复的根评论，仍然得到空响应。结论限定为“当前固定出口下匿名回复端点不返回正文”，不推断登录用户或付费服务的可见性。页面内嵌的 `reply_comment` 样本仍是唯一可读子回复来源，所有结果 `complete=false`。
