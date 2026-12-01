# QQ 频道匿名子回复分页突破（1.6.282）

本轮只做 QQ 频道。目标帖为 `https://pd.qq.com/g/tianshengshop/post/B_a44ffc6a17930b001441152193706684680X60?subc=678095896`，匿名读取，结果仍为 `complete=false`。

## 接口形状

官网前端包 `view-post.DIUeXz0C.js` 的 `getNextReplys` 调用 `trpc.qchannel.commreader.ComReader/GetNextPageReplies`，请求字段为：

- `comment_id`：根评论 ID
- `attach_info`：根评论返回的 `attachInfo`
- `feed_id`：帖子 ID
- `page_size=5`
- `channelSign.guild_id`：页面自身网络记录中的数字 guild_id
- `channelSign.channel_id`：URL `subc` 或页面自身网络记录

主包 `main.CdLPlbYh.js` 对该 RPC 标了 `notLoginServiceType=2`，但实测匿名曝光页用 `x-oidb {"uint32_service_type":1}` 才返回 200 与真实回复；`2` 返回 151 登录态校验失败，`5/6` 返回 150 无权限，省略该字段也是 151。这里记录实际回执，不把前端标记当作匿名可用证明。

## 实测结果

`research_qq_channel_replies.py` 首屏取到 13 根评论，提示 `totalNum=65`、`isFinish=1`。7 个根有下一页回复，脚本按站点自己的 `has_more` 与 `attach_info` 翻完 11 个匿名响应页，读到 52 条回复。每个可见根的读数都等于其 `replyCount` 提示：1、1、5、6、1、9、4、0、7、1、8、8、1。

原始回执与 SHA-256 在 `assets/live-receipts-1.6.282/qq-channel-next-page-replies/`。结果仍为 `complete=false`，因为顶层 65 条的提示只匿名读到 13 条，不能把可见根的回复闭合写成全帖闭合；也不推断被折叠、隐藏或删除的评论。

没有读取 Cookie、令牌、请求头值或浏览器 profile，没有登录、绕验证码、轮换身份或付费调用。脚本只记录公开字段、原始响应字节和摘要。
